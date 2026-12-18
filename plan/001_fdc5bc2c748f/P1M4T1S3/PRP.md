---
name: "P1.M4.T1.S3 — Table name verbatim without a theme (synthetic status line), BR6 evidence"
description: |
  Appends the BR6 evidence to tests/test_input.py: a plain `status-format[0] '[#{client_key_table}]'` shows the live
  table name verbatim on entry, after the native timeout and on an early exit through a nonmember — with no theme and
  two inert `@tubular_*` options present as text — while an options snapshot proves the plugin writes no option at all
  (above all no `@tubular_*`). Then the README gains the optional Tubular snippet with its ordering note.
---

## Goal

**Feature Goal**: Prove BR6 on the real product through a real PTY client: the key-table name reaches a synthetic
status line **verbatim** (`alpha` on entry, `root` after the native timeout, `root` right after an early exit via a
nonmember), with no theme, and the plugin never writes `@tubular_*` (or any other global option) at load or on the hot
path. Document the optional Tubular integration in the README exactly as PRD §5 states it.

**Deliverable**:
1. `tests/test_input.py`: one small `StatusLineKeymap` fixture class and one `StatusLineTableTests(ProductCase)`
   class with two tests, appended before `if __name__ == "__main__":` (plus `import time`).
2. `README.md`: the Tubular snippet and ordering note, appended in place of the one-sentence mention (line 40).

**Success Definition**: `python3 -B tests/test_input.py` reports S1's 4 + S2's 7 + these 2 tests OK (zero skips),
three runs in a row; each mutation in Level 4 fails a named test; `ruff check tests/test_input.py` is clean; the
README shows the snippet verbatim from PRD §5.

## User Persona

**Target User**: tmux users who style their status line themselves (no theme) and/or run Tubular; the release
reviewer who needs the BR6 release evidence ("Observe live entry, timeout and early exit with no theme").

**Use Case**: A user sets `status-format[0] '[#{client_key_table}]'` (or a Tubular table style) and wants to see
the repeat group they are in, by its exact name, while it is active — and nothing else changed in their options.

**User Journey**: prefix `a` → the status line says `alpha` → they press `b` (member, repeat) → still `alpha` →
they wait → the native timeout returns the status line to `root` → or they press a nonmember at once → `root` again,
and the nonmember reached the pane.

**Pain Points Addressed**: a plugin that renames, decorates or hashes its tables (so `#{client_key_table}` no longer
matches what the user wrote), one that "helpfully" registers Tubular styles or sets options behind the user's back,
or one that only works with a theme.

## Why

- BR6 is a release-blocking contract row; its evidence must come from the live product, not from `list-keys` text.
- P1.M4.T1.S1/S2 prove entry/repeat/exit through `@trace` and pane bytes; S3 adds the third observable — the
  table NAME as tmux exposes it to formats — which is the only thing a status line or Tubular can see.
- The "no option writes" bracket is also BR9 evidence (no configuration writes) and protects the README promise
  that the plugin needs no status line and never touches Tubular's options.
- The README snippet is part of the PRD (§5) and the "first run" documentation; it is tiny and belongs with the
  test that proves the table name is verbatim.

## What

- A synthetic status line containing only `#{client_key_table}` renders `alpha` verbatim within a bounded wait after
  the entry press, `root` after a bounded wait past `repeat-time` with no key, and `root` right after a nonmember
  exits the group (and the nonmember reaches the pane once).
- `show-options -g` is byte-identical before the product load, after it and after the key sequences (minus the
  fixture's own `@trace` line); the two seeded `@tubular_*` options are exactly the seeded ones; `status-format[0]`
  is unchanged.
- README.md carries the PRD §5 Tubular snippet (`set -ag`, never `set -g`, for `@tubular_tables`) and the ordering
  note "register the exact table **before** loading Tubular; append rather than replacing existing styles; this
  snippet does not install the binding."

### Success Criteria

- [ ] `test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit` passes: `[root]` on attach,
      `[alpha]` ≤ 1 s after the entry press, `[root]` at ≥ `repeat-time` and ≤ `repeat-time` + 1 s with no key,
      `[root]` ≤ 1 s after the nonmember `d`, table `root`, pane `b"d"`.
- [ ] `test_neither_the_load_nor_the_hot_path_writes_an_option` passes: options snapshot identical before/after the
      product load and after the sequence (minus `@trace`); `@tubular` lines exactly the two seeded ones;
      `status-format[0]` still `[#{client_key_table}]`.
- [ ] No `status-interval`, `repeat-time`, `initial-repeat-time`, `status-style` or any option is set by the test
      beyond the one format line and the two inert `@tubular_*` lines.
- [ ] `tests/brharness.py` and the product files are untouched; S1/S2 code in `tests/test_input.py` is untouched.
- [ ] README.md contains the snippet verbatim and the ordering note; no other README section is rewritten.
- [ ] Three consecutive green runs of the whole module; `ruff check tests/test_input.py` clean.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the harness API (exact methods, line numbers, semantics), the shared `ProductCase` (every helper used), the
measured behaviour of the status line (timings, byte shapes, event-driven redraw), the options-snapshot semantics,
the exact insertion point in a file another item appends to in parallel, and the exact README text are all below.
No prior knowledge of P1.M1–M3 is needed beyond "the product registers the alias and binds `-r` members in the
named table; the prefix dispatcher runs `switch-client -T TABLE ; send-keys -K ; refresh-client`".

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- url: https://man.openbsd.org/tmux.1#status-format
  why: status-format[N] is re-evaluated on every status redraw; the format may contain any variable in FORMATS
  critical: the redraw after a key-table change is event-driven (measured +1 ms entry, +602 ms at repeat-time 600,
    independent of status-interval 15 or 0) — never add a sleep or touch status-interval
- url: https://man.openbsd.org/tmux.1#FORMATS
  why: the client_key_table format variable — "Name of the client's current key table"; it is the live table
  critical: it is PER CLIENT and reads root outside a group; the plugin's tables are plain key tables, so the
    variable prints exactly the user's TABLE argument (that is the whole point of BR6)
- url: https://man.openbsd.org/tmux.1#switch-client
  why: -T next-table is how the prefix dispatcher enters the group; the status line follows it
  critical: nothing to configure — the test observes, it does not drive the status line
- url: https://github.com/dabstractor/tubular-tmux
  why: Tubular reads @tubular_tables ('name:style', space-separated, appended with set -ag) and per-style colours
  critical: Tubular is NOT installed for this item (BR9: no extra dependency); the options are inert text whose
    byte-identity is asserted. The PRD §5 snippet is authoritative and must be copied verbatim.
- url: https://github.com/dabstractor/tubular-tmux#readme
  why: ordering — Tubular builds its leader tables when it loads; a table registered later is not styled
  critical: the README note says "register the exact table before loading Tubular" for exactly that reason (G20)

- file: tests/test_input.py
  why: the shared base class ProductCase (lines 38–143) that S3 subclasses: setUp/load/attach/table/press/enter/
       wait_trace/wait_pane; S2's block (269–555) shows the append convention and the Keymap.conf_lines override
  pattern: RootLeaderKeymap(brharness.Keymap).conf_lines (269–284) — the base conf lines plus the fixture's own
  gotcha: `if __name__ == "__main__": unittest.main()` is at line 556 — S3's block goes right BEFORE it; imports
    at 13–20 lack `time`; S2 may still be committing into this file — never reformat, reorder or "tidy" it

- file: tests/brharness.py
  why: the frozen harness. PtyClient.read_until(pattern, timeout) 698–704 CONSUMES bytes up to and including the
       match and raises HarnessError on timeout; PtyClient.wait_table 730 returns the elapsed seconds;
       Server.snapshot(*sections) 513–520 returns BYTES ('# <argv>' header + raw stdout; section "options" =
       show-options -g); Server.start_recorder(conf_lines) 462; Server.load_entrypoint(recipe, checkout, *, declarations)
       533; Server.run(*args, check=True) 273 (returns CompletedProcess, stdout is text); Keymap(name, prefix,
       groups, root, repeat_ms, initial_ms) 898–916 with the conf_lines METHOD at 926; Fixture.alpha_beta 957
  pattern: Fixture.alpha_beta() == Keymap("alpha_beta", b"\x02", {"alpha": "ab", "beta": "d"}, {}, repeat_ms, None)
  gotcha: the server cannot be started twice — an options snapshot BEFORE the product load needs the server
    running, and ProductCase.load starts it, so the bracket is spelled out in an overridden load() (see Task 2)

- file: plan/001_fdc5bc2c748f/P1M4T1S3/research/notes.md  (+ probe_status.py, probe_status.log)
  why: every measured fact R1–R12 the PRP relies on (timings, byte shapes, snapshot identity, line numbers)
  pattern: the probe is literally the test's sequence; re-run it if anything below seems off (python3 -B from root)
  gotcha: show-options -g prints user options tmux-QUOTED and sorted: '@tubular_tables " alpha:resize"' — compare
    bytes, never parse; the fixture's member commands append to the GLOBAL @trace, so it is filtered in the diff

- file: README.md
  why: line 40 is the existing one-sentence Tubular mention ("Optional: [Tubular](…) can style these tables. …")
       that S3 expands in place; line 34 already says "register the exact table before Tubular loads"
  pattern: markdown + ```tmux fenced block, as in the PRD §5 text
  gotcha: README.md is NOT the resolved PRD, but P1.M5.T3.S1 will rewrite it for the release — append the snippet,
    change nothing else, keep the soft-close warning sentence

- docfile: plan/001_fdc5bc2c748f/prd_snapshot.md
  why: BR6 ("Use the table name verbatim so custom statuslines can style it. No theme required.") and §5 text
  section: "3. Required behavior" table row BR6; "5. Optional feedback and troubleshooting" (the snippet)
- docfile: plan/001_fdc5bc2c748f/architecture/spec_gaps.md
  why: G20 — Tubular replaces the prefix mechanism and names leader tables after styles; README ordering note
  section: table row G20
- docfile: plan/001_fdc5bc2c748f/P1M4T1S1/research/notes.md
  why: F2 (client_key_table is per client), F7 (every entry starts from root), F11 (@trace is global)
  section: "Facts"
```

### Current Codebase tree (repository root; tests run as uid 1000, PATH=/usr/bin:/bin, LANG=C, `python3 -B`)

```bash
.
├── bind_repeat.tmux            # product entry point (P1.M3) — do not touch
├── scripts/bind-repeat.sh      # config-time adapter (P1.M2) — do not touch
├── README.md                   # line 40: the Tubular sentence S3 expands (75 lines today)
├── PRD.md, SPEC.md             # human-owned, read-only
└── tests/
    ├── brharness.py            # FROZEN harness (964 lines): Workspace, Server, PtyClient, Keymap, Fixture
    ├── test_input.py           # 557 lines: ProductCase 38–143 | S1 classes 144–268 | S2 classes 269–555 | main 556
    ├── test_control.py, test_isolation.py, test_server.py, test_client.py, test_fixtures.py
    ├── test_adapter.py, test_key.py, test_table.py, test_member.py, test_dispatcher.py
    ├── test_registration.py, test_reload.py, test_packaging.py
    └── (no tests/__init__.py — never create one)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
tests/test_input.py   # MODIFIED: + `import time` (sorted into the import block); + StatusLineKeymap,
                      #   + StatusLineTableTests (2 tests) appended before `if __name__ == "__main__":`
README.md             # MODIFIED: line 40 paragraph expanded to the Tubular snippet + ordering note (PRD §5)
plan/001_fdc5bc2c748f/P1M4T1S3/research/   # notes.md, probe_status.py, probe_status.log (this research)
```

No new file outside `research/`. No change to the product, the harness, or any other test module.

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL (R9): PtyClient.read_until() raises HarnessError on timeout and CONSUMES the matched bytes —
#   consume the baseline b"[root]" right after attach() (it is written at once, R1) so later reads see only new
#   redraws; wrap the positive reads so a timeout FAILS with a message instead of erroring.
# CRITICAL (R3/R10): the status redraw follows the key-table change immediately (+1 ms entry, +602 ms at
#   repeat-time 600, +0 ms early exit). Bounds: 1.0 s for the key-driven redraws, REPEAT_MS/1000 + 1.0 for the
#   timeout. Do not set status-interval (R4: 15 and 0 behave the same).
# CRITICAL (elapsed ≥ repeat-time): take time.monotonic() BEFORE sending the member key, never after
#   wait_table() returned — the poll can land a few ms late and the assertion would be flaky.
# CRITICAL (R6/R7): the status text is one styled run: '[alpha]' and '[root]' are contiguous; the default
#   status-style bytes (b"\x1b[30m\x1b[42m") are tmux's — assert text tokens only, never styles (BR6 "no theme").
# CRITICAL (R7): Server.snapshot("options") is BYTES; the fixture's member commands do set-option -ag @trace, so
#   the diff filters lines starting with b"@trace" (decode AFTER filtering or filter on bytes). The plugin's own
#   options are server-scoped (-s) and never appear in show-options -g — an identical snapshot is the real result.
# CRITICAL (R8): show-options -g prints '@tubular_tables " alpha:resize"' (tmux-quoted, leading space inside the
#   quotes, sorted by name) — compare whole lines as bytes/str, do not parse or re-quote.
# CRITICAL (R11): the server cannot be started twice and ProductCase.load starts it — the options bracket needs
#   an OVERRIDDEN load() in StatusLineTableTests that spells the same steps out (start_recorder → snapshot →
#   write_declarations → load_entrypoint → snapshot). Do not refactor ProductCase (S1/S2 share it).
# CRITICAL (F7): every entry starts from root — use self.enter(client, b"a", "alpha"), which asserts it.
# CRITICAL (parallel S2): S2 appends its classes to the same file. Place S3's block immediately before
#   `if __name__ == "__main__":` whatever precedes it; add only missing imports; never reformat existing code.
# GOTCHA: Keymap.conf_lines is a method (brharness.py 926) — override it exactly like S2's RootLeaderKeymap.
# GOTCHA: Workspace.checkout() refuses an existing destination: one Workspace per test (setUp does it).
# GOTCHA: PtyClient.send(b"a") sends one byte; arrow keys are bytes (S1 F3) — not needed here.
# GOTCHA: never %-format a string containing '#{…}' with a '%' inside; keep the status format a plain constant.
# GOTCHA: ruff default rules (E4, E7, E9, F): long lines fine, unused imports fail; run with python3 -B.
# GOTCHA: Level 4 mutations are temporary LIVE-SERVER option edits inside the named test, removed by the
#   inverse edit — never edit product files, never git checkout/stash (S2's work may be uncommitted).
```

## Implementation Blueprint

### Data models and structure

No ORM here — the "models" are module constants and two small classes:

```python
STATUS_LINE = "set -g status-format[0] '[#{client_key_table}]'"  # the whole synthetic status line: the live table
INERT_TUBULAR = (  # text only: Tubular is not installed (BR9); what a user may already have set
    "set -g @tubular_tables ' alpha:resize'",   # 'table:style' — the README's own table is 'resize-repeat'
    "set -g @tubular_alpha_color '#ffa066'",
)
```

The keymap is `Fixture.alpha_beta` (alpha {a, b}, beta {d}, prefix C-b) with the three lines appended to its conf.

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: MODIFY tests/test_input.py — imports
  - ADD: import time  (sorted after import termios; S2 added fcntl/pty/struct/termios already)
  - PRESERVE: every existing import, class and line order (S2 is committing into this file in parallel)

Task 2: CREATE class StatusLineKeymap(brharness.Keymap) — appended before `if __name__ == "__main__":`
  - IMPLEMENT: conf_lines() = the base conf lines + STATUS_LINE + INERT_TUBULAR (same sequence type as the base)
  - FOLLOW pattern: RootLeaderKeymap.conf_lines (tests/test_input.py 269–284)
  - NAMING: StatusLineKeymap; module helper status_line_keymap() builds
            StatusLineKeymap("alpha_beta", b"\x02", {"alpha": "ab", "beta": "d"}, {}, brharness.REPEAT_MS, None)
  - PLACEMENT: after S2's last class, before `if __name__`

Task 3: CREATE class StatusLineTableTests(ProductCase) — load() override + helpers + 2 tests
  - IMPLEMENT: load(km, declarations=None) with the options bracket (options_before / options_after_load);
    rendered(client, text, timeout); tubular_lines(snapshot); without_trace(snapshot);
    test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit;
    test_neither_the_load_nor_the_hot_path_writes_an_option
  - FOLLOW pattern: ProductCase (38–143) for setUp/attach/enter/press/table/wait_pane; LeaderCase (320–345)
    for helper style (small, documented, one observable each)
  - NAMING: test_<what is observed> long descriptive names like the rest of the module
  - DEPENDENCIES: Tasks 1–2
  - PLACEMENT: last class in the module, before `if __name__`

Task 4: MODIFY README.md — the Tubular snippet with the ordering note
  - REPLACE: the one-sentence mention at line 40 ("Optional: [Tubular](https://github.com/dabstractor/tubular-tmux)
    can style these tables.") by the PRD §5 text, verbatim, as a short paragraph + ```tmux block; KEEP the
    soft-close sentence of that paragraph ("[tmux-soft-close](…) is a separate project; **never** put …")
  - TEXT (PRD §5, verbatim): "For [Tubular](https://github.com/dabstractor/tubular-tmux), register the exact table
    **before loading Tubular**. Append rather than replacing existing styles. This snippet does not install the
    binding." + the code block (set -ag @tubular_tables ' resize-repeat:resize' / set -g @tubular_resize_color '#ffa066')
  - PRESERVE: every other line (the release rewrite is P1.M5.T3.S1's)

Task 5: VALIDATE — Level 1–4 below, three consecutive green runs, the three mutations
```

### Implementation Patterns & Key Details

```python
# ---- tests/test_input.py — APPENDED by P1.M4.T1.S3 (placed before `if __name__ == "__main__":`) ------------
# header addition: import time  (sorted after import termios)

STATUS_LINE = "set -g status-format[0] '[#{client_key_table}]'"  # the live table, verbatim, no theme (BR6)
INERT_TUBULAR = (  # text only — Tubular is not installed (BR9); these are what a user may already have set
    "set -g @tubular_tables ' alpha:resize'",
    "set -g @tubular_alpha_color '#ffa066'",
)


class StatusLineKeymap(brharness.Keymap):
    """alpha_beta plus the synthetic status line and two inert Tubular options in the server conf."""

    def conf_lines(self):
        return super().conf_lines() + (STATUS_LINE,) + INERT_TUBULAR   # match the base sequence type


def status_line_keymap():
    """Fixture.alpha_beta's keymap on the status-line conf."""
    return StatusLineKeymap("alpha_beta", b"\x02", {"alpha": "ab", "beta": "d"}, {}, brharness.REPEAT_MS, None)


class StatusLineTableTests(ProductCase):
    """BR6: the live table name reaches a plain status line verbatim — on entry, at the native timeout and on an
    early exit through a nonmember — and neither the load nor the hot path writes any option (above all @tubular_*)."""

    def load(self, km, declarations=None):
        """ProductCase.load with the options snapshot bracketed around the product load: the server must be running
        for a snapshot and ProductCase.load starts it, so the steps are spelled out here (the server starts once)."""
        self.km = km
        self.srv.start_recorder(km.conf_lines)
        self.options_before = self.srv.snapshot("options")
        path = self.ws.write_declarations(km.declarations if declarations is None else tuple(declarations))
        result = self.srv.load_entrypoint("explicit", self.ws.checkout(), declarations=path)
        self.options_after_load = self.srv.snapshot("options")
        return result

    def rendered(self, client, text, timeout):
        """Consume the status-line redraw that shows `text` (verbatim); a timeout is a failure with a message."""
        try:
            return client.read_until(text, timeout)
        except brharness.HarnessError:
            self.fail("the status line never showed %r within %.1f s" % (text, timeout))

    @staticmethod
    def tubular_lines(snapshot):
        return [line for line in snapshot.decode().splitlines() if line.startswith("@tubular")]

    @staticmethod
    def without_trace(snapshot):
        return b"\n".join(line for line in snapshot.splitlines() if not line.startswith(b"@trace"))

    def test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit(self):
        self.load(status_line_keymap())
        client = self.attach()
        self.rendered(client, b"[root]", 1.0)                    # R1: written whole, at once, on attach
        # live entry: prefix a — 'alpha' verbatim (R2: +1 ms). pressed is taken BEFORE the member key: the poll
        # of wait_table may land a few ms late and the lower bound below must hold.
        self.press(client, self.km.prefix, "prefix")
        pressed = time.monotonic()
        self.press(client, b"a", "alpha")
        self.rendered(client, b"[alpha]", 1.0)
        self.assertEqual(self.table(client), "alpha")
        # native timeout: no key; 'root' again once the window ended (R3: +602 ms at repeat-time 600)
        self.rendered(client, b"[root]", brharness.REPEAT_MS / 1000 + 1.0)   # bounded wait PAST repeat-time
        self.assertGreaterEqual(time.monotonic() - pressed, brharness.REPEAT_MS / 1000)
        self.assertEqual(self.table(client), "root")
        # early exit through a nonmember: 'd' is beta's member, not alpha's (R6: +0 ms, pane gets d once)
        self.enter(client, b"a", "alpha")
        self.rendered(client, b"[alpha]", 1.0)
        client.send(b"d")
        self.rendered(client, b"[root]", 1.0)
        self.assertEqual(self.table(client), "root")
        self.wait_pane(b"d")

    def test_neither_the_load_nor_the_hot_path_writes_an_option(self):
        self.load(status_line_keymap())
        self.assertEqual(self.options_after_load, self.options_before)       # R7: byte-identical
        self.assertEqual(self.tubular_lines(self.options_before),
                         ['@tubular_tables " alpha:resize"', '@tubular_alpha_color "#ffa066"'])   # R8: sorted
        client = self.attach()
        self.enter(client, b"a", "alpha")
        self.rendered(client, b"[alpha]", 1.0)
        client.send(b"d")
        self.rendered(client, b"[root]", 1.0)
        after = self.srv.snapshot("options")
        self.assertEqual(self.without_trace(after), self.without_trace(self.options_before))
        self.assertEqual(self.tubular_lines(after), self.tubular_lines(self.options_before))
        self.assertEqual(self.srv.run("show-options", "-gv", "status-format[0]").stdout.strip(),
                         "[#{client_key_table}]")                            # no restyle, no theme
```

The sequence, end to end: attach → `[root]` → prefix/`a` (timestamp before the key) → `[alpha]` → `[root]` at
≥ repeat-time → `enter(a)` again → `[alpha]` → `d` → `[root]`, table root, pane `b"d"`. No fixed sleep anywhere:
every wait is a bounded `read_until`.


### Integration Points

```yaml
SERVER CONF (fixture only, never the product):
  - add to: StatusLineKeymap.conf_lines (tests/test_input.py)
  - pattern: "set -g status-format[0] '[#{client_key_table}]'", "set -g @tubular_tables ' alpha:resize'",
             "set -g @tubular_alpha_color '#ffa066'"

README:
  - edit in: README.md line 40 (the "Optional: [Tubular] …" sentence), same section, before "## Installation"
  - pattern: PRD §5 paragraph + ```tmux block, verbatim; set -ag (append) for @tubular_tables, never set -g
```

No product, harness, migration or config change. No new option, env var or file.

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_input.py            # default rules (E4, E7, E9, F): unused imports fail; expected: clean
python3 -B -m py_compile tests/test_input.py && echo compiled
# Expected: zero errors. If errors exist, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
cd tests && PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_input.StatusLineTableTests -v
cd .. && PATH=/usr/bin:/bin LANG=C python3 -B tests/test_input.py -v
# Expected (module): S1's 4 tests + S2's 7 tests + test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit
#           + test_neither_the_load_nor_the_hot_path_writes_an_option — "Ran 13 tests … OK", zero skips.
# Each test owns a fresh server; the two S3 tests take ≈ 3–4 s together (one native expiry of 600 ms each).
# Run the module three times in a row — a sequence that passes only once is a timing bug, not a pass.
```

### Level 3: Integration Testing (System Validation)

```bash
# The measured facts still hold on the current product (a regression shows here first):
PATH=/usr/bin:/bin LANG=C python3 -B plan/001_fdc5bc2c748f/P1M4T1S3/research/probe_status.py | grep -v silence
# Expected: entry +1 ms, expiry +602/603 ms, early exit +0 ms, "options snapshot identical … True" three times.

# Every other module stays green (nothing in this item touches them):
for f in tests/test_*.py; do PATH=/usr/bin:/bin LANG=C python3 -B "$f" 2>&1 | tail -n 3 | head -n 1; done
# Expected: "OK" for every module.

# Frozen harness untouched:
git status --short tests/brharness.py scripts/ bind_repeat.tmux   # Expected: no output

# README: the snippet is verbatim and appended, nothing else changed:
git diff --stat README.md && git diff README.md | grep '^[+-]' | grep -v '^+++\|^---'
# Expected: only the line-40 paragraph changed; the ```tmux block equals PRD.md §5's.
```

### Level 4: Creative & Domain-Specific Validation (mutations — each MUST fail a named test)

```bash
# M1 — a "theme" hides the table: inside test_table_name_reaches_…, right after self.load(...), add
#      self.srv.run("set-option", "-g", "status-format[0]", "'mode'")
#      -> FAILS at rendered(client, b"[alpha]", 1.0) ("never showed b'[alpha]'"). Remove the line.
# M2 — auto-registration sneaks in: inside test_neither_the_load_…, right after self.load(...), add
#      self.srv.run("set-option", "-ag", "@tubular_tables", " beta:nav")
#      -> FAILS at tubular_lines(after) == tubular_lines(options_before). Remove the line.
# M3 (sanity, must still PASS): run test_neither_the_load_… with a doubled member command via the scratch
#      declarations argument: self.load(status_line_keymap(), ("bind-repeat a alpha 'set-option -ag @trace A ;; set-option -ag @trace A' | sed 's/ ;; / \\; /'", …))
#      is NOT needed — the fixture's own @trace growth already proves the filter: drop without_trace() and the
#      test FAILS on the @trace line; restore it and it passes. Run that once to see the filter do its job.
# Each mutation is a temporary line INSIDE the named test (after load()), removed by the inverse edit.
```

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check tests/test_input.py` clean; `python3 -B -m py_compile` OK
- [ ] `PATH=/usr/bin:/bin LANG=C python3 -B tests/test_input.py -v` → "Ran 13 tests … OK", zero skips, three times
- [ ] Every other `tests/test_*.py` module still OK
- [ ] `git status --short` shows changes only in `tests/test_input.py`, `README.md` (and the S3 `research/` notes)

### Feature Validation

- [ ] `[alpha]` verbatim ≤ 1 s after the entry press; `[root]` at ≥ repeat-time and ≤ repeat-time + 1 s with no key;
      `[root]` ≤ 1 s after the nonmember, which reached the pane once
- [ ] Options snapshot byte-identical before/after the load and after the sequence (minus `@trace`); the two
      seeded `@tubular_*` lines unchanged; `status-format[0]` unchanged
- [ ] M1 and M2 fail their named tests; M3 shows the `@trace` filter is load-bearing
- [ ] README snippet is PRD §5 verbatim (`set -ag`), with the ordering note; nothing else rewritten

### Code Quality Validation

- [ ] Follows ProductCase/LeaderCase helper style; long descriptive test names like the module
- [ ] S3's block sits before `if __name__ == "__main__":`; S1/S2 code untouched and unreordered
- [ ] No fixed sleeps (`while … time.sleep` loops): bounded `read_until`, `wait_table`, `wait_until` only
- [ ] No new dependency, option write, or harness change; `python3 -B`, no `tests/__init__.py`

### Documentation & Deployment

- [ ] Test docstrings cite BR6 and the research facts (R-numbers) like the rest of the module
- [ ] README ordering note consistent with README line 34 ("register the exact table before Tubular loads")
- [ ] Nothing else to document: no env var, no option, no new command

---

## Anti-Patterns to Avoid

- ❌ Don't assert status styles, colours or escape sequences — BR6 says the name is verbatim with NO theme
- ❌ Don't set `status-interval`, `repeat-time`, `initial-repeat-time` or `status-style` in the fixture
- ❌ Don't parse `show-options` output or re-quote it — compare whole lines as tmux printed them
- ❌ Don't take the expiry timestamp after `wait_table()` returned (late poll → flaky lower bound)
- ❌ Don't refactor `ProductCase.load` to make the bracket fit — S1/S2 share it; override in the subclass
- ❌ Don't add `tests/__init__.py`, don't run without `-B`, don't fixed-sleep, don't let `read_until` time out
      as an ERROR — catch it and `self.fail(...)` with the text that never appeared
- ❌ Don't "improve" the README beyond the PRD §5 snippet (the release rewrite is P1.M5.T3.S1)
- ❌ Don't install Tubular or a theme for the test — the options are inert text; the product must work without them
