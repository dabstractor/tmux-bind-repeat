#!/usr/bin/env python3
"""P1.M3.T3.S3 research: a DRAFT of the new suite run against the real product with P1.M3.T3.S2's contract
block patched into the CHECKOUT COPY (never the repo). Proves the design end to end: RegistrationCase's shim
does not block a PTY client once the Server handle is rebound to the real binary; the entry's jobs still go
through the shim (so the mirror is in the log); load_entrypoint('tpm') is the TPM-like load; read_until sees
the message line at 160 cols. Run from the repo root:
    python3 -B -m unittest plan/001_fdc5bc2c748f/P1M3T3S3/research/probe_draft_suite.py -v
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
SOURCING = "@_bind_repeat_sourcing"
MIXED = ("bind-repeat Up alpha 'display-message -p up'\n"
         "bind-repeat Any alpha 'display-message -p any'\n"
         "bind-repeat Down alpha 'display-panes'\n")


def patch_copy(checkout):
    path = os.path.join(checkout, brharness.ENTRY_POINT)
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(MARKER)]
    assert len(hits) == 1, hits
    lines[hits[0]] = S2_BLOCK
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    subprocess.run(["sh", "-n", path], check=True)


class DraftFileFailureTests(tr.ScanCase):
    COLS = 160

    def setUp(self):
        super().setUp()
        patch_copy(self.checkout)
        self.srv.tmux = self.real_tmux   # the design under test
        self.client = brharness.PtyClient(self.srv, cols=self.COLS).attach()
        self.addCleanup(self.client.close)

    def fixture(self, text, name="repeat-keys.conf"):
        path = self.ws.path(name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def tpm_load(self, file=None):
        if file is not None:
            return self.srv.load_entrypoint("tpm", self.checkout, declarations=file)
        runner = self.ws.path(brharness.TPM_FIXTURE)
        with open(runner, "w", encoding="utf-8") as mimic:
            mimic.write(brharness.TPM_MIMIC)
        os.chmod(runner, 0o755)
        entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
        cp = self.srv.run("run-shell", " ".join(shlex.quote(p) for p in (runner, entry)))
        return {"stdout": cp.stdout, "stderr": cp.stderr}

    def table(self, name):
        return self.srv.run("list-keys", "-T", name, check=False).stdout

    def message_line(self, *patterns, timeout=brharness.OBSERVE_TIMEOUT):
        """Consume the client's bytes up to each pattern in turn; the joined visible text."""
        out = b""
        for pattern in patterns:
            out += self.client.read_until(pattern, timeout)
        return out.decode("utf-8", "replace")

    def alias_slot(self):
        return self.srv.run("show-options", "-sv", "@_bind_repeat_slot").stdout.rstrip("\n")

    def test_a_missing_file_under_a_tpm_like_load_leaves_the_alias_usable_and_shows_the_path(self):
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        self.assertEqual(self.tpm_load(), {"stdout": "", "stderr": ""})       # TPM: rc and output swallowed
        text = self.message_line("tmux-bind-repeat:", "is not a readable file", missing)
        self.assertIn(missing, text)
        self.assertEqual(self.ready(), "1")
        slot = self.alias_slot()
        self.assertEqual((self.record(), self.srv.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n")),
                         (self.value(), slot), self.value())
        self.assertEqual(self.table("alpha"), "")
        self.assertEqual(self.calls()[-1], ["-N", "-S", self.ws.socket_path, "display-message", "-l",
                                            "tmux-bind-repeat: " + tr.NOT_READABLE % missing])   # the mirror is the last call

    def test_the_explicit_recipe_fails_with_a_nonzero_status_and_keeps_alias_and_readiness(self):
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
        cp = self.srv.run("run-shell", shlex.quote(entry), check=False)
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "''%s'' returned 1\n" % entry, ""))
        self.assertIn("is not a readable file", self.message_line("tmux-bind-repeat:", missing))
        self.assertEqual((self.ready(), self.alias_slot()), ("1", "6"))
        cp = self.srv.run("run-shell", shlex.quote(entry), check=False)   # again: still refused, still ready
        self.assertEqual(cp.returncode, 1)
        self.assertEqual(self.ready(), "1")

    def test_a_bad_declaration_gets_no_binding_and_no_dispatcher_and_the_client_sees_the_file(self):
        path = self.fixture(MIXED)
        out = self.tpm_load(path); self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", "'Any'")
        self.assertIn("failed to source %s" % path, text)
        self.assertIn("unsupported KEY 'Any'", text)
        self.assertEqual(sorted(re.findall(r"bind-key -r -T alpha (\S+)", self.table("alpha"))), ["Down", "Up"])
        self.assertNotIn("-T alpha Any", self.table("alpha"))
        self.assertIn("-T prefix Up", self.table("prefix"))
        self.assertIn("-T prefix Down", self.table("prefix"))
        self.assertNotIn("-T prefix Any", self.table("prefix"))
        self.assertEqual((self.ready(), self.record(), self.sourcing()), ("1", (self.value(), self.alias_slot()), ""))
        print("\nPREFIX LINES:", [l for l in self.table("prefix").splitlines() if " alpha " in l])

    def test_a_valid_file_is_silent_for_the_client_too(self):
        path = self.fixture("bind-repeat Left alpha 'resize-pane -L 2'\n")
        self.tpm_load(path)
        with self.assertRaises(brharness.HarnessError) as caught:
            self.client.read_until("tmux-bind-repeat:", 1.0)
        self.assertIn("not seen within", str(caught.exception))
        self.assertEqual(sorted(re.findall(r"bind-key -r -T alpha (\S+)", self.table("alpha"))), ["Left"])
        self.assertEqual(self.ready(), "1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
