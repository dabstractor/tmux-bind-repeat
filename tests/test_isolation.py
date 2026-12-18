"""Isolation tests for tests/brharness.py (SPEC.md, "Standalone implementation checklist" item 1).

Item 1: "Write tests/test_isolation.py first. Stub the transport, prove that a
missing or foreign socket is rejected before spawning tmux, then build the
isolated PTY harness described below."

These cases pin two contracts:
  * Workspace builds a private temporary workspace whose child environment is
    an exact whitelist — the ambient environment (the suite itself runs inside
    the user's live tmux server) must never leak into a child process.
  * Server is fail-closed: every refusal (empty command, kill-server, foreign
    socket, missing socket, non-socket path) happens before any tmux
    subprocess, and a missing tmux binary fails the whole suite at import —
    a clear failure, never a silent green run.

Class identity note: attributes are always read through the brharness module
(``brharness.HarnessError``) instead of frozen module-level aliases, because
FailNotSkipTests reloads the module (the "error at import" proof) and a
reload must not leave stale exception classes behind.
"""

import importlib
import os
import shutil
import socket
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

import brharness


def bind_unix_socket(path):
    """Bind (but do not listen on) an AF_UNIX socket at path; returns the socket."""
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.bind(path)
    return sock


class WorkspaceEnvTests(unittest.TestCase):
    def make_ws(self, **overrides):
        ws = brharness.Workspace(**overrides)
        self.addCleanup(ws.close)
        return ws

    def test_env_is_exactly_the_whitelist_with_fixed_values(self):
        ws = self.make_ws()
        self.assertEqual(set(ws.env), set(brharness.ENV_WHITELIST))
        self.assertEqual(ws.env["PATH"], "/usr/bin:/bin")
        self.assertEqual(ws.env["LANG"], "C")
        self.assertEqual(ws.env["SHELL"], "/bin/sh")
        self.assertEqual(ws.env["HOME"], ws.home)
        self.assertEqual(ws.env["XDG_CONFIG_HOME"], ws.xdg_config_home)
        self.assertEqual(ws.env["XDG_DATA_HOME"], ws.xdg_data_home)
        self.assertEqual(ws.env["XDG_RUNTIME_DIR"], ws.xdg_runtime_dir)

    def test_inherited_tmux_and_shell_startup_variables_never_leak(self):
        dirty = {
            "TMUX": "/tmp/tmux-1000/default,1,0",
            "TMUX_PANE": "%0",
            "TMUX_TMPDIR": "/tmp/tmux-1000",
            "HOME": "/real",
            "ENV": "/x",
            "BASH_ENV": "/y",
            "LC_ALL": "C.UTF-8",
            "USER": "me",
        }
        with mock.patch.dict(os.environ, dirty):
            ws = self.make_ws()
            for key in ("TMUX", "TMUX_PANE", "TMUX_TMPDIR", "ENV", "BASH_ENV", "LC_ALL", "USER"):
                self.assertNotIn(key, ws.env)
            self.assertEqual(ws.env["HOME"], ws.home)  # private dir, not the inherited /real
        with mock.patch.dict(os.environ, {"TMUX": "", "TMUX_PANE": "", "TMUX_TMPDIR": ""}):
            ws2 = self.make_ws()
            for key in ("TMUX", "TMUX_PANE", "TMUX_TMPDIR"):
                self.assertNotIn(key, ws2.env)  # even empty values stay out

    def test_missing_term_defaults_to_screen(self):
        with mock.patch.dict(os.environ, clear=True):
            ws = self.make_ws()
            self.assertEqual(ws.env["TERM"], "screen")

    def test_private_directories_exist_under_root_with_private_modes(self):
        ws = self.make_ws()
        dirs = (ws.home, ws.xdg_config_home, ws.xdg_data_home, ws.xdg_runtime_dir)
        for path in dirs:
            self.assertTrue(os.path.isdir(path), path)
            self.assertEqual(os.path.commonpath([ws.root, path]), ws.root)
        runtime_mode = stat.S_IMODE(os.stat(ws.xdg_runtime_dir).st_mode)
        self.assertEqual(runtime_mode, 0o700)
        self.assertNotEqual(ws.root, os.path.expanduser("~"))
        self.assertNotEqual(ws.home, os.environ.get("HOME"))

    def test_socket_path_is_absolute_under_root_and_initially_absent(self):
        ws = self.make_ws()
        self.assertTrue(os.path.isabs(ws.socket_path))
        self.assertEqual(os.path.commonpath([ws.root, ws.socket_path]), ws.root)
        self.assertEqual(os.path.basename(ws.socket_path), "s.sock")
        self.assertFalse(os.path.lexists(ws.socket_path))

    def test_overrides_only_for_tunable_keys(self):
        ws = self.make_ws(LANG="C.UTF-8")
        self.assertEqual(ws.env["LANG"], "C.UTF-8")
        for bad in ({"HOME": "/"}, {"TMUX": "x"}, {"PATH": ""}, {"TERM": 3}):
            with self.subTest(**bad):
                with self.assertRaises(brharness.HarnessError):
                    brharness.Workspace(**bad)

    def test_env_is_a_fresh_copy_each_access(self):
        ws = self.make_ws()
        snapshot = ws.env
        snapshot["X"] = "1"
        self.assertNotIn("X", ws.env)
        self.assertIsNot(ws.env, ws.env)

    def test_close_removes_root_even_when_body_raises(self):
        roots = []
        with self.assertRaises(RuntimeError):
            with brharness.Workspace() as ws:
                roots.append(ws.root)
                raise RuntimeError("boom")
        self.assertTrue(roots)
        self.assertFalse(os.path.exists(roots[0]))
        ws = brharness.Workspace()
        root = ws.root
        ws.close()
        ws.close()  # idempotent
        self.assertFalse(os.path.exists(root))


class ServerRejectsBeforeSpawnTests(unittest.TestCase):
    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)

    def make_server(self, socket=None, **kw):
        kw.setdefault("env", self.ws.env)
        kw.setdefault("root", self.ws.root)
        return brharness.Server(socket if socket is not None else self.ws.socket_path, **kw)

    def test_relative_socket_rejected_at_construction(self):
        with self.assertRaises(brharness.HarnessError):
            self.make_server(socket="s.sock")

    def test_socket_outside_root_rejected_at_construction(self):
        other_root = tempfile.mkdtemp(prefix="outside-")
        self.addCleanup(shutil.rmtree, other_root, ignore_errors=True)
        with self.assertRaises(brharness.HarnessError):
            self.make_server(socket=os.path.join(other_root, "x.sock"))
        # A sibling directory whose name merely extends the root prefix must not pass either.
        sibling = self.ws.root + "-evil"
        with self.assertRaises(brharness.HarnessError):
            self.make_server(socket=os.path.join(sibling, "s.sock"))

    def test_env_containing_tmux_variable_rejected(self):
        for key in brharness.FORBIDDEN_ENV:
            env = dict(self.ws.env)
            env[key] = ""  # empty value counts
            with self.subTest(key=key):
                with self.assertRaises(brharness.HarnessError):
                    self.make_server(env=env)

    def test_missing_socket_rejected_without_spawn(self):
        srv = self.make_server()
        with mock.patch("brharness.subprocess.run") as run_mock, \
                mock.patch.object(brharness.Server, "_spawn") as spawn_mock:
            with self.assertRaises(brharness.HarnessError):
                srv.run("display-message", "-p", "#{pid}")
            run_mock.assert_not_called()
            spawn_mock.assert_not_called()

    def test_regular_file_instead_of_socket_rejected_without_spawn(self):
        with open(self.ws.socket_path, "w", encoding="utf-8") as f:
            f.write("not a socket")
        srv = self.make_server()
        with mock.patch("brharness.subprocess.run") as run_mock:
            with self.assertRaises(brharness.HarnessError):
                srv.run("display-message", "-p", "#{pid}")
            run_mock.assert_not_called()

    def test_empty_command_rejected_without_spawn(self):
        sock = bind_unix_socket(self.ws.socket_path)
        self.addCleanup(sock.close)
        srv = self.make_server()
        with mock.patch("brharness.subprocess.run") as run_mock:
            with self.assertRaises(brharness.HarnessError):
                srv.run()
            run_mock.assert_not_called()

    def test_kill_server_rejected_without_spawn(self):
        sock = bind_unix_socket(self.ws.socket_path)
        self.addCleanup(sock.close)
        srv = self.make_server()
        with mock.patch("brharness.subprocess.run") as run_mock:
            with self.assertRaises(brharness.HarnessError):
                srv.run("kill-server")
            run_mock.assert_not_called()


class ServerTransportTests(unittest.TestCase):
    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)

    def make_server(self, **kw):
        kw.setdefault("env", self.ws.env)
        kw.setdefault("root", self.ws.root)
        return brharness.Server(kw.pop("socket", self.ws.socket_path), **kw)

    def bind_owned(self):
        sock = bind_unix_socket(self.ws.socket_path)
        self.addCleanup(sock.close)
        return sock

    def fake_completed(self, returncode=0, stdout="", stderr=""):
        return subprocess.CompletedProcess(
            args=[], returncode=returncode, stdout=stdout, stderr=stderr
        )

    def test_argv_is_a_list_with_N_S_first_and_workspace_env(self):
        self.bind_owned()
        srv = self.make_server()
        ret = self.fake_completed()
        with mock.patch("brharness.subprocess.run", return_value=ret) as run_mock:
            self.assertIs(srv.run("display-message", "-p", "#{pid}"), ret)
        (argv,) = run_mock.call_args.args
        self.assertIsInstance(argv, list)
        self.assertEqual(
            argv,
            [brharness.TMUX_BIN, "-N", "-S", self.ws.socket_path,
             "display-message", "-p", "#{pid}"],
        )
        kwargs = run_mock.call_args.kwargs
        self.assertEqual(kwargs["env"], self.ws.env)  # byte-identical to the workspace whitelist
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["cwd"], self.ws.root)
        self.assertTrue(kwargs["capture_output"])
        self.assertFalse(kwargs["check"])
        self.assertEqual(kwargs["encoding"], "utf-8")
        self.assertEqual(kwargs["errors"], "replace")

    def test_argument_with_spaces_stays_one_argv_element(self):
        self.bind_owned()
        srv = self.make_server()
        ret = self.fake_completed()
        with mock.patch("brharness.subprocess.run", return_value=ret) as run_mock:
            srv.run("run-shell", "echo 'a b'  c")
        (argv,) = run_mock.call_args.args
        # [tmux, -N, -S, socket, "run-shell", "echo 'a b'  c"] — the spaced argument is one element.
        self.assertEqual(len(argv), 6)
        self.assertEqual(argv[4], "run-shell")
        self.assertEqual(argv[-1], "echo 'a b'  c")

    def test_custom_tmux_bin_is_used(self):
        self.bind_owned()
        srv = self.make_server(tmux_bin="/opt/other tmux/tmux")
        ret = self.fake_completed()
        with mock.patch("brharness.subprocess.run", return_value=ret) as run_mock:
            srv.run("display-message")
        (argv,) = run_mock.call_args.args
        self.assertEqual(argv[0], "/opt/other tmux/tmux")

    def test_nonzero_exit_is_wrapped_in_harness_error_with_stderr(self):
        self.bind_owned()
        srv = self.make_server()
        ret = self.fake_completed(returncode=1, stderr="error connecting to /x")
        with mock.patch("brharness.subprocess.run", return_value=ret):
            with self.assertRaises(brharness.HarnessError) as ctx:
                srv.run("display-message", "-p", "#{pid}")
        self.assertIn("error connecting to /x", str(ctx.exception))

    def test_check_false_returns_the_completed_process(self):
        self.bind_owned()
        srv = self.make_server()
        ret = self.fake_completed(returncode=1, stderr="boom")
        with mock.patch("brharness.subprocess.run", return_value=ret):
            cp = srv.run("display-message", check=False)
        self.assertIs(cp, ret)
        self.assertEqual(cp.returncode, 1)

    def test_fake_tmux_shim_is_never_executed_on_rejection(self):
        shim_dir = tempfile.mkdtemp(prefix="shim-")
        self.addCleanup(shutil.rmtree, shim_dir, ignore_errors=True)
        shim = os.path.join(shim_dir, "tmux")
        marker = self.ws.path("spawned")
        with open(shim, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\n: > '%s'\n" % marker)
        os.chmod(shim, 0o755)
        srv = self.make_server(tmux_bin=shim)
        # Rejection: socket missing -> refusal, shim never runs, no marker.
        with self.assertRaises(brharness.HarnessError):
            srv.run("display-message", "-p", "#{pid}")
        self.assertFalse(os.path.exists(marker))
        # Positive control: an owned socket bound at socket_path -> the shim runs.
        self.bind_owned()
        cp = srv.run("x")
        self.assertEqual(cp.returncode, 0)
        self.assertTrue(os.path.exists(marker))

    def test_stale_socket_file_yields_harness_error_from_real_tmux(self):
        self.bind_owned()  # bound but never listening: a real tmux client cannot connect
        st_before = os.stat(self.ws.socket_path)
        srv = self.make_server()  # real brharness.TMUX_BIN
        with self.assertRaises(brharness.HarnessError) as ctx:
            srv.run("display-message", "-p", "#{pid}")
        msg = str(ctx.exception)
        self.assertTrue(self.ws.socket_path in msg or "connecting" in msg, msg)
        st_after = os.stat(self.ws.socket_path)
        self.assertEqual(
            (st_before.st_dev, st_before.st_ino), (st_after.st_dev, st_after.st_ino)
        )


class FailNotSkipTests(unittest.TestCase):
    def test_discovered_tmux_binary_is_absolute_and_executable(self):
        self.assertTrue(os.path.isabs(brharness.TMUX_BIN))
        self.assertTrue(os.access(brharness.TMUX_BIN, os.X_OK))

    def test_repo_root_points_at_the_checkout(self):
        self.assertTrue((brharness.REPO_ROOT / "SPEC.md").is_file())
        self.assertTrue((brharness.REPO_ROOT / "PRD.md").is_file())

    def test_missing_tmux_binary_is_a_runtime_error_at_import(self):
        try:
            with mock.patch.dict(os.environ):
                # Both hooks cleared: BR_TMUX (the matrix knob) wins over BRHARNESS_TMUX,
                # so either one alone would still provide a binary and refuse to raise.
                os.environ.pop("BR_TMUX", None)
                os.environ.pop("BRHARNESS_TMUX", None)
                with mock.patch("brharness.shutil.which", return_value=None):
                    with self.assertRaises(RuntimeError):
                        importlib.reload(brharness)
        finally:
            importlib.reload(brharness)
        self.assertTrue(os.path.isabs(brharness.TMUX_BIN))

    @staticmethod
    def _write_stub_tmux(ws, *parts):
        """An executable stub tmux inside the workspace (the directory name has a space)."""
        stub = ws.path(*parts)
        os.makedirs(os.path.dirname(stub), exist_ok=True)
        with open(stub, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho tmux 3.8a\n")
        os.chmod(stub, 0o755)
        return stub

    @staticmethod
    def _set_env(**values):
        saved = {k: os.environ.get(k) for k in ("BR_TMUX", "BRHARNESS_TMUX")}
        for key in ("BR_TMUX", "BRHARNESS_TMUX"):
            os.environ.pop(key, None)
        for key, value in values.items():
            os.environ[key] = value
        return saved

    @staticmethod
    def _restore_env(saved):
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_br_tmux_puts_a_binary_outside_the_workspace_path_first_on_path(self):
        ws = brharness.Workspace()
        try:
            stub = self._write_stub_tmux(ws, "bin dir", "tmux")
            saved = self._set_env(BR_TMUX=stub)
            try:
                importlib.reload(brharness)
                self.assertEqual(brharness.TMUX_BIN, stub)
                with brharness.Workspace() as w:
                    self.assertEqual(
                        w.env["PATH"], os.path.dirname(stub) + ":/usr/bin:/bin"
                    )
            finally:
                self._restore_env(saved)
        finally:
            ws.close()
            importlib.reload(brharness)
        self.assertEqual(brharness.workspace_path(), "/usr/bin:/bin")

    def test_br_tmux_wins_over_brharness_tmux_and_both_fall_back_to_path(self):
        ws = brharness.Workspace()
        try:
            first = self._write_stub_tmux(ws, "first dir", "tmux")
            second = self._write_stub_tmux(ws, "second dir", "tmux")
            saved = self._set_env(BR_TMUX=first, BRHARNESS_TMUX=second)
            try:
                importlib.reload(brharness)
                self.assertEqual(brharness.TMUX_BIN, first)  # BR_TMUX wins
                self.assertEqual(
                    brharness.workspace_path(),
                    os.path.dirname(first) + ":/usr/bin:/bin",
                )
            finally:
                self._restore_env(saved)
            importlib.reload(brharness)  # both popped: PATH fallback
            self.assertTrue(os.path.isabs(brharness.TMUX_BIN))
            self.assertTrue(os.access(brharness.TMUX_BIN, os.X_OK))
            self.assertEqual(brharness.TMUX_BIN, os.path.abspath(shutil.which("tmux")))
            self.assertEqual(brharness.workspace_path(), "/usr/bin:/bin")
            with brharness.Workspace() as w:
                self.assertEqual(w.env["PATH"], "/usr/bin:/bin")
        finally:
            ws.close()
            importlib.reload(brharness)

    def test_workspace_path_override_still_wins(self):
        if "PATH" in brharness.OVERRIDABLE:
            w = brharness.Workspace(PATH="/x")
            try:
                self.assertEqual(w.env["PATH"], "/x")
            finally:
                w.close()
        else:
            with self.assertRaises(brharness.HarnessError):
                brharness.Workspace(PATH="/x")

    def test_no_skip_directives_in_harness_or_test_module(self):
        base = os.path.dirname(os.path.abspath(__file__))
        # Needles are built by concatenation so this source file never contains
        # a forbidden literal of its own.
        needles = (
            "skip" + "Test",
            "skip" + "If",
            "skip" + "Unless",
            "expected" + "Failure",
            "Skip" + "Test",
        )
        for name in ("brharness.py", "test_isolation.py"):
            with open(os.path.join(base, name), encoding="utf-8") as f:
                source = f.read()
            # The contract class name FailNotSkipTests happens to contain the
            # "Skip"+"Test" substring but is a name, not a directive; remove it
            # before scanning so only real directives can match.
            scanned = source.replace("FailNotSkipTests", "")
            for needle in needles:
                self.assertNotIn(needle, scanned, "%s must not contain %r" % (name, needle))


if __name__ == "__main__":
    unittest.main()
