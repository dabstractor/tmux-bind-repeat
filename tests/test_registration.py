"""Registration tests for bind_repeat.tmux, the executable entry point (PRP P1.M3.T1.S1).

P1.M3.T1.S1 pins step 1 of the SPEC's registration order: the entry resolves its plugin
directory from its own path (physical, spaces safe, independent of $PWD and $HOME) and the
invoking server from the SOCKET,PID,COUNT triple tmux exports as $TMUX to run-shell jobs
(where both TPM and the README's run-shell recipe run it). Without a usable context it fails
closed with one "tmux-bind-repeat:" line on stderr and exit 1 BEFORE any tmux call, which a
recording PATH shim proves. Loaded for real on a private server (brharness) from a checkout
whose path contains spaces, through both README recipes, it is silent, binds nothing (BR1) and
every tmux call it makes — none yet; P1.M3.T1.S2 adds the gate — names the invoking socket.
source-file of the entry installs nothing: it is a program, not configuration.

P1.M3.T1.S2 adds the gate: MIN_SUPPORTED='3.8' compared as an integer tuple, then five context-free
read-only checks (command-alias array, #{q:}, run-shell arguments, #{q:N} escaping with -E). Any
refusal is one stderr line mirrored into the message line, exit 1, and happens before any set-option
or bind-key. The shims are gate-aware: direct execution answers from scripted files; the server-side
shim delegates only read-only calls on the owned socket.

P1.M3.T2.S1 adds scan_alias after the gate: the listing's indices (one sed pass), the ownership record
(show-options -sv, a server option), one raw -sv per index, then ALIAS_STATE/ALIAS_INDEX/ALIAS_MATCHES/FREE_INDEX.
Read-only; the exact call sequence of a successful load is gate_calls + scan_calls. Fixtures unset every listed
index first because `set -s -u command-alias` restores tmux's six built-in aliases.
"""

import glob
import hashlib
import os
import re
import shlex
import shutil
import stat
import subprocess
import tempfile
import unittest

import brharness
from test_adapter import AdapterCase

ROOT = str(brharness.REPO_ROOT)
ENTRY = os.path.join(ROOT, brharness.ENTRY_POINT)
SH = "/bin/sh"
UNSET = "tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-shell\n"
MALFORMED = "tmux-bind-repeat: no tmux server context (TMUX is malformed); load this file with TPM or run-shell\n"
BASHISMS = re.compile(r"\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//")
# Runs the entry with $0 = ARGV0 and, at shell exit (even after the entry's own exit), dumps the resolved values
# and issues one real t call through the shim. Concatenation only: '%' formatting would collapse ${TMUX%%,*}.
DUMP = 'trap \'printf "%s\\0%s" "${PLUGIN_DIR-}" "${SOCKET-}"; t display-message -p probe 1>&2\' 0; . "$0"'
MALFORMED_TRIPLES = (",", ",1,0", "abc", "abc,1", "abc,1,", "a,,0", "a,b,c,d")

MIN = "3.8"
VERSION = "tmux-bind-repeat: tmux %s is not supported (need >= 3.8)\n"
UNDETERMINED = "tmux-bind-repeat: cannot determine the tmux version (tmux -V printed '%s'); tmux >= 3.8 is required\n"
NO_ALIAS_OPTION = "tmux-bind-repeat: tmux 3.8a has no 'command-alias' array option; tmux >= 3.8 is required\n"
NO_Q = "tmux-bind-repeat: tmux 3.8a does not know the #{q:} shell escape; tmux >= 3.8 is required\n"
NO_ARGS = "tmux-bind-repeat: tmux 3.8a does not pass arguments to run-shell; tmux >= 3.8 is required\n"
NO_ESCAPE = "tmux-bind-repeat: tmux 3.8a does not accept run-shell -E with escaped arguments; tmux >= 3.8 is required\n"
READ_ONLY = {"-V", "show-options", "display-message", "run-shell"}   # the only command words the gate may issue
PROBE = ["display-message", "-p", "probe"]
# Logs every call, then answers command word $4 from <answers>/$4.out (printed) and $4.rc (exit status); a
# `show-options -sv NAME` is answered from <answers>/$4$6.out when that file exists (the $4.out fallback otherwise);
# else exit 0. A "display-message -l" refusal mirror is never answered: a real display-message -l with no attached
# client is silent, and the refusal and failed-check tests need that stdout to stay empty. The scripted answers serve
# the gate's -p checks; DUMP's trap probe redirects its own stdout, so its answer never pollutes the dumped values.
GATE_SHIM = ('#!/bin/sh\n'
             '{{ printf \'%s\\0\' "$@"; printf \'\\n\'; }} >> "{log}"\n'
             'cmd=${{4-}}\n'
             'out="{answers}/$cmd.out"\n'
             '[ "${{5-}}" != "-sv" ] && [ "${{5-}}" != "-gv" ] || [ ! -f "{answers}/$cmd${{6-}}.out" ] || out="{answers}/$cmd${{6-}}.out"\n'
             '[ ! -f "$out" ] || [ "${{5-}}" = "-l" ] || printf \'%s\\n\' "$(cat "$out")"\n'
             '[ ! -f "{answers}/$cmd.rc" ] || exit "$(cat "{answers}/$cmd.rc")"\n'
             'exit 0\n')


def gate_calls(socket):
    """The guard's read, then the gate's exact five server calls, in order: the complete read-only sequence (no set/bind)."""
    head = ["-N", "-S", socket]
    return [head + GUARD_READ,
            head + ["-V"],
            head + ["show-options", "-s", "command-alias"],
            head + ["display-message", "-p", "#{q:pid}"],
            head + ["run-shell", 'test "#{1}" = x', "x"],
            head + ["run-shell", "-E", 'printf %s "#{q:1}"', "a b"]]


SCAN_RECORD = ("@_bind_repeat_alias", "@_bind_repeat_slot")   # the ownership record: SERVER options (SPEC step 3)
SCAN_FIELDS = ("state", "index", "free", "record_alias", "record_slot", "matches")
# Dot-sources the entry (S1's DUMP pattern): at shell exit, even after the entry's own exit, prints the scan's globals.
SCAN_DUMP = ('trap \'printf "%s\\n" "${ALIAS_STATE-}" "${ALIAS_INDEX-}" "${FREE_INDEX-}" '
             '"${RECORD_ALIAS-}" "${RECORD_SLOT-}" "${ALIAS_MATCHES-}"\' 0; . "$0"')
OWNED_VALUE = 'bind-repeat=run-shell -E "sh /p a/h.sh s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"'


def array_indices(listing):
    """Indices present in a `show-options -s command-alias` listing: the same prefix the entry's sed reads."""
    return [int(m) for m in re.findall(r"(?m)^command-alias\[(\d+)\] ", listing)]


def scan_calls(socket, indices):
    """scan_alias's exact server calls: the listing, the two record reads, then one -sv per array index (listing order)."""
    head = ["-N", "-S", socket, "show-options"]
    reads = [head + ["-s", "command-alias"], head + ["-sv", "@_bind_repeat_alias"], head + ["-sv", "@_bind_repeat_slot"]]
    return reads + [head + ["-sv", "command-alias[%d]" % n] for n in indices]


DELEGATED = ("show-options", "display-message", "run-shell", "set-option", "bind-key", "list-keys", "source-file")
#   the entry's writes and the adapter job's bind-key/list-keys reach the owned server through the shim; the exact
#   call-sequence assertions still catch any call the entry should not make. source-file reaches the OWNED server:
#   the declarations file is parsed for real; the adapter jobs it runs go through this shim too
FOREIGN = "tmux-bind-repeat: command alias bind-repeat at command-alias[%d] was not installed by this checkout (it does not match the ownership record); remove it or rename yours"
AMBIGUOUS = "tmux-bind-repeat: command alias bind-repeat is declared more than once (at %s); tmux would run only the lowest; remove every entry but one, then reload"
CHANGED = "tmux-bind-repeat: the command alias at command-alias[%d] changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload"
REFUSALS = ("foreign", "ambiguous", "changed")   # scan states that exit 1 after clear_ready, writing nothing else
FILE_OPTION = "@bind-repeat-file"   # a GLOBAL SESSION option (SPEC Public interface); READY is a server option
FILE_READ = ["show-options", "-gv", FILE_OPTION]   # load_file reads it exactly once per invocation, after the alias
NOT_ABSOLUTE = "tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: %s"
NOT_READABLE = "tmux-bind-repeat: @bind-repeat-file is not a readable file: %s; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only"
SOURCING = "@_bind_repeat_sourcing"   # the recursion flag (G11): a GLOBAL SESSION option — a job inside a sourced file reads it with -gv (probed)
GUARD_READ = ["show-options", "-gv", SOURCING]   # the FIRST server call of every load: the guard at the top of the entry
GUARD_SET = ["set-option", "-g", SOURCING, "1"]
GUARD_UNSET = ["set-option", "-gu", SOURCING]
RECURSION = "tmux-bind-repeat: declarations file must not load the plugin or TPM"
SOURCE_FAILED = "tmux-bind-repeat: failed to source %s: %s"   # (file, first line of what source-file reported)
HELPER = "scripts/bind-repeat.sh"


def refusal(result):
    """The entry's exact refusal line for a refused scan: the state's message with its slot(s) filled in (never the value)."""
    if result["state"] == "ambiguous":
        return AMBIGUOUS % " and ".join("command-alias[%s]" % n for n in result["matches"].split())
    return (FOREIGN if result["state"] == "foreign" else CHANGED) % int(result["index"])


def mirror_call(text):
    """gate_fail's message-line mirror (TPM discards stderr)."""
    return ["display-message", "-l", text]


def alias_value(helper):
    """The entry's ALIAS_VALUE for HELPER: the physical helper path single-quoted inside the tmux double-quoted
    string; #{q:…} stays literal (tmux expands them, each alias argument shell-quoted, when the alias runs)."""
    return "bind-repeat=run-shell -E \"sh '" + helper + "' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""


READY = "@bind-repeat-ready"
CLEAR_READY = ["set-option", "-s", "-u", READY]   # what clear_ready issues (one t call)


def confirm_calls(socket, slot):
    """confirm_alias's exact reads, in order: the alias, the record pair, readiness."""
    head = ["-N", "-S", socket]
    return [head + ["show-options", "-sv", "command-alias[%d]" % slot],
            head + ["show-options", "-sv", SCAN_RECORD[0]],
            head + ["show-options", "-sv", SCAN_RECORD[1]],
            head + ["show-options", "-sv", READY]]


def write_calls(socket, slot, value):
    """The entry's claim: ONE command list (alias, record, readiness — one client, one log line) then the read-backs."""
    head = ["-N", "-S", socket]
    return [head + ["set-option", "-s", "command-alias[%d]" % slot, value, ";",
                    "set-option", "-s", SCAN_RECORD[0], value, ";",
                    "set-option", "-s", SCAN_RECORD[1], str(slot), ";",
                    "set-option", "-s", READY, "1"]] + confirm_calls(socket, slot)


def read_log(path):
    """Shim log -> list of argv lists (NUL-separated fields, one call per line); [] when no call was made."""
    if not os.path.exists(path):
        return []
    with open(path, "rb") as handle:
        return [line.rstrip(b"\0").decode("utf-8", "surrogateescape").split("\0")
                for line in handle.read().split(b"\n") if line]


class EntryFileTests(unittest.TestCase):
    def test_bind_repeat_tmux_is_the_only_root_tmux_file_and_a_posix_sh_program(self):
        self.assertEqual([os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "*.tmux"))],
                         [brharness.ENTRY_POINT])   # TPM executes every root-level *.tmux: exactly one may exist
        with open(ENTRY, "rb") as handle:
            self.assertEqual(handle.readline(), b"#!/bin/sh\n")
        self.assertTrue(os.access(ENTRY, os.X_OK), oct(stat.S_IMODE(os.stat(ENTRY).st_mode)))
        self.assertEqual(subprocess.run([SH, "-n", ENTRY], capture_output=True).returncode, 0)
        with open(ENTRY, encoding="utf-8") as handle:
            code = "".join(line for line in handle if not line.lstrip().startswith("#"))
        self.assertIsNone(BASHISMS.search(code), BASHISMS.search(code))


class GateCase(AdapterCase):
    """AdapterCase with the shim replaced by GATE_SHIM: a test scripts what the server answers."""

    def setUp(self):
        super().setUp()
        self.answers = self.ws.path("answers")
        os.mkdir(self.answers)
        with open(self.ws.path("shim", "tmux"), "w", encoding="utf-8") as handle:
            handle.write(GATE_SHIM.format(log=self.log, answers=self.answers))
        self.answer("-V", out="3.8a")                # a passing server by default
        self.answer("display-message", out="4242")   # #{q:pid}: any nonempty answer passes the q: check
        self.answer("run-shell", out="a\\ b")         # the -E escape check compares stdout exactly
        self.answer_option(FILE_OPTION)              # load_file's read: an unset @bind-repeat-file — the alias alone

    def answer(self, cmd, out=None, rc=None):
        for ext, value in (("out", out), ("rc", rc)):
            if value is not None:
                with open(os.path.join(self.answers, cmd + "." + ext), "w", encoding="utf-8") as handle:
                    handle.write(str(value) + "\n")

    def answer_confirm(self):
        """What confirm_alias must read back after a claim: the record slot and readiness ('1'). The scan reads the same
        files first — harmless: a record without an entry classifies as none (S1)."""
        for name in (SCAN_RECORD[1], READY):
            with open(os.path.join(self.answers, "show-options" + name + ".out"), "w", encoding="utf-8") as handle:
                handle.write("1\n")

    def answer_option(self, name, out=""):
        """A per-option answer for -sv/-gv reads (the shim consults answers/<cmd><name>.out only for those)."""
        with open(os.path.join(self.answers, "show-options" + name + ".out"), "w", encoding="utf-8") as handle:
            handle.write(out + "\n")

    def reset_log(self):
        if os.path.exists(self.log):
            os.remove(self.log)

    def run_entry(self, tmux="<unset>", argv0=None):
        """The real file as a program (exec bit + shebang, as TPM and run-shell run it) in the whitelist env (== env -u TMUX)."""
        env = dict(self.env)
        if tmux != "<unset>":
            env["TMUX"] = tmux
        if argv0 is None:
            argv = [ENTRY]
        else:   # the script text as the command with $0 forced: a path whose directory cannot be entered
            with open(ENTRY, encoding="utf-8") as handle:
                argv = [SH, "-c", handle.read(), argv0]
        return subprocess.run(argv, env=env, cwd=self.ws.root, capture_output=True, timeout=10)

    def assert_fails_closed(self, proc, message):
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (1, b"", message.encode("utf-8")))
        self.assertEqual(self.tmux_argv(), [])   # the diagnostic came BEFORE any tmux call

    def assert_calls(self, expected):
        self.assertEqual(self.tmux_argv(), expected)   # argv lists include the -N -S socket prefix


class ContextTests(GateCase):
    """Direct execution with the recording tmux shim first on PATH: no server, no socket, nothing to reach."""

    def test_direct_execution_without_tmux_fails_closed_before_any_tmux_call(self):
        self.assert_fails_closed(self.run_entry(), UNSET)
        self.assert_fails_closed(self.run_entry(tmux=""), UNSET)

    def test_malformed_tmux_triples_fail_closed(self):
        for tmux in MALFORMED_TRIPLES:
            with self.subTest(TMUX=tmux):
                if os.path.exists(self.log):
                    os.remove(self.log)
                self.assert_fails_closed(self.run_entry(tmux=tmux), MALFORMED)

    def test_a_valid_triple_is_accepted_silently_and_names_only_that_socket(self):
        self.answer("show-options", out=alias_value(os.path.realpath(os.path.join(ROOT, HELPER))))   # the confirm read is answered
        self.answer_confirm()
        for socket in ("abc", self.ws.path("s ocket.sock")):
            with self.subTest(socket=socket):
                self.reset_log()
                proc = self.run_entry(tmux=socket + ",603788,0")
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                self.assert_calls(gate_calls(socket) + scan_calls(socket, [])
                                  + write_calls(socket, 1, alias_value(os.path.realpath(os.path.join(ROOT, HELPER))))
                                  + [["-N", "-S", socket] + FILE_READ])

    def test_unresolvable_plugin_directory_fails_closed(self):
        proc = self.run_entry(tmux="abc,1,0", argv0="/etc/passwd/bind_repeat.tmux")
        self.assertEqual((proc.returncode, proc.stdout), (1, b""))
        self.assertTrue(proc.stderr.endswith(  # the shell prints its own cd error line first
            b"tmux-bind-repeat: cannot resolve the plugin directory from '/etc/passwd/bind_repeat.tmux' "
            b"(keep bind_repeat.tmux next to scripts/)\n"), proc.stderr)
        self.assertEqual(self.tmux_argv(), [])

    def test_a_directory_without_the_adapter_fails_closed(self):
        lone = self.ws.path("lone plugin")
        os.mkdir(lone)
        shutil.copy(ENTRY, lone)   # copy keeps the mode: the exec bit is there, the plugin is not whole
        proc = subprocess.run([os.path.join(lone, brharness.ENTRY_POINT)], env=dict(self.env, TMUX="abc,1,0"),
                              cwd="/", capture_output=True, timeout=10)
        self.assert_fails_closed(proc, "tmux-bind-repeat: plugin directory '%s' has no scripts/bind-repeat.sh; "
                                       "keep the checkout together and load it by its own path\n" % os.path.realpath(lone))

    def dump(self, entry, tmux):
        self.answer("show-options",   # the entry's confirm read is answered (PLUGIN_DIR = the entry's physical directory)
                    out=alias_value(os.path.realpath(os.path.join(os.path.dirname(entry), HELPER))))
        self.answer_confirm()
        proc = subprocess.run([SH, "-c", DUMP, entry], env=dict(self.env, TMUX=tmux), cwd="/",
                              capture_output=True, timeout=10)
        self.assertEqual(proc.stdout.count(b"\0"), 1, proc.stderr)
        return proc.stdout.decode("utf-8", "surrogateescape").rstrip("\n").split("\0")

    def test_resolution_uses_the_executable_not_cwd_and_the_socket_before_the_first_comma(self):
        checkout = self.ws.checkout()                 # a path with spaces under a private root
        linked = self.ws.path("linked")               # a directory symlink: resolved to the physical target
        os.symlink(checkout, linked)
        for entry, directory in ((ENTRY, ROOT),
                                 (os.path.join(checkout, brharness.ENTRY_POINT), checkout),
                                 (os.path.join(linked, brharness.ENTRY_POINT), checkout)):
            with self.subTest(entry=entry):
                if os.path.exists(self.log):
                    os.remove(self.log)
                socket = self.ws.path("s ocket.sock")
                plugin_dir, resolved = self.dump(entry, socket + ",603788,0")   # cwd=/ : $PWD is irrelevant
                self.assertEqual((plugin_dir, resolved), (os.path.realpath(directory), socket))
                expected = (gate_calls(socket) + scan_calls(socket, [])
                            + write_calls(socket, 1, alias_value(os.path.realpath(os.path.join(os.path.dirname(entry), HELPER))))
                            + [["-N", "-S", socket] + FILE_READ])
                self.assertEqual(self.tmux_argv(), expected + [["-N", "-S", socket] + PROBE])   # gate, scan, the claim, then the trap's probe


class RegistrationCase(unittest.TestCase):
    """A private pinned server whose run-shell jobs see a recording tmux shim first on PATH, plus a spaced-path
    checkout of the repository (the entry included, exec bit preserved). Reused by the P1.M4.T2 suites."""

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        self.real_tmux = shutil.which("tmux", path=ws.env["PATH"])   # before the shim dir is prepended below
        shim_dir = ws.path("shim")
        os.mkdir(shim_dir)
        self.shim = os.path.join(shim_dir, "tmux")
        self.log = ws.path("tmux.argv")
        self.install_shim(None)   # log path baked in: jobs carry no extra env
        env = ws.env
        env["PATH"] = shim_dir + os.pathsep + env["PATH"]
        self.srv = brharness.Server(ws.socket_path, env=env, root=ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()

    def install_shim(self, version=None, refuse=None, corrupt=None):
        """Server-side shim. version=None: delegate ONLY the listed command words (DELEGATED) issued with
        -N -S <owned socket> to the real tmux; a version string: answer -V with `tmux <version>`, nothing else.
        refuse: an option name — any invocation whose argv contains it is logged and exits 1 without reaching tmux
        (a refused claim: the whole command list). corrupt: an option name — `show-options -sv NAME` is logged and
        answered 'stale' without reaching tmux (a read-back that does not match). Everything is logged."""
        prefix = ['#!/bin/sh\n', '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "' + self.log + '"\n']
        if version is None:
            owned = '"-N -S ' + self.ws.socket_path + ' %s"'
            pattern = "|".join(owned % word for word in DELEGATED)
            guard = ""
            if refuse is not None:
                guard += 'case " $* " in *" ' + shlex.quote(refuse) + ' "*) exit 1 ;; esac; '
            if corrupt is not None:
                guard += 'case "${5-} ${6-}" in "-sv ' + shlex.quote(corrupt) + '") printf \'stale\\n\'; exit 0 ;; esac; '
            lines = prefix + ['case "$1 $2 $3 $4" in "-N -S ' + self.ws.socket_path + ' -V"|' + pattern
                              + ') ' + guard + 'exec ' + self.real_tmux + ' "$@" ;; esac\n', 'exit 0\n']
        else:
            lines = prefix + ['case " $* " in *" -V "*) printf \'tmux %s\\n\' ' + shlex.quote(version) + ' ;; esac\n',
                              'exit 0\n']
        with open(self.shim, "w", encoding="utf-8") as handle:
            handle.write("".join(lines))
        os.chmod(self.shim, 0o755)

    def value(self):
        """ALIAS_VALUE as the entry computes it for this suite's checkout (PLUGIN_DIR is a physical path)."""
        return alias_value(os.path.realpath(os.path.join(self.checkout, HELPER)))

    def calls(self):
        return read_log(self.log)

    def keys(self):
        return self.srv.snapshot("keys")

    def assert_only_invoking_socket(self):
        for argv in self.calls():   # the "never a default server" oracle: every call names the owned socket
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)


class LoadTests(RegistrationCase):
    def test_tpm_recipe_from_the_spaced_checkout_binds_nothing_and_never_a_default_server(self):
        before = self.keys()
        result = self.srv.load_entrypoint("tpm", self.checkout)   # executed by the mimic, output discarded
        self.assertEqual((result["recipe"], result["stdout"]), ("tpm", ""))
        self.assertEqual(self.keys(), before)                     # BR1: registering the plugin binds nothing
        self.assert_only_invoking_socket()

    def test_explicit_recipe_is_silent_and_binds_nothing(self):
        before = self.keys()
        result = self.srv.load_entrypoint("explicit", self.checkout)   # synchronous; a nonzero exit raises
        self.assertEqual((result["stdout"], result["stderr"]), ("", ""))   # no output on successful load
        self.assertEqual(self.keys(), before)
        self.assert_only_invoking_socket()

    def test_source_file_of_the_entry_installs_nothing(self):
        before = self.keys()
        cp = self.srv.run("source-file", os.path.join(self.checkout, brharness.ENTRY_POINT), check=False)
        self.assertNotEqual(cp.returncode, 0)   # tmux parses it as configuration: unknown commands, nothing installed
        self.assertEqual(self.keys(), before)
        self.assertEqual(self.calls(), [])


class GateTests(GateCase):
    """Direct execution with scripted answers: no server, no socket, nothing to reach."""

    def mirror(self, text):
        return ["display-message", "-l", text.rstrip("\n")]

    def test_older_tmux_is_refused_before_any_binding(self):
        for reported in ("3.4", "3.7c"):
            with self.subTest(reported=reported):
                self.reset_log()
                self.answer("-V", out=reported)
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, (VERSION % reported).encode("utf-8"))
                self.assert_calls([["-N", "-S", "abc"] + GUARD_READ, ["-N", "-S", "abc", "-V"]]
                                  + [["-N", "-S", "abc"] + self.mirror(VERSION % reported)])

    def test_a_foreign_version_scheme_is_refused_by_the_floor_before_any_probe(self):
        # BUG-002: "tmux openbsd-7.6" was read as (7, 6) >= (3, 8) and reached the probes. MAJOR.MINOR is now anchored
        # (optional "tmux ", optional "next-", digits at the very start); any other prefix is refused by the floor —
        # also "foo-3.9", a number that would pass the floor AND the probes — with the same three calls as the 3.4 refusal.
        for out, reported in (("openbsd-7.6", "openbsd-7.6"), ("tmux openbsd-7.6", "openbsd-7.6"), ("foo-3.9", "foo-3.9")):
            with self.subTest(out=out):
                self.reset_log()
                self.answer("-V", out=out)   # the scripted shim prints this verbatim: both spellings are covered
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, (VERSION % reported).encode("utf-8"))
                self.assert_calls([["-N", "-S", "abc"] + GUARD_READ, ["-N", "-S", "abc", "-V"]]
                                  + [["-N", "-S", "abc"] + self.mirror(VERSION % reported)])   # no probe, no scan, no write

    def test_the_floor_and_newer_pass_by_integer_tuple(self):
        self.answer("show-options", out=alias_value(os.path.realpath(os.path.join(ROOT, HELPER))))   # the confirm read is answered
        self.answer_confirm()
        for reported in ("3.8", "3.8a", "3.9", "3.10", "4.0", "next-3.9", "tmux 3.8a", "tmux next-3.9"):   # 3.10 > 3.8 only as a tuple
            with self.subTest(reported=reported):
                self.reset_log()
                self.answer("-V", out=reported)
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                self.assert_calls(gate_calls("abc") + scan_calls("abc", [])
                                  + write_calls("abc", 1, alias_value(os.path.realpath(os.path.join(ROOT, HELPER))))
                                  + [["-N", "-S", "abc"] + FILE_READ])

    def test_unparseable_version_output_fails_closed(self):
        for out, rc, printed in (("tmux 7", None, "tmux 7"),   # a bare major is no MAJOR.MINOR: still "cannot determine"
                                 ("tmux garbage", None, "tmux garbage"), ("", None, "nothing"), (None, 127, "nothing")):
            with self.subTest(out=out, rc=rc):
                self.reset_log()
                self.answer("-V", out=out, rc=rc)
                proc = self.run_entry(tmux="abc,1,0")
                message = UNDETERMINED % printed
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, message.encode("utf-8"))
                self.assert_calls([["-N", "-S", "abc"] + GUARD_READ, ["-N", "-S", "abc", "-V"],
                                   ["-N", "-S", "abc"] + self.mirror(message)])

    def test_each_failed_check_aborts_with_its_message_and_no_binding(self):
        head = ["-N", "-S", "abc"]
        cases = ((("show-options", "rc", 1), NO_ALIAS_OPTION, 1),
                 (("display-message", "out", ""), NO_Q, 2),
                 (("run-shell", "rc", 1), NO_ARGS, 3),
                 (("run-shell", "out", ""), NO_ESCAPE, 4))
        for (cmd, kind, value), message, passed in cases:
            with self.subTest(cmd=cmd, kind=kind):
                self.reset_log()
                self.answer(cmd, **{kind: value})
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, message.encode("utf-8"))
                self.assert_calls(gate_calls("abc")[:passed + 2] + [head + self.mirror(message)])   # the failing call logs too (the guard read is call 0): no later check, nothing mutating
                for ext in ("out", "rc"):   # strip the override: the next subTest needs the clean defaults
                    override = os.path.join(self.answers, cmd + "." + ext)
                    if os.path.exists(override):
                        os.remove(override)
                self.answer("-V", out="3.8a")                # the default answers back for the next subTest
                self.answer("display-message", out="4242")
                self.answer("run-shell", out="a\\ b")


class GateLoadTests(RegistrationCase):
    def assert_gate_only(self, calls):
        self.assertEqual([argv[3] for argv in calls], ["-V", "show-options", "display-message", "run-shell", "run-shell"])
        for argv in calls:
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)   # never a default server
            self.assertIn(argv[3], READ_ONLY, argv)

    def test_the_real_server_at_the_floor_passes_the_gate_through_both_recipes(self):
        before = self.keys()
        value = self.value()
        claimed = None
        for recipe in ("tpm", "explicit"):
            with self.subTest(recipe=recipe):
                socket = self.ws.socket_path
                indices = array_indices(self.srv.run("show-options", "-s", "command-alias").stdout)   # BEFORE the load
                n = len(self.calls())
                result = self.srv.load_entrypoint(recipe, self.checkout)
                self.assertEqual((result["stdout"], result["stderr"]), ("", ""))
                self.assertEqual(self.keys(), before)
                if claimed is None:      # first load: no alias of ours -> claim the lowest free slot ...
                    claimed = next(k for k in range(1, len(indices) + 2) if k not in indices)
                    writes = write_calls(socket, claimed, value)
                else:                    # ... second load: ours, unchanged, ready already 1 -> two reads, nothing written (BR7)
                    reads = [head + ["show-options", "-sv", "command-alias[%d]" % claimed] for head in [["-N", "-S", socket]]]
                    reads.append(["-N", "-S", socket] + ["show-options", "-sv", READY])
                    writes = reads
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, indices) + writes
                                 + [["-N", "-S", socket] + FILE_READ])
        self.assertEqual(self.srv.run("show-options", "-sv", "command-alias[%d]" % claimed).stdout.rstrip("\n"), value)
        self.assertEqual(self.srv.run("show-options", "-sv", READY).stdout.rstrip("\n"), "1")

    def test_an_older_tmux_answer_refuses_on_a_real_server_and_binds_nothing(self):
        before = self.keys()
        self.install_shim("3.4")
        refusal = [GUARD_READ,
                   ["-V"], ["display-message", "-l", "tmux-bind-repeat: tmux 3.4 is not supported (need >= 3.8)"]]
        for recipe in ("explicit", "tpm"):
            with self.subTest(recipe=recipe):
                n = len(self.calls())
                if recipe == "explicit":
                    with self.assertRaises(brharness.HarnessError):   # the job's exit 1 propagates
                        self.srv.load_entrypoint(recipe, self.checkout)
                else:
                    self.srv.load_entrypoint(recipe, self.checkout)   # the mimic swallows it: still no harm
                self.assertEqual([argv[3:] for argv in self.calls()[n:]], refusal)
                for argv in self.calls()[n:]:
                    self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)
        self.assertEqual(self.keys(), before)

    def test_a_foreign_version_scheme_refuses_on_a_real_server_and_binds_nothing(self):
        before = self.keys()
        self.install_shim("openbsd-7.6")   # the shim answers -V with "tmux openbsd-7.6" and nothing else
        refusal = [GUARD_READ,
                   ["-V"], ["display-message", "-l", "tmux-bind-repeat: tmux openbsd-7.6 is not supported (need >= 3.8)"]]
        for recipe in ("explicit", "tpm"):
            with self.subTest(recipe=recipe):
                n = len(self.calls())
                if recipe == "explicit":
                    with self.assertRaises(brharness.HarnessError):   # the job's exit 1 propagates
                        self.srv.load_entrypoint(recipe, self.checkout)
                else:
                    self.srv.load_entrypoint(recipe, self.checkout)   # the mimic swallows it: still no harm
                self.assertEqual([argv[3:] for argv in self.calls()[n:]], refusal)
                for argv in self.calls()[n:]:
                    self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)
        self.assertEqual(self.keys(), before)


class ScanCase(RegistrationCase):
    """The private server with its command-alias array and ownership record set EXPLICITLY through srv.run (the real
    tmux, not the shim), and the entry dot-sourced so the scan's globals can be read back."""

    NONE = {"state": "none", "index": "", "record_alias": "", "record_slot": "", "matches": ""}
    checkout_dir = None   # a test may point the load at another checkout (odd path characters); default: self.checkout

    def listing(self):
        return self.srv.run("show-options", "-s", "command-alias").stdout

    def reset(self, aliases=None, record=None):
        """aliases: {index: raw value}; record: (alias value, slot) or None. Unsets every listed index first
        (`set -s -u command-alias` would restore the six 3.8a defaults), then applies the scenario."""
        for n in array_indices(self.listing()):
            self.srv.run("set", "-s", "-u", "command-alias[%d]" % n)
        for n, value in sorted((aliases or {}).items()):
            self.srv.run("set", "-s", "command-alias[%d]" % n, value)
        for name in SCAN_RECORD:   # unset of an unset option: rc 1 "invalid option", harmless
            self.srv.run("set", "-s", "-u", name, check=False)
        self.srv.run("set", "-s", "-u", READY, check=False)   # readiness is this item's to reset too
        self.srv.run("set", "-g", "-u", FILE_OPTION, check=False)   # the declarations file is P1.M3.T3.S1's to reset too
        self.srv.run("set", "-g", "-u", SOURCING, check=False)   # the recursion flag is P1.M3.T3.S2's to reset too
        if record is not None:
            self.srv.run("set", "-s", SCAN_RECORD[0], record[0])
            self.srv.run("set", "-s", SCAN_RECORD[1], str(record[1]))

    def helper(self):
        return os.path.realpath(os.path.join(self.checkout_dir or self.checkout, HELPER))

    def raw_values(self):
        """{index: raw value} of every command-alias entry on the owned server (the real tmux, not the shim)."""
        return {n: self.srv.run("show-options", "-sv", "command-alias[%d]" % n).stdout.rstrip("\n")
                for n in array_indices(self.listing())}

    def record(self):
        """(recorded alias value, recorded slot) as the entry's scan reads them: '' when unset."""
        return tuple(self.srv.run("show-options", "-sv", name, check=False).stdout.rstrip("\n") for name in SCAN_RECORD)

    def ready(self):
        """'' or '1': readiness as the entry's reads see it (the real tmux, not the shim)."""
        return self.srv.run("show-options", "-sv", READY, check=False).stdout.rstrip("\n")

    def sourcing(self):
        """'' or '1': the recursion flag as the guard reads it (the real tmux, not the shim)."""
        return self.srv.run("show-options", "-gv", SOURCING, check=False).stdout.rstrip("\n")

    def scan(self, file=None, refused=None, source_error=None, inner=None):
        """Loads the checkout's entry against the owned server (delegating shim first on PATH) and returns the dumped
        scan globals. file: @bind-repeat-file's value during the load (None: left unset). refused: the exact line the
        load must print, exit 1, AFTER registration — the file is refused, nothing is sourced, the alias stays usable.
        source_error: the exact line the load must print, exit 1, when sourcing a VALIDATED file fails — tmux may
        still have installed the declarations around the bad one (P1.M3.T3.S2). inner: the calls a run-shell inside
        the file makes through the shim, in order, expected between source-file and the flag's removal ([]: none).
        Asserts the WHOLE load against the state the scan reported: none | owned -> … the exact call sequence, ending
        with ONE read of @bind-repeat-file; a validated file is then sourced behind the flag (set, source-file, the
        inner calls, unset) or, when refused, with that line's mirror and nothing else; foreign | ambiguous | changed
        -> exit 1, the state's REFUSALS line on stderr and in the message line, nothing changed, the option not read;
        and readiness: '1' after every successful load, after every file refusal and after every file failure."""
        if file is not None:
            self.srv.run("set", "-g", FILE_OPTION, file)   # a global session option: set it before the snapshots
        socket = self.ws.socket_path
        value = alias_value(self.helper())
        before_keys, before_raw, before_record, before_ready = self.keys(), self.raw_values(), self.record(), self.ready()
        indices = array_indices(self.listing())
        n = len(self.calls())
        env = dict(self.ws.env, TMUX=socket + ",1,0")
        env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
        proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout_dir or self.checkout, brharness.ENTRY_POINT)],
                              env=env, cwd="/", capture_output=True, timeout=30)
        lines = proc.stdout.decode("utf-8", "surrogateescape").splitlines()
        self.assertEqual(len(lines), len(SCAN_FIELDS), lines)
        result = dict(zip(SCAN_FIELDS, lines))
        head = ["-N", "-S", socket]
        expected = gate_calls(socket) + scan_calls(socket, indices)
        slot = None
        if result["state"] in REFUSALS:                  # refused: only OUR readiness goes; the mirror is the last call
            message = refusal(result)
            self.assertEqual((proc.returncode, proc.stderr), (1, message.encode("utf-8") + b"\n"), proc.stdout)
            expected += [head + CLEAR_READY, head + mirror_call(message)]
        else:
            self.assertEqual((proc.returncode, proc.stderr),                      # S1's refused line OR this item's
                             (1, (refused or source_error).encode("utf-8") + b"\n") if (refused or source_error) else (0, b""),
                             proc.stdout)                                         # source_error line; never both
            if result["state"] == "owned":
                expected.append(head + ["show-options", "-sv", "command-alias[%s]" % result["index"]])
            if result["state"] == "none" or result["record_alias"] != value:   # nothing ours yet, or a stale value
                slot = int(result["free"] if result["state"] == "none" else result["index"])
                expected += write_calls(socket, slot, value)            # the list + the read-backs
            else:                                                      # unchanged: readiness is read …
                expected.append(head + ["show-options", "-sv", READY])
                if before_ready != "1":                                # … and restored when something cleared it
                    expected.append(head + ["set-option", "-s", READY, "1"])
            expected.append(head + FILE_READ)
            if refused:                                          # load_file refused the file: the mirror is the last call;
                expected.append(head + mirror_call(refused))    # nothing was written, cleared or sourced (G1)
            elif file:                                           # a validated file ('' is 'alias only'): sourced ONCE behind the flag (G11)
                expected += [head + GUARD_SET, head + ["source-file", file]]
                expected += [head + call for call in inner or []]   # what the file's run-shell did through the shim
                expected.append(head + GUARD_UNSET)             # always, before any decision
                if source_error:                                # the failure's mirror is the last call
                    expected.append(head + mirror_call(source_error))
        self.assertEqual(self.calls()[n:], expected)
        if result["state"] in REFUSALS or refused or not file:   # only these bind no keys — a sourced file installs its declarations
            self.assertEqual(self.keys(), before_keys)
        if slot is None:                       # refused, or an unchanged reload: nothing written anywhere
            self.assertEqual(self.raw_values(), before_raw)
            self.assertEqual(self.record(), before_record)
        else:                                  # exactly one slot changed, exactly to our value; the record is the pair
            self.assertEqual(self.raw_values(), {**before_raw, slot: value})
            self.assertEqual(self.record(), (value, str(slot)))
        self.assertEqual(self.ready(), "" if result["state"] in REFUSALS else "1")   # a failed file KEEPS readiness
        return result


class ScanTests(ScanCase):
    def test_empty_array_is_none_with_free_slot_1(self):
        self.reset()
        self.assertEqual(array_indices(self.listing()), [])   # the fixture really is empty (tmux lists a bare "command-alias")
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))

    def test_foreign_alias_among_unrelated_aliases_is_foreign_and_changes_nothing(self):
        aliases = {1: "splitp=split-window", 3: "info=show-messages -JT", 5: "bind-repeat=display-message nope"}
        self.reset(aliases)
        self.assertEqual(self.scan(), {"state": "foreign", "index": "5", "free": "2", "record_alias": "", "record_slot": "", "matches": "5"})
        self.reset(aliases, record=(OWNED_VALUE, 2))   # a record that does not match, and points elsewhere: still foreign, never hijacked
        self.assertEqual(self.scan(), {"state": "foreign", "index": "5", "free": "2", "record_alias": OWNED_VALUE, "record_slot": "2", "matches": "5"})
        self.reset(aliases, record=(OWNED_VALUE, 5))   # a non-matching record at the entry's own slot: CHANGED (P1.M3.T2.S4), never hijacked
        self.assertEqual(self.scan(), {"state": "changed", "index": "5", "free": "2", "record_alias": OWNED_VALUE, "record_slot": "5", "matches": "5"})

    def test_two_bind_repeat_entries_are_ambiguous_whatever_the_record_says(self):
        self.reset({2: "bind-repeat=display-message one", 4: "bind-repeat=display-message two"})
        self.assertEqual(self.scan(), {"state": "ambiguous", "index": "2", "free": "1", "record_alias": "", "record_slot": "", "matches": "2 4"})
        self.reset({2: OWNED_VALUE, 4: "bind-repeat=display-message two"}, record=(OWNED_VALUE, 2))
        self.assertEqual(self.scan(), {"state": "ambiguous", "index": "2", "free": "1", "record_alias": OWNED_VALUE, "record_slot": "2", "matches": "2 4"})

    def test_matching_record_is_owned_at_the_recorded_index(self):
        self.reset({6: OWNED_VALUE}, record=(OWNED_VALUE, 6))
        self.assertEqual(self.scan(), {"state": "owned", "index": "6", "free": "1", "record_alias": OWNED_VALUE, "record_slot": "6", "matches": "6"})
        self.reset({6: OWNED_VALUE}, record=(OWNED_VALUE, ""))   # a record without its slot proves nothing: foreign, never hijacked
        self.assertEqual(self.scan(), {"state": "foreign", "index": "6", "free": "1", "record_alias": OWNED_VALUE, "record_slot": "", "matches": "6"})
        self.reset({1: "splitp=split-window", 3: "info=show-messages -JT", 6: OWNED_VALUE}, record=(OWNED_VALUE, 6))
        self.assertEqual(self.scan(), {"state": "owned", "index": "6", "free": "2", "record_alias": OWNED_VALUE, "record_slot": "6", "matches": "6"})

    def test_a_record_without_its_array_entry_is_not_ownership(self):
        self.reset(record=(OWNED_VALUE, 3))
        self.assertEqual(self.scan(), dict(self.NONE, record_alias=OWNED_VALUE, record_slot="3", free="1"))

    def test_only_the_complete_name_matches(self):
        self.reset({1: "bind-repeat-x=display-message a", 2: "xbind-repeat=display-message b",
                    3: "Bind-Repeat=display-message c", 4: "bind-repeat", 5: "=display-message d", 6: ""})
        self.assertEqual(self.scan(), dict(self.NONE, free="7"))   # every index 1..6 is occupied, none is ours

    def test_free_index_is_the_lowest_absent_slot_from_one(self):
        self.reset({0: "z=display-message", 1: "a=display-message", 2: "b=display-message", 5: "c=display-message"})
        self.assertEqual(self.scan(), dict(self.NONE, free="3"))   # index 0 occupied is irrelevant: 1,2,5 taken → 3


class WriteTests(ScanCase):
    OLD = alias_value("/old/scripts/bind-repeat.sh")   # a previous install at a moved path: stale, ours, rewritten

    def load(self, checkout_dir):
        """scan() with the entry taken from another checkout of the repository (odd path characters)."""
        self.checkout_dir = checkout_dir
        try:
            return self.scan()
        finally:
            self.checkout_dir = None

    def member_line(self):
        return self.srv.run("list-keys", "-1", "-T", "rep", "--", "Left", check=False).stdout.strip()

    def run_alias(self, timeout=5.0):
        """Runs the installed alias once through the real parser and waits for the REAL adapter's work: rep[Left] and
        prefix[Left] bound on the owned server => s, k, t and c arrived intact (x empty: a nonempty extra would have
        been refused and nothing bound). The job's own tmux calls went through the shim to THIS server only."""
        n = len(self.calls())
        self.srv.run("bind-repeat", "Left", "rep", "resize-pane -L 2")   # run-shell job: asynchronous for the client
        brharness.wait_until(self.member_line, timeout=timeout)
        self.assertRegex(self.member_line(), r"(?s)^bind-key\s+-r\s+-T rep\s+Left\s+resize-pane -L 2$")
        self.assertIn("switch-client -T rep", self.srv.run("list-keys", "-1", "-T", "prefix", "--", "Left").stdout)
        for argv in self.calls()[n:]:
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)

    def test_none_claims_the_lowest_free_slot_with_the_template_and_the_record(self):
        self.reset()
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))
        self.assertEqual(self.raw_values(), {1: self.value()})
        self.assertEqual(self.record(), (self.value(), "1"))
        self.assertIn('command-alias[1] "bind-repeat=run-shell -E \\"sh \'%s\' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\\""' % self.helper(), self.listing())
        self.reset({2: "splitp=split-window", 4: "info=show-messages -JT"})   # unrelated aliases stay byte for byte
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))
        self.assertEqual(self.raw_values(), {1: self.value(), 2: "splitp=split-window", 4: "info=show-messages -JT"})

    def test_a_fresh_server_keeps_its_builtin_aliases_and_the_alias_runs_the_real_adapter(self):
        result = self.scan()                      # no reset(): tmux's own default aliases stay; the lowest free slot is claimed
        self.assertEqual(result["state"], "none")
        self.run_alias()

    def test_three_loads_of_an_owned_alias_write_nothing(self):
        self.reset()
        self.scan()
        listing, raw = self.listing(), self.raw_values()
        for _ in range(2):                        # BR7: gate + scan + two reads, no set-option (the oracle pins the calls)
            self.assertEqual(self.scan()["state"], "owned")
            self.assertEqual(self.ready(), "1")
            self.assertEqual(self.listing(), listing)
            self.assertEqual(self.raw_values(), raw)

    def test_an_owned_alias_with_a_stale_value_is_rewritten_in_place(self):
        self.reset({2: "splitp=split-window", 6: self.OLD}, record=(self.OLD, 6))
        result = self.scan()
        self.assertEqual(result["state"], "owned")
        self.assertEqual(result["free"], "1")                       # FREE_INDEX exists but is NOT where the rewrite goes
        self.assertEqual(self.raw_values(), {2: "splitp=split-window", 6: self.value()})
        self.assertEqual(self.record(), (self.value(), "6"))

    def test_foreign_changed_and_ambiguous_entries_are_refused_and_left_alone(self):
        """BR8: every refusal names its slot(s) and a remedy, clears only OUR readiness and changes nothing else."""
        cases = (({1: "splitp=split-window", 5: "bind-repeat=display-message nope"}, None, "foreign"),           # no record
                 ({1: "bind-repeat=display-message nope"}, ("", 1), "foreign"),                                # half record
                 ({1: "bind-repeat=display-message nope"}, (OWNED_VALUE, 5), "foreign"),                       # record elsewhere
                 ({1: "splitp=split-window", 5: "bind-repeat=display-message nope"}, (OWNED_VALUE, 5), "changed"),  # at our slot
                 ({2: "bind-repeat=display-message one", 4: "bind-repeat=display-message two"}, (OWNED_VALUE, 2), "ambiguous"))
        for aliases, record, state in cases:
            with self.subTest(aliases=aliases, record=record):
                self.reset(aliases, record)
                self.srv.run("set", "-s", READY, "1")             # left by an earlier install of ours: must not survive
                before = self.srv.snapshot()
                result = self.scan()                               # pins exit 1, the state's line, CLEAR_READY, the mirror
                self.assertEqual(result["state"], state)
                self.assertEqual(result["matches"], " ".join(str(n) for n in sorted(aliases) if aliases[n].startswith("bind-repeat=")))
                self.assertEqual(self.srv.snapshot(), before)      # aliases, record, keys, options: byte for byte
                self.assertEqual(self.ready(), "")

    def test_paths_with_spaces_hash_semicolon_and_backslash_install_intact(self):
        self.load(self.ws.checkout("tag #1;x"))          # installs byte for byte …
        self.run_alias()                                # … and runs (under the harness's /bin/sh)
        self.reset()
        self.load(self.ws.checkout("back\\slash"))       # installs byte for byte; run time is tmux's own limitation (drift)
        self.assertEqual(self.raw_values(), {1: alias_value(os.path.realpath(os.path.join(self.ws.root, "back\\slash", HELPER)))})

    def test_a_dollar_tmux_would_expand_is_refused_before_any_write_and_other_dollars_stay_literal(self):
        for name in ("pay$name", "pay${name}", "pay#{x}", "pay#(x)", "it's"):
            with self.subTest(name=name):
                self.reset()
                before_listing = self.listing()
                checkout = self.ws.checkout(name)
                socket = self.ws.socket_path
                indices = array_indices(before_listing)
                n = len(self.calls())
                env = dict(self.ws.env, TMUX=socket + ",1,0")
                env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
                proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(checkout, brharness.ENTRY_POINT)],
                                      env=env, cwd="/", capture_output=True, timeout=30)
                self.assertEqual(proc.returncode, 1)
                self.assertIn("plugin path '" + os.path.realpath(checkout) + "'", proc.stderr.decode("utf-8"))
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, indices)
                                 + [["-N", "-S", socket] + ["display-message", "-l", proc.stderr.decode("utf-8").rstrip("\n")]])
                self.assertEqual(self.listing(), before_listing)
        self.reset()
        self.load(self.ws.checkout("pay$.load"))         # '$' followed by '.' is literal: installs …
        self.run_alias()                                # … and runs

    def test_the_alias_runs_the_helper_with_all_five_fields_intact_under_zsh(self):   # G18
        self.reset()
        self.scan()
        session = self.srv.run("list-sessions", "-F", "#{session_name}").stdout.strip()
        self.srv.run("set", "-t", session, "default-shell", "/usr/bin/zsh")
        # tmux 3.8a on this host runs run-shell jobs under /bin/sh REGARDLESS of default-shell (probed: session
        # and global default-shell, conf-time and runtime, attached or not). So the zsh leg rebuilds the EXACT job
        # line the alias parser produces — tmux's own #{q:} engine expands every field — and hands it to zsh -c:
        # the quoted fields must reach the REAL adapter intact through a zsh-parsed command line.
        self.reset()
        self.scan()
        session = self.srv.run("list-sessions", "-F", "#{session_name}").stdout.strip()
        self.srv.run("set", "-t", session, "default-shell", "/usr/bin/zsh")   # G18's lever, honored by other tmux builds
        inner = "sh '" + self.helper() + "' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"   # the alias's job line
        jobline = self.srv.run("run-shell", "-E", 'printf %s "' + inner + '"',
                               "Left", "rep", "resize-pane -L 2", "").stdout
        self.assertIn(self.helper(), jobline)   # tmux itself expanded #{q:socket_path} and #{q:1..4}
        env = dict(self.ws.env)
        env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
        n = len(self.calls())
        proc = subprocess.run(["/usr/bin/zsh", "-c", jobline], env=env, cwd="/", capture_output=True, timeout=30)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), proc.stderr)
        brharness.wait_until(self.member_line, 10)    # zsh reads /etc/zshenv on startup (2-4 s on this host)
        self.assertRegex(self.member_line(), r"(?s)^bind-key\s+-r\s+-T rep\s+Left\s+resize-pane -L 2$")
        self.assertIn("switch-client -T rep", self.srv.run("list-keys", "-1", "-T", "prefix", "--", "Left").stdout)
        for argv in self.calls()[n:]:
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)

    def test_a_refused_claim_rolls_the_slot_back_clears_readiness_and_names_the_slot(self):
        for option in (SCAN_RECORD[0], SCAN_RECORD[1]):
            with self.subTest(option=option):
                self.reset()
                self.install_shim(refuse=option)     # the whole list is logged, exits 1, never reaches tmux
                before = self.listing()
                socket = self.ws.socket_path
                n = len(self.calls())
                env = dict(self.ws.env, TMUX=socket + ",1,0")
                env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
                proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout, brharness.ENTRY_POINT)],
                                      env=env, cwd="/", capture_output=True, timeout=30)
                message = "tmux-bind-repeat: cannot install the command alias at command-alias[1] (tmux exit 1); command-alias[1] was removed again"
                self.assertEqual((proc.returncode, proc.stderr.decode("utf-8")), (1, message + "\n"))
                head = ["-N", "-S", socket]
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, [])
                                 + write_calls(socket, 1, self.value())[:1]            # the list, then the rollback
                                 + [head + ["set-option", "-s", "-u", "command-alias[1]"], head + CLEAR_READY, head + ["display-message", "-l", message]])
                self.assertEqual(self.listing(), before)   # nothing left behind
                self.assertEqual(self.record(), ("", ""))
                self.assertEqual(self.ready(), "")


class ReadyTests(ScanCase):
    def test_two_simultaneous_loads_leave_one_entry_one_slot_and_readiness(self):
        """P1.M4.T2.S3's row: two initializers of one checkout race (two background jobs from ONE command list, as two
        clients reloading at once would). Outcome, with no sleep: exactly one bind-repeat entry at one slot, the record
        pair, readiness 1, and every logged call names the owned socket."""
        entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
        marker = self.ws.path("loaded")     # each job appends a line AFTER its entry exits (TPM runs it the same way)
        job = "'%s' >/dev/null 2>&1; echo x >> '%s'" % (entry, marker)
        for round in range(3):
            with self.subTest(round=round):
                self.reset()
                socket = self.ws.socket_path
                if os.path.exists(marker):
                    os.unlink(marker)
                self.srv.run("run-shell", "-b", job, ";", "run-shell", "-b", job)
                brharness.wait_until(lambda: os.path.exists(marker) and len(open(marker).read().splitlines()) == 2, timeout=10)
                entries = [line for line in self.listing().splitlines() if "bind-repeat=" in line]
                self.assertEqual(len(entries), 1, self.listing())
                slot = int(re.search(r"command-alias\[(\d+)\]", entries[0]).group(1))
                self.assertEqual(self.raw_values(), {slot: self.value()})
                self.assertEqual(self.record(), (self.value(), str(slot)))
                self.assertEqual(self.ready(), "1")
                for argv in self.calls():
                    self.assertEqual(argv[:3], ["-N", "-S", socket], argv)

    def test_an_unchanged_reload_restores_readiness_a_failed_init_cleared(self):
        self.reset()
        self.scan()                                        # claim: ready 1
        self.srv.run("set", "-s", "-u", READY)             # what a failed (rolled-back) init leaves behind
        listing, raw = self.listing(), self.raw_values()
        result = self.scan()                               # owned, unchanged: alias read + ready read + ONE set-option
        self.assertEqual(result["state"], "owned")
        self.assertEqual(self.ready(), "1")
        self.assertEqual(self.listing(), listing)          # the alias and the record were not rewritten
        self.assertEqual(self.raw_values(), raw)
        self.scan()                                        # and now: two reads, nothing written (the oracle pins it)

    def test_a_read_back_that_does_not_match_rolls_the_alias_back_and_clears_readiness(self):
        """The list runs for real (alias, record, readiness all written); one read lies — as after a list that stopped
        midway (probed). The claim must be undone and readiness cleared, with the slot named."""
        # written: honest reads + the lying read itself (the shim logs it before answering 'stale')
        for option, written, problem in ((READY, 4, "@bind-repeat-ready does not read back as 1 for command-alias[1]"),
                                         (SCAN_RECORD[1], 3, "the recorded slot for command-alias[1] does not read back as written")):
            with self.subTest(option=option):
                self.reset()
                self.install_shim(corrupt=option)         # the list reaches tmux; that one -sv read answers 'stale'
                socket = self.ws.socket_path
                n = len(self.calls())
                env = dict(self.ws.env, TMUX=socket + ",1,0")
                env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
                proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout, brharness.ENTRY_POINT)],
                                      env=env, cwd="/", capture_output=True, timeout=30)
                message = "tmux-bind-repeat: " + problem + "; command-alias[1] was removed again"
                self.assertEqual((proc.returncode, proc.stderr.decode("utf-8")), (1, message + "\n"))
                head = ["-N", "-S", socket]
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, [])
                                 + write_calls(socket, 1, self.value())[:1 + written]   # the list + the reads up to the lie
                                 + [head + ["set-option", "-s", "-u", "command-alias[1]"], head + CLEAR_READY, head + ["display-message", "-l", message]])
                self.assertEqual(self.raw_values(), {})   # the alias is gone again
                self.assertEqual(self.ready(), "")


class ReloadTests(ScanCase):
    """P1.M3.T2.S4: BR7/BR8/BR9 evidence at registration level — reload idempotence, an occupied candidate slot, a
    changed alias and a second private server, each against byte-for-byte snapshots (P1.M1.T1.S4)."""

    def bind_repeat_entries(self):
        """[(index, raw value)] of every bind-repeat entry on the server under test, in index order."""
        return [(n, v) for n, v in sorted(self.raw_values().items()) if v.startswith("bind-repeat=")]

    def test_three_loads_leave_one_entry_at_the_same_slot_ready_and_an_identical_snapshot(self):
        """BR7: load x3 on an empty array. Exactly one bind-repeat entry, at the index the first load claimed; readiness
        1 after every load; the complete snapshot (list-keys, command-alias, show-options -g) identical from load 1 on."""
        self.reset()
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))        # load 1: the claim
        after_first = self.srv.snapshot()
        self.assertEqual(self.ready(), "1")
        for _ in range(2):                                               # loads 2 and 3: owned, nothing written
            self.assertEqual(self.scan()["state"], "owned")
            self.assertEqual(self.srv.snapshot(), after_first)
            self.assertEqual(self.ready(), "1")
        self.assertEqual(self.bind_repeat_entries(), [(1, self.value())])
        self.assertEqual(self.record(), (self.value(), "1"))

    def test_an_occupied_candidate_slot_is_skipped_and_the_occupant_left_byte_for_byte(self):
        """The lowest free slot holds an unrelated alias: the NEXT free slot is claimed, the occupant and every
        binding and option stay byte for byte, and three reloads keep that slot (no drift back to 1)."""
        self.reset({1: "splitp=split-window"})
        keys_options = self.srv.snapshot("keys", "options")
        result = self.scan()
        self.assertEqual((result["state"], result["free"]), ("none", "2"))
        self.assertEqual(self.raw_values(), {1: "splitp=split-window", 2: self.value()})
        self.assertEqual(self.record(), (self.value(), "2"))
        after_first = self.srv.snapshot()
        for _ in range(3):
            self.assertEqual(self.scan()["state"], "owned")
            self.assertEqual(self.srv.snapshot(), after_first)
        self.assertEqual(self.srv.snapshot("keys", "options"), keys_options)
        self.assertEqual(self.bind_repeat_entries(), [(2, self.value())])

    def test_a_changed_alias_is_reported_preserved_not_reslotted_and_clears_readiness(self):
        """SPEC "changed owner value": the alias at our recorded slot is altered after a load. The next load reports
        state 'changed', names the slot, preserves the entry and the record byte for byte, claims no other slot and
        clears OUR readiness; restoring the registered value makes the next load 'owned' again with nothing written."""
        self.reset()
        self.scan()                                                     # load: slot 1, ready 1
        self.assertEqual(self.ready(), "1")
        self.srv.run("set", "-s", "command-alias[1]", "bind-repeat=display-message tampered")
        tampered = self.srv.snapshot()
        for _ in range(2):                                              # reported every time; nothing absorbed
            result = self.scan()
            self.assertEqual((result["state"], result["index"], result["free"]), ("changed", "1", "2"))
            self.assertEqual(self.srv.snapshot(), tampered)             # the changed entry preserved; slot 2 NOT claimed
            self.assertEqual(self.record(), (self.value(), "1"))        # the record untouched
            self.assertEqual(self.ready(), "")                          # our alias is not usable
        self.srv.run("set", "-s", "command-alias[1]", self.value())     # the remedy: restore the registered value
        listing = self.listing()
        self.assertEqual(self.scan()["state"], "owned")                 # owned again: readiness restored, nothing else
        self.assertEqual(self.ready(), "1")
        self.assertEqual(self.listing(), listing)
        self.assertEqual(self.scan()["state"], "owned")                 # and now: two reads, nothing written

    def second_server(self):
        """A SECOND private server loaded from THIS server's checkout (one checkout, two servers). Swaps self.ws and
        self.srv to it and rewrites the shim so its jobs delegate to its socket only; the checkout and the log are
        shared. Call first_server() before asserting on the first server again."""
        ws2 = brharness.Workspace()
        self.addCleanup(ws2.close)
        srv2 = brharness.Server(ws2.socket_path, env=ws2.env, root=ws2.root)
        self.addCleanup(srv2.stop)
        srv2.start([], "sleep 60")
        self._first = (self.ws, self.srv)
        self.ws, self.srv = ws2, srv2
        self.install_shim(None)

    def first_server(self):
        self.ws, self.srv = self._first
        self.install_shim(None)

    def test_two_private_servers_loaded_from_one_checkout_register_independently(self):
        """BR9 (two servers): each server claims from ITS OWN array — server 1 skips an occupied slot 1, server 2
        starts empty — with its own record and readiness; a reload or a refusal on one never reaches the other."""
        self.reset({1: "splitp=split-window"})
        self.assertEqual(self.scan(), dict(self.NONE, free="2"))       # server 1: slot 2
        first = (self.srv.snapshot(), self.record(), self.ready())
        self.second_server()
        try:
            socket2 = self.ws.socket_path
            self.reset()                                                # fresh servers ship default aliases at 0..5
            n = len(self.calls())
            self.assertEqual(self.scan(), dict(self.NONE, free="1"))   # server 2: its own array, its own slot
            second = (self.srv.snapshot(), self.record(), self.ready())
            self.assertEqual(self.record(), (self.value(), "1"))
            self.assertEqual(self.ready(), "1")
            for argv in self.calls()[n:]:
                self.assertEqual(argv[:3], ["-N", "-S", socket2], argv)   # nothing was sent to server 1
            self.assertEqual(self.scan()["state"], "owned")             # a reload on server 2: nothing written
            self.assertEqual((self.srv.snapshot(), self.record(), self.ready()), second)
            self.srv.run("set", "-s", "command-alias[1]", "bind-repeat=display-message tampered")
            self.assertEqual(self.scan()["state"], "changed")           # a refusal on server 2 stays on server 2
            self.assertEqual(self.ready(), "")
        finally:
            self.first_server()
        self.assertEqual((self.srv.snapshot(), self.record(), self.ready()), first)   # server 1: exactly as left


class FileTests(ScanCase):
    """P1.M3.T3.S1: @bind-repeat-file — read once per load, validated before anything is tried, refused with its value
    or path and a remedy; the alias, the record and OUR readiness survive every file problem (G1; SPEC Diagnostics
    "Missing file: name the path, leave alias usable"). P1.M3.T3.S2 sources FILE after this validation."""

    def fixture(self, name="repeat-keys.conf", text="# no declarations\n"):
        """A readable declarations file in a directory this test owns; returns its absolute path."""
        directory = tempfile.mkdtemp(prefix="br-file-")
        self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def commands(self):
        """The command word of every logged call, in order."""
        return [argv[3] for argv in self.calls()]

    def file_reads(self):
        return [argv for argv in self.calls() if argv[3:] == FILE_READ]

    def test_unset_or_empty_file_registers_the_alias_only(self):
        """Unset and '' are one decision: the alias is installed and confirmed, the option is read exactly once and
        nothing is sourced — on the first load and on reloads, where nothing is written (BR7)."""
        for value in (None, ""):
            with self.subTest(file=value):
                self.reset()
                self.assertEqual(self.scan(file=value), dict(self.NONE, free="1"))
                self.assertEqual((self.ready(), self.record()), ("1", (self.value(), "1")))
                n = len(self.calls())
                self.assertEqual(self.scan(file=value)["state"], "owned")
                self.assertEqual(len([argv for argv in self.calls()[n:] if argv[3:] == FILE_READ]), 1)
                self.assertEqual(self.ready(), "1")
                self.assertNotIn("source-file", self.commands())

    def test_a_readable_absolute_file_is_accepted_and_is_sourced_once(self):
        """A readable file by absolute path passes validation; a space, ']' and '$' in a name are not glob characters.
        S2 sources it right after the read; the alias is installed exactly as with no file."""
        for name in ("repeat-keys.conf", "my keys.conf", "a]b$.conf"):
            with self.subTest(name=name):
                self.reset()
                path = self.fixture(name)
                self.assertEqual(self.scan(file=path), dict(self.NONE, free="1"))
                self.assertEqual((self.ready(), self.raw_values()), ("1", {1: self.value()}))
                self.assertEqual(self.file_reads()[-1], ["-N", "-S", self.ws.socket_path] + FILE_READ)
                self.assertEqual(self.srv.run("show-options", "-gv", FILE_OPTION).stdout.rstrip("\n"), path)   # the exact value, once, as the last call

    def test_relative_paths_and_glob_characters_are_refused_before_any_file_is_tried(self):
        """Anything but an absolute path free of `*?[` is refused with the value verbatim: no glob expansion, no list
        split, no `~` or `$HOME` translation by the plugin. The alias of the previous load stays registered and usable."""
        self.reset()
        self.assertEqual(self.scan()["state"], "none")
        for value in ("repeat-keys.conf", "./repeat-keys.conf", "~/repeat-keys.conf", "$HOME/repeat-keys.conf",
                      "/etc/*.conf", "/etc/?.conf", "/etc/[a].conf", "/etc/*[?", "/etc/tmux.conf /etc/hosts[0]"):
            with self.subTest(file=value):
                self.assertEqual(self.scan(file=value, refused=NOT_ABSOLUTE % value)["state"], "owned")
                self.assertEqual(self.ready(), "1")
                self.assertEqual(self.raw_values(), {1: self.value()})
                self.assertEqual(self.record(), (self.value(), "1"))
                self.assertNotIn("source-file", self.commands())

    def test_a_missing_or_unreadable_file_is_refused_with_its_path_and_the_alias_stays_usable(self):
        """Absolute, no glob characters, but not a readable regular file: named with a remedy, nothing sourced, the
        alias and readiness untouched. A list of paths is ONE value — never split. Fixing the option recovers silently."""
        self.reset()
        self.assertEqual(self.scan()["state"], "none")
        good = self.fixture()
        locked = self.fixture("locked.conf")
        os.chmod(locked, 0)                                  # `-r` is false for a regular user (the suite runs as uid 1000)
        self.addCleanup(os.chmod, locked, 0o600)             # so the directory can be removed afterwards
        for value in (os.path.join(os.path.dirname(good), "nope.conf"), os.path.dirname(good), locked,
                      "%s %s" % (good, good)):
            with self.subTest(file=value):
                self.assertEqual(self.scan(file=value, refused=NOT_READABLE % value)["state"], "owned")
                self.assertEqual((self.ready(), self.record()), ("1", (self.value(), "1")))
                self.assertEqual(self.raw_values(), {1: self.value()})
                self.assertNotIn("source-file", self.commands())
        self.assertEqual(self.scan(file=good)["state"], "owned")   # the remedy applied: accepted again, still silent
        self.assertEqual(self.ready(), "1")

    def test_the_option_is_read_once_and_only_after_the_alias_is_settled(self):
        """Exactly one read per successful load — first load and reloads. After an alias refusal the option is not
        consulted at all: load_file sits after the state case, so the alias verdict wins and no file is ever read."""
        self.reset()
        good = self.fixture()
        for expected_state in ("none", "owned"):
            n = len(self.calls())
            self.assertEqual(self.scan(file=good)["state"], expected_state)
            reads = [argv for argv in self.calls()[n:] if argv[3:] == FILE_READ]
            self.assertEqual(reads, [["-N", "-S", self.ws.socket_path] + FILE_READ])
        self.reset({1: "bind-repeat=display-message nope"})          # foreign, no record: refused before the file is read
        n = len(self.calls())
        result = self.scan(file="/nope/*.conf")                       # a bad file too — never reached
        self.assertEqual(result["state"], "foreign")
        self.assertEqual([argv for argv in self.calls()[n:] if argv[3:] == FILE_READ], [])
        self.assertEqual(self.ready(), "")


class SourceTests(ScanCase):
    """P1.M3.T3.S2: source-file in a new parse behind the recursion guard. A valid file binds its declarations; a bad
    declaration installs the good ones around it and names the file; a parse error rejects the whole file with tmux's
    line; a file that loads the plugin is refused by the guard and leaves ONE alias. Readiness survives all of it (G1)."""

    fixture = FileTests.fixture   # a readable file in a directory this test owns (self.addCleanup)

    def adapter_line(self, key, table, command):
        """The adapter's exact stderr line for one declaration — what tmux carries (-E) into source-file's output."""
        cp = subprocess.run([SH, self.helper(), "s" + self.ws.socket_path, "k" + key, "t" + table, "c" + command, "x"],
                            capture_output=True, timeout=30)
        self.assertEqual(cp.returncode, 1, cp.stdout)
        return cp.stderr.decode("utf-8").rstrip("\n")

    def adapter_calls(self, key, table, command):
        """The five shim-logged tmux calls one successful declaration makes: the key-table read, the member bind and
        its confirm, the prefix dispatcher bind and its confirm (the adapter, P1.M2)."""
        return [["show-options", "-gv", "key-table"],
                ["bind-key", "-r", "-T", table, "--", key, command],
                ["list-keys", "-1", "-T", table, "--", key],
                ["bind-key", "-T", "prefix", "--", key, "switch-client", "-T", table,
                 "\\;", "send-keys", "-K", "\\;", "refresh-client"],
                ["list-keys", "-1", "-T", "prefix", "--", key]]

    def table(self, name):
        """`list-keys -T NAME` from the real server ('' also when the table does not exist: nothing was bound)."""
        return self.srv.run("list-keys", "-T", name, check=False).stdout

    def members(self, name):
        """Keys bound with -r in table NAME."""
        return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name), self.table(name)))

    def test_a_valid_file_installs_its_declarations_and_keeps_readiness(self):
        """Sourced once per load in a new parse (the alias was written by a previous CLI call): members and dispatchers
        exist, exit 0 silent, ready '1', the flag never outlives the load; a reload sources it again, still silent."""
        self.reset()
        path = self.fixture(text="display-message -p loaded\nbind-repeat Left alpha 'resize-pane -L 2'\nbind-repeat Right alpha 'resize-pane -R 2'\n")
        inner = self.adapter_calls("Left", "alpha", "resize-pane -L 2") + self.adapter_calls("Right", "alpha", "resize-pane -R 2")
        self.assertEqual(self.scan(file=path, inner=inner)["state"], "none")
        self.assertEqual(self.members("alpha"), ["Left", "Right"])
        self.assertIn("-T prefix Left", self.table("prefix"))
        self.assertEqual((self.ready(), self.record(), self.sourcing()), ("1", (self.value(), "1"), ""))
        self.assertEqual(self.scan(file=path, inner=inner)["state"], "owned")
        self.assertEqual(self.members("alpha"), ["Left", "Right"])          # BR7: no duplicates, nothing else
        self.assertEqual((self.ready(), self.sourcing()), ("1", ""))

    def test_one_bad_declaration_among_good_ones_installs_the_good_ones_and_names_the_file(self):
        """The contract case: line 2 is refused by the adapter, lines 1 and 3 are installed — and source-file still
        exits 0 (probed), so only the output tells. The line names the file and carries the adapter's BR8 diagnostic."""
        self.reset()
        path = self.fixture(text="bind-repeat Up beta 'display-message -p up'\n"
                                 "bind-repeat Any beta 'display-message -p any'\n"
                                 "bind-repeat Down beta 'display-message -p down'\n")
        first = self.adapter_line("Any", "beta", "display-message -p any")
        inner = self.adapter_calls("Up", "beta", "display-message -p up") + self.adapter_calls("Down", "beta", "display-message -p down")
        self.assertEqual(self.scan(file=path, source_error=SOURCE_FAILED % (path, first), inner=inner)["state"], "none")
        self.assertEqual(self.members("beta"), ["Down", "Up"])             # tmux continued past line 2
        self.assertEqual((self.ready(), self.record(), self.raw_values(), self.sourcing()),
                         ("1", (self.value(), "1"), {1: self.value()}, ""))

    def test_a_parse_error_rejects_the_whole_file_and_names_path_and_line(self):
        """tmux parses the whole file before running any of it: nothing is bound, and tmux's own `PATH:LINE:` text
        (on stdout) is the first reported line."""
        self.reset()
        path = self.fixture(text="bind-repeat Up beta 'display-message -p up'\nthis-is-not-a-command\n")
        line = "%s:2: unknown command: this-is-not-a-command" % path
        self.assertEqual(self.scan(file=path, source_error=SOURCE_FAILED % (path, line))["state"], "none")
        self.assertEqual(self.table("beta"), "")
        self.assertEqual((self.ready(), self.raw_values(), self.sourcing()), ("1", {1: self.value()}, ""))

    def test_a_file_that_loads_the_plugin_is_refused_by_the_recursion_guard_and_leaves_one_alias(self):
        """run-shell of the entry from inside the declarations file: the inner entry reads the flag and refuses with
        exactly two calls (no gate, no scan, no write, no second source-file); the outer load reports it with the
        path; the one alias, the record and readiness are untouched; the flag is gone."""
        self.reset()
        self.assertEqual(self.scan()["state"], "none")
        path = self.fixture(text='run-shell -E "sh \'%s\'"\n' % os.path.join(self.checkout, brharness.ENTRY_POINT))
        n = len(self.calls())
        self.assertEqual(self.scan(file=path, source_error=SOURCE_FAILED % (path, RECURSION),
                                   inner=[GUARD_READ, mirror_call(RECURSION)])["state"], "owned")
        inner = [argv for argv in self.calls()[n:] if argv[3:] == GUARD_READ]
        self.assertEqual(len(inner), 2)                                      # the outer guard read, then the inner entry's only read
        self.assertNotIn(["set-option", "-s", "command-alias[2]", self.value()], self.calls()[n:])   # no second slot
        self.assertEqual((self.raw_values(), self.record(), self.ready(), self.sourcing()),
                         ({1: self.value()}, (self.value(), "1"), "1", ""))

    def test_the_guard_refuses_an_entry_started_while_the_flag_is_set_before_any_other_call(self):
        """The guard is the first call of the entry: with the flag set, the entry makes exactly the read and the
        mirror, prints RECURSION, exits 1 — before the gate, the scan, any write or any read of @bind-repeat-file."""
        self.reset()
        self.srv.run("set", "-g", SOURCING, "1")
        env = dict(self.ws.env, TMUX=self.ws.socket_path + ",1,0")
        env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
        n = len(self.calls())
        proc = subprocess.run([SH, os.path.join(self.checkout, brharness.ENTRY_POINT)], env=env, cwd="/",
                              capture_output=True, timeout=30)
        head = ["-N", "-S", self.ws.socket_path]
        self.assertEqual((proc.returncode, proc.stderr), (1, RECURSION.encode("utf-8") + b"\n"), proc.stdout)
        self.assertEqual(self.calls()[n:], [head + GUARD_READ, head + mirror_call(RECURSION)])
        self.assertEqual((self.raw_values(), self.ready()), ({}, ""))     # nothing was registered by this entry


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

    def ready(self):
        return self.read(READY)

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
        """Consume the client's bytes up to each pattern, in STREAM order (read_until never goes back): the text a
        user read in the message line. The bytes stay in the pty after the display-time clears the line."""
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
        text = self.message_line("tmux-bind-repeat:", "is not a readable file", missing)   # stream order (T10)
        self.assertIn(missing, text)
        self.assertEqual((self.ready(), self.alias(), self.table("alpha")), ("1", self.value(), ""))
        listing = self.srv.run("show-options", "-s", "command-alias").stdout
        self.assertEqual([n for n in array_indices(listing) if "bind-repeat=" in
                          self.srv.run("show-options", "-sv", "command-alias[%d]" % n).stdout], [int(self.slot())])
        cp = self.by_hand()                                   # what a user sees running it from a pane
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", NOT_READABLE % missing + "\n"))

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
        cp = self.explicit_load()          # non-zero for this file too; its stderr is dropped, its mirror painted again
        self.assertEqual((cp.returncode, self.ready()), (1, "1"))
        self.fixture("bind-repeat Up alpha 'display-message -p up'\n"       # the README remedy: fix the line, reload
                     "bind-repeat Left alpha 'display-panes'\n"
                     "bind-repeat Down alpha 'display-panes'\n")
        self.fresh_client()                # every earlier painting of the message line is gone from the stream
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


class PathSubstitutionTests(ProductCase):
    """BUG-001: '#(cmd)' in the checkout path is tmux process substitution. Where the path travels inside a run-shell
    argument (the TPM mimic and the explicit recipe — exactly like a real TPM conf line), tmux format-expands the
    argument BEFORE execution (probed on 3.8a: run-shell touching 'x#(touch M)y' runs M and touches 'xy'), so the
    command may run at that layer before the plugin entry — nothing the plugin controls prevents it, and the entry
    never even runs there. The PLUGIN contract, proven on the direct path: the gate refuses '#(' before ANY write, so
    no alias ever exists, no declaration can invoke the embedded command through the plugin, and its marker never
    appears; the refusal is on stderr and mirrored to the message line."""

    def test_a_checkout_under_a_hash_paren_path_is_refused_and_never_runs_the_command(self):
        decl = self.fixture("bind-repeat a alpha 'display-message ok'\n", name="substituted.conf")
        # The run-shell recipes: the odd path is INSIDE the run-shell argument, so tmux expands '#(' at that layer.
        run_marker = self.ws.path("MARKER-AT-RUN-SHELL-LAYER")   # may be created by tmux itself, never by the plugin
        run_checkout = self.ws.checkout("px#(touch %s)y" % run_marker)
        self.fresh_client()
        out = self.srv.load_entrypoint("tpm", run_checkout, declarations=decl)   # the mimic discards and swallows
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        self.assertEqual((self.ready(), self.slot()), ("", ""))                  # no readiness, no record
        self.assertNotIn("bind-repeat=", self.srv.run("show-options", "-s", "command-alias").stdout)
        self.assertEqual(self.table("alpha"), "")                                # nothing bound
        self.assert_silent()                                                     # and the plugin printed nothing
        self.fresh_client()
        with self.assertRaises(brharness.HarnessError):                          # the explicit recipe is non-zero too
            self.srv.load_entrypoint("explicit", run_checkout, declarations=decl)
        self.assertEqual((self.ready(), self.slot()), ("", ""))
        self.assertNotIn("bind-repeat=", self.srv.run("show-options", "-s", "command-alias").stdout)
        self.assertEqual(self.table("alpha"), "")
        self.assert_silent()                                # nothing painted here: the entry never runs at that layer
        # The direct path: the entry as a program — no run-shell layer, so the gate's refusal is the plugin's own.
        direct_marker = self.ws.path("MARKER")              # never created: the no-execution proof
        direct_checkout = self.ws.checkout("px#(touch %s)y" % direct_marker)
        direct = os.path.realpath(direct_checkout)
        self.fresh_client()
        self.checkout = direct_checkout                     # by_hand()/entry() follow it
        proc = self.by_hand()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("tmux-bind-repeat: plugin path '%s' contains" % direct, proc.stderr)
        self.assertIn("'#('", proc.stderr)
        line = self.message_line("plugin path '%s' contains" % direct, "'#('")   # the message-line mirror
        self.assertIn("'#('", line)
        self.assertEqual((self.ready(), self.slot()), ("", ""))                  # still nothing written
        self.assertNotIn("bind-repeat=", self.srv.run("show-options", "-s", "command-alias").stdout)
        self.assertEqual(self.table("alpha"), "")                                # the declaration never bound anything
        self.assertFalse(os.path.exists(direct_marker), "the plugin ran '#(touch …)'")


class TroubleshootingTests(unittest.TestCase):
    """P1.M3.T3.S3: the README's troubleshooting table answers the two startup symptoms the PRD names (PRD §5) and
    says where a TPM user finds a file failure (G1, G12: readiness is alias usability only)."""

    def test_the_troubleshooting_table_has_the_startup_stale_group_and_file_failure_rows(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            table = "\n".join(line for line in handle.read().splitlines() if line.startswith("|"))
        self.assertIn("| `unknown command: bind-repeat` on startup only |", table)
        self.assertIn("`show-options -s command-alias`", table)
        self.assertIn("synchronously", table)
        self.assertIn("(or a line break, or `$NAME`, `${NAME}`, `#{` or `#(`)", table)
        self.assertIn("| `tmux-bind-repeat: failed to source PATH: …` in the message line at startup (TPM) or on stderr |", table)
        self.assertIn("`@bind-repeat-ready` is `1`", table)
        self.assertIn("| Group remains after editing |", table)
        self.assertIn("`tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>`", table)
        self.assertIn("never clear a shared table", table)

    def test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes(self):
        # BUG-002 docs: the floor message is also what an unreadable tmux -V scheme gets; the README says so.
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        rows = [line for line in lines if line.startswith("| `tmux-bind-repeat: tmux <version> is not supported")]
        self.assertEqual(len(rows), 1, rows)
        self.assertIn("`tmux openbsd-7.6`", rows[0])   # the cause column names the foreign scheme
        self.assertIn("scheme", rows[0])
        paragraph = [line for line in lines if line.startswith("**Why tmux 3.8a.**")]
        self.assertEqual(len(paragraph), 1, paragraph)
        self.assertIn("`tmux openbsd-7.6`", paragraph[0])

    def test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls(self):
        """BUG-003: README admits a quoted ';' as a KEY and the adapter binds it as '\\;', so the removal recipe must
        say the key is written '\\;' in BOTH unbind-key calls (a bare ';' is a tmux command separator and -q hides the
        no-op), and the 'Group remains after editing' row must point at that after the text pinned above."""
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        heads = [i for i, line in enumerate(lines) if line == "## Removal and uninstall"]
        self.assertEqual(len(heads), 1, heads)                        # the anchor #removal-and-uninstall
        end = next((i for i in range(heads[0] + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        section = "\n".join(lines[heads[0]:end])
        self.assertIn("**Remove one key.**", section)
        self.assertIn("`tmux unbind-key -q -T <TABLE> '\\;'`", section)   # both calls, the adapter's own escaping
        self.assertIn("`tmux unbind-key -q -T prefix '\\;'`", section)
        self.assertIn("command separator", section)                       # the reason is stated
        rows = [line for line in lines if line.startswith("| Group remains after editing |")]
        self.assertEqual(len(rows), 1, rows)
        self.assertEqual(rows[0].count("|"), 4, rows[0])                  # still 3 cells
        pinned = "`tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>`"
        self.assertIn(pinned, rows[0])                                   # the text the sibling test pins, verbatim
        self.assertIn("'\\;'", rows[0][rows[0].index(pinned) + len(pinned):])   # the pointer comes AFTER it
        self.assertIn("#removal-and-uninstall", rows[0])


# --- P1.M4.T2.S1: cold start via both recipes, nondefault path, untouched HOME (BR1/BR7/BR9) ----

PRD_DECLARATIONS = (   # PRD §2: one unquoted single command, one quoted two-command string (one argument)
    "bind-repeat M-Up layout-repeat previous-layout",
    "bind-repeat M-n move-repeat 'swap-window -t +1; select-window -t +1'",
)
MEMBER_LINES = (       # list-keys text, byte for byte (R5): the inner separator prints as backslash-semicolon
    "bind-key -r -T layout-repeat M-Up previous-layout\n",
    "bind-key -r -T move-repeat M-n swap-window -t +1 \\; select-window -t +1\n",
)
DISPATCHER_LINES = (   # TWO spaces after bind-key: the -r column is empty (R5)
    "bind-key  -T prefix M-Up switch-client -T layout-repeat \\; send-keys -K \\; refresh-client\n",
    "bind-key  -T prefix M-n switch-client -T move-repeat \\; send-keys -K \\; refresh-client\n",
)
README_FILE_LINE = '"$HOME/.config/tmux/repeat-keys.conf"'                        # README option value, quotes included
DEEP_CHECKOUT = os.path.join("vendor plugins", "release 1.0", "tmux-bind-repeat")  # nondefault, nested, spaced
OWN_OPTIONS = ("@_bind_repeat_alias", "@_bind_repeat_slot", READY)                # server options a load writes


def tree(root):
    """The root's own stat, then (relative path, kind, mode, size, mtime_ns, content digest) of every entry under
    root, sorted: identical lists mean nothing was created, removed, rewritten or re-chmodded (BR9, R8)."""
    info = os.lstat(root)
    out = [(".", "d", oct(info.st_mode & 0o7777), info.st_size, info.st_mtime_ns, "")]
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            path = os.path.join(dirpath, name)
            info = os.lstat(path)
            digest = ""
            if os.path.isfile(path):
                with open(path, "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()[:12]
            out.append((os.path.relpath(path, root), "d" if os.path.isdir(path) else "f",
                        oct(info.st_mode & 0o7777), info.st_size, info.st_mtime_ns, digest))
    return out


def added_removed(before, after):
    """(lines only in after, lines only in before) of two show-options texts, as tmux printed them."""
    return ([line for line in after.splitlines() if line not in before.splitlines()],
            [line for line in before.splitlines() if line not in after.splitlines()])


def bind_repeat_aliases(server):
    """[(index, line)] of command-alias entries whose NAME is exactly bind-repeat, in show-options -s order (R2)."""
    text = server.run("show-options", "-s", "command-alias").stdout
    return [(int(index), line)
            for line, index in re.findall(r'^(command-alias\[(\d+)\] "bind-repeat=.*)$', text, re.M)]


class ColdStartTests(ProductCase):
    """P1.M4.T2.S1: cold-start evidence for BR1 (registering binds nothing), BR7 (an unchanged reload moves
    nothing; unrelated aliases, bindings, options and hooks survive) and BR9 (no install-location assumption, no
    configuration write) on the REAL product through both README recipes. TPM's contract applies to the TPM-like
    loads: the entry runs with its output discarded and its exit swallowed, so every check is an effect on the
    server (research notes R1–R12)."""

    UNRELATED_ALIAS = ("9", '"nav=select-window -t"')       # a user's own alias at a free slot (builtins hold 0..5)
    UNRELATED_ROOT = ("bind-key", "-T", "root", "F1", "display-message", "root F1")
    UNRELATED_HOOK = ("set-hook", "-g", "alert-activity", "display-message activity")

    def second_server(self):
        """A second private server on another socket of the same workspace, started like setUp's; stopped before
        the workspace goes (R9)."""
        srv = brharness.Server(self.ws.path("second.sock"), env=self.ws.env, root=self.ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        return srv

    def seed(self, server):
        """What a user's conf leaves on a fresh server: @plugin (the README line, before the runner), one alias,
        one root binding, one hook — all of which the plugin must leave byte for byte (BR7, R10)."""
        server.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
        server.run("set-option", "-s", "command-alias[%s]" % self.UNRELATED_ALIAS[0], self.UNRELATED_ALIAS[1])
        server.run(*self.UNRELATED_ROOT)
        server.run(*self.UNRELATED_HOOK)

    @staticmethod
    def server_options(server):
        return server.run("show-options", "-s").stdout

    @staticmethod
    def members_of(server, name):
        """Keys bound with -r in table NAME on `server`, sorted (ProductCase.members is pinned to self.srv)."""
        return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name),
                                 server.run("list-keys", "-T", name, check=False).stdout))

    def assert_one_alias(self, server, value):
        """Exactly one command-alias entry named bind-repeat, at the recorded slot, holding `value` (the entry as
        this checkout computes it); readiness is 1 (R2, R12)."""
        entries = bind_repeat_aliases(server)
        self.assertEqual(len(entries), 1, entries)
        slot = server.run("show-options", "-sv", "@_bind_repeat_slot").stdout.strip()
        self.assertEqual(entries[0][0], int(slot))
        self.assertEqual(server.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n"), value)
        self.assertEqual(server.run("show-options", "-sv", READY).stdout.strip(), "1")

    def assert_register_only_footprint(self, before, srv):
        """After a load WITHOUT declarations: keys, global options and hooks are byte-identical to `before`; the
        server options gained exactly the ownership lines and the alias line, all sharing one value, and lost
        nothing; no repeat table exists (R1, R3, R4)."""
        self.assertEqual(srv.snapshot("keys", "options"), before["snapshot"])
        self.assertEqual(srv.run("show-hooks", "-g").stdout, before["hooks"])
        added, removed = added_removed(before["server"], self.server_options(srv))
        self.assertEqual(removed, [])
        slot = srv.run("show-options", "-sv", "@_bind_repeat_slot").stdout.strip()
        self.assertEqual(sorted(line.split()[0] for line in added),
                         sorted(OWN_OPTIONS + ("command-alias[%s]" % slot,)))
        record = srv.run("show-options", "-sv", "@_bind_repeat_alias").stdout.rstrip("\n")
        self.assertEqual(srv.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n"), record)
        self.assertNotEqual(srv.run("list-keys", "-T", "layout-repeat", check=False).returncode, 0)

    def test_register_only_binds_nothing_through_both_recipes(self):
        """BR1/BR7: a cold server that loads the entry WITHOUT declarations keeps every key binding, global option
        and hook byte for byte; the only additions are the alias and its ownership record; no repeat table exists —
        through run-shell (this server) and through the TPM mimic (a second server)."""
        self.seed(self.srv)
        first = {"snapshot": self.srv.snapshot("keys", "options"),
                 "hooks": self.srv.run("show-hooks", "-g").stdout,
                 "server": self.server_options(self.srv)}
        cp = self.explicit_load()                              # README recipe 2 without the source-file line
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))
        self.assert_register_only_footprint(first, self.srv)
        self.assert_one_alias(self.srv, self.value())
        second = self.second_server()
        self.seed(second)
        before = {"snapshot": second.snapshot("keys", "options"),
                  "hooks": second.run("show-hooks", "-g").stdout,
                  "server": self.server_options(second)}
        out = second.load_entrypoint("tpm", self.checkout)     # recipe 1 without @bind-repeat-file, on THAT server
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))   # TPM's contract: assert effects, never rc
        self.assert_register_only_footprint(before, second)
        self.assert_one_alias(second, self.value())

    def test_tpm_like_load_with_the_file_option_binds_what_the_explicit_recipe_binds(self):
        """BR1/BR7: through tmux's own parser, the unquoted single command and the quoted two-command string land as
        the member bindings below with their prefix dispatchers; the TPM-like recipe's list-keys output is byte
        identical to the explicit recipe's on a second server; an unchanged reload moves nothing (R5, R9)."""
        path = self.fixture("\n".join(PRD_DECLARATIONS) + "\n")
        self.tpm_load(path)                                   # @plugin, @bind-repeat-file, THEN the runner (README order)
        second = self.second_server()
        out = second.load_entrypoint("explicit", self.checkout, declarations=path)
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        for srv in (self.srv, second):
            self.assertEqual(srv.run("list-keys", "-T", "layout-repeat").stdout, MEMBER_LINES[0])
            self.assertEqual(srv.run("list-keys", "-T", "move-repeat").stdout, MEMBER_LINES[1])
            self.assertEqual(srv.run("list-keys", "-T", "prefix", "M-Up").stdout, DISPATCHER_LINES[0])
            self.assertEqual(srv.run("list-keys", "-T", "prefix", "M-n").stdout, DISPATCHER_LINES[1])
            self.assertEqual(self.members_of(srv, "layout-repeat"), ["M-Up"])
            self.assertEqual(self.members_of(srv, "move-repeat"), ["M-n"])
            self.assert_one_alias(srv, self.value())
        self.assertEqual(self.srv.snapshot("keys"), second.snapshot("keys"))   # byte-identical keymaps (R9)
        first = (self.srv.snapshot("keys"), self.srv.snapshot("aliases"))
        self.tpm_load(path)                                   # an unchanged reload (BR7): nothing moves
        self.assertEqual((self.srv.snapshot("keys"), self.srv.snapshot("aliases")), first)
        self.assertEqual(len(bind_repeat_aliases(self.srv)), 1)

    def test_nondefault_spaced_checkout_loads_from_an_untouched_home(self):
        """BR9: a checkout at a nested, spaced, nondefault path, loaded TPM-like with the README's own "$HOME/…"
        line (expanded by tmux's config parser), binds the declarations and writes nothing under HOME or the XDG
        directories — the trees are identical down to mode, size, mtime and digest (R6, R7, R8)."""
        deep = self.ws.checkout(DEEP_CHECKOUT)
        conf_dir = os.path.join(self.ws.home, ".config", "tmux")        # the README layout, under the pinned HOME
        os.makedirs(conf_dir)
        declarations = os.path.join(conf_dir, "repeat-keys.conf")
        with open(declarations, "w", encoding="utf-8") as handle:
            handle.write("\n".join(PRD_DECLARATIONS) + "\n")
        with open(os.path.join(self.ws.home, ".tmux.conf"), "w", encoding="utf-8") as handle:   # a user's conf: untouched
            handle.write("set -g status-position top\n")
        readme = self.ws.path("readme.conf")                  # the README's two lines, as a CONFIG file (R6)
        with open(readme, "w", encoding="utf-8") as handle:
            handle.write("set -g @plugin '%s'\nset -g @bind-repeat-file %s\n"
                         % (brharness.PLUGIN_NAME, README_FILE_LINE))
        self.srv.run("source-file", readme)
        self.assertEqual(self.srv.run("show-options", "-gv", "@bind-repeat-file").stdout.strip(), declarations)
        roots = (self.ws.home, self.ws.xdg_config_home, self.ws.xdg_data_home, self.ws.xdg_runtime_dir)
        before = [tree(root) for root in roots]
        options = self.srv.snapshot("options")
        self.assertEqual(sorted(entry[0] for entry in before[0]),
                         sorted([".", ".config", ".tmux.conf", ".config/tmux", ".config/tmux/repeat-keys.conf"]))
        out = self.srv.load_entrypoint("tpm", deep)          # re-sets the same @plugin, then the runner (R10)
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        self.assertEqual([tree(root) for root in roots], before)        # BR9: no configuration write, anywhere
        self.assertEqual(self.srv.snapshot("options"), options)          # BR7: no global option written
        self.assert_one_alias(self.srv, alias_value(os.path.realpath(os.path.join(deep, HELPER))))
        self.assertEqual(self.srv.run("list-keys", "-T", "layout-repeat").stdout, MEMBER_LINES[0])
        self.assertEqual(self.srv.run("list-keys", "-T", "move-repeat").stdout, MEMBER_LINES[1])
        self.assertEqual(self.srv.run("list-keys", "-T", "prefix", "M-n").stdout, DISPATCHER_LINES[1])
        self.assertEqual(self.srv.run("show-options", "-gv", "@bind-repeat-file").stdout.strip(), declarations)


VALID_DECLARATION = "bind-repeat M-Right alpha 'display-message -p ok'"   # the one valid line every file carries
OK_MEMBER = "bind-key -r -T alpha M-Right display-message -p ok\n"        # single-key table: one space (R5)
OK_DISPATCHER = "bind-key  -T prefix M-Right switch-client -T alpha \\; send-keys -K \\; refresh-client\n"

REFUSED = (   # (label, bad line, bad table, bad key or None, fragment after "failed to source PATH: tmux-bind-repeat: ")
    ("empty key", "bind-repeat '' alpha 'display-message -p x'", "alpha", None, "empty KEY; expected"),
    ("empty table", "bind-repeat M-Left '' 'display-message -p x'", "", "M-Left", "empty TABLE for KEY 'M-Left'"),
    ("table root", "bind-repeat M-Left root 'display-message -p x'", "root", "M-Left",
     "reserved TABLE 'root' for KEY 'M-Left': built-in tmux key tables are not owned by bind-repeat"),
    ("table prefix", "bind-repeat M-Left prefix 'display-message -p x'", "prefix", "M-Left",
     "reserved TABLE 'prefix' for KEY 'M-Left': built-in tmux key tables are not owned by bind-repeat"),
    ("table copy-mode-vi", "bind-repeat M-Left copy-mode-vi 'display-message -p x'", "copy-mode-vi", "M-Left",
     "reserved TABLE 'copy-mode-vi' for KEY 'M-Left': built-in tmux key tables are not owned by bind-repeat"),
    ("key Any", "bind-repeat Any beta 'display-message -p x'", "beta", "Any",
     "unsupported KEY 'Any' for TABLE 'beta': wildcard, mouse and wheel keys are not supported"),
    ("missing command", "bind-repeat M-Left alpha", "alpha", "M-Left", "empty COMMAND for KEY 'M-Left' TABLE 'alpha'"),
    ("empty command", "bind-repeat M-Left alpha ''", "alpha", "M-Left", "empty COMMAND for KEY 'M-Left' TABLE 'alpha'"),
    ("blank command", "bind-repeat M-Left alpha '   '", "alpha", "M-Left",
     "blank COMMAND (length 3) for KEY 'M-Left' TABLE 'alpha'"),
    ("fourth argument", "bind-repeat M-Left alpha 'display-message -p x' extra", "alpha", "M-Left",
     "unexpected extra argument after COMMAND (length 5) for KEY 'M-Left' TABLE 'alpha'"),
    ("table with separator", "bind-repeat M-Left 'a;b' 'display-message -p x'", "", "M-Left",
     "invalid TABLE 'a;b' for KEY 'M-Left': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'"),
)


def state(server):
    """Everything unrelated that a refused or refused-again load must leave byte for byte (R2): the keymap and the
    global options, the global hooks and the server options."""
    return {"keys_options": server.snapshot("keys", "options"), "hooks": server.run("show-hooks", "-g").stdout,
            "server": server.run("show-options", "-s").stdout}


def bindings(server, table, key):
    """`list-keys -T TABLE KEY` ('' when unbound or the table is absent) — for ordinary key names only (R5: never
    look up '-' or ';' by key, and a bare ';' argv is a command separator)."""
    return server.run("list-keys", "-T", table, key, check=False).stdout


class InvalidInputTests(ProductCase):
    """P1.M4.T2.S2: BR8 on the real product — a bad declaration is local, names the file and the key/table with a
    remedy, never runs command text, and a pre-existing bind-repeat alias is never hijacked (research R1–R7)."""

    # The failed-source line names the file (this suite's spaced checkout), the key/table and the remedy; the
    # longest one measures ~260 columns, past ProductCase's 160, so the paint would be clipped mid-fragment
    # (the research probes read at 200+). This suite's own clients must be wide enough to show it whole.
    COLS = 300

    def assert_untouched(self, before):
        self.assertEqual(state(self.srv), before)

    def refused_file(self, line):
        """The bad line FIRST, then the valid line; TPM-like load; the client (fresh, attached before) sees the
        message line. Returns the path and asserts tpm_load's contract (its stdout/stderr are always '')."""
        path = self.fixture(line + "\n" + VALID_DECLARATION + "\n")
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        return path

    # ---- test 1
    def test_each_refused_declaration_is_local_names_the_file_and_key_and_leaves_the_rest(self):
        """BR8: for every matrix row the bad key gets neither member nor dispatcher, the valid line beside it is
        installed, keys/options/hooks/server options are byte-identical and the message line names file, key/table
        and remedy (R1, R2, R3). tmux's reserved tables carry its own defaults (prefix even binds M-Left on 3.8a),
        so the bad table's binding for the bad key must stay byte-identical to before, not empty."""
        path = self.fixture(VALID_DECLARATION + "\n")
        self.tpm_load(path)                                   # alias registered; baseline = the valid pair installed
        self.assertEqual(self.table("alpha"), OK_MEMBER)
        before = state(self.srv)
        targets = sorted({(table, key) for _, _, table, key, _ in REFUSED if table and key})
        target_before = {(table, key): bindings(self.srv, table, key) for table, key in targets}
        for label, line, table, key, fragment in REFUSED:
            with self.subTest(case=label):
                path = self.refused_file(line)
                text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", fragment)
                self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: %s" % (path, fragment), text)
                if table == "alpha":
                    self.assertEqual(self.table(table), OK_MEMBER)      # the valid pair beside the bad one
                elif table:                                             # nothing of ours in the refused target
                    self.assertEqual(bindings(self.srv, table, key), target_before[(table, key)])
                else:                                                   # an empty TABLE names no table at all
                    self.assertEqual(self.table(table), "")
                self.assertEqual(self.members("alpha"), ["M-Right"])
                self.assert_untouched(before)
                self.assertFalse(os.path.exists(self.ws.path("sentinel")))

    # ---- test 2
    def test_injection_text_is_never_run_at_registration(self):
        """BR8 / SPEC row: '$(touch S)', '#{{…}}' and 'x;touch S' in KEY, TABLE or COMMAND are refused or bound
        literally, never evaluated — S never exists (R3)."""
        sentinel = self.ws.path("sentinel")
        path = self.fixture(VALID_DECLARATION + "\n")
        self.tpm_load(path)
        before = state(self.srv)
        lines = (   # (line, fragment)
            ("bind-repeat M-Left alpha '$(touch %s)'" % sentinel,
             "cannot bind KEY 'M-Left' in TABLE 'alpha' (tmux exit 1)"),   # tmux's text quoting the command is discarded
            ("bind-repeat M-Left 'x;touch %s' 'display-message -p x'" % sentinel,
             "invalid TABLE 'x;touch %s' for KEY 'M-Left': use ASCII letters, digits, '_' and '-', starting with a "
             "letter, digit or '_'" % sentinel),
            ("bind-repeat '$(touch %s)' alpha 'display-message -p x'" % sentinel,
             "invalid KEY (length %d) for TABLE 'alpha': whitespace and control characters are not a key"
             % len("$(touch %s)" % sentinel)),
            ("bind-repeat '#{pid}' alpha 'display-message -p x'",
             "cannot bind KEY '#{pid}' in TABLE 'alpha' (tmux exit 1)"),
        )
        for line, fragment in lines:
            with self.subTest(line=line):
                path = self.refused_file(line)
                text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", fragment)
                self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: %s" % (path, fragment), text)
                self.assert_untouched(before)
                self.assertFalse(os.path.exists(sentinel))
        # Accepted tmux syntax that would create S if it ran: bound as text, never executed at registration (Task 0).
        path = self.fixture("bind-repeat C-3 alpha 'run-shell \"touch %s\"'\n" % sentinel)
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        bound = [row for row in self.table("alpha").splitlines() if " run-shell " in row]
        self.assertEqual(len(bound), 1)
        self.assertIn(sentinel, bound[0])
        self.assertEqual(self.members("alpha"), ["C-3", "M-Right"])   # C-3 beside the earlier baseline member
        self.assertFalse(os.path.exists(sentinel))

    # ---- test 3
    def test_an_empty_fourth_argument_installs_the_three_field_pair(self):
        """SPEC step 4 limit: an explicit '' fourth argument — and even a fifth after it — is invisible: the
        keymap is byte-identical to the three-field load and the load is silent (R4)."""
        path = self.fixture("bind-repeat C-1 alpha 'display-message -p four'\n")
        self.fresh_client()
        self.tpm_load(path)
        self.assert_silent()
        three_field = self.srv.snapshot("keys")
        for line in ("bind-repeat C-1 alpha 'display-message -p four' ''",
                     "bind-repeat C-1 alpha 'display-message -p four' '' hidden"):
            with self.subTest(line=line):
                self.fixture(line + "\n")
                self.fresh_client()
                self.tpm_load(path)
                self.assert_silent()
                self.assertEqual(self.srv.snapshot("keys"), three_field)
                self.assertEqual(self.table("alpha"), "bind-key -r -T alpha C-1 display-message -p four\n")
                self.assertEqual(bindings(self.srv, "prefix", "C-1"),
                                 "bind-key  -T prefix C-1 switch-client -T alpha \\; send-keys -K \\; refresh-client\n")

    # ---- test 4
    def test_trailing_separator_dash_and_semicolon_keys_bind_the_documented_way(self):
        """BR1/BR8: a final ';' in COMMAND is dropped by tmux, a leading '-' key and a literal ';' key are accepted;
        all three are silent and listed exactly as measured — never looked up by key for '-' and ';' (R4, R5)."""
        path = self.fixture("bind-repeat C-2 alpha 'display-message -p trailing;'\n"
                            "bind-repeat - dash 'display-message -p dash'\n"
                            "bind-repeat ';' semi 'display-message -p semi'\n")
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        self.assertEqual(self.table("alpha"), "bind-key -r -T alpha C-2 display-message -p trailing\n")
        self.assertEqual(bindings(self.srv, "prefix", "C-2"),
                         "bind-key  -T prefix C-2 switch-client -T alpha \\; send-keys -K \\; refresh-client\n")
        self.assertEqual(self.table("dash"), "bind-key -r -T dash - display-message -p dash\n")
        self.assertEqual(self.members("dash"), ["-"])
        self.assertRegex(self.table("prefix"),   # the prefix table keeps tmux's own defaults: flag and key are
                         # padded to the table's widest, so only the gaps between the fixed fields are pinned
                         r"bind-key\s+-T prefix -\s+switch-client -T dash \\; send-keys -K \\; refresh-client\n")
        self.assertEqual(self.table("semi"), "bind-key -r -T semi \\; display-message -p semi\n")
        self.assertEqual(self.members("semi"), ["\\;"])
        self.assertEqual(self.srv.run("list-keys", "-T", "prefix", "\\;", check=False).stdout,
                         "bind-key  -T prefix \\; switch-client -T semi \\; send-keys -K \\; refresh-client\n")

    # ---- test 4b (BUG-003): the removal recipe's trap for the ';' key, on a real server
    def test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds(self):
        """BUG-003: at the tmux CLI boundary a bare ';' argv element is a command separator, so `unbind-key -q -T
        semi ';'` exits 0 in silence and changes nothing (the README trap); written '\\;' — the adapter's KEY_ARG — in
        both calls it removes the member, its table (last member) and the prefix dispatcher (R2, R5)."""
        path = self.fixture("bind-repeat ';' semi 'display-message -p semi'\n")
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        member = "bind-key -r -T semi \\; display-message -p semi\n"
        dispatcher = r"bind-key\s+-T prefix\s+\\;\s+switch-client -T semi \\; send-keys -K \\; refresh-client\n"
        self.assertEqual(self.table("semi"), member)
        self.assertRegex(self.table("prefix"), dispatcher)
        before = self.srv.snapshot("keys")
        for table in ("semi", "prefix"):                                # the documented recipe with the key written bare
            cp = self.srv.run("unbind-key", "-q", "-T", table, ";", check=False)
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), table)   # -q: silent, rc 0
        self.assertEqual(self.srv.snapshot("keys"), before)             # and NOT ONE binding changed
        self.assertEqual(unbind_group(self.srv, "\\;", "semi"), [0, 0])   # the README's '\;' in both calls
        cp = self.srv.run("list-keys", "-T", "semi", check=False)       # the last member took the table
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", "table semi doesn't exist\n"))
        cp = self.srv.run("list-keys", "-T", "prefix", "\\;", check=False)
        self.assertEqual((cp.returncode, cp.stdout), (1, ""))           # the dispatcher is gone
        self.assertIn("unknown key", cp.stderr)
        self.assertNotRegex(self.table("prefix"), dispatcher)

    # ---- test 5
    def test_a_foreign_bind_repeat_alias_is_preserved_and_the_file_is_skipped(self):
        """BR8 'a pre-existing bind-repeat': a bind-repeat alias this checkout did not install is preserved byte for
        byte, nothing of ours is written, the declarations file is never sourced (the alias is a touch trap that must
        not fire) and the message names the slot and the remedy (R7)."""
        path = self.fixture(VALID_DECLARATION + "\n")
        self.srv.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
        self.srv.run("set-option", "-g", "@bind-repeat-file", path)       # what tpm_load(file) would set (R10)
        trap = self.ws.path("sentinel-foreign")
        foreign = 'bind-repeat=run-shell "touch %s"' % trap
        self.srv.run("set-option", "-s", "command-alias[9]", foreign)    # builtins hold 0..5 on 3.8a
        self.srv.run("set-option", "-s", "command-alias[10]", "nav=select-window -t")
        before = state(self.srv)
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        text = self.message_line("tmux-bind-repeat:", "command-alias[9]", "remove it or rename yours")
        self.assertIn("tmux-bind-repeat: command alias bind-repeat at command-alias[9] was not installed by this "
                      "checkout (it does not match the ownership record); remove it or rename yours", text)
        self.assertFalse(os.path.exists(trap))
        self.assertEqual(self.read("command-alias[9]"), foreign)
        self.assertEqual(self.read("command-alias[10]"), "nav=select-window -t")
        self.assertEqual((self.read("@_bind_repeat_alias"), self.read("@_bind_repeat_slot"), self.ready()),
                         ("", "", ""))
        self.assertNotEqual(self.srv.run("list-keys", "-T", "alpha", check=False).returncode, 0)
        self.assert_untouched(before)

    # ---- test 6
    def test_the_explicit_recipe_reports_the_failed_file_and_keeps_the_alias_usable(self):
        """BR8 via run-shell '<entry>': rc 1 and the ''entry'' returned 1 report on stdout, the message line painted,
        alias, record and readiness intact, the guard option unset, the valid pair installed (R6, G1)."""
        path = self.fixture("bind-repeat M-Left alpha 'display-message -p x' extra\n" + VALID_DECLARATION + "\n")
        self.srv.run("set-option", "-g", "@bind-repeat-file", path)
        default_m_left = bindings(self.srv, "prefix", "M-Left")
        self.fresh_client()
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "''%s'' returned 1\n" % self.entry(), ""))
        fragment = "unexpected extra argument after COMMAND (length 5) for KEY 'M-Left' TABLE 'alpha'"
        text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", fragment)
        self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: %s" % (path, fragment), text)
        self.assertEqual((self.ready(), self.alias(), self.read(SOURCING, "-gv")), ("1", self.value(), ""))
        self.assertEqual((self.table("alpha"), self.members("alpha")), (OK_MEMBER, ["M-Right"]))
        self.assertEqual(bindings(self.srv, "prefix", "M-Left"), default_m_left)


# --- P1.M4.T2.S3: ownership/error paths, two servers, concurrency, hot-path trace (BR7/BR9) ----

SPEC_DECLARATIONS = ("bind-repeat a alpha 'set-option -ag @trace A'",    # SPEC lines 22–24: the acceptance fixture
                     "bind-repeat b alpha 'set-option -ag @trace B'",
                     "bind-repeat d beta 'set-option -ag @trace D'")
HOT_CONF = ("set -g initial-repeat-time %d" % brharness.REPEAT_MS,   # pins 600/600 for the burst (R5)
            "set -g repeat-time %d" % brharness.REPEAT_MS)
PREFIX = b"\x02"                       # C-b: the default prefix; the generated conf never changes it
BURST = PREFIX + b"abbz" + PREFIX + b"dddy" + PREFIX + b"abz" + PREFIX + b"ddy" + PREFIX + b"a"   # 20 keys
BURST_TRACE = "ABBDDDABDDA"            # entries A, members B/D; the nonmembers z/y fall through to the pane
BURST_PANE = b"zyzy"
DISPATCHER = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client\n"   # TWO spaces (R5)
SHIM = ('#!/bin/sh\n# PATH shim: log every sh the server\'s job shell resolves through PATH, then be the real one\n'
        'printf \'%s\\n\' "$*" >> "@@"\nexec /bin/sh "$@"\n')   # @@ -> the log path
RACE_JOBS = 12                         # what the entry's write_alias comment was probed with (R3)
UNRELATED_ALIAS = ("9", '"nav=select-window -t"')   # a user's own alias at a free slot (builtins hold 0..5, R1)
NOTHING = ([], "", "", "")             # owned_summary() of a server without the plugin


def processes_mentioning(*needles):
    """[(pid, cmdline)] of every process whose NUL-separated cmdline contains any needle (bytes): the process trace
    that needs no strace and no pgrep pattern (which would match its own caller)."""
    found = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open("/proc/%s/cmdline" % entry, "rb") as handle:
                cmdline = handle.read()
        except OSError:                       # exited between listdir and read
            continue
        if any(needle in cmdline for needle in needles):
            found.append((int(entry), cmdline))
    return found


def owned_summary(server):
    """(bind-repeat entries, recorded slot, record value, readiness) — the whole ownership state; NOTHING without us."""
    return (bind_repeat_aliases(server),
            server.run("show-options", "-sv", "@_bind_repeat_slot", check=False).stdout.rstrip("\n"),
            server.run("show-options", "-sv", "@_bind_repeat_alias", check=False).stdout.rstrip("\n"),
            server.run("show-options", "-sv", READY, check=False).stdout.rstrip("\n"))


def full_state(server):
    """Everything unrelated that an action on ANOTHER server (or an uninstall) must leave byte for byte."""
    return (server.snapshot("keys", "options", "aliases"), server.run("show-options", "-s").stdout,
            server.run("show-hooks", "-g").stdout)


def repeat_keys(server, name):
    """Keys bound with -r in table NAME on `server`, sorted (ProductCase.members is pinned to self.srv)."""
    return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name),
                             server.run("list-keys", "-T", name, check=False).stdout))


def without_line(text, line):
    return text[:0].join(other for other in text.splitlines(True) if other != line)   # str or bytes


def unbind_group(server, key, table):
    """The SPEC snippet / README line 82: both unbind-key -q calls' exit statuses."""
    return [server.run("unbind-key", "-q", "-T", table, key, check=False).returncode,
            server.run("unbind-key", "-q", "-T", "prefix", key, check=False).returncode]


def uninstall(server, slot, *, file_option=False):
    """The README recipe: the owned array element, both record options and readiness are SERVER options (-su; -gu
    leaves them, R1). The user's @bind-repeat-file is a global session option and a separate, optional step."""
    calls = [("set-option", "-su", "command-alias[%s]" % slot), ("set-option", "-su", "@_bind_repeat_alias"),
             ("set-option", "-su", "@_bind_repeat_slot"), ("set-option", "-su", READY)]
    if file_option:
        calls.append(("set-option", "-gu", FILE_OPTION))
    return [server.run(*call, check=False).returncode for call in calls]


def shim_lines(log):
    """{'helper': [lines naming HELPER], 'other': [the rest]} of the PATH shim's log."""
    with open(log, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    return {"helper": [line for line in lines if HELPER in line],
            "other": [line for line in lines if HELPER not in line]}


def line_count(path):
    """Lines of a log that may not exist yet (0): race jobs create it as they exit, and wait_until evaluates its
    predicate with no try/except."""
    try:
        with open(path, encoding="utf-8") as handle:
            return len(handle.read().splitlines())
    except FileNotFoundError:
        return 0


class IsolationTraceTests(ProductCase):
    """P1.M4.T2.S3: BR9 on the real product — two servers from one checkout are independent, simultaneous loads
    collapse to one alias, the hot path spawns nothing, and the two removal texts work as published (research R1–R6)."""

    def needles(self):
        """The entry as tmux was given it, and the physical helper path the alias carries (adapter jobs)."""
        return self.entry().encode(), os.path.realpath(os.path.join(self.checkout, HELPER)).encode()

    def peer_server(self, command="sleep 60"):
        """A second private server on another socket of the same workspace (mirrors ColdStartTests.second_server)."""
        srv = brharness.Server(self.ws.path("peer.sock"), env=self.ws.env, root=self.ws.root)
        self.addCleanup(srv.stop)
        srv.start([], command)
        return srv

    def assert_owned(self, server, slot):
        """Exactly one bind-repeat entry at `slot`, the record names the same slot and value, readiness is 1."""
        entries, record_slot, record, ready = owned_summary(server)
        self.assertEqual([index for index, _ in entries], [int(slot)])
        self.assertEqual((record_slot, ready), (slot, "1"))
        self.assertEqual(record, self.value())
        self.assertEqual(server.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n"),
                         self.value())

    def race(self, jobs=RACE_JOBS):
        """`jobs` entry points as background run-shell jobs from ONE command list — as simultaneous as reloads get.
        Each job appends a line to a log when its entry exits: the deterministic completion signal (R3)."""
        log = self.ws.path("race.log")
        job = "%s; echo done >> %s" % (shlex.quote(self.entry()), shlex.quote(log))
        argv = []
        for _ in range(jobs):
            argv += ["run-shell", "-b", job, "\\;"]
        cp = self.srv.run(*argv[:-1], check=False)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        needles = self.needles()

        def race_done():
            return line_count(log) == jobs and not processes_mentioning(*needles)
        brharness.wait_until(race_done, timeout=20)   # the log may not exist yet: wait_until has no try/except

    # ---- test 1
    def test_two_private_servers_from_one_checkout_register_and_uninstall_independently(self):
        """BR9 'two servers': one checkout loaded on two private servers claims each server's own lowest free slot,
        record and readiness; a readiness loss, the full uninstall and a reload on one server never touch the other."""
        peer = self.peer_server()
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        self.tpm_load(path)                                   # server 1: TPM-like, bare -> its own lowest free slot
        slot = self.slot()                                    # measured 6 on 3.8a (builtins hold 0..5); never hardcoded
        peer.run("set-option", "-s", "command-alias[%s]" % slot, UNRELATED_ALIAS[1])   # THAT slot is taken there
        out = peer.load_entrypoint("explicit", self.checkout, declarations=path)       # server 2: explicit -> the next
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        self.assert_owned(self.srv, slot)
        self.assert_owned(peer, str(int(slot) + 1))
        for server in (self.srv, peer):
            self.assertEqual((repeat_keys(server, "alpha"), repeat_keys(server, "beta")), (["a", "b"], ["d"]))
        self.assertEqual(self.srv.snapshot("keys"), peer.snapshot("keys"))      # one keymap, two registrations
        untouched = full_state(peer)
        self.srv.run("set-option", "-s", "-u", READY)                           # readiness lost on server 1 only
        self.assertEqual((self.ready(), peer.run("show-options", "-sv", READY).stdout.strip()), ("", "1"))
        self.assertEqual(full_state(peer), untouched)
        self.tpm_load(path)                                   # reload restores readiness 1; the slot stays
        self.assert_owned(self.srv, slot)
        self.assertEqual(uninstall(self.srv, slot), [0, 0, 0, 0])    # full uninstall on server 1
        self.assertEqual(owned_summary(self.srv), NOTHING)
        self.assertEqual(repeat_keys(self.srv, "alpha"), ["a", "b"])   # bindings are native: they survive
        self.assertEqual(full_state(peer), untouched)               # server 2: byte for byte
        self.tpm_load(path)                                   # reinstall from scratch on server 1
        self.assert_owned(self.srv, slot)
        self.assertEqual(full_state(peer), untouched)

    # ---- test 2
    def test_simultaneous_loads_on_one_server_leave_one_alias_one_slot_and_readiness(self):
        """SPEC 'simultaneous reload' / G9: 12 racing entry points on one bare server leave one entry at one slot,
        the record and readiness 1, with no refusal; with a declarations file the end state is the same plus the
        members (individual jobs may be refused by the recursion guard there — by design, R3)."""
        self.race()                                           # alias only: nothing may be refused
        slot = self.slot()
        self.assert_owned(self.srv, slot)
        self.assertEqual(len(bind_repeat_aliases(self.srv)), 1)
        self.assert_silent()
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        self.srv.run("set-option", "-g", FILE_OPTION, path)
        self.race()                                           # with the file: same end state
        self.assert_owned(self.srv, slot)
        self.assertEqual((repeat_keys(self.srv, "alpha"), repeat_keys(self.srv, "beta")), (["a", "b"], ["d"]))

    # ---- test 3
    def test_the_hot_path_runs_no_plugin_process_during_a_twenty_key_burst(self):
        """BR9 / SPEC 'Hot path': with a PATH shim logging every sh the server spawns, setup costs one helper per
        declaration (3) and a 20-key burst of prefix, members and nonmembers costs ZERO — traced by the shim log and
        by /proc — while @trace and the pane prove native delivery and native expiry (R4, R5)."""
        shim = self.ws.path("shim")
        os.mkdir(shim)
        log = self.ws.path("shim.log")
        with open(os.path.join(shim, "sh"), "w", encoding="utf-8") as handle:
            handle.write(SHIM.replace("@@", log))
        os.chmod(os.path.join(shim, "sh"), 0o755)
        srv = brharness.Server(self.ws.path("hot.sock"), env=dict(self.ws.env, PATH="%s:/usr/bin:/bin" % shim),
                               root=self.ws.root)
        self.addCleanup(srv.stop)
        srv.start_recorder(HOT_CONF)                          # pane: stty raw -echo; cat >> pane.bin
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        out = srv.load_entrypoint("explicit", self.checkout, declarations=path)
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        client = brharness.PtyClient(srv).attach()
        self.addCleanup(client.close)
        needles = self.needles()
        brharness.wait_until(lambda: not processes_mentioning(*needles))   # setup is synchronous: nothing of ours left
        setup = shim_lines(log)
        self.assertEqual(len(setup["helper"]), 3)                  # one bounded helper per declaration is acceptable
        for line in setup["helper"]:
            self.assertIn(os.path.realpath(os.path.join(self.checkout, HELPER)), line)
        slot = srv.run("show-options", "-sv", "@_bind_repeat_slot").stdout.strip()
        pid = srv.run("display-message", "-p", "#{pid}").stdout.strip()
        srv.clear_pane_bytes()
        client.send(BURST)                                    # 20 keys in one write: well inside 600 ms
        brharness.wait_until(lambda: srv.trace() == BURST_TRACE)
        client.wait_table("root")                             # native expiry ends the burst; no plugin timer
        self.assertEqual(srv.pane_bytes(), BURST_PANE)             # each nonmember delivered once
        self.assertEqual(shim_lines(log), setup)                   # zero sh invocations in 20 keypresses
        self.assertEqual(processes_mentioning(*needles), [])       # zero workers
        self.assertEqual(srv.run("display-message", "-p", "#{pid}").stdout.strip(), pid)   # the same server
        self.assertEqual(owned_summary(srv)[1:], (slot, self.value(), "1"))

    # ---- test 4
    def test_the_removal_snippet_unbinds_exactly_the_two_bindings_and_is_idempotent(self):
        """SPEC 'Reload and removal' / README line 82: `unbind-key -q -T TABLE KEY; unbind-key -q -T prefix KEY`
        removes only the member and its dispatcher, leaves alias, record and readiness, is silent when repeated, and
        the still-registered alias rebinds on the next source-file; the last member takes the table with it (R2)."""
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        fresh = self.srv.snapshot("keys")
        native_d = [line for line in fresh.splitlines(True)       # prefix d is bound natively (detach-client):
                    if re.match(rb"bind-key + -T prefix +d +detach-client", line)]   # the 'd' dispatcher replaces it
        self.assertEqual(len(native_d), 1)
        self.tpm_load(path)
        installed = self.srv.snapshot("keys")
        owned = owned_summary(self.srv)
        self.assertEqual(self.srv.run("list-keys", "-T", "prefix", "a").stdout, DISPATCHER % ("a", "alpha"))
        prefix_installed = self.srv.run("list-keys", "-T", "prefix").stdout
        padded = [line for line in prefix_installed.splitlines(True)       # the full listing pads to the table
                  if re.match(r"bind-key + -T prefix a +switch-client -T alpha ", line)]
        self.assertEqual(len(padded), 1)
        self.assertEqual(unbind_group(self.srv, "a", "alpha"), [0, 0])
        self.assertEqual(self.srv.run("list-keys", "-T", "alpha").stdout,
                         "bind-key -r -T alpha b set-option -ag @trace B\n")
        cp = self.srv.run("list-keys", "-T", "prefix", "a", check=False)   # the error text is on STDERR (3.8a, R2)
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", "unknown key: a\n"))
        self.assertEqual(self.srv.run("list-keys", "-T", "prefix").stdout, without_line(prefix_installed, padded[0]))
        self.assertEqual(owned_summary(self.srv), owned)                 # alias and metadata stay
        after = self.srv.snapshot("keys")
        self.assertEqual(unbind_group(self.srv, "a", "alpha"), [0, 0])   # -q: a second run is silent
        self.assertEqual(self.srv.snapshot("keys"), after)
        self.assertEqual(unbind_group(self.srv, "b", "alpha"), [0, 0])   # the last member takes the table
        cp = self.srv.run("list-keys", "-T", "alpha", check=False)
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", "table alpha doesn't exist\n"))
        self.assertEqual(unbind_group(self.srv, "d", "beta"), [0, 0])    # the other group likewise
        cp = self.srv.run("list-keys", "-T", "beta", check=False)
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", "table beta doesn't exist\n"))
        self.assertEqual(unbind_group(self.srv, "a", "alpha"), [0, 0])   # already gone: still silent
        self.assertEqual(self.srv.snapshot("keys"), without_line(fresh, native_d[0]))
        # back to the pre-install keymap, except prefix d: the dispatcher replaced the native detach-client
        # binding there and unbinding cannot restore it — the user rebinds it (README: "restore your previous
        # prefix binding, if any"); every other line, root d included, is byte-identical.
        self.assertEqual(owned_summary(self.srv), owned)                # … with only alias/metadata left
        cp = self.srv.run("unbind-key", "-T", "alpha", "a", check=False)   # without -q, on a GONE table: rc 1 (R2)
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", "table alpha doesn't exist\n"))   # why -q
        self.srv.run("source-file", path)                             # the alias still registers
        self.assertEqual(self.srv.snapshot("keys"), installed)

    # ---- test 5
    def test_the_uninstall_recipe_removes_alias_record_and_readiness_only_and_is_idempotent(self):
        """SPEC 'plus owned metadata' / P1.M5.T3.S1: set-option -su 'command-alias[N]' and -su on the three record
        options (SERVER options — -gu leaves them, R1) remove exactly the plugin's footprint; the user's alias,
        bindings and hooks are byte-identical; a second run is all zeros; bind-repeat is then an unknown command and
        a reload re-registers from scratch (lowest free slot, readiness 1)."""
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        self.srv.run("set-option", "-s", "command-alias[%s]" % UNRELATED_ALIAS[0], UNRELATED_ALIAS[1])
        hooks = self.srv.run("show-hooks", "-g").stdout
        self.tpm_load(path)
        slot = self.slot()
        self.assertNotEqual(slot, UNRELATED_ALIAS[0])
        installed = self.srv.snapshot("keys")
        self.assertEqual(uninstall(self.srv, slot, file_option=True), [0, 0, 0, 0, 0])
        self.assertEqual(owned_summary(self.srv), NOTHING)
        cp = self.srv.run("show-options", "-sv", "command-alias[%s]" % slot, check=False)
        self.assertEqual((cp.returncode, cp.stdout.strip()), (0, ""))   # a removed element reads back empty (rc 0)
        self.assertEqual(self.read("command-alias[%s]" % UNRELATED_ALIAS[0]), UNRELATED_ALIAS[1])   # the user's alias
        server_options = self.srv.run("show-options", "-s").stdout
        for name in ("@_bind_repeat_alias", "@_bind_repeat_slot", READY):
            self.assertNotRegex(server_options, r"(?m)^%s " % re.escape(name))
        cp = self.srv.run("show-options", "-gv", FILE_OPTION, check=False)
        self.assertEqual((cp.returncode, cp.stdout.strip()), (1, ""))   # our line unset: tmux refuses the read
        self.assertEqual(self.srv.snapshot("keys"), installed)         # native bindings survive (SPEC line 107)
        self.assertEqual(self.srv.run("show-hooks", "-g").stdout, hooks)
        self.assertEqual(uninstall(self.srv, slot, file_option=True), [0, 0, 0, 0, 0])   # idempotent
        cp = self.srv.run("source-file", path, check=False)             # the alias is really gone
        self.assertEqual(cp.returncode, 1)
        self.assertIn("unknown command: bind-repeat", cp.stdout + cp.stderr)
        self.tpm_load(None)                                             # reinstall: lowest free slot, fresh record
        self.assertEqual(self.slot(), slot)                             # the same lowest free slot as before
        self.assert_owned(self.srv, slot)
        self.assertEqual(self.srv.snapshot("keys"), installed)


if __name__ == "__main__":
    unittest.main()
