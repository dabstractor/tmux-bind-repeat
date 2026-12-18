"""Tests for the PTY client, the raw pane recorder and the bounded-wait observers
(brharness.PtyClient + Server.recorder_command/start_recorder/pane_bytes/
clear_pane_bytes/trace/tables).

SPEC checklist item 1 (build the isolated PTY harness) and harness_design
"Observers (bounded waits, no fixed short sleeps)": only a client whose keystrokes
pass through tmux's tty key parser can exercise the key-table contracts, so these
tests drive a real tmux client on a real pty and observe the @trace option, the
client key table and the raw bytes delivered to the pane — every wait bounded by a
deadline, never a fixed sleep.
"""

import os
import shlex
import socket
import time
import unittest
from unittest import mock

import brharness

ROOT_BOUND = "bind-key -T root x set-option -ag @trace X"


def _proc_argv(pid):
    with open("/proc/%d/cmdline" % pid, "rb") as cmdline:
        return [arg.decode() for arg in cmdline.read().split(b"\0") if arg]


def _proc_environ(pid):
    with open("/proc/%d/environ" % pid, "rb") as environ:
        pairs = environ.read().split(b"\0")
    env = {}
    for pair in pairs:
        if b"=" in pair:
            key, _, value = pair.partition(b"=")
            env[key.decode()] = value.decode()
    return env


def _proc_comm(pid):
    with open("/proc/%d/comm" % pid, "rb") as comm:
        return comm.read().decode().strip("\n")


class AttachTests(unittest.TestCase):
    """attach() forks a real tmux client onto a private pty: it is listed under its
    pts name in the root table at 80x24 with the forced TERM and a clean environment
    (SPEC item 1; harness_design safety invariant 4)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([ROOT_BOUND], "sleep 60")

    def test_attach_lists_the_client_in_root_table_at_80x24_with_the_forced_term(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        self.assertIs(client.attach(), client)
        self.assertTrue(client.attached)
        self.assertEqual(client.name, client.tty)
        self.assertEqual(self.srv.tables(), {client.name: "root"})
        listed = self.srv.run(
            "list-clients",
            "-F",
            "#{client_name} #{client_width}x#{client_height} #{client_termname} #{client_utf8}",
        ).stdout.strip()
        self.assertEqual(listed, "%s 80x24 xterm-256color 1" % client.name)
        self.assertEqual(
            self.srv.run("display-message", "-p", "#{session_attached}").stdout.strip(), "1"
        )

    def test_client_process_runs_the_attach_argv_with_dash_N_and_a_clean_environment(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        if not os.path.isdir("/proc"):
            self.assertEqual(self.srv.tables(), {client.name: "root"})  # list-clients only
            return
        argv = _proc_argv(client.pid)
        self.assertEqual(argv[0], brharness.TMUX_BIN)
        self.assertIn("-N", argv)
        self.assertEqual(argv[argv.index("-S") + 1], self.ws.socket_path)
        self.assertIn("-u", argv)
        self.assertIn("attach-session", argv)
        self.assertEqual(argv[argv.index("-t") + 1], self.srv.session_id)
        self.assertEqual(_proc_comm(client.pid), "tmux: client")
        env = _proc_environ(client.pid)
        self.assertEqual(env.get("TERM"), "xterm-256color")
        for forbidden in brharness.FORBIDDEN_ENV:
            self.assertNotIn(forbidden, env)
        self.assertEqual(env.get("HOME"), self.ws.home)

    def test_two_clients_on_one_session_have_distinct_names(self):
        first = brharness.PtyClient(self.srv)
        self.addCleanup(first.close)
        first.attach()
        second = brharness.PtyClient(self.srv)
        self.addCleanup(second.close)
        second.attach()
        self.assertNotEqual(first.name, second.name)
        self.assertEqual(self.srv.tables(), {first.name: "root", second.name: "root"})


class KeyObservationTests(unittest.TestCase):
    """A root-bound key is consumed (trace marker, nothing reaches the pane) while
    raw unbound bytes reach the recorder immediately — including C-c, proving the
    recorder is raw, not just -echo (system_context §3; BR2)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)

    def _attach(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        return client

    def test_root_bound_key_writes_its_marker_within_the_bounded_wait(self):
        self.srv.start([ROOT_BOUND], self.srv.recorder_command())
        self.assertTrue(brharness.wait_until(lambda: os.path.exists(self.ws.path("pane.bin")), 5.0))
        client = self._attach()
        started = time.monotonic()
        client.send(b"x")
        seen = brharness.wait_until(lambda: self.srv.trace() == "X", 5.0)
        elapsed = time.monotonic() - started
        self.assertTrue(seen)
        self.assertLess(elapsed, 2.0)
        self.assertLess(client.wait_table("root", 0.5), 0.5)  # still root: nothing changed
        self.assertEqual(self.srv.pane_bytes(), b"")  # the bound key never reaches the pane

    def test_unbound_raw_key_reaches_pane_bytes_immediately(self):
        self.srv.start_recorder()
        client = self._attach()
        self.srv.clear_pane_bytes()
        started = time.monotonic()
        client.send(b"x")
        seen = brharness.wait_until(lambda: self.srv.pane_bytes() == b"x", 5.0)
        elapsed = time.monotonic() - started
        self.assertTrue(seen)
        self.assertLess(elapsed, 2.0)
        self.assertEqual(self.srv.trace(), "")

    def test_multi_byte_and_control_keys_arrive_as_raw_bytes(self):
        self.srv.start_recorder()
        client = self._attach()
        self.srv.clear_pane_bytes()
        client.send(b"\x1b[Z")
        client.send(b"\x7f")
        client.send(b"\x03")
        self.assertTrue(
            brharness.wait_until(lambda: self.srv.pane_bytes() == b"\x1b[Z\x7f\x03", 5.0)
        )


class RecorderTests(unittest.TestCase):
    """The recorder is `stty raw -echo; cat >> <absolute workspace path>`: readiness
    is the file's existence (assert_pane('sh') alone proves nothing), and a canonical
    pane provably buffers until a newline — why raw mode is mandatory
    (system_context §3 pane-byte recording)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)

    def _attach(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        return client

    def test_recorder_command_is_absolute_and_inside_the_workspace(self):
        self.assertEqual(
            self.srv.recorder_command(),
            "stty raw -echo; cat >> " + shlex.quote(self.ws.path("pane.bin")),
        )
        self.assertTrue(os.path.isabs(self.ws.path("pane.bin")))
        with self.assertRaises(brharness.HarnessError) as cm:
            self.srv.pane_bytes()
        self.assertIn("start_recorder", str(cm.exception))
        self.srv.start_recorder()
        self.srv.assert_pane(brharness.RECORDER_LEADER)
        self.assertTrue(os.path.exists(self.ws.path("pane.bin")))
        self.assertEqual(self.srv.pane_bytes(), b"")
        self.srv.clear_pane_bytes()
        self.assertEqual(self.srv.pane_bytes(), b"")

    def test_canonical_recorder_buffers_until_newline_so_raw_mode_is_required(self):
        cooked = self.ws.path("cooked.bin")
        self.srv.start([], "cat >> " + shlex.quote(cooked))
        # /bin/sh is bash here: a redirected command keeps the `sh -c` wrapper leading
        # the pane (verified: pane_current_command stays 'sh'; plain commands like
        # 'sleep 60' are exec'd). RECORDER_LEADER is the leader contract, not 'cat'.
        self.srv.assert_pane(brharness.RECORDER_LEADER)
        client = self._attach()
        client.send(b"x")
        self.assertFalse(brharness.wait_until(lambda: os.path.getsize(cooked) > 0, 0.3))
        client.send(b"\n")
        self.assertTrue(
            brharness.wait_until(lambda: open(cooked, "rb").read() == b"x\n", 5.0)
        )


class ObserverTests(unittest.TestCase):
    """trace() and tables() read tmux state without touching the pane, and
    wait_table() measures entry/expiry transitions both ways (harness_design
    observers; BR4/BR6 groundwork)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)

    def _attach(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        return client

    def test_trace_is_empty_when_unset_and_appends_markers(self):
        self.srv.start([], "sleep 60")
        self.assertEqual(self.srv.trace(), "")
        self.srv.run("set-option", "-ag", "@trace", "A")
        self.assertEqual(self.srv.trace(), "A")
        self.srv.run("set-option", "-ag", "@trace", "B")
        self.assertEqual(self.srv.trace(), "AB")

    def test_tables_is_empty_without_clients_and_maps_names_to_tables(self):
        self.srv.start([], "sleep 60")
        self.assertEqual(self.srv.tables(), {})
        client = self._attach()
        self.assertEqual(self.srv.tables(), {client.name: "root"})

    def test_wait_table_observes_a_table_change_and_times_out(self):
        self.srv.start([], "sleep 60")
        client = self._attach()
        self.srv.run("switch-client", "-t", client.name, "-T", "prefix")
        elapsed = client.wait_table("prefix", 0.5)
        self.assertGreaterEqual(elapsed, 0.0)
        self.assertLess(elapsed, 0.5)
        with self.assertRaises(brharness.HarnessError) as cm:
            client.wait_table("root", 0.2)
        self.assertIn("prefix", str(cm.exception))
        client.send(b"z")
        self.assertLess(client.wait_table("root", 5.0), 5.0)
        self.assertEqual(self.srv.trace(), "")  # the unbound key changed nothing

    def test_prefix_and_unbound_key_move_the_client_between_tables(self):
        self.srv.start([], "sleep 60")
        client = self._attach()
        client.send(brharness.ctrl("b"))
        client.wait_table("prefix", 5.0)
        client.send(b"z")
        client.wait_table("root", 5.0)


class ReadTests(unittest.TestCase):
    """read_until() returns and consumes the bytes through the match, keeps later
    bytes, accepts str patterns, and fails promptly (bounded) on timeout or client
    exit (harness_design observers)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)

    def _attach(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        return client

    def test_read_until_returns_bytes_through_the_match_and_times_out(self):
        self.srv.start([], "sleep 60")
        client = self._attach()
        self.srv.run("display-message", "-t", self.srv.session_id, "PING-42")
        data = client.read_until(b"PING-42", 5.0)
        self.assertTrue(data.endswith(b"PING-42"))
        self.srv.run("display-message", "-t", self.srv.session_id, "PING-43")
        self.assertTrue(client.read_until("PING-43", 5.0).endswith(b"PING-43"))
        started = time.monotonic()
        with self.assertRaises(brharness.HarnessError) as cm:
            client.read_until(b"NOPE-99", 0.3)
        self.assertGreaterEqual(time.monotonic() - started, 0.3)
        self.assertIn("NOPE-99", str(cm.exception))

    def test_read_until_raises_promptly_when_the_client_exits(self):
        self.srv.start([], "sleep 60")
        client = self._attach()
        self.srv.run("kill-session", "-t", self.srv.session_id)
        started = time.monotonic()
        with self.assertRaises(brharness.HarnessError) as cm:
            client.read_until(b"never", 5.0)
        self.assertLess(time.monotonic() - started, 2.0)
        self.assertIn("exited", str(cm.exception))
        self.assertEqual(client.exit_status, 0)
        client.close()  # no-op: srv.stop() in the cleanup handles the dead server


class DetachTests(unittest.TestCase):
    """detach() removes and reaps the client (status 0) while the session stays
    alive; close() without detach hangs the client up and is idempotent
    (harness_design; BR5 — never the prefix key)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")

    def _attach(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        return client

    def test_detach_removes_the_client_reaps_it_and_keeps_the_session(self):
        client = self._attach()
        pid = client.pid
        client.detach()
        self.assertEqual(self.srv.tables(), {})
        with self.assertRaises(ChildProcessError):
            os.waitpid(pid, os.WNOHANG)
        self.assertEqual(client.exit_status, 0)
        self.assertFalse(client.attached)
        self.assertIsNone(client.name)
        self.assertTrue(self.srv.alive())
        self.assertEqual(
            self.srv.run("display-message", "-p", "#{session_attached}").stdout.strip(), "0"
        )
        with self.assertRaises(brharness.HarnessError):
            client.send(b"x")
        again = brharness.PtyClient(self.srv)
        self.addCleanup(again.close)
        again.attach()
        self.assertEqual(self.srv.tables(), {again.name: "root"})

    def test_close_without_detach_hangs_up_the_client_and_keeps_the_server(self):
        client = self._attach()
        pid = client.pid
        client.close()
        with self.assertRaises(ChildProcessError):
            os.waitpid(pid, os.WNOHANG)
        self.assertIsNotNone(client.exit_status)
        self.assertEqual(self.srv.tables(), {})
        self.assertTrue(self.srv.alive())
        client.close()  # idempotent


class RefusalTests(unittest.TestCase):
    """Every pre-condition refusal raises HarnessError before any fork; a dead
    server makes attach() fail closed, quote the client's own error and reap it
    (harness_design safety invariants)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)

    def test_attach_fails_closed_and_reports_the_clients_error_when_no_server_runs(self):
        self.srv.start([], "sleep 60")
        server_pid = self.srv.pid
        self.srv.stop()
        # stop() unlinks the socket; leave a stale socket FILE behind (bound, no
        # listener): the client's connect then gets ECONNREFUSED and tmux prints
        # its own 'no server running on <sock>' — the message this test pins.
        stale = socket.socket(socket.AF_UNIX)
        stale.bind(self.ws.socket_path)
        stale.close()
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        with self.assertRaises(brharness.HarnessError) as cm:
            client.attach()
        self.assertIn("no server running", str(cm.exception))
        self.assertFalse(client.attached)
        self.assertIsNone(client.name)
        with self.assertRaises(ChildProcessError):
            os.waitpid(client.pid, os.WNOHANG)
        self.assertFalse(brharness.pid_alive(server_pid))
        self.assertEqual(brharness.server_pids(self.ws.socket_path), [])
        client.close()  # no-op

    def test_send_wait_table_and_double_attach_are_refused(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        with self.assertRaises(brharness.HarnessError):
            client.send(b"x")
        with self.assertRaises(brharness.HarnessError):
            client.wait_table("root")
        self.srv.start([], "sleep 60")
        client.attach()
        with self.assertRaises(brharness.HarnessError) as cm:
            client.attach()
        self.assertIn("already", str(cm.exception))
        client.detach()

    def test_attach_refuses_an_unstarted_server_without_forking(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        with mock.patch("brharness.pty.fork") as fork:
            with self.assertRaises(brharness.HarnessError):
                client.attach()
        fork.assert_not_called()
