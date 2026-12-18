"""Probe: adapter argument-protocol tests (research copy of what tests/test_adapter.py will pin)."""
import os
import re
import subprocess
import unittest

import brharness

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "probe_bind_repeat.sh")
SHIM = ('#!/bin/sh\n'
        '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\n'
        'exit 0\n')
SHAPE = re.compile(r"^tmux-bind-repeat: (?P<problem>[^\n]+); expected bind-repeat KEY TABLE \.\.\.COMMAND\.\.\.; (?P<remedy>[^\n]+)\n$")
DUMP = '. "$0" "$@"; printf \'%s\\0\' "$SOCKET" "$KEY" "$TABLE" "$COMMAND" "$EXTRA"'


def fields(key="Left", table="resize-repeat", command="resize-pane -L 2", extra="", socket="/tmp/s.sock"):
    return ["s" + socket, "k" + key, "t" + table, "c" + command, "x" + extra]


class AdapterCase(unittest.TestCase):
    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        shim = ws.path("shim")
        os.mkdir(shim)
        with open(os.path.join(shim, "tmux"), "w") as handle:
            handle.write(SHIM)
        os.chmod(os.path.join(shim, "tmux"), 0o755)
        self.log = ws.path("tmux.argv")
        self.env = ws.env
        self.env["PATH"] = shim + os.pathsep + self.env["PATH"]
        self.env["TMUX_SHIM_LOG"] = self.log

    def run_adapter(self, args, code=None):
        argv = ["/bin/sh", "-c", DUMP, SCRIPT] + list(args) if code else ["/bin/sh", SCRIPT] + list(args)
        proc = subprocess.run(argv, env=self.env, capture_output=True, timeout=10)
        self.assertNotIn(b"TMUX", b"")  # placeholder
        return proc

    def tmux_calls(self):
        if not os.path.exists(self.log):
            return 0
        with open(self.log, "rb") as handle:
            return handle.read().count(b"\n")

    def assert_rejected(self, args, problem_fragment, leak=None):
        proc = self.run_adapter(args)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(proc.stderr.decode())
        self.assertIsNotNone(match, proc.stderr)
        self.assertIn(problem_fragment, match.group("problem"))
        self.assertEqual(self.tmux_calls(), 0)
        if leak:
            self.assertNotIn(leak, proc.stderr.decode())
        return match

    def test_valid(self):
        proc = self.run_adapter(fields())
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.tmux_calls(), 0)

    def test_valid_verbatim(self):
        cmd = 'set-option -ag @trace "a b" # $HOME \\; \n\t$(touch /tmp/nope)'
        proc = self.run_adapter(fields(command=cmd, key="M-Up"), code=True)
        self.assertEqual(proc.stdout, b"\0".join(v.encode() for v in ("/tmp/s.sock", "M-Up", "resize-repeat", cmd, "")) + b"\0")

    def test_argc(self):
        for n in (0, 1, 4, 6):
            args = fields()[:n] if n < 5 else fields() + ["y"]
            self.assert_rejected(args, "expected 5 tagged fields, got %d" % n, leak="resize-pane")

    def test_tag(self):
        self.assert_rejected(["s/k", "zLeft", "tresize-repeat", "cresize-pane -g @secret", "x"], "field 2 has tag 'z' (expected 'k')")
        self.assert_rejected(["s/k", "kLeft", "tresize-repeat", "zresize-pane -g @secret", "x"], "field 4 has tag 'z'", leak="secret")
        args = fields()
        args[0] = "/k"
        self.assert_rejected(args, "field 1 has tag '/'")
        self.assert_rejected(fields()[:4] + [""], "field 5 has tag ''")

    def test_empty(self):
        self.assert_rejected(["s", "kLeft", "tresize-repeat", "cx", "x"], "empty socket path")
        self.assert_rejected(["s/k", "k", "tresize-repeat", "cx", "x"], "empty KEY")
        self.assert_rejected(["s/k", "kLeft", "t", "cx", "x"], "empty TABLE for KEY 'Left'")
        self.assert_rejected(["s/k", "kLeft", "tresize-repeat", "c", "x"], "empty COMMAND for KEY 'Left' TABLE 'resize-repeat'")

    def test_blank(self):
        for blank in (" ", "\t", "\n", " \t\n"):
            self.assert_rejected(fields(command=blank), "blank COMMAND (length %d)" % len(blank))
            self.assert_rejected(fields(extra=blank), "unexpected extra argument after COMMAND (length %d)" % len(blank))
        self.assert_rejected(fields(extra="extra"), "unexpected extra argument after COMMAND (length 5) for KEY 'Left' TABLE 'resize-repeat'")

    def test_not_executed(self):
        marker = self.ws.path("marker")
        self.assertEqual(self.run_adapter(fields(command="touch " + marker)).returncode, 0)
        self.assert_rejected(["s/k", "kLeft", "tresize-repeat", "ctouch " + marker, "xextra"], "unexpected extra")
        self.assertFalse(os.path.exists(marker))


if __name__ == "__main__":
    unittest.main()
