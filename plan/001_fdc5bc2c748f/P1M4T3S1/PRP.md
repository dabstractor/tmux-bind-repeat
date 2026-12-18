---
name: "P1.M4.T3.S1 — Generated pair vs hand-written pair across delays; timeout; no stale reset"
description: |
  BR4 on the REAL product: for every (initial-repeat-time, repeat-time) pair of the hand-written control
  (tests/test_control.py INTERVAL_CASES: 600/600, 0/600, 600/0, 0/0, 150/600, 600/150) the SAME keystroke
  script runs twice on two FRESH servers — once with the hand-written native pairs, once with the bindings the
  product generates from the same declarations — and both runs must leave an identical @trace sequence,
  identical pane bytes and identical client key-table transitions, with every measured window inside
  [interval, interval + MARGIN_S] on BOTH rigs (interval predicted by test_control.native_window_ms: repeat-time
  0 -> no window; same key again -> repeat-time; any other member -> initial-repeat-time, 0 -> repeat-time).
  The stale-reset probe is part of the script: prefix a, wait past the interval, prefix d, IMMEDIATELY bare b
  (member of the expired alpha) -> b reaches the pane while beta is active; alpha is never restored. The product
  never changes the two options. Each pair prints two "[br4-timing]" lines (rig=control, rig=product) in the
  test_control stdout format for P1.M5.T2.S1. New file tests/test_timing.py only — no product or harness change.
---

## Goal

**Feature Goal**: Turn BR4 ("Honor native `initial-repeat-time` and `repeat-time`, including zero; never change
those options. Do not reset a subsequent table on expiry." — evidence "Compare against a hand-written native
control group") into executable evidence on the real tmux 3.8a server: the product-generated pair behaves, key
press for key press and window for window, exactly like the hand-written native pair the control already proved.

**Deliverable**: `tests/test_timing.py` — module constants, a `Rig` class (one fresh server + recorder pane +
one PTY client + the timing helpers, built either from `test_control.bind_control_pairs` or from the product
through the README explicit recipe), `run_script()` (THE keystroke script), `TimingCase(test_input.ProductCase)`
with four helpers, six generated tests `GeneratedVsHandWrittenTimingTests.test_generated_pair_matches_hand_written_pair_initial_<I>_repeat_<R>`
and one explicit `StaleResetTests.test_expiry_returns_to_root_and_never_restores_the_older_group`. Plus
`research/timing_table.md` (the `[br4-timing]` lines of one green run, as a table — the hand-off to P1.M5.T2.S1).

**Success Definition**: `PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_timing -v` (from `tests/`) reports
7 tests OK, zero skips, three runs in a row, and prints 14 `[br4-timing]` lines; `ruff check tests/test_timing.py`
is clean; every Level 4 mutation fails a named test; `git status --short` shows only `tests/test_timing.py` and
this item's `research/`.

## User Persona

**Target User**: the release reviewer signing off BR4; the user who holds or re-taps a repeat key and expects
tmux's own repeat timing, not a plugin timer.

**Use Case**: a user declares `bind-repeat a alpha …`, sets `repeat-time 150` (or `initial-repeat-time 0`, or
`repeat-time 0` to disable repeat), presses prefix + a and keeps tapping; the group must end exactly when native
tmux ends it, and a later group must never be disturbed by an earlier one's expiry.

**User Journey**: entry through the prefix -> the native window (first-key interval) -> a different member
re-arms with the first-key interval, the same key with repeat-time -> after the expiry a bare member is plain
text -> a new group entered after the expiry -> a member of the OLD group pressed at once reaches the pane.

**Pain Points Addressed**: plugins that impose their own timers, keep a group open, or "restore" a previous
group after a timeout; evidence that compares binding TEXT instead of behavior.

## Why

- BR4's evidence column names the comparison against the hand-written control; P1.M1.T2.S2 built the control
  and its timing oracle (`native_window_ms`, `INTERVAL_CASES`, `MARGIN_S`, the `[br4-timing]` contract) and its
  PRP names THIS item as the consumer ("P1.M4.T3.S1 compares the product's windows against it").
- P1.M4.T1.S1 built `ProductCase` (the real product through a PTY client); P1.M4.T2 proves registration and
  isolation; nobody yet compares the product's TIMING with the control — that is the remaining BR4 gap.
- P1.M5.T2.S1 (version/OS matrix) collects `[br4-timing]` lines per tmux version: this item is the product half
  of that table.

## What

- Per pair (conf-pinned, one fresh control server AND one fresh product server): same script → same `@trace`,
  same pane bytes, same sequence of confirmed client key tables; each measured window within
  `[interval, interval + 0.30 s]` on each rig, interval = `native_window_ms(...)`.
- Window pairs: entry window (initial-repeat-time, 0 -> repeat-time) → after the expiry a bare member is text →
  a DIFFERENT member inside the window re-arms with the first-key interval → the SAME key re-arms with
  repeat-time → the stale-reset probe.
- Zero pairs (`repeat-time` 0, with initial 600 and 0): entry runs exactly once, the client is back in root at
  once, a bare member — even the same key — is plain text, no repeat; the probe still delivers b to the pane.
- Stale-reset probe (in every pair and once spelled out on 600/600): prefix a → wait past the interval → prefix
  d → IMMEDIATELY bare b (one write) → trace `…D`, pane `…b`, table root, no B marker within a must-not window.
- BR4 "never change those options": after the product run `show-options -gv initial-repeat-time` / `repeat-time`
  equal the fixture's values.
- Stdout: two `[br4-timing]` lines per pair (`rig=control`, `rig=product`), same tail as test_control's.

### Success Criteria

- [ ] `test_generated_pair_matches_hand_written_pair_initial_600_repeat_600`, `…_0_repeat_600`,
      `…_600_repeat_0`, `…_0_repeat_0`, `…_150_repeat_600`, `…_600_repeat_150` each pass: identical
      trace/pane/tables across rigs, every window in range on BOTH rigs, options untouched.
- [ ] `test_expiry_returns_to_root_and_never_restores_the_older_group` passes on both rigs (trace `AD`, pane
      `b`, tables `prefix alpha root prefix root`, no change in the must-not window).
- [ ] 14 `[br4-timing]` lines per run; `research/timing_table.md` holds them as a table.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the harness API, the control's oracle and contract, the product base class, every measured fact (F1–F6),
the exact expected traces/pane bytes per pair, the complete module code and the validation commands are below.
Nothing from `test_registration.py` (P1.M4.T2, edited in parallel) is needed.

### Documentation & References

```yaml
- file: tests/test_control.py
  why: the hand-written control to compare against. INTERVAL_CASES ((600,600),(0,600),(600,0),(0,0),(150,600),
       (600,150)) and MARGIN_S = 0.30 near the top; native_window_ms(initial_ms, repeat_ms, same_key=False) (the
       measured oracle: repeat 0 -> 0; same key -> repeat; else initial, 0 -> repeat); bind_control_pairs(srv, km)
       installs member (bind-key -r -T TABLE -- KEY set-option -ag @trace MARKER) + dispatcher (bind-key -T prefix
       -- KEY switch-client -T TABLE \; send-keys -K \; refresh-client) for every member; ControlCase shows the
       enter_to_root / member_to_root clock pattern and the no-window branch (never wait_table("alpha") when
       repeat-time is 0); the docstring states the [br4-timing] stdout contract P1.M5.T2.S1 collects
  pattern: the per-pair generated test (setattr on the class, test.__name__ / __doc__ set after definition)
  gotcha: FROZEN — P1.M1.T2.S2's contract says its names and tests stay unchanged; import it as a MODULE (F2)

- file: tests/test_input.py
  why: ProductCase (lines ~39–118): setUp creates self.ws (Workspace) and self.srv (Server on ws.socket_path,
       NOT started) with cleanups; attach(), press(client, key, table), enter(), wait_trace(), wait_pane() show the
       product-side idioms; RootLeaderKeymap / StatusLineKeymap show subclassing brharness.Keymap
  pattern: subclass test_input.ProductCase; the product rig starts self.srv with start_recorder(km.conf_lines)
    and loads ws.write_declarations(km.declarations) through load_entrypoint("explicit", ws.checkout(), declarations=)
  gotcha: a DIFFERENT ProductCase lives in tests/test_registration.py — never import that one; FROZEN here

- file: tests/brharness.py
  why: Workspace() (.env, .socket_path, .root, .write_declarations(lines), .checkout(), .close()); Server(socket,
       env=, root=).start_recorder(conf_lines), .run(*args, check=True), .trace(), .pane_bytes(), .tables()
       -> {client_name: key_table}, .load_entrypoint("explicit", checkout, declarations=path) -> {"stdout","stderr"};
       PtyClient(server).attach() (chainable), .send(bytes), .wait_table(name) -> elapsed seconds (ITS OWN clock);
       wait_until(predicate, timeout) -> bool; Fixture.alpha_beta(repeat_ms=, initial_ms=); Keymap.conf_lines pins
       `set -g initial-repeat-time I` / `set -g repeat-time R` (prefix C-b); km.declarations are the bind-repeat lines
  pattern: FROZEN — do not touch
  gotcha: F1 — pane.bin, tmux.conf and the client's -f conf are PER WORKSPACE ROOT: one Workspace per rig

- docfile: plan/001_fdc5bc2c748f/P1M4T3S1/research/notes.md
  why: measured facts F1–F6 (one workspace per rig, module imports, the window table and the timing clock, one
       write = two presses, root re-judging, the stdout contract) and the decisions
  section: all
- docfile: plan/001_fdc5bc2c748f/P1M1T2S2/research/notes.md
  why: §1 the measured window rule (same key vs different member), §2 the wait_table clock bias and MARGIN_S
  section: §1, §2
- docfile: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: file table (no row for test_timing.py — report, do not edit), "Timing parameters" (fixture pins the two
       options; the product never touches them)
- url: https://github.com/tmux/tmux/blob/master/tmux.1
  why: bind-key -r ("may repeat"), initial-repeat-time ("If initial-repeat-time is zero, repeat-time is used for
       the first key press"), repeat-time ("Allow multiple commands to be entered without pressing the prefix
       key again"), switch-client -T ("After that key, the client is returned to its default key table")
  critical: the hand-written control is the authority for repeat semantics; the man page only explains it
```

### Current Codebase tree

```bash
.
├── bind_repeat.tmux            # product entry point — read-only
├── scripts/bind-repeat.sh      # config-time adapter — read-only
├── README.md, PRD.md, SPEC.md  # read-only
└── tests/
    ├── brharness.py            # FROZEN harness
    ├── test_control.py         # FROZEN: the hand-written control + native_window_ms oracle (P1.M1.T2)
    ├── test_input.py           # FROZEN: ProductCase + BR2/3/5/6 tests (P1.M4.T1)
    ├── test_registration.py    # P1.M4.T2 (S2/S3 edit it in parallel) — do not touch
    └── (no tests/__init__.py — never create one)
```

### Desired Codebase tree

```bash
tests/test_timing.py            # NEW: SETTLE_S, Record, Rig, stale_probe, run_script, timing_line, TimingCase,
                                #   GeneratedVsHandWrittenTimingTests (6 generated), StaleResetTests (1), main guard
plan/001_fdc5bc2c748f/P1M4T3S1/research/
    notes.md                    # written
    timing_table.md             # the 14 [br4-timing] lines of one green run, as a table (for P1.M5.T2.S1)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL (F1): recorder file (<root>/pane.bin), generated conf (<root>/tmux.conf) and the clients' -f conf are
#   PER WORKSPACE ROOT. The control rig gets its OWN brharness.Workspace(); only the product rig uses self.ws /
#   self.srv from ProductCase.setUp (one checkout per workspace: checkout() refuses an existing destination).
# CRITICAL (F2): `import test_control` / `import test_input` as MODULES and use attribute access. A
#   `from test_control import ControlCase` would bind a TestCase into this module and discover would run the
#   control's tests twice. Subclassing test_input.ProductCase is fine (only the subclass lands here).
# CRITICAL (F3): PtyClient.wait_table() returns ITS OWN elapsed time, biased low (~0.596 s for 600 ms when
#   another wait ran first) — start time.monotonic() BEFORE client.send() (enter_to_root / member_to_root).
#   Overshoot is +2…+16 ms; MARGIN_S = 0.30 (150 ms windows must land in [0.15, 0.45], 600 ms in [0.60, 0.90]).
# CRITICAL (F3): with repeat-time 0 a CLI poll NEVER sees the group table — in the no-window branch wait for
#   "root" right after the key, never wait_table("alpha"); prove "no window" behaviourally, never by a 0 bound.
# CRITICAL (F4): "immediately" is ONE write: client.send(b"db") is two presses (test_input R7, measured on the
#   product), not a paste. Do not send d and b in separate writes with a wait in between.
# CRITICAL (F5): a key missing from the CURRENT table is re-judged in ROOT (test_input R2/R4): that is why the
#   probe's b reaches the pane (nonmember of beta) and why the expired alpha is never consulted.
# GOTCHA: a 150 ms first-key window leaves ~130 ms to press the different member: verify @trace AFTER the press.
# GOTCHA: every expectation in run_script is LITERAL (not copied from the control record) so a wrong control can
#   never mask a wrong product; the cross-rig comparison is the second, independent check.
# GOTCHA: ruff default rules (E4, E7, E9, F): unused names fail, long lines are fine; run python3 -B.
# GOTCHA: the generated test names must match the Success Criteria exactly (P1.M5.T2.S1 refers to them).
```

## Implementation Blueprint

### Data models and structure

`Record` is a namedtuple; `timings` is a dict label -> seconds; `tables` is a tuple of the table names a poll
actually confirmed, in order; `Server.run` stdout is `str`; pane bytes are `bytes`.

```python
SETTLE_S = 0.3                                   # must-not window: a stale restore or a second run lands here
Record = collections.namedtuple("Record", "trace pane tables timings")
# Window pairs: final trace "AABAA" -> probe -> "AABAAD"; pane b"bb" -> b"bbb"; tables end in "root".
# Zero pairs:  final trace "AA"   -> probe -> "AAD";   pane b"ba" -> b"bab".
# timings: window pairs {"entry", "member", "same_key"}; zero pairs {"entry_to_root"} (printed, never judged).
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: CREATE tests/test_timing.py with the full module below (one write; then ruff + py_compile)
  - NAMING: Rig, stale_probe, run_script, timing_line, TimingCase, GeneratedVsHandWrittenTimingTests,
    StaleResetTests; generated methods test_generated_pair_matches_hand_written_pair_initial_<I>_repeat_<R>
  - PLACEMENT: tests/test_timing.py; `if __name__ == "__main__": unittest.main()` is the last two lines
  - DEPENDENCIES: brharness (FROZEN), test_control (INTERVAL_CASES, MARGIN_S, native_window_ms,
    bind_control_pairs — FROZEN), test_input (ProductCase — FROZEN)
Task 2: RUN the class three times in a row; a non-repeatable pass is a bug (clock or "immediately" — F3/F4)
Task 3: WRITE research/timing_table.md from one green run's 14 [br4-timing] lines (table: pair x rig x measure)
Task 4: VALIDATE — Levels 1–4; whole suite once; report the harness_design.md file-table row as a doc observation
```

### Implementation Patterns & Key Details

```python
"""BR4 on the REAL product against the hand-written native control (P1.M4.T3.S1): the SAME keystroke script runs
twice per (initial-repeat-time, repeat-time) pair, each on a FRESH server — once with the hand-written pairs of
tests/test_control.py (bind_control_pairs: what the plugin must reproduce) and once with the bindings the product
generates from the same declarations (README explicit recipe). Both runs must leave identical @trace sequences,
identical pane bytes and identical client key-table transitions, and every measured window must land in
[interval, interval + MARGIN_S] on BOTH rigs, with the interval predicted by test_control.native_window_ms (the
measured 3.8a rule: repeat-time 0 -> no window; the same key again -> repeat-time; any other member ->
initial-repeat-time, 0 -> repeat-time). The stale-reset probe runs inside the same script: prefix a, wait past
the interval, prefix d, then IMMEDIATELY bare b (a member of the expired alpha): b reaches the pane while beta
is the active table — alpha is never restored. Every pair prints two "[br4-timing]" lines (rig=control,
rig=product) in the test_control format so P1.M5.T2.S1 collects one timing table per tmux version.
Measured facts: plan/001_fdc5bc2c748f/P1M4T3S1/research/notes.md (F1–F6, tmux 3.8a)."""

import collections
import time
import unittest

import brharness
import test_control
import test_input

SETTLE_S = 0.3  # must-not window after the last key of a step: a stale restore or a second run lands here
Record = collections.namedtuple("Record", "trace pane tables timings")


class Rig:
    """One FRESH pinned server with the raw recorder pane and ONE real client, plus the timing helpers of
    test_control.ControlCase — built from the hand-written pairs (product=False) or from the product's own
    bindings (product=True). One Workspace per rig: recorder file, conf and socket are per workspace root (F1)."""

    def __init__(self, case, ws, srv, km, *, product):
        self.case, self.km, self.srv = case, km, srv
        self.seen = []                                       # every table a poll actually confirmed, in order
        srv.start_recorder(km.conf_lines)                    # the pair is pinned IN THE CONF; never set-option
        if product:
            path = ws.write_declarations(km.declarations)
            out = srv.load_entrypoint("explicit", ws.checkout(), declarations=path)   # README explicit recipe
            case.assertEqual((out["stdout"], out["stderr"]), ("", ""))
            for table in sorted(km.groups):
                srv.run("list-keys", "-T", table)           # both groups really landed
        else:
            test_control.bind_control_pairs(srv, km)        # the hand-written native pairs
        self.client = brharness.PtyClient(srv)
        case.addCleanup(self.client.close)
        self.client.attach()
        case.assertEqual(srv.tables(), {self.client.name: "root"})
        case.assertEqual((srv.trace(), srv.pane_bytes()), ("", b""))

    def table(self):
        return self.srv.tables()[self.client.name]

    def land(self, table):
        """Bounded wait until THIS client is in `table`; record the table the poll confirmed (the transitions)."""
        self.client.wait_table(table)
        self.seen.append(self.table())

    def press(self, key, table):
        self.client.send(key)
        self.land(table)

    def wait_trace(self, expected):
        seen = [""]

        def grown():
            seen[0] = self.srv.trace()
            return len(seen[0]) >= len(expected)            # fail fast on overshoot

        if not brharness.wait_until(grown) or seen[0] != expected:
            self.case.fail("@trace is %r, expected %r" % (seen[0], expected))

    def wait_pane(self, expected):
        if not brharness.wait_until(lambda: self.srv.pane_bytes() == expected):
            self.case.fail("pane bytes are %r, expected %r" % (self.srv.pane_bytes(), expected))

    def no_change(self, trace, pane):
        """Must-not window: neither @trace nor the pane may change."""
        seen = [(self.srv.trace(), self.srv.pane_bytes())]

        def changed():
            seen[0] = (self.srv.trace(), self.srv.pane_bytes())
            return seen[0] != (trace, pane)

        self.case.assertFalse(brharness.wait_until(changed, SETTLE_S),
                              "a stale restore changed @trace/pane: now %r, expected %r" % (seen[0], (trace, pane)))

    def enter_to_root(self, key, table):
        """prefix + key, then the native expiry: seconds from JUST BEFORE the key is sent until the client is
        back in root (F3: wait_table's own clock starts too late for the lower bound)."""
        self.press(self.km.prefix, "prefix")
        started = time.monotonic()
        self.client.send(key)
        self.land(table)                                     # the entry happened (window > 0 only)
        self.land("root")                                    # bounded by the native timer
        return time.monotonic() - started

    def member_to_root(self, key, table):
        """A member key pressed INSIDE the window (the client is already in `table`), then the native expiry."""
        started = time.monotonic()
        self.client.send(key)
        self.land(table)                                     # at once: already in the group
        self.land("root")
        return time.monotonic() - started


def stale_probe(rig, trace, pane):
    """The contract's probe: the client is in root and an OLDER group (alpha) has expired. prefix d enters beta;
    b — a member of alpha, NOT of beta — follows IMMEDIATELY (one write: two presses, F4): b is judged in beta,
    ends that group and reaches the pane once (F5). Alpha is never restored: no B marker, table root."""
    rig.press(rig.km.prefix, "prefix")
    rig.client.send(b"db")
    rig.wait_trace(trace + "D")
    rig.land("root")
    rig.wait_pane(pane + b"b")
    rig.no_change(trace + "D", pane + b"b")


def run_script(rig, initial_ms, repeat_ms):
    """THE keystroke script — identical for both rigs; every expectation is LITERAL, so a wrong control can never
    mask a wrong product. Returns the Record; the caller compares the two and judges each rig's windows."""
    case, timings = rig.case, {}
    if repeat_ms == 0:
        # (600,0) and (0,0): no window at all. switch-client and the native reset happen in ONE key event, so a
        # CLI poll never sees alpha (F3): proven behaviourally — a bare member (even the SAME key) reaches the
        # pane — never by a timing lower bound of 0.
        rig.press(rig.km.prefix, "prefix")
        started = time.monotonic()
        rig.client.send("a")
        rig.wait_trace("A")                                 # the entry ran exactly once ('AA' fails)
        rig.land("root")
        timings["entry_to_root"] = time.monotonic() - started
        rig.client.send("b")                                # no active group: a bare member is text
        rig.wait_pane(b"b")
        rig.wait_trace("A")
        rig.press(rig.km.prefix, "prefix")
        rig.client.send("a")
        rig.wait_trace("AA")
        rig.land("root")
        rig.client.send("a")                                # the SAME key again: still no repeat
        rig.wait_pane(b"ba")
        rig.wait_trace("AA")
        trace, pane = "AAD", b"bab"
    else:
        timings["entry"] = rig.enter_to_root("a", "alpha")  # the first-key window (0 -> repeat-time)
        rig.wait_trace("A")
        rig.client.send("b")                                # after the expiry: plain text, no stale reset
        rig.wait_pane(b"b")
        rig.wait_trace("A")
        rig.press(rig.km.prefix, "prefix")
        rig.client.send("a")
        rig.land("alpha")
        timings["member"] = rig.member_to_root("b", "alpha")   # a DIFFERENT member: the first-key interval again
        rig.wait_trace("AAB")                               # verified AFTER the press (150 ms budget)
        rig.client.send("b")                                # after that expiry: text again
        rig.wait_pane(b"bb")
        rig.wait_trace("AAB")
        rig.press(rig.km.prefix, "prefix")
        rig.client.send("a")
        rig.land("alpha")
        timings["same_key"] = rig.member_to_root("a", "alpha")   # the SAME key: repeat-time
        rig.wait_trace("AABAA")
        trace, pane = "AABAA", b"bb"
    case.assertEqual(rig.table(), "root")
    case.assertEqual((rig.trace(), rig.pane()), (trace, pane))
    stale_probe(rig, trace, pane)                          # appends D and one b
    case.assertEqual((rig.table(), rig.trace(), rig.pane()), ("root", trace + "D", pane + b"b"))
    return Record(trace + "D", pane + b"b", tuple(rig.seen), timings)


def timing_line(rig, version, initial_ms, repeat_ms, timings):
    """The test_control stdout contract with ONE added token (rig=): P1.M5.T2.S1 greps '[br4-timing]'."""
    head = "[br4-timing] tmux=%s initial=%d repeat=%d rig=%s" % (version, initial_ms, repeat_ms, rig)
    if "entry_to_root" in timings:
        return head + " no-window entry_to_root=%.3f" % timings["entry_to_root"]
    return head + " entry=%.3f member=%.3f same_key=%.3f" % (timings["entry"], timings["member"], timings["same_key"])


class TimingCase(test_input.ProductCase):
    """P1.M4.T3.S1 base: two rigs per test on the keymap's fixture — the product rig on ProductCase's own
    server (self.srv, self.ws), the control rig on a SECOND private workspace (F1)."""

    def product_rig(self, km):
        return Rig(self, self.ws, self.srv, km, product=True)

    def control_rig(self, km):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        return Rig(self, ws, srv, km, product=False)

    def version(self):
        return self.srv.run("display-message", "-p", "#{version}").stdout.strip()

    def assert_windows(self, record, initial_ms, repeat_ms, rig_name):
        """BR4: every measured window lands in [interval, interval + MARGIN_S], interval = the native rule; the
        no-window entry_to_root is printed, never judged."""
        for label, elapsed in sorted(record.timings.items()):
            if label == "entry_to_root":
                continue
            expected_ms = test_control.native_window_ms(initial_ms, repeat_ms, same_key=label == "same_key")
            low = expected_ms / 1000.0
            self.assertTrue(low <= elapsed <= low + test_control.MARGIN_S,
                            "%s %s window %.3fs outside [%.3f, %.3f] (tmux %s)"
                            % (rig_name, label, elapsed, low, low + test_control.MARGIN_S, self.version()))

    def assert_options_untouched(self, km):
        """BR4 'never change those options': the product left both intervals as the fixture pinned them."""
        self.assertEqual(self.srv.run("show-options", "-gv", "initial-repeat-time").stdout.strip(), str(km.initial_ms))
        self.assertEqual(self.srv.run("show-options", "-gv", "repeat-time").stdout.strip(), str(km.repeat_ms))

    def compare(self, km, initial_ms, repeat_ms):
        """Run the script on both rigs: one trace, one pane, one transition sequence; windows judged per rig;
        two [br4-timing] lines for P1.M5.T2.S1."""
        control = run_script(self.control_rig(km), initial_ms, repeat_ms)
        product = run_script(self.product_rig(km), initial_ms, repeat_ms)
        self.assertEqual(product[:3], control[:3])          # trace, pane bytes, table transitions
        self.assertEqual(sorted(product.timings), sorted(control.timings))
        for name, record in (("control", control), ("product", product)):
            self.assert_windows(record, initial_ms, repeat_ms, name)
            print(timing_line(name, self.version(), initial_ms, repeat_ms, record.timings))
        self.assert_options_untouched(km)


def _pair_test(initial_ms, repeat_ms):
    def test(self):
        self.compare(brharness.Fixture.alpha_beta(repeat_ms=repeat_ms, initial_ms=initial_ms), initial_ms, repeat_ms)
    test.__name__ = "test_generated_pair_matches_hand_written_pair_initial_%d_repeat_%d" % (initial_ms, repeat_ms)
    test.__doc__ = ("BR4: alpha_beta with initial-repeat-time %d / repeat-time %d — same script, same trace, pane "
                    "and tables on both rigs; every window per the native rule" % (initial_ms, repeat_ms))
    return test


class GeneratedVsHandWrittenTimingTests(TimingCase):
    """BR4 'Compare against a hand-written native control group': one fresh control server AND a fresh product
    server per (initial-repeat-time, repeat-time) pair of test_control.INTERVAL_CASES — incl. both zeros."""


for _initial, _repeat in test_control.INTERVAL_CASES:
    setattr(GeneratedVsHandWrittenTimingTests,
            "test_generated_pair_matches_hand_written_pair_initial_%d_repeat_%d" % (_initial, _repeat),
            _pair_test(_initial, _repeat))


class StaleResetTests(TimingCase):
    """BR4 'Do not reset a subsequent table on expiry' — the contract's probe, spelled out step by step."""

    def test_expiry_returns_to_root_and_never_restores_the_older_group(self):
        """prefix a -> wait past the interval -> prefix d -> IMMEDIATELY bare b (member of alpha): b reaches the
        pane while beta is the active table; the expired alpha is never restored (no B, root afterwards)."""
        km = brharness.Fixture.alpha_beta()                  # 600/600
        records = []
        for name, make in (("control", self.control_rig), ("product", self.product_rig)):
            rig = make(km)
            rig.press(km.prefix, "prefix")                  # prefix a ...
            rig.client.send(b"a")
            rig.land("alpha")
            rig.wait_trace("A")
            rig.land("root")                                 # ... wait past the interval: native expiry, root
            rig.press(km.prefix, "prefix")                  # prefix d: beta is the active table ...
            rig.client.send(b"db")                          # ... and IMMEDIATELY bare b: one write, two presses
            rig.wait_trace("AD")                            # D once; nothing of alpha fired
            rig.land("root")                                # the nonmember ended beta
            rig.wait_pane(b"b")                             # b reached the pane once
            rig.no_change("AD", b"b")                       # alpha is never restored
            self.assertEqual(rig.table(), "root")
            records.append((rig.trace(), rig.pane(), tuple(rig.seen)))
            print("[br4-timing] tmux=%s initial=%d repeat=%d rig=%s stale-reset=none"
                  % (self.version(), km.initial_ms, km.repeat_ms, name))
        self.assertEqual(records[1], records[0])
        self.assert_options_untouched(km)


if __name__ == "__main__":
    unittest.main()
```

Sequence per test: `ProductCase.setUp` (product workspace, unstarted server) → control rig (own workspace:
recorder server, hand-written pairs, client) → product rig (recorder server, declarations through the explicit
recipe, client) → the script on each → comparisons → cleanups (LIFO: clients, then servers, then workspaces).
No sleeps, no product edits. Expected tables per window pair: `prefix alpha root root prefix alpha root root
prefix alpha root root prefix root`; per zero pair: `prefix root root prefix root root prefix root`.

### Integration Points

```yaml
SERVER (test fixtures only):
  - conf: km.conf_lines of brharness.Fixture.alpha_beta(repeat_ms=R, initial_ms=I) pins both options; the
    product never touches them (asserted)
  - control rig: own brharness.Workspace(); Server(ws.socket_path, env=ws.env, root=ws.root).start_recorder(...)
  - product rig: self.ws / self.srv of ProductCase; ws.checkout() (spaced path); load_entrypoint("explicit", …)
STDOUT CONTRACT (P1.M5.T2.S1): 14 lines per run, grep '\[br4-timing\]':
  "[br4-timing] tmux=<v> initial=<I> repeat=<R> rig=<control|product> entry=<s> member=<s> same_key=<s>"
  "[br4-timing] tmux=<v> initial=<I> repeat=<R> rig=<control|product> no-window entry_to_root=<s>"
  "[br4-timing] tmux=<v> initial=600 repeat=600 rig=<control|product> stale-reset=none"
HAND-OFF: research/timing_table.md (rows = pair, columns = rig x measure) for P1.M5.T2.S1's matrix
NO product, harness, option, README or SPEC change. No new file outside tests/test_timing.py and research/.
```

## Validation Loop

### Level 1: Syntax & Style

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_timing.py && python3 -B -m py_compile tests/test_timing.py && echo compiled
# Expected: clean / compiled
```

### Level 2: Unit Tests

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat/tests
PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_timing -v
# Expected: 7 tests, "OK", zero skips, 14 lines containing "[br4-timing]". ≈ 40–60 s. Run THREE times in a row;
# a non-repeatable pass is a bug — look first at the clock start (F3) and the one-write "db" (F4).
PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_timing -v 2>&1 | grep -c '\[br4-timing\]'   # 14
```

### Level 3: Integration

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
PATH=/usr/bin:/bin LANG=C python3 -B tests/test_timing.py 2>&1 | tail -n 3                    # OK
PATH=/usr/bin:/bin LANG=C python3 -B -m unittest discover -s tests -p 'test_timing.py' 2>&1 | tail -n 3   # OK, 7 tests (F2)
for f in tests/test_*.py; do PATH=/usr/bin:/bin LANG=C python3 -B "$f" 2>&1 | tail -n 3 | head -n 1; done   # all OK
git status --short tests/brharness.py tests/test_control.py tests/test_input.py scripts/ bind_repeat.tmux README.md SPEC.md PRD.md
# Expected: no output. tests/test_registration.py belongs to P1.M4.T2 (in progress) — a failure there is not this item's.
```

### Level 4: Mutations (each MUST fail a named test; temporary lines inside the named test, removed by the inverse edit)

```bash
# M1 — window detector on the PRODUCT rig: in the (600,600) generated test, right after compare() built the
#      product rig, run self.srv.run("set-option", "-g", "repeat-time", "300")
#      -> FAILS: "product entry window 0.3xx outside [0.600, 0.900]" (control still passes)
# M2 — stale-reset detector: in stale_probe(), before the prefix press, run
#      rig.srv.run("bind-key", "-T", "root", "b", "set-option", "-ag", "@trace", "B")   (F5: b is re-judged in root)
#      -> FAILS at wait_trace(trace + "D"): "@trace is '...DB'"   (on both rigs)
# M3 — the control's own window assertion is live: in Rig.__init__ (product=False branch) after
#      bind_control_pairs, re-bind alpha's a WITHOUT -r: srv.run("bind-key", "-T", "alpha", "--", "a",
#      "set-option", "-ag", "@trace", "A")  -> FAILS: "control same_key window 0.0xx outside [...]"
# M4 — must still PASS: run the class twice in one process
#      PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_timing test_timing 2>&1 | tail -n 3   # OK, 14 tests
```

## Final Validation Checklist

### Technical Validation
- [ ] `ruff check` clean; `py_compile` OK; `test_timing` → 7 tests OK ×3; 14 `[br4-timing]` lines per run
- [ ] `python3 -B tests/test_timing.py` OK; `discover -s tests -p test_timing.py` runs exactly 7 tests (F2)
- [ ] All other test modules OK; `git status --short` shows only `tests/test_timing.py` and this item's `research/`

### Feature Validation
- [ ] Six pairs: identical trace/pane/tables on both rigs; windows per `native_window_ms` on BOTH rigs
- [ ] Zero pairs: entry once, root at once, bare member (same key too) is text, probe delivers b
- [ ] Stale-reset narrative: trace `AD`, pane `b`, tables `prefix alpha root prefix root`, no change in 0.3 s
- [ ] Options untouched after the product run; M1–M3 fail, M4 passes
- [ ] `research/timing_table.md` holds the 14 lines as a table

### Code Quality Validation
- [ ] Follows test_control's generated-test and clock patterns; one Workspace per rig; module imports only (F2)
- [ ] No sleeps, no new dependency, no harness/product change, `python3 -B`, no `tests/__init__.py`

### Documentation & Deployment
- [ ] Nothing in the product to document; the stdout contract is in the module docstring
- [ ] Report as human-owned observations (never edit): harness_design.md's file table has no row for
      `tests/test_timing.py`; PRD BR4's evidence is now produced by `test_timing` + `test_control` together

---

## Anti-Patterns to Avoid

- ❌ Don't compare binding TEXT — compare @trace, pane bytes, confirmed client key tables and windows
- ❌ Don't put both servers in one workspace (recorder file and conf are per root — F1)
- ❌ Don't `from test_control import ControlCase` / any TestCase (discover would run it twice — F2)
- ❌ Don't time with `wait_table()`'s return value alone or start the clock after `send()` (biased low — F3)
- ❌ Don't `wait_table("alpha")` when repeat-time is 0; don't send d and b in separate writes
- ❌ Don't judge only `control == product` — keep the literal expectations so a wrong control cannot pass
- ❌ Don't touch `tests/test_control.py`, `tests/test_input.py`, the harness, product files; no `git checkout`/`stash`

---

**Confidence Score**: 8/10 — the oracle, the base class and the stdout contract already exist and are frozen;
every expectation is literal and every timing rule is measured on 3.8a. The one unmeasured point (whether the
"db" one-write probe behaves identically on the control rig) is covered by R7 on the product and by running the
class three times; a failure there is loud, not silent.
