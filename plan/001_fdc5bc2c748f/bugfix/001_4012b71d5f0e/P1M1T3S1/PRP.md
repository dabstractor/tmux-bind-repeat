# PRP P1.M1.T3.S1 — State the `'\;'` form for the `;` key in README removal and troubleshooting, with a test (BUG-003)

name: "PRP P1.M1.T3.S1 — BUG-003: README 'Remove one key' and the 'Group remains after editing' row state that a declared ';' key must be written '\\;' in both unbind-key calls; README-pinning TroubleshootingTests method + real-server proof beside the existing ';' fixture"
description: |
Documentation fix, test-first. README "Declaration rules" admits a quoted `;` as a KEY and the adapter binds it as
`KEY_ARG='\;'` (scripts/bind-repeat.sh 72-74), but "Remove one key" (README.md 181-193) shows only
`unbind-key -q -T <TABLE> <KEY>`. At the tmux CLI a bare `;` argument is a command separator (verified, PRD h3.2):
`tmux unbind-key -q -T semi ';'` exits 0 in silence and leaves the binding and its table; `'\;'` removes them.
This item adds one bullet under "Remove one key", one pointer in the "Group remains after editing" row AFTER the
substring `TroubleshootingTests` pins, and two tests in `tests/test_registration.py`: a README-reading method in
`TroubleshootingTests` and a real-server method in `InvalidInputTests` beside the existing `;` fixture (bare `;` →
rc 0 and nothing changes anywhere in the keymap; `'\;'` → member, table and prefix dispatcher gone). No runtime code:
`bind_repeat.tmux` and `scripts/bind-repeat.sh` are untouched. CHANGELOG and the suite count belong to P1.M1.T4.

## Goal

**Feature Goal**: A user who declared `bind-repeat ';' semi '…'` and follows the README removal recipe is told, in the
recipe itself and in the troubleshooting row that sends them there, that the key must be written `'\;'` in BOTH
`unbind-key` calls — the same escaping the plugin uses to bind it — and why a bare `;` silently does nothing.

**Deliverable**: (1) `README.md` — one new bullet under "**Remove one key.**" (after "Unbinding the last member of a
table removes the table itself.") and one clause appended to the "Group remains after editing" row after
`(see [Removal and uninstall](#removal-and-uninstall))`; (2) `tests/test_registration.py` —
`TroubleshootingTests.test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls` (new) and
`InvalidInputTests.test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds` (new, directly after
test 4, the `;` fixture). Nothing else.

**Success Definition**: TDD evidence — the README test fails before the README edit and passes after it; the real-server
test passes against the unchanged plugin (it pins the trap, it does not fix code). `cd tests && python3 -B -m unittest -v
test_registration.TroubleshootingTests test_registration.InvalidInputTests` → `OK`; `ruff check tests/test_registration.py`
clean; `sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh` and `shellcheck -x …` clean (files untouched); the full
suite `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` green (the orchestrator's final `test-suite` gate);
`git status --porcelain` shows only `README.md` and `tests/test_registration.py` changed by this item (plus whatever
P1.M1.T1.S1/T2.S1 still show); the pinned substring in `TroubleshootingTests` line ~1428 is byte-identical.

## User Persona

**Target User**: the dotfile author who declared `;` as a key (e.g. `bind-repeat ';' semi 'display-message -p semi'`),
renamed or deleted that declaration, and now follows the README to remove the stale group.

**Use Case**: They paste `tmux unbind-key -q -T semi ';'` and `tmux unbind-key -q -T prefix ';'` from the recipe with
their key substituted literally. Both print nothing, both exit 0 — and the group is still there. They land in the
"Group remains after editing" row.

**User Journey**: symptom → troubleshooting row → "write `'\;'` in both calls" → [Removal and uninstall](#removal-and-uninstall)
→ bullet with the reason (separator; `-q` hides the no-op) → both commands with `'\;'` → table gone, prefix entry gone.

**Pain Points Addressed**: PRD h3.2 (BUG-003) — "The user following the documented recipe for `;` believes the key is removed."

## Why

- **Business value**: the README supports `;` as a KEY (line 104) and the suite proves it installs; the removal path
  must be as true as the declaration path, or a documented feature leaves an unremovable group.
- **Integration**: docs-only; lands in README lines ~145 (row) and ~191-193 (bullets). The tests consume existing
  helpers only: `ProductCase.fixture/tpm_load/table/fresh_client`, `self.srv.run(..., check=False)`,
  `self.srv.snapshot("keys")`, module helper `unbind_group`, `ROOT`. P1.M1.T4.S1 (CHANGELOG `### Fixed`) and
  P1.M1.T4.S2 (README sweep + suite count) summarise it afterwards.
- **Problems solved and for whom**: the `;` user gets a working recipe; the maintainer gets a regression test that
  pins both the trap (rc 0, keymap unchanged) and the cure on a real server.

## What

1. **README "Remove one key"** — a fourth bullet: a declared `;` key must be written `\;` (quoted `'\;'` in a shell) in
   both calls — `tmux unbind-key -q -T <TABLE> '\;'` and `tmux unbind-key -q -T prefix '\;'` — the escaping the plugin
   itself uses when it binds; a bare `;` is tmux's command separator, so with `-q` the command exits 0 in silence and
   the binding and its table stay. Exact text under Implementation Patterns.
2. **README troubleshooting row "Group remains after editing"** — after `(see [Removal and uninstall](#removal-and-uninstall))`
   and before the closing ` |`, add: for a declared `;` key write `'\;'` in both calls — a bare `;` is a command
   separator and `-q` hides that nothing was unbound. The pinned substring stays verbatim; 3 cells, no `|` inside cells.
3. **README-pinning test** (`TroubleshootingTests`, NEW method; the existing method is not edited): the
   "## Removal and uninstall" section exists once, contains "**Remove one key.**", both `` `tmux unbind-key -q -T <TABLE> '\;'` ``
   and `` `tmux unbind-key -q -T prefix '\;'` `` and the words "command separator"; the "Group remains after editing" row
   exists once, has 3 cells, contains the pinned substring, and contains `'\;'` AFTER it, plus `#removal-and-uninstall`.
4. **Real-server test** (`InvalidInputTests`, NEW method directly after test 4): declare `;` in `semi`, load via TPM;
   snapshot the keymap; `run("unbind-key","-q","-T","semi",";",check=False)` → `(0,"","")`, keymap unchanged;
   same for `prefix` → `(0,"","")`, keymap unchanged; `unbind_group(self.srv, "\\;", "semi")` → `[0, 0]`;
   `list-keys -T semi` → `(1,"","table semi doesn't exist\n")`; `list-keys -T prefix "\\;"` → rc 1,
   "unknown key" on stderr; the dispatcher line is gone from `list-keys -T prefix`.
5. **Not in this item**: SPEC.md "Reload and removal" 96-107 (same gap; human-owned — spec_gaps.md item 1), the
   adapter's dispatcher-failure remedy in `bind_dispatcher` (scripts/bind-repeat.sh; spec_gaps.md item 5, pinned by
   `tests/test_dispatcher.py:45-47`), `bind_repeat.tmux`, `scripts/bind-repeat.sh`, CHANGELOG.md, README line 77 suite
   count (P1.M1.T4.S1/S2), the version row (~148) and "Why tmux 3.8a." paragraph (~80) (P1.M1.T2.S1), the path row
   (~149) (P1.M1.T1.S1).

### Success Criteria

- [ ] RED: before the README edit, `TroubleshootingTests.test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls`
      fails (`'\;'` absent from the section and the row); every other test is `ok`. GREEN after the edit: `OK`.
- [ ] `InvalidInputTests.test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds` passes on tmux 3.8a
      against the UNCHANGED plugin: bare `;` → rc 0, stdout/stderr empty, `snapshot("keys")` identical; `'\;'` →
      `semi` table gone (`table semi doesn't exist`), prefix `\;` entry gone.
- [ ] README: the section contains both `'\;'` commands verbatim and "command separator"; the row keeps the pinned
      substring byte-identical and gains the pointer after it; the heading "## Removal and uninstall" is unchanged
      (anchor `#removal-and-uninstall`), every other row unchanged.
- [ ] No shell file changed: `sh -n` and `shellcheck -x` clean; `git diff --stat` lists `README.md` and
      `tests/test_registration.py` only (for this item's hunks).
- [ ] Full suite green with zero skipped (the final `test-suite` gate); `ruff check tests/test_registration.py` clean.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes:
the exact README old/new text, both complete test methods with the helpers they call and the values those helpers
return (read from the existing `;` fixture and removal test), the Python quoting trap, the parallel items' hunks and
the run commands are all below.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/bug_analysis.md
  why: "## BUG-003" (lines 49-63) — the docs-only contract: both unbind-key calls with '\;', the reason (separator,
       -q hides the no-op), the pointer AFTER the pinned substring, tests = README assertion + real-server proof
       (bare ';' rc 0 and binding stays; '\;' → binding and table gone, member and prefix).
  critical: SPEC gap is human-owned (spec_gaps item 1); the dispatcher remedy is out of PRD scope (item 5).

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/external_deps.md
  why: lines 16-18 "`;` at the tmux CLI boundary" — a bare `;` argument is a command separator; `\;` is the literal
       key (the adapter passes `KEY_ARG='\;'` as one argv element); the verified behaviour of both unbind forms.

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/spec_gaps.md
  why: item 1 — SPEC.md 96-107 has the same gap, human-owned: do NOT edit SPEC.md. Item 5 — the adapter's
       dispatcher-failure remedy has the same latent gap: do NOT change scripts/bind-repeat.sh here.

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/system_context.md
  why: §3 harness — `ProductCase` (test_registration.py ~1193+) helpers `fixture(text, name=)`, `tpm_load(file=None)`,
       `table(name)`, `members(name)`, `fresh_client()`; `Server.run(*args, check=True)` → CompletedProcess with TEXT
       stdout/stderr (newlines kept); `Server.snapshot("keys")` = the whole-keymap oracle.
  gotcha: `unbind_group(server, key, table)` is a MODULE-level helper defined at ~1896 (after InvalidInputTests) —
       callable from any test method at run time; it passes the key as ONE argv element.

- file: scripts/bind-repeat.sh
  why: lines 59-74 `validate_key` — `';') KEY_ARG='\;' ;;` with the comment "a bare ';' argv element is a command
       separator at the tmux CLI boundary". This is the escaping the README bullet refers to. READ ONLY.
  gotcha: do not touch it; the shell-syntax and shellcheck gates must stay exactly as they are.

- file: README.md
  why: line 104 (KEY admits "a quoted `;`"); ~145 the "Group remains after editing" row; 179-193 "## Removal and
       uninstall" / "**Remove one key.**" with the code block and three bullets. Exact old/new under Implementation Patterns.
  gotcha: table rows are 3 cells, no `|` inside a cell (`tests/test_packaging.py` extracts recipes from README);
       T2 edits lines ~80 and ~148, T1 edits line ~149 — re-read the file and edit by exact text only.

- file: tests/test_registration.py
  why: `TroubleshootingTests` 1414-1430 (existing method pins the substring at 1428; T2 adds a NEW method here);
       `InvalidInputTests` 1663+, test 4 at 1770-1790 is the `;` fixture (values under Implementation Patterns);
       `unbind_group` 1896-1899; the removal test 2055-2097 shows the "gone table"/"gone key" shapes.
  pattern: `self.srv.run(..., check=False)` → `(returncode, stdout, stderr)` tuple compares; `assertRegex` with
       `r"bind-key\s+-T prefix\s+\\;\s+…"` for the padded prefix listing; `"\\;"` for every literal backslash.
  gotcha: `python3 -m unittest tests.test_registration.X` FAILS (no package) — run from inside `tests/`.

- url: https://github.com/tmux/tmux/blob/master/doc/tmux.1
  why: "Key Binding" / "unbind-key" — the key is one argument; the command parser treats `;` as a command separator,
       which is why the literal key must be escaped as `\;` at the CLI boundary.
  critical: not needed for the edit; it is the reference the README statement rests on.
```

### Current Codebase tree

```bash
# cwd /home/dustin/.config/tmux/plugins/tmux-bind-repeat (tmux 3.8a; Python 3; ruff 0.14; shellcheck 0.12)
bind_repeat.tmux          # entry point — UNTOUCHED (T1: path gate 158-180; T2: check_capabilities 66-94)
scripts/bind-repeat.sh    # adapter — UNTOUCHED (validate_key 59-74: ';') KEY_ARG='\;'
README.md                 # ~231 lines; this item: row ~145, bullets ~191-193 (T1: 149; T2: 80, 148; T4.S2: 77)
tests/test_registration.py# T1 landed (PathSubstitutionTests 1368); TroubleshootingTests 1414; InvalidInputTests 1663
                          # (test 4 = ';' fixture 1770); unbind_group 1896; IsolationTraceTests removal test 2055
tests/  19 files          # 263 tests on a clean tree; T1/T2 add ~6 before this item's 2
.prd/checks.json          # gates: shell-syntax (subtask), shellcheck (subtask), test-suite (final)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
README.md                  # MODIFIED: +1 bullet under "Remove one key"; +1 clause in the "Group remains after editing" row
tests/test_registration.py # MODIFIED: +1 method in TroubleshootingTests; +1 method in InvalidInputTests (after test 4)
# no new files; no shell changes
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: Python quoting. The README text is the three characters '\;' inside backticks. In test source EVERY
# backslash literal is written "\\;" (or r"\;"), never '\;' — that is an invalid escape sequence (SyntaxWarning on
# 3.12+, ruff W605). The existing ';' fixture does exactly this (lines 1787-1790). The README assertion strings:
#   "`tmux unbind-key -q -T <TABLE> '\\;'`"      and       "`tmux unbind-key -q -T prefix '\\;'`"
# CRITICAL: the pinned substring in TroubleshootingTests (line ~1428) must stay byte-identical:
#   "`tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>`"
#   The pointer goes AFTER "(see [Removal and uninstall](#removal-and-uninstall))" — i.e. after that substring.
# GOTCHA: at the harness boundary a ';' key is ONE argv element: self.srv.run("unbind-key", "-q", "-T", "semi", ";")
#   is exactly what a user's shell does with `tmux unbind-key -q -T semi ';'` (the shell strips the quotes).
#   The trap is NOT a harness artefact; do not "fix" it in brharness or bind-repeat.sh.
# GOTCHA: tmux prints "table semi doesn't exist" / "unknown key: …" on STDERR with rc 1 (3.8a) — use check=False and
#   compare (returncode, stdout, stderr); self.table(name) uses check=True and would raise on a gone table.
# GOTCHA: the prefix listing pads flag and key to the table's widest key ("bind-key  -T prefix \; switch-client …"):
#   pin it with a regex (r"bind-key\s+-T prefix\s+\\;\s+switch-client -T semi "), as the existing fixture does.
# GOTCHA: subset runs work only from inside tests/: cd tests && python3 -B -m unittest -v test_registration.X …
# GOTCHA: .prd/checks.json's shell-syntax gate runs `sh -n … validate.sh` but no validate.sh exists at the repo root
#   (only plan/…/validate.sh). Pre-existing, not this item's: do NOT create it; report it if the gate fails there.
# GOTCHA: T1 and T2 are editing README.md (149; 80 and 148) and test_registration.py concurrently. Line numbers above
#   InvalidInputTests drift by ~+45 once T2 lands. Re-read before each edit; exact-text edits on YOUR lines only.
# DOCS: README rows keep 3 cells and no '|' inside cells; the heading "## Removal and uninstall" is unchanged so the
#   GitHub anchor #removal-and-uninstall keeps resolving (README links to it in four places; tests pin it).
```

## Implementation Blueprint

### Data models and structure

No data models (docs-only). The contract is two tests and two README hunks:

```python
class TroubleshootingTests(unittest.TestCase):
    def test_the_troubleshooting_table_has_the_startup_stale_group_and_file_failure_rows   # existing — DO NOT EDIT
    def test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes  # T2's — do not touch
    def test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls              # NEW (this item)

class InvalidInputTests(ProductCase):
    def test_trailing_separator_dash_and_semicolon_keys_bind_the_documented_way              # test 4, existing — DO NOT EDIT
    def test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds             # NEW (this item), directly after test 4
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: git status --porcelain      # expect M README.md, M bind_repeat.tmux, M tests/test_registration.py (T1/T2 in flight); never revert them
  - RUN: cd tests && python3 -B -m unittest -v test_registration.TroubleshootingTests test_registration.InvalidInputTests
    EXPECT: OK — the baseline (note the "Ran N tests" number)
  - RUN: sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh   # clean before you start

Task 1: RED — the README-pinning test (tests/test_registration.py)
  - ADD in TroubleshootingTests, after the existing method (and after T2's if it is already there):
        test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls   (code below)
  - ADD in InvalidInputTests, directly after test 4 (ends with the list-keys -T prefix "\\;" assertion at ~1790):
        test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds   (code below)
  - RUN: the subset command   EXPECT: FAILED — only the README test fails ('\\;' absent); the real-server test passes
    (it pins tmux behaviour, not the docs). Record it (TDD evidence).

Task 2: GREEN — README.md (exact-text edits; re-read the file first — T1/T2 edit lines 80, 148, 149)
  - EDIT 1: the "Group remains after editing" row → new text below (pinned substring verbatim, pointer after it)
  - EDIT 2: under "**Remove one key.**", insert the new bullet after "- Unbinding the last member of a table removes the table itself."
  - RUN: the subset command   EXPECT: OK

Task 3: VALIDATE (Validation Loop) and report
  - RUN: ruff check tests/test_registration.py; the sh -n/shellcheck line; the full suite
  - RUN: git status --porcelain; git diff --stat; confirm only README.md and tests/test_registration.py carry your hunks
  - REPORT for P1.M1.T4.S1/S2: the CHANGELOG "### Fixed" line below and the suite count from the actual run
```

### Implementation Patterns & Key Details

**Test 1 — `TroubleshootingTests.test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls` (new method):**

```python
    def test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls(self):
        """BUG-003: README admits a quoted ';' as a KEY and the adapter binds it as '\\;', so the removal recipe must
        say the key is written '\\;' in BOTH unbind-key calls (a bare ';' is a tmux command separator and -q hides the
        no-op), and the 'Group remains after editing' row must point at that after the text pinned above."""
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        heads = [i for i, line in enumerate(lines) if line == "## Removal and uninstall"]
        self.assertEqual(len(heads), 1, heads)                        # the anchor #removal-and-uninstall
        end = next((i for i in range(heads[0] + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
        section = "\n".join(lines[heads[0]:end])
        self.assertIn("**Remove one key.**", section)
        self.assertIn("`tmux unbind-key -q -T <TABLE> '\\;'`", section)   # both calls, the adapter's own escaping
        self.assertIn("`tmux unbind-key -q -T prefix '\\;'`", section)
        self.assertIn("command separator", section)                       # the reason is stated
        rows = [line for line in lines if line.startswith("| Group remains after editing |")]
        self.assertEqual(len(rows), 1, rows)
        self.assertEqual(rows[0].count("|"), 4, rows[0])                  # still 3 cells
        pinned = "`tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>`"
        self.assertIn(pinned, rows[0])                                   # the text the sibling test pins, verbatim
        self.assertIn("'\\;'", rows[0][rows[0].index(pinned) + len(pinned):])   # the pointer comes AFTER it
        self.assertIn("#removal-and-uninstall", rows[0])
```

**Test 2 — `InvalidInputTests.test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds` (new, after test 4):**

```python
    # ---- test 4b (BUG-003): the removal recipe's trap for the ';' key, on a real server
    def test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds(self):
        """BUG-003: at the tmux CLI boundary a bare ';' argv element is a command separator, so `unbind-key -q -T
        semi ';'` exits 0 in silence and changes nothing (the README trap); written '\\;' — the adapter's KEY_ARG — in
        both calls it removes the member, its table (last member) and the prefix dispatcher (R2, R5)."""
        path = self.fixture("bind-repeat ';' semi 'display-message -p semi'\n")
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        member = "bind-key -r -T semi \\; display-message -p semi\n"
        dispatcher = r"bind-key\s+-T prefix\s+\\;\s+switch-client -T semi \\; send-keys -K \\; refresh-client\n"
        self.assertEqual(self.table("semi"), member)
        self.assertRegex(self.table("prefix"), dispatcher)
        before = self.srv.snapshot("keys")
        for table in ("semi", "prefix"):                                # the documented recipe with the key written bare
            cp = self.srv.run("unbind-key", "-q", "-T", table, ";", check=False)
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), table)   # -q: silent, rc 0
        self.assertEqual(self.srv.snapshot("keys"), before)             # and NOT ONE binding changed
        self.assertEqual(unbind_group(self.srv, "\\;", "semi"), [0, 0])   # the README's '\;' in both calls
        cp = self.srv.run("list-keys", "-T", "semi", check=False)       # the last member took the table
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", "table semi doesn't exist\n"))
        cp = self.srv.run("list-keys", "-T", "prefix", "\\;", check=False)
        self.assertEqual((cp.returncode, cp.stdout), (1, ""))           # the dispatcher is gone
        self.assertIn("unknown key", cp.stderr)
        self.assertNotRegex(self.table("prefix"), dispatcher)
```

**README.md edits (exact old → new):**

```markdown
# (a) troubleshooting row, line ~145 — OLD (unique by its first cell):
| Group remains after editing | Unbind both old entries explicitly; never clear a shared table. | A reload only adds and replaces: deleting or renaming a declaration leaves the old entries bound. Unbind both — `tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>` — then restore your previous prefix binding, if any (see [Removal and uninstall](#removal-and-uninstall)). |
# NEW (only the tail of the third cell changes):
| Group remains after editing | Unbind both old entries explicitly; never clear a shared table. | A reload only adds and replaces: deleting or renaming a declaration leaves the old entries bound. Unbind both — `tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>` — then restore your previous prefix binding, if any (see [Removal and uninstall](#removal-and-uninstall)); for a declared `;` key write `'\;'` in both calls — a bare `;` is a command separator and `-q` hides that nothing was unbound. |

# (b) "Remove one key" bullets, line ~192 — OLD (last bullet before it; insert AFTER this line):
- Unbinding the last member of a table removes the table itself.
# NEW (the line above, then this bullet):
- Unbinding the last member of a table removes the table itself.
- A declared `;` key must be written `\;` — quoted as `'\;'` in a shell — in **both** calls: `tmux unbind-key -q -T <TABLE> '\;'` and `tmux unbind-key -q -T prefix '\;'`. That is the escaping the plugin itself uses when it binds the key. A bare `;` is tmux's command separator: with `-q` the command exits 0 in silence and the binding and its table stay.
```

Both edits keep the heading, the code block, the other two bullets and every other row byte-identical.

**CHANGELOG line to REPORT (not edit) for P1.M1.T4.S1:**
`- Documented that a declared \`;\` key must be written \`'\;'\` in both \`unbind-key\` calls of the removal recipe: a bare \`;\` is a tmux command separator and \`-q\` hid that nothing was unbound (BUG-003).`

### Integration Points

```yaml
DOCS:
  - README.md: "Group remains after editing" row (~145), new bullet under "**Remove one key.**" (~192)
    CHANGELOG [Unreleased] "### Fixed" and README line 77 suite count → P1.M1.T4.S1/S2 (report, do not edit)
TESTS:
  - tests/test_registration.py:
    add: TroubleshootingTests.test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls
         InvalidInputTests.test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds
CONFIG: none
RUNTIME: none — bind_repeat.tmux and scripts/bind-repeat.sh are NOT modified
GATES (orchestrator, required): shell-syntax (subtask) `sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh`;
  shellcheck (subtask) `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh`; test-suite (final)
  `python3 -B -m unittest discover -s tests -p 'test_*.py' -v`
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_registration.py                      # expected: All checks passed! (W605 would catch a '\;' literal)
sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh      # expected: no output (files untouched)
shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh       # expected: no findings (validate.sh at the root is absent — pre-existing)
git diff --stat -- bind_repeat.tmux scripts/bind-repeat.sh  # expected: only T1/T2 hunks, none of yours
```

### Level 2: Unit Tests (the deliverable; TDD)

```bash
cd tests
# RED (after Task 1): exactly one failure — the README test; the real-server test passes (tmux facts, not docs)
python3 -B -m unittest -v test_registration.TroubleshootingTests test_registration.InvalidInputTests
# GREEN (after Task 2): Ran N tests … OK
python3 -B -m unittest -v test_registration.TroubleshootingTests test_registration.InvalidInputTests
# Full suite — the orchestrator's final test-suite gate runs this too; it must be green when you exit:
cd .. && python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3     # expected: OK (no failures, no errors, no skipped)
```

### Level 3: The PRD's own reproduction, by hand (disposable server — optional, read-only against the repo)

```bash
S=$(mktemp -u); tmux -f /dev/null -S "$S" new-session -d
tmux -S "$S" bind-key -r -T semi '\;' display-message -p semi
tmux -S "$S" unbind-key -q -T semi ';'; echo "rc=$?"                 # rc=0 …
tmux -S "$S" list-keys -T semi                                       # … and the binding is still listed (the trap)
tmux -S "$S" unbind-key -q -T semi '\;'; tmux -S "$S" list-keys -T semi; echo "rc=$?"   # "table semi doesn't exist", rc=1
tmux -S "$S" kill-server; rm -f "$S"
```

### Level 4: "The tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Mutate the README bullet away (in a COPY you restore): the README test must fail.
cp README.md /tmp/README.bak && sed -i "s|tmux unbind-key -q -T prefix '\\\\\\;'|tmux unbind-key -q -T prefix ';'|" README.md
grep -c "unbind-key -q -T prefix '\\\\;'" README.md     # 0 = mutated
(cd tests && python3 -B -m unittest test_registration.TroubleshootingTests 2>&1 | tail -1)   # expected: FAILED
cp /tmp/README.bak README.md && git diff --stat -- README.md                               # restored (T1/T2 hunks only + yours later)
# 4b. Mutate the real-server test's cure: in a COPY of the test, call unbind_group(self.srv, ";", "semi") instead of
#     "\\;" — the "table semi doesn't exist" assertion fails. Restore the file.
# 4c. Stability: run the subset three times (snapshot comparisons must not flake):
for i in 1 2 3; do (cd tests && python3 -B -m unittest test_registration.InvalidInputTests 2>&1 | tail -1); done   # OK, OK, OK
```

## Final Validation Checklist

### Technical Validation

- [ ] Levels 1-4 completed; `ruff check tests/test_registration.py` clean; `sh -n` and `shellcheck -x` clean; no shell file changed
- [ ] Subset `Ran … OK`; full suite `OK`, zero skipped (the final `test-suite` gate)
- [ ] Mutation 4a makes the README test FAIL; files restored byte-identical

### Feature Validation

- [ ] README "Remove one key" contains `` `tmux unbind-key -q -T <TABLE> '\;'` `` and `` `tmux unbind-key -q -T prefix '\;'` `` and "command separator"
- [ ] The "Group remains after editing" row keeps the pinned substring verbatim, has 3 cells, and gains `'\;'` AFTER it
- [ ] Real-server test: bare `;` → `(0, "", "")` twice and `snapshot("keys")` unchanged; `'\;'` → `semi` table gone, prefix `\;` entry gone
- [ ] Heading "## Removal and uninstall" and the anchor `#removal-and-uninstall` unchanged; every other row unchanged

### Code Quality Validation

- [ ] Every backslash literal in the tests is `"\\;"` / `r"…\\;…"`; no `'\;'` escape anywhere in the source
- [ ] New test names exactly as in "Data models"; existing test 4 and the existing TroubleshootingTests method untouched
- [ ] No file beyond the two deliverables; T1's/T2's in-flight hunks untouched; SPEC.md, PRD.md, CHANGELOG.md, README line 77 untouched

### Documentation & Deployment

- [ ] The bullet names the reason (separator, `-q` hides the no-op) and "the escaping the plugin itself uses"
- [ ] Result reports the CHANGELOG line and the suite count for P1.M1.T4.S1/S2 (not edited here)

## Anti-Patterns to Avoid

- ❌ Don't touch `bind_repeat.tmux`, `scripts/bind-repeat.sh` (the dispatcher remedy is spec_gaps item 5, out of scope), SPEC.md, PRD.md, CHANGELOG.md, README line 77/80/148/149
- ❌ Don't write `'\;'` in Python source — `"\\;"` or a raw string; don't change the pinned substring in the existing TroubleshootingTests method
- ❌ Don't put the pointer BEFORE the pinned text in the row, don't add a `|` inside a cell, don't rename the heading
- ❌ Don't "fix" the trap in brharness or mock the server — the test's value is the real `tmux` rc 0 on a bare `;`
- ❌ Don't use `self.table("semi")` after the table is gone (check=True raises) — `self.srv.run("list-keys", "-T", "semi", check=False)`
- ❌ Don't run subsets as `python3 -m unittest tests.test_registration.…` (import error) — run from inside `tests/`
- ❌ Don't rewrite whole files or reformat neighbours; T1/T2 are editing README and test_registration.py concurrently

---

**Confidence Score**: 9/10 — docs-only with both hunks given verbatim, both tests written against helpers whose return values were read from the existing `;` fixture and removal test, the Python quoting trap and the parallel items' lines mapped; the residual risk is a merge-adjacency in the troubleshooting table if T1/T2 land at the same moment (sequential landing is the plan).
