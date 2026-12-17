---
name: "PRP P1.M1.T1.S1 — Workspace and fail-closed transport (tests/brharness.py + tests/test_isolation.py)"
description: |
  Test infrastructure only. Stdlib-only Python module `tests/brharness.py` exporting `Workspace`,
  `Server.run` and `HarnessError`, proven by `tests/test_isolation.py` written FIRST (red → green).
  Safety goal: no tmux subprocess is ever spawned unless the owned private socket exists and is a socket.
---

## Goal

**Feature Goal**: Every later test subtask (S2 server lifecycle, S3 PTY client, S4 fixtures/loaders, P1.M2–M4 suites) builds on one shared module `tests/brharness.py` that (a) gives each test a private temporary workspace with a from-scratch environment whitelist, and (b) provides a transport `Server.run(*args)` that is **fail-closed**: it raises `HarnessError` before any subprocess when the socket is missing, is not a socket, or is not the owned path, and otherwise runs `[tmux, '-N', '-S', socket, *args]` as an argv list with the workspace environment.

**Deliverable**: `tests/brharness.py` (exports `HarnessError`, `Workspace`, `Server.run`, `TMUX_BIN`, `REPO_ROOT`) and `tests/test_isolation.py` (unittest, stdlib only). No product code, no docs, no config changes.

**Success Definition**: From the repository root, `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` prints `OK` with zero failures/errors/skips; with tmux undiscoverable the same command prints `FAILED (errors=1)` (RuntimeError at import, never a skip); the suite never creates a tmux server process; `git status --porcelain` shows only the two new files.

## User Persona

**Target User**: The implementing agents of the sibling subtasks (S2–S4, P1.M2–M4) — they import `brharness` and must not be able to misuse it against the user's live tmux server.

**Use Case**: `with Workspace() as ws: srv = Server(ws.socket_path, env=ws.env, root=ws.root); srv.run('display-message', '-p', '#{pid}')`

**Pain Points Addressed**: The agent harness itself runs *inside* the user's live tmux server (`TMUX=/tmp/tmux-1000/default,…`). A probe with the real `HOME` once auto-attached a nested client into the live server (system_context §6.1). The transport must make that impossible by construction.

## Why

- SPEC checklist item 1 ("Write `tests/test_isolation.py` first. Stub the transport, prove that a missing or foreign socket is rejected before spawning tmux") is the first deliverable of the whole v1 backlog; every other test depends on it.
- PRD §6.3 / SPEC safety invariant: "Fail before spawn on missing/foreign socket … never issue an untargeted shutdown". This item implements that invariant once, centrally.
- "Missing tmux/PTY capability must be a clear failure for the full suite, not a green run with all integration tests skipped" (SPEC checklist item 3) → `RuntimeError` at import.

## What

1. `Workspace()`: `tempfile.mkdtemp()` root; private `HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_RUNTIME_DIR` (0700); `env` whitelist built from scratch — exactly `PATH=/usr/bin:/bin`, `LANG=C`, `TERM` (outer `TERM` if non-empty else `screen`), `SHELL=/bin/sh`, plus the four private dirs. `TMUX`, `TMUX_PANE`, `TMUX_TMPDIR` are never present (even with empty values). `socket_path = <root>/s.sock`. Context manager + idempotent `close()` that `rmtree`s the root.
2. `Server(socket, tmux_bin=None, *, env, root)`: constructor refuses a relative socket, a socket outside `root`, and an `env` containing any `TMUX*` variable (`HarnessError`, no filesystem access needed — the socket may not exist yet).
3. `Server.run(*args, check=True)`: refuses (HarnessError, **zero subprocesses**) — empty `args`; `args[0] == 'kill-server'`; socket not absolute / not under `root`; socket path missing; path not a socket (`stat.S_ISSOCK`). Otherwise spawns exactly `[tmux_bin, '-N', '-S', socket, *args]` via `subprocess.run(..., shell=False, env=env, cwd=root, capture_output=True, encoding='utf-8', errors='replace', check=False)`; with `check=True` a nonzero exit becomes `HarnessError` carrying stderr; returns `subprocess.CompletedProcess`.
4. `_spawn(argv)` is the only call site of `subprocess.run` — the "stubbed transport" seam.
5. `TMUX_BIN = os.environ.get('BRHARNESS_TMUX') or shutil.which('tmux')` resolved at import; absent / not executable → `RuntimeError` (suite fails, never skips). `BRHARNESS_TMUX` is the hook the version-matrix subtask (P1.M5.T2) will use.
6. Tests prove zero spawns by monkeypatching `brharness.subprocess.run` **and** by stubbing `Server._spawn`, plus a fake `tmux` shim on disk that would write a marker file if executed.

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` → `OK`, no `skipped`, exit 0 (run from repo root).
- [ ] `BRHARNESS_TMUX=/nonexistent/tmux python3 -B -m unittest discover -s tests -p 'test_*.py' -v` → exit 1, `FAILED (errors=1)`, traceback shows `RuntimeError` (verified behavior: unittest reports an import-time exception as `_FailedTest … ERROR`).
- [ ] For every refusal case, a mocked `subprocess.run` has `assert_not_called()`; a PATH-shim `tmux` that writes a marker never leaves the marker.
- [ ] Spawned argv is a list whose first four elements are exactly `[tmux_bin, '-N', '-S', socket]`; an argument containing spaces stays one element; `env` passed to the child is byte-identical to `ws.env`; `shell` is never truthy.
- [ ] No `__pycache__` in `tests/`; no `tests/__init__.py`; no change to `.gitignore`, `PRD.md`, `SPEC.md`, `README.md`.

## All Needed Context

### Context Completeness Check

A reader who knows nothing about this repo needs: the runner command, the import convention, the safety rules (above, from SPEC), the exact API contract (Blueprint), and the facts in Gotchas. Nothing else exists in the codebase yet — there are no patterns to copy, which is why this PRP specifies the API precisely.

### Documentation & References

```yaml
- url: https://docs.python.org/3/library/subprocess.html#subprocess.run
  why: the single spawn primitive; env= REPLACES the environment (never pass env=None), shell=False default, capture_output/encoding/errors, check=False (we wrap errors ourselves)
  critical: pass argv as a list and never a string; never shell=True; text decoding pinned with encoding='utf-8', errors='replace'
- url: https://docs.python.org/3/library/tempfile.html#tempfile.mkdtemp
  why: creates the workspace root with mode 0700
  critical: honors outer TMPDIR — fine (dir is private); never reuse os.environ for the child env
- url: https://docs.python.org/3/library/stat.html#stat.S_ISSOCK
  why: the "is a socket" check on os.stat(path).st_mode
- url: https://docs.python.org/3/library/shutil.html#shutil.which
  why: tmux discovery at import; returns None when absent
- url: https://docs.python.org/3/library/os.path.html#os.path.commonpath
  why: ownership-by-location check (socket inside root)
- url: https://docs.python.org/3/library/unittest.html#test-discovery
  why: discover -s tests inserts tests/ at sys.path[0] → import brharness (flat), no package
- url: https://docs.python.org/3/library/unittest.mock.html#unittest.mock.patch
  why: patch('brharness.subprocess.run'), patch.object(Server, '_spawn'), patch.dict(os.environ, {...}, clear=True)
- url: https://docs.python.org/3/library/importlib.html#importlib.reload
  why: the "RuntimeError at import" test reloads brharness with shutil.which patched to None, then reloads it back in finally
- url: https://man7.org/linux/man-pages/man1/tmux.1.html
  why: client flags -N ("Do not start the server even if the command would normally do so") and -S socket
  critical: `tmux -N -S <missing>` exits "error connecting …" and spawns nothing; `tmux -N -S <live>` with NO command is an ATTACH request → run() must reject empty args

- file: SPEC.md
  why: "Standalone implementation checklist" item 1 and the "Test and release plan" safety invariant — the normative source for this item
  pattern: "Every subsequent call, including subprocesses and cleanup, must require the owned socket and -N. Fail before spawn on missing/foreign socket."
  gotcha: "Never issue a server command to discover the user's current configuration" — nothing here may touch the default socket
- file: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: §Safety invariant items 1 and 3 are this item's contract verbatim; items 2, 4, 5 belong to S2/S3 — do NOT implement them here
  gotcha: "One command from the repo root: python3 -B -m unittest discover -s tests -p 'test_*.py' -v"; "Missing tmux … is a failure, never a skip"
- file: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §5 last bullet (the -N fact the transport relies on), §6 hazards 1–3 (nested attach via dotfiles; never kill-server; pgrep self-match)
- file: plan/001_fdc5bc2c748f/P1M1T1S1/research/harness-transport-findings.md
  why: verification table for every command in the Validation Loop (run on this host, Python 3.14.10, tmux 3.8a)
```

### Current Codebase tree

```bash
# repository root — design-stage docs only, no code, no tests, no framework
.
├── PRD.md  SPEC.md  README.md      # human-owned, read-only
├── .gitignore                        # do not touch
└── plan/001_fdc5bc2c748f/            # orchestrator workspace (not product)
    ├── architecture/{harness_design,system_context,spec_gaps,external_deps}.md
    └── P1M1T1S1/{PRP.md, research/}
```

### Desired Codebase tree

```bash
tests/
├── brharness.py        # ADD: HarnessError, TMUX_BIN, REPO_ROOT, Workspace, Server (run/_spawn) — shared by every later subtask
└── test_isolation.py   # ADD: unittest cases proving the whitelist and the fail-closed transport
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: the test process runs INSIDE the user's live tmux (TMUX, TMUX_PANE set). Never copy os.environ into a child env.
# CRITICAL: `tmux -N -S <sock>` with no command = attach. Server.run() with no args must raise HarnessError.
# CRITICAL: unittest turns ONLY unittest.SkipTest at import into a skip; RuntimeError becomes _FailedTest/ERROR. So: raise RuntimeError, never SkipTest, never use skip* decorators.
# GOTCHA: `discover -s tests` inserts tests/ (not the repo root) into sys.path → `import brharness`; do not add tests/__init__.py; run the command from the repo root.
# GOTCHA: `-B` suppresses __pycache__; `python3 -m py_compile` would still write one — use ast.parse for syntax checks.
# GOTCHA: pgrep -x tmux sees nothing (tmux retitles to "tmux: server (<socket>)"); count with pgrep -fc '^tmux: serve[r]'.
# GOTCHA: os.stat raises FileNotFoundError for a dangling path; catch OSError broadly, refuse narrowly.
# GOTCHA: LANG=C makes tmux default utf8 OFF; later Unicode tests (P1.M4.T1.S2) set `set -g utf8 on` in their fixture conf or pass Workspace(LANG=...). Not this item's problem — but Workspace must allow overriding PATH/LANG/TERM/SHELL.
# GOTCHA: TERM must be present for the PTY attach in S3; default 'screen' when the outer env lacks it.
```

## Implementation Blueprint

### Data models and structure

```python
# tests/brharness.py — stdlib only (os, shutil, stat, subprocess, tempfile, pathlib). Python 3.8+ syntax (no match, no X|Y at runtime).
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent      # absolute, symlink-resolved; S4 product loaders use it

ENV_WHITELIST = ("PATH", "LANG", "TERM", "SHELL", "HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR")
OVERRIDABLE   = ("PATH", "LANG", "TERM", "SHELL")             # HOME/XDG_* are fixed by the workspace
FORBIDDEN_ENV = ("TMUX", "TMUX_PANE", "TMUX_TMPDIR")          # must never appear in a child env, even empty

class HarnessError(Exception):
    """Safety refusal: brharness will not do what was asked. Messages start with 'brharness: '."""

def _find_tmux() -> str:
    explicit = os.environ.get("BRHARNESS_TMUX")
    found = explicit or shutil.which("tmux")
    if not found or not os.access(found, os.X_OK) or not os.path.isfile(found):
        raise RuntimeError("brharness: tmux binary not found; the suite fails (never skips). Set BRHARNESS_TMUX or PATH.")
    return os.path.abspath(found)

TMUX_BIN = _find_tmux()   # evaluated at import → unittest reports RuntimeError as a module ERROR

class Workspace:
    # __init__(**overrides): overrides only for OVERRIDABLE keys, non-empty str, else HarnessError
    root: str            # abspath(tempfile.mkdtemp(prefix='brharness-'))   (0700)
    home, xdg_config_home, xdg_data_home, xdg_runtime_dir: str   # subdirs; runtime dir chmod 0700
    env: dict            # property → fresh copy; exactly ENV_WHITELIST keys
    socket_path: str     # os.path.join(root, 's.sock')
    def path(self, *parts) -> str        # join under root
    def close(self) -> None              # shutil.rmtree(root, ignore_errors=False); idempotent
    __enter__ → self ; __exit__ → close()

class Server:
    # __init__(self, socket, tmux_bin=None, *, env, root)
    socket: str          # must be non-empty, absolute (abspath), and os.path.commonpath([root, socket]) == root → else HarnessError
    tmux: str            # tmux_bin or TMUX_BIN; non-empty str
    _env: dict           # dict(env); any FORBIDDEN_ENV key → HarnessError; missing 'PATH' → HarnessError
    _root: str           # abspath(root)
    def run(self, *args, check=True) -> subprocess.CompletedProcess
    def _spawn(self, argv) -> subprocess.CompletedProcess   # ONLY subprocess.run call site
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: CREATE tests/test_isolation.py FIRST (red)
  - IMPLEMENT: the test classes listed under "Implementation Patterns" (WorkspaceEnvTests, ServerRejectsBeforeSpawnTests, ServerTransportTests, FailNotSkipTests)
  - STYLE: unittest.TestCase only; no third-party imports; each test creates its own Workspace with self.addCleanup(ws.close)
  - NAMING: test_{subject}_{expected}; module docstring cites SPEC checklist item 1
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' -v → must ERROR with ModuleNotFoundError: brharness (that is the correct failing state; record it)

Task 2: CREATE tests/brharness.py (green)
  - IMPLEMENT: the blueprint above, in this order: HarnessError → ENV constants → _find_tmux/TMUX_BIN → REPO_ROOT → Workspace → Server.run → Server._spawn
  - PATTERN: every refusal path raises HarnessError BEFORE reaching _spawn; run() validates location first (no filesystem), then existence/type (os.stat), then spawns
  - NAMING: exactly as in the blueprint — S2 will add Server.start()/identity/teardown on top of this class; do not add anything for S2/S3/S4 now
  - RUN: the discover command → OK

Task 3: VERIFY fail-not-skip end to end
  - RUN: BRHARNESS_TMUX=/nonexistent/tmux python3 -B -m unittest discover -s tests -p 'test_*.py' -v → exit 1, FAILED (errors=1), RuntimeError in the traceback
  - RUN: PATH=/nonexistent /usr/bin/python3 -B -m unittest discover -s tests -p 'test_*.py' -v → same result

Task 4: HYGIENE
  - RUN: git status --porcelain → only `?? tests/brharness.py` and `?? tests/test_isolation.py`
  - RUN: find tests -name __pycache__ -o -name __init__.py → empty; ls *.tmux → none (repo root must stay free of *.tmux until P1.M3)
```

### Implementation Patterns & Key Details

```python
# Server.run — the whole contract (keep in this order; nothing may spawn before step 6)
def run(self, *args, check=True):
    if not args:
        raise HarnessError("brharness: run() needs a tmux command (tmux -N -S <sock> with none is an attach)")
    if args[0] == "kill-server":
        raise HarnessError("brharness: kill-server is forbidden; teardown is kill-session on the owned socket")
    if any(not isinstance(a, str) for a in args):
        raise TypeError("brharness: tmux arguments must be str")
    sock = self.socket
    if not os.path.isabs(sock) or os.path.commonpath([self._root, sock]) != self._root:
        raise HarnessError(f"brharness: socket {sock!r} is not the owned path under {self._root!r}")
    try:
        st = os.stat(sock)
    except OSError as e:                                   # FileNotFoundError and friends
        raise HarnessError(f"brharness: socket {sock!r} is missing ({e.strerror})") from None
    if not stat.S_ISSOCK(st.st_mode):
        raise HarnessError(f"brharness: {sock!r} exists but is not a socket")
    cp = self._spawn([self.tmux, "-N", "-S", sock, *args])
    if check and cp.returncode != 0:
        raise HarnessError(f"brharness: tmux exited {cp.returncode}: {(cp.stderr or '').strip()}")
    return cp

def _spawn(self, argv):
    # PATTERN: argv list, never a string; env REPLACES the environment; cwd pinned to the workspace root
    return subprocess.run(argv, shell=False, cwd=self._root, env=self._env, capture_output=True,
                          encoding="utf-8", errors="replace", check=False)

# Workspace.__init__ — whitelist built from scratch (never from os.environ except TERM)
env = {"PATH": "/usr/bin:/bin", "LANG": "C", "TERM": os.environ.get("TERM") or "screen", "SHELL": "/bin/sh",
       "HOME": home, "XDG_CONFIG_HOME": xdg_config_home, "XDG_DATA_HOME": xdg_data_home, "XDG_RUNTIME_DIR": xdg_runtime_dir}
for key, value in overrides.items():
    if key not in OVERRIDABLE or not isinstance(value, str) or not value:
        raise HarnessError(f"brharness: {key!r} is not an overridable workspace variable")
    env[key] = value
```

```python
# tests/test_isolation.py — required cases (names are the contract; add assertions, not fewer cases)
class WorkspaceEnvTests(TestCase):
    test_env_is_exactly_the_whitelist_with_fixed_values   # set(ws.env) == set(ENV_WHITELIST); PATH, LANG, SHELL, HOME==ws.home, XDG_* == dirs
    test_inherited_tmux_and_shell_startup_variables_never_leak  # patch.dict(os.environ, {"TMUX": "/tmp/tmux-1000/default,1,0", "TMUX_PANE": "%0", "TMUX_TMPDIR": "/tmp/tmux-1000", "HOME": "/real", "ENV": "/x", "BASH_ENV": "/y", "LC_ALL": "C.UTF-8", "USER": "me"}); none of them in ws.env
    test_missing_term_defaults_to_screen                    # patch.dict(os.environ, clear=True)
    test_private_directories_exist_under_root_with_private_modes  # all four dirs under root, runtime dir mode 0700, root != real HOME
    test_socket_path_is_absolute_under_root_and_initially_absent
    test_overrides_only_for_tunable_keys                    # Workspace(LANG="C.UTF-8") ok; Workspace(HOME="/") / Workspace(TMUX="x") / Workspace(PATH="") → HarnessError
    test_env_is_a_fresh_copy_each_access                     # ws.env["X"]="1" does not persist
    test_close_removes_root_even_when_body_raises            # with self.assertRaises(RuntimeError): with Workspace() as ws: raise RuntimeError; root gone; close() idempotent

class ServerRejectsBeforeSpawnTests(TestCase):   # setUp: ws + addCleanup(ws.close); helper make_server(**kw)
    test_relative_socket_rejected_at_construction            # Server("s.sock", env=ws.env, root=ws.root) → HarnessError
    test_socket_outside_root_rejected_at_construction        # socket under a second mkdtemp dir → HarnessError
    test_env_containing_tmux_variable_rejected               # {**ws.env, "TMUX": ""} → HarnessError (empty value counts)
    test_missing_socket_rejected_without_spawn               # patch brharness.subprocess.run as m; run("display-message","-p","#{pid}") → HarnessError; m.assert_not_called(); also patch.object(Server,"_spawn")
    test_regular_file_instead_of_socket_rejected_without_spawn  # write a file at ws.socket_path first
    test_empty_command_rejected_without_spawn                # srv.run() after binding a real AF_UNIX socket at socket_path (bind only, no listen) → HarnessError
    test_kill_server_rejected_without_spawn

class ServerTransportTests(TestCase):
    test_argv_is_a_list_with_N_S_first_and_workspace_env     # m = patch(brharness.subprocess.run) returning CompletedProcess(args, 0, "", ""); srv.run("display-message", "-p", "#{pid}"); (argv,) == ([TMUX_BIN,"-N","-S",sock,"display-message","-p","#{pid}"],); kwargs env==ws.env, shell False, cwd==ws.root, capture_output True, check False
    test_argument_with_spaces_stays_one_argv_element         # run("run-shell", "echo 'a b'  c")
    test_custom_tmux_bin_is_used                             # tmux_bin="/opt/other tmux/tmux" → first element verbatim
    test_nonzero_exit_is_wrapped_in_harness_error_with_stderr  # CompletedProcess rc=1 stderr="error connecting to /x" → HarnessError, message contains stderr
    test_check_false_returns_the_completed_process
    test_fake_tmux_shim_is_never_executed_on_rejection       # shim dir with executable "tmux" script `#!/bin/sh` + `: > <root>/spawned`; tmux_bin=shim; missing socket → HarnessError and marker absent; positive control: after binding a socket at socket_path, run("x") → marker exists (returns CompletedProcess)
    test_stale_socket_file_yields_harness_error_from_real_tmux  # socket.socket(AF_UNIX).bind(ws.socket_path) without listen; real TMUX_BIN; run("display-message","-p","#{pid}") → HarnessError mentioning the path or "connecting"; st_ino unchanged

class FailNotSkipTests(TestCase):
    test_discovered_tmux_binary_is_absolute_and_executable    # os.path.isabs(TMUX_BIN) and os.access(TMUX_BIN, X_OK)
    test_repo_root_points_at_the_checkout                      # (REPO_ROOT / "SPEC.md").is_file() and (REPO_ROOT / "PRD.md").is_file()
    test_missing_tmux_binary_is_a_runtime_error_at_import     # importlib.reload with shutil.which→None and BRHARNESS_TMUX removed → assertRaises(RuntimeError); finally: importlib.reload(brharness)
    test_no_skip_directives_in_harness_or_test_module         # read both source files; assertNotIn for "skipTest", "skipIf", "skipUnless", "expectedFailure", "SkipTest"
```

### Integration Points

```yaml
TEST_RUNNER:      # the one command, from the repository root (SPEC checklist item 3)
  - command: "python3 -B -m unittest discover -s tests -p 'test_*.py' -v"
  - orchestrator gate: no .prd/checks.json exists → this command IS the required gate; it must exit 0 with no skips
ENV_HOOK:         # optional, for the version matrix later (P1.M5.T2); not user-facing
  - BRHARNESS_TMUX: absolute path to a tmux binary; default shutil.which('tmux')
LATER_SUBTASKS:   # do NOT implement here; listed so the API is not blocked
  - S2 adds Server.start()/identity/teardown; S3 adds PtyClient/observers; S4 adds fixture writers/loaders (use REPO_ROOT)
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat      # must be the repo root
python3 -B -c "import ast,sys; [ast.parse(open(f).read(), f) for f in sys.argv[1:]]" tests/brharness.py tests/test_isolation.py   # no output = OK; no __pycache__ created
python3 -B -c "import sys; sys.path.insert(0,'tests'); import brharness; print(brharness.TMUX_BIN, brharness.REPO_ROOT)"            # prints /usr/bin/tmux and the repo path
# Expected: zero output errors. Do NOT use python3 -m py_compile (writes __pycache__).
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py' -v        # Expected: every test ... ok; "OK"; exit 0; the summary line has no "skipped"
python3 -B -m unittest discover -s tests -p 'test_isolation.py' -v | tail -n 3
```

### Level 3: Integration Testing (fail-not-skip, zero servers)

```bash
BRHARNESS_TMUX=/nonexistent/tmux python3 -B -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | grep -E "ERROR|FAILED|RuntimeError"; echo "exit=${PIPESTATUS[0]}"
# Expected: "ERROR: test_isolation (unittest.loader._FailedTest.test_isolation)", "RuntimeError: brharness: tmux binary not found", "FAILED (errors=1)", exit=1  — never "skipped"
PATH=/nonexistent /usr/bin/python3 -B -m unittest discover -s tests -p 'test_*.py' -v >/dev/null 2>&1; echo "exit=$?"   # Expected: exit=1
before=$(pgrep -fc '^tmux: serve[r]'); python3 -B -m unittest discover -s tests -p 'test_*.py' >/dev/null 2>&1; after=$(pgrep -fc '^tmux: serve[r]'); echo "$before $after"   # Expected: identical counts (no server spawned)
```

### Level 4: Hygiene

```bash
git status --porcelain                      # Expected: exactly "?? tests/brharness.py" and "?? tests/test_isolation.py"
find tests -name __pycache__ -o -name __init__.py | wc -l   # Expected: 0
ls *.tmux 2>/dev/null | wc -l               # Expected: 0 (repo root stays free of *.tmux until P1.M3)
grep -n "shell=True\|os.environ\b" tests/brharness.py | grep -v "os.environ.get(\"TERM\")\|os.environ.get(\"BRHARNESS_TMUX\")"   # Expected: no output (env never copied, shell never used)
```

## Final Validation Checklist

### Technical Validation
- [ ] Level 1 syntax check passes with no `__pycache__`
- [ ] Level 2: `OK`, exit 0, zero skips
- [ ] Level 3: missing-tmux runs FAIL (exit 1, `RuntimeError`), tmux server count unchanged
- [ ] Level 4: only the two new files; no `__init__.py`; no `*.tmux` at root

### Feature Validation
- [ ] Every refusal case in "What" item 3 has a test with `subprocess.run` mocked and `assert_not_called()`
- [ ] Fake-tmux shim marker absent on rejection and present in the positive control
- [ ] Spawn argv/argv-spaces/env/custom-bin/wrap-error tests pass
- [ ] `TMUX_BIN` resolution raises `RuntimeError` at import when tmux is absent (reload test + Level 3 run)

### Code Quality Validation
- [ ] Public names exactly: `HarnessError`, `TMUX_BIN`, `REPO_ROOT`, `ENV_WHITELIST`, `OVERRIDABLE`, `FORBIDDEN_ENV`, `Workspace`, `Server` (`run`, `_spawn`)
- [ ] stdlib only; Python 3.8+ syntax; messages prefixed `brharness: `
- [ ] No S2/S3/S4 functionality added (no start/teardown/PTY/fixtures)

### Documentation & Deployment
- [ ] No README/PRD/SPEC/CHANGELOG changes (test infrastructure only)
- [ ] `BRHARNESS_TMUX` documented in the module docstring only

---

## Anti-Patterns to Avoid

- ❌ `subprocess.run("tmux -N -S …", shell=True)` or any string command — argv list only
- ❌ `env=os.environ | {...}`, `env=os.environ.copy()`, or `env=None` — the whitelist is built from scratch
- ❌ Catching the missing-tmux `RuntimeError` and calling `skipTest`/`SkipTest` — the suite must fail
- ❌ Checking the socket with `os.path.exists` only — must be `stat.S_ISSOCK`
- ❌ Spawning first and inspecting the exit code to decide whether the socket was valid
- ❌ `kill-server`, untargeted `tmux` calls, or touching `/tmp/tmux-<uid>/default` even to `stat` it
- ❌ Adding `tests/__init__.py`, `conftest.py`, pytest, or a `requirements.txt`
- ❌ Implementing S2's `start()`/identity/teardown or S3's PTY client in this item

**Confidence Score**: 9/10 — greenfield, stdlib-only, every command verified on this host; the only uncertainty is the exact stderr text of `tmux -N` on a bound-but-not-listening socket (the test asserts only "path or 'connecting'").
