---
name: "P1.M4.T1.S1 — Two groups, two clients: entry, direction change, nonmember, pane delivery (tests/test_input.py)"
description: |
  Behavioral verification of the REAL product through real PTY clients. Creates tests/test_input.py with the
  shared ProductCase base (reused by P1.M4.T1.S2/S3) and four tests: the alpha/beta replay (prefix a / b / d / a,
  then prefix d), a two-client isolation test, the README 'Try it' resize sequence (three adjustments, not four,
  then direction and step changes without a prefix) and a vertical resize test. Every claim is measured against
  the product on tmux 3.8a (research/notes.md F1–F12). Test infrastructure only — no product or doc change.
---

## Goal

**Feature Goal**: Prove, on the real `bind_repeat.tmux` + `scripts/bind-repeat.sh` loaded through the README
*explicit* recipe, through real PTY clients and with **target-pane evidence (never binding text)**, that:
BR2 — every member is a prefix entry point that executes exactly once, members repeat natively, direction and
step size change on the bare second key; BR3 — a bare member of another group never enters it, the client
resets to root and the key reaches the pane exactly once, plain text stays plain; and the two-client rule —
a group active on client A never fires for client B. Produce the BR2/BR3 evidence the README 'Try it'
paragraph promises ("Expect three adjustments, not four"; "The next `.` is normal input").

**Deliverable**: CREATE `tests/test_input.py` — the P1.M4.T1 module: `ProductCase` (shared base class), constant
fixtures (`ARROW`, `TRY_IT_RESIZE`, `VERTICAL_RESIZE`, `GEOMETRY_FORMAT`), `TwoClientsTwoGroupsTests` (2 tests)
and `ResizeTryItTests` (2 tests). Nothing else: NO edit to `tests/brharness.py` (frozen, md5
`acbb3dbe685c8906cfe919110b13e748`), the product, `README.md`, `PRD.md`, `SPEC.md` or any other test file.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_input.py' -v` → `Ran 4 tests … OK`
three times in a row with zero skips (each run ≈ 8–12 s); `ruff check tests/test_input.py` silent; the full suite
(`python3 -B -m unittest discover -s tests -v`) green; each of the three Level 4 mutations below makes a NAMED test
fail; `git status --porcelain | grep -v '^.. plan/'` shows only `?? tests/test_input.py` plus whatever the parallel
items (P1.M3.T3.S3, P1.M3.T4.S1) left uncommitted.

## User Persona

**Target User**: the maintainer who must "explain the complete runtime behavior" (PRD §1) and the release author of
the README 'Try it' section (PRD §2).

**Use Case**: `python3 -B -m unittest discover -s tests -p 'test_input.py' -v` on a host with tmux ≥ the version
floor (3.8a here) — the tests load the product exactly as the README tells a user to, press real keys on real
clients, and assert what the user would see: `@trace` markers, `client_key_table` per client, raw pane bytes,
`#{pane_left} #{pane_top} #{pane_width} #{pane_height}`.

**Pain Points Addressed**: "binding text is not evidence" (BR2 release column: "Count events and verify target
pane, not only binding text"); the single-prefix-table trap ("an unrelated repeatable prefix key can run when the
user expected normal input") is shown NOT to happen across groups and across clients.

## Why

- BR2/BR3 are the product's core promise; P1.M1.T2 proved the native mechanism with hand-written bindings and
  P1.M4.T1.S1 is the first item that proves the SHIPPED artifact reproduces it.
- S2 (native/custom prefix, prefix during repeat, copy mode) and S3 (table name verbatim) append to this module
  and build on `ProductCase`; P1.M4.T3 compares timings against the same fixtures.
- Provides the "release evidence" column of BR2/BR3 in a rerunnable form.

## What

A new unittest module that, per test: starts a private pinned server with the raw recorder pane and a keymap conf
(prefix, `repeat-time 600`), copies the repository to a checkout path containing spaces, writes a declarations file,
loads the entry through `load_entrypoint("explicit", …, declarations=path)` (run-shell + separate source-file),
attaches one or two `PtyClient`s and replays keystrokes. Observed: `Server.trace()`, `Server.tables()`,
`Server.pane_bytes()`, `display-message -p -t <pane_id>` geometry, and a second recorder file for the split pane.

### Success Criteria

- [ ] `prefix a` → `@trace == "A"` (exactly once), client table `alpha`; bare `b` → `"AB"`; bare `d` (member of
      beta) → table `root`, trace unchanged, recorder pane `b"d"`; bare `a` in root → pane `b"da"`, trace unchanged;
      `prefix d` → `"ABD"`, table `beta`; final `pane_bytes() == b"da"`.
- [ ] With client A inside `alpha`, bare `b` on client B → B stays `root`, pane `b"b"`, trace unchanged, A still
      `alpha`; A's own `b` then → `"AB"`; B's own `prefix d` → `"ABD"`; bare `a` on B (member of alpha, nonmember
      of beta) → B `root`, pane `b"ba"`, trace unchanged; after both native expiries B `prefix d`, bare `d` →
      `"ABDDD"`, final `pane_bytes() == b"ba"`.
- [ ] README 'Try it' on a side-by-side split (active right pane `%1`, geometry `left top width height`):
      `prefix Left` → `left −2, width +2`; bare `Right` → back to the base; bare `.` → `left +8, width −8`; the
      left pane `%0` mirrors every step; the harness recorder pane receives nothing; after the native expiry a
      bare `.` reaches the split pane's own recorder file exactly once (`b"."`) and moves nothing; then
      `prefix ,` → back to base, bare `Left` → `left −2`, bare `,` → `left −10, width +10` (direction and step
      changes without another prefix).
- [ ] Vertical split (active bottom pane `%1`): `prefix Up` → `top −2, height +2`; bare `Down` → `top +1,
      height −1` (−2 then +3); `%0` mirrors its height; after `wait_table("root")` nothing moves any more.
- [ ] Every new entry is asserted to start from `root` (the prefix is not an entry while a group is active — F7).

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" —
Yes: the harness API is listed with line numbers, the control-test pattern to mirror is quoted, every geometric and
trace expectation below was measured on the real product (research/notes.md F1–F12, probe scripts included), and
the complete module code is given in "Implementation Patterns & Key Details".

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- url: https://man.openbsd.org/tmux.1#resize-pane
  why: "resize-pane [-DLMRTUZ] [-x width] [-y height] [-t target-pane] [adjustment]" — with no -t the target is
       the pressing client's active pane; adjustment defaults to 1; -L/-R/-U/-D move the pane boundary
  critical: measured on 3.8a: the DIVIDER moves in the arrow direction, so on the active RIGHT pane '-L n' GROWS
            it (left −n, width +n) and '-R n' SHRINKS it (left +n, width −n); on the active BOTTOM pane '-U n'
            grows (top −n, height +n), '-D n' shrinks (top +n, height −n). See F4/F5 before writing an assertion.
- url: https://man.openbsd.org/tmux.1#send-keys
  why: "-K: keys are sent to target-client, so they are looked up in the client's key table … If no keys are given
       and the command is bound to a key, then that key is used" — this is how the prefix dispatcher (switch-client
       -T TABLE \; send-keys -K \; refresh-client) executes the member exactly once, arrow keys included
  critical: a doubled 'send-keys -K' in the dispatcher runs the command twice — that is Level 4 mutation M2
- url: https://man.openbsd.org/tmux.1#switch-client
  why: "-T key-table: the next key will be looked up using key-table. After that key, the client is returned to
       its default key table" + native -r repeat keeps the client in the table until repeat-time
  critical: client_key_table is PER CLIENT (F2) — the whole two-client test rests on it
- url: https://man.openbsd.org/tmux.1#FORMATS
  why: pane_left, pane_top, pane_width, pane_height, pane_active, pane_id, client_key_table, client_name
  critical: LANG=C rewrites tabs to '_' in display-message output (harness uses spaces); never put a tab in a format
- url: https://docs.python.org/3/library/pty.html
  why: PtyClient.attach() = pty.fork() + execve(tmux -N -S sock -f conf -u attach-session -t session); the
       client's tty name is #{client_name}
  critical: keys go through tmux's real tty key parser — that is why "Left" must be sent as bytes (F3)

- file: tests/brharness.py            # 964 lines, FROZEN (md5 acbb3dbe685c8906cfe919110b13e748) — DO NOT EDIT
  why: the only harness you may use
  pattern: |
    Workspace() 86 — root = mkdtemp, ws.socket_path 124, ws.path(*parts) 127, ws.checkout(name=None) 160 (copytree of
      REPO_ROOT into "<root>/check out dir" — spaces on purpose; one per Workspace), ws.write_declarations(lines,
      name=None) 145 (one str per line, returns the absolute path), context manager.
    Server(socket, env=ws.env, root=ws.root) 240; run(*args, check=True) 273 (argv list through the tmux CLI;
      rc≠0 → HarnessError when check=True; returns CompletedProcess with text stdout/stderr; 'kill-server'
      forbidden); start(conf_lines, pane_command) 317; start_recorder(conf_lines) 462 (= raw recorder pane
      'stty raw -echo; cat >> <root>/pane.bin' + readiness); pane_bytes() 476 (raw bytes the pane received);
      trace() 497 ('' while @trace unset); tables() 502 ({client_name: key_table}); load_entrypoint(recipe,
      checkout, declarations=None) 533 ('explicit': run-shell '<entry>' synchronously — rc≠0 raises — then the
      declarations are sourced as a SEPARATE run; returns {'recipe','entry','declarations','runner','stdout',
      'stderr'}); stop() 411 (kill-session on the owned socket, SIGTERM after identity proof).
    PtyClient(server, term='xterm-256color', rows=24, cols=80) 588: attach() 610 (bounded; refuses a server that
      never started), send(data) 679 (bytes or str), wait_table(name, timeout=5.0) 730 (bounded poll of THIS
      client's table; returns at once if already there), detach() 756, close() 776 (idempotent; addCleanup it).
    wait_until(predicate, timeout=5.0, interval=0.01) 213 → bool. HarnessError 52. Fixture.alpha_beta() 957 =
      Keymap('alpha_beta', prefix C-b, {'alpha': 'ab', 'beta': 'd'}, no root shortcuts, repeat 600):
      km.prefix b'\x02', km.declarations ("bind-repeat a alpha 'set-option -ag @trace A'", …b→B, d→D),
      km.conf_lines ('set -g prefix C-b', 'set -g repeat-time 600'). Constants PANE_WIDTH 80, PANE_HEIGHT 24.
  gotcha: import works only because discovery uses '-s tests' (tests/ is not a package; never add __init__.py)

- file: tests/test_control.py       # 337 lines — the PATTERN to mirror (hand-written bindings, same fixtures)
  why: ControlCase 74–128 (setUp/start/press/enter/wait_trace/wait_pane) is the model for ProductCase; the test
       bodies 134–168 are the SAME key sequences this item replays on the product
  pattern: wait_trace fails fast on overshoot (len(seen) >= len(expected) then equality); must-not windows are
       `self.assertFalse(brharness.wait_until(<cond>, 0.3), msg)` (line 222) — never a bare time.sleep
  gotcha: ControlCase binds by hand; ProductCase loads the product — nothing else differs

- file: tests/test_client.py       # lines 96–104: two PtyClients on one session
  why: `first = brharness.PtyClient(self.srv); self.addCleanup(first.close); first.attach()` then the same for
       `second`; both are 80x24 so attach()'s size check passes; names differ
  gotcha: cleanups registered per client; stop() of the server is registered before them (LIFO: clients close first)

- file: PRD.md                      # §2 code block lines 48–63 — the 'Try it' declarations, verbatim
  why: TRY_IT_RESIZE reproduces them exactly (Left/Right step 2, ','/'.' step 8) — the evidence this item produces
  section: h2.2 "First run"; README.md lines 5–12 carry the same text
  gotcha: "Press prefix + Left, then Right, then `.` quickly. Expect three adjustments, not four."

- file: scripts/bind-repeat.sh      # 140 lines, NO edit; validate_key 45–65, validate_table 67–78
  why: KEY 'Left', ',', '.' and TABLE 'resize-repeat', 'resizev' are accepted (only whitespace/control and
       wildcard/mouse keys are refused; TABLE = ^[A-Za-z0-9_][A-Za-z0-9_-]*$)
  gotcha: the declarations are parsed by tmux and expanded through the 'bind-repeat' command alias the entry
          registered — the test never calls the adapter directly

- file: bind_repeat.tmux            # the entry point, 100755 — NO edit; contract: P1M3T4S1/PRP.md
  why: load_entrypoint('explicit') runs it via run-shell: it registers the alias (one slot) and the declarations
       are then sourced as a separate run; measured today: stdout '' and the bindings installed (notes.md header)
  gotcha: if the parallel item lands a refusal, load_entrypoint raises HarnessError with the run-shell status line

- docfile: plan/001_fdc5bc2c748f/P1M4T1S1/research/notes.md
  why: measured facts F1–F12 (sequences, per-client tables, resize geometry, prefix-during-window, baselines,
       settle behaviour) and the decisions (frozen brharness, module-level fixtures, no sleeps)
  section: "Facts" table, F7 above all

- docfile: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §3 mechanism proof table (the same replay with hand-written bindings) and §6 safety hazards
  section: "## 3. Mechanism proof on tmux 3.8a"
```

### Current Codebase tree (repository root; tests run as uid 1000, PATH=/usr/bin:/bin, LANG=C, `python3 -B`)

```bash
.
├── bind_repeat.tmux            # the product entry (P1.M3; P1.M3.T4.S1 is editing it in parallel)
├── scripts/bind-repeat.sh      # the config-time adapter (two bind-key calls per declaration)
├── README.md  PRD.md  SPEC.md  # PRD.md/SPEC.md read-only; README is P1.M5's
└── tests/
    ├── brharness.py            # FROZEN — md5 acbb3dbe685c8906cfe919110b13e748
    ├── test_control.py         # hand-written native control pair (the pattern to mirror)
    ├── test_client.py          # PtyClient tests incl. two clients on one session
    ├── test_fixtures.py        # load_entrypoint tests against stub entry points
    └── test_*.py               # adapter, dispatcher, isolation, key, member, registration, reload, server, table
                                # (test_packaging.py arrives with P1.M3.T4.S1; test_input.py is NEW here)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
└── tests/
    └── test_input.py           # A: module docstring; constants ARROW, GEOMETRY_FORMAT, TRY_IT_RESIZE,
                                #    VERTICAL_RESIZE, SETTLE_S; ProductCase (shared base: load/attach/press/enter/
                                #    wait_trace/wait_pane/geometry/adjust/file helpers);
                                #    TwoClientsTwoGroupsTests (2 tests); ResizeTryItTests (2 tests).
                                #    S2 and S3 will APPEND classes here — keep the base class generic.
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL (F7): while a group is active on a client, the PREFIX is not an entry: on 3.8a C-b shows
#   client_key_table 'prefix' but the native repeat timer still fires (table back to 'root' at the window end)
#   and the next key is judged by the repeat rule — measured: prefix inside a 2 s window, then 'b' at once →
#   pane b'b', @trace unchanged, table root. EVERY entry in these tests starts from root (enter() asserts it);
#   call client.wait_table("root") before a new prefix. The detailed characterization is P1.M4.T1.S2's.
# CRITICAL (F3): PtyClient.send("Left") types L, e, f, t. Arrow keys are bytes: b"\x1b[D" Left, b"\x1b[C" Right,
#   b"\x1b[A" Up, b"\x1b[B" Down (TERM=xterm-256color). ',' and '.' are plain single-byte keys.
# CRITICAL (F4/F5): resize-pane moves the DIVIDER in the arrow direction. Active RIGHT pane: -L n → left -n,
#   width +n; -R n → left +n, width -n. Active BOTTOM pane: -U n → top -n, height +n; -D n → top +n, height -n.
#   The other pane mirrors (its width/height changes by the same n the other way). Never assume "grows".
# CRITICAL (F8): geometry baselines are taken AFTER attach(): the status line turns the 80x24 window into panes
#   23 rows high; before a client attaches the pane is 24 high. display-message -p -t '%1' is explicit.
# CRITICAL (F10): the resize lands within one CLI poll after the key but NOT necessarily inside the same poll
#   as wait_table() — wait bounded until the geometry moved, hold a must-not window, THEN compare exact tuples.
# CRITICAL (F11): @trace is ONE global option shared by both clients: client A's scenario uses a/b (A, B),
#   client B's uses d (D) — markers stay unambiguous for "exactly once".
# CRITICAL (F6/F9): the split pane is ACTIVE after split-window; 'normal input' after the expiry goes to the
#   ACTIVE pane, so the split pane runs its own raw recorder (a second file the test reads itself); the harness
#   recorder (%0) must stay b"" throughout — it proves nothing leaked to the wrong pane.
# CRITICAL (F2): client_key_table is per client; tables() returns every client — index it by client.name.
# GOTCHA: list-keys -T NAME of a missing table exits 1 → HarnessError through run(): that is the precondition
#   check in load() ("the product created the group table").
# GOTCHA: Workspace.checkout() refuses an existing destination: one Workspace per test (setUp), one checkout.
# GOTCHA: the harness never fixed-sleeps: wait_until(...) for "must happen", assertFalse(wait_until(..., 0.3))
#   for "must not happen" (test_control.py 222). A 600 ms native window bounds every member sequence: press
#   member keys right after the previous observation (measured two-client latency 21 ms).
# GOTCHA: never %-format a Python string that contains '${…}' or '#{…}' with a '%' inside; keep tmux formats as
#   plain constants (GEOMETRY_FORMAT). Never create tests/__init__.py. Run with python3 -B (no __pycache__).
# GOTCHA: ruff default rules (E4, E7, E9, F); long comment lines are fine, unused imports are not.
# GOTCHA: Level 4 mutations below are LIVE-SERVER rebinds inside a scratch copy of load() — never edit the
#   product files (P1.M3 work may be uncommitted in the tree) and never git checkout/stash anything.
```

## Implementation Blueprint

### Data models and structure

No ORM/pydantic here — the "models" are the module constants and the base class:

```python
ARROW = {"Left": b"\x1b[D", "Right": b"\x1b[C", "Up": b"\x1b[A", "Down": b"\x1b[B"}   # F3
GEOMETRY_FORMAT = "#{pane_left} #{pane_top} #{pane_width} #{pane_height}"               # 4 ints, '-t <pane>'
TRY_IT_RESIZE = (   # PRD.md §2 / README 'Try it', verbatim (the release evidence of this item)
    "bind-repeat Left  resize-repeat 'resize-pane -L 2'",
    "bind-repeat Right resize-repeat 'resize-pane -R 2'",
    "bind-repeat ,     resize-repeat 'resize-pane -L 8'",
    "bind-repeat .     resize-repeat 'resize-pane -R 8'",
)
VERTICAL_RESIZE = ("bind-repeat Up resizev 'resize-pane -U 2'", "bind-repeat Down resizev 'resize-pane -D 3'")
SETTLE_S = 0.3      # must-not window after an adjustment: a second run of the same command shows up here
```

Geometry tuples are `(left, top, width, height)`; the expected values are base-relative arithmetic, never
absolute numbers (window size and status line belong to the harness).

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: CREATE tests/test_input.py — header and constants
  - IMPLEMENT: the module docstring (what is verified, how the product is loaded, that S2/S3 append here),
    imports (os, unittest, brharness), ARROW, GEOMETRY_FORMAT, TRY_IT_RESIZE, VERTICAL_RESIZE, SETTLE_S
  - FOLLOW pattern: tests/test_control.py 1–17 (docstring style: cites the PRD/SPEC and the research facts)
  - NAMING: UPPER_CASE constants; test methods test_<scenario>_with_the_observable> (long, descriptive names
    like test_control.py)
  - PLACEMENT: tests/test_input.py (new)

Task 2: CREATE class ProductCase(unittest.TestCase) in tests/test_input.py
  - IMPLEMENT: setUp (Workspace, Server, cleanups, self.km, self.clients), load(km, declarations=None),
    attach(), table(client), tables(), press(client, key, table), enter(client, key, table), wait_trace(expected),
    wait_pane(expected), geometry(pane), adjust(client, key, pane, before), file_bytes(path), wait_file(path, bytes)
  - FOLLOW pattern: ControlCase in tests/test_control.py 74–128 (same helper names where the meaning matches)
  - DEPENDENCIES: brharness only (frozen)
  - PLACEMENT: first class in the module; S2/S3 subclass it

Task 3: CREATE class TwoClientsTwoGroupsTests(ProductCase) — 2 tests
  - IMPLEMENT: test_prefix_a_b_d_a_then_prefix_d (one replay on client A with client B attached and idle) and
    test_group_active_on_client_a_never_fires_for_client_b (the two-client sequence of F2)
  - FOLLOW pattern: EntryOnceMemberRepeatNonmemberTests in test_control.py 131–160 — identical sequences
  - DEPENDENCIES: Task 2
  - PLACEMENT: second class

Task 4: CREATE class ResizeTryItTests(ProductCase) — 2 tests
  - IMPLEMENT: test_try_it_three_adjustments_not_four_then_direction_and_step_changes (horizontal split,
    TRY_IT_RESIZE, F4/F6) and test_vertical_resize_changes_the_active_panes_height_once_per_press
    (vertical split, VERTICAL_RESIZE, F5)
  - FOLLOW pattern: assert_window/must-not idiom of test_control.py 118–128 and 222 (assertFalse(wait_until))
  - DEPENDENCIES: Task 2
  - PLACEMENT: third class; `if __name__ == "__main__": unittest.main()` last

Task 5: VALIDATE — Level 1–4 below, three consecutive green runs, the three mutations
```

### Implementation Patterns & Key Details

```python
# ---- tests/test_input.py (complete; the four test bodies follow the quoted sequences exactly) ----
"""Behavioral verification of the REAL product through real clients (P1.M4.T1; BR2, BR3; README 'Try it').

The product is loaded the way the README tells a user to (brharness.Server.load_entrypoint('explicit', …): the
entry point through run-shell, then the declarations file sourced as a separate run). Each declaration expands,
through the 'bind-repeat' alias the entry registered, into the two native bindings of SPEC "Deterministic
acceptance fixture": a NON-repeatable prefix dispatcher (switch-client -T TABLE \\; send-keys -K \\;
refresh-client) and the repeatable member (bind-key -r -T TABLE -- KEY COMMAND). Everything here is asserted
through what a user sees — the @trace counter, client_key_table per client, raw pane bytes and pane geometry —
never through binding text. S1 (this item) writes ProductCase; P1.M4.T1.S2 and S3 append their classes here.
Measured facts: plan/001_fdc5bc2c748f/P1M4T1S1/research/notes.md (F1–F12, tmux 3.8a).
"""

import os
import unittest

import brharness

ARROW = {"Left": b"\x1b[D", "Right": b"\x1b[C", "Up": b"\x1b[A", "Down": b"\x1b[B"}  # F3: bytes, not names
GEOMETRY_FORMAT = "#{pane_left} #{pane_top} #{pane_width} #{pane_height}"  # '-t <pane_id>'; LANG=C: no tabs
TRY_IT_RESIZE = (  # PRD.md §2 "Try it" / README 'Try it', verbatim
    "bind-repeat Left  resize-repeat 'resize-pane -L 2'",
    "bind-repeat Right resize-repeat 'resize-pane -R 2'",
    "bind-repeat ,     resize-repeat 'resize-pane -L 8'",
    "bind-repeat .     resize-repeat 'resize-pane -R 8'",
)
VERTICAL_RESIZE = ("bind-repeat Up resizev 'resize-pane -U 2'", "bind-repeat Down resizev 'resize-pane -D 3'")
SETTLE_S = 0.3  # must-not window after one adjustment (a second run of the command would land here)


class ProductCase(unittest.TestCase):
    """A fresh pinned server with the raw recorder pane, the REAL product loaded through the README explicit
    recipe, and real PTY clients. Shared by every P1.M4.T1 test (S1 writes it; S2/S3 subclass it)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.km = None
        self.clients = []

    def load(self, km, declarations=None):
        """Recorder pane with the keymap conf, then the repository checkout loaded through the explicit recipe
        with the declarations (default: km.declarations) sourced as a separate run. Precondition: every table
        the declarations name exists afterwards (list-keys -T NAME exits 1 otherwise) — the product's
        output discipline and slot bookkeeping are P1.M3/P1.M4.T2's business, not asserted here."""
        self.km = km
        self.srv.start_recorder(km.conf_lines)
        lines = km.declarations if declarations is None else tuple(declarations)
        path = self.ws.write_declarations(lines)
        result = self.srv.load_entrypoint("explicit", self.ws.checkout(), declarations=path)
        for table in sorted({line.split()[2] for line in lines}):
            self.srv.run("list-keys", "-T", table)
        return result

    def attach(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        self.assertEqual(self.srv.tables()[client.name], "root")
        self.clients.append(client)
        return client

    def table(self, client):
        return self.srv.tables()[client.name]

    def press(self, client, key, table):
        """Send one key; bounded wait until THIS client is in `table` (at once if it already is)."""
        client.send(key)
        client.wait_table(table)

    def enter(self, client, key, table):
        """prefix then key: the group entry point. Only valid while the client is in root (F7)."""
        self.assertEqual(self.table(client), "root", "client is not in root: wait for the native expiry first")
        self.press(client, self.km.prefix, "prefix")
        self.press(client, key, table)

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

    # -- geometry (the 'Try it' evidence: the target pane, not binding text) ----------------------------

    def geometry(self, pane):
        """(left, top, width, height) of the pane: ids '%0', '%1'… from split-window -P -F '#{pane_id}'."""
        out = self.srv.run("display-message", "-p", "-t", pane, GEOMETRY_FORMAT).stdout.split()
        return tuple(int(n) for n in out)

    def adjust(self, client, key, pane, before):
        """One member press (the client is already in the group): bounded wait until the geometry of `pane`
        moved, a must-not window in which it must not move again (exactly one run of the command), then the
        settled geometry. The caller compares it with the exact expectation (a doubled run shows as a doubled
        delta here AND as a second move inside the window)."""
        client.send(key)
        seen = [None]

        def moved():
            seen[0] = self.geometry(pane)
            return seen[0] != before

        if not brharness.wait_until(moved, 1.0):
            self.fail("%r did not resize %s: still %s (client table %r, @trace %r)"
                      % (key, pane, before, self.table(client), self.srv.trace()))
        self.assertFalse(brharness.wait_until(lambda: self.geometry(pane) != seen[0], SETTLE_S),
                         "%r resized %s more than once: %s -> %s -> %s"
                         % (key, pane, before, seen[0], self.geometry(pane)))
        return seen[0]

    def enter_adjust(self, client, key, pane, before):
        """Entry by prefix (from root) followed by adjust() — the first press must do useful work once."""
        self.assertEqual(self.table(client), "root", "client is not in root: wait for the native expiry first")
        self.press(client, self.km.prefix, "prefix")
        return self.adjust(client, key, pane, before)

    @staticmethod
    def file_bytes(path):
        with open(path, "rb") as recorded:
            return recorded.read()

    def wait_file(self, path, expected, timeout=1.0):
        if not brharness.wait_until(lambda: self.file_bytes(path) == expected, timeout):
            self.fail("%s holds %r, expected %r" % (path, self.file_bytes(path), expected))


class TwoClientsTwoGroupsTests(ProductCase):
    """BR2/BR3 on the product: entry once, member repeat, nonmember to root and the pane once, no cross-group
    entry — and client_key_table is per client: a group active on client A never fires for client B (F1, F2)."""

    def test_prefix_a_b_d_a_then_prefix_d_entry_once_member_repeat_nonmember_delivered_once(self):
        self.load(brharness.Fixture.alpha_beta())   # prefix C-b; alpha {a, b}; beta {d}; repeat-time 600
        a = self.attach()
        b = self.attach()                            # a second client on the same session and pane, idle in root
        self.assertEqual(self.srv.tables(), {a.name: "root", b.name: "root"})
        self.enter(a, "a", "alpha")                  # prefix a: the entry point, executed exactly once
        self.wait_trace("A")                         #   'AA' fails here
        self.assertEqual(self.table(b), "root")      #   the other client is untouched
        a.send("b")                                  # bare b: member repeats natively (no dispatcher involved)
        self.wait_trace("AB")
        self.assertEqual(self.table(a), "alpha")
        a.send("d")                                  # bare d: member of beta, NONMEMBER of alpha -> root
        a.wait_table("root")
        self.wait_trace("AB")                        #   no cross-group entry, no marker
        self.wait_pane(b"d")                         #   delivered to the pane exactly once
        a.send("a")                                  # bare a in root: unbound, plain text, no re-entry
        self.wait_pane(b"da")
        self.wait_trace("AB")                        #   (already in root: the pane is the observable here)
        self.assertEqual(self.table(a), "root")
        self.enter(a, "d", "beta")                   # prefix d: the second group's entry point
        self.wait_trace("ABD")
        self.assertEqual(self.table(a), "beta")
        self.assertEqual(self.table(b), "root")
        self.assertEqual(self.srv.pane_bytes(), b"da")  # nothing but d and a ever reached the pane

    def test_group_active_on_client_a_never_fires_for_client_b(self):
        self.load(brharness.Fixture.alpha_beta())
        a = self.attach()
        b = self.attach()
        self.enter(a, "a", "alpha")                  # client A is inside alpha
        self.wait_trace("A")
        self.assertEqual(self.srv.tables(), {a.name: "alpha", b.name: "root"})
        b.send("b")                                  # the same member key on client B (in root)
        self.wait_pane(b"b")                         #   plain text for B: delivered once
        self.wait_trace("A")                         #   the group active on A did not run for B
        self.assertEqual(self.table(b), "root")
        self.assertEqual(self.table(a), "alpha")     # and A is still inside its group
        a.send("b")                                  # A's own member still repeats
        self.wait_trace("AB")
        self.assertEqual(self.srv.pane_bytes(), b"b")
        self.enter(b, "d", "beta")                   # client B's own entry point (B is in root)
        self.wait_trace("ABD")
        self.assertEqual(self.table(b), "beta")
        b.send("a")                                  # bare a: member of alpha, NONMEMBER of beta -> no entry
        b.wait_table("root")
        self.wait_pane(b"ba")
        self.wait_trace("ABD")
        a.wait_table("root")                         # both native expiries (A's window may still be running)
        b.wait_table("root")
        self.enter(b, "d", "beta")                   # re-entry on B after the reset
        b.send("d")                                  #   then the same member again: entry + repeat
        self.wait_trace("ABDDD")
        self.assertEqual(self.srv.pane_bytes(), b"ba")  # nothing but b and a ever reached the pane
        self.assertEqual(self.table(a), "root")


class ResizeTryItTests(ProductCase):
    """README 'Try it' evidence: real resize commands on a split window change the TARGET pane's geometry by
    exactly one step per press — direction and step size change on the bare key, nothing moves after the native
    expiry (F4–F6, F9, F10)."""

    def test_try_it_three_adjustments_not_four_then_direction_and_step_changes(self):
        self.load(brharness.Fixture.alpha_beta(), TRY_IT_RESIZE)
        client = self.attach()                       # BEFORE the split: the status line fixes the pane height (F8)
        pane1_file = self.ws.path("pane1.bin")       # the split pane's own recorder: 'normal input' lands here
        pane1 = self.srv.run("split-window", "-h", "-P", "-F", "#{pane_id}",
                             "stty raw -echo; cat >> %s" % pane1_file).stdout.strip()
        self.assertTrue(brharness.wait_until(lambda: os.path.exists(pane1_file)), "split recorder not ready")
        base = self.geometry(pane1)                  # %1: the right pane, ACTIVE — (41, 0, 39, 23) on 80x24
        base0 = self.geometry("%0")                  # the harness recorder pane — (0, 0, 40, 23)
        self.assertEqual((base[0], base[0] + base[2]), (base0[2] + 1, brharness.PANE_WIDTH))  # divider column
        self.assertEqual((base[1], base[3]), (0, base0[3]))                                  # same row span
        self.assertEqual(self.srv.run("display-message", "-p", "-t", pane1, "#{pane_active}").stdout.strip(), "1")

        # README: "press prefix + Left, then Right, then `.` quickly. Expect three adjustments, not four."
        g1 = self.enter_adjust(client, ARROW["Left"], pane1, base)       # prefix Left: -L 2 moves the divider LEFT
        self.assertEqual(g1, (base[0] - 2, base[1], base[2] + 2, base[3]))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2] - 2, base0[3]))
        self.assertEqual(self.table(client), "resize-repeat")             # the table name, verbatim
        g2 = self.adjust(client, ARROW["Right"], pane1, g1)              # bare Right: direction change, no prefix
        self.assertEqual(g2, base)
        self.assertEqual(self.geometry("%0"), base0)
        g3 = self.adjust(client, b".", pane1, g2)                        # bare . : step 8, still no prefix
        self.assertEqual(g3, (base[0] + 8, base[1], base[2] - 8, base[3]))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2] + 8, base0[3]))
        self.assertEqual(self.srv.pane_bytes(), b"")                     # nothing reached the recorder pane
        # "Pause beyond both native repeat intervals. The next `.` is normal input."
        client.wait_table("root")
        client.send(b".")
        self.wait_file(pane1_file, b".")                                 # delivered to the ACTIVE pane once
        self.assertEqual(self.geometry(pane1), g3)                       # and nothing moved: not a fourth adjustment
        # Direction and step size from a fresh entry: ',' (8 left), Left (2 left), ',' (8 left).
        g4 = self.enter_adjust(client, b",", pane1, g3)
        self.assertEqual(g4, base)
        g5 = self.adjust(client, ARROW["Left"], pane1, g4)
        self.assertEqual(g5, (base[0] - 2, base[1], base[2] + 2, base[3]))
        g6 = self.adjust(client, b",", pane1, g5)
        self.assertEqual(g6, (base[0] - 10, base[1], base[2] + 10, base[3]))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2] - 10, base0[3]))
        self.assertEqual(self.file_bytes(pane1_file), b".")               # the members never leaked to the pane
        self.assertEqual(self.srv.pane_bytes(), b"")

    def test_vertical_resize_changes_the_active_panes_height_once_per_press(self):
        self.load(brharness.Fixture.alpha_beta(), VERTICAL_RESIZE)
        client = self.attach()
        pane = self.srv.run("split-window", "-v", "-P", "-F", "#{pane_id}", "sleep 600").stdout.strip()
        base = self.geometry(pane)                   # %1: the bottom pane, ACTIVE — (0, 12, 80, 11) on 80x24
        base0 = self.geometry("%0")                  # (0, 0, 80, 11): the divider row is %0's height + 1
        self.assertEqual((base[0], base0[0], base[2], base0[2]), (0, 0, brharness.PANE_WIDTH, brharness.PANE_WIDTH))
        self.assertEqual(base[1], base0[3] + 1)
        g1 = self.enter_adjust(client, ARROW["Up"], pane, base)          # prefix Up: -U 2 moves the divider UP
        self.assertEqual(g1, (base[0], base[1] - 2, base[2], base[3] + 2))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2], base0[3] - 2))  # the top pane gives way
        g2 = self.adjust(client, ARROW["Down"], pane, g1)                # bare Down: -D 3, a different step
        self.assertEqual(g2, (base[0], base[1] + 1, base[2], base[3] - 1))  # 12 - 2 + 3 = 13 (F5)
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2], base0[3] + 1))  # -2 then +3: 11 -> 12
        client.wait_table("root")                    # the native expiry ends the group; no stale adjustment
        self.assertEqual(self.geometry(pane), g2)
        self.assertEqual(self.srv.pane_bytes(), b"")


if __name__ == "__main__":
    unittest.main()
```

Notes on the code above: `enter()`/`enter_adjust()` refuse a client that is not in root with a message that
points at F7 — that is the guard which keeps every sequence valid. `adjust()` takes the key AFTER the caller
decided the table state; for an entry use `enter_adjust()`. Keep `ProductCase` free of anything S2/S3 would not
want (no prefix hard-coding beyond `self.km.prefix`, no assumptions about the declarations).

### Integration Points

```yaml
DATABASE: none
CONFIG: none  # the server conf is km.conf_lines (prefix + repeat-time 600); the declarations are a workspace file
ROUTES: none  # test infrastructure only; no user-facing, config or API surface changes (DOCS: none)
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_input.py            # Expected: silent (default rules: E4, E7, E9, F)
python3 -B -c "import ast,sys; ast.parse(open('tests/test_input.py').read())"   # Expected: no output
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_input.py' -v
# Expected: test_prefix_a_b_d_a_… ok, test_group_active_on_client_a_… ok,
#           test_try_it_three_adjustments_… ok, test_vertical_resize_… ok — "Ran 4 tests … OK", zero skips.
# Each test owns a fresh server (setUp); the whole module takes ≈ 8–12 s.
# Run it three times in a row — a sequence that passes only once is a timing bug, not a pass.
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_input.py' 2>&1 | tail -n 1; done
```

Failures and what they mean: `client is not in root: wait for the native expiry first` → a missing
`wait_table("root")` before an entry (F7); `did not resize … still (…)` → the key never reached the group (wrong
bytes, table name, or a window that already expired); `resized … more than once` → the dispatcher ran the command
twice (product bug, not a test bug); `@trace is 'AA', expected 'A'` → double execution; `pane bytes are b'…'` →
either a nonmember was consumed (plugin interception, BR3 violation) or a member leaked to the pane.

### Level 3: Integration Testing (System Validation)

```bash
# The whole suite (every other module must stay green; nothing in this item touches them)
python3 -B -m unittest discover -s tests -v 2>&1 | tail -n 5      # Expected: "OK" with zero failures/errors/skips
# Frozen harness untouched:
md5sum tests/brharness.py                                         # Expected: acbb3dbe685c8906cfe919110b13e748
git status --porcelain | grep -v '^.. plan/'                      # Expected: ?? tests/test_input.py (+ parallel items' files only)
# The research probes still run (they are the measured facts; a product regression shows here first):
python3 -B plan/001_fdc5bc2c748f/P1M4T1S1/research/probe_input.py | head -n 16   # Expected: every line as in notes.md F1/F2
```

### Level 4: Creative & Domain-Specific Validation (mutations — each MUST fail a named test)

Apply one mutation at a time as the LAST line of `ProductCase.load()` in a scratch copy (or by temporarily
adding it, running, then removing it by the inverse edit — never `git checkout`/`git stash`):

```python
# M1 — the member binding disappears: bare b is a nonmember -> test_prefix_a_b_d_a_… fails at wait_trace("AB")
self.srv.run("unbind-key", "-T", "alpha", "b")
# M2 — the dispatcher injects the key twice (double execution): both two-client tests fail at wait_trace("A")
self.srv.run("bind-key", "-T", "prefix", "a", "switch-client", "-T", "alpha", "\\;",
             "send-keys", "-K", "\\;", "send-keys", "-K", "\\;", "refresh-client")
# M3 — '.' is no longer a member: the third 'Try it' press is plain input -> test_try_it_three_adjustments_…
#      fails in adjust() ("did not resize") and test_vertical_resize_… is unaffected (different table)
self.srv.run("unbind-key", "-T", "resize-repeat", ".")
# M4 (sanity, must still PASS): a doubled member command is caught by the exact deltas —
#      bind-key -r -T resize-repeat . 'resize-pane -R 8 \; resize-pane -R 8' → g3 would be left +16: the
#      assertion (base[0] + 8, …) fails. Run once to see the exact-tuple assertion do its job.
```

Expected: `Ran 4 tests`, `FAILED (failures=1)` (or 2 for M2) with the named test in the output, every time; then
remove the line and get `OK` again.

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check tests/test_input.py` silent
- [ ] `python3 -B -m unittest discover -s tests -p 'test_input.py' -v` → `Ran 4 tests … OK`, zero skips, three consecutive runs
- [ ] Full suite `python3 -B -m unittest discover -s tests -v` → OK
- [ ] `md5sum tests/brharness.py` → `acbb3dbe685c8906cfe919110b13e748` (untouched)

### Feature Validation

- [ ] All five Success Criteria bullets met exactly (trace sequences, pane bytes, geometry deltas, per-client tables)
- [ ] Every assertion reads an observable (trace, tables, pane bytes, geometry, recorder file) — none parses `list-keys` output
- [ ] Level 4 mutations M1–M3 each fail a named test; M4 shows the exact-delta assertion catching a doubled command
- [ ] No fixed `time.sleep` anywhere in the module (must-not windows are `assertFalse(wait_until(...))`)

### Code Quality Validation

- [ ] ProductCase mirrors ControlCase's helper names; module docstring cites PRD/SPEC/research like test_control.py
- [ ] Only `tests/test_input.py` added; no edit to brharness.py, the product, README/PRD/SPEC or other tests
- [ ] No `tests/__init__.py`; no `__pycache__` left (run with `-B`); no stray probe files outside `plan/…/research/`
- [ ] Every entry starts from root (`enter()`/`enter_adjust()` assert it) — the module never relies on F7's edge case

### Documentation & Deployment

- [ ] No README/PRD/SPEC change (DOCS: none in the work item); the 'Try it' evidence is the passing test itself
- [ ] Nothing new to configure: no options, aliases or hooks beyond what the product installs

---

## Anti-Patterns to Avoid

- ❌ Don't assert binding text (`list-keys`) as the proof of BR2/BR3 — geometry, trace, tables and pane bytes are the evidence
- ❌ Don't edit `tests/brharness.py` to add a resize fixture — the fixtures are module constants (the file is frozen)
- ❌ Don't send key NAMES (`send("Left")`) — send the arrow bytes from `ARROW`
- ❌ Don't press the prefix while a group is active and call the result an entry (F7) — `wait_table("root")` first
- ❌ Don't take geometry baselines before `attach()` or compare absolute numbers — base-relative tuples only
- ❌ Don't `time.sleep` to wait for a resize or an expiry — bounded `wait_until`, and `assertFalse(wait_until(...))` for must-not
- ❌ Don't use the same @trace marker for two clients' scenarios — the counter is global (F11)
- ❌ Don't write PRPs for S2/S3 here; they append to this module in their own sessions

---

**Confidence Score**: 9/10 — every expected value was measured on the real product (notes.md F1–F12), the harness is
frozen and its API is enumerated, and the module code is complete. The residual risk is the parallel P1.M3 items
changing the entry's behaviour between research and implementation; `load()`'s `list-keys -T` precondition turns
that into an immediate, legible failure rather than a mysterious one.
