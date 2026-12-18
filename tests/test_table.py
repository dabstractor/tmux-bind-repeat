"""TABLE and COMMAND validation and diagnostic-format tests for scripts/bind-repeat.sh (PRP P1.M2.T1.S3).

After the KEY gate (P1.M2.T1.S2), TABLE must be a safe, user-owned table name: printable
ASCII matching ^[A-Za-z0-9_][A-Za-z0-9_-]*$ (control characters, newlines and non-ASCII
bytes are refused by length, never echoed), not one of tmux's built-in tables (root,
prefix, copy-mode, copy-mode-vi, view-mode) and not the server's effective default key
table, which is read live with `tmux -N -S SOCKET show-options -gv key-table` — the only
tmux call validation makes; an unreadable option fails closed. COMMAND is one nonblank
string (P1.M2.T1.S1 enforces it; validate_command restates it). Every rejection is the
P1.M2.T1.S1 one-line diagnostic with exit 1 and empty stdout.
"""

import os
import subprocess
import unittest

from test_adapter import SHAPE, AdapterCase, SH, SCRIPT, fields

# Like test_adapter.DUMP, but reads back the TABLE contract of this item.
DUMP_TABLE = '. "$0" "$@"; printf \'%s\\0\' "$TABLE" "$KEY_ARG" "$COMMAND"'
# Like test_adapter.SHIM, but answers the key-table probe: the shim-provided server default (exit FAIL if set).
SHIM_TABLE = ('#!/bin/sh\n'
              '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\n'
              'case "$*" in *show-options*)\n'
              '    [ -z "${TMUX_SHIM_KEYTABLE_FAIL:-}" ] || exit "$TMUX_SHIM_KEYTABLE_FAIL"\n'
              '    printf \'%s\\n\' "${TMUX_SHIM_KEYTABLE-root}" ;;\n'
              'esac\n'
              'exit 0\n')
INVALID = ("write a table name of ASCII letters, digits, '_' and '-', "
           "e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'")
OWN = "choose a table name of your own, e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'"
PROBE_ARGV = ["-N", "-S", "/tmp/br.sock", "show-options", "-gv", "key-table"]  # the key-table read on fields()' socket
PROBE_READ = "check that 'tmux show-options -gv key-table' works on this server; see the README troubleshooting table"


class TableValidationTests(AdapterCase):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.ws.path("shim"), "tmux"), "w") as handle:  # same path, still executable
            handle.write(SHIM_TABLE)

    def read_back(self, table):
        """Run the script with `table` and return TABLE, KEY_ARG, COMMAND read back NUL-terminated."""
        argv = [SH, "-c", DUMP_TABLE, SCRIPT] + fields(table=table)
        proc = subprocess.run(argv, env=self.env, capture_output=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
        return proc.stdout.decode().split("\0")

    def assert_probe_rejected(self, args, problem):
        """Like assert_rejected, but exactly one tmux call is allowed: the key-table probe on the given socket."""
        proc = self.run_adapter(args)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(proc.stderr.decode())
        self.assertIsNotNone(match, proc.stderr)
        self.assertEqual(match.group("problem"), problem)
        self.assertEqual(self.tmux_argv(), [["-N", "-S", args[0][1:], "show-options", "-gv", "key-table"]])
        return match

    def test_valid_tables_pass_through_with_one_probe(self):
        for table in ("resize-repeat", "alpha", "a", "_", "_x", "A1-b_C", "Root", "PREFIX", "root2",
                      "prefix-x", "copy-mode2", "view-mode-x"):
            before = len(self.tmux_argv())   # the shim log accumulates within a test
            proc = self.run_adapter(fields(table=table))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), table)
            calls = self.tmux_argv()[before:]   # the key-table read, then the P1.M2.T2.S1 install pair
            self.assertEqual(calls[0], PROBE_ARGV, table)
            self.assertEqual([argv[3] for argv in calls], ["show-options", "bind-key", "list-keys", "bind-key", "list-keys"], table)   # the P1.M2.T2 pair, each half proven
            self.assertEqual(self.read_back(table), [table, "Left", "resize-pane -L 2", ""], table)
        self.assertEqual(self.run_adapter(fields(table="alpha", socket="/tmp/br s.sock")).returncode, 0)
        probes = [argv for argv in self.tmux_argv() if argv[3] == "show-options"]   # the last declaration's probe
        self.assertEqual(probes[-1][:4], ["-N", "-S", "/tmp/br s.sock", "show-options"])

    def test_invalid_tables_are_rejected_by_name_before_tmux(self):
        for table in ("-x", "-", "--", "a b", "a;b", "a.b", "a/b", "a'b", "a$b", "#{x}", "a,b", "ab=", "a+b", "a\\b"):
            match = self.assert_rejected(fields(table=table, command="resize-pane -L 2; display-message secret"),
                                         "invalid TABLE '%s' for KEY 'Left': use ASCII letters, digits, '_' and '-', "
                                         "starting with a letter, digit or '_'" % table, secret="secret")
            self.assertEqual(match.group("remedy"), INVALID, table)

    def test_control_and_non_ascii_tables_are_rejected_without_echo(self):
        for table in ("\n", "a\n", "a\nb", "a\tb", "\x01", "\x7f", "é", "répéter"):
            match = self.assert_rejected(fields(table=table),
                                         "invalid TABLE (length %d) for KEY 'Left': control characters, newlines "
                                         "and non-ASCII bytes are not a table name" % len(table.encode()))
            self.assertEqual(match.group("remedy"), INVALID)
            self.assertNotIn(table, match.group("problem"), repr(table))  # never echoed; SHAPE keeps it one line
        # grep is line-oriented: each line of "a\nb" matches on its own — the case guard above is what refuses it.

    def test_builtin_tables_are_reserved_before_tmux(self):
        for table in ("root", "prefix", "copy-mode", "copy-mode-vi", "view-mode"):
            match = self.assert_rejected(fields(table=table, key="M-Up"), "reserved TABLE '%s' for KEY 'M-Up': "
                                         "built-in tmux key tables are not owned by bind-repeat" % table)
            self.assertEqual(match.group("remedy"), "choose a table name of your own, e.g. "
                                                    "bind-repeat M-Up resize-repeat 'resize-pane -L 2'")

    def test_default_key_table_is_reserved_by_a_live_read(self):
        self.env["TMUX_SHIM_KEYTABLE"] = "alpha"
        match = self.assert_probe_rejected(fields(table="alpha", socket="/tmp/br s.sock"),
                                           "reserved TABLE 'alpha' for KEY 'Left': it is this server's default key table (key-table)")
        self.assertEqual(match.group("remedy"), OWN)
        self.assertEqual(self.run_adapter(fields(table="Alpha")).returncode, 0)   # case-sensitive, verbatim
        self.env["TMUX_SHIM_KEYTABLE"] = "root"
        self.assertEqual(self.run_adapter(fields(table="alpha")).returncode, 0)   # the shim's value decides

    def test_unreadable_key_table_fails_closed(self):
        self.env["TMUX_SHIM_KEYTABLE_FAIL"] = "1"
        match = self.assert_probe_rejected(fields(table="alpha"),
                                           "cannot read the key-table option for KEY 'Left' TABLE 'alpha' (tmux exit 1)")
        self.assertEqual(match.group("remedy"), PROBE_READ)

    def test_field_protocol_and_key_rules_run_first(self):
        self.assert_rejected(fields(table="-x", command=" \t"), "blank COMMAND (length 2) for KEY 'Left'")
        self.assert_rejected(fields(table="root", extra="oops"), "unexpected extra argument after COMMAND (length 4) "
                                                                "for KEY 'Left' TABLE 'root'")
        self.assert_rejected(["s/tmp/br.sock", "k", "t-x", "cresize-pane -L 2", "x"], "empty KEY")
        self.assert_rejected(fields(key="Any", table="-x"), "unsupported KEY 'Any' for TABLE '-x'")
        self.assert_rejected(fields(key="a b", table="root"), "invalid KEY (length 3) for TABLE 'root'")

    def test_diagnostic_shape_is_final(self):
        """die(): one line on stderr, exit 1, nothing on stdout; success is silent."""
        cases = ((fields(table="root"), "reserved TABLE 'root'"), (fields(table="-x"), "invalid TABLE '-x'"),
                 (fields(table="é"), "invalid TABLE (length 2)"), (fields(command=" \t"), "blank COMMAND (length 2)"))
        for args, fragment in cases:
            proc = self.run_adapter(args)
            self.assertEqual((proc.returncode, proc.stdout), (1, b""), args)
            text = proc.stderr.decode()
            self.assertEqual(text.count("\n"), 1, args)
            match = SHAPE.match(text)
            self.assertIsNotNone(match, args)
            self.assertIn(fragment, match.group("problem"))
            self.assertNotIn("resize-pane -L 2; display-message", text)  # COMMAND text is never echoed
        proc = self.run_adapter(fields(table="beta", command="set-option -ag @secret X"))
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertNotIn(b"secret", proc.stdout + proc.stderr)  # bind-key argv carries COMMAND; diagnostics never do


if __name__ == "__main__":
    unittest.main()
