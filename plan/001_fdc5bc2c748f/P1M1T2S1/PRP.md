# PRP P1.M1.T2.S1 — Control: entry once, member repeat, nonmember delivered once (tests/test_control.py, no product code)

name: "PRP P1.M1.T2.S1 — Hand-written native control pair: entry once, member repeat, nonmember delivered once"
description: |
Test infrastructure only. ONE new file, tests/test_control.py (unittest, stdlib only), and NO change
to tests/brharness.py. For every member of a synthetic keymap it hand-writes, through Server.run (the tmux
CLI boundary), the exact two native bindings the plugin must later reproduce: the repeatable group member
`bind-key -r -T TABLE -- KEY set-option -ag @trace MARKER` and the prefix dispatcher
`bind-key -T prefix -- KEY switch-client -T TABLE '\;' send-keys -K '\;' refresh-client` (the two
separators as the argv element backslash+semicolon). A real PTY client then replays prefix a / b / d / a and
prefix d on the alpha/beta fixture and prefix f / g / r / x / prefix h on the second keymap. Everything is
asserted through the @trace counter, the client key table and the raw pane bytes — never through binding text.
This file is the hand-written native control group that P1.M1.T2.S2 extends (expiry, intervals, root
shortcut) and that P1.M4.T1.S1 and P1.M4.T3.S1 compare the product against.

## Goal

**Feature Goal**: Prove, on the isolated harness and with zero product code, that the native two-binding expansion behaves exactly as BR2/BR3 promise — every member is a prefix entry point, entry and every subsequent press run exactly once, a bare member of *another* group never enters that group, and nonmembers keep native behavior (plain text reaches the pane once; a root shortcut fires once and reaches the pane not at all) — and publish that proof as importable, reusable helpers that later items compare the real product against.

**Deliverable**: `tests/test_control.py` only. Module API (contract for P1.M1.T2.S2, P1.M4.T1.S1, P1.M4.T3.S1): constants `ESCAPED_SEPARATOR`, pure functions `member_argv(key, table, marker)` / `dispatcher_argv(key, table)` / `bind_control_pairs(srv, km)`, base class `ControlCase` (with `start(km)`, `table()`, `press(key, table)`, `enter(key, table)`, `wait_trace(expected)`, `wait_pane(expected)`), and three tests: `EntryOnceMemberRepeatNonmemberTests.test_alpha_beta_entry_once_member_repeat_nonmember_delivered_once`, `EntryOnceMemberRepeatNonmemberTests.test_second_keymap_root_shortcut_marker_once_and_no_pane_bytes`, `DispatcherSeparatorTests.test_bare_semicolon_argv_truncates_the_dispatcher_and_never_executes_the_entry`. Nothing else: no harness change, no product code, no docs, no config.

**Success Definition**: From the repository root, `python3 -B -m unittest discover -s tests -p 'test_control.py' -v` prints `OK` (3 tests, zero skips) three times in a row; the full suite `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` keeps every S1–S3 test green (S4's own in-flight tests in `tests/test_fixtures.py` are not this item's concern and must not be touched); `grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l` is identical before and after (currently 0); `git status --porcelain` shows `?? tests/test_control.py` and nothing else new from this item; `ls *.tmux` in the repository root → nothing; `find . -name 'pane*.bin' -not -path './.git/*'` unchanged.

## User Persona

**Target User**: The implementing agents of P1.M1.T2.S2 (adds expiry/interval control tests on `ControlCase`), P1.M4.T1.S1 (input semantics through the real product: needs the same fixture-driven scenario shape and the exact expected counters), P1.M4.T3.S1 (generated pair vs hand-written pair: imports `bind_control_pairs`/`member_argv`/`dispatcher_argv` to install the reference on one server and compare against the adapter's output on another), and P1.M2.T2 (the adapter must emit exactly `member_argv`/`dispatcher_argv`).

**Use Case**: `PYTHONPATH=tests python3 -B -m unittest discover -s tests -p 'test_control.py' -v` from the repo root, inside the user's live tmux server, with no effect on it.

**User Journey**: (1) `ControlCase.setUp` opens a private Workspace and a fail-closed Server; (2) `start(km)` starts the recorder pane with the fixture's conf (pinned default-shell, prefix, 600/600 intervals, root shortcut), hand-writes the pairs, asserts `@trace == ""` and `pane_bytes() == b""`, attaches one real client in `root`; (3) keystrokes go through the PTY and tmux's tty key parser; (4) each step is observed by bounded waits on table, `@trace` and pane bytes; (5) cleanup closes the client, then the server (kill-session on the owned socket), then the workspace.

**Pain Points Addressed**: BR2's release evidence "Count events and verify target pane, not only binding text" and BR4's "Compare against a hand-written native control group" have no reference group yet; the harness's dispatcher-separator gotcha (a bare `;` argv element truncates the binding) is documented in prose only; later product tests need a trusted, data-driven expected-value sequence.

## Why

- **Business value**: the control is the oracle. P1.M4.T3.S1 cannot claim "the product behaves like native tmux" without a hand-written reference measured on the same harness, with the same fixtures, in the same file family.
- **Integration**: consumes S1–S3 (`Workspace`, `Server`, `PtyClient`, `trace()`, `tables()`, `pane_bytes()`, `wait_table()`, `wait_until`, `ctrl`) and S4 (`Fixture.alpha_beta()`, `Fixture.second_keymap()`, `Keymap`). Produces the base class and argv functions that S2 and P1.M4 reuse. Touches nothing else.
- **Problems solved**: (a) encodes the exact expected `@trace`/table/pane-byte sequence so a product regression is a one-line diff; (b) makes the `\;`-argv requirement executable (the negative control fails loudly if anyone "simplifies" it to `;`); (c) proves "exactly once" by counters (`A`, not `AA`) and by the *final* pane bytes (`b'da'`: nothing but the two nonmember keys ever reached the pane).

## What

1. **Module constants and pure functions** (module level, importable by later items):
   - `ESCAPED_SEPARATOR = "\\;"` — ONE argv element, backslash + `;`.
   - `member_argv(key, table, marker)` → `("bind-key", "-r", "-T", table, "--", key, "set-option", "-ag", "@trace", marker)`.
   - `dispatcher_argv(key, table)` → `("bind-key", "-T", "prefix", "--", key, "switch-client", "-T", table, ESCAPED_SEPARATOR, "send-keys", "-K", ESCAPED_SEPARATOR, "refresh-client")`.
   - `bind_control_pairs(srv, km)` → for every `(table, keys)` in `km.groups`, for every key: `srv.run(*member_argv(key, table, km.markers()[key]))` then `srv.run(*dispatcher_argv(key, table))`.
2. **`ControlCase(unittest.TestCase)`**: `setUp` (workspace, server, cleanups in LIFO order: client closes before the server stops before the workspace is removed); `start(km)` (start_recorder with `km.conf_lines`, `bind_control_pairs`, precondition asserts, attach, assert the sole client is in `root`); `table()`; `press(key, table)` = `client.send(key)` + `client.wait_table(table)`; `enter(key, table)` = `press(km.prefix, "prefix")` + `press(key, table)`; `wait_trace(expected)` (fail fast: stop polling once `@trace` is at least as long as `expected`, then require exact equality); `wait_pane(expected)` (bounded wait for `pane_bytes() == expected`).
3. **Test A — alpha/beta fixture** (`Fixture.alpha_beta()`: prefix `C-b`, `alpha {a,b}`, `beta {d}`, no root shortcut). Sequence and required observations (verified on tmux 3.8a, see research/notes.md):
   | step | send | table after | `@trace` after | pane bytes after |
   | --- | --- | --- | --- | --- |
   | entry | prefix, `a` | `alpha` | `A` (exactly once — `AA` fails) | `b""` |
   | member repeat | `b` | `alpha` | `AB` | `b""` |
   | nonmember (member of beta, not of alpha) | `d` | `root` | `AB` (no marker, no cross-group entry) | `b"d"` (delivered once) |
   | plain text after the fallback | `a` | `root` | `AB` (no re-entry) | `b"da"` |
   | second group entry | prefix, `d` | `beta` | `ABD` | `b"da"` (unchanged) |
4. **Test B — second keymap** (`Fixture.second_keymap()`: prefix `C-a`, `gamma {f,g}`, `delta {h}`, root shortcut `r → R` from its `conf_lines`). prefix `f` → `gamma`, `F`; `g` → `gamma`, `FG`; bare `r` (nonmember of gamma, bound in root) → `root`, `FGR` (marker once), pane unchanged `b""`; bare `x` (unbound) → `root`, `FGR`, `b"x"`; prefix `h` → `delta`, `FGRH`; final `pane_bytes() == b"x"` (the root shortcut never reached the pane; `x` did, once).
5. **Test C — separator negative control**: on a fresh alpha/beta server bind the member by hand, then `srv.run("bind-key", "-T", "prefix", "--", "a", "switch-client", "-T", "alpha", ";", "send-keys", "-K", ";", "refresh-client")` with BARE `;` argv elements → `HarnessError` matching `tmux exited [1-9]` (the stray `send-keys -K`/`refresh-client` run immediately and fail with "no current client"); attach a client; prefix `a` → table `alpha` but `@trace` must stay empty for a bounded 0.3 s (the truncated dispatcher only switched the table; the entry never executed). This is the executable form of harness_design "Known gotchas encoded as tests: Dispatcher separators must be argv `\;`".
6. **No assertion may read binding text**: no `list-keys`, no `snapshot("keys")`, no `show-messages`. Counters, tables and pane bytes only.
7. **Out of scope (do not implement here)**: expiry/timeout, `initial-repeat-time` vs `repeat-time`, zero intervals (P1.M1.T2.S2 adds them to this file); two clients (P1.M4.T1.S1); any product code, fixture or harness change.

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_control.py' -v` → `Ran 3 tests … OK`, no `skipped`, three consecutive runs.
- [ ] Test A observes, in order: `A`/alpha, `AB`/alpha, `AB`/root with pane `b"d"`, `AB`/root with pane `b"da"`, `ABD`/beta; final `pane_bytes() == b"da"`.
- [ ] Test B observes `F`/gamma, `FG`/gamma, `FGR`/root, `FGR`/root with pane `b"x"`, `FGRH`/delta; final `pane_bytes() == b"x"`.
- [ ] Test C: bare `;` argv → `HarnessError` (`tmux exited 1: no current client` on 3.8a) and, afterwards, prefix `a` leaves `@trace == ""` for 0.3 s while the client is in `alpha`.
- [ ] `tests/brharness.py` is byte-identical before and after this item; `git status --porcelain` adds only `?? tests/test_control.py`.
- [ ] `grep -c 'list-keys\|snapshot' tests/test_control.py` → 0 (no binding-text assertions).
- [ ] `from test_control import ControlCase, bind_control_pairs, member_argv, dispatcher_argv` works from another test module under `unittest discover -s tests` (the names above exist exactly).
- [ ] Process count before == after; no `*.tmux` at the repo root; no leaked `brharness-*` workspace (`ls -d /tmp/brharness-* 2>/dev/null` unchanged by the run).

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes: the harness API is fully specified below with signatures and semantics (read from the current `tests/brharness.py`), the S4 fixture contract is quoted verbatim, the exact expected values are verified on the real tmux 3.8a and recorded in `research/notes.md`, and a near-complete code sketch is given. The only external dependency is S4's `Fixture` landing as specified — there is a one-command preflight for that, and the instruction is to STOP (not re-implement) if it is missing.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §3 "Mechanism proof on tmux 3.8a" — the proven keystroke/trace/table table this test encodes,
       and the "Semicolons at the tmux CLI boundary" paragraph (bare ';' argv = command separator;
       the dispatcher MUST use the argv element '\;'). §3 last bullet: nonmember in a repeat table
       resets the client to root and the key is looked up in root.
  pattern: dispatcher = switch-client -T TABLE \; send-keys -K \; refresh-client, bound in 'prefix' WITHOUT -r
  gotcha: the research item text says "root M-m marker"; the S4 fixture contract (which this item
       consumes) defines the second keymap's root shortcut as r -> R ("markers are the key's upper-case
       letter"). This PRP follows the S4 contract and derives the root shortcut from km.root / km.conf_lines.

- file: plan/001_fdc5bc2c748f/P1M1T1S4/PRP.md
  why: CONTRACT for the inputs. "Data models and structure" defines Keymap and Fixture verbatim:
       Fixture.alpha_beta(*, repeat_ms=600, initial_ms=None): prefix b"\x02" (C-b), groups
       {"alpha": "ab", "beta": "d"}, markers a->A b->B d->D, root {}, conf_lines ==
       ("set -g prefix C-b", "set -g initial-repeat-time 600", "set -g repeat-time 600").
       Fixture.second_keymap(*, repeat_ms=600, initial_ms=None): prefix b"\x01" (C-a), groups
       {"gamma": "fg", "delta": "h"}, markers f->F g->G h->H, root {"r": "R"}, conf_lines ==
       ("set -g prefix C-a", "set -g initial-repeat-time 600", "set -g repeat-time 600",
        "bind-key -T root r set-option -ag @trace R").
       Keymap attributes used here: .prefix (bytes), .groups (insertion-ordered {table: member keys}),
       .conf_lines (tuple), .markers() -> {key: marker} for members AND root shortcuts.
  pattern: consume the fixture as DATA (never hardcode a/b/d or C-b in the test body); drive the
       scenario from km.prefix / km.groups / km.markers().
  gotcha: S4 is being implemented in parallel. If `brharness.Fixture` is missing at implementation
       time, STOP and report — do NOT add Fixture to brharness.py in this item.

- file: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: Layout row for tests/test_control.py ("hand-written native pair (no product code): entry/repeat/
       nonmember, expiry, zero intervals, root shortcut — the control for BR4"); "Observers (bounded
       waits, no fixed short sleeps)"; "Timing parameters" (600/600 in the fixture, never in the product;
       waits relative to the interval, upper bound >= 5 s); "Known gotchas encoded as tests".
  pattern: every observation = bounded wait_until; recorder = stty raw -echo; cat >> pane.bin.
  gotcha: S2 will ADD expiry/interval tests to this same file — keep ControlCase and the module-level
       functions as the stable surface; do not fold them into a test class S2 cannot extend.

- file: tests/brharness.py
  why: The exact API consumed (read it; do not modify it). Key facts, verified in the current file:
       Workspace() -> .socket_path, .env, .root, context manager; Server(socket, tmux_bin=None, *, env, root)
       -> .run(*args, check=True) (argv list spawn `tmux -N -S sock ...`; rc != 0 -> HarnessError
       "brharness: tmux exited %d: %s"; kill-server refused), .start_recorder(conf_lines=()) (writes
       PIN_LINE + conf_lines, starts the recorder pane, waits for pane.bin), .pane_bytes(), .trace()
       (show-options -gv @trace; '' when unset), .tables() -> {client_name: key_table}, .stop();
       PtyClient(server) -> .attach(), .send(bytes|str), .wait_table(name, timeout=5.0) (returns elapsed
       seconds; raises HarnessError naming the current table on timeout), .name, .close();
       wait_until(predicate, timeout=5.0, interval=0.01); ctrl(letter) -> bytes.
  pattern: follow tests/test_client.py ObserverTests for setUp/addCleanup order and send/wait_table use.
  gotcha: Server.start requires a pane_command; always go through start_recorder(). `run()` with
       check=True raises on rc != 0 — that is what Test C asserts.

- file: tests/test_client.py
  why: STYLE reference: module docstring citing SPEC/harness_design; setUp = Workspace, Server,
       addCleanup(ws.close), addCleanup(srv.stop); _attach() helper adding addCleanup(client.close);
       client.send(brharness.ctrl("b")); client.wait_table("prefix", 5.0).
  pattern: unittest.TestCase, stdlib only, one blank line between methods, 100-col lines, %-formatting.
  gotcha: tests/ has no __init__.py (must stay that way); discover with -s tests puts tests/ on sys.path
       so `import brharness` and `from test_control import ...` both work.

- url: https://man.openbsd.org/tmux.1#send-keys
  why: send-keys -K: "If -K is given, keys are sent to target-client, so they are looked up in the
       client's key table … If no keys are given and the command is bound to a key, then that key is
       used." — why the dispatcher's `send-keys -K` re-executes the pressed key inside TABLE.
  critical: -K looks the key up in the CLIENT's current table, which switch-client -T has just set.

- url: https://man.openbsd.org/tmux.1#switch-client
  why: "-T table: the next key will be looked up using key-table. After that key, the client is returned
       to its default key table." — the entry mechanism and why a nonmember ends in root.
  critical: the client is returned to root after ONE key unless that key is repeatable (-r), which keeps it.

- url: https://man.openbsd.org/tmux.1#bind-key
  why: `-r` marks the binding repeatable; `--` ends options (keys may start with '-'); `-T` selects the table.
  critical: the member is -r; the dispatcher is NOT (prefix stays a non-repeatable entry point).

- url: https://man.openbsd.org/tmux.1#initial-repeat-time
  why: "time in milliseconds for the initial repeat when a key is bound with -r … If zero, repeat-time is
       used for the first key press." With 600/600 both windows are 600 ms: the member sequence must
       complete within that window per press (each observation takes ~10–60 ms; see notes.md).
  critical: do not insert settle windows between member presses; S2 owns interval/expiry behaviour.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, no framework)
PRD.md  README.md  SPEC.md  .gitignore
tests/
  brharness.py       # S1–S3 complete (Workspace, Server, PtyClient, observers); S4 adding Fixture/Keymap/
                     #   write_declarations/snapshot/load_entrypoint IN PARALLEL (do not touch)
  test_isolation.py  # S1 green
  test_server.py     # S2 green
  test_client.py     # S3 green — the style reference (ObserverTests)
  test_fixtures.py   # S4 in flight (two tests may be red while S4 iterates — not this item's concern)
plan/001_fdc5bc2c748f/   # orchestrator workspace (not product); architecture/, P1M1T1S4/PRP.md, this item's dir
# no product code yet: no bind_repeat.tmux, no scripts/ (P1.M2+)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
tests/
  test_control.py    # NEW (this item): hand-written native control pair — module constants, member_argv/
                     #   dispatcher_argv/bind_control_pairs, ControlCase base, Test A (alpha/beta),
                     #   Test B (second keymap + root shortcut), Test C (bare ';' negative control)
  brharness.py       # UNCHANGED by this item (byte-identical)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: the two dispatcher separators must be the argv element "\\;" (backslash + ';').
#   Server.run("bind-key", "-T", "prefix", "--", "a", "switch-client", "-T", "alpha", ";", ...)
#   binds ONLY `switch-client -T alpha` and then EXECUTES `send-keys -K` immediately against no client:
#   "no current client", rc 1 (verified: list-keys showed the truncated binding). Test C encodes this.
# CRITICAL: "nonmember" means nonmember of the client's CURRENT table. `d` is a member of beta but a
#   NONmember of alpha: bare `d` after `prefix a` must go to root and the pane, never to beta.
#   (The research probe made exactly this mistake on its first run — wait for "root", not "beta".)
# GOTCHA: PtyClient.wait_table() returns at once if the client is ALREADY in that table — it does not
#   prove the key was processed. After the nonmember fallback (client in root) the observation for the
#   next plain key is pane_bytes(), not wait_table("root").
# GOTCHA: pane bytes arrive a few ms after the table/trace change (pty -> cat -> file). Always
#   wait_pane(expected) (bounded); never assert pane_bytes() right after wait_table().
# GOTCHA: trace() is '' while @trace is unset (show-options -gv rc 1 'invalid option'); the fixture
#   conf does not set @trace, and `set-option -ag` on an unset option works (verified rc 0 -> 'A').
#   Assert trace() == "" as a precondition; do not add `set -g @trace ''` to the conf.
# GOTCHA: wait_until returns as soon as the predicate is true. A "must NOT happen" observation (Test C's
#   "entry never executed") is the only place a bounded window is right: assertFalse(wait_until(pred, 0.3)).
#   Everywhere else, "exactly once" is proven by the counter value (A, not AA) and the FINAL pane bytes.
# GOTCHA: 600 ms repeat window: no settle sleeps between member presses; one wait_table + one wait_trace
#   per step (~10–60 ms each on 3.8a, see research/notes.md) leaves >450 ms margin per step.
# GOTCHA: Server.run() raises HarnessError on rc != 0 (check=True) and refuses kill-server; use it for
#   every bind; never shell out to tmux directly; never touch the user's live server ($TMUX is stripped
#   from the child env by the harness — keep it that way).
# GOTCHA: cleanup order matters: addCleanup(ws.close), addCleanup(srv.stop), then addCleanup(client.close)
#   -> LIFO closes the client first, then kill-session on the owned socket, then rmtree.
# GOTCHA: no tests/__init__.py, no time.sleep in test code, no *.tmux at the repo root, no writes
#   outside the Workspace. ruff (0.14.x) check must pass on the new file; pyflakes on this host is
#   broken (ImportError) — do not use it.
# DEPENDENCY: brharness.Fixture / Keymap come from S4 (in flight). Preflight:
#   PYTHONPATH=tests python3 -c "import brharness as b; km=b.Fixture.alpha_beta(); print(km.groups, km.conf_lines)"
#   must print {'alpha': 'ab', 'beta': 'd'} ('set -g prefix C-b', 'set -g initial-repeat-time 600',
#   'set -g repeat-time 600'). If AttributeError: STOP and report "blocked on P1.M1.T1.S4".
```

## Implementation Blueprint

### Data models and structure

```python
# tests/test_control.py — module surface (names are the contract for S2 / P1.M4.T1.S1 / P1.M4.T3.S1)
ESCAPED_SEPARATOR = "\\;"            # str: backslash + ';', ONE argv element at the tmux CLI boundary

def member_argv(key, table, marker) -> tuple      # ("bind-key", "-r", "-T", table, "--", key, "set-option", "-ag", "@trace", marker)
def dispatcher_argv(key, table) -> tuple          # ("bind-key", "-T", "prefix", "--", key, "switch-client", "-T", table,
                                                 #  ESCAPED_SEPARATOR, "send-keys", "-K", ESCAPED_SEPARATOR, "refresh-client")
def bind_control_pairs(srv, km) -> None           # installs member+dispatcher for every member of km.groups

class ControlCase(unittest.TestCase):
    km: Keymap | None          # the keymap under test, set by start()
    client: PtyClient | None   # the single attached client
    ws: Workspace; srv: Server
    def start(self, km)        # start_recorder(km.conf_lines); bind_control_pairs; preconditions; attach; assert root
    def table(self) -> str     # srv.tables()[client.name]
    def press(self, key, table)        # client.send(key); client.wait_table(table)
    def enter(self, key, table)        # press(km.prefix, "prefix"); press(key, table)
    def wait_trace(self, expected)     # fail-fast bounded wait for trace() == expected
    def wait_pane(self, expected: bytes)   # bounded wait for pane_bytes() == expected

class EntryOnceMemberRepeatNonmemberTests(ControlCase):   # Test A, Test B
class DispatcherSeparatorTests(ControlCase):              # Test C
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
  - RUN: PYTHONPATH=tests python3 -c "import brharness as b; km=b.Fixture.alpha_beta(); print(km.groups, km.conf_lines); km2=b.Fixture.second_keymap(); print(km2.groups, km2.root, km2.conf_lines[-1])"
    EXPECT: {'alpha': 'ab', 'beta': 'd'} ('set -g prefix C-b', 'set -g initial-repeat-time 600', 'set -g repeat-time 600')
            {'gamma': 'fg', 'delta': 'h'} {'r': 'R'} bind-key -T root r set-option -ag @trace R
    IF AttributeError / mismatch: STOP — report "blocked on P1.M1.T1.S4 (Fixture)"; do not add Fixture here.
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3   # baseline (S1–S3 green; S4 may be red)
  - RUN: grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l        # leak baseline (expect 0); record it
  - RUN: md5sum tests/brharness.py                                                   # must be identical at the end

Task 1: CREATE tests/test_control.py — docstring, constants, pure functions, ControlCase
  - IMPLEMENT: exactly the module surface under "Data models" (code under "Implementation Patterns")
  - STYLE: tests/test_client.py (module docstring naming SPEC/harness_design and BR2/BR3; stdlib only; %-formatting)
  - NAMING: ESCAPED_SEPARATOR, member_argv, dispatcher_argv, bind_control_pairs, ControlCase (all importable)
  - PLACEMENT: tests/test_control.py; no other file
  - RUN: ruff check tests/test_control.py && python3 -B -c "import ast; ast.parse(open('tests/test_control.py').read())"
  - RUN: PYTHONPATH=tests python3 -c "from test_control import ControlCase, bind_control_pairs, member_argv, dispatcher_argv; print(dispatcher_argv('a','alpha'))"
    EXPECT a 13-tuple ending with 'send-keys', '-K', '\\;', 'refresh-client' (len(dispatcher_argv(...)) == 13)

Task 2: ADD Test A (alpha/beta: entry once, member repeat, nonmember delivered once)
  - IMPLEMENT: EntryOnceMemberRepeatNonmemberTests.test_alpha_beta_entry_once_member_repeat_nonmember_delivered_once
    per the step table in What §3; derive prefix/markers from the fixture, never hardcode 'a'/'b'/'d'/C-b
    in the helper layer (literals in the test body are the SCENARIO, that is fine and intended)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_control.py' -v   → 1 test OK

Task 3: ADD Test B (second keymap: root shortcut marker once, no pane bytes; plain text once)
  - IMPLEMENT: test_second_keymap_root_shortcut_marker_once_and_no_pane_bytes per What §4
  - RUN: same command → 2 tests OK

Task 4: ADD Test C (bare ';' argv truncates the dispatcher; entry never executes)
  - IMPLEMENT: DispatcherSeparatorTests.test_bare_semicolon_argv_truncates_the_dispatcher_and_never_executes_the_entry
    per What §5; set self.km = km before using enter(); assertRaisesRegex(HarnessError, r"tmux exited [1-9]")
  - RUN: same command → 3 tests OK

Task 5: VALIDATE (levels 1–4 under "Validation Loop")
  - RUN: full suite; leak count; git status; ls *.tmux; md5sum of brharness.py unchanged; three reruns; mutation check
  - DO NOT: touch tests/brharness.py, tests/test_fixtures.py, any plan/ file, PRD.md/SPEC.md
```

### Implementation Patterns & Key Details

```python
"""Hand-written NATIVE control pair (no product code): the reference the product is compared against
(BR2, BR3; BR4 evidence "compare against a hand-written native control group"; SPEC "Deterministic
acceptance fixture"). For every member of a synthetic keymap two native bindings are installed BY HAND
through Server.run — the tmux CLI boundary — exactly what the plugin must reproduce:
    prefix[KEY] -> switch-client -T TABLE \\; send-keys -K \\; refresh-client   (non-repeatable dispatcher)
    TABLE[KEY]  -> set-option -ag @trace MARKER                               (bind-key -r member)
Everything is asserted through the @trace counter, the client key table and the raw pane bytes — never
through binding text. P1.M1.T2.S2 adds expiry/interval tests on ControlCase; P1.M4 compares the product
against these helpers.
"""

import unittest

import brharness

ESCAPED_SEPARATOR = "\\;"  # ONE argv element (backslash + ';'): at the tmux CLI boundary a bare ';' is a command separator


def member_argv(key, table, marker):
    """The repeatable group member: bind-key -r -T TABLE -- KEY set-option -ag @trace MARKER."""
    return ("bind-key", "-r", "-T", table, "--", key, "set-option", "-ag", "@trace", marker)


def dispatcher_argv(key, table):
    """The prefix entry point: switch-client -T TABLE \\; send-keys -K \\; refresh-client (no -r)."""
    return (
        "bind-key", "-T", "prefix", "--", key,
        "switch-client", "-T", table, ESCAPED_SEPARATOR,
        "send-keys", "-K", ESCAPED_SEPARATOR,
        "refresh-client",
    )


def bind_control_pairs(srv, km):
    """Install member + dispatcher for every member of Keymap km, in km.groups order."""
    for table, keys in km.groups.items():
        for key in keys:
            srv.run(*member_argv(key, table, km.markers()[key]))
            srv.run(*dispatcher_argv(key, table))


class ControlCase(unittest.TestCase):
    """A fresh pinned server, hand-written pairs and ONE real PTY client; shared by every control test."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.km = None
        self.client = None

    def start(self, km):
        """Recorder pane with the keymap's conf, the hand-written pairs, one client attached in root."""
        self.km = km
        self.srv.start_recorder(km.conf_lines)
        bind_control_pairs(self.srv, km)
        self.assertEqual(self.srv.trace(), "")      # '@trace' starts empty ('' while unset)
        self.assertEqual(self.srv.pane_bytes(), b"")
        self.client = brharness.PtyClient(self.srv)
        self.addCleanup(self.client.close)
        self.client.attach()
        self.assertEqual(self.srv.tables(), {self.client.name: "root"})

    def table(self):
        return self.srv.tables()[self.client.name]

    def press(self, key, table):
        """Send one key; bounded wait until the client is in `table` (at once if it already is)."""
        self.client.send(key)
        self.client.wait_table(table)

    def enter(self, key, table):
        """prefix then key: the group entry point."""
        self.press(self.km.prefix, "prefix")
        self.press(key, table)

    def wait_trace(self, expected):
        """Stop polling once @trace has grown to len(expected) (fail fast on overshoot), require equality."""
        seen = [""]

        def grown():
            seen[0] = self.srv.trace()
            return len(seen[0]) >= len(expected)

        if not brharness.wait_until(grown) or seen[0] != expected:
            self.fail("@trace is %r, expected %r" % (seen[0], expected))

    def wait_pane(self, expected):
        if not brharness.wait_until(lambda: self.srv.pane_bytes() == expected):
            self.fail("pane bytes are %r, expected %r" % (self.srv.pane_bytes(), expected))


class EntryOnceMemberRepeatNonmemberTests(ControlCase):
    """BR2: every member is a prefix entry point; entry and later presses run exactly once.
    BR3: a bare member of ANOTHER group never enters it; plain text keeps native nonmember behavior."""

    def test_alpha_beta_entry_once_member_repeat_nonmember_delivered_once(self):
        self.start(brharness.Fixture.alpha_beta())      # prefix C-b; alpha {a,b}; beta {d}; no root shortcut
        self.enter("a", "alpha")                        # prefix a: the entry point
        self.wait_trace("A")                            #   executed exactly once ('AA' fails here)
        self.assertEqual(self.table(), "alpha")
        self.press("b", "alpha")                        # bare b: member repeats natively
        self.wait_trace("AB")
        self.assertEqual(self.table(), "alpha")
        self.press("d", "root")                         # bare d: member of beta, NONmember of alpha -> root
        self.wait_trace("AB")                           #   no cross-group entry, no marker
        self.wait_pane(b"d")                            #   delivered to the pane once
        self.press("a", "root")                         # bare a: unbound in root, plain text
        self.wait_trace("AB")                           #   no re-entry
        self.wait_pane(b"da")                           #   delivered once
        self.assertEqual(self.table(), "root")
        self.enter("d", "beta")                         # prefix d: the second group's entry point
        self.wait_trace("ABD")
        self.assertEqual(self.table(), "beta")
        self.assertEqual(self.srv.pane_bytes(), b"da")  # nothing but d and a ever reached the pane

    def test_second_keymap_root_shortcut_marker_once_and_no_pane_bytes(self):
        self.start(brharness.Fixture.second_keymap())   # prefix C-a; gamma {f,g}; delta {h}; root r -> R
        self.enter("f", "gamma")
        self.wait_trace("F")
        self.press("g", "gamma")
        self.wait_trace("FG")
        self.press("r", "root")                         # bare r: nonmember of gamma, bound in root
        self.wait_trace("FGR")                          #   root shortcut fires exactly once
        self.assertEqual(self.srv.pane_bytes(), b"")    #   and nothing reached the pane
        self.press("x", "root")                         # bare x: unbound plain text
        self.wait_trace("FGR")
        self.wait_pane(b"x")                            #   delivered once
        self.enter("h", "delta")
        self.wait_trace("FGRH")
        self.assertEqual(self.srv.pane_bytes(), b"x")   # r never reached the pane; x did, once


class DispatcherSeparatorTests(ControlCase):
    """Why the dispatcher uses the argv element '\\;': a bare ';' argv element is a command separator at
    the tmux CLI boundary — the binding is truncated after switch-client and the rest runs immediately
    against no client (harness_design "Known gotchas encoded as tests")."""

    def test_bare_semicolon_argv_truncates_the_dispatcher_and_never_executes_the_entry(self):
        km = brharness.Fixture.alpha_beta()
        self.km = km
        self.srv.start_recorder(km.conf_lines)
        self.srv.run(*member_argv("a", "alpha", km.markers()["a"]))
        with self.assertRaisesRegex(brharness.HarnessError, r"tmux exited [1-9]"):
            self.srv.run(
                "bind-key", "-T", "prefix", "--", "a",
                "switch-client", "-T", "alpha", ";", "send-keys", "-K", ";", "refresh-client",  # bare ';'
            )
        self.client = brharness.PtyClient(self.srv)
        self.addCleanup(self.client.close)
        self.client.attach()
        self.enter("a", "alpha")                        # the truncated dispatcher only switched the table
        self.assertFalse(
            brharness.wait_until(lambda: self.srv.trace(), 0.3),
            "a dispatcher bound with bare ';' executed the entry: %r" % self.srv.trace(),
        )
```

**Why these shapes**: `wait_trace` compares length first so a double execution (`AA`) fails immediately instead of after the 5 s bound; the final `pane_bytes()` equality is the "exactly once / nothing else" proof for the whole sequence (a stray prefix, entry key or re-sent key would show up as an extra byte); `press(key, "root")` after the fallback is deliberately followed by `wait_pane`, because `wait_table("root")` alone proves nothing when the client is already in root.

### Integration Points

```yaml
CONFIG: none (no user-facing, config or API surface; the fixture conf is S4's, verbatim)
DATABASE: none
HARNESS: none — tests/brharness.py must stay byte-identical (verify: md5sum before/after)
CONTRACT (importable from sibling test modules under `unittest discover -s tests`):
  - test_control.ESCAPED_SEPARATOR / member_argv / dispatcher_argv / bind_control_pairs   # P1.M4.T3.S1, P1.M2.T2 (adapter must emit the same argv shapes)
  - test_control.ControlCase (.start(km) accepts any Keymap incl. Fixture.*(repeat_ms=0, initial_ms=0))   # P1.M1.T2.S2
  - test names are stable: P1.M4.T3.S1 refers to "the hand-written control" = Test A/Test B
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_control.py                          # ruff 0.14.13 at ~/.local/bin (defaults: E4/E7/E9/F); expected: All checks passed!
python3 -B -c "import ast; ast.parse(open('tests/test_control.py').read())"   # expected: no output
grep -c 'list-keys\|snapshot\|time\.sleep' tests/test_control.py             # expected: 0 (no binding text, no sleeps)
grep -c 'time.sleep' tests/brharness.py                   # unchanged (the harness's own poll sleep only)
# DO NOT use pyflakes here (broken on this host). Fix any ruff finding before proceeding.
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_control.py' -v
# expected: test_alpha_beta_..., test_second_keymap_..., test_bare_semicolon_... → Ran 3 tests, OK (≈2 s)
PYTHONPATH=tests python3 -c "from test_control import ControlCase, bind_control_pairs, member_argv, dispatcher_argv, ESCAPED_SEPARATOR; assert len(dispatcher_argv('a','alpha')) == 13 and ESCAPED_SEPARATOR == '\\;'; print('contract ok')"
# expected: contract ok
# Full suite (S1–S3 must stay green; test_fixtures.py failures belong to S4's in-flight work — not yours):
python3 -B -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | grep -E '^(FAIL|ERROR|Ran|OK|FAILED)'
```

### Level 3: Integration Testing (isolation holds; nothing leaks)

```bash
# before AND after the Level 2 runs:
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l      # identical (0 when idle): no leaked server/pane
ls -d /tmp/brharness-* 2>/dev/null | wc -l                               # unchanged: every Workspace was closed
ls *.tmux 2>/dev/null | wc -l                                            # 0: no root-level *.tmux appeared
find . -name 'pane*.bin' -not -path './.git/*'                           # nothing new
md5sum tests/brharness.py                                                # identical to Task 0
git status --porcelain | grep -v '^.. plan/'                             # only `?? tests/test_control.py` new from this item
```

### Level 4: Stability and "the test can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs (the 600 ms repeat window must not flake):
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_control.py' 2>&1 | tail -1; done
# expected: OK / OK / OK
# 4b. Mutation: replacing the escaped separator with a bare ';' in a SCRATCH COPY must make the tests FAIL
#     (proves the assertions detect the truncated-dispatcher behaviour; never edit the real file for this):
rm -rf /tmp/brmut && mkdir /tmp/brmut && sed 's/"\\\\;"/";"/' tests/test_control.py > /tmp/brmut/test_control.py
grep -c '";"' /tmp/brmut/test_control.py                                  # 1 (ESCAPED_SEPARATOR mutated)
PYTHONPATH=tests python3 -B -m unittest discover -s /tmp/brmut -p 'test_control.py' 2>&1 | grep -E '^(FAIL|ERROR|Ran|FAILED|OK)'
# expected: FAILED — Test A and Test B fail (prefix a/f switches the table but @trace stays ''), Test C fails (no HarnessError)
rm -rf /tmp/brmut
# 4c. Optional if another tmux is installed (e.g. /usr/bin/tmux vs a local build): BRHARNESS_TMUX=<path> python3 -B -m unittest discover -s tests -p 'test_control.py' -v
#     (the supported-version matrix is P1.M5.T2; absence of another binary is not a failure here)
```

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check tests/test_control.py` → All checks passed!
- [ ] `python3 -B -m unittest discover -s tests -p 'test_control.py' -v` → `Ran 3 tests`, `OK`, zero skips, three times
- [ ] Full suite: every test in `test_isolation.py`, `test_server.py`, `test_client.py` still passes; nothing in those files or `brharness.py` was modified (md5 identical)
- [ ] No `time.sleep`, no `list-keys`/`snapshot` in the new file
- [ ] Mutation run (4b) FAILS as expected

### Feature Validation

- [ ] Test A: `A`/alpha → `AB`/alpha → `AB`/root + pane `b"d"` → `AB`/root + pane `b"da"` → `ABD`/beta; final pane `b"da"`
- [ ] Test B: `F`/gamma → `FG`/gamma → `FGR`/root + pane `b""` → `FGR`/root + pane `b"x"` → `FGRH`/delta; final pane `b"x"`
- [ ] Test C: bare `;` argv → `HarnessError` (`tmux exited 1: no current client` on 3.8a); prefix `a` then leaves `@trace == ""` for 0.3 s with the client in `alpha`
- [ ] "Exactly once" is proven only by counters and pane bytes, never by binding text
- [ ] The second keymap's root shortcut is taken from the S4 fixture (`r → R`), not hand-bound; prefix bytes come from `km.prefix`

### Code Quality Validation

- [ ] Follows tests/test_client.py conventions (unittest, stdlib only, setUp/addCleanup order, %-formatting, 100-col)
- [ ] Only `tests/test_control.py` added; `tests/brharness.py` byte-identical; no `tests/__init__.py`
- [ ] Module-level `ESCAPED_SEPARATOR`, `member_argv`, `dispatcher_argv`, `bind_control_pairs`, `ControlCase` exist with exactly these names (S2/P1.M4 import them)
- [ ] No hardcoded prefix in the helper layer (`enter()` uses `km.prefix`); scenario literals live only in test bodies

### Documentation & Deployment

- [ ] Module docstring explains the two hand-written bindings and cites BR2/BR3, harness_design, SPEC fixture
- [ ] Comments state the non-obvious: why `wait_pane` follows a same-table press, why `\;`, why the 0.3 s window in Test C
- [ ] No environment variables, config or docs added (test infrastructure only)

## Anti-Patterns to Avoid

- ❌ Don't assert on `list-keys` / `snapshot("keys")` output — counters, tables and pane bytes only ("never by binding text")
- ❌ Don't write the dispatcher with a bare `";"` argv element, and don't "simplify" `"\\;"` to `";"` later — Test C exists to fail if you do
- ❌ Don't wait for `beta` after bare `d`: `d` is a nonmember of the *current* table (alpha); the client goes to `root`
- ❌ Don't add `time.sleep` or settle windows between member presses (600 ms window); don't add fixed sleeps anywhere
- ❌ Don't add or change anything in `tests/brharness.py` (Fixture/Keymap are S4's; if missing, stop and report)
- ❌ Don't hardcode the prefix (`ctrl("b")`) in helpers — use `km.prefix`; don't add `set -g @trace ''` or any conf line of your own
- ❌ Don't implement expiry/interval/zero-timing or two-client scenarios here (P1.M1.T2.S2, P1.M4.T1.S1)
- ❌ Don't spawn tmux outside `Server.run`/`start_recorder`, don't touch `$TMUX`, don't run `kill-server`, don't write outside the Workspace
- ❌ Don't use pyflakes (broken on this host); don't skip on a missing tmux binary — the suite fails, never skips

---

**Confidence Score**: 9/10 — the exact sequence, trace values, tables, pane bytes and the bare-`;` failure were reproduced on this harness and tmux 3.8a during research (`research/probe_control.py`, `research/notes.md`); the only dependency is S4's `Fixture`/`Keymap` landing as specified (Task 0 preflight; stop-and-report otherwise).
