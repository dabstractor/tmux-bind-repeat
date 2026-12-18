#!/usr/bin/env python3
"""P1.M3.T3.S3 research: SHIM-FREE draft of the new suite (real tmux on the jobs' PATH), run against the real
product with P1.M3.T3.S2's contract block patched into the CHECKOUT COPY (never the repo). Evidence that the
design is deterministic across repeated runs. Run from the repo root, three times:
    for i in 1 2 3; do python3 -B -m unittest plan/.../research/probe_shimfree_suite.py; done
"""
import os
import re
import shlex
import subprocess
import sys
import unittest

sys.path.insert(0, "tests")
import brharness as brharness  # noqa: E402
import test_registration as tr  # noqa: E402

S2_BLOCK = r'''    SOURCING=@_bind_repeat_sourcing
    t set-option -g "$SOURCING" 1
    file_err=$(t source-file "$FILE" 2>&1)
    file_rc=$?
    t set-option -gu "$SOURCING" 2>/dev/null || :
    case $file_err in
        *" returned "[1-9]*) file_rc=1 ;;
    esac
    if [ "$file_rc" -ne 0 ]; then
        [ -n "$file_err" ] || file_err="tmux exited $file_rc"
        gate_fail "failed to source $FILE: ${file_err%%"$LF"*}"
    fi'''
MARKER = '    # P1.M3.T3.S2: source "$FILE" here as ONE tmux argument'
MIXED = ("bind-repeat Up alpha 'display-message -p up'\n"
         "bind-repeat Any alpha 'display-message -p any'\n"
         "bind-repeat Down alpha 'display-panes'\n")
SOURCING = "@_bind_repeat_sourcing"
SIGHTINGS = []


def patch_copy(checkout):
    path = os.path.join(checkout, brharness.ENTRY_POINT)
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(MARKER)]
    if not hits:
        return   # P1.M3.T3.S2 has landed: the checkout copy already carries its block
    assert len(hits) == 1, hits
    lines[hits[0]] = S2_BLOCK
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    subprocess.run(["sh", "-n", path], check=True)


class DraftProductCase(unittest.TestCase):
    """Shim-free: the real tmux for the test, the entry, the adapter and the client alike."""

    COLS = 160

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        self.srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()
        patch_copy(self.checkout)
        self.client = brharness.PtyClient(self.srv, cols=self.COLS).attach()
        self.addCleanup(self.client.close)

    def value(self):
        return tr.alias_value(os.path.realpath(os.path.join(self.checkout, tr.HELPER)))

    def ready(self):
        return self.srv.run("show-options", "-sv", tr.READY, check=False).stdout.rstrip("\n")

    def slot(self):
        return self.srv.run("show-options", "-sv", "@_bind_repeat_slot", check=False).stdout.rstrip("\n")

    def alias(self):
        return self.srv.run("show-options", "-sv", "command-alias[%s]" % self.slot()).stdout.rstrip("\n")

    def sourcing(self):
        return self.srv.run("show-options", "-gv", SOURCING, check=False).stdout.rstrip("\n")

    def table(self, name):
        return self.srv.run("list-keys", "-T", name, check=False).stdout

    def members(self, name):
        return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name), self.table(name)))

    def fixture(self, text, name="repeat-keys.conf"):
        path = self.ws.path(name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def tpm_load(self, file=None):
        """The README's TPM order: @plugin, then @bind-repeat-file, then the runner (the harness mimic)."""
        if file is None:
            self.srv.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
            runner = self.ws.path(brharness.TPM_FIXTURE)
            with open(runner, "w", encoding="utf-8") as mimic:
                mimic.write(brharness.TPM_MIMIC)
            os.chmod(runner, 0o755)
            entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
            cp = self.srv.run("run-shell", " ".join(shlex.quote(p) for p in (runner, entry)))
            return cp.stdout, cp.stderr
        out = self.srv.load_entrypoint("tpm", self.checkout, declarations=file)
        return out["stdout"], out["stderr"]

    def message_line(self, *patterns, timeout=brharness.OBSERVE_TIMEOUT):
        out = b""
        for pattern in patterns:
            out += self.client.read_until(pattern, timeout)
        SIGHTINGS.append(self.id().split(".")[-1])
        return out.decode("utf-8", "replace")

    def explicit_load(self):
        entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
        return self.srv.run("run-shell", shlex.quote(entry), check=False)

    def test_a_missing_file_under_a_tpm_like_load_leaves_the_alias_usable_and_shows_the_path(self):
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        self.assertEqual(self.tpm_load(), ("", ""))                        # TPM swallows rc and output
        text = self.message_line("tmux-bind-repeat:", "is not a readable file", missing)
        self.assertIn(missing, text)
        self.assertEqual((self.ready(), self.slot(), self.alias(), self.table("alpha")), ("1", "6", self.value(), ""))

    def test_the_explicit_recipe_fails_with_a_nonzero_status_and_keeps_alias_and_readiness(self):
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "''%s'' returned 1\n" % entry, ""))
        self.assertIn("is not a readable file", self.message_line("tmux-bind-repeat:", missing))
        self.assertEqual((self.ready(), self.slot()), ("1", "6"))
        cp = self.explicit_load()                                           # again: still refused, still ready
        self.assertEqual((cp.returncode, self.ready(), self.slot()), (1, "1", "6"))

    def test_a_bad_declaration_gets_no_binding_and_no_dispatcher_and_the_client_sees_the_file(self):
        path = self.fixture(MIXED)
        self.assertEqual(self.tpm_load(path), ("", ""))
        text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", "'Any'")
        self.assertIn("failed to source %s" % path, text)
        self.assertIn("unsupported KEY 'Any'", text)
        self.assertEqual(self.members("alpha"), ["Down", "Up"])
        self.assertNotIn("-T alpha Any", self.table("alpha"))
        prefix = self.table("prefix")
        self.assertIn("-T prefix Up", prefix)
        self.assertIn("-T prefix Down", prefix)
        self.assertNotIn("-T prefix Any", prefix)
        print("\nDISPATCHERS:", [line for line in prefix.splitlines() if " alpha " in line])
        self.assertEqual((self.ready(), self.slot(), self.alias(), self.sourcing()), ("1", "6", self.value(), ""))

    def test_a_valid_file_is_silent_for_the_client_too(self):
        path = self.fixture("bind-repeat Left alpha 'resize-pane -L 2'\n")
        self.assertEqual(self.tpm_load(path), ("", ""))
        with self.assertRaises(brharness.HarnessError) as caught:
            self.client.read_until("tmux-bind-repeat:", 1.0)
        self.assertIn("not seen within", str(caught.exception))
        self.assertEqual((self.members("alpha"), self.ready()), (["Left"], "1"))
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main(verbosity=1)
