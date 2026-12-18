"""Adapter argument-protocol tests for scripts/bind-repeat.sh (PRP P1.M2.T1.S1).

Runs the config-time adapter directly with the five tagged alias fields
(s<socket> k<key> t<table> c<command> x<extra>) and a PATH-shim tmux that only
records its argv. Pins: exactly five fields, fixed tag prefixes, one-character
strip, empty socket/KEY/TABLE refused, empty or blank-only COMMAND refused, any
nonempty EXTRA refused; every rejection is
"tmux-bind-repeat: <problem>; expected bind-repeat KEY TABLE ...COMMAND...; <remedy>"
on stderr with exit 1 and ZERO tmux calls; COMMAND text is never echoed or
executed; valid fields arrive verbatim in SOCKET/KEY/TABLE/COMMAND/EXTRA.
"""

import os
import re
import subprocess
import unittest

import brharness

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "bind-repeat.sh")
SH = "/bin/sh"
# Records every invocation (one line per call, argv NUL-separated) and does nothing else.
SHIM = '#!/bin/sh\n{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\nexit 0\n'
# ". FILE ARGS" runs the script with the fields as "$@"; its variables stay set in this shell.
DUMP = '. "$0" "$@"; printf \'%s\\0\' "$SOCKET" "$KEY" "$TABLE" "$COMMAND" "$EXTRA"'
# The only tmux call the P1.M2.T1.S3 validators may make: reading the server's default key table.
PROBE = ["-N", "-S", None, "show-options", "-gv", "key-table"]
# The P1.M2.T2.S1 install calls that follow the probe for an accepted declaration.
INSTALL = ("bind-key", "list-keys")
SHAPE = re.compile(
    r"^tmux-bind-repeat: (?P<problem>[^\n]+); "
    r"expected bind-repeat KEY TABLE \.\.\.COMMAND\.\.\.; (?P<remedy>[^\n]+)\n$"
)
ALIAS_REMEDY = ("check the bind-repeat command alias: it must run the adapter as "
                "s<socket> k<key> t<table> c<command> x<extra>")


def fields(key="Left", table="resize-repeat", command="resize-pane -L 2", extra="", socket="/tmp/br.sock"):
    """The five tagged fields in alias order: what #{q:...} hands the adapter for bind-repeat KEY TABLE COMMAND."""
    return ["s" + socket, "k" + key, "t" + table, "c" + command, "x" + extra]


class AdapterCase(unittest.TestCase):
    """Private workspace + tmux shim first on PATH; nothing here can reach a real tmux server."""

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        shim_dir = ws.path("shim")
        os.mkdir(shim_dir)
        shim = os.path.join(shim_dir, "tmux")
        with open(shim, "w") as handle:
            handle.write(SHIM)
        os.chmod(shim, 0o755)
        self.log = ws.path("tmux.argv")
        self.env = ws.env  # whitelist copy: no TMUX, PATH=/usr/bin:/bin, private HOME
        self.env["PATH"] = shim_dir + os.pathsep + self.env["PATH"]
        self.env["TMUX_SHIM_LOG"] = self.log

    def run_adapter(self, args, dump=False):
        if dump:
            argv = [SH, "-c", DUMP, SCRIPT] + list(args)
        else:
            argv = [SH, SCRIPT] + list(args)
        return subprocess.run(argv, env=self.env, capture_output=True, timeout=10)

    def tmux_calls(self):
        if not os.path.exists(self.log):
            return 0
        with open(self.log, "rb") as handle:
            return handle.read().count(b"\n")

    def tmux_argv(self):
        """Every tmux invocation as a list of argv lists (NUL-separated in the shim log)."""
        if not os.path.exists(self.log):
            return []
        with open(self.log, "rb") as handle:
            return [line.rstrip(b"\0").decode("utf-8", "surrogateescape").split("\0")
                    for line in handle.read().split(b"\n") if line]

    def other_calls(self):
        """tmux invocations other than PROBE (P1.M2.T1.S3 reads the server's default key table)."""
        return [argv for argv in self.tmux_argv()
                if not (len(argv) == 6 and argv[:2] == PROBE[:2] and argv[3:] == PROBE[3:])]

    def install_calls(self):
        """tmux invocations that are neither the probe nor a P1.M2.T2 install call (bind-key, list-keys)."""
        return [argv for argv in self.other_calls() if len(argv) < 4 or argv[3] not in INSTALL]

    def assert_rejected(self, args, problem_fragment, secret=None):
        """Exit 1, empty stdout, the three-segment diagnostic with `problem_fragment`, zero tmux calls, and
        (when `secret` is given) the command text nowhere in the message."""
        proc = self.run_adapter(args)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(proc.stderr.decode())
        self.assertIsNotNone(match, proc.stderr)
        self.assertIn(problem_fragment, match.group("problem"))
        self.assertEqual(self.other_calls(), [], "rejected input reached tmux")
        if secret is not None:
            self.assertNotIn(secret, proc.stderr.decode())
        return match


class FieldProtocolTests(AdapterCase):
    def test_valid_fields_exit_zero_silently(self):
        for args in (fields(),
                     fields(key="M-Up", table="beta", command="set-option -ag @trace B"),
                     fields(command="resize-pane -L 2; display-message ok", socket="/tmp/br s.sock")):
            proc = self.run_adapter(args)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), args)
        self.assertEqual(self.install_calls(), [])  # the probe, then the P1.M2.T2.S1 install calls, nothing else

    def test_valid_fields_are_set_verbatim(self):
        never = self.ws.path("never-created")
        command = 'set-option -ag @trace "a b" # $HOME \\; \n\t$(touch ' + never + ")"
        proc = self.run_adapter(fields(command=command, key="M-Up", socket="/tmp/br s.sock"), dump=True)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
        expected = ["/tmp/br s.sock", "M-Up", "resize-repeat", command, ""]
        self.assertEqual(proc.stdout, b"\0".join(value.encode() for value in expected) + b"\0")
        self.assertFalse(os.path.exists(never))

    def test_argument_count_must_be_five(self):
        five = fields()
        for count, args in ((0, []), (1, five[:1]), (4, five[:4]), (6, five + ["y"]),
                            (7, five[:4] + ["c", "c", "x"])):
            match = self.assert_rejected(args, "expected 5 tagged fields, got %d" % count, secret="resize-pane")
            self.assertEqual(match.group("remedy"), ALIAS_REMEDY)

    def test_unknown_or_missing_tag(self):
        for position, letter, replacement in ((1, "s", "/tmp/br.sock"), (2, "k", "zLeft"), (3, "t", ""),
                                              (4, "c", "zresize-pane -g @secret"), (5, "x", "")):
            args = fields()
            args[position - 1] = replacement
            fragment = "field %d has tag '%s' (expected '%s')" % (position, replacement[:1], letter)
            match = self.assert_rejected(args, fragment, secret="secret")
            self.assertEqual(match.group("remedy"), ALIAS_REMEDY)
        self.assert_rejected(fields()[:4] + ["X"], "field 5 has tag 'X' (expected 'x')")

    def test_empty_socket_key_table(self):
        self.assert_rejected(["s", "kLeft", "tresize-repeat", "cresize-pane -L 2", "x"], "empty socket path")
        self.assert_rejected(["s/tmp/br.sock", "k", "tresize-repeat", "cresize-pane -L 2", "x"], "empty KEY")
        match = self.assert_rejected(["s/tmp/br.sock", "kLeft", "t", "cresize-pane -L 2", "x"],
                                     "empty TABLE for KEY 'Left'")
        self.assertNotIn("resize-pane", match.group("problem"))  # the remedy's fixed example mentions it

    def test_empty_command(self):
        match = self.assert_rejected(["s/tmp/br.sock", "kLeft", "tresize-repeat", "c", "x"],
                                     "empty COMMAND for KEY 'Left' TABLE 'resize-repeat'")
        self.assertEqual(match.group("remedy"), "bind-repeat needs one tmux command string, "
                                                "e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'")

    def test_blank_command(self):
        for blank in (" ", "\t", "\n", " \t\n"):
            self.assert_rejected(fields(command=blank), "blank COMMAND (length %d) for KEY 'Left'" % len(blank))
        self.assert_rejected(fields(command=" \t", key=";", table="a b"),
                             "blank COMMAND (length 2) for KEY ';' TABLE 'a b'")

    def test_nonempty_extra(self):
        for extra in ("extra", " ", "\t\n"):
            self.assert_rejected(fields(extra=extra), "unexpected extra argument after COMMAND (length %d) "
                                 "for KEY 'Left' TABLE 'resize-repeat'" % len(extra), secret="resize-pane")

    def test_command_text_is_never_executed(self):
        marker = self.ws.path("never-created")
        # rejections first so their strict whole-log check (assert_rejected) sees a fresh shim log; the accepted
        # declaration (probe, bind-key, list-keys) runs last and is checked with install_calls() below.
        self.assert_rejected(fields(command="touch " + marker, extra="oops"), "unexpected extra argument")
        self.assert_rejected(["/tmp/br.sock", "kLeft", "tresize-repeat", "ctouch " + marker, "x"],
                             "field 1 has tag '/' (expected 's')")
        self.assertEqual(self.run_adapter(fields(command="touch " + marker)).returncode, 0)  # installed later, not run
        self.assertFalse(os.path.exists(marker))
        self.assertEqual(self.install_calls(), [])  # the probe and the P1.M2.T2.S1 install calls only


if __name__ == "__main__":
    unittest.main()
