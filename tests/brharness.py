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

``PtyClient`` attaches a real tmux client on a private pty (``pty.fork()`` plus
``execve(tmux -N -S <sock> -f <conf> -u attach-session -t <session>)`` with its own TERM
and no ``TMUX*`` variable) so keystrokes pass through tmux's tty key parser; the recorder
helpers (``start_recorder``/``pane_bytes``/``clear_pane_bytes``) capture the raw bytes a
pane receives through ``stty raw -echo; cat >> pane.bin``. Every observation is a bounded
monotonic-deadline wait, never a fixed sleep.

Environment hook: BRHARNESS_TMUX may be set to the absolute path of a tmux
binary to test against; otherwise tmux is discovered via PATH at import. When
no usable tmux binary can be found, importing this module raises RuntimeError
so the whole suite fails loudly at load time — a missing binary must be a
clear failure for the full suite, never a per-test opt-out.
"""

import fcntl
import glob
import os
import pathlib
import pty
import select
import shlex
import shutil
import signal
import stat
import struct
import subprocess
import tempfile
import termios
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

CLIENT_TERM = "xterm-256color"
OBSERVE_TIMEOUT = 5.0  # one bound for attach/read_until/wait_table/recorder readiness
PANE_FILE = "pane.bin"
RECORDER_COMMAND = "stty raw -echo; cat >> %s"
RECORDER_LEADER = "sh"  # #{pane_current_command} leads with the sh -c wrapper from pane start
TABLES_FORMAT = "#{client_name} #{client_key_table}"  # space-separated: LANG=C rewrites tabs to '_'
READ_CHUNK = 65536


def ctrl(letter):
    """The control byte for a letter: ctrl('b') == b'\\x02' (C-b). The harness itself
    never hardcodes the prefix key; tests that need it spell it with ctrl()."""
    return bytes([ord(letter.upper()) & 0x1F])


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

    # --- recorder and observers (S3) ------------------------------------------------

    def recorder_command(self):
        """The raw-mode recorder pane command; the path is absolute inside the workspace."""
        return RECORDER_COMMAND % shlex.quote(os.path.join(self._root, PANE_FILE))

    def start_recorder(self, conf_lines=()):
        """start() with the recorder pane; readiness is the recorder FILE existing (the
        shell opens it for >> only after stty raw -echo has run), not pane_current_command."""
        self.start(conf_lines, self.recorder_command())
        self.assert_pane(RECORDER_LEADER)
        if not wait_until(
            lambda: os.path.exists(os.path.join(self._root, PANE_FILE)), OBSERVE_TIMEOUT
        ):
            raise HarnessError(
                "brharness: recorder file never appeared; is the pane running %r?"
                % self.recorder_command()
            )
        return self

    def pane_bytes(self):
        """The raw bytes the recorder pane has received so far."""
        path = os.path.join(self._root, PANE_FILE)
        if not os.path.exists(path):
            raise HarnessError(
                "brharness: no recorder file at %s; start the server with start_recorder()" % path
            )
        with open(path, "rb") as recorded:
            return recorded.read()

    def clear_pane_bytes(self):
        """Truncate the recorder file (safe: the recorder's `cat >>` is O_APPEND and
        keeps writing at the new end)."""
        path = os.path.join(self._root, PANE_FILE)
        if not os.path.exists(path):
            raise HarnessError(
                "brharness: no recorder file at %s; start the server with start_recorder()" % path
            )
        with open(path, "wb"):
            pass

    def trace(self):
        """Value of the @trace user option; '' while unset (rc 1 'invalid option')."""
        cp = self.run("show-options", "-gv", "@trace", check=False)
        return cp.stdout.strip() if cp.returncode == 0 else ""

    def tables(self):
        """{client_name: key_table} for every client on the owned socket; {} when none."""
        out = {}
        for line in self.run("list-clients", "-F", TABLES_FORMAT).stdout.splitlines():
            parts = line.split()
            if len(parts) == 2:
                out[parts[0]] = parts[1]
        return out


class PtyClient:
    """A real tmux client on its own pty: pty.fork() + execve(tmux -N -S <sock> -f
    <conf> -u attach-session -t <session>) with the server's child env plus TERM and no
    TMUX* variable. Keystrokes pass through tmux's tty key parser (control mode would
    bypass it). Every wait is a monotonic-deadline loop; no thread, no fixed sleep."""

    def __init__(self, server, *, term=CLIENT_TERM, rows=PANE_HEIGHT, cols=PANE_WIDTH):
        self._server = server
        self._term = term
        self._rows = rows
        self._cols = cols
        self.pid = None  # our forked child, once attach() forked it
        self.tty = None  # '/dev/pts/N' == #{client_name} of this client
        self.name = None  # the client name while it exists
        self.exit_status = None  # raw waitpid status once reaped
        self.attached = False  # True only between a successful attach() and detach()/exit
        self._master = None
        self._buf = bytearray()
        self._eof = False

    # -- attach ----------------------------------------------------------------------

    def attach(self, timeout=OBSERVE_TIMEOUT):
        """Fork the client and wait (bounded) until tmux lists it and it has switched
        the pty to raw mode at the requested size; returns self or refuses."""
        if self.pid is not None:
            raise HarnessError(
                "brharness: client already attached or attaching (pid %d)" % self.pid
            )
        srv = self._server
        if getattr(srv, "conf_path", None) is None:
            # conf_path survives stop(): a stopped server is still forked so the client's
            # own 'no server running' error is quoted; only a Server that never saw
            # start() is refused here, before any fork.
            raise HarnessError("brharness: server is not started; call start() first")
        env = dict(srv._env)
        env["TERM"] = self._term
        for key in FORBIDDEN_ENV:
            env.pop(key, None)
        argv = [srv.tmux, "-N", "-S", srv.socket, "-f", getattr(srv, "conf_path", ""),
                "-u", "attach-session"]
        if getattr(srv, "session_id", None):
            argv += ["-t", srv.session_id]
        pid, master = pty.fork()
        if pid == 0:  # child: fd 0 is the slave, the master is closed here; never raise
            try:
                winsz = struct.pack("HHHH", self._rows, self._cols, 0, 0)
                fcntl.ioctl(0, termios.TIOCSWINSZ, winsz)  # a fresh pty is 0x0
                os.execve(srv.tmux, argv, env)
            except BaseException:
                os._exit(127)
        self.pid, self._master = pid, master
        self._buf, self._eof = bytearray(), False
        self.tty = os.ptsname(master)
        deadline = time.monotonic() + timeout
        while True:
            self._drain()
            status = self._reap(0)  # exited before being listed? ('no server running' ...)
            if status is not None:
                raise HarnessError(
                    "brharness: client exited (status %d) before attaching: %s"
                    % (status, self._tail())
                )
            try:
                listed = self.tty in srv.tables()
            except HarnessError:
                listed = False  # server/socket gone: the reap above reports the real cause
            if listed and self._raw():
                break
            if time.monotonic() >= deadline:
                self._hangup()
                self._reap(timeout)
                raise HarnessError(
                    "brharness: client not listed within %.1fs: %s" % (timeout, self._tail())
                )
            time.sleep(POLL_INTERVAL)
        self.name = self.tty
        want = "%dx%d" % (self._cols, self._rows)
        if not wait_until(lambda: self._size() == want, timeout):
            fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", self._rows, self._cols, 0, 0))
            if not wait_until(lambda: self._size() == want, timeout):  # one SIGWINCH retry
                self._hangup()
                self._reap(timeout)
                raise HarnessError(
                    "brharness: client is %s, not %s" % (self._size() or "unknown", want)
                )
        self.attached = True
        return self

    # -- keystrokes and observations ---------------------------------------------------

    def send(self, data):
        """Write bytes (or a UTF-8 str) to the client's terminal input; returns the count."""
        if not self.attached:
            raise HarnessError("brharness: send() needs an attached client")
        data = data.encode("utf-8") if isinstance(data, str) else bytes(data)
        self._drain()
        if self._eof and self._reap(0) is not None:
            raise HarnessError(
                "brharness: client exited (status %d); cannot send" % self.exit_status
            )
        try:
            written, view = 0, memoryview(data)
            while view:
                n = os.write(self._master, view)
                written, view = written + n, view[n:]
        except OSError as e:
            raise HarnessError("brharness: cannot write to the client: %s" % e) from None
        return written

    def read_until(self, pattern, timeout=OBSERVE_TIMEOUT):
        """Drain the master until `pattern` appears; return and consume the bytes up to
        and including the match (later bytes stay buffered for the next call)."""
        if self._master is None:
            raise HarnessError("brharness: read_until() needs a client")
        pattern = pattern.encode("utf-8") if isinstance(pattern, str) else bytes(pattern)
        if not pattern:
            raise HarnessError("brharness: read_until() needs a nonempty pattern")
        deadline = time.monotonic() + timeout
        while True:
            self._drain()
            found = self._buf.find(pattern)
            if found >= 0:
                end = found + len(pattern)
                out = bytes(self._buf[:end])
                del self._buf[:end]
                return out
            if self._eof or self._reap(0) is not None:  # EIO (Linux) or reaped (portable)
                self._reap(0.5)  # EIO can beat the zombie by a few ms: record the status
                self._drain()
                raise HarnessError(
                    "brharness: client exited (status %s) before %r appeared; received: %s"
                    % (self.exit_status, pattern, self._tail())
                )
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise HarnessError(
                    "brharness: %r not seen within %.1fs; received tail: %s"
                    % (pattern, timeout, self._tail())
                )
            select.select([self._master], [], [], min(remaining, 0.1))

    def wait_table(self, name, timeout=OBSERVE_TIMEOUT):
        """Poll the client's key table until it equals `name`; returns the elapsed
        seconds (the measured entry/expiry time)."""
        if not self.attached:
            raise HarnessError("brharness: wait_table() needs an attached client")
        started = time.monotonic()
        last = None
        while True:
            self._drain()
            last = self._server.tables().get(self.name)  # server gone -> propagate
            if last == name:
                return time.monotonic() - started
            if (self._eof or self._reap(0) is not None) and last is None:
                raise HarnessError(
                    "brharness: client exited (status %s) while waiting for table %r"
                    % (self.exit_status, name)
                )
            if time.monotonic() - started >= timeout:
                raise HarnessError(
                    "brharness: client %s is in table %r, never %r within %.1fs"
                    % (self.name, last, name, timeout)
                )
            time.sleep(POLL_INTERVAL)

    # -- teardown ----------------------------------------------------------------------

    def detach(self, timeout=OBSERVE_TIMEOUT):
        """detach-client -t <name> (never the prefix key), then bounded reap; hang-up is
        the only escalation."""
        if self.pid is None:
            raise HarnessError("brharness: detach() needs a client")
        if self._reap(0) is not None:  # already exited: only record
            self.name = None
            return
        try:
            self._server.run("detach-client", "-t", self.name)
        except HarnessError:
            pass  # a dead server cannot detach; the bounded wait below still reaps
        if not wait_until(lambda: self._reap(0) is not None, timeout):
            self._hangup()
            if self._reap(timeout) is None:
                raise HarnessError(
                    "brharness: client pid %d survived detach-client and hang-up" % self.pid
                )
        self.name = None

    def close(self):
        """Idempotent teardown: detach if attached, hang up, then — our own forked child
        only — SIGTERM as the last resort; ends with the child reaped and the master closed."""
        if self.attached:
            try:
                self.detach()
            except HarnessError:
                pass
        if self.pid is not None and self._reap(0) is None:
            self._hangup()
            if self._reap(OBSERVE_TIMEOUT) is None:
                os.kill(self.pid, signal.SIGTERM)  # our own forked child ONLY
                if self._reap(OBSERVE_TIMEOUT) is None:
                    raise HarnessError(
                        "brharness: client pid %d survived hang-up and SIGTERM" % self.pid
                    )
        self._hangup()
        self.attached = False
        self.name = None

    # -- private helpers -----------------------------------------------------------------

    def _drain(self):
        """Read everything currently available from the master; EIO/EOF -> self._eof."""
        while self._master is not None and not self._eof:
            if not select.select([self._master], [], [], 0)[0]:
                return
            try:
                chunk = os.read(self._master, READ_CHUNK)
            except OSError:
                self._eof = True  # slave closed: EOF, not an error to propagate
                return
            if not chunk:
                self._eof = True
                return
            self._buf += chunk

    def _reap(self, timeout):
        """waitpid status once the child exited and was reaped; None while running."""
        if self.pid is None or self.exit_status is not None:
            return self.exit_status
        deadline = time.monotonic() + timeout
        while True:
            try:
                pid, status = os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:
                return None  # reaped elsewhere (should not happen): unknown
            if pid == self.pid:
                self.exit_status = status
                self.attached = False  # 'attached' spans attach()..detach()/exit only
                return status
            if time.monotonic() >= deadline:
                return None
            time.sleep(POLL_INTERVAL)

    def _hangup(self):
        """Drain once more, then close the master (hang-up is the only escalation)."""
        self._drain()
        if self._master is not None:
            try:
                os.close(self._master)
            except OSError:
                pass
            self._master = None

    def _listed(self):
        return self.tty in self._server.tables()

    def _raw(self):
        """True once the client switched the pty to raw mode (one shared termios per pty)."""
        try:
            lflag = termios.tcgetattr(self._master)[3]
        except (termios.error, OSError):
            return True
        return not (lflag & (termios.ICANON | termios.ECHO))

    def _size(self):
        """'<w>x<h>' reported for our client, or '' when it is not listed."""
        for line in self._server.run(
            "list-clients", "-F", "#{client_name} #{client_width}x#{client_height}"
        ).stdout.splitlines():
            parts = line.split()
            if parts and parts[0] == self.tty:
                return parts[1]
        return ""

    def _tail(self):
        """The last received bytes, for error messages."""
        return repr(bytes(self._buf[-200:]))
