#!/usr/bin/env python3
"""P1.M3.T3.S3 research: the EXACT suite text the PRP prescribes (ProductCase + FileFailureTests), validated against the
landed product (S2 in the working tree) — real tmux everywhere, no PATH shim. Run from the repo root:
    for i in 1 2; do python3 -B -m unittest plan/001_fdc5bc2c748f/P1M3T3S3/research/probe_final_suite.py; done
"""
import os
import re
import shlex
import subprocess
import sys
import unittest

sys.path.insert(0, "tests")
import brharness as brharness  # noqa: E402
from test_registration import HELPER, NOT_READABLE, READY, SH, SOURCING, alias_value, array_indices  # noqa: E402

TPM_PLUGIN = brharness.PLUGIN_NAME   # the real module says PLUGIN_NAME


# ---- tests/test_registration.py: INSERT after S2's SourceTests, before `if __name__ == "__main__":` ----
class ProductCase(unittest.TestCase):
    """The REAL product end to end on the owned server, without the PATH shim: the test, the entry, the adapter and
    an attached PTY client all talk to the real tmux (P1.M3.T3.S3). The shim suites above prove call sequences; this
    one proves what a TPM user gets — effects on the server and the message line (G12). Reused by the P1.M4.T2 suites."""

    COLS = 160   # the message line never wraps: 160 shows the whole NOT_READABLE path and the first words of a
                 # failed-source line; at 80 (PANE_WIDTH) the path is cut after ~23 characters (research T3)

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        self.srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)   # the real tmux: nothing precedes it on PATH
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()
        self.client = brharness.PtyClient(self.srv, cols=self.COLS).attach()     # registered last, so closed first
        self.addCleanup(self.client.close)

    def entry(self):
        return os.path.join(self.checkout, brharness.ENTRY_POINT)

    def value(self):
        """ALIAS_VALUE as the entry computes it for this suite's checkout (a physical path)."""
        return alias_value(os.path.realpath(os.path.join(self.checkout, HELPER)))

    def read(self, name, flag="-sv"):
        """An option's value ('' when unset), read from the real server."""
        return self.srv.run("show-options", flag, name, check=False).stdout.rstrip("\n")

    def slot(self):
        return self.read("@_bind_repeat_slot")

    def alias(self):
        """Our alias as tmux stores it, at the recorded slot."""
        return self.srv.run("show-options", "-sv", "command-alias[%s]" % self.slot()).stdout.rstrip("\n")

    def table(self, name):
        """`list-keys -T NAME`; '' when the table does not exist (tmux exits 1 for it, so never check=True)."""
        return self.srv.run("list-keys", "-T", name, check=False).stdout

    def members(self, name):
        """Keys bound with -r in table NAME (the group's members), sorted."""
        return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name), self.table(name)))

    def fixture(self, text, name="repeat-keys.conf"):
        """A declarations file inside the workspace; the same name overwrites (the fix-and-reload remedy)."""
        path = self.ws.path(name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def tpm_load(self, file=None):
        """The README's TPM order: @plugin, @bind-repeat-file (with file), then the runner — the harness mimic, which
        runs the entry as a program with its output discarded and its exit swallowed. Returns (stdout, stderr), both
        '' always: that is TPM's contract (assert effects, never rc or output). A missing file is set by hand first:
        load_entrypoint refuses a `declarations` argument that is not a file."""
        if file is None:
            self.srv.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
            runner = self.ws.path(brharness.TPM_FIXTURE)
            with open(runner, "w", encoding="utf-8") as mimic:
                mimic.write(brharness.TPM_MIMIC)
            os.chmod(runner, 0o755)
            cp = self.srv.run("run-shell", " ".join(shlex.quote(part) for part in (runner, self.entry())))
            return cp.stdout, cp.stderr
        out = self.srv.load_entrypoint("tpm", self.checkout, declarations=file)
        return out["stdout"], out["stderr"]

    def explicit_load(self):
        """The README's other recipe: run-shell '<entry>' from the CLI, synchronous — the job's exit status becomes
        the client's and its `'…' returned N` report goes to STDOUT (its stderr is dropped). Never check=True."""
        return self.srv.run("run-shell", shlex.quote(self.entry()), check=False)

    def by_hand(self):
        """The entry as a program with TMUX set, as from a tmux pane: its one full diagnostic line is on stderr."""
        pid = self.srv.run("display-message", "-p", "#{pid}").stdout.strip()
        env = dict(self.ws.env, TMUX="%s,%s,0" % (self.ws.socket_path, pid))
        return subprocess.run([SH, self.entry()], env=env, capture_output=True, text=True, timeout=30)

    def message_line(self, *patterns, timeout=brharness.OBSERVE_TIMEOUT):
        """Consume the client's bytes up to each pattern, in STREAM order (read_until never goes back); the text a
        user read in the message line. The bytes stay in the pty after the 750 ms display-time clears the line."""
        out = b""
        for pattern in patterns:
            out += self.client.read_until(pattern, timeout)
        return out.decode("utf-8", "replace")

    def assert_silent(self):
        """No message line within a bounded wait (a successful load prints nothing, anywhere)."""
        with self.assertRaises(brharness.HarnessError) as caught:
            self.client.read_until("tmux-bind-repeat:", 1.0)
        self.assertIn("not seen within", str(caught.exception))


    def fresh_client(self):
        """A new attached client with an EMPTY byte buffer. The message line repaints a message several times within
        its display window (display-time, 750 ms here), so after any earlier diagnostic only a fresh client can prove
        that a later load printed nothing (read_until never goes back and nothing else discards bytes)."""
        self.client.close()
        self.client = brharness.PtyClient(self.srv, cols=self.COLS).attach()
        self.addCleanup(self.client.close)   # close() is idempotent: the first client's own cleanup is a no-op


class FileFailureTests(ProductCase):
    """P1.M3.T3.S3: file-failure semantics and TPM-visible diagnostics (BR8, G1, G12)."""

    def test_a_missing_file_under_a_tpm_like_load_leaves_the_alias_usable_and_names_the_path(self):
        """TPM swallows the exit and every byte of output: the channels a user has are the message line (the mirror)
        and running the entry by hand. The alias is registered and usable, readiness is 1, nothing is bound (G1)."""
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        self.assertEqual(self.tpm_load(), ("", ""))
        text = self.message_line("tmux-bind-repeat:", "is not a readable file", missing)
        self.assertEqual((self.ready(), self.alias(), self.table("alpha")), ("1", self.value(), ""))
        listing = self.srv.run("show-options", "-s", "command-alias").stdout
        self.assertEqual([n for n in array_indices(listing) if "bind-repeat=" in
                          self.srv.run("show-options", "-sv", "command-alias[%d]" % n).stdout], [int(self.slot())])
        cp = self.by_hand()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", NOT_READABLE % missing + "\n"))

    def ready(self):
        return self.read(READY)

    def test_the_explicit_recipe_fails_nonzero_and_keeps_alias_and_readiness(self):
        """run-shell '<entry>' from the CLI: the job's stderr is dropped, its status becomes the client's — rc 1 and
        `'…' returned 1` on stdout. The alias and readiness are untouched; a second load is refused the same way."""
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr),
                         (1, "'%s' returned 1\n" % shlex.quote(self.entry()), ""))
        self.assertIn("is not a readable file", self.message_line("tmux-bind-repeat:", missing))
        self.assertEqual((self.ready(), self.alias()), ("1", self.value()))
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, self.ready(), self.alias()), (1, "1", self.value()))

    def test_a_bad_declaration_gets_no_binding_and_no_dispatcher_and_the_client_sees_the_file(self):
        """BR8 through TPM: the good lines around the bad one are installed, the bad one has neither member nor
        dispatcher, the message line names the file and the key, and alias, record and readiness are intact (G1).
        Fixing the line and reloading is silent and installs the new member (the README remedy)."""
        path = self.fixture("bind-repeat Up alpha 'display-message -p up'\n"
                            "bind-repeat Any alpha 'display-message -p any'\n"
                            "bind-repeat Down alpha 'display-panes'\n")
        self.assertEqual(self.tpm_load(path), ("", ""))
        text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", "'Any'")
        self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: unsupported KEY 'Any'" % path, text)
        self.assertEqual(self.members("alpha"), ["Down", "Up"])
        self.assertNotIn("-T alpha Any", self.table("alpha"))
        prefix = self.table("prefix")
        self.assertIn("-T prefix Up", prefix)
        self.assertIn("-T prefix Down", prefix)
        self.assertNotIn("-T prefix Any", prefix)
        self.assertEqual((self.ready(), self.alias(), self.read(SOURCING, "-gv")), ("1", self.value(), ""))
        cp = self.explicit_load()                                   # non-zero for this file too
        self.assertEqual((cp.returncode, self.ready()), (1, "1"))   # its stderr is dropped; its mirror is painted again (fresh_client below discards every painting)
        self.fixture("bind-repeat Up alpha 'display-message -p up'\n"
                     "bind-repeat Left alpha 'display-panes'\n"
                     "bind-repeat Down alpha 'display-panes'\n")
        self.fresh_client()           # the README remedy: fix the line, reload; only this load's output is examined
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        self.assertEqual(self.members("alpha"), ["Down", "Left", "Up"])
        self.assertEqual((self.ready(), self.alias(), self.read(SOURCING, "-gv")), ("1", self.value(), ""))

    def test_a_valid_file_is_silent_for_the_client_too(self):
        """The control: a valid file through TPM binds its member and draws no message (SPEC: no output on a
        successful load); the explicit recipe exits 0, silent."""
        path = self.fixture("bind-repeat Left alpha 'resize-pane -L 2'\n")
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        self.assertEqual((self.members("alpha"), self.ready()), (["Left"], "1"))
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main(verbosity=1)
