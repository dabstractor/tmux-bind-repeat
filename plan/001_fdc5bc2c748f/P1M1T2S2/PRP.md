# PRP P1.M1.T2.S2 — Control: expiry, initial vs repeat intervals incl. zero, root shortcut (extends tests/test_control.py)

name: "PRP P1.M1.T2.S2 — Hand-written native control: expiry, initial vs repeat intervals incl. zero, root shortcut"
description: |
Test infrastructure only. EXTENDS the S1 file tests/test_control.py (no new file, no harness change, no product
code) with two parametrized test families over (initial-repeat-time, repeat-time) in
{(600,600),(0,600),(600,0),(0,0),(150,600),(600,150)}, each pair pinned IN THE FIXTURE CONF via
`Fixture.alpha_beta(repeat_ms=R, initial_ms=I)` / `Fixture.second_keymap(repeat_ms=R, initial_ms=I)`, one fresh
server per pair. Family A (alpha/beta): the entry always runs exactly once; repeat-time 0 → the table is root
right after the entry key and a bare member reaches the pane; otherwise the window after the entry key, after a
DIFFERENT member and after the SAME key is measured with a monotonic clock started before `send()` and must land in
[expected, expected + 0.30 s] where expected follows the native rule measured on tmux 3.8a (research/notes.md):
same key → repeat-time, any other member → initial-repeat-time (0 → repeat-time). After expiry a bare member reaches
the pane with the trace unchanged. Family B (second keymap): a root shortcut during an active group fires once,
leaves the pane untouched and resets to root. Every pair prints one `[br4-timing]` line with the observed
windows and the tmux version — the evidence P1.M5.T2.S1 collects per version.

## Goal

**Feature Goal**: Turn BR4 ("Honor native `initial-repeat-time` and `repeat-time`, including zero; never change those options. Do not reset a subsequent table on expiry" — evidence: "Compare against a hand-written native control group") into an executable native oracle on the isolated harness: for every interval pair the exact windows tmux itself grants after the entry key, after a second member and after a repeated key, the zero-repeat degenerate case, expiry without a stale reset, and a root shortcut during an active group — all observed through `@trace`, the client key table, pane bytes and measured time, never through binding text.

**Deliverable**: modifications to `tests/test_control.py` ONLY: module constant `INTERVAL_CASES`, `MARGIN_S`, pure function `native_window_ms(initial_ms, repeat_ms, same_key=False)`, three NEW `ControlCase` methods (`version()`, `enter_to_root(key, table)`, `member_to_root(key, table)`, `assert_window(elapsed, expected_s, label)`), two generated test families `IntervalControlTests` (6 methods `test_intervals_initial_<I>_repeat_<R>`) and `RootShortcutDuringRepeatTests` (6 methods `test_root_shortcut_initial_<I>_repeat_<R>`), and `import time`. The S1 surface (`ESCAPED_SEPARATOR`, `member_argv`, `dispatcher_argv`, `bind_control_pairs`, `ControlCase.start/table/press/enter/wait_trace/wait_pane`, the three S1 tests) stays byte-for-byte intact.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_control.py' -v` → `Ran 15 tests … OK`, zero skips, three consecutive runs, and 12 `[br4-timing]` lines on stdout carrying `tmux=3.8a`; the full suite `python3 -B -m unittest discover -s tests -p 'test_*.py'` stays green; `md5sum tests/brharness.py` identical before/after; `git status --porcelain | grep -v '^.. plan/'` shows only `tests/test_control.py`; leak count 0 before and after; `grep -c 'time\.sleep\|list-keys\|snapshot' tests/test_control.py` → 0; a scratch-copy mutation of `native_window_ms` FAILS the 150/600 pairs.

## User Persona

**Target User**: P1.M4.T3.S1 (generated pair vs hand-written pair across delays; timeout; no stale reset — imports `ControlCase`, `native_window_ms`, `INTERVAL_CASES`, `enter_to_root`/`member_to_root` to compare the product's observed windows with the control's on another server); P1.M5.T2.S1 (version/OS matrix — greps the `[br4-timing]` lines as evidence); P1.M5.T3.S1 (README — must document that on 3.8a a *different* member key is governed by `initial-repeat-time`, not `repeat-time`); P1.M4.T1.S2 (prefix during repeat).

**Use Case**: `python3 -B -m unittest discover -s tests -p 'test_control.py' -v` from the repo root inside the user's live tmux server, with no effect on it; ~15 s.

**User Journey**: (1) each generated test method gets its own `ControlCase.setUp` (private Workspace + Server) because the intervals live in the server conf; (2) `start(km)` starts the recorder with the fixture's conf lines (prefix + `set -g initial-repeat-time I` + `set -g repeat-time R`), installs the S1 hand-written pairs, attaches one real PTY client; (3) keys go through the PTY; windows are measured with `time.monotonic()` started BEFORE `send()` and ended when `wait_table("root")` returns; (4) `[br4-timing]` lines are printed for the matrix; (5) LIFO cleanup closes the client, then the server, then the workspace.

**Pain Points Addressed**: nobody has stated, with evidence, which of the two options governs the second (different) member key — the item text says only "wait_table('root') succeeds after >= the configured interval"; the probe shows it is `initial-repeat-time` again (so (600,150) keeps a group open for 600 ms after a direction change, while only a re-press of the same key gets 150 ms). Also `wait_table()`'s own clock starts too late for a lower bound (0.596 s measured for a 600 ms window) — a naive implementation of the item's "measure elapsed within [interval, interval+margin]" would fail on the lower bound.

## Why

- **Business value**: BR4's release evidence is a comparison against a hand-written native control; this item is the timing half of that control (S1 is the counting half). Without it, P1.M4.T3.S1 has no reference numbers and the README cannot state the real window rule.
- **Integration**: consumes S1's `ControlCase` + `bind_control_pairs` (file landed), S4's `Fixture`/`Keymap` (`repeat_ms`/`initial_ms` → conf lines; landed), S3's `PtyClient.wait_table`/`wait_until`. Produces `native_window_ms`, `INTERVAL_CASES`, the timing helpers and the `[br4-timing]` output format for P1.M4.T3.S1 and P1.M5.T2.S1. Touches nothing else.
- **Problems solved**: (a) makes "including zero" testable behaviourally (bare member reaches the pane, even the same key does not repeat) instead of by a timing lower bound of 0; (b) pins the clock rule that makes `elapsed >= interval` true; (c) gives the matrix machine-readable evidence per tmux version.

## What

1. **Parametrization**: `INTERVAL_CASES = ((600, 600), (0, 600), (600, 0), (0, 0), (150, 600), (600, 150))`; the pair is set in the FIXTURE conf only (`Fixture.alpha_beta(repeat_ms=R, initial_ms=I)` → `set -g initial-repeat-time I`, `set -g repeat-time R`); the test never runs `set-option` itself and never touches these options anywhere else (BR4 "never change those options").
2. **Native oracle** `native_window_ms(initial_ms, repeat_ms, same_key=False)` (pure, importable by P1.M4.T3.S1): `repeat_ms == 0` → 0 (no window at all); `same_key` → `repeat_ms`; otherwise `repeat_ms if initial_ms == 0 else initial_ms`. Measured on tmux 3.8a (research/notes.md §1): a DIFFERENT member key inside the window resets the timer with the first-key interval; the SAME key pressed again inside the window resets it with `repeat-time`.
3. **Family A — `IntervalControlTests.test_intervals_initial_<I>_repeat_<R>`** on `Fixture.alpha_beta` (prefix C-b; alpha {a,b}; beta {d}); trace accumulates across the steps, the expected strings below are exact:
   - **repeat == 0** (both (600,0) and (0,0)): prefix, `a` → `wait_trace("A")` (exactly once); `wait_table("root")` returns promptly (the client is never observed in alpha: the switch and the reset happen in one key event); `table() == "root"`; bare `b` → `wait_pane(b"b")`, trace still `"A"`, table root (no active group). Second entry: prefix, `a` → `wait_trace("AA")`, table root; bare `a` again (the SAME key) → `wait_pane(b"ba")`, trace still `"AA"` (even same-key repeat is off). Print `[br4-timing] tmux=3.8a initial=I repeat=R no-window entry_to_root=<s>`.
   - **repeat > 0**: `t_entry = enter_to_root("a", "alpha")` → `wait_trace("A")`, `assert_window(t_entry, native_window_ms(I, R), "entry")`; bare `b` after the expiry → `wait_pane(b"b")`, trace `"A"`, table root (BR4: no stale reset — the pane gets the key, the trace does not move); second entry then `t_member = member_to_root("b", "alpha")` immediately after `wait_table("alpha")` → `wait_trace("AAB")`, `assert_window(t_member, native_window_ms(I, R), "member")`; bare `b` after that expiry → `wait_pane(b"bb")`, trace `"AAB"`; third entry then `t_same = member_to_root("a", "alpha")` → `wait_trace("AABAA")`, `assert_window(t_same, native_window_ms(I, R, same_key=True), "same key")`; bare `b` after that expiry → `wait_pane(b"bbb")`, trace `"AABAA"`, table root (final pane `b"bbb"`). Print `[br4-timing] tmux=3.8a initial=I repeat=R entry=<s> member=<s> same_key=<s>`.
   - Expected per pair: (600,600) → 0.60/0.60/0.60; (0,600) → 0.60/0.60/0.60 (initial 0 → repeat-time); (150,600) → 0.15/0.15/**0.60**; (600,150) → 0.60/0.60/**0.15** (all in seconds, each within `MARGIN_S = 0.30` above).
4. **Family B — `RootShortcutDuringRepeatTests.test_root_shortcut_initial_<I>_repeat_<R>`** on `Fixture.second_keymap` (prefix C-a; gamma {f,g}; delta {h}; root shortcut `r → R` from the fixture conf):
   - **repeat > 0**: prefix, `f` → `wait_table("gamma")`, `wait_trace("F")`; `press("g", "gamma")` right away → `wait_trace("FG")`; bare `r` (nonmember of gamma, bound in root) → `wait_table("root")`, `wait_trace("FGR")` (fires exactly once), `pane_bytes() == b""` (nothing reached the pane), `table() == "root"` (reset); bare `g` after the reset → `wait_pane(b"g")`, trace still `"FGR"` (plain text, no re-entry).
   - **repeat == 0**: prefix, `f` → `wait_trace("F")`, `table() == "root"` (no active group to be "during"); bare `r` from root → `wait_trace("FR")`, pane `b""`; bare `g` → `wait_pane(b"g")`, trace `"FR"`.
5. **Timing output for P1.M5.T2.S1**: one `print()` per generated test with the prefix `[br4-timing]` (stable format above), version from `version()` = `self.srv.run("display-message", "-p", "#{version}").stdout.strip()` (→ `3.8a` on this host; verified). unittest shows stdout live (no `-b`), so the matrix run captures the lines from the `-v` transcript.
6. **Everything asserted through counters, key table, pane bytes and measured time** — no `list-keys`, no `snapshot`, no `show-messages`, no `time.sleep`, no fixed waits (the window is observed by `wait_table("root")`, bounded by `OBSERVE_TIMEOUT` = 5 s).
7. **Out of scope**: two clients, prefix during repeat, copy mode, the real product, any change to `tests/brharness.py`, fixture or harness (P1.M4.T1.S1/S2, P1.M4.T3.S1). No docs (the README rule text is P1.M5.T3.S1's; report the finding in your result).

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_control.py' -v` → `Ran 15 tests`, `OK`, no `skipped`, three consecutive runs; S1's three test names unchanged and passing.
- [ ] Each of the 12 generated methods is listed by name in `-v` output and passes; 12 `[br4-timing]` lines printed, each containing `tmux=3.8a` on this host.
- [ ] (600,600) and (0,600): entry, member and same-key windows all in [0.60, 0.90] s. (150,600): entry and member in [0.15, 0.45], same key in [0.60, 0.90]. (600,150): entry and member in [0.60, 0.90], same key in [0.15, 0.45].
- [ ] (600,0) and (0,0): entry `A` once, root right after, bare `b` → pane `b"b"`, second entry `AA`, bare `a` again → pane `b"ba"`, trace never beyond `AA`.
- [ ] After every expiry a bare member reaches the pane and the trace is unchanged; final pane `b"bbb"` for repeat > 0 (`b"ba"` for repeat == 0).
- [ ] Family B: `FGR` once with pane `b""` and table root, then bare `g` → pane `b"g"` (repeat > 0); `FR` / pane `b"g"` (repeat == 0).
- [ ] `grep -c 'time\.sleep\|list-keys\|snapshot\|set-option' tests/test_control.py` → 0; `md5sum tests/brharness.py` unchanged; only `tests/test_control.py` modified; leak count 0.
- [ ] `PYTHONPATH=tests python3 -c "from test_control import ControlCase, native_window_ms, INTERVAL_CASES, MARGIN_S; assert [native_window_ms(i, r, s) for i, r in INTERVAL_CASES for s in (False, True)] == [600,600,600,600,0,0,0,0,150,600,600,150]; print('oracle ok')"` → `oracle ok`.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes: the S1 surface to extend is specified verbatim (and the file exists), the fixture keyword signature and the exact conf lines it emits were read from `tests/brharness.py`, every expected window and trace string was measured on this harness and tmux 3.8a during research (`research/notes.md`, three probe scripts + logs), the clock rule that makes the lower bound hold is stated with numbers, and a near-complete code sketch is given. The only external dependency is S1's `tests/test_control.py` being present with the contract — there is a one-command preflight and the instruction is to STOP if it fails.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: tests/test_control.py
  why: THE FILE THIS ITEM EXTENDS (S1 landed). Read it whole. Keep intact: ESCAPED_SEPARATOR, member_argv,
       dispatcher_argv (13-element argv, separators are the argv element "\\;"), bind_control_pairs(srv, km),
       ControlCase.setUp/start(km)/table()/press(key, table)/enter(key, table)/wait_trace(expected)/wait_pane(expected),
       EntryOnceMemberRepeatNonmemberTests (2 tests), DispatcherSeparatorTests (1 test). start(km) starts the
       recorder with km.conf_lines, installs the pairs, asserts trace()=="" and pane_bytes()==b"", attaches ONE
       client and asserts it is in root — works unchanged for repeat_ms=0 fixtures.
  pattern: append new imports/constants/functions ABOVE the S1 test classes or at the end; add the new
       ControlCase methods directly after wait_pane; never edit an existing line of S1 code.
  gotcha: wait_trace() fails fast once len(trace) >= len(expected) — so always pass the FULL accumulated trace
       ("AAB", "AABAA"), never a suffix; wait_table(name) returns at once if the client already is in `name`.
- file: plan/001_fdc5bc2c748f/P1M1T2S1/PRP.md
  why: CONTRACT for the base (What §1–§7, "Data models and structure", Integration Points). S2 is named there
       as the item that "adds expiry/interval tests on ControlCase"; P1.M4 imports the names listed above.
  gotcha: S1 forbids list-keys/snapshot/time.sleep and any change to brharness.py — the same rules bind S2.
- file: plan/001_fdc5bc2c748f/P1M1T2S2/research/notes.md   (+ probe_expiry.py, probe_repeat_window.py,
       probe_member_reset.py and their .log files — rerunnable with PYTHONPATH=<repo>/tests)
  why: §1 the measured table (every window per pair, same vs different key, the decisive reset check), §2 the
       clock rule and margin, §3 root-shortcut observations, §4 fixture/version facts. These numbers ARE the
       expected values of Family A/B.
  critical: a DIFFERENT member key inside the window gets initial-repeat-time again; only the SAME key gets
       repeat-time; repeat-time 0 kills the window even when initial-repeat-time is 600.
- file: tests/brharness.py   (lines 898–965: Keymap, Fixture; 730–756: PtyClient.wait_table; 213: wait_until)
  why: Keymap.conf_lines emits ("set -g prefix C-b", "set -g initial-repeat-time I", "set -g repeat-time R", *root
       binds) — the intervals are pinned by the fixture, exactly as the item demands; Fixture.alpha_beta/second_keymap
       are keyword-only (repeat_ms=REPEAT_MS, initial_ms=None) and initial_ms=None means "same as repeat_ms", so
       ALWAYS pass both. wait_table(name, timeout=OBSERVE_TIMEOUT=5.0) polls every POLL_INTERVAL=0.01 s through
       one tmux CLI call (~8 ms) and returns the elapsed time OF ITS OWN CALL.
  pattern: Server.run(...) returns a CompletedProcess (.stdout); display-message -p '#{version}' → "3.8a\n".
  gotcha: DO NOT MODIFY (md5 before/after); do not spawn tmux yourself; $TMUX is stripped from the child env.
- file: plan/001_fdc5bc2c748f/architecture/external_deps.md  (rows initial-repeat-time / repeat-time / switch-client)
  why: man-page facts: "If initial-repeat-time is zero, repeat-time is used for the first key press"; repeat-time
       default 500; switch-client -T: "After that key, the client is returned to its default key table".
- file: plan/001_fdc5bc2c748f/architecture/harness_design.md  (lines 30, 44)
  why: "wait_table(name) for entry/timeout transitions (wait for actual expiry past the configured interval =
       table == root after repeat-time + margin, observed by polling, not by sleeping a guess)"; "Waits are
       relative to the configured interval with a margin and an upper bound (>= 5 s)".
- url: https://man.openbsd.org/tmux.1#initial-repeat-time
  why: exact wording of both options (quoted above) — the control must honor them and never set them.
- url: https://man.openbsd.org/tmux.1#switch-client
  why: "-T table: the next key will be looked up using key-table. After that key, the client is returned to its
       default key table" — why an expired or zero-window group ends in root with no further action.
- url: https://man.openbsd.org/tmux.1#bind-key
  why: "-r: the key may repeat, see the repeat-time option" — the member binding S1 installs with -r.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, unittest, stdlib only)
PRD.md  README.md  SPEC.md  .gitignore
tests/
  brharness.py       # S1–S4 COMPLETE — Workspace, Server, PtyClient, wait_until, Keymap, Fixture (read-only for this item)
  test_isolation.py  test_server.py  test_client.py  test_fixtures.py   # green
  test_control.py    # S1 LANDED: ESCAPED_SEPARATOR, member_argv, dispatcher_argv, bind_control_pairs, ControlCase,
                     #   EntryOnceMemberRepeatNonmemberTests, DispatcherSeparatorTests  ← EXTEND (this item)
plan/001_fdc5bc2c748f/P1M1T2S2/research/   # this item's probes + logs + notes.md
# no product code yet (P1.M2+)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
tests/
  test_control.py    # MODIFIED: + import time; + INTERVAL_CASES, MARGIN_S, native_window_ms(); ControlCase gains
                     #   version(), enter_to_root(), member_to_root(), assert_window(); + IntervalControlTests (6
                     #   generated methods), RootShortcutDuringRepeatTests (6 generated methods). Nothing else.
  brharness.py       # UNCHANGED (md5 identical)
```

### Known Gotchas of our Codebase & Library Quirks

```python
# CRITICAL (clock): PtyClient.wait_table() measures ITS OWN call. After wait_table("alpha") (~5–15 ms) its
#   elapsed is BELOW the interval (0.596 s for a 600 ms window) and "elapsed >= interval" fails. Start
#   time.monotonic() BEFORE client.send(key) and stop after wait_table("root") returns: observed +2…+16 ms.
# CRITICAL (oracle): on tmux 3.8a a DIFFERENT member key pressed inside the window RESETS the timer with
#   initial-repeat-time (0 -> repeat-time); only the SAME key pressed again gets repeat-time. So (600,150):
#   entry 0.60, different member 0.60, same key 0.15; (150,600): 0.15, 0.15, 0.60. Proven by waiting 0.30 s
#   inside a 600 ms window before pressing `b` (0.611 s after `b`, not 0.30 and not 0.15) — research/notes.md.
# CRITICAL (zero): repeat-time 0 leaves the client in root right after the entry key (switch + reset in ONE key
#   event: a separate CLI poll never sees alpha). Assert behaviourally (entry once, bare b -> pane), never with a
#   timing lower bound, and never wait_table("alpha") for those pairs — it times out after 5 s.
# GOTCHA: always pass BOTH repeat_ms and initial_ms to the fixture (initial_ms=None means "same as repeat_ms").
# GOTCHA: 150 ms budget for (150,600): entry wait_table ≈ 3–8 ms + wait_trace ≈ 8 ms; press the second member
#   right after wait_table("alpha") (≈130 ms margin); verify the trace afterwards, not before the press.
# GOTCHA: trace() accumulates across the whole method (A, AA, AAB, AABA, AABAA); wait_trace() compares the FULL
#   string and fails fast on overshoot — pass the complete expected string each time.
# GOTCHA: wait_table("root") after an expiry is the bounded observer (OBSERVE_TIMEOUT 5 s) — no sleep needed; the
#   window never exceeds 0.9 s in these cases.
# GOTCHA: one fresh server per pair (options live in the conf): generate one test method per pair (setattr at
#   module level) so unittest runs setUp per pair and -v lists each pair by name.
# GOTCHA: unittest prints stdout live unless -b/-B buffering is requested; do NOT pass -b in the validation
#   commands — the [br4-timing] lines are the deliverable for P1.M5.T2.S1.
# GOTCHA: no tests/__init__.py, no pyflakes (broken here), ruff 0.14.13 at ~/.local/bin with default rules only.
# DEPENDENCY: S1's tests/test_control.py must expose ControlCase + the three S1 tests. Preflight below; if the
#   names are missing: STOP and report "blocked on P1.M1.T2.S1" — do not re-implement S1 here.
```

## Implementation Blueprint

### Data models and structure

```python
# tests/test_control.py — what S2 ADDS (everything else in the file is S1's and stays intact)
import time                                   # new import (S1 imports unittest and brharness only)

INTERVAL_CASES = ((600, 600), (0, 600), (600, 0), (0, 0), (150, 600), (600, 150))   # (initial_ms, repeat_ms)
MARGIN_S = 0.30                               # upper slack on every measured window (observed overshoot < 0.02 s)

def native_window_ms(initial_ms, repeat_ms, same_key=False) -> int   # the oracle (rule in What §2)

class ControlCase(unittest.TestCase):         # S1's class, extended with NEW methods only
    def version(self) -> str                 # srv.run("display-message", "-p", "#{version}").stdout.strip()
    def enter_to_root(self, key, table) -> float   # prefix + key, clock from before send(key) until root
    def member_to_root(self, key, table) -> float  # key inside the window, clock from before send(key) until root
    def assert_window(self, elapsed, expected_ms, label)  # expected_ms/1000 <= elapsed <= expected_ms/1000 + MARGIN_S

class IntervalControlTests(ControlCase):      # 6 generated: test_intervals_initial_<I>_repeat_<R>   (Family A)
class RootShortcutDuringRepeatTests(ControlCase):  # 6 generated: test_root_shortcut_initial_<I>_repeat_<R> (Family B)
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
  - RUN: PYTHONPATH=tests python3 -c "from test_control import ControlCase, bind_control_pairs, member_argv, dispatcher_argv, ESCAPED_SEPARATOR as S; assert S == '\\;' and len(dispatcher_argv('a','alpha')) == 13; print('S1 ok')"
    IF ImportError/AssertionError: STOP — report "blocked on P1.M1.T2.S1".
  - RUN: python3 -B -m unittest discover -s tests -p 'test_control.py' -v 2>&1 | tail -3     # baseline: Ran 3 tests, OK
  - RUN: PYTHONPATH=tests python3 -c "import brharness as b; print(b.Fixture.alpha_beta(repeat_ms=0, initial_ms=600).conf_lines)"
    EXPECT ('set -g prefix C-b', 'set -g initial-repeat-time 600', 'set -g repeat-time 0')
  - RUN: md5sum tests/brharness.py; grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l   # record both

Task 1: ADD the oracle + constants (module level, after ESCAPED_SEPARATOR or right before the S1 test classes)
  - IMPLEMENT: import time; INTERVAL_CASES; MARGIN_S = 0.30; native_window_ms (code under "Implementation Patterns")
  - RUN: PYTHONPATH=tests python3 -c "from test_control import native_window_ms as w, INTERVAL_CASES as C; assert [w(i, r, s) for i, r in C for s in (False, True)] == [600,600,600,600,0,0,0,0,150,600,600,150]; print('oracle ok')"

Task 2: EXTEND ControlCase with version(), enter_to_root(), member_to_root(), assert_window() — insert right
        after wait_pane(); do not touch existing methods
  - RUN: ruff check tests/test_control.py && python3 -B -m unittest discover -s tests -p 'test_control.py' 2>&1 | tail -1   # still 3 tests OK

Task 3: ADD Family A — IntervalControlTests via the _interval_test factory + setattr loop (per What §3)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_control.py' -v 2>&1 | grep -E 'intervals_|^Ran|^OK|^FAIL|br4-timing'   # 6 pass, 6 lines

Task 4: ADD Family B — RootShortcutDuringRepeatTests via the _root_shortcut_test factory + setattr loop (per What §4)
  - RUN: same command   # 12 generated tests pass; Ran 15 tests, OK; 12 [br4-timing] lines

Task 5: VALIDATE (levels 1–4 under "Validation Loop") — three reruns, full suite, leak count, md5, git status, mutation
  - DO NOT: touch tests/brharness.py, other test files, any plan/ file, PRD.md/SPEC.md; do not add docs
```

### Implementation Patterns & Key Details

```python
def native_window_ms(initial_ms, repeat_ms, same_key=False):
    """The window (ms) tmux grants after a member press — measured on 3.8a (P1M1T2S2/research/notes.md §1):
    repeat-time 0 -> no window at all; the SAME key pressed again inside the window -> repeat-time; any other
    member -> initial-repeat-time (0 -> repeat-time). BR4: the product must honor exactly this."""
    if repeat_ms == 0:
        return 0
    if same_key:
        return repeat_ms
    return repeat_ms if initial_ms == 0 else initial_ms


# --- ControlCase additions (after wait_pane) -------------------------------------------------------
    def version(self):
        """The server's tmux version ('3.8a' on this host) — recorded on every [br4-timing] line."""
        return self.srv.run("display-message", "-p", "#{version}").stdout.strip()

    def enter_to_root(self, key, table):
        """prefix + key, then the native expiry: seconds from JUST BEFORE the key is sent until the client is
        back in root. wait_table()'s own clock starts too late for a lower bound (research/notes.md §2)."""
        self.press(self.km.prefix, "prefix")
        started = time.monotonic()
        self.client.send(key)
        self.client.wait_table(table)         # the entry happened (repeat > 0 only)
        self.client.wait_table("root")        # bounded by OBSERVE_TIMEOUT: the native timer ends the wait
        return time.monotonic() - started

    def member_to_root(self, key, table):
        """A member key pressed INSIDE the window (the client is in `table`), then the native expiry."""
        started = time.monotonic()
        self.client.send(key)
        self.client.wait_table(table)         # at once: already in the group — proves nothing on its own
        self.client.wait_table("root")        # the window running from THIS press
        return time.monotonic() - started

    def assert_window(self, elapsed, expected_ms, label):
        low = expected_ms / 1000.0
        self.assertTrue(
            low <= elapsed <= low + MARGIN_S,
            "%s window %.3fs outside [%.3f, %.3f] (tmux %s)" % (label, elapsed, low, low + MARGIN_S, self.version()),
        )


# --- Family A -------------------------------------------------------------------------------------
def _interval_test(initial_ms, repeat_ms):
    def test(self):
        self.start(brharness.Fixture.alpha_beta(repeat_ms=repeat_ms, initial_ms=initial_ms))
        expected = native_window_ms(initial_ms, repeat_ms)          # the first-key window (0 -> no window)
        if repeat_ms == 0:
            # (600,0) and (0,0): the entry runs exactly once and the table is root right after the key —
            # switch-client and the reset happen in one key event, so a poll never sees alpha.
            self.press(self.km.prefix, "prefix")
            started = time.monotonic()
            self.client.send("a")
            self.wait_trace("A")                                     # exactly once ('AA' fails)
            to_root = self.client.wait_table("root")                # prompt: ~5 ms on 3.8a
            self.assertEqual(self.table(), "root")
            self.press("b", "root")                                  # no active group: a bare member is text
            self.wait_pane(b"b")
            self.wait_trace("A")                                     # unchanged
            self.press(self.km.prefix, "prefix")
            self.client.send("a")
            self.wait_trace("AA")
            self.assertEqual(self.table(), "root")
            self.client.send("a")                                    # the SAME key again: still no repeat
            self.wait_pane(b"ba")
            self.wait_trace("AA")
            print("[br4-timing] tmux=%s initial=%d repeat=%d no-window entry_to_root=%.3f"
                  % (self.version(), initial_ms, repeat_ms, to_root))
            return
        # window after the entry key (initial-repeat-time; 0 -> repeat-time)
        t_entry = self.enter_to_root("a", "alpha")
        self.wait_trace("A")
        self.assert_window(t_entry, expected, "entry")
        self.client.send("b")                                        # after the expiry: plain text, no stale reset
        self.wait_pane(b"b")
        self.wait_trace("A")
        self.assertEqual(self.table(), "root")
        # a DIFFERENT member inside the window: the timer restarts with the FIRST-key interval
        self.press(self.km.prefix, "prefix")
        self.client.send("a")
        self.client.wait_table("alpha")
        t_member = self.member_to_root("b", "alpha")                 # press b at once (150 ms budget)
        self.wait_trace("AAB")
        self.assert_window(t_member, expected, "member")
        self.client.send("b")
        self.wait_pane(b"bb")
        self.wait_trace("AAB")
        # the SAME key inside the window: repeat-time
        self.press(self.km.prefix, "prefix")
        self.client.send("a")
        self.client.wait_table("alpha")
        t_same = self.member_to_root("a", "alpha")
        self.wait_trace("AABAA")
        self.assert_window(t_same, native_window_ms(initial_ms, repeat_ms, same_key=True), "same key")
        self.client.send("b")                                        # after that expiry: text again
        self.wait_pane(b"bbb")
        self.wait_trace("AABAA")
        self.assertEqual(self.table(), "root")
        print("[br4-timing] tmux=%s initial=%d repeat=%d entry=%.3f member=%.3f same_key=%.3f"
              % (self.version(), initial_ms, repeat_ms, t_entry, t_member, t_same))
    test.__name__ = "test_intervals_initial_%d_repeat_%d" % (initial_ms, repeat_ms)
    test.__doc__ = "alpha_beta with initial-repeat-time %d / repeat-time %d (BR4)" % (initial_ms, repeat_ms)
    return test


class IntervalControlTests(ControlCase):
    """BR4: native expiry and the two intervals incl. zero, one fresh server per pair (conf-pinned)."""

for _initial, _repeat in INTERVAL_CASES:                              # one test method per pair -> setUp per pair
    setattr(IntervalControlTests, "test_intervals_initial_%d_repeat_%d" % (_initial, _repeat),
            _interval_test(_initial, _repeat))


# --- Family B -------------------------------------------------------------------------------------
def _root_shortcut_test(initial_ms, repeat_ms):
    def test(self):
        self.start(brharness.Fixture.second_keymap(repeat_ms=repeat_ms, initial_ms=initial_ms))  # root r -> R
        self.press(self.km.prefix, "prefix")
        self.client.send("f")
        if repeat_ms:                                                # an ACTIVE group exists
            self.client.wait_table("gamma")
            self.wait_trace("F")
            self.press("g", "gamma")                                 # inside the window, at once
            self.wait_trace("FG")
            expected = "FGR"
        else:                                                        # no window: the entry already left us in root
            self.wait_trace("F")
            self.assertEqual(self.table(), "root")
            expected = "FR"
        self.press("r", "root")                                      # bare r: nonmember of gamma, bound in root
        self.wait_trace(expected)                                    # fires exactly once, resets to root
        self.assertEqual(self.srv.pane_bytes(), b"")                 # and nothing reached the pane
        self.press("g", "root")                                      # after the reset a bare member is plain text
        self.wait_pane(b"g")
        self.wait_trace(expected)
        self.assertEqual(self.table(), "root")
    test.__name__ = "test_root_shortcut_initial_%d_repeat_%d" % (initial_ms, repeat_ms)
    return test


class RootShortcutDuringRepeatTests(ControlCase):
    """BR3/BR4: a root shortcut during an active group fires once and resets to root; with repeat-time 0
    there is no active group and the shortcut fires from root."""

for _initial, _repeat in INTERVAL_CASES:
    setattr(RootShortcutDuringRepeatTests, "test_root_shortcut_initial_%d_repeat_%d" % (_initial, _repeat),
            _root_shortcut_test(_initial, _repeat))
```

**Why these shapes**: the clock is started before `send()` because that is the only instant guaranteed to precede tmux's timer; the final `pane_bytes()` equality (`b"bbb"`, `b"ba"`) proves that nothing but the intended bare keys ever reached the pane and that no entry or member ran twice; `wait_table("root")` is both the observer and the bound (the native timer ends it; 5 s would signal a broken window); zero-repeat is proven by the pane receiving the bare member (a 600 ms window would have swallowed it into `@trace`), not by a timing lower bound of 0.

### Integration Points

```yaml
CONFIG: none (the intervals are the FIXTURE's conf lines; the test never runs set-option)   # BR4 "never change those options"
DATABASE: none
HARNESS: none — tests/brharness.py byte-identical (md5 before/after)
CONTRACT (importable from sibling test modules under `unittest discover -s tests`; P1.M4.T3.S1 and P1.M5.T2.S1 consume):
  - test_control.INTERVAL_CASES / MARGIN_S / native_window_ms(initial_ms, repeat_ms, same_key=False)
  - test_control.ControlCase.version() / enter_to_root(key, table) / member_to_root(key, table) / assert_window(elapsed, expected_ms, label)
  - stdout line format: "[br4-timing] tmux=<version> initial=<I> repeat=<R> entry=<s> member=<s> same_key=<s>" and
    "[br4-timing] tmux=<version> initial=<I> repeat=<R> no-window entry_to_root=<s>"   (12 lines per run)
  - S1 names and tests unchanged: ESCAPED_SEPARATOR, member_argv, dispatcher_argv, bind_control_pairs,
    ControlCase.start/table/press/enter/wait_trace/wait_pane, the three S1 test methods
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_control.py                                   # expected: All checks passed!  (do NOT use pyflakes)
python3 -B -c "import ast; ast.parse(open('tests/test_control.py').read())"   # expected: no output
grep -c 'time\.sleep\|list-keys\|snapshot\|set-option' tests/test_control.py   # expected: 0
md5sum tests/brharness.py                                          # identical to Task 0
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_control.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR|br4-timing'
# expected: 15 test lines … ok (3 S1 + 6 intervals_initial_* + 6 root_shortcut_*), 12 "[br4-timing] … tmux=3.8a" lines, Ran 15 tests, OK
PYTHONPATH=tests python3 -c "from test_control import ControlCase, native_window_ms, INTERVAL_CASES, MARGIN_S; assert [native_window_ms(i, r, s) for i, r in INTERVAL_CASES for s in (False, True)] == [600,600,600,600,0,0,0,0,150,600,600,150] and MARGIN_S == 0.30 and all(callable(getattr(ControlCase, n)) for n in ('version','enter_to_root','member_to_root','assert_window')); print('contract ok')"
# expected: contract ok
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3     # full suite green (≈15 s)
```

### Level 3: Integration Testing (isolation holds; nothing leaks)

```bash
# before AND after Level 2:
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l     # identical (0 when idle)
ls -d /tmp/brharness-* 2>/dev/null | wc -l                            # unchanged
ls *.tmux 2>/dev/null | wc -l                                         # 0
git status --porcelain | grep -v '^.. plan/'                          # only tests/test_control.py (M or ??)
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs (150 ms windows and 600 ms expiries must not flake):
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_control.py' 2>&1 | tail -1; done      # OK / OK / OK
# 4b. Mutation (scratch copy, never the real file): make the oracle say "repeat-time for every member" —
#     the (150,600) and (600,150) pairs MUST fail (entry/member windows of 150 measured against 600 and vice versa):
rm -rf /tmp/brmut2 && mkdir /tmp/brmut2 && sed 's/return repeat_ms if initial_ms == 0 else initial_ms/return repeat_ms/' tests/test_control.py > /tmp/brmut2/test_control.py
PYTHONPATH=tests python3 -B -m unittest discover -s /tmp/brmut2 -p 'test_control.py' 2>&1 | grep -E '^(FAIL|ERROR):|^Ran|^OK|^FAILED'
# expected: FAILED; failures only in test_intervals_initial_150_repeat_600 / _600_repeat_150 (assert_window messages show the measured values)
rm -rf /tmp/brmut2
# 4c. Optional if another tmux is installed: BRHARNESS_TMUX=<path> python3 -B -m unittest discover -s tests -p 'test_control.py' -v
#     (check the harness honours BRHARNESS_TMUX in _find_tmux; the supported-version matrix is P1.M5.T2.S1's)
```

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check tests/test_control.py` → All checks passed!
- [ ] `python3 -B -m unittest discover -s tests -p 'test_control.py' -v` → `Ran 15 tests`, `OK`, zero skips, three times
- [ ] Full suite green; `tests/brharness.py` and every other test file byte-identical (md5/git status)
- [ ] No `time.sleep`, `list-keys`, `snapshot`, `set-option` in the file; mutation 4b fails as expected
- [ ] 12 `[br4-timing]` lines per run, each with `tmux=3.8a` on this host

### Feature Validation

- [ ] Entry executes exactly once for all six pairs (`A`, never `AA`, at the first entry)
- [ ] repeat 0: root right after the entry key; bare `b` → pane; same key again → pane; trace never beyond the entries
- [ ] repeat > 0: entry/member/same-key windows per the oracle table (600/600/600, 600/600/600, 150/150/600, 600/600/150) within `MARGIN_S`
- [ ] After every expiry a bare member reaches the pane with the trace unchanged (no stale reset)
- [ ] Root shortcut during an active group fires once, leaves the pane untouched, resets to root; bare member afterwards is text
- [ ] Intervals come only from the fixture conf; the test never changes an option

### Code Quality Validation

- [ ] S1 code untouched (names, semantics, three tests); new code appended; `tests/test_client.py` style (stdlib, %-formatting, 100 cols)
- [ ] Generated methods named exactly as specified so P1.M5.T2.S1/P1.M4.T3.S1 can refer to them
- [ ] No new files; no `tests/__init__.py`

### Documentation & Deployment

- [ ] Module docstring extended by one paragraph naming BR4, the measured 3.8a rule and the `[br4-timing]` purpose
- [ ] Comments state the non-obvious: the clock rule, the same-key/different-key rule, the one-event zero-window, the 150 ms budget
- [ ] No docs/config/env added; in the result, flag for P1.M5.T3.S1 that the README must say a different member key is governed by `initial-repeat-time`

## Anti-Patterns to Avoid

- ❌ Don't measure with `wait_table()`'s return value after another observation — it is biased low (0.596 s for 600 ms) and the `>= interval` bound fails
- ❌ Don't assert "no window" by a timing lower bound of 0 or by `wait_table("alpha")` — it times out; prove it by the bare member reaching the pane
- ❌ Don't assume the second member gets `repeat-time` — it gets the first-key interval; only the same key gets `repeat-time` (3.8a, measured)
- ❌ Don't pass only `repeat_ms` to the fixture (`initial_ms=None` would silently equal it) — always pass both
- ❌ Don't insert `time.sleep`/settle waits, don't call `set-option`, don't read `list-keys`/`snapshot`
- ❌ Don't reuse one server for several pairs (options live in the conf) and don't edit S1's lines or `brharness.py`
- ❌ Don't run unittest with `-b`/`--buffer` in the validation commands (it would hide the `[br4-timing]` lines)
- ❌ Don't spawn tmux outside `Server.run`/`start_recorder`, don't touch `$TMUX`, don't write outside the Workspace

---

**Confidence Score**: 9/10 — every window, trace string and pane byte in Family A/B was reproduced two to three times on this harness and tmux 3.8a during research (`research/notes.md`, three probes with logs); the clock rule and the same-key/different-key rule are measured, not inferred; the only dependency is S1's `tests/test_control.py` exposing the contract (it does today; Task 0 preflight, stop-and-report otherwise).
