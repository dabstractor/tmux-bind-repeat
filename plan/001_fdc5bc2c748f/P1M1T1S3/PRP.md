---
name: "PRP P1.M1.T1.S3 — PTY client, raw pane recorder, bounded-wait observers (tests/brharness.py PtyClient + Server observers/recorder + tests/test_client.py)"
description: |
  Test infrastructure only. Adds to the existing `tests/brharness.py` (S1: `Workspace`, `Server.run/_spawn`;
  S2: `Server.start/stop/alive/assert_pane`, `wait_until`, `pid_alive`, `server_pids`, `PANE_WIDTH/HEIGHT`,
  `POLL_INTERVAL`) a real-terminal client `PtyClient` (`pty.fork()` + `execve(tmux -N -S sock -f conf -u
  attach-session -t session)`), the raw-mode pane recorder (`Server.recorder_command/start_recorder/pane_bytes/
  clear_pane_bytes`) and the bounded-wait observers (`Server.trace()`, `Server.tables()`,
  `PtyClient.wait_table()`, `PtyClient.read_until()`). Proven by a NEW file `tests/test_client.py` (unittest,
  stdlib only). No product code, no docs, no config change. No fixed sleeps: every wait is a deadline loop.
---

## Goal

**Feature Goal**: Any later test (P1.M1.T2 hand-written control pair, S4 fixture writers/loaders, every P1.M4 behavioural suite) can do `srv = Server(...).start_recorder(conf_lines); c = PtyClient(srv).attach(); c.send(ctrl('b')); c.wait_table('prefix'); c.send(b'a'); c.wait_table('alpha'); assert srv.trace() == 'A'; assert srv.pane_bytes() == b''` and get deterministic, bounded observations of a REAL tmux client — its key table, the `@trace` counter, the raw bytes delivered to the pane and the bytes drawn on its terminal — with the client always reaped and the session left alive after `detach()`/`close()`.

**Deliverable**: `PtyClient` class, six `Server` additions, two module constants and one module helper in `tests/brharness.py`; new `tests/test_client.py`. Nothing else.

**Success Definition**: From the repository root, `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` prints `OK` with zero skips (S1's and S2's files still green); the number of processes whose `/proc/*/cmdline` mentions a `brharness-` workspace (servers AND clients) is identical before and after the run; `git status --porcelain` shows only `M tests/brharness.py` and `?? tests/test_client.py` (plus whatever S1/S2 still show); no `pane.bin` anywhere in the checkout.

## User Persona

**Target User**: The implementing agents of P1.M1.T2 (control pair), S4 (fixtures/loaders) and P1.M4 (real-product suites). They send keystrokes to a real client and observe tmux's native behaviour; they must never need `time.sleep`, a prefix key, a pty fd or tmux client flags.

**Use Case**: `with Workspace() as ws: srv = Server(ws.socket_path, env=ws.env, root=ws.root); srv.start_recorder(["set -g repeat-time 400", "bind-key -T root x set-option -ag @trace X"]); c = PtyClient(srv).attach(); c.send(b"x"); assert wait_until(lambda: srv.trace() == "X"); c.send(b"y"); assert wait_until(lambda: srv.pane_bytes() == b"y"); c.detach(); srv.stop()`

**Pain Points Addressed**: system_context §3 "Pane byte recording: a pane running `cat > file` in canonical mode buffers until newline … the harness recorder must run `stty raw -echo` first"; harness_design "Observers (bounded waits, no fixed short sleeps)" and safety invariant item 4 ("Before attaching a client, assert `pane_current_command` is the recorder"); SPEC checklist item 1 ("build the isolated PTY harness").

## Why

- harness_design names this item verbatim: "`PtyClient`, pane byte recorder, bounded-wait observers" in `brharness.py`, with `trace()` = `show-options -gv @trace`, `table(client)` = `list-clients -F '#{client_name} #{client_key_table}'`, `wait_table(name)` for entry/timeout transitions, and `read_until(pattern, timeout)` for on-terminal diagnostics.
- BR2/BR3/BR4/BR5/BR6 are all "real terminal" contracts: only a client whose keystrokes pass through tmux's tty key parser (`tty_keys_next`) exercise the two-binding expansion, the repeat tables and the native fallback. Control mode (`tmux -C`) bypasses that path, so a PTY client is the only valid instrument.
- Every later suite consumes this API; nothing in P1.M1.T2, S4 or P1.M4 can run without it.

## What

1. `PtyClient(server, *, term=CLIENT_TERM, rows=PANE_HEIGHT, cols=PANE_WIDTH)` in `tests/brharness.py`:
   - `attach(timeout=OBSERVE_TIMEOUT)` → `self`: refuses when already attached/attaching or when the server is not started (`HarnessError`, no fork); forks with `pty.fork()`; the child sets the window size on fd 0 and `os.execve`s `[tmux, '-N', '-S', socket, '-f', conf_path, '-u', 'attach-session', '-t', session_id]` (the `-t` pair only when `session_id` is known) with the server's child env plus `TERM=<term>` and no `TMUX*` variable; the parent records `pid`, `master`, `tty = os.ptsname(master)` and waits (bounded) until `list-clients` lists `self.tty` **and** the pty termios has `ICANON|ECHO` clear, then until `#{client_width}x#{client_height}` is `<cols>x<rows>` (one parent-side `TIOCSWINSZ` retry, else `HarnessError`). A child that exits before being listed is reaped and its terminal output is quoted in the `HarnessError`. Sets `name = tty`.
   - `send(data) -> int`: requires an attached client; drains the master first (fail-closed when the client has exited: `HarnessError`); writes all bytes to the master (loop over partial writes); returns the count.
   - `read_until(pattern, timeout=OBSERVE_TIMEOUT) -> bytes`: `str` patterns are UTF-8 encoded; drains the master with `select` until `pattern` is found; returns and consumes the bytes up to and including the match; keeps later bytes for the next call; `HarnessError` on timeout (quoting the received tail) or when the client exited first (quoting the exit status).
   - `wait_table(name, timeout=OBSERVE_TIMEOUT) -> float`: polls `server.tables()[self.name]` (draining the master each iteration) until it equals `name`; returns the elapsed seconds since the call; `HarnessError` on timeout (quoting the last table seen) or client exit.
   - `detach(timeout=OBSERVE_TIMEOUT)`: if the child already exited, only records the status; otherwise `server.run('detach-client', '-t', self.name)` (a `HarnessError` from a dead server is tolerated), bounded wait for the child, hang-up (`os.close(master)`) as the only escalation, `HarnessError` if it survives; records `exit_status`, clears `name`. Never uses the prefix key (BR5).
   - `close()`: idempotent; detaches (tolerating a `HarnessError`), reaps with `waitpid(WNOHANG)` loops; if our own forked child is still alive after the hang-up: `SIGTERM` that pid only, bounded wait, `HarnessError` if it survives; closes the master. `attached` is `True` only between a successful `attach()` and `detach()`/exit.
   - No thread, no fixed sleep; `time.sleep(POLL_INTERVAL)` only inside `time.monotonic()` deadline loops.
2. `Server` additions (same file, below S2's methods; S1/S2 code untouched):
   - `recorder_command() -> str` = `RECORDER_COMMAND % shlex.quote(os.path.join(self._root, PANE_FILE))` (absolute, inside the workspace root).
   - `start_recorder(conf_lines=()) -> self` = `start(conf_lines, recorder_command())`, `assert_pane(RECORDER_LEADER)`, then `wait_until(os.path.exists(<root>/pane.bin))` (the shell opens the file for `>>` only after `stty raw -echo` has run — this is the real readiness signal) else `HarnessError`.
   - `pane_bytes() -> bytes` reads `<root>/pane.bin` (`HarnessError` when it does not exist, naming `start_recorder()`); `clear_pane_bytes()` truncates it (safe: `cat >>` is `O_APPEND`).
   - `trace() -> str` = `run('show-options', '-gv', '@trace', check=False)`, `''` when rc≠0 (`invalid option: @trace`); the table append fixture is `set-option -ag @trace X`.
   - `tables() -> dict` = `{client_name: key_table}` from `run('list-clients', '-F', TABLES_FORMAT)` (space-separated; `{}` when no client is attached).
3. Module constants `CLIENT_TERM = "xterm-256color"`, `OBSERVE_TIMEOUT = 5.0`, `PANE_FILE = "pane.bin"`, `RECORDER_COMMAND = "stty raw -echo; cat >> %s"`, `RECORDER_LEADER = "sh"`, `TABLES_FORMAT = "#{client_name} #{client_key_table}"`, `READ_CHUNK = 65536`; helper `ctrl(letter) -> bytes` (`ctrl('b') == b'\x02'`).
4. `tests/test_client.py` (new) proves: attach lists the client in table `root` at `80x24` with `TERM=xterm-256color` and no `TMUX*` in its environment; a root-bound key writes its marker to `@trace` within the bounded wait (and nothing to the pane); a raw unbound `x` reaches `pane.bin` immediately; the canonical-mode recorder buffers until a newline (why raw mode is required); `trace()`/`tables()` semantics incl. `wait_table` both ways; `read_until` match/timeout/str pattern; `detach()` removes the client, reaps it (status 0) and keeps the session; `close()` without detach hangs up the client and keeps the server; `attach()` against a dead server fails closed and quotes `no server running`; `read_until` fails promptly when the client exits; refusals before attach; the recorder path is absolute inside the workspace.

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` → `OK`, exit 0, no `skipped`.
- [ ] After `attach()`: `server.tables()[client.name] == 'root'`, `client.name == os.ptsname(client.master)` is NOT required (master is private) but `list-clients -F '#{client_name} #{client_width}x#{client_height} #{client_termname} #{client_utf8}'` equals `<client.name> 80x24 xterm-256color 1`, `#{session_attached}` is `1`.
- [ ] A root-bound key (`bind-key -T root x set-option -ag @trace X`) sent with `send(b"x")` is visible as `trace() == "X"` through `wait_until(..., 5.0)` in under 2 s (typically ~2 ms); `pane_bytes()` stays unchanged.
- [ ] With `start_recorder()`, `send(b"x")` makes `pane_bytes() == b"x"` within the 5 s bound in under 2 s (typically ~10 ms) — the byte is not newline-terminated.
- [ ] After `detach()`: `server.tables() == {}`, `os.waitpid(client.pid, os.WNOHANG)` raises `ChildProcessError` (reaped), `client.exit_status == 0`, `server.alive()`, `#{session_attached}` == `0`.
- [ ] After `close()` without detach: client reaped, `server.tables() == {}`, `server.alive()`.
- [ ] `attach()` on a stopped server raises `HarnessError` mentioning `no server running`; the child is reaped; `pid_alive(server.pid)` stays False and `server_pids(socket) == []` (nothing was started).
- [ ] Process count (`/proc/*/cmdline` containing `brharness-`) identical before and after the whole suite; `find . -name 'pane*.bin' -not -path './.git/*'` → empty; `find tests -name __pycache__ -o -name __init__.py` → empty.

## All Needed Context

### Context Completeness Check

A reader who knows nothing about this repo needs: the one test command and flat-import convention, the exact S1/S2 API this item builds on (restated below — S2 may still be landing), the verified tmux/PTY behaviours (Gotchas), and the API/test blueprint. All of that is in this file; no other doc is required to implement.

### Documentation & References

```yaml
- url: https://man7.org/linux/man-pages/man1/tmux.1.html
  why: client flags -N ("Do not start the server even if the command would normally do so"), -S, -f, -u; attach-session -t target-session; detach-client -t target-client; switch-client -t target-client -T key-table; list-clients -F; display-message; formats client_name, client_key_table, client_width, client_height, client_termname, client_utf8, session_attached; set-option -ag
  critical: attach-session with -N never starts a server (verified: prints "no server running on <sock>", exit code 1); without -N an attach on a dead socket CAN start a server from the conf — -N is mandatory, exactly as for run().

- url: https://docs.python.org/3/library/pty.html#pty.fork
  why: pty.fork() returns (pid, master_fd) in the parent and 0 in the child with the slave on fd 0/1/2
  critical: the master fd is closed in the child (verified via forkpty) — the child branch must only use fd 0 and must end in os.execve or os._exit(127), never raise (an exception after fork would run the rest of the test in the child)

- url: https://docs.python.org/3/library/os.html#os.execve
  why: os.execve(path, argv, env) — path is the absolute TMUX_BIN (server.tmux), env is a fresh dict
- url: https://docs.python.org/3/library/os.html#os.ptsname
  why: os.ptsname(master_fd) → '/dev/pts/N' == tmux #{client_name} of our client (verified); this is how a client recognises itself among several
- url: https://docs.python.org/3/library/os.html#os.waitpid
  why: os.waitpid(pid, os.WNOHANG) → (0, 0) while running, (pid, status) once exited, ChildProcessError once reaped
  critical: every client child must be reaped exactly once (detach/close/read_until exit path); status >> 8 is the exit code, status == 0 after detach-client
- url: https://docs.python.org/3/library/select.html#select.select
  why: select.select([master], [], [], timeout) before os.read; a readable master whose slave side is closed raises OSError(EIO) on read (Linux) — that is EOF, not an error to propagate
- url: https://docs.python.org/3/library/fcntl.html#fcntl.ioctl
  why: fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0)) sets the pty size; done on fd 0 in the child before execve (verified: client 80x24 at first listing)
  critical: a fresh pty is 0x0; without this the client would resize the session to 0x0
- url: https://docs.python.org/3/library/termios.html#termios.tcgetattr
  why: tcgetattr(master)[3] is lflag; ICANON and ECHO are clear once the tmux client set raw mode (verified) — the pty has one shared termios, so the master reflects the slave's settings
- url: https://docs.python.org/3/library/shlex.html#shlex.quote
  why: quoting the recorder path inside the pane command string
- url: https://docs.python.org/3/library/time.html#time.monotonic
  why: every bounded wait uses a monotonic deadline

- file: plan/001_fdc5bc2c748f/P1M1T1S1/PRP.md
  why: THE base contract. Landed code (tests/brharness.py): HarnessError; ENV_WHITELIST; FORBIDDEN_ENV = ('TMUX','TMUX_PANE','TMUX_TMPDIR'); TMUX_BIN (absolute); Workspace(**overrides) with .root/.home/.env (fresh copy each access, LANG=C, SHELL=/bin/sh, TERM ambient-or-screen, private HOME/XDG)/.socket_path/.path(*parts)/.close(); Server(socket, tmux_bin=None, *, env, root) with .socket, .tmux (absolute binary), ._env (the child env dict), ._root; run(*args, check=True) validates the socket then spawns [tmux,'-N','-S',socket,*args] through _spawn and raises HarnessError on rc≠0 when check (returns the CompletedProcess when check=False; still raises when the socket file is missing or the path is foreign)
  pattern: every refusal raises HarnessError BEFORE any fork/spawn; messages start with 'brharness: '
  gotcha: do NOT edit S1's or S2's code; add new names only. PtyClient reads server._env and server.tmux (module-internal by design)
- file: plan/001_fdc5bc2c748f/P1M1T1S2/PRP.md
  why: THE CONTRACT this item consumes — Server.start(conf_lines=(), pane_command=None) -> self (writes <root>/tmux.conf = PIN_LINE + conf_lines, the only -N-less spawn, records pid, socket_path, session_id ('$0'), pane_pid, conf_path); stop(timeout=STOP_TIMEOUT) (idempotent, unlinks the socket, clears pid etc.); alive(); assert_pane(expected, timeout=ASSERT_PANE_TIMEOUT) comparing #{pane_current_command}; module helpers pid_alive(pid), wait_until(predicate, timeout=5.0, interval=0.01) -> bool (predicate called at least once even with timeout=0), server_pids(socket); constants PANE_WIDTH=80, PANE_HEIGHT=24, POLL_INTERVAL=0.01
  gotcha: S2 is landing in parallel — if an attribute is missing, re-read that PRP; never invent a second start()
- file: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: "Observers (bounded waits, no fixed short sleeps)" and "Pane bytes: … recorder = stty raw -echo && cat >> pane.bin; canonical mode buffers until newline, hence raw" are this item's spec; safety invariant item 4 (assert the pane before attaching)
- file: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §3 probe table (what later tests observe through this client) and §6 hazards (nested attach; never kill-server)
- file: plan/001_fdc5bc2c748f/P1M1T1S3/research/pty-client-findings.md
  why: the verification table for every behaviour this PRP relies on (timings, exit statuses, EIO, LANG=C tab rewriting, recorder readiness = file exists, switch-client on an empty table)
- file: plan/001_fdc5bc2c748f/P1M1T1S3/research/pty_probe.py
  why: the runnable probe (run from /tmp with python3 -B) that produced the table; re-run it if a later tmux version behaves differently
- file: tests/test_isolation.py
  why: the house test style — unittest.TestCase, stdlib only, `import brharness`, `ws = brharness.Workspace(); self.addCleanup(ws.close)`, assertions through `brharness.<name>` (the module is reloaded by one isolation test; never freeze `brharness.HarnessError` in a module-level alias)
  pattern: class docstring cites the SPEC/architecture item; test_{subject}_{expected}; no skip* anywhere
```

### Current Codebase tree

```bash
# repository root — S1 landed; S2 may still be in flight while this is implemented
.
├── PRD.md  SPEC.md  README.md      # human-owned, read-only
├── .gitignore                        # do not touch
├── tests/
│   ├── brharness.py                  # S1: HarnessError, Workspace, Server.run/_spawn; S2: start/stop/alive/assert_pane, wait_until, pid_alive, server_pids
│   ├── test_isolation.py             # S1 — do NOT edit
│   └── test_server.py                # S2 — do NOT edit
└── plan/001_fdc5bc2c748f/            # orchestrator workspace (not product)
```

### Desired Codebase tree

```bash
tests/
├── brharness.py        # MODIFY: + imports (fcntl, pty, select, shlex, struct, termios; errno/os/select/signal/time as needed),
                        #         + constants CLIENT_TERM, OBSERVE_TIMEOUT, PANE_FILE, RECORDER_COMMAND, RECORDER_LEADER,
                        #           TABLES_FORMAT, READ_CHUNK, + ctrl(), + Server.recorder_command/start_recorder/pane_bytes/
                        #           clear_pane_bytes/trace/tables, + class PtyClient (S1/S2 code untouched)
└── test_client.py      # ADD: unittest cases (AttachTests, KeyObservationTests, RecorderTests, ObserverTests,
                        #      ReadTests, DetachTests, RefusalTests)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: after pty.fork() the child branch must never raise: wrap everything in try/except BaseException: os._exit(127).
#           The master fd is closed in the child (forkpty) — use fd 0 only, then os.execve(server.tmux, argv, env).
# CRITICAL: a fresh pty is 0x0; tmux resizes the session to the client's size. Set TIOCSWINSZ on fd 0 in the child
#           BEFORE execve and verify '#{client_width}x#{client_height}' == '80x24' after attach (retry once from the parent).
# CRITICAL: the attach argv MUST contain -N: without it, attach-session on a dead socket starts a server from the conf.
#           With -N: client prints 'no server running on <sock>' and exits with code 1 (waitpid status 256) — quote it in HarnessError.
# CRITICAL: LANG=C (the Workspace env) makes tmux rewrite TAB in display-message output to '_' (verified). Never use '\t' in a
#           format here: tables() uses '#{client_name} #{client_key_table}'. S2's IDENTITY_FORMAT uses tabs: if srv.start() fails
#           with a ValueError about unpacking/splitting, change S2's IDENTITY_FORMAT and its split separator to '|' (both in this
#           file), keep test_server.py green, and report the deviation in your result.
# CRITICAL: 'show-options -gv @trace' exits 1 ('invalid option: @trace') while unset → trace() uses check=False and returns ''.
# CRITICAL: a key table exists only once it has a binding: 'switch-client -T alpha' fails with "table alpha doesn't exist" when
#           alpha is empty — use 'prefix' in tests, or bind a key first.
# CRITICAL: read() on the master raises OSError(EIO) once the client has exited and the buffer is drained — that is EOF.
#           Reap the child (waitpid WNOHANG) on that path; never let EIO escape as OSError.
# GOTCHA: recorder readiness. '#{pane_current_command}' is 'sh' from the moment the pane starts (the sh -c wrapper), so
#         assert_pane('sh') alone does NOT prove 'stty raw -echo' has run. The file <root>/pane.bin is opened by the shell
#         for '>>' only AFTER stty finished → wait_until(os.path.exists(path)) in start_recorder(). The file exists empty
#         before any key; bytes sent before cat(1) reads are queued by the tty (raw, VMIN=1), nothing is lost.
# GOTCHA: 'cat >> file' is O_APPEND: truncating the file (clear_pane_bytes) makes later bytes land at offset 0 — the
#         'exactly once' idiom is clear_pane_bytes(); send(...); wait_until(lambda: srv.pane_bytes() == b'x').
# GOTCHA: the recorder path must be absolute inside the workspace (shlex.quote(os.path.join(server._root, PANE_FILE))).
#         A relative 'cat > pane.bin' lands in whatever cwd the probe ran from — a stray pane.bin in the checkout is a defect.
# GOTCHA: detach-client -t <client_name> (the '/dev/pts/N' from os.ptsname(master)) exits the client with status 0 in ~10 ms;
#         os.close(master) hangs it up (exit code 1) in ~10 ms; kill-session while attached exits it with status 0 ('[exited]')
#         in ~110 ms. Only our own forked child is ever signalled (SIGTERM in close()), never the server.
# GOTCHA: S2's server_pids(socket) also matches an attached PtyClient (its argv holds the socket path and argv[0] is tmux).
#         Discriminate with /proc/<pid>/comm == 'tmux: server' (client: 'tmux: client'); never assert server_pids == [pid] with a client attached.
# GOTCHA: cleanup order in tests: self.addCleanup(srv.stop) FIRST, then self.addCleanup(client.close) → LIFO detaches the client
#         before the session is killed. close() still reaps a client whose session died first.
# GOTCHA: 'TMUX' set in the client environment does not prevent attaching on 3.8a — the protection is S1's env (no TMUX*), keep it.
# GOTCHA: unittest discover -s tests puts tests/ on sys.path → `import brharness`; no tests/__init__.py; run from the repo root
#         with -B (no __pycache__); missing tmux/terminfo is a failure, never a skip (xterm-256color terminfo must exist —
#         a missing entry makes the client print 'terminal entry not found' and exit 1, surfaced by attach()).
```

## Implementation Blueprint

### Data models and structure

```python
# tests/brharness.py — additions ONLY (stdlib: fcntl, pty, select, shlex, struct, termios; os/signal/time already imported by S2).
CLIENT_TERM = "xterm-256color"
OBSERVE_TIMEOUT = 5.0                       # one bound for attach/read_until/wait_table/recorder readiness
PANE_FILE = "pane.bin"
RECORDER_COMMAND = "stty raw -echo; cat >> %s"
RECORDER_LEADER = "sh"                      # #{pane_current_command} of the recorder pane (the sh -c wrapper leads it)
TABLES_FORMAT = "#{client_name} #{client_key_table}"
READ_CHUNK = 65536

def ctrl(letter: str) -> bytes:             # ctrl('b') == b'\x02' (C-b); the harness itself never knows the prefix key
    return bytes([ord(letter.upper()) & 0x1F])

class Server:                               # existing class from S1/S2 — additions only, placed after S2's methods
    def recorder_command(self) -> str       # RECORDER_COMMAND % shlex.quote(os.path.join(self._root, PANE_FILE))
    def start_recorder(self, conf_lines=()) -> "Server"   # start(conf_lines, self.recorder_command()) + readiness
    def pane_bytes(self) -> bytes           # <root>/pane.bin or HarnessError('no recorder file … start_recorder()')
    def clear_pane_bytes(self) -> None      # truncate (O_APPEND-safe)
    def trace(self) -> str                  # show-options -gv @trace, '' when unset (check=False)
    def tables(self) -> dict                # {client_name: key_table}

class PtyClient:
    # public attributes: name (client_name or None), tty ('/dev/pts/N'), pid (forked child or None),
    #                    exit_status (waitpid status or None), attached (bool)
    def __init__(self, server, *, term=CLIENT_TERM, rows=PANE_HEIGHT, cols=PANE_WIDTH)
    def attach(self, timeout=OBSERVE_TIMEOUT) -> "PtyClient"
    def send(self, data) -> int
    def read_until(self, pattern, timeout=OBSERVE_TIMEOUT) -> bytes
    def wait_table(self, name, timeout=OBSERVE_TIMEOUT) -> float
    def detach(self, timeout=OBSERVE_TIMEOUT) -> None
    def close(self) -> None
    # private: _drain(), _reap(timeout), _wait_child(timeout), _hangup(), _listed(), _raw(), _size(), _tail()
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: CREATE tests/test_client.py FIRST (red)
  - IMPLEMENT: the test classes under "Implementation Patterns" (names are the contract; add assertions, not fewer cases)
  - STYLE: unittest.TestCase; stdlib only; per test: ws = brharness.Workspace(); self.addCleanup(ws.close);
           srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root); self.addCleanup(srv.stop);
           srv.start_recorder([...]) or srv.start([...], 'sleep 60'); c = brharness.PtyClient(srv); self.addCleanup(c.close)   # LIFO
  - RUN: python3 -B -m unittest discover -s tests -p 'test_client.py' -v → ERROR (AttributeError: no PtyClient) — the correct red state

Task 2: ADD Server observers and recorder helpers to tests/brharness.py
  - IMPLEMENT: constants, ctrl(), recorder_command(), start_recorder(), pane_bytes(), clear_pane_bytes(), trace(), tables()
  - RUN: ObserverTests.recorder/trace/tables cases and RecorderTests.canonical case green

Task 3: ADD PtyClient (attach → send → read_until → wait_table → detach → close, in that order)
  - PATTERN: attach() forks exactly once; every later tmux call goes through server.run(); every refusal raises HarnessError
           before the fork; the child branch ends in execve or os._exit(127); every path that notices an exited child reaps it
  - RUN: the whole file green, then the full discover command → OK

Task 4: HYGIENE
  - RUN: git status --porcelain → only tests/brharness.py modified + tests/test_client.py new (plus S1/S2 files if still untracked)
  - RUN: grep -n "time.sleep" tests/brharness.py → every hit is inside a deadline loop (S2's wait_until plus the PtyClient loops); nothing unconditional
  - RUN: find . -name 'pane*.bin' -not -path './.git/*' → empty; find tests -name __pycache__ -o -name __init__.py → empty
```

### Implementation Patterns & Key Details

```python
# --- attach: the whole contract -------------------------------------------------------------
def attach(self, timeout=OBSERVE_TIMEOUT):
    if self._pid is not None:
        raise HarnessError("brharness: client already attached or attaching (pid %d)" % self._pid)
    srv = self._server
    if getattr(srv, "pid", None) is None:
        raise HarnessError("brharness: server is not started; call start() first")
    env = dict(srv._env)
    env["TERM"] = self._term
    for key in FORBIDDEN_ENV:
        env.pop(key, None)
    argv = [srv.tmux, "-N", "-S", srv.socket, "-f", getattr(srv, "conf_path", ""), "-u", "attach-session"]
    if getattr(srv, "session_id", None):
        argv += ["-t", srv.session_id]
    pid, master = pty.fork()
    if pid == 0:                                   # CHILD: fd 0 is the slave; the master is closed here; never raise
        try:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", self._rows, self._cols, 0, 0))
            os.execve(srv.tmux, argv, env)
        except BaseException:
            os._exit(127)
    self._pid, self._master = pid, master
    self._buf, self._eof = bytearray(), False
    self.tty = os.ptsname(master)                  # == #{client_name} of this client
    deadline = time.monotonic() + timeout
    while True:
        self._drain()
        status = self._reap(0)                     # exited before being listed? (e.g. 'no server running')
        if status is not None:
            raise HarnessError("brharness: client exited (status %d) before attaching: %s" % (status, self._tail()))
        if self._listed() and self._raw():
            break
        if time.monotonic() >= deadline:
            self._hangup(); self._wait_child(timeout)
            raise HarnessError("brharness: client not listed within %.1fs: %s" % (timeout, self._tail()))
        time.sleep(POLL_INTERVAL)
    self.name = self.tty
    want = "%dx%d" % (self._cols, self._rows)
    if not wait_until(lambda: self._size() == want, timeout):
        fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", self._rows, self._cols, 0, 0))   # SIGWINCH retry
        if not wait_until(lambda: self._size() == want, timeout):
            self._hangup(); self._wait_child(timeout)
            raise HarnessError("brharness: client is %s, not %s" % (self._size(), want))
    self.attached = True
    return self

def _listed(self):                                # our tty appears in list-clients
    return self.tty in self._server.tables()
def _raw(self):                                   # the client switched the tty to raw mode (one shared termios per pty)
    try:
        lflag = termios.tcgetattr(self._master)[3]
    except (termios.error, OSError):
        return True
    return not (lflag & (termios.ICANON | termios.ECHO))
def _size(self):                                  # '<w>x<h>' of our client
    for line in self._server.run("list-clients", "-F", "#{client_name} #{client_width}x#{client_height}").stdout.splitlines():
        parts = line.split()
        if parts and parts[0] == self.tty:
            return parts[1]
    return ""

def _drain(self):                                 # non-blocking: read everything currently available; EIO/EOF → self._eof
    while self._master is not None and not self._eof:
        if not select.select([self._master], [], [], 0)[0]:
            return
        try:
            chunk = os.read(self._master, READ_CHUNK)
        except OSError:
            self._eof = True
            return
        if not chunk:
            self._eof = True
            return
        self._buf += chunk

def _reap(self, timeout):                         # waitpid status or None (ChildProcessError → None, already reaped)
    if self._pid is None:
        return None
    deadline = time.monotonic() + timeout
    while True:
        try:
            pid, status = os.waitpid(self._pid, os.WNOHANG)
        except ChildProcessError:
            return None
        if pid == self._pid:
            self.exit_status = status
            return status
        if time.monotonic() >= deadline:
            return None
        time.sleep(POLL_INTERVAL)
_wait_child = _reap                              # same loop, used with a real timeout

def _hangup(self):
    self._drain()
    if self._master is not None:
        try:
            os.close(self._master)
        except OSError:
            pass
        self._master = None

# --- send / read_until / wait_table ----------------------------------------------------------
def send(self, data):
    if not self.attached:
        raise HarnessError("brharness: send() needs an attached client")
    data = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    self._drain()
    if self._eof and self._reap(0) is not None:
        raise HarnessError("brharness: client exited (status %d); cannot send" % self.exit_status)
    try:
        written, view = 0, memoryview(data)
        while view:
            n = os.write(self._master, view)
            written, view = written + n, view[n:]
    except OSError as e:
        raise HarnessError("brharness: cannot write to the client: %s" % e) from None
    return written

def read_until(self, pattern, timeout=OBSERVE_TIMEOUT):
    if self._master is None and self._pid is None:
        raise HarnessError("brharness: read_until() needs a client")
    pattern = pattern.encode("utf-8") if isinstance(pattern, str) else bytes(pattern)
    if not pattern:
        raise HarnessError("brharness: read_until() needs a nonempty pattern")
    deadline = time.monotonic() + timeout
    while True:
        self._drain()
        i = self._buf.find(pattern)
        if i >= 0:
            end = i + len(pattern)
            out = bytes(self._buf[:end])
            del self._buf[:end]
            return out
        if self._eof or self._reap(0) is not None:   # client gone: EIO (Linux) or reaped (portable)
            self._drain()
            raise HarnessError("brharness: client exited (status %s) before %r appeared; received: %s"
                               % (self.exit_status, pattern, self._tail()))
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise HarnessError("brharness: %r not seen within %.1fs; received tail: %s" % (pattern, timeout, self._tail()))
        select.select([self._master], [], [], min(remaining, 0.1))

def wait_table(self, name, timeout=OBSERVE_TIMEOUT):
    if not self.attached:
        raise HarnessError("brharness: wait_table() needs an attached client")
    t0, last = time.monotonic(), None
    while True:
        self._drain()
        last = self._server.tables().get(self.name)   # tables() raises HarnessError if the server is gone — propagate
        if last == name:
            return time.monotonic() - t0             # elapsed seconds: the measured entry/expiry time for BR4 comparisons
        if (self._eof or self._reap(0) is not None) and last is None:
            raise HarnessError("brharness: client exited (status %s) while waiting for table %r" % (self.exit_status, name))
        if time.monotonic() - t0 >= timeout:
            raise HarnessError("brharness: client %s is in table %r, never %r within %.1fs" % (self.name, last, name, timeout))
        time.sleep(POLL_INTERVAL)

def _tail(self):                                   # last 200 received bytes for error messages
    return repr(bytes(self._buf[-200:]))
```

```python
# --- Server additions --------------------------------------------------------------------
def recorder_command(self):
    return RECORDER_COMMAND % shlex.quote(os.path.join(self._root, PANE_FILE))

def start_recorder(self, conf_lines=()):
    self.start(conf_lines, self.recorder_command())
    self.assert_pane(RECORDER_LEADER)
    if not wait_until(lambda: os.path.exists(os.path.join(self._root, PANE_FILE)), OBSERVE_TIMEOUT):
        raise HarnessError("brharness: recorder file never appeared; is the pane running %r?" % self.recorder_command())
    return self

def pane_bytes(self):
    path = os.path.join(self._root, PANE_FILE)
    if not os.path.exists(path):
        raise HarnessError("brharness: no recorder file at %s; start the server with start_recorder()" % path)
    with open(path, "rb") as f:
        return f.read()

def clear_pane_bytes(self):
    path = os.path.join(self._root, PANE_FILE)
    if not os.path.exists(path):
        raise HarnessError("brharness: no recorder file at %s; start the server with start_recorder()" % path)
    with open(path, "wb"):
        pass                                        # O_APPEND writes continue at the new end

def trace(self):
    cp = self.run("show-options", "-gv", "@trace", check=False)   # rc 1 'invalid option: @trace' while unset
    return cp.stdout.strip() if cp.returncode == 0 else ""

def tables(self):
    out = {}
    for line in self.run("list-clients", "-F", TABLES_FORMAT).stdout.splitlines():
        parts = line.split()
        if len(parts) == 2:
            out[parts[0]] = parts[1]
    return out
```

```python
# --- tests/test_client.py — required cases (names are the contract) ------------------------------------
ROOT_BOUND = "bind-key -T root x set-option -ag @trace X"

class AttachTests(TestCase):
    test_attach_lists_the_client_in_root_table_at_80x24_with_the_forced_term
        # srv.start([ROOT_BOUND], 'sleep 60'); c = PtyClient(srv); c.attach() is c; c.attached; c.name == '/dev/pts/N' (c.tty)
        # srv.tables() == {c.name: 'root'}; list-clients -F '#{client_name} #{client_width}x#{client_height} #{client_termname} #{client_utf8}'
        #   == '%s 80x24 xterm-256color 1' % c.name; display-message -p '#{session_attached}' == '1'
    test_client_process_runs_the_attach_argv_with_dash_N_and_a_clean_environment
        # /proc present → read /proc/<c.pid>/cmdline (NUL-separated) and /proc/<c.pid>/environ:
        #   argv[0] == brharness.TMUX_BIN; '-N' in argv; argv[argv.index('-S')+1] == ws.socket_path; '-u' in argv;
        #   'attach-session' in argv and argv[argv.index('-t')+1] == srv.session_id; comm == 'tmux: client'
        #   env: TERM == 'xterm-256color'; no key in brharness.FORBIDDEN_ENV; HOME == ws.home.  (no /proc → assert via list-clients only)
    test_two_clients_on_one_session_have_distinct_names
        # second PtyClient(srv).attach() → name != first; tables() == {a: 'root', b: 'root'}

class KeyObservationTests(TestCase):
    test_root_bound_key_writes_its_marker_within_the_bounded_wait   # the contract's first required test
        # srv.start([ROOT_BOUND], srv.recorder_command()); c.attach(); t0 = monotonic()
        # c.send(b'x'); ok = brharness.wait_until(lambda: srv.trace() == 'X', 5.0); elapsed = monotonic() - t0
        # ok; elapsed < 2.0; c.wait_table('root', 0.5) returns (still root); srv.pane_bytes() == b'' (bound key never reaches the pane)
    test_unbound_raw_key_reaches_pane_bytes_immediately             # the contract's second required test
        # srv.start_recorder(); c.attach(); srv.clear_pane_bytes(); t0; c.send(b'x')
        # wait_until(lambda: srv.pane_bytes() == b'x', 5.0); elapsed < 2.0; srv.trace() == ''
    test_multi_byte_and_control_keys_arrive_as_raw_bytes
        # start_recorder(); clear; send(b'\x1b[Z'); send(b'\x7f'); send(b'\x03') → wait_until(pane_bytes() == b'\x1b[Z\x7f\x03')
        #   (stty raw disables ISIG/ICANON, so C-c is a byte, not a signal; proves the recorder is raw, not just -echo)

class RecorderTests(TestCase):
    test_recorder_command_is_absolute_and_inside_the_workspace
        # srv.recorder_command() == 'stty raw -echo; cat >> ' + shlex.quote(ws.path('pane.bin')); os.path.isabs(ws.path('pane.bin'))
        # srv.pane_bytes() before start → HarnessError mentioning 'start_recorder'; srv.start_recorder(); assert_pane('sh') passes;
        # os.path.exists(ws.path('pane.bin')); pane_bytes() == b''; clear_pane_bytes() keeps it b''
    test_canonical_recorder_buffers_until_newline_so_raw_mode_is_required
        # srv.start([], 'cat >> ' + shlex.quote(ws.path('cooked.bin'))); srv.assert_pane('cat'); c.attach(); c.send(b'x')
        # wait_until(lambda: os.path.getsize(path) > 0, 0.3) is False   ← canonical mode never delivers early
        # c.send(b'\n'); wait_until(lambda: open(path,'rb').read() == b'x\n', 5.0)   ← and then delivers the line

class ObserverTests(TestCase):
    test_trace_is_empty_when_unset_and_appends_markers
        # srv.start([], 'sleep 60'); trace() == ''; run('set-option','-ag','@trace','A') → 'A'; again 'B' → 'AB'
    test_tables_is_empty_without_clients_and_maps_names_to_tables
        # srv.start([], 'sleep 60'); tables() == {}; c.attach() → tables() == {c.name: 'root'}
    test_wait_table_observes_a_table_change_and_times_out
        # c.attach(); srv.run('switch-client', '-t', c.name, '-T', 'prefix'); t = c.wait_table('prefix', 0.5); 0 <= t < 0.5
        # assertRaises(HarnessError, c.wait_table, 'root', 0.2) with 'prefix' in str(cm.exception)
        # c.send(b'z') (unbound) → c.wait_table('root', 5.0) returns; srv.trace() == '' (the unbound key changed nothing)
    test_prefix_and_unbound_key_move_the_client_between_tables
        # c.send(ctrl('b')); c.wait_table('prefix', 5.0); c.send(b'z'); c.wait_table('root', 5.0)

class ReadTests(TestCase):
    test_read_until_returns_bytes_through_the_match_and_times_out
        # srv.run('display-message', '-t', srv.session_id, 'PING-42'); data = c.read_until(b'PING-42', 5.0); data.endswith(b'PING-42')
        # srv.run('display-message', '-t', srv.session_id, 'PING-43'); c.read_until('PING-43', 5.0)  (str pattern)
        # t0; assertRaises(HarnessError, c.read_until, b'NOPE-99', 0.3); elapsed >= 0.3; 'NOPE-99' in str(cm.exception)
    test_read_until_raises_promptly_when_the_client_exits
        # c.attach(); srv.run('kill-session', '-t', srv.session_id); t0; assertRaises(HarnessError, c.read_until, b'never', 5.0)
        # elapsed < 2.0; 'exited' in str(cm.exception); c.exit_status == 0; c.close() is a no-op (srv.stop() in cleanup handles the dead server)

class DetachTests(TestCase):
    test_detach_removes_the_client_reaps_it_and_keeps_the_session
        # c.attach(); pid = c.pid; c.detach(); srv.tables() == {}; assertRaises(ChildProcessError, os.waitpid, pid, os.WNOHANG)
        # c.exit_status == 0; not c.attached; c.name is None; srv.alive(); display-message -p '#{session_attached}' == '0'
        # assertRaises(HarnessError, c.send, b'x'); PtyClient(srv).attach() works again (reattach)
    test_close_without_detach_hangs_up_the_client_and_keeps_the_server
        # c.attach(); pid = c.pid; c.close(); assertRaises(ChildProcessError, os.waitpid, pid, os.WNOHANG); c.exit_status is not None
        # srv.tables() == {}; srv.alive(); c.close() again → no error

class RefusalTests(TestCase):
    test_attach_fails_closed_and_reports_the_clients_error_when_no_server_runs
        # srv.start([], 'sleep 60'); srv.stop(); c = PtyClient(srv); assertRaises(HarnessError, c.attach)
        # 'no server running' in str(cm.exception); not c.attached; c.name is None; assertRaises(ChildProcessError, os.waitpid, c.pid, os.WNOHANG)
        # (reaped); brharness.pid_alive(old_pid) is False; brharness.server_pids(ws.socket_path) == []; c.close() is a no-op
    test_send_wait_table_and_double_attach_are_refused
        # c = PtyClient(srv) (not attached): assertRaises(HarnessError, c.send, b'x'); assertRaises(HarnessError, c.wait_table, 'root')
        # srv.start([], 'sleep 60'); c.attach(); assertRaises(HarnessError, c.attach) mentioning 'already'; c.detach()
    test_attach_refuses_an_unstarted_server_without_forking
        # srv not started; patch('brharness.pty.fork') as f; assertRaises(HarnessError, PtyClient(srv).attach); f.assert_not_called()
```

### Integration Points

```yaml
TEST_RUNNER:      # the one command, from the repository root (harness_design; S1's gate)
  - command: "python3 -B -m unittest discover -s tests -p 'test_*.py' -v"
  - orchestrator gate: no .prd/checks.json exists → this command IS the required gate; exit 0, no skips
LATER_SUBTASKS:   # consumers of this API — do NOT implement here
  - P1.M1.T2 (control pair, test_control.py): bind members with bind-key -r -T alpha a set-option -ag @trace A; dispatcher
    bind-key -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client (argv '\;' — pass as one argv element
    through run()); observe with c.wait_table('alpha'), srv.trace(), srv.pane_bytes(); expiry = c.wait_table('root')
    after repeat-time (poll, never a guessed sleep); the return value of wait_table is the measured elapsed time
  - S4 (fixtures/loaders): every fixture server starts with start_recorder(); two servers = two Workspaces
  - P1.M4.T1.S1 (two clients): two PtyClient objects on one session, each with its own name/tty
  - P1.M4.T2.S3 (hot-path trace): the client's comm is 'tmux: client', the server's 'tmux: server' — count plugin execs,
    not tmux processes
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat      # must be the repo root
python3 -B -c "import ast,sys; [ast.parse(open(f).read(), f) for f in sys.argv[1:]]" tests/brharness.py tests/test_client.py   # no output = OK; no __pycache__ created
python3 -B -c "import sys; sys.path.insert(0,'tests'); import brharness as b; print(b.CLIENT_TERM, b.RECORDER_COMMAND, b.ctrl('b'), b.OBSERVE_TIMEOUT, b.ctrl('b') == b'\x02')"
# Expected: "xterm-256color stty raw -echo; cat >> %s b'\x02' 5.0 True". Do NOT use python3 -m py_compile (writes __pycache__).
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_client.py' -v     # every test ... ok; "OK"; exit 0; no "skipped" (≈ 5–8 s: ~16 servers, attach/detach ~15 ms each)
python3 -B -m unittest discover -s tests -p 'test_*.py' -v           # S1 + S2 + S3 → OK
```

### Level 3: Integration Testing (no leaked servers or clients, fail-not-skip)

```bash
count() { python3 -c "import glob; print(sum(1 for p in glob.glob('/proc/[0-9]*/cmdline') if b'brharness-' in open(p,'rb').read()))"; }
before=$(count); python3 -B -m unittest discover -s tests -p 'test_*.py' >/dev/null 2>&1; rc=$?; after=$(count); echo "rc=$rc before=$before after=$after"
# Expected: rc=0 and before == after (normally 0 == 0): every brharness server AND client exited, every socket unlinked, every child reaped
BRHARNESS_TMUX=/nonexistent/tmux python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E "FAILED|RuntimeError" | head -2   # FAILED (errors=N), never "skipped"
ls -d /tmp/brharness-* 2>/dev/null | head -1     # Expected: no output (Workspace roots removed by close())
python3 -B -m unittest discover -s tests -p 'test_client.py' -v 2>&1 | grep -E "test_root_bound_key|test_unbound_raw_key"   # both lines "... ok"
```

### Level 4: Hygiene

```bash
git status --porcelain                                              # Expected: " M tests/brharness.py", "?? tests/test_client.py" (+ S1/S2 files if still untracked)
find . -name 'pane*.bin' -not -path './.git/*'                      # Expected: nothing (a stray recorder file is a defect)
find tests -name __pycache__ -o -name __init__.py | wc -l           # Expected: 0
grep -n "time.sleep\|\.sleep(" tests/brharness.py                   # Expected: only inside wait_until and the PtyClient deadline loops; no unconditional sleep
grep -c "skipTest\|skipIf\|skipUnless\|expectedFailure" tests/test_client.py   # Expected: 0
grep -n "kill-server\|SIGKILL\|pkill\|pgrep\|shell=True\|threading" tests/brharness.py tests/test_client.py   # Expected: only S1's run() refusal string; nothing added
grep -n "\\\\t" tests/brharness.py | grep -v IDENTITY_FORMAT        # Expected: no TAB in any format added by this item
```

## Final Validation Checklist

### Technical Validation
- [ ] Level 1 syntax/import check passes with no `__pycache__`
- [ ] Level 2: `test_client.py` OK; full discover command OK, exit 0, zero skips
- [ ] Level 3: `brharness-` process count identical before/after (clients included); missing tmux still fails the suite
- [ ] Level 4: only `tests/brharness.py` modified and `tests/test_client.py` added; S1/S2 code untouched except additions; no stray recorder file

### Feature Validation
- [ ] After `attach()`: client listed in `root`, `80x24`, `xterm-256color`, utf8 `1`; argv has `-N`, `-S <owned socket>`, `-u`, `attach-session`, `-t <session_id>`; env has no `TMUX*`
- [ ] Root-bound key → `trace() == 'X'` within the bound (typically 2 ms), nothing in `pane_bytes()`; unbound raw `x` → `pane_bytes() == b'x'` within the bound (typically 10 ms)
- [ ] Canonical-mode control buffers until newline (documented why `stty raw -echo` is mandatory)
- [ ] `trace()` `''` when unset; `tables()` `{}` without clients and `{name: table}` otherwise; `wait_table` returns elapsed seconds and raises on timeout/exit
- [ ] `read_until` returns bytes through the match, keeps the rest, accepts `str`, raises on timeout and on client exit
- [ ] `detach()`: client reaped with status 0, `tables() == {}`, session and server alive; `close()` without detach hangs up and reaps
- [ ] `attach()` on a stopped server: `HarnessError` quoting `no server running`, child reaped, no server started
- [ ] Refusals before attach (`send`, `wait_table`, double `attach`, unstarted server with zero `pty.fork` calls)

### Code Quality Validation
- [ ] Public names exactly: `CLIENT_TERM`, `OBSERVE_TIMEOUT`, `PANE_FILE`, `RECORDER_COMMAND`, `RECORDER_LEADER`, `TABLES_FORMAT`, `READ_CHUNK`, `ctrl`, `Server.recorder_command/start_recorder/pane_bytes/clear_pane_bytes/trace/tables`, `PtyClient(server, *, term, rows, cols)` with `attach/send/read_until/wait_table/detach/close` and attributes `name/tty/pid/exit_status/attached`
- [ ] stdlib only; Python 3.8+ syntax; messages prefixed `brharness: `; no thread, no unconditional sleep, no `kill-server`, no signal except `SIGTERM` on our own forked child
- [ ] No S4/P1.M2 functionality (no fixtures, loaders, adapters); `test_isolation.py`/`test_server.py` unchanged

### Documentation & Deployment
- [ ] No README/PRD/SPEC/CHANGELOG changes (test infrastructure only)
- [ ] Module docstring of `brharness.py` gains one line documenting `PtyClient` and the recorder; nothing user-facing

---

## Anti-Patterns to Avoid

- ❌ `attach-session` without `-N` (can start a server from the conf), or without setting the pty size (0x0 client resizes the session)
- ❌ Anything after `pty.fork()` in the child that can raise, or touching the master fd in the child
- ❌ Fixed `time.sleep(0.5)` to "wait for attach/detach/expiry" — only deadline loops with `POLL_INTERVAL`
- ❌ Detaching with prefix + `d` (hardcodes the prefix, BR5) — use `detach-client -t <client_name>`
- ❌ A recorder pane without `stty raw -echo`, a relative recorder path, or `>` instead of `>>` (truncation would create a hole instead of resetting)
- ❌ Trusting `assert_pane('sh')` as recorder readiness (the wrapper leads the pane from the start) — wait for the file to exist
- ❌ TAB characters in tmux formats (rewritten to `_` under `LANG=C`), `check=True` for `show-options -gv @trace`
- ❌ Letting `OSError(EIO)` escape from `read()`, leaving a forked client unreaped, or signalling anything other than our own child pid
- ❌ A reader thread (unnecessary: ≤ 836 B attach frame, drained before every write and in every poll iteration), `skip*`/`expectedFailure`, editing S1/S2 code, adding `tests/__init__.py`

**Confidence Score**: 9/10 — every tmux/PTY behaviour the design depends on was verified on this host (tmux 3.8a, Python 3.14): attach timing, sizes, exit statuses, EIO semantics, recorder readiness, `LANG=C` tab rewriting and the `-N` protection. The API sits on the landed S1 code and the S2 contract. Residual risk: S2 landing with the tab-based identity format failing under `LANG=C` (documented with its one-line remedy) and S2 attribute names differing from its PRP.
