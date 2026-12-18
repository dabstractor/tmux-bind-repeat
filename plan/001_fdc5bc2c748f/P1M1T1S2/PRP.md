---
name: "PRP P1.M1.T1.S2 — Server lifecycle: pinned default-shell, identity, safe teardown (tests/brharness.py Server.start/stop + tests/test_server.py)"
description: |
  Test infrastructure only. Extends the existing `Server` class in `tests/brharness.py` (built by
  P1.M1.T1.S1: `Workspace`, `Server.run`, `Server._spawn`) with `start()`, `stop()`, `pid`,
  `assert_pane()`, `alive()` plus module helpers `wait_until`, `pid_alive`, `server_pids`.
  Proven by a NEW file `tests/test_server.py` (unittest, stdlib only). No product code, no docs,
  no config change. Safety goal: every server runs `/bin/sh` as `default-shell`, is identified by
  pid + owned socket, and is torn down only through its recorded pid — never `kill-server`, never pgrep.
---

## Goal

**Feature Goal**: Any later test (S3 PTY client, S4 fixtures/loaders, P1.M2–P1.M4 suites) can do `srv = Server(ws.socket_path, env=ws.env, root=ws.root).start(conf_lines, pane_command)` and get a private tmux server whose pane runs under the pinned `/bin/sh`, whose identity (pid, socket path, session id, pane pid) is recorded, and whose `stop()` provably leaves no process and no socket file behind — including the SIGTERM fallback, which signals only the recorded pid after proving that pid still is the owned server.

**Deliverable**: added methods/attributes on `Server` and three module-level helpers in `tests/brharness.py`; new `tests/test_server.py`. Nothing else.

**Success Definition**: From the repository root, `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` prints `OK` (S1's `test_isolation.py` still green) with zero skips; the number of tmux server processes whose `/proc/*/cmdline` mentions a `brharness-` workspace is identical before and after the run; `git status --porcelain` shows only `M tests/brharness.py` and `?? tests/test_server.py` (plus whatever S1's own files still show).

## User Persona

**Target User**: The implementing agents of S3/S4 and the P1.M2–M4 suites — they call `start()`/`run()`/`assert_pane()`/`stop()` and must not be able to (a) start a server with the user's login shell, (b) attach to a server they do not own, or (c) kill anything that is not the server they started.

**Use Case**: `with Workspace() as ws: srv = Server(ws.socket_path, env=ws.env, root=ws.root); srv.start(["set -g repeat-time 400"], "sleep 60"); srv.assert_pane("sleep"); print(srv.run("display-message", "-p", "#{pid}").stdout); srv.stop()`

**Pain Points Addressed**: system_context §6 hazard 1 — a probe pane launched through the user's login shell auto-attached a nested client to the live `main` server because `TMUX` was unset. Verified on this host: without the pin, a server started with `SHELL=/usr/bin/zsh` (or an invalid `SHELL`, which makes tmux fall back to the **passwd login shell**) runs panes under `zsh` with its startup files; with `set -g default-shell /bin/sh` as the first conf line the pane runs under `sh` regardless of `SHELL`.

## Why

- SPEC checklist item 1 / harness_design "Safety invariant" items 2, 4 and 5 are this item verbatim: start with a generated conf pinning `default-shell`, record `#{pid}`/`#{socket_path}`, assert `pane_current_command` before attaching, tear down via `kill-session` + bounded wait + `SIGTERM` on the recorded pid only.
- Every server-based test in the backlog (S3 recorder, S4 loaders, P1.M4 behavioural suites) consumes this API; nothing later can run without it.
- Two verified tmux behaviours make a naive implementation wrong: `tmux` **leaves the socket file behind** on both the exit-empty and the SIGTERM exit paths, and **`-f <conf>` is ignored when a server is already listening on the socket** (a second `new-session` just adds a session to the live server, whose unpinned `default-shell` then applies). Both are handled by design below and locked by tests.

## What

1. Module helpers in `tests/brharness.py`: `pid_alive(pid)`, `wait_until(predicate, timeout=5.0, interval=0.01)`, `server_pids(socket)`, plus the constants `DEFAULT_SHELL`, `PIN_LINE`, `PANE_WIDTH`, `PANE_HEIGHT`, `STOP_TIMEOUT`, `POLL_INTERVAL`, `ASSERT_PANE_TIMEOUT`, `IDENTITY_FORMAT`.
2. `Server.start(conf_lines=(), pane_command)` → `self` (panes default `80x24`; `pane_command` is required, one argv element, run as `/bin/sh -c <pane_command>` by tmux):
   - refuses when already started (`HarnessError`, no spawn);
   - if the socket path exists: a `-N` probe (`run('display-message','-p','#{pid}', check=False)`, which never starts a server) decides — live answer → `HarnessError` naming the foreign/live pid (`-f` would be ignored); probe fails (HarnessError from `run()` or rc≠0 such as `no server running on …`) → stale → `os.unlink` and continue;
   - writes `<root>/tmux.conf` = `PIN_LINE` + newline, then every `conf_lines` entry + newline (each must be a `str` without a newline; else `HarnessError`);
   - spawns exactly `[tmux, '-S', socket, '-f', <conf>, 'new-session', '-d', '-x', '80', '-y', '24', pane_command]` via `self._spawn` — **the only spawn in the module without `-N`**;
   - records `pid` (`#{pid}`), `socket_path` (`#{socket_path}`), `session_id` (`#{session_id}`), `pane_pid` (`#{pane_pid}`) with one `run('display-message','-p', IDENTITY_FORMAT)` call split on tabs; `socket_path` must equal `self.socket`; if that call fails (pane exited at once → server already gone) → unlink the stale socket and raise `HarnessError`;
   - verifies the pin: `run('show-options','-gv','default-shell').stdout.strip() == DEFAULT_SHELL`, else `self.stop()` then `HarnessError` (nested-attach hazard).
3. `Server.stop(timeout=STOP_TIMEOUT)` → `None`, idempotent, safe before start: `kill-session -t <session_id>` (a `HarnessError` from an already-dead server is tolerated) → `wait_until(not pid_alive(pid), timeout)` → if still alive: prove identity (`_prove(pid)`: the owned socket answers `#{pid}` with the same pid, or `/proc/<pid>/cmdline` contains the socket path as an argv element) → `os.kill(pid, signal.SIGTERM)` → wait again (same bound) → `HarnessError` if it survives (no SIGKILL by design) → `os.unlink(socket)` if present → clears `pid`/`socket_path`/`session_id`/`pane_pid`. Unprovable pid → `HarnessError`, nothing is signalled.
4. `Server.alive()` → `pid is not None and pid_alive(pid)` and, when `/proc` exists, `pid in server_pids(self.socket)`.
5. `Server.assert_pane(expected, timeout=ASSERT_PANE_TIMEOUT)` → the observed `#{pane_current_command}` once it equals `expected`, else `HarnessError` quoting the actual value (message mentions that `tmux`/a login shell means a nested client).
6. `tests/test_server.py` (new) proves: start→stop leaves no process and no socket; a foreign live socket path is rejected by `run()` and untouched by `stop()`; the pin beats an invalid/login `SHELL`; a live server on the socket is refused, a stale one is cleared; the only `-N`-less spawn is the start spawn with the exact argv; `os.kill` is called at most once with exactly `(recorded pid, SIGTERM)`; an unprovable pid is never signalled; `wait_until`/`pid_alive`/`server_pids` semantics.

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` → `OK`, exit 0, no `skipped`.
- [ ] After any `start()` in the suite, `show-options -gv default-shell` is `/bin/sh` and the generated conf's first line is exactly `set -g default-shell /bin/sh`.
- [ ] After `stop()`: `/proc/<pid>` absent, `os.kill(pid, 0)` raises `ProcessLookupError`, the pane pid is gone, the socket path does not exist, `server_pids(socket) == []`, `srv.pid is None`, a second `stop()` is a no-op.
- [ ] Across the whole suite, every recorded `_spawn` argv other than the start spawn begins with `[tmux_bin, '-N', '-S', socket]`; the start argv is exactly the 11-element list in "What" item 2.
- [ ] In the escalation test, `os.kill` was called exactly once with `(pid, signal.SIGTERM)` where `pid == srv.pid` recorded at start; in the refusal test, `os.kill` was never called and the server was still alive afterwards.
- [ ] Server count before and after the run (processes whose `/proc/*/cmdline` contains `brharness-`) is identical.
- [ ] `git status --porcelain`: only `tests/brharness.py` modified and `tests/test_server.py` added by this item; no `tests/__init__.py`, no `__pycache__`, no change to README/PRD/SPEC/`.gitignore`.

## All Needed Context

### Context Completeness Check

A reader who knows nothing about this repo needs: the one test command and the flat-import convention, S1's exact `Workspace`/`Server` API (restated below — it is the contract this item extends, and it may still be landing in parallel), the verified tmux behaviours (Gotchas), and the API/test blueprint. All of that is in this file; no other doc is required.

### Documentation & References

```yaml
- url: https://man7.org/linux/man-pages/man1/tmux.1.html
  why: client flags -N ("Do not start the server even if the command would normally do so"), -S, -f ("Specify an alternative configuration file"); new-session -d -x -y; kill-session -t target-session; formats pid, socket_path, session_id, pane_pid, pane_current_command; option exit-empty (default on: the server exits with its last session)
  critical: -f is read only when the SERVER starts; against a running server new-session just adds a session (verified). The socket file is NOT removed when the server exits (verified on 3.8a for exit-empty and SIGTERM) — stop() must unlink it.

- url: https://docs.python.org/3/library/os.html#os.kill
  why: presence check os.kill(pid, 0) raises ProcessLookupError when the pid is gone, PermissionError when it exists but is not signalable (treat as alive)
  critical: wait for the pid to vanish with this, not with os.path.exists('/proc/<pid>') alone; /proc is used only for the identity proof and the server scan, and only when present

- url: https://docs.python.org/3/library/time.html#time.monotonic
  why: bounded waits must use a monotonic deadline (never time.time)
- url: https://docs.python.org/3/library/signal.html#signal.SIGTERM
  why: the only signal stop() ever sends; never SIGKILL, never a bare number
- url: https://docs.python.org/3/library/unittest.mock.html#unittest.mock.patch
  why: patch('brharness.os.kill', wraps=os.kill) to record a REAL SIGTERM; patch.object(srv, '_spawn') to prove zero spawns on refusal; patch.object(Server, '_prove', return_value=False) for the unprovable-pid branch
  critical: wraps= keeps the real call; call_args_list gives the exact (pid, sig) tuples
- url: https://docs.python.org/3/library/subprocess.html#subprocess.CompletedProcess
  why: run() returns returncode/stdout/stderr (text, trailing newline from display-message)
- url: https://docs.python.org/3/library/os.html#os.unlink
  why: stale-socket removal; catch FileNotFoundError only
- url: https://docs.python.org/3/library/glob.html
  why: server_pids scans glob.glob('/proc/[0-9]*/cmdline'); treat any OSError as "skip this entry"

- file: plan/001_fdc5bc2c748f/P1M1T1S1/PRP.md
  why: THE CONTRACT this item extends — Workspace(root, home, env, socket_path, close()) and Server(socket, tmux_bin=None, *, env, root) with run(*args, check=True) (validates location, then os.stat + S_ISSOCK, then spawns [tmux,'-N','-S',socket,*args] through _spawn, wrapping rc≠0 into HarnessError with stderr) and _spawn(argv) (the ONLY subprocess.run call site: argv list, shell=False, cwd=root, env=workspace env, capture_output, utf-8/replace, check=False)
  pattern: every refusal raises HarnessError BEFORE reaching _spawn; messages start with 'brharness: '
  gotcha: do NOT edit S1's __init__/run/_spawn (S1 is landing in parallel); add class-level attribute defaults and new methods below _spawn. Reuse run() for every command after start — never a second -N-less spawn.

- file: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: "Safety invariant" items 2, 4, 5 are this item's spec; "Observers" names wait_until(predicate, timeout=5.0, interval=0.01) — S2 ships that exact helper (S3 will build wait_table/trace on it)
  gotcha: "Missing tmux … is a failure, never a skip" — still true here (no skip* anywhere)
- file: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §6 hazards 1–3 (nested attach via login shell; never kill-server; self-matching pgrep) — the reasons for the pin, the pid-only teardown and the /proc scan instead of pgrep
- file: plan/001_fdc5bc2c748f/P1M1T1S2/research/server-lifecycle-findings.md
  why: the verification table for every tmux behaviour the PRP relies on (socket left behind; -f ignored on a live server; login-shell fallback; identity formats; 20–40 ms exit latency)
- file: plan/001_fdc5bc2c748f/architecture/external_deps.md
  why: version floor is tmux 3.8+ for other reasons; nothing here moves it
```

### Current Codebase tree

```bash
# repository root — after S1 lands (S1 may still be in flight while this is implemented)
.
├── PRD.md  SPEC.md  README.md      # human-owned, read-only
├── .gitignore                        # do not touch
├── tests/
│   ├── brharness.py                  # S1: HarnessError, TMUX_BIN, REPO_ROOT, ENV_WHITELIST/OVERRIDABLE/FORBIDDEN_ENV, Workspace, Server.run/_spawn
│   └── test_isolation.py             # S1: transport tests — do NOT edit
└── plan/001_fdc5bc2c748f/            # orchestrator workspace (not product)
```

### Desired Codebase tree

```bash
tests/
├── brharness.py        # MODIFY: + constants, pid_alive, wait_until, server_pids; Server gains class attrs pid/socket_path/session_id/pane_pid/conf_path
                        #         and methods start/stop/alive/assert_pane/_prove/_unlink_socket (S1's code untouched)
└── test_server.py      # ADD: unittest cases for the lifecycle (ServerStartTests, ServerStopTests, ServerPaneTests, HelperTests)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: tmux leaves the socket file behind when the server exits (exit-empty AND SIGTERM, verified 3.8a). "No socket after stop()" holds only because stop() unlinks it.
# CRITICAL: -f <conf> is ignored if a server already listens on the socket: new-session then just ADDS a session to that server and its unpinned default-shell applies (hazard 1). start() must probe with run(..., check=False) (-N never starts a server) and refuse on a live answer.
# CRITICAL: without the pin, default-shell resolves to $SHELL when executable, else the PASSWD LOGIN SHELL (/usr/bin/zsh here) — an invalid SHELL is NOT a safe negative control; the pin is the control.
# CRITICAL: the only spawn without -N is the start spawn, through self._spawn (run() requires an existing socket and always adds -N). Every later command goes through run().
# GOTCHA: display-message -p output ends with '\n' → .strip(); the identity call uses real tabs: '#{pid}\t#{socket_path}\t#{session_id}\t#{pane_pid}'.
# GOTCHA: kill-session -t must use the recorded session id ('$0'), never bare kill-session (that killed only the most recent session in a probe and leaked a server).
# GOTCHA: stale socket (server gone) → tmux -N says "no server running on <path>"; bound-but-not-listening → "error connecting …" — both are rc≠0, both mean "stale" for start().
# GOTCHA: /proc/<server pid>/cmdline is the CLIENT argv (tmux -S <sock> -f <conf> new-session …), comm is "tmux: server"; pgrep -fc '^tmux: serve[r]' counts 0 on this host — count servers by scanning /proc/*/cmdline for the owned socket path (server_pids), never with pgrep.
# GOTCHA: a pane 'sleep 60' is exec'd by dash so pane_pid IS the sleep; 'a; b' keeps sh as pane_pid. assert_pane compares pane_current_command (the pane's process-group leader name).
# GOTCHA: unittest discover -s tests puts tests/ on sys.path → `import brharness`; no tests/__init__.py; run commands from the repo root with -B (no __pycache__).
# GOTCHA: Workspace env has LANG=C, TERM=screen, SHELL=/bin/sh, private HOME/XDG dirs, PATH=/usr/bin:/bin; the server inherits exactly that env (run-shell jobs in later suites get the private HOME).
# GOTCHA: Workspace(SHELL=...) is allowed by S1 (OVERRIDABLE) — use Workspace(SHELL="/nonexistent/shell") to force tmux's login-shell fallback in the pin test.
```

## Implementation Blueprint

### Data models and structure

```python
# tests/brharness.py — additions ONLY (stdlib: glob, os, signal, time, subprocess already/import as needed). Python 3.8+ syntax.
DEFAULT_SHELL = "/bin/sh"
PIN_LINE = f"set -g default-shell {DEFAULT_SHELL}"   # first line of every generated conf
PANE_WIDTH, PANE_HEIGHT = 80, 24
STOP_TIMEOUT = 5.0          # contract: bounded wait <= 5 s
POLL_INTERVAL = 0.01
ASSERT_PANE_TIMEOUT = 2.0
IDENTITY_FORMAT = "#{pid}\t#{socket_path}\t#{session_id}\t#{pane_pid}"   # real tab characters

def pid_alive(pid: int) -> bool:
    # os.kill(pid, 0): ProcessLookupError → False; PermissionError/other OSError → True (assume alive; nothing is ever killed without proof)
def wait_until(predicate, timeout=5.0, interval=POLL_INTERVAL) -> bool:
    # deadline = time.monotonic() + timeout; loop: if predicate(): return True; if time.monotonic() >= deadline: return False; time.sleep(interval)
    # predicate is called at least once even with timeout=0
def server_pids(socket: str) -> list:
    # for p in glob.glob('/proc/[0-9]*/cmdline'): read bytes, split b'\0'; if socket.encode() in argv and os.path.basename(argv[0]) == b'tmux' and pid != os.getpid(): keep
    # any OSError while reading an entry → skip it; no /proc → []

class Server:                                  # existing class from S1
    pid: Optional[int] = None                  # class-level defaults — do not touch S1's __init__
    socket_path: Optional[str] = None           # #{socket_path} as reported (== self.socket when up)
    session_id: Optional[str] = None            # '$0'
    pane_pid: Optional[int] = None
    conf_path: Optional[str] = None             # <root>/tmux.conf, set in start()

    def start(self, conf_lines=(), pane_command=None) -> "Server"
    def stop(self, timeout=STOP_TIMEOUT) -> None
    def alive(self) -> bool
    def assert_pane(self, expected, timeout=ASSERT_PANE_TIMEOUT) -> str
    def _prove(self, pid) -> bool               # identity proof before SIGTERM
    def _unlink_socket(self) -> None            # os.unlink(self.socket) ignoring FileNotFoundError
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: CREATE tests/test_server.py FIRST (red)
  - IMPLEMENT: the four test classes under "Implementation Patterns" (names are the contract; add assertions, not fewer cases)
  - STYLE: unittest.TestCase; stdlib only; every test: ws = Workspace(); self.addCleanup(ws.close); srv = Server(ws.socket_path, env=ws.env, root=ws.root); self.addCleanup(srv.stop)   # LIFO → stop() runs before close()
  - NAMING: test_{subject}_{expected}; module docstring cites harness_design "Safety invariant" items 2/4/5
  - RUN: python3 -B -m unittest discover -s tests -p 'test_server.py' -v → ERROR/FAIL (AttributeError: no start) — record it, that is the correct red state

Task 2: ADD helpers to tests/brharness.py (green, bottom-up)
  - IMPLEMENT: constants → pid_alive → wait_until → server_pids, placed after Workspace / before Server (or at the end of the module — keep S1's code byte-identical)
  - RUN: HelperTests green

Task 3: ADD Server lifecycle methods
  - IMPLEMENT: class attribute defaults, then start(), _unlink_socket(), _prove(), stop(), alive(), assert_pane() — in that order, all AFTER _spawn
  - PATTERN: start() uses self._spawn once (the -N-less argv); every other tmux call goes through self.run(); every refusal raises HarnessError before any spawn; every failure after a successful spawn must leave no server behind (call self.stop() before raising when a server is known to be up; unlink the stale socket when it is known to be gone)
  - RUN: ServerStartTests, ServerPaneTests, ServerStopTests green; then the full discover command → OK
  - DO NOT: edit S1's __init__/run/_spawn, test_isolation.py, or add S3/S4 functionality (no PTY, no recorder, no fixtures)

Task 4: HYGIENE
  - RUN: git status --porcelain → only tests/brharness.py modified + tests/test_server.py new (plus S1's own files if still untracked)
  - RUN: find tests -name __pycache__ -o -name __init__.py → empty; grep -c 'kill-server\|SIGKILL\|pgrep' tests/brharness.py tests/test_server.py → only the S1 refusal string, nothing new
```

### Implementation Patterns & Key Details

```python
# Server.start — the whole contract
def start(self, conf_lines=(), pane_command=None):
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
    if os.path.exists(sock):                                   # stale or live?
        try:
            cp = self.run("display-message", "-p", "#{pid}", check=False)   # -N: never starts a server
            live = cp.returncode == 0
        except HarnessError:
            live = False                                       # not a socket / "no server running" / "error connecting"
        if live:
            raise HarnessError("brharness: socket %s is in use by a live server (pid %s); -f would be ignored"
                               % (sock, cp.stdout.strip()))
        os.unlink(sock)                                        # stale: tmux leaves the file behind
    self.conf_path = os.path.join(self._root, "tmux.conf")
    with open(self.conf_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    cp = self._spawn([self.tmux, "-S", sock, "-f", self.conf_path,
                      "new-session", "-d", "-x", str(PANE_WIDTH), "-y", str(PANE_HEIGHT), pane_command])
    if cp.returncode != 0:
        raise HarnessError("brharness: server did not start (exit %d): %s" % (cp.returncode, (cp.stderr or "").strip()))
    try:
        out = self.run("display-message", "-p", IDENTITY_FORMAT).stdout.strip("\n")
    except HarnessError as e:
        self._unlink_socket()                                  # server exited at once (pane command ended immediately)
        raise HarnessError("brharness: server exited immediately after start (pane command ended at once?): %s" % e) from None
    pid_s, socket_path, session_id, pane_pid_s = out.split("\t")
    self.pid, self.pane_pid, self.session_id, self.socket_path = int(pid_s), int(pane_pid_s), session_id, socket_path
    if self.socket_path != sock:
        raise HarnessError("brharness: server reports socket %r, expected %r" % (socket_path, sock))
    shell = self.run("show-options", "-gv", "default-shell").stdout.strip()
    if shell != DEFAULT_SHELL:                                 # hazard 1 guard: the pin is only applied at server start
        self.stop()
        raise HarnessError("brharness: server default-shell is %r, not pinned to %r — refusing" % (shell, DEFAULT_SHELL))
    return self

# Server.stop — teardown (idempotent; safe before start)
def stop(self, timeout=STOP_TIMEOUT):
    pid = self.pid
    if pid is None:
        return
    try:
        self.run("kill-session", "-t", self.session_id, check=False)   # HarnessError (server already gone) is fine
    except HarnessError:
        pass
    if wait_until(lambda: not pid_alive(pid), timeout):
        pass
    elif self._prove(pid):
        os.kill(pid, signal.SIGTERM)                            # the recorded pid ONLY
        if not wait_until(lambda: not pid_alive(pid), timeout):
            raise HarnessError("brharness: server pid %d ignored SIGTERM; not escalating" % pid)
    else:
        raise HarnessError("brharness: pid %d cannot be proven to be the owned server; refusing to signal it" % pid)
    self._unlink_socket()                                       # tmux does not remove it
    self.pid = self.socket_path = self.session_id = self.pane_pid = None

def _prove(self, pid):
    try:                                                        # preferred: the owned socket answers with the same pid
        cp = self.run("display-message", "-p", "#{pid}", check=False)
        if cp.returncode == 0:
            return cp.stdout.strip() == str(pid)
    except HarnessError:
        pass
    return pid in server_pids(self.socket)                      # Linux fallback: /proc/<pid>/cmdline contains the socket path

def alive(self):
    return self.pid is not None and pid_alive(self.pid) and (not os.path.isdir("/proc") or self.pid in server_pids(self.socket))

def assert_pane(self, expected, timeout=ASSERT_PANE_TIMEOUT):
    actual = None
    def ok():
        nonlocal actual
        actual = self.run("display-message", "-p", "#{pane_current_command}").stdout.strip()
        return actual == expected
    if not wait_until(ok, timeout):
        raise HarnessError("brharness: pane runs %r, not %r — refusing (tmux or a login shell here means a nested client)" % (actual, expected))
    return actual
```

```python
# tests/test_server.py — required cases (names are the contract)
class ServerStartTests(TestCase):
    test_start_records_pid_socket_session_and_pane_size     # pid int > 0; socket_path == ws.socket_path; session_id matches r'^\$\d+$'; /proc/<pid> exists; os.kill(pid, 0) ok;
                                                             # display-message -p '#{pane_width}x#{pane_height}' == '80x24'; show-options -gv exit-empty == 'on'; srv.alive()
    test_generated_conf_always_begins_with_default_shell_pin # start(['set -g status off', 'set -g repeat-time 400'], 'sleep 60'): file == PIN_LINE + '\n' + lines + '\n';
                                                             # show-options -gv repeat-time == '400'; show-options -gv status == 'off'
    test_start_pins_default_shell_even_when_shell_env_is_invalid  # Workspace(SHELL='/nonexistent/shell') → show-options -gv default-shell == '/bin/sh'; assert_pane('sleep')
    test_start_refuses_a_live_server_on_the_socket          # second start → HarnessError mentioning 'in use'; list-sessions -F '#{session_name}' still one line; pid unchanged
    test_start_clears_a_stale_socket                        # start; run('kill-session','-t',session_id); wait_until(not pid_alive(pid)); assert os.path.exists(socket) (documents tmux leaving it);
                                                             # start again → ok, new pid != old, srv.alive()
    test_start_fails_closed_when_pane_exits_immediately     # start(pane_command='true') → HarnessError mentioning 'exited'; socket absent; pid is None; stop() no-op
    test_start_spawn_is_the_only_one_without_N              # class Recording(Server): _spawn records argv then super()._spawn; every argv[0:4] == [tmux,'-N','-S',sock] except exactly one
                                                             # == [tmux,'-S',sock,'-f',srv.conf_path,'new-session','-d','-x','80','-y','24',pane_command]; every spawn env == ws.env
                                                             # (patch('brharness.subprocess.run', wraps=subprocess.run) and inspect call_args_list kwargs)

class ServerStopTests(TestCase):
    test_stop_leaves_no_process_and_no_socket               # the contract: start; pid, pane_pid; stop(); /proc/<pid> absent; os.kill(pid,0) → ProcessLookupError; not alive(pid);
                                                             # not os.path.exists(socket); server_pids(socket) == []; srv.pid is None; stop() again → no error
    test_stop_is_idempotent_and_safe_before_start           # stop() on a fresh Server; pid None; alive() False; socket absent
    test_stop_escalates_to_sigterm_on_the_recorded_pid_only # start('sleep 60'); run('new-session','-d','-s','extra','sleep 60'); pids = list-clients? no: pane pids of both sessions via
                                                             # list-panes -s -F '#{pane_pid}'; with patch('brharness.os.kill', wraps=os.kill) as k: stop(timeout=0.5) → raises nothing;
                                                             # k.call_args_list == [call(pid, signal.SIGTERM)]; every recorded pane pid gone; socket gone; server_pids(socket) == []
    test_stop_refuses_to_signal_an_unproven_pid             # start; add 'extra' session; with patch.object(Server, '_prove', return_value=False), patch('brharness.os.kill') as k:
                                                             # assertRaises(HarnessError, srv.stop, timeout=0.2); k.assert_not_called(); srv.alive()   (real stop() runs in cleanup)
    test_foreign_socket_path_is_rejected_and_never_touched  # wsA/wsB, srvA/srvB both started; srvA.socket = wsB.socket_path; with patch.object(srvA, '_spawn') as sp:
                                                             # assertRaises(HarnessError, srvA.run, 'display-message', '-p', '#{pid}'); sp.assert_not_called(); srvA.stop() (pid None → no-op);
                                                             # srvB.alive() and srvB.run('list-sessions','-F','#{session_name}').stdout.strip() == srvB.session_name

class ServerPaneTests(TestCase):
    test_assert_pane_accepts_the_recorder_and_rejects_mismatch   # 'sleep 60' → assert_pane('sleep') == 'sleep'; assert_pane('zsh') → HarnessError containing 'sleep'
    test_assert_pane_waits_for_exec_and_times_out                # pane 'sleep 0.1; exec sleep 60' → assert_pane('sleep', timeout=3.0) == 'sleep' (waits through the sh phase);
                                                                # assert_pane('cat', timeout=0.1) → HarnessError with 'sleep' in the message; elapsed >= 0.1

class HelperTests(TestCase):
    test_wait_until_honours_timeout_and_returns_promptly          # wait_until(lambda: False, timeout=0.1) is False and elapsed >= 0.1; wait_until(lambda: True, timeout=0) is True
    test_pid_alive_semantics                                       # pid_alive(os.getpid()); p = subprocess.Popen(['true']); p.wait(); not pid_alive(p.pid)
    test_server_pids_finds_only_the_owned_server                   # [] before start (the user's live server is never listed); [srv.pid] while up; [] after stop
```

### Integration Points

```yaml
TEST_RUNNER:      # the one command, from the repository root (harness_design; S1's gate)
  - command: "python3 -B -m unittest discover -s tests -p 'test_*.py' -v"
  - orchestrator gate: no .prd/checks.json exists → this command IS the required gate; exit 0, no skips
LATER_SUBTASKS:   # consumers of this API — do NOT implement here
  - S3: PtyClient attaches only after srv.assert_pane(<recorder leader>); recorder 'stty raw -echo; cat >> pane.bin' shows pane_current_command 'sh' unless it execs
  - S4: fixture writers pass conf_lines (synthetic declarations only) and product loaders call run('run-shell', …) on this server
  - P1.M4.T2.S3: two servers = two Workspaces; server_pids() distinguishes them; never pgrep
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat      # must be the repo root
python3 -B -c "import ast,sys; [ast.parse(open(f).read(), f) for f in sys.argv[1:]]" tests/brharness.py tests/test_server.py   # no output = OK; no __pycache__ created
python3 -B -c "import sys; sys.path.insert(0,'tests'); import brharness as b; print(b.TMUX_BIN, b.PIN_LINE, b.wait_until(lambda: True, 0), b.pid_alive(1))"
# Expected: "/usr/bin/tmux set -g default-shell /bin/sh True True". Do NOT use python3 -m py_compile (writes __pycache__).
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_server.py' -v     # every test ... ok; "OK"; exit 0; no "skipped" (≈ 2–3 s: starts/stops are ~50 ms each)
python3 -B -m unittest discover -s tests -p 'test_*.py' -v           # S1 + S2 → OK
```

### Level 3: Integration Testing (no leaked servers, fail-not-skip)

```bash
count() { python3 -c "import glob; print(sum(1 for p in glob.glob('/proc/[0-9]*/cmdline') if b'brharness-' in open(p,'rb').read()))"; }
before=$(count); python3 -B -m unittest discover -s tests -p 'test_*.py' >/dev/null 2>&1; rc=$?; after=$(count); echo "rc=$rc before=$before after=$after"
# Expected: rc=0 and before == after (normally 0 == 0): every brharness server exited and every socket was unlinked
BRHARNESS_TMUX=/nonexistent/tmux python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E "FAILED|RuntimeError" | head -2   # still FAILED (errors=N), never "skipped"
ls /tmp/brharness-* 2>/dev/null | head -1     # Expected: no output (Workspace roots removed by close())
```

### Level 4: Hygiene

```bash
git status --porcelain                                              # Expected: " M tests/brharness.py", "?? tests/test_server.py" (+ S1's files if still untracked)
find tests -name __pycache__ -o -name __init__.py | wc -l           # Expected: 0
grep -n "kill-server\|SIGKILL\|pgrep\|shell=True" tests/brharness.py tests/test_server.py   # Expected: only S1's run() refusal of 'kill-server'; nothing added by S2
grep -c "skipTest\|skipIf\|skipUnless\|expectedFailure" tests/test_server.py   # Expected: 0
```

## Final Validation Checklist

### Technical Validation
- [ ] Level 1 syntax/import check passes with no `__pycache__`
- [ ] Level 2: `test_server.py` OK; full discover command OK, exit 0, zero skips
- [ ] Level 3: `brharness-` server count identical before/after; missing tmux still fails the suite
- [ ] Level 4: only `tests/brharness.py` modified and `tests/test_server.py` added; S1's code untouched except additions

### Feature Validation
- [ ] Generated conf's first line is exactly `set -g default-shell /bin/sh`; `show-options -gv default-shell` is `/bin/sh` after every start, including with `SHELL=/nonexistent/shell`
- [ ] start→stop: no `/proc/<pid>`, no pane pid, no socket file, `server_pids(socket) == []`
- [ ] Live server on the socket → refused; stale socket → cleared; immediate-exit pane → fails closed with no socket left
- [ ] Escalation: `os.kill` called exactly once with `(recorded pid, SIGTERM)`; unprovable pid → `HarnessError`, no signal
- [ ] Foreign socket: `run()` refuses with zero spawns; `stop()` leaves the other server alive
- [ ] Exactly one `-N`-less spawn per start, with the exact 11-element argv; every other spawn starts with `[tmux,'-N','-S',socket]`

### Code Quality Validation
- [ ] Public names exactly: `DEFAULT_SHELL`, `PIN_LINE`, `PANE_WIDTH`, `PANE_HEIGHT`, `STOP_TIMEOUT`, `POLL_INTERVAL`, `ASSERT_PANE_TIMEOUT`, `IDENTITY_FORMAT`, `pid_alive`, `wait_until`, `server_pids`, `Server.start/stop/alive/assert_pane/pid/socket_path/session_id/pane_pid/conf_path`
- [ ] stdlib only; Python 3.8+ syntax; messages prefixed `brharness: `
- [ ] No S3/S4 functionality (no PTY, recorder, fixtures, loaders); `test_isolation.py` unchanged

### Documentation & Deployment
- [ ] No README/PRD/SPEC/CHANGELOG changes (test infrastructure only)
- [ ] Module docstring of `brharness.py` gains one line documenting `start()/stop()`; nothing user-facing

---

## Anti-Patterns to Avoid

- ❌ `kill-server`, bare `kill-session` (without the recorded `-t` id), `SIGKILL`, or any `pkill`/`pgrep`-driven kill — teardown signals only the recorded pid after proof
- ❌ Spawning `new-session` when a server already listens on the socket (`-f` silently ignored → unpinned login shell)
- ❌ Trusting the socket path's existence as "server up" — tmux leaves the file behind; probe with `-N` (`check=False`) or `pid_alive`
- ❌ A second spawn without `-N`, or a shell string instead of an argv list
- ❌ Unlinking the socket while the server may still be alive; raising without cleanup after a successful spawn
- ❌ `assert_pane` comparing against the configured command instead of `#{pane_current_command}`, or attaching before it passes
- ❌ `skip*`/`expectedFailure`, editing S1's `run`/`_spawn`/`__init__` or `test_isolation.py`, adding `tests/__init__.py`

**Confidence Score**: 9/10 — every tmux behaviour the design depends on was verified on this host (tmux 3.8a), the API sits on a precise S1 contract, and the two traps (left-behind socket, ignored `-f`) are handled by design and locked by tests. Residual risk: S1 landing with a slightly different attribute name (`_root`/`_env`/`tmux`) — the PRP states them explicitly.
