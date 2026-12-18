"""Server lifecycle tests: pinned default-shell, recorded identity, safe teardown.

Locks the harness_design "Safety invariant" items 2, 4 and 5: start() writes a
generated conf pinning ``default-shell`` to /bin/sh and issues the suite's only
``-N``-less tmux spawn; assert_pane() proves ``pane_current_command`` before
anything attaches (guards against nested clients through login-shell startup
files); stop() tears down through ``kill-session`` on the owned socket plus a
bounded wait, escalating to SIGTERM on the recorded pid only, and removes the
socket file tmux leaves behind.

Everything from the harness is referenced as ``brharness.<name>`` (never
from-imported): test_isolation reloads the module to prove the missing-tmux
failure, and reload rebinds fresh class objects — attribute lookups must
resolve against the current module namespace so raised and caught exception
classes stay identical.
"""

import os
import signal
import subprocess
import time
import unittest
from unittest.mock import call, patch

import brharness


class _Case(unittest.TestCase):
    """Scaffolding: private workspace; Server whose stop() runs before close() (LIFO)."""

    def new_workspace(self, **overrides):
        ws = brharness.Workspace(**overrides)
        self.addCleanup(ws.close)
        return ws

    def new_server(self, ws):
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        return srv


class ServerStartTests(_Case):
    def test_start_records_pid_socket_session_and_pane_size(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        self.assertIsInstance(srv.pid, int)
        self.assertGreater(srv.pid, 0)
        self.assertEqual(srv.socket_path, ws.socket_path)
        self.assertRegex(srv.session_id, r"^\$\d+$")
        self.assertTrue(os.path.exists("/proc/%d" % srv.pid))
        os.kill(srv.pid, 0)  # must not raise: the recorded pid is signalable
        self.assertEqual(
            srv.run("display-message", "-p", "#{pane_width}x#{pane_height}").stdout.strip(),
            "80x24",
        )
        self.assertEqual(srv.run("show-options", "-gv", "exit-empty").stdout.strip(), "on")
        self.assertTrue(srv.alive())

    def test_generated_conf_always_begins_with_default_shell_pin(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start(["set -g status off", "set -g repeat-time 400"], "sleep 60")
        with open(srv.conf_path, encoding="utf-8") as conf:
            self.assertEqual(
                conf.read(), brharness.PIN_LINE + "\nset -g status off\nset -g repeat-time 400\n"
            )
        self.assertEqual(srv.run("show-options", "-gv", "repeat-time").stdout.strip(), "400")
        self.assertEqual(srv.run("show-options", "-gv", "status").stdout.strip(), "off")

    def test_start_pins_default_shell_even_when_shell_env_is_invalid(self):
        ws = self.new_workspace(SHELL="/nonexistent/shell")
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        self.assertEqual(
            srv.run("show-options", "-gv", "default-shell").stdout.strip(),
            brharness.DEFAULT_SHELL,
        )
        self.assertEqual(srv.assert_pane("sleep"), "sleep")

    def test_start_refuses_a_live_server_on_the_socket(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        pid = srv.pid
        other = self.new_server(ws)
        with self.assertRaises(brharness.HarnessError) as ctx:
            other.start([], "sleep 60")
        self.assertIn("in use", str(ctx.exception))
        self.assertEqual(
            len(srv.run("list-sessions", "-F", "#{session_name}").stdout.strip().splitlines()), 1
        )
        self.assertEqual(srv.pid, pid)
        self.assertTrue(srv.alive())

    def test_start_clears_a_stale_socket(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        old_pid = srv.pid
        srv.run("kill-session", "-t", srv.session_id)
        self.assertTrue(brharness.wait_until(lambda: not brharness.pid_alive(old_pid)))
        self.assertTrue(os.path.exists(ws.socket_path))  # tmux leaves the file behind
        fresh = self.new_server(ws)
        fresh.start([], "sleep 60")
        self.assertNotEqual(fresh.pid, old_pid)
        self.assertTrue(fresh.alive())

    def test_start_fails_closed_when_pane_exits_immediately(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        with self.assertRaises(brharness.HarnessError) as ctx:
            srv.start([], "true")
        self.assertIn("exited", str(ctx.exception))
        self.assertFalse(os.path.exists(ws.socket_path))
        self.assertIsNone(srv.pid)
        srv.stop()  # no-op; must not raise

    def test_start_spawn_is_the_only_one_without_N(self):
        ws = self.new_workspace()
        spawned = []

        class Recording(brharness.Server):
            def _spawn(self, argv):
                spawned.append(list(argv))
                return brharness.Server._spawn(self, argv)

        rec = Recording(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(rec.stop)
        with patch("brharness.subprocess.run", wraps=subprocess.run) as prun:
            rec.start(["set -g status off"], "sleep 60")
        self.assertTrue(spawned)
        starts = [a for a in spawned if a[1] != "-N"]
        others = [a for a in spawned if a[1] == "-N"]
        self.assertEqual(len(starts), 1)
        self.assertEqual(
            starts[0],
            [
                rec.tmux,
                "-S",
                ws.socket_path,
                "-f",
                rec.conf_path,
                "new-session",
                "-d",
                "-x",
                "80",
                "-y",
                "24",
                "sleep 60",
            ],
        )  # the exact 12-element start argv from the PRP's elementwise list
        self.assertGreaterEqual(len(others), 1)  # identity + pin checks go through run()
        for argv in others:
            self.assertEqual(argv[:4], [rec.tmux, "-N", "-S", ws.socket_path])
        for c in prun.call_args_list:
            self.assertIsInstance(c.args[0], list)  # argv list, never a shell string
            self.assertIs(c.kwargs["shell"], False)
            self.assertEqual(c.kwargs["cwd"], ws.root)
            self.assertEqual(c.kwargs["env"], ws.env)


class ServerStopTests(_Case):
    def test_stop_leaves_no_process_and_no_socket(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        pid, pane_pid = srv.pid, srv.pane_pid
        srv.stop()
        self.assertFalse(os.path.exists("/proc/%d" % pid))
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)
        self.assertFalse(brharness.pid_alive(pid))
        self.assertFalse(brharness.pid_alive(pane_pid))
        self.assertFalse(os.path.exists(ws.socket_path))
        self.assertEqual(brharness.server_pids(ws.socket_path), [])
        self.assertIsNone(srv.pid)
        self.assertIsNone(srv.socket_path)
        self.assertIsNone(srv.session_id)
        self.assertIsNone(srv.pane_pid)
        srv.stop()  # idempotent
        srv.stop()

    def test_stop_is_idempotent_and_safe_before_start(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        self.assertIsNone(srv.stop())
        self.assertIsNone(srv.pid)
        self.assertFalse(srv.alive())
        self.assertFalse(os.path.exists(ws.socket_path))

    def test_stop_escalates_to_sigterm_on_the_recorded_pid_only(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        srv.run("new-session", "-d", "-s", "extra", "sleep 60")  # keeps the server up
        pane_pids = [
            int(s) for s in srv.run("list-panes", "-a", "-F", "#{pane_pid}").stdout.split()
        ]
        self.assertEqual(len(pane_pids), 2)
        recorded = srv.pid
        with patch("brharness.os.kill", wraps=os.kill) as kill_mock:
            srv.stop(timeout=0.5)
        # pid_alive probes os.kill(pid, 0); assert on the real signals only.
        signals = [c for c in kill_mock.call_args_list if c.args[1] != 0]
        self.assertEqual(signals, [call(recorded, signal.SIGTERM)])
        for pane_pid in pane_pids:
            self.assertFalse(brharness.pid_alive(pane_pid))
        self.assertFalse(os.path.exists(ws.socket_path))
        self.assertEqual(brharness.server_pids(ws.socket_path), [])
        self.assertIsNone(srv.pid)

    def test_stop_refuses_to_signal_an_unproven_pid(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        srv.run("new-session", "-d", "-s", "extra", "sleep 60")  # keeps the server up
        # pid_alive is patched out because its os.kill(pid, 0) probes would otherwise
        # be recorded by the kill mock; the escalation test keeps it real.
        with patch.object(brharness.Server, "_prove", return_value=False), patch(
            "brharness.pid_alive", return_value=True
        ), patch("brharness.os.kill") as kill_mock:
            with self.assertRaises(brharness.HarnessError):
                srv.stop(timeout=0.2)
        kill_mock.assert_not_called()
        self.assertTrue(srv.alive())  # untouched: the real stop happens in cleanup

    def test_foreign_socket_path_is_rejected_and_never_touched(self):
        ws_a = self.new_workspace()
        ws_b = self.new_workspace()
        srv_a = self.new_server(ws_a)
        srv_b = self.new_server(ws_b)
        srv_a.start([], "sleep 60")
        srv_b.start([], "sleep 60")
        srv_a.socket = ws_b.socket_path  # repoint A at B's socket: must be refused
        try:
            with patch.object(srv_a, "_spawn") as spawn_mock:
                with self.assertRaises(brharness.HarnessError):
                    srv_a.run("display-message", "-p", "#{pid}")
                spawn_mock.assert_not_called()
            with self.assertRaises(brharness.HarnessError):
                srv_a.stop(timeout=0.2)  # pid not provable through the foreign socket
        finally:
            srv_a.socket = ws_a.socket_path  # restore so cleanup tears A down safely
        self.assertTrue(srv_b.alive())
        self.assertEqual(
            srv_b.run("list-sessions", "-F", "#{session_name}").stdout.strip(),
            srv_b.session_id[1:],
        )


class ServerPaneTests(_Case):
    def test_assert_pane_accepts_the_recorder_and_rejects_mismatch(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 60")
        self.assertEqual(srv.assert_pane("sleep"), "sleep")
        with self.assertRaises(brharness.HarnessError) as ctx:
            srv.assert_pane("zsh")
        self.assertIn("sleep", str(ctx.exception))
        self.assertIn("nested client", str(ctx.exception))

    def test_assert_pane_waits_for_exec_and_times_out(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        srv.start([], "sleep 0.1; exec sleep 60")  # pane starts as sh, then execs sleep
        self.assertEqual(srv.assert_pane("sleep", timeout=3.0), "sleep")
        began = time.monotonic()
        with self.assertRaises(brharness.HarnessError) as ctx:
            srv.assert_pane("cat", timeout=0.1)
        self.assertGreaterEqual(time.monotonic() - began, 0.1)
        self.assertIn("sleep", str(ctx.exception))


class HelperTests(_Case):
    def test_wait_until_honours_timeout_and_returns_promptly(self):
        began = time.monotonic()
        self.assertFalse(brharness.wait_until(lambda: False, timeout=0.1))
        self.assertGreaterEqual(time.monotonic() - began, 0.1)
        self.assertTrue(brharness.wait_until(lambda: True, timeout=0))

    def test_pid_alive_semantics(self):
        self.assertTrue(brharness.pid_alive(os.getpid()))
        proc = subprocess.Popen(["true"])
        proc.wait()
        self.assertFalse(brharness.pid_alive(proc.pid))

    def test_server_pids_finds_only_the_owned_server(self):
        ws = self.new_workspace()
        srv = self.new_server(ws)
        self.assertEqual(brharness.server_pids(ws.socket_path), [])
        srv.start([], "sleep 60")
        self.assertEqual(brharness.server_pids(ws.socket_path), [srv.pid])
        srv.stop()
        self.assertEqual(brharness.server_pids(ws.socket_path), [])


if __name__ == "__main__":
    unittest.main()
