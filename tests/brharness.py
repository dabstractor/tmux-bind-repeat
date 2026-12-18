"""Shared test harness for the tmux-bind-repeat test suite (stdlib only).

Workspace gives every test a private temporary workspace: its own HOME and
XDG_* directories plus a child environment built from scratch as an exact
whitelist, so nothing from the ambient environment — the suite itself runs
inside the user's live tmux server — can leak into a tmux child process.

Server is a fail-closed tmux transport: it refuses (HarnessError, zero
subprocesses) to run anything unless the socket is a non-empty absolute path
under the workspace root, exists, and is really a socket; kill-server and
empty commands are always refused; every spawn is
``[tmux, '-N', '-S', socket, *args]`` as an argv list (never a shell string).
``Server.start()``/``Server.stop()`` are the lifecycle layer: start() writes a generated
conf pinning ``default-shell`` to /bin/sh, issues the suite's only ``-N``-less tmux call
and records the server's identity; stop() tears down through ``kill-session`` on the
owned socket plus a bounded wait that escalates to SIGTERM on the recorded pid only,
then removes the socket file tmux leaves behind.

Environment hook: BRHARNESS_TMUX may be set to the absolute path of a tmux
binary to test against; otherwise tmux is discovered via PATH at import. When
no usable tmux binary can be found, importing this module raises RuntimeError
so the whole suite fails loudly at load time — a missing binary must be a
clear failure for the full suite, never a per-test opt-out.
"""

import glob
import os
import pathlib
import shutil
import signal
import stat
import subprocess
import tempfile
import time


class HarnessError(Exception):
    """Safety refusal: brharness will not do what was asked. Messages start with 'brharness: '."""


ENV_WHITELIST = (
    "PATH",
    "LANG",
    "TERM",
    "SHELL",
    "HOME",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_RUNTIME_DIR",
)
OVERRIDABLE = ("PATH", "LANG", "TERM", "SHELL")
FORBIDDEN_ENV = ("TMUX", "TMUX_PANE", "TMUX_TMPDIR")


def _find_tmux():
    explicit = os.environ.get("BRHARNESS_TMUX")
    found = explicit or shutil.which("tmux")
    if not found or not os.access(found, os.X_OK) or not os.path.isfile(found):
        raise RuntimeError(
            "brharness: tmux binary not found; the suite fails (never skips). "
            "Set BRHARNESS_TMUX or PATH."
        )
    return os.path.abspath(found)


TMUX_BIN = _find_tmux()

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class Workspace:
    """Private temporary workspace: fresh directories and a whitelisted child env."""

    def __init__(self, **overrides):
        for key, value in overrides.items():
            if key not in OVERRIDABLE or not isinstance(value, str) or not value:
                raise HarnessError(
                    "brharness: %r is not an overridable workspace variable" % (key,)
                )
        self.root = os.path.abspath(tempfile.mkdtemp(prefix="brharness-"))
        self.home = os.path.join(self.root, "home")
        xdg = os.path.join(self.root, "xdg")
        self.xdg_config_home = os.path.join(xdg, "config")
        self.xdg_data_home = os.path.join(xdg, "data")
        self.xdg_runtime_dir = os.path.join(xdg, "runtime")
        for path in (self.home, self.xdg_config_home, self.xdg_data_home, self.xdg_runtime_dir):
            os.makedirs(path)
        os.chmod(self.xdg_runtime_dir, 0o700)
        self._env = {
            "PATH": "/usr/bin:/bin",
            "LANG": "C",
            "TERM": os.environ.get("TERM") or "screen",
            "SHELL": "/bin/sh",
            "HOME": self.home,
            "XDG_CONFIG_HOME": self.xdg_config_home,
            "XDG_DATA_HOME": self.xdg_data_home,
            "XDG_RUNTIME_DIR": self.xdg_runtime_dir,
        }
        for key, value in overrides.items():
            self._env[key] = value
        self._closed = False

    @property
    def env(self):
        """A fresh copy of the whitelist environment on every access."""
        return dict(self._env)

    @property
    def socket_path(self):
        return os.path.join(self.root, "s.sock")

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def close(self):
        if self._closed:
            return
        shutil.rmtree(self.root, ignore_errors=False)
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


DEFAULT_SHELL = "/bin/sh"
PIN_LINE = "set -g default-shell %s" % DEFAULT_SHELL  # first line of every generated conf
PANE_WIDTH = 80
PANE_HEIGHT = 24
STOP_TIMEOUT = 5.0
POLL_INTERVAL = 0.01
ASSERT_PANE_TIMEOUT = 2.0
IDENTITY_FORMAT = "#{pid}|#{socket_path}|#{session_id}|#{pane_pid}"  # '|' cannot occur in the fields; tmux emits real tabs as underscores


def pid_alive(pid):
    """True while pid names a live process (os.kill(pid, 0); PermissionError counts as alive)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        pass  # exists but not signalable: assume alive; nothing is signalled without proof
    return True


def wait_until(predicate, timeout=5.0, interval=POLL_INTERVAL):
    """Poll predicate until truthy or timeout (monotonic deadline); runs it at least once."""
    deadline = time.monotonic() + timeout
    while True:
        if predicate():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval)


def server_pids(socket):
    """pids of tmux server processes whose argv carries exactly this socket path; no /proc: []."""
    needle = socket.encode()
    found = []
    for path in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            pid = int(path.split("/")[2])
            with open(path, "rb") as cmdline:
                argv = cmdline.read().split(b"\0")
        except (OSError, ValueError):
            continue  # entry vanished under us or is unparseable: skip it
        if argv and pid != os.getpid() and os.path.basename(argv[0]) == b"tmux" and needle in argv:
            found.append(pid)
    return sorted(found)


class Server:
    """Fail-closed tmux transport bound to one workspace-owned socket."""

    # Lifecycle identity recorded by start(); class-level defaults keep a fresh
    # Server safe to construct (and to stop(), which is then a no-op) before start().
    pid = None
    socket_path = None
    session_id = None
    pane_pid = None
    conf_path = None

    def __init__(self, socket, tmux_bin=None, *, env, root):
        tmux = tmux_bin if tmux_bin else TMUX_BIN
        if not isinstance(tmux, str) or not tmux:
            raise HarnessError("brharness: tmux_bin must be a non-empty string")
        child_env = dict(env)
        for key in FORBIDDEN_ENV:
            if key in child_env:
                raise HarnessError("brharness: child env must never contain %r" % (key,))
        if "PATH" not in child_env:
            raise HarnessError("brharness: child env must contain PATH")
        if not isinstance(socket, str) or not socket:
            raise HarnessError("brharness: socket must be a non-empty string")
        root = os.path.abspath(root)
        if not os.path.isabs(socket) or os.path.commonpath([root, socket]) != root:
            raise HarnessError(
                "brharness: socket %r is not the owned path under %r" % (socket, root)
            )
        self.socket = socket
        self.tmux = tmux
        self._env = child_env
        self._root = root

    def run(self, *args, check=True):
        if not args:
            raise HarnessError(
                "brharness: run() needs a tmux command (tmux -N -S <sock> with none is an attach)"
            )
        if args[0] == "kill-server":
            raise HarnessError(
                "brharness: kill-server is forbidden; teardown is kill-session on the owned socket"
            )
        if any(not isinstance(a, str) for a in args):
            raise TypeError("brharness: tmux arguments must be str")
        sock = self.socket
        if not os.path.isabs(sock) or os.path.commonpath([self._root, sock]) != self._root:
            raise HarnessError(
                "brharness: socket %r is not the owned path under %r" % (sock, self._root)
            )
        try:
            st = os.stat(sock)
        except OSError as e:
            raise HarnessError(
                "brharness: socket %r is missing (%s)" % (sock, e.strerror)
            ) from None
        if not stat.S_ISSOCK(st.st_mode):
            raise HarnessError("brharness: %r exists but is not a socket" % (sock,))
        cp = self._spawn([self.tmux, "-N", "-S", sock, *args])
        if check and cp.returncode != 0:
            raise HarnessError(
                "brharness: tmux exited %d: %s" % (cp.returncode, (cp.stderr or "").strip())
            )
        return cp

    def _spawn(self, argv):
        # argv list, never a string; env REPLACES the environment; cwd pinned to the workspace root.
        return subprocess.run(
            argv,
            shell=False,
            cwd=self._root,
            env=self._env,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def start(self, conf_lines=(), pane_command=None):
        """Start a private pinned server on the owned socket; record and return its identity."""
        if self.pid is not None:
            raise HarnessError("brharness: already started (pid %d); stop() first" % self.pid)
        if not isinstance(pane_command, str) or not pane_command:
            raise HarnessError("brharness: start() needs a pane_command (run as /bin/sh -c <command>)")
        lines = [PIN_LINE]
        for line in conf_lines:
            if not isinstance(line, str) or "\n" in line:
                raise HarnessError("brharness: conf lines must be single-line str")
            lines.append(line)
        sock = self.socket
        if os.path.exists(sock):
            # The file may be stale (tmux leaves it behind on every exit path), and a
            # live server would silently ignore -f and apply its unpinned default-shell.
            try:
                probe = self.run("display-message", "-p", "#{pid}", check=False)  # -N: never starts one
                live = probe.returncode == 0
            except HarnessError:
                live = False
            if live:
                raise HarnessError(
                    "brharness: socket %s is in use by a live server (pid %s); -f would be ignored"
                    % (sock, probe.stdout.strip())
                )
            os.unlink(sock)
        self.conf_path = os.path.join(self._root, "tmux.conf")
        with open(self.conf_path, "w", encoding="utf-8") as conf:
            conf.write("\n".join(lines) + "\n")
        # The only spawn in the module without -N: it is what starts the server.
        spawned = self._spawn(
            [
                self.tmux,
                "-S",
                sock,
                "-f",
                self.conf_path,
                "new-session",
                "-d",
                "-x",
                str(PANE_WIDTH),
                "-y",
                str(PANE_HEIGHT),
                pane_command,
            ]
        )
        if spawned.returncode != 0:
            raise HarnessError(
                "brharness: server did not start (exit %d): %s"
                % (spawned.returncode, (spawned.stderr or "").strip())
            )
        try:
            identity = self.run("display-message", "-p", IDENTITY_FORMAT).stdout.strip("\n").split("|")
            self.pid, self.socket_path, self.session_id, self.pane_pid = (
                int(identity[0]),
                identity[1],
                identity[2],
                int(identity[3]),
            )
            shell = self.run("show-options", "-gv", "default-shell").stdout.strip()
        except HarnessError as e:
            # exit-empty killed the server mid-check: the pane command ended at once.
            self.pid = self.socket_path = self.session_id = self.pane_pid = None
            self._unlink_socket()
            raise HarnessError(
                "brharness: server exited immediately after start (pane command ended at once?): %s" % e
            ) from None
        if self.socket_path != sock:
            self.stop()
            raise HarnessError("brharness: server reports socket %r, expected %r" % (self.socket_path, sock))
        if shell != DEFAULT_SHELL:  # hazard-1 guard: the pin only applies at server start
            self.stop()
            raise HarnessError(
                "brharness: server default-shell is %r, not pinned to %r — refusing" % (shell, DEFAULT_SHELL)
            )
        return self

    def _unlink_socket(self):
        try:
            os.unlink(self.socket)
        except FileNotFoundError:
            pass

    def _prove(self, pid):
        """Identity proof before any signal: the owned socket answers #{pid} with this pid,
        or (Linux fallback) /proc/<pid>/cmdline carries the socket path as an argv element."""
        try:
            probe = self.run("display-message", "-p", "#{pid}", check=False)
            if probe.returncode == 0:
                return probe.stdout.strip() == str(pid)
        except HarnessError:
            pass
        return pid in server_pids(self.socket)

    def stop(self, timeout=STOP_TIMEOUT):
        """Tear the recorded server down; idempotent, safe before start(), SIGTERM only."""
        pid = self.pid
        if pid is None:
            return None
        try:
            self.run("kill-session", "-t", self.session_id, check=False)  # already gone: fine
        except HarnessError:
            pass
        if wait_until(lambda: not pid_alive(pid), timeout):
            pass
        elif self._prove(pid):
            os.kill(pid, signal.SIGTERM)  # the recorded pid ONLY, after identity proof
            if not wait_until(lambda: not pid_alive(pid), timeout):
                raise HarnessError("brharness: server pid %d ignored SIGTERM; not escalating" % pid)
        else:
            raise HarnessError(
                "brharness: pid %d cannot be proven to be the owned server; refusing to signal it" % pid
            )
        self._unlink_socket()  # tmux does not remove the socket file itself
        self.pid = self.socket_path = self.session_id = self.pane_pid = None
        return None

    def alive(self):
        """True when the recorded pid is alive and still answers for the owned socket."""
        return self.pid is not None and pid_alive(self.pid) and (
            not os.path.isdir("/proc") or self.pid in server_pids(self.socket)
        )

    def assert_pane(self, expected, timeout=ASSERT_PANE_TIMEOUT):
        """Wait for #{pane_current_command} to equal expected; return it or refuse."""
        actual = None

        def observed():
            nonlocal actual
            actual = self.run("display-message", "-p", "#{pane_current_command}").stdout.strip()
            return actual == expected

        if not wait_until(observed, timeout):
            raise HarnessError(
                "brharness: pane runs %r, not %r — refusing (tmux or a login shell here means a nested client)"
                % (actual, expected)
            )
        return actual
