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
"""

import glob
import os
import re
import shutil
import stat
import subprocess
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
DUMP = 'trap \'printf "%s\\0%s" "${PLUGIN_DIR-}" "${SOCKET-}"; t display-message -p probe\' 0; . "$0"'
MALFORMED_TRIPLES = (",", ",1,0", "abc", "abc,1", "abc,1,", "a,,0", "a,b,c,d")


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


class ContextTests(AdapterCase):
    """Direct execution with the recording tmux shim first on PATH: no server, no socket, nothing to reach."""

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
        for socket in ("abc", self.ws.path("s ocket.sock")):
            with self.subTest(socket=socket):
                if os.path.exists(self.log):
                    os.remove(self.log)
                proc = self.run_entry(tmux=socket + ",603788,0")
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                for argv in self.tmux_argv():   # none yet (P1.M3.T1.S2 adds the gate); any call must name the socket
                    self.assertEqual(argv[:3], ["-N", "-S", socket], argv)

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
                self.assertEqual(self.tmux_argv(), [["-N", "-S", socket, "display-message", "-p", "probe"]])


class RegistrationCase(unittest.TestCase):
    """A private pinned server whose run-shell jobs see a recording tmux shim first on PATH, plus a spaced-path
    checkout of the repository (the entry included, exec bit preserved). Reused by the P1.M4.T2 suites."""

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        shim_dir = ws.path("shim")
        os.mkdir(shim_dir)
        self.log = ws.path("tmux.argv")
        with open(os.path.join(shim_dir, "tmux"), "w", encoding="utf-8") as shim:   # log path baked in: jobs carry no extra env
            shim.write('#!/bin/sh\n{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "' + self.log + '"\nexit 0\n')
        os.chmod(os.path.join(shim_dir, "tmux"), 0o755)
        env = ws.env
        env["PATH"] = shim_dir + os.pathsep + env["PATH"]
        self.srv = brharness.Server(ws.socket_path, env=env, root=ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()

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


if __name__ == "__main__":
    unittest.main()
