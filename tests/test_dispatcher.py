"""Prefix dispatcher tests for scripts/bind-repeat.sh (PRP P1.M2.T2.S2).

After bind_member (P1.M2.T2.S1) installed TABLE[KEY], the adapter installs the
non-repeatable entry point as ONE command list:
`tmux -N -S SOCKET bind-key -T prefix -- KEY switch-client -T TABLE \\; send-keys -K \\; refresh-client`
(the separators are the argv element '\\;' — a bare ';' truncates the binding at the tmux CLI
boundary) and proves it with `list-keys -1 -T prefix -- KEY`. A failure after the member is
installed is reported as the precise partial change with the exact unbind remedy; the adapter
never unbinds. Shim tests pin the exact argv and call order; private-server tests (brharness)
pin what tmux 3.8a lists (two spaces after `bind-key` for a non-repeatable binding), replacement
on re-run, literal keys, and through a real PTY client: entry once, table becomes TABLE, a
second member repeats, no pane bytes.
"""

import os
import subprocess
import unittest

import brharness
from test_adapter import SHAPE, SH, SCRIPT, AdapterCase, fields
from test_member import BIND_ARGV, BIND_REMEDY, LIST_ARGV, PROBE_ARGV

DISPATCH_ARGV = ["-N", "-S", "/tmp/br.sock", "bind-key", "-T", "prefix", "--", "Left",
                 "switch-client", "-T", "resize-repeat", "\\;", "send-keys", "-K", "\\;", "refresh-client"]
PREFIX_LIST_ARGV = ["-N", "-S", "/tmp/br.sock", "list-keys", "-1", "-T", "prefix", "--", "Left"]
# The recorder answers by POSITION ($4 command word, then $5/$7): a member bind-key carries -r first ($5 == -r),
# the dispatcher bind-key -T first ($5 == -T); a member list-keys names TABLE at $7, the dispatcher proof 'prefix'.
# TMUX_SHIM_PREFIX_FAIL fails the dispatcher bind with the dead-socket message; TMUX_SHIM_PREFIX_LIST_FAIL its proof.
SHIM_DISPATCHER = ('#!/bin/sh\n'
                   '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\n'
                   'case "$4:$5:$7" in\n'
                   'show-options:*) printf \'%s\\n\' "${TMUX_SHIM_KEYTABLE-root}" ;;\n'
                   # a member bind-key carries -r first ($5 == -r); the dispatcher bind-key -T first ($5 == -T)
                   'bind-key:-T:*) [ -z "${TMUX_SHIM_PREFIX_FAIL:-}" ] ||'
                   ' { printf \'error connecting to %s (No such file or directory)\\n\' "$3" >&2; exit 1; } ;;\n'
                   'bind-key:*) [ -z "${TMUX_SHIM_BIND_FAIL:-}" ] ||'
                   ' { printf \'unknown key: %s\\n\' "$TMUX_SHIM_BIND_FAIL" >&2; exit 1; } ;;\n'
                   # a member list-keys names TABLE at $7; the dispatcher proof names prefix there
                   'list-keys:*:prefix) [ -z "${TMUX_SHIM_PREFIX_LIST_FAIL:-}" ] ||'
                   ' { printf \'unknown key: %s\\n\' "$TMUX_SHIM_PREFIX_LIST_FAIL" >&2; exit 1; } ;;\n'
                   'list-keys:*) [ -z "${TMUX_SHIM_LIST_FAIL:-}" ] ||'
                   ' { printf \'invalid key: %s\\n\' "$TMUX_SHIM_LIST_FAIL" >&2; exit 1; } ;;\n'
                   'esac\n'
                   'exit 0\n')
UNDO = "undo it with: tmux unbind-key -q -T '%s' '%s'; then fix the cause and run the declaration again; see the README troubleshooting table"
INSPECT = ("inspect: tmux list-keys -T prefix '%s' and tmux list-keys -T '%s' '%s'; undo it with: "
           "tmux unbind-key -q -T '%s' '%s'; see the README troubleshooting table")
LISTED = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client"   # TWO spaces: no -r


def partial(key, table, what):
    return "group binding for KEY '%s' installed in TABLE '%s'; prefix dispatcher %s" % (key, table, what)


class DispatcherBindingTests(AdapterCase):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.ws.path("shim"), "tmux"), "w") as handle:  # same path, still executable
            handle.write(SHIM_DISPATCHER)

    def words(self):
        return [argv[3] for argv in self.tmux_argv()]

    def assert_died(self, args, problem, remedy, secret=None):
        """Exit 1, empty stdout, exactly `problem` + `remedy` in the S1 diagnostic; `secret` never echoed."""
        proc = self.run_adapter(args)
        self.stderr = proc.stderr.decode()
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(self.stderr)
        self.assertIsNotNone(match, proc.stderr)
        self.assertEqual((match.group("problem"), match.group("remedy")), (problem, remedy))
        if secret is not None:
            self.assertNotIn(secret, self.stderr)
        return match

    def test_accepted_declaration_installs_the_pair_and_proves_each(self):
        proc = self.run_adapter(fields())
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.tmux_argv(), [PROBE_ARGV, BIND_ARGV, LIST_ARGV, DISPATCH_ARGV, PREFIX_LIST_ARGV])
        before = len(self.tmux_argv())
        self.assertEqual(self.run_adapter(fields(socket="/tmp/br s.sock")).returncode, 0)
        self.assertEqual([argv[2] for argv in self.tmux_argv()[before:]], ["/tmp/br s.sock"] * 5)   # alias socket

    def test_dispatcher_is_a_fixed_native_list_plus_the_table_only(self):
        tail = DISPATCH_ARGV[8:]
        for command in ("resize-pane -L 2", "switch-client -T decoy \\; send-keys -K", "refresh-client",
                        "set-option -ag @trace secret-word", "bind-key -T prefix -- Q display-message x"):
            before = len(self.tmux_argv())   # the shim log accumulates within a test
            proc = self.run_adapter(fields(command=command))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), command)
            dispatcher, proof = self.tmux_argv()[before:][3:]
            self.assertEqual((len(dispatcher), dispatcher[4:8], dispatcher[8:]), (16, ["-T", "prefix", "--", "Left"], tail), command)
            self.assertNotIn("-r", dispatcher, command)                                   # never repeatable
            self.assertFalse(any(command in element for element in dispatcher if element not in DISPATCH_ARGV),
                             command)   # beyond the fixed native list: no copy of COMMAND
            self.assertEqual(proof, PREFIX_LIST_ARGV, command)

    def test_key_and_table_arg_forms_reach_the_dispatcher_after_the_separator(self):
        for key, key_arg in ((";", "\\;"), ("-", "-"), ("C-x", "C-x"), ("M-Up", "M-Up"), (",", ",")):
            before = len(self.tmux_argv())
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
            dispatcher, proof = self.tmux_argv()[before:][3:]
            self.assertEqual(dispatcher[7], key_arg, key)
            self.assertEqual(dispatcher[10], "resize-repeat", key)
            self.assertEqual(proof[6:], ["prefix", "--", key_arg], key)
        before = len(self.tmux_argv())
        self.assertEqual(self.run_adapter(fields(table="a_b-2")).returncode, 0)
        self.assertEqual(self.tmux_argv()[before:][3][10], "a_b-2")   # the table name verbatim (BR6)

    def test_dispatcher_failure_reports_the_partial_change_with_the_remedy(self):
        self.env["TMUX_SHIM_PREFIX_FAIL"] = "1"
        self.assert_died(fields(command="resize-pane -L 2; touch /tmp/x"),
                         partial("Left", "resize-repeat", "failed (tmux exit 1): error connecting to /tmp/br.sock (No such file or directory)"),
                         UNDO % ("resize-repeat", "Left"), secret="/tmp/x")
        self.assertEqual(self.words(), ["show-options", "bind-key", "list-keys", "bind-key"])   # member pair, no prefix proof
        before = len(self.tmux_argv())
        self.assert_died(fields(key=";", table="beta"), partial(";", "beta", "failed (tmux exit 1): error connecting to /tmp/br.sock (No such file or directory)"),
                         UNDO % ("beta", ";"))
        self.assertEqual(self.words()[before:], ["show-options", "bind-key", "list-keys", "bind-key"])

    def test_unconfirmed_dispatcher_fails_closed(self):
        self.env["TMUX_SHIM_PREFIX_LIST_FAIL"] = "Left"
        self.assert_died(fields(), partial("Left", "resize-repeat", "not confirmed (tmux exit 1): unknown key: Left"),
                         INSPECT % ("Left", "resize-repeat", "Left", "resize-repeat", "Left"))
        self.assertEqual(self.words(), ["show-options", "bind-key", "list-keys", "bind-key", "list-keys"])

    def test_member_failures_never_reach_the_dispatcher(self):
        self.env["TMUX_SHIM_BIND_FAIL"] = "NoSuchKey"
        self.assert_died(fields(key="NoSuchKey"), "cannot bind KEY 'NoSuchKey' in TABLE 'resize-repeat' (tmux exit 1): unknown key: NoSuchKey",
                         BIND_REMEDY % "NoSuchKey")
        self.assertEqual(self.words(), ["show-options", "bind-key"])
        self.env.pop("TMUX_SHIM_PREFIX_FAIL", None)
        self.assert_died(fields(command=";"), "unsupported COMMAND (length 1) for KEY 'Left' TABLE 'resize-repeat': a lone ';' is a tmux command separator and would unbind the key",
                         "write a tmux command such as 'resize-pane -L 2', or two joined by ';', e.g. bind-repeat Left resize-repeat 'resize-pane -L 2; display-message done'")
        self.assertEqual(self.words()[2:], ["show-options"])   # S1's guards run first; no partial-change wording, no prefix call
        self.assertNotIn("prefix dispatcher", self.stderr)


class DispatcherOnServerTests(unittest.TestCase):
    """A private pinned server (P1.M1.T1) and the REAL tmux binary: what the server lists is the contract."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.env = self.ws.env   # whitelisted: the real tmux on PATH, no TMUX, private HOME

    def start(self, conf=()):
        self.srv.start(list(conf), "sleep 60")

    def adapter(self, key="Left", table="alpha", command="display-message hi"):
        argv = [SH, SCRIPT] + fields(key=key, table=table, command=command, socket=self.srv.socket_path)
        return subprocess.run(argv, env=self.env, capture_output=True, timeout=10)

    def line(self, table, key):
        """The one binding tmux lists for `key`. No `-1` here: while any client is
        attached, `-1` exits 0 with EMPTY output on 3.8a (the PTY test below); the
        key filter alone prints exactly the matching line, absent key -> exit 1."""
        return self.srv.run("list-keys", "-T", table, "--", key).stdout.strip()

    def test_pair_is_listed_verbatim(self):
        self.start()
        self.srv.run("bind-key", "-T", "prefix", "--", "X", "display-message keep")
        self.assertEqual(self.srv.run("list-keys", "-1", "-T", "prefix", "--", "X", check=False).returncode, 0)
        proc = self.adapter(command="set-option -ag @trace A")
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.line("alpha", "Left"), "bind-key -r -T alpha Left set-option -ag @trace A")
        self.assertEqual(self.line("prefix", "Left"), LISTED % ("Left", "alpha"))   # two spaces: not -r
        self.assertEqual(self.line("prefix", "X"), "bind-key  -T prefix X display-message keep")   # untouched

    def test_pair_is_replaced_on_rerun(self):
        self.start()
        self.srv.run("bind-key", "-T", "prefix", "--", "X", "display-message keep")
        self.assertEqual(self.adapter(command="set-option -ag @trace A").returncode, 0)
        proc = self.adapter(table="beta", command="resize-pane -D")
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.line("prefix", "Left"), LISTED % ("Left", "beta"))       # replaced
        self.assertEqual(self.line("prefix", "X"), "bind-key  -T prefix X display-message keep")   # untouched
        self.assertEqual(self.line("alpha", "Left"), "bind-key -r -T alpha Left set-option -ag @trace A")   # old member stays (S3)

    def test_dash_and_semicolon_keys_bind_both_entries(self):
        self.start()
        for key in ("-", ";"):
            proc = self.adapter(key=key, command="display-message %s" % key)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)
        self.assertEqual(self.line("prefix", "-"), LISTED % ("-", "alpha"))
        self.assertEqual(self.line("prefix", "\\;"), LISTED % ("\\;", "alpha"))
        self.assertEqual(self.srv.run("list-keys", "-1", "-T", "prefix", "--", "X", check=False).returncode, 1)   # absent → exit 1

    def test_entry_runs_once_switches_table_and_member_repeats(self):
        # ONE start: start_recorder() = start() with the raw recorder pane (start() refuses a second call).
        self.srv.start_recorder(["set -s repeat-time 400", "set -s initial-repeat-time 400"])
        for key, marker in (("a", "A"), ("b", "B")):
            proc = self.adapter(key=key, command="set-option -ag @trace %s" % marker)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)
        self.srv.run("bind-key", "-T", "root", "--", "x", "display-message root-x")
        self.assertEqual(self.srv.trace(), "")
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        self.assertEqual(self.srv.tables()[client.name], "root")
        client.send(b"\x02")            # C-b: the harness default prefix (never hard-coded by the product)
        client.wait_table("prefix")
        client.send("a")                # the entry point this item installs
        client.wait_table("alpha")      # the client is in the group: the table name, verbatim (BR6)
        self.assertEqual(self.srv.trace(), "A")   # exactly once (BR2)
        client.send("b")                # a second member repeats natively: the dispatcher is not involved
        self.assertTrue(brharness.wait_until(lambda: self.srv.trace() == "AB"))
        self.assertEqual(self.srv.tables()[client.name], "alpha")
        client.wait_table("root")       # the native repeat window closes on its own: no timer of ours
        self.assertEqual(self.srv.pane_bytes(), b"")   # nothing leaked to the pane
        self.assertNotIn("-r", self.line("prefix", "a"))   # the entry point is not repeatable
        self.assertIn("-r", self.line("alpha", "a"))       # the member is


if __name__ == "__main__":
    unittest.main()
