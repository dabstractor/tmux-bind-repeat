"""Reload, replacement and collision tests for the config-time adapter (PRP P1.M2.T2.S3).

The adapter keeps no registry: every declaration simply runs bind-key twice more, so the
reload semantics are tmux's own (SPEC "Reload and removal"): an unchanged reload reproduces
the same two bindings per key byte for byte, a re-declaration replaces prefix[KEY] and
(TABLE, KEY) only, the last explicit bind wins until the declaration runs again, and moving
a key to another table leaves its old member entry behind. Pinned on a private server
(brharness) through the real adapter (`sh scripts/bind-repeat.sh s... k... t... c... x`) with
byte-comparable snapshots (list-keys, command aliases, session options, plus hooks), and at
the argv level with the recording shim: a reload issues the same five tmux calls again and
never unbinds, writes an option or reads anything but the key-table probe.
"""

import subprocess
import unittest
from collections import Counter

import brharness
from test_adapter import SH, SCRIPT, AdapterCase, fields
from test_dispatcher import DISPATCH_ARGV, PREFIX_LIST_ARGV
from test_member import BIND_ARGV, LIST_ARGV, PROBE_ARGV

MEMBER = "bind-key -r -T %s %s %s"                       # TABLE, KEY, COMMAND — as `list-keys -1 -T TABLE -- KEY` prints it
DISPATCHER = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client"   # KEY, TABLE — TWO spaces: no -r
CALLS = [PROBE_ARGV, BIND_ARGV, LIST_ARGV, DISPATCH_ARGV, PREFIX_LIST_ARGV]                     # one accepted declaration
DECLARATIONS = (("a", "alpha", "set-option -ag @trace A"), ("b", "alpha", "set-option -ag @trace B"),
                ("e", "beta", "set-option -ag @trace E"))                                       # never-bound keys only
TRACE_X = "set-option -ag @trace X"


def squash(line):
    """A snapshot line with runs of whitespace collapsed: the full `list-keys` listing pads its columns."""
    return " ".join(line.split())


def sections(blob):
    """Snapshot bytes -> {"<argv header>": [lines]} (brharness writes a '# <argv>' header before each section)."""
    out, name = {}, None
    for line in blob.decode("utf-8").splitlines():
        if line.startswith("# "):
            name = line[2:]
            out[name] = []
        else:
            out[name].append(line)
    return out


def diff(before, after):
    """(removed, added) snapshot lines as sorted multisets — order-insensitive, padding-preserving."""
    old, new = Counter(before.decode("utf-8").splitlines()), Counter(after.decode("utf-8").splitlines())
    return sorted((old - new).elements()), sorted((new - old).elements())


def pair(key, table, command):
    """The two lines one declaration owns: the repeatable member and the non-repeatable entry point."""
    return [MEMBER % (table, key, command), DISPATCHER % (key, table)]


def lines_for(declarations):
    """Sorted squashed lines of `pair` for every (key, table, command) declaration."""
    return sorted(squash(line) for key, table, command in declarations for line in pair(key, table, command))


def squashed(lines):
    return [squash(line) for line in lines]


class ReloadShimTests(AdapterCase):
    def test_a_reload_issues_the_same_five_calls_and_keeps_no_registry(self):
        for _ in range(3):                                            # three unchanged reloads
            before = len(self.tmux_argv())                            # the shim log accumulates within a test
            proc = self.run_adapter(fields())
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
            self.assertEqual(self.tmux_argv()[before:], CALLS)
        before = len(self.tmux_argv())                                # the same KEY moved to another table: only TABLE moves
        self.assertEqual(self.run_adapter(fields(table="beta")).returncode, 0)
        probe, bind, proof, dispatcher, prefix_proof = self.tmux_argv()[before:]
        self.assertEqual((bind[6], proof[6], dispatcher[10]), ("beta", "beta", "beta"))
        self.assertEqual((probe, prefix_proof), (PROBE_ARGV, PREFIX_LIST_ARGV))   # neither names the table
        self.assertEqual((dispatcher[:10], dispatcher[11:]), (DISPATCH_ARGV[:10], DISPATCH_ARGV[11:]))
        self.assertEqual(self.install_calls(), [])   # no unbind-key, no set-option, no registry read: probe/bind/proof only


class ReloadCase(unittest.TestCase):
    """A private pinned server and the real adapter, invoked the way the P1.M3 alias will (s k t c x fields)."""

    def server(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        return ws, srv

    def setUp(self):
        self.target = self.server()

    @staticmethod
    def start(target):
        ws, srv = target
        srv.start([], "sleep 60")
        srv.run("set-option", "-s", "-a", "command-alias", "my-alias=display-message alias-ok")   # unrelated alias
        srv.run("bind-key", "-T", "root", "--", "F9", "display-message root-F9")                  # unrelated root binding
        srv.run("bind-key", "-T", "prefix", "--", "y", "display-message user-y")                  # unrelated prefix binding
        srv.run("set-option", "-g", "status-left", "user")                                       # unrelated option
        srv.run("set-hook", "-g", "after-select-pane", "display-message hook")                   # unrelated hook

    def adapter(self, key, table, command, target=None):
        ws, srv = target or self.target
        argv = [SH, SCRIPT] + fields(key=key, table=table, command=command, socket=srv.socket_path)
        proc = subprocess.run(argv, env=ws.env, capture_output=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), (key, table, command))
        return proc

    def declare(self, declarations, target=None):
        for key, table, command in declarations:
            self.adapter(key, table, command, target)

    def state(self, target=None, srv=None):
        """The whole comparable state: the snapshot bytes (keys, aliases, options) and the global hooks."""
        srv = srv or (target or self.target)[1]
        return srv.snapshot(), srv.run("show-hooks", "-g").stdout.encode("utf-8")


class ReloadOnServerTests(ReloadCase):
    def setUp(self):
        super().setUp()
        self.start(self.target)

    def listed(self, table, key):
        return self.target[1].run("list-keys", "-1", "-T", table, "--", key).stdout.strip()

    def test_three_declarations_add_exactly_their_six_lines(self):
        before = self.state()
        self.declare(DECLARATIONS)
        removed, added = diff(before[0], self.state()[0])
        self.assertEqual(removed, [])                                    # nothing removed: the keys were unbound
        self.assertEqual(squashed(added), lines_for(DECLARATIONS))
        self.assertEqual(self.state()[1], before[1])                    # hooks untouched
        for key, table, command in DECLARATIONS:
            self.assertEqual((self.listed(table, key), self.listed("prefix", key)), tuple(pair(key, table, command)))

    def test_three_unchanged_reloads_are_byte_identical_and_a_cold_start_matches(self):
        self.declare(DECLARATIONS)
        first = self.state()
        for _ in range(3):
            self.declare(DECLARATIONS)
            self.assertEqual(self.state(), first)                       # keys, aliases, options and hooks: same bytes
        cold = self.server()
        self.start(cold)
        self.declare(DECLARATIONS, cold)                                # one pass on a fresh server
        self.assertEqual(self.state(), self.state(cold))                # identical servers, aliases and options included

    def test_changed_command_replaces_only_that_member_line(self):
        self.declare(DECLARATIONS)
        before = self.state()[0]
        self.adapter("b", "alpha", "set-option -ag @trace B2")
        removed, added = diff(before, self.state()[0])
        self.assertEqual(squashed(removed), squashed([MEMBER % ("alpha", "b", "set-option -ag @trace B")]))
        self.assertEqual(squashed(added), squashed([MEMBER % ("alpha", "b", "set-option -ag @trace B2")]))
        self.assertEqual(self.listed("alpha", "b"), MEMBER % ("alpha", "b", "set-option -ag @trace B2"))
        self.assertEqual(self.listed("prefix", "b"), DISPATCHER % ("b", "alpha"))   # re-bound, same bytes: no COMMAND inside

    def test_moving_a_key_leaves_its_old_member_entry(self):
        self.declare(DECLARATIONS)
        self.adapter("X", "alpha", TRACE_X)
        before = self.state()[0]
        self.adapter("X", "beta", TRACE_X)                              # same KEY, another table
        removed, added = diff(before, self.state()[0])
        self.assertEqual(squashed(removed), squashed([DISPATCHER % ("X", "alpha")]))
        self.assertEqual(squashed(added), lines_for([("X", "beta", TRACE_X)]))
        self.assertEqual(self.listed("prefix", "X"), DISPATCHER % ("X", "beta"))          # the last declaration wins
        self.assertEqual(self.listed("alpha", "X"), MEMBER % ("alpha", "X", TRACE_X))    # documented, not fixed (SPEC)
        self.assertEqual(self.listed("beta", "X"), MEMBER % ("beta", "X", TRACE_X))
        srv = self.target[1]                                            # the SPEC removal recipe, by hand, -q
        srv.run("unbind-key", "-q", "-T", "alpha", "X")
        srv.run("unbind-key", "-q", "-T", "prefix", "X")
        self.assertEqual(srv.run("list-keys", "-1", "-T", "prefix", "--", "X", check=False).returncode, 1)
        gone = srv.run("list-keys", "-1", "-T", "alpha", "--", "X", check=False)   # never listed() here: run() raises on exit 1
        self.assertEqual((gone.stdout.strip(), gone.returncode), ("", 1))         # gone: empty stdout, exit 1 ("unknown key: X" on stderr)
        self.assertEqual(self.listed("beta", "X"), MEMBER % ("beta", "X", TRACE_X))      # the other member stays

    def test_unrelated_state_survives_declare_reload_edit_and_move(self):
        before = self.state()
        self.declare(DECLARATIONS)
        self.declare(DECLARATIONS)                                      # one reload
        self.adapter("b", "alpha", "set-option -ag @trace B2")          # edit
        self.adapter("X", "alpha", TRACE_X)
        self.adapter("X", "beta", TRACE_X)                              # move
        after = self.state()
        old, new = sections(before[0]), sections(after[0])
        self.assertEqual((new["show-options -s command-alias"], new["show-options -g"]),
                         (old["show-options -s command-alias"], old["show-options -g"]))   # aliases and options: same bytes
        self.assertEqual(after[1], before[1])                                            # hooks: same bytes
        final = pair("a", "alpha", "set-option -ag @trace A") + pair("b", "alpha", "set-option -ag @trace B2") \
            + pair("e", "beta", "set-option -ag @trace E") + [MEMBER % ("alpha", "X", TRACE_X)] + pair("X", "beta", TRACE_X)
        removed, added = diff(before[0], after[0])
        self.assertEqual((removed, squashed(added)), ([], sorted(squash(line) for line in final)))   # exactly the final lines
        self.assertIn('command-alias[6] "my-alias=display-message alias-ok"', new["show-options -s command-alias"])
        for line in ("bind-key  -T prefix y display-message user-y", "bind-key  -T root F9 display-message root-F9"):
            self.assertIn(squash(line), {squash(entry) for entry in new["list-keys"]})
        self.assertEqual(self.target[1].run("show-options", "-gv", "status-left").stdout.strip(), "user")

    def test_explicit_later_binds_win_until_the_declaration_runs_again(self):
        self.declare(DECLARATIONS)
        clean = self.state()[0]
        srv = self.target[1]
        srv.run("bind-key", "-T", "prefix", "--", "a", "display-message", "mine")
        srv.run("bind-key", "-r", "-T", "alpha", "--", "a", "display-message", "also-mine")
        srv.run("bind-key", "-T", "root", "--", "a", "display-message", "root-a")
        self.assertEqual((self.listed("prefix", "a"), self.listed("alpha", "a")),
                         ("bind-key  -T prefix a display-message mine", "bind-key -r -T alpha a display-message also-mine"))
        self.adapter("a", "alpha", "set-option -ag @trace A")           # the user re-runs the one declaration
        self.assertEqual((self.listed("alpha", "a"), self.listed("prefix", "a")),
                         tuple(pair("a", "alpha", "set-option -ag @trace A")))
        self.assertEqual(self.listed("root", "a"), "bind-key  -T root a display-message root-a")   # never ours (BR3)
        removed, added = diff(clean, self.state()[0])
        self.assertEqual((removed, squashed(added)), ([], ["bind-key -T root a display-message root-a"]))

    def test_a_declaration_replaces_the_users_prior_binding_for_that_key_only(self):
        srv = self.target[1]
        srv.run("bind-key", "-T", "prefix", "--", "a", "display-message", "old-a")
        srv.run("bind-key", "-T", "alpha", "--", "a", "display-message", "old-a-member")
        srv.run("bind-key", "-T", "prefix", "--", "b", "display-message", "user-b")
        before = self.state()[0]
        self.adapter("a", "alpha", "set-option -ag @trace A")
        removed, added = diff(before, self.state()[0])
        self.assertEqual(squashed(removed), sorted(["bind-key -T prefix a display-message old-a",
                                                    "bind-key -T alpha a display-message old-a-member"]))
        self.assertEqual(squashed(added), lines_for([("a", "alpha", "set-option -ag @trace A")]))
        self.assertEqual(self.listed("prefix", "b"), "bind-key  -T prefix b display-message user-b")   # the neighbour stays


if __name__ == "__main__":
    unittest.main()
