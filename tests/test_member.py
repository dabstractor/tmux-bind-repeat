"""Group (member) binding tests for scripts/bind-repeat.sh (PRP P1.M2.T2.S1).

After the validators (P1.M2.T1.S1-S3) the adapter installs the repeatable member with
`tmux -N -S SOCKET bind-key -r -T TABLE -- KEY COMMAND`: COMMAND is ONE argv element (the
user's tmux command list, separators included) and is never split or re-parsed; KEY is the
S2 KEY_ARG (a literal ';' arrives as '\\;'). On bind failure tmux's stderr is discarded (its text quotes the
command) and the diagnostic names KEY, TABLE and the exit status; the entry is then proven with `list-keys -1 -T
TABLE -- KEY`. A
lone ';' COMMAND is refused first: it is a tmux command separator that unbinds the key
silently. Shim tests pin the exact argv; private-server tests (brharness) pin what tmux
3.8a lists, replacement on re-run and that unrelated entries survive.
"""

import os
import subprocess
import unittest

import brharness
from test_adapter import SHAPE, AdapterCase, SH, SCRIPT, fields

BIND_ARGV = ["-N", "-S", "/tmp/br.sock", "bind-key", "-r", "-T", "resize-repeat", "--", "Left",
             "resize-pane -L 2"]
LIST_ARGV = ["-N", "-S", "/tmp/br.sock", "list-keys", "-1", "-T", "resize-repeat", "--", "Left"]
PROBE_ARGV = ["-N", "-S", "/tmp/br.sock", "show-options", "-gv", "key-table"]
# S1's recorder, answering by COMMAND WORD ($4 of every `-N -S <socket> <command>` call): the S3 key-table
# probe; bind-key / list-keys fail on demand with the message shape of the real tmux (exit 1, one stderr line).
SHIM_MEMBER = ('#!/bin/sh\n'
               '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\n'
               'case $4 in\n'
               'show-options) printf \'%s\\n\' "${TMUX_SHIM_KEYTABLE-root}" ;;\n'
               'bind-key) [ -z "${TMUX_SHIM_BIND_FAIL:-}" ] ||'
               ' { printf \'unknown key: %s\\n\' "$TMUX_SHIM_BIND_FAIL" >&2; exit 1; } ;;\n'
               'list-keys) [ -z "${TMUX_SHIM_LIST_FAIL:-}" ] ||'
               ' { printf \'invalid key: %s\\n\' "$TMUX_SHIM_LIST_FAIL" >&2; exit 1; } ;;\n'
               'esac\n'
               'exit 0\n')
BIND_REMEDY = ("check that '%s' is a tmux key name and 'resize-repeat' is a table of your own; "
               "see the README troubleshooting table")
LIST_REMEDY = ("check that 'tmux list-keys -1 -T resize-repeat' works on this server; "
               "see the README troubleshooting table")
LONE = ("write a tmux command such as 'resize-pane -L 2', or two joined by ';', "
        "e.g. bind-repeat Left resize-repeat 'resize-pane -L 2; display-message done'")


class MemberBindingTests(AdapterCase):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.ws.path("shim"), "tmux"), "w") as handle:  # same path, still executable
            handle.write(SHIM_MEMBER)

    def assert_died(self, args, problem, remedy, words, secret=None):
        """Exit 1, empty stdout, exactly `problem` + `remedy` in the S1 diagnostic, and the command words
        ($4) of the tmux calls made, in order. `secret` must not appear in the diagnostic."""
        proc = self.run_adapter(args)
        before = len(self.tmux_argv())   # the shim log accumulates within a test
        proc = self.run_adapter(args)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(proc.stderr.decode())
        self.assertIsNotNone(match, proc.stderr)
        self.assertEqual((match.group("problem"), match.group("remedy")), (problem, remedy))
        self.assertEqual([argv[3] for argv in self.tmux_argv()[before:]], words)
        if secret is not None:
            self.assertNotIn(secret, proc.stderr.decode())
        return match

    def test_accepted_declaration_installs_the_member_then_proves_it(self):
        proc = self.run_adapter(fields())
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        calls = self.tmux_argv()
        self.assertEqual(calls[:3], [PROBE_ARGV, BIND_ARGV, LIST_ARGV])   # then P1.M2.T2.S2's dispatcher pair
        self.assertEqual([argv[3] for argv in calls[3:]], ["bind-key", "list-keys"])

    def test_command_is_one_argv_element_and_is_never_split(self):
        for command in ("resize-pane -L 2; display-message ok", "run-shell 'echo hi'", "resize-pane -D;",
                        "resize-pane -L 3;;display-message two", " ;display-message lead"):
            before = len(self.tmux_argv())   # the shim log accumulates within a test
            proc = self.run_adapter(fields(command=command))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), command)
            calls = self.tmux_argv()[before:]
            self.assertEqual((len(calls), len(calls[1])), (5, 10), command)  # probe, member pair, dispatcher pair; bind-key argv: -N -S sock bind-key -r -T T -- K C
            self.assertEqual(calls[1][9], command, command)                  # the whole string as ONE element
            self.assertEqual(calls[2], LIST_ARGV, command)
        before = len(self.tmux_argv())
        self.assertEqual(self.run_adapter(fields(socket="/tmp/br s.sock")).returncode, 0)
        self.assertEqual([argv[2] for argv in self.tmux_argv()[before:]], ["/tmp/br s.sock"] * 5)   # alias socket

    def test_key_arg_forms_reach_both_calls_after_the_separator(self):
        for key, key_arg in ((";", "\\;"), ("-", "-"), ("C-x", "C-x"), ("M-Up", "M-Up"), (",", ",")):
            before = len(self.tmux_argv())
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)
            probe, bind, proof = self.tmux_argv()[before:][:3]   # the member pair; the dispatcher pair is pinned by test_dispatcher
            self.assertEqual(bind[4:], ["-r", "-T", "resize-repeat", "--", key_arg, "resize-pane -L 2"], key)
            self.assertEqual(proof[3:], ["list-keys", "-1", "-T", "resize-repeat", "--", key_arg], key)

    def test_bind_failure_names_key_table_exit_and_remedy_without_tmux_text(self):
        # the shim's failure text embeds a secret: tmux's own message quotes the refused command, and the
        # adapter must discard it instead of forwarding it into the diagnostic
        self.env["TMUX_SHIM_BIND_FAIL"] = "unknown command: resize-pane -L 2; touch /tmp/x"
        self.assert_died(fields(key="NoSuchKey", command="resize-pane -L 2; touch /tmp/x"),
                         "cannot bind KEY 'NoSuchKey' in TABLE 'resize-repeat' (tmux exit 1)",
                         BIND_REMEDY % "NoSuchKey", ["show-options", "bind-key"], secret="/tmp/x")   # no proof call
        self.env["TMUX_SHIM_BIND_FAIL"] = "C-Nope"
        self.assert_died(fields(key="C-Nope", table="beta"),
                         "cannot bind KEY 'C-Nope' in TABLE 'beta' (tmux exit 1)",
                         BIND_REMEDY.replace("resize-repeat", "beta") % "C-Nope",
                         ["show-options", "bind-key"])

    def test_unconfirmed_binding_fails_closed(self):
        self.env["TMUX_SHIM_LIST_FAIL"] = "Left"
        self.assert_died(fields(), "cannot confirm KEY 'Left' in TABLE 'resize-repeat' after bind-key "
                                   "(tmux exit 1): invalid key: Left", LIST_REMEDY,
                         ["show-options", "bind-key", "list-keys"])

    def test_lone_separator_command_is_refused_before_any_bind(self):
        self.assert_died(fields(command=";"), "unsupported COMMAND (length 1) for KEY 'Left' TABLE "
                                              "'resize-repeat': a lone ';' is a tmux command separator and "
                                              "would unbind the key", LONE, ["show-options"])
        self.assert_rejected(fields(command=";", key="Any"), "unsupported KEY 'Any'")          # validators win
        self.assert_rejected(fields(command=";", table="root"), "reserved TABLE 'root'")     # zero tmux calls


class MemberOnServerTests(unittest.TestCase):
    """A private pinned server (P1.M1.T1) and the REAL tmux binary: what the server lists is the contract."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.env = self.ws.env   # whitelisted: the real tmux on PATH, no TMUX, private HOME

    def adapter(self, key="Left", table="alpha", command="display-message hi"):
        argv = [SH, SCRIPT] + fields(key=key, table=table, command=command, socket=self.srv.socket_path)
        return subprocess.run(argv, env=self.env, capture_output=True, timeout=10)

    def lines(self, table):
        """What tmux 3.8a lists for the whole table. The multi-row listing pads its flag and key columns
        (`bind-key    -T alpha X    cmd`); collapse each whitespace run to one space, which restores the
        compact `bind-key` form (`-1` alone would print only the table's first entry, not all of them)."""
        return [" ".join(line.split()) for line in self.srv.run("list-keys", "-T", table).stdout.splitlines()]

    def test_commands_reach_the_server_as_one_command_list(self):
        cases = (("Left", "set-option -ag @trace A; display-message hi",
                  "bind-key -r -T alpha Left set-option -ag @trace A \\; display-message hi"),
                 ("Down", "resize-pane -D;", "bind-key -r -T alpha Down resize-pane -D --"),
                 ("Up", "resize-pane -L 3;;display-message two",
                  "bind-key -r -T alpha Up resize-pane -L 3 \\; display-message two"))
        for key, command, line in cases:
            proc = self.adapter(key=key, command=command)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), command)
            self.assertIn(line, self.lines("alpha"), command)

    def test_rerun_replaces_the_entry_and_leaves_other_entries(self):
        self.srv.run("bind-key", "-T", "alpha", "--", "X", "display-message unrelated")
        self.assertEqual(self.adapter(command="set-option -ag @trace A").returncode, 0)
        self.assertEqual(sorted(self.lines("alpha")), ["bind-key -T alpha X display-message unrelated",
                                                       "bind-key -r -T alpha Left set-option -ag @trace A"])
        self.assertEqual(self.adapter(command="set-option -ag @trace B").returncode, 0)   # reload: replaces
        self.assertEqual(sorted(self.lines("alpha")), ["bind-key -T alpha X display-message unrelated",
                                                       "bind-key -r -T alpha Left set-option -ag @trace B"])
        proc = self.adapter(command=";")   # refused before tmux: the existing entry survives
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        self.assertIn("unsupported COMMAND (length 1) for KEY 'Left' TABLE 'alpha'", proc.stderr.decode())
        self.assertIn("bind-key -r -T alpha Left set-option -ag @trace B", self.lines("alpha"))

    def test_literal_keys_and_tmux_failures_on_a_real_server(self):
        self.assertEqual(self.adapter(key=";", command="display-message semi").returncode, 0)
        self.assertEqual(self.adapter(key="-", command="display-message dash").returncode, 0)
        self.assertEqual(sorted(self.lines("alpha")), ["bind-key -r -T alpha - display-message dash",
                                                       "bind-key -r -T alpha \\; display-message semi"])
        proc = self.adapter(key="C-Nope", command="display-message x")
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        self.assertEqual(proc.stderr.decode(),
                         "tmux-bind-repeat: cannot bind KEY 'C-Nope' in TABLE 'alpha' (tmux exit 1); "
                         "expected bind-repeat KEY TABLE ...COMMAND...; check that "
                         "'C-Nope' is a tmux key name and 'alpha' is a table of your own; see the README "
                         "troubleshooting table\n")
        self.assertEqual(len(self.lines("alpha")), 2)   # nothing bound for C-Nope


if __name__ == "__main__":
    unittest.main()
