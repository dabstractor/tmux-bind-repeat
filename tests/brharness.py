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

Environment hook: BRHARNESS_TMUX may be set to the absolute path of a tmux
binary to test against; otherwise tmux is discovered via PATH at import. When
no usable tmux binary can be found, importing this module raises RuntimeError
so the whole suite fails loudly at load time — a missing binary must be a
clear failure for the full suite, never a per-test opt-out.
"""

import os
import pathlib
import shutil
import stat
import subprocess
import tempfile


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


class Server:
    """Fail-closed tmux transport bound to one workspace-owned socket."""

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
