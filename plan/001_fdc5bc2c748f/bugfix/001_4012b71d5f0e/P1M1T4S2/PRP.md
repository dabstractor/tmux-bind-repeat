---
name: "PRP P1.M1.T4.S2 — docs-only: sweep README.md against the three shipped fixes (BUG-001/002/003) and refresh the 'Supported tmux / OS' 3.8a row with the REAL suite count and run date from an actual OK run; no other file touched"
description: |
  Mode B changeset-level README sweep. The per-row docs already rode with P1.M1.T1.S1, P1.M1.T2.S1 and
  P1.M1.T3.S1 (Mode A). This item (a) runs the full release suite on tmux 3.8a from a fresh copy at a path
  containing a space and writes the real `Ran N tests` count + run date into the 3.8a row — never an
  invented number; (b) checks a fixed list of README statements against the shipped code/tests and fixes
  only drift (a statement the fixes made untrue); (c) re-runs the README-reading tests against the final
  text. Mock nothing. Do not edit SPEC.md, PRD.md, CHANGELOG.md (owned by the parallel P1.M1.T4.S1) or any test.
---

# PRP P1.M1.T4.S2 — README sweep + verified suite count

## Goal

**Feature Goal**: `README.md` is consistent with the behaviour shipped by P1.M1.T1.S1 (BUG-001: `#(` refused
in the plugin path), P1.M1.T2.S1 (BUG-002: unreadable `tmux -V` schemes refused at the floor) and P1.M1.T3.S1
(BUG-003: the `'\;'` removal note), and the tmux 3.8a row of the **Supported tmux / OS** table carries the
real test count and run date of an actual passing run of the full release suite.

**Deliverable**: `README.md` only — (1) the 3.8a row's `Suite` and `Date` cells updated from a real run;
(2) drift fixes, if any, each justified by a quoted line of the shipped code or a README-pinning test;
(3) a short report (in your final message, not a file) listing every location checked, the verdict, the
run's `Ran N tests in Xs` / `OK` lines and `uname -srm`.

**Success Definition**:
- The 3.8a row reads `OK — N tests, 0 skipped` (U+2014 em dash, exactly as today) with N taken verbatim
  from the `Ran N tests` summary of a full-suite run that ended with the bare final line `OK` and zero
  `... skipped` lines, and `Date` = that run's `date +%F`. If the suite cannot be run to OK, the row is
  left unchanged and the report says why.
- Every README statement in the sweep checklist below has been checked against the shipped code/tests;
  only statements the three fixes made **untrue** were edited; everything else is byte-identical.
- The README-reading tests (`TroubleshootingTests`, the two `IsolationTraceTests` recipe tests, T3.S1's
  `InvalidInputTests` semicolon test) pass against the final text; the full suite is green.
- `git status --porcelain` shows `README.md` as the only file changed by this item (whatever
  P1.M1.T3.S1 / P1.M1.T4.S1 left uncommitted in the tree is not yours — do not stage, revert or "fix" it).

## Why

- **Business value**: the Supported tmux / OS table is the release's proof of verification; its count is
  hand-maintained (nothing in `tests/run_matrix.py` or `tests/test_release.py` generates or pins it), and
  the three fix items added tests, so the row is stale the moment they land. A reader who counts the
  suite output and gets a different number loses trust in the whole table.
- **Integration**: closes the documentation for the v1.0.0 bug-fix changeset. The per-fix README text
  (troubleshooting rows, floor paragraph, removal bullet) was written by T1.S1/T2.S1/T3.S1; this item
  only verifies the cross-section statements (Installation, Limitations, Reload and upgrade, Development,
  Declaration rules, anchors) still hold and refreshes the count.
- **Boundaries**: P1.M1.T4.S1 (parallel) writes `CHANGELOG.md` `### Fixed` **from the final README** —
  its PRP says "no README edit". Do not touch `CHANGELOG.md`; do not rename or remove README headings or
  troubleshooting-row first cells (CHANGELOG prose xrefs and anchors depend on them).

## User Persona

**Target User**: a tmux user reading the GitHub README deciding whether to install, and a maintainer
re-running the suite and comparing the count.

**Use Case**: "Which tmux versions are verified, by how many tests, when?" and "does the README still
tell the truth about the floor, the path gate and removing a `;` key?"

**Pain Points Addressed**: a stale hand-maintained count; prose written before the fixes that no longer
matches the shipped gate behaviour.

## What

### Success Criteria

- [ ] The 3.8a row's Suite cell holds `OK — N tests, 0 skipped` where N equals the `Ran N tests` line of
      a real, recorded full-suite run (run from a fresh copy of the repository at a path containing a
      space, on tmux 3.8a), and the Date cell holds that run's date. No other cell of that row changes.
- [ ] If (and only if) the full suite did not end `OK` with zero skips, the row is untouched and the
      report explains the failure (last 40 lines of the run log).
- [ ] Each item of the sweep checklist (Implementation Blueprint → Task 3) has a recorded verdict;
      every edit is a drift fix with a one-line justification quoting `bind_repeat.tmux`,
      `scripts/bind-repeat.sh` or the pinning test that made the old text untrue.
- [ ] Every `](#anchor)` in README resolves to a README heading; `SPEC.md#standalone-implementation-checklist`
      resolves (SPEC.md line 7). No heading text changed.
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -k TroubleshootingTests -k IsolationTraceTests -k InvalidInputTests -v`
      → ends `OK`, no skips (run before **and** after the row edit).
- [ ] The orchestrator gates pass: `sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh`;
      `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh`;
      `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` (final suite, run by the orchestrator
      after you exit — never promise it will be skipped).
- [ ] Only `README.md` changed. CHANGELOG.md / SPEC.md / PRD.md / tests / scripts / plan untouched.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed?" — Yes: the exact row,
the exact pinned strings, the exact commands, the exact code lines the prose describes and a verdict rule
for every sweep location are below. No research is required at implementation time beyond running the
listed commands.

### Documentation & References

```yaml
# MUST READ - the artifact under edit and the tests that pin it
- file: README.md
  why: the only file you edit. 232 lines. Line map (current): 19 Installation, 21 floor sentence,
       68 "How it loads", 70 ## Supported tmux / OS, 72-73 table prose (suite command), 77 the 3.8a row,
       79 "Tested and rejected…", 82 the single-line "**Why tmux 3.8a.**" paragraph,
       84-98 Public interface table, 100-110 Declaration rules (104 = KEY rule naming the quoted `;`),
       136-155 Troubleshooting table (one row per line), 157-171 Limitations (169 = "tmux 3.8 and older…"),
       173-178 Reload and upgrade (177 = Upgrade paragraph with the changed-alias refusal),
       179-208 Removal and uninstall (181 "**Remove one key.**", 188-191 bullets, 193 uninstall recipe),
       210-218 Development (216 = suite command, 218 = run_matrix --dry-run), 220-231 License / See also.
  pattern: one table row per line; one paragraph per line; em dash U+2014 in "OK — 263 tests, 0 skipped"
  gotcha: TroubleshootingTests builds its "table" from EVERY README line that starts with "|" and the
          floor paragraph must stay ONE line starting exactly with "**Why tmux 3.8a.**" — never rewrap.

- file: tests/test_registration.py
  why: README-reading tests whose pins you must not break (lines 1447-1497 TroubleshootingTests:
       test_the_troubleshooting_table_has_the_startup_stale_group_and_file_failure_rows,
       test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes,
       test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls — the last is T3.S1's).
       Pinned verbatim: "(or a line break, or `$NAME`, `${NAME`, `#{` or `#(`)", the two unbind calls
       "`tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>`" followed later
       in the same row by "'\\;'" and "#removal-and-uninstall"; exactly one row beginning
       "| `tmux-bind-repeat: tmux <version> is not supported" that contains "`tmux openbsd-7.6`" and
       "scheme"; exactly one line beginning "**Why tmux 3.8a.**" containing "`tmux openbsd-7.6`";
       "## Removal and uninstall" exactly once with "**Remove one key.**", both `'\;'` calls and
       "command separator" in that section. Recipe tests: IsolationTraceTests
       test_the_removal_snippet_unbinds_exactly_the_two_bindings_and_is_idempotent (line ~2147) and
       test_the_uninstall_recipe_removes_alias_record_and_readiness_only_and_is_idempotent (~2192).
       Behaviour test from T3.S1: InvalidInputTests
       test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds (~1862).
  gotcha: tests/ has NO __init__.py — run subsets only via `discover -s tests -k <pattern>`;
          `python3 -m unittest tests.test_registration.X` fails on `import brharness`.

- file: tests/test_release.py
  why: SINGLE_COMMAND (line 20) is the README's suite command; FreshCloneSuiteTests (81-123) git-clones
       ROOT to a path containing a space and re-runs the suite inside with BIND_REPEAT_RELEASE_INNER=1,
       asserting rc 0, last stderr line exactly "OK", no "... skipped", "Ran N tests in Xs", N >= 50.
       This is why the full run takes minutes and why unittest's summary is on STDERR.
  gotcha: neither this file nor run_matrix.py pins the README count — the number is only ever read from
          a real run's summary line.

- file: bind_repeat.tmux
  why: the shipped behaviour the prose describes. Lines 68-91 (T2.S1): `tmux -V` is read as an optional
       "tmux " prefix, an optional "next-", then MAJOR.MINOR at the very start, any suffix; any other
       prefix ("tmux openbsd-7.6", "foo-3.9") → `tmux <reported> is not supported (need >= 3.8)` (L91);
       an empty `-V` → `cannot determine the tmux version …` (L84 — PRE-EXISTING, not in commit ea593db,
       so NOT drift you must document). Lines 174-189 (T1.S1): the plugin-path gate refuses `$NAME`,
       `${NAME`, `#{` and `#(`. Commit 1b3b0d4 contains no `command-alias[` change → the alias text is
       unchanged → the README "changed after this checkout registered it" refusal is still accurate.
  pattern: grep -n 'next-\|not supported\|cannot determine' bind_repeat.tmux ; grep -n '#(' bind_repeat.tmux

- file: scripts/bind-repeat.sh
  why: lines 60-61 — `';') KEY_ARG='\;' ;;` at line 60 — the escaping the T3.S1 README bullet
       describes (locate it with grep -n "KEY_ARG=" scripts/bind-repeat.sh).

- file: CHANGELOG.md
  why: READ ONLY. Owned by the parallel P1.M1.T4.S1 (one "### Fixed" block under "## [Unreleased]",
       written from the final README). Never edit it; report anything odd instead.

- file: validate.sh
  why: root gate script added by T1.S1 (sh -n both scripts, requires shellcheck, runs the suite). The
       README Development section does not mention it and T1.S1 is Complete without a mention → not drift.

- file: plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py
  why: existing stdlib, read-only link/anchor checker (modes: selftest, headings, links, readme→spec,
       refs, prose-xref, xdoc-version). Optional; the self-contained snippet in Task 4 is sufficient.

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/P1M1T4S2/research/notes.md
  why: this item's research findings (line map, pins, verdict plan) — the same facts, condensed.

- url: https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#headings
  why: GitHub heading anchors: lowercase, punctuation dropped (a dropped "/" leaves its surrounding
       spaces, so "Supported tmux / OS" → "supported-tmux--os"), spaces → hyphens.
  critical: "## Supported tmux / OS" → #supported-tmux--os (two hyphens); "## Removal and uninstall" →
            #removal-and-uninstall; "## A different leader" → #a-different-leader.
```

### Current codebase tree (relevant part)

```bash
tmux-bind-repeat/
├── README.md                 # 232 lines — the ONLY file this item edits
├── CHANGELOG.md              # T4.S1 (parallel) — read only
├── SPEC.md  PRD.md  LICENSE  # human-owned, never edit (SPEC.md:7 "## Standalone implementation checklist")
├── bind_repeat.tmux          # 68-91 version floor (T2.S1); 174-189 path gate incl. '#(' (T1.S1)
├── scripts/bind-repeat.sh    # 60-61 KEY_ARG='\;' (BUG-003 reference)
├── validate.sh               # orchestrator gate script (sh -n, shellcheck, suite)
└── tests/
    ├── brharness.py          # imported by every test (tests/ on sys.path only via discover)
    ├── run_matrix.py         # release matrix; copies the working tree to a path with a space (136-148, 270-275)
    ├── test_release.py       # SINGLE_COMMAND; FreshCloneSuiteTests (nested clone run)
    └── test_registration.py  # TroubleshootingTests 1447-1497; IsolationTraceTests 2022+; InvalidInputTests 1730+
```

### Desired codebase tree with files to be added and responsibility of file

```bash
# No file is added. README.md is modified in place:
README.md
├── line 77  (Supported tmux / OS, 3.8a row): Suite cell → "OK — N tests, 0 skipped" (real N), Date cell → run date
└── anywhere a sweep-checklist statement is found UNTRUE: minimal in-place wording fix, nothing else
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: the row's dash is an em dash (U+2014): "OK — 263 tests, 0 skipped". Copy the existing cell and
#           change only the digits and the date; a retyped hyphen changes the table's text.
# CRITICAL: unittest prints "Ran N tests in Xs" and "OK" to STDERR. Capture with `> suite.log 2>&1`.
# CRITICAL: the final line must be exactly "OK" — "OK (skipped=n)" and "FAILED (failures=n, errors=m)" both
#           mean the row must NOT be updated.
# GOTCHA:   `grep -c '\.\.\. skipped' suite.log` prints 0 AND exits 1 when nothing matched — that is the
#           passing case; do not run it under `set -e`.
# GOTCHA:   the suite re-clones itself (FreshCloneSuiteTests) and takes 3-7 minutes at ~263+ tests
#           (measured: 175 s inner, 350 s outer). Use a timeout of at least 1800 s; never run it in the
#           foreground with the default tool timeout.
# GOTCHA:   the count is NOT the number of `def test_` lines (HEAD has 249 of those but the suite says 263:
#           tests are also generated). Never derive N by counting source.
# GOTCHA:   expected N > 263 (T1.S1, T2.S1 committed with tests; T3.S1 adds two). If the run reports 263 or
#           fewer, the copy probably predates the fix tests — check
#           `grep -c test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls tests/test_registration.py`
#           in the copy (must print 1) before trusting or writing the number.
# GOTCHA:   `tmux -V` must print "tmux 3.8a" and `uname -srm` must print "Linux 7.3.9-arch1-1 x86_64" on this
#           host. If uname differs, leave the OS cell alone (contract: count and date only) and report it.
# GOTCHA:   TroubleshootingTests reads EVERY line starting with "|" — adding any new table line anywhere, or
#           rewrapping a row, changes what it sees. Keep all pinned substrings verbatim.
# GOTCHA:   the parallel T4.S1 writes CHANGELOG bullets from the final README: keep heading names and each
#           troubleshooting row's first cell exactly as they are.
# GOTCHA:   tests/ has no __init__.py: subset runs must use `python3 -B -m unittest discover -s tests -p ... -k ...`.
```

## Implementation Blueprint

### Data models and structure

None — documentation only. The only "data" is the row, which must keep this exact shape (5 cells, 6 pipes):

```
| 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — <N> tests, 0 skipped | <YYYY-MM-DD> | reference version: timings in this README were measured on it |
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PRE-FLIGHT — the input contract (the final state of T1.S1, T2.S1, T3.S1) must be present
  - RUN: git log --oneline -3            # expect ea593db (T2.S1) and 1b3b0d4 (T1.S1) in the first three
  - RUN: grep -n "A declared \`;\` key must be written" README.md      # T3.S1 bullet, expect 1 hit
  - RUN: grep -n "openbsd-7.6" README.md                               # expect hits in the row and the floor paragraph
  - RUN: grep -n "or \`#(\`)" README.md                                  # T1.S1 row text, expect 1 hit
  - RUN: grep -c test_the_removal_recipe_states_the_escaped_semicolon_key_in_both_calls tests/test_registration.py   # expect 1
  - RUN: tmux -V && uname -srm && date +%F   # "tmux 3.8a" / "Linux 7.3.9-arch1-1 x86_64" / the run date
  - IF any expectation fails: STOP. Do not write T3.S1's or a sibling's text yourself; report which input
    is missing. (The sweep is defined against the shipped fixes, not against your reconstruction of them.)
  - RUN: cp README.md /tmp/README.before.P1M1T4S2.md   # your own baseline for the final diff review

Task 1: RUN THE README-READING TESTS AGAINST THE INPUT TEXT (baseline, fast)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_registration.py' -k TroubleshootingTests -k IsolationTraceTests -k InvalidInputTests -v
  - EXPECT: final line "OK", no "... skipped" lines. Record the "Ran N tests" line (this N is the subset,
    not the table number). If this fails before you edit anything, STOP and report — the input contract
    (T3.S1) is not green.

Task 2: THE SWEEP — read each location and record a verdict (edit ONLY on drift)
  - DRIFT means: the statement is now FALSE, or it describes behaviour the three fixes changed.
    "Could be more complete" is NOT drift — leave it. Do not improve prose, do not rewrap lines.
  - LOCATIONS AND EXPECTED VERDICTS (verify each by reading the quoted code; the "no edit" verdicts are
    already researched — confirm, don't re-derive):
    a. README 21 (Installation): "The entry point refuses anything older than 3.8; tmux 3.8 itself and
       older are unsupported" — still true; the unreadable-scheme refusal is documented at 82 and in the
       version troubleshooting row. NO EDIT.
    b. README 82 ("**Why tmux 3.8a.**", ONE line): claims the entry point refuses older builds and any
       build whose `tmux -V` scheme it cannot read, naming `tmux openbsd-7.6` "(never misread as 7.6)",
       with the example message `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)`.
       CHECK against bind_repeat.tmux 68-91 (grep -n 'next-\|not supported' bind_repeat.tmux). Must keep
       "`tmux openbsd-7.6`" and the line start. NO EDIT unless a claim is false. (The separate
       "cannot determine the tmux version" message for an empty `-V` predates T2.S1 — not drift.)
    c. Version troubleshooting row (starts "| `tmux-bind-repeat: tmux <version> is not supported"): says
       the entry point "reads only `MAJOR.MINOR…` or `next-MAJOR.MINOR…` (with or without a leading
       `tmux `)". CHECK against bind_repeat.tmux 68-76 (the `#tmux ` / `#next-` strips and the MAJOR.MINOR
       anchor). NO EDIT if it matches; exactly one such row must remain.
    d. README 169 (Limitations): "tmux 3.8 and older are unsupported ([Supported tmux / OS](#supported-tmux--os))"
       — true. NO EDIT.
    e. README 177 (Reload and upgrade, "Upgrade."): the changed-alias refusal (`… changed after this
       checkout registered it …`, readiness cleared). The alias text is untouched by T1.S1 (no
       `command-alias[` hunk in 1b3b0d4 — verify: git show 1b3b0d4 -- bind_repeat.tmux | grep 'command-alias\['
       → nothing). NO EDIT.
    f. README 210-218 (Development): the command must equal README 72-73 and tests/test_release.py:20
       (`python3 -B -m unittest discover -s tests -p 'test_*.py' -v`), and `python3 -B tests/run_matrix.py --dry-run`
       must still exist (run it once; it performs no suite run). NO EDIT.
    g. README 104 (Declaration rules, KEY): "… or a quoted `;`" — consistent with T3.S1's bullet ("A
       declared `;` key must be written `\;` … That is the escaping the plugin itself uses") and
       scripts/bind-repeat.sh 60-61. T3.S1's PRP deliberately did not touch this line. NO EDIT.
    h. README 68 ("How it loads"): "the clone may live anywhere, spaces included" — a pre-existing
       approximation; the path gate (quotes, `$NAME`, `#{`, and now `#(`) is documented in the
       troubleshooting row. The fixes did not make it untrue. NO EDIT; mention in the report.
    i. README 79 and 82 ("Tested and rejected … 3.8 (FAILED — 56 failures, 7 errors) …"): historical
       matrix results, not re-run here. NO EDIT.
    j. The plugin-path troubleshooting row: must still read "(or a line break, or `$NAME`, `${NAME`, `#{`
       or `#(`)" (pinned). NO EDIT.
  - OUTPUT: a verdict table (location → verdict → one-line reason) for the report. If you find a genuine
    drift not listed here, fix it minimally and justify it with the code/test line that makes the old
    text false.

Task 3: ANCHORS — every internal link resolves
  - RUN (self-contained, stdlib):
      python3 - <<'EOF'
      import re, pathlib
      text = pathlib.Path("README.md").read_text(encoding="utf-8")
      slug = lambda h: re.sub(r"[^\w\s-]", "", h.strip().lower()).replace(" ", "-")
      heads = {slug(m.group(1)) for m in re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", text)}
      used = set(re.findall(r"\]\(#([^)\s]+)\)", text))
      print("broken:", sorted(used - heads) or "none")
      EOF
  - EXPECT: broken: none (anchors in use: supported-tmux--os, declaration-rules, limitations,
    a-different-leader, removal-and-uninstall).
  - RUN: grep -n "^## Standalone implementation checklist" SPEC.md    # expect line 7 → SPEC.md#standalone-implementation-checklist
  - RUN: ls LICENSE CHANGELOG.md PRD.md SPEC.md                        # the relative file links
  - OPTIONAL: python3 plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py   # usage, then its links mode
  - A broken anchor is drift: fix the link target, never the heading text.

Task 4: FULL SUITE RUN on a fresh copy at a path containing a space (the condition the table's prose states)
  - RUN (timeout >= 1800 s; do not abbreviate, do not run a subset, do not set BRHARNESS_TMUX):
      cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
      parent=$(mktemp -d) && cp -a "$PWD" "$parent/bind repeat release" && cd "$parent/bind repeat release"
      python3 -B -m unittest discover -s tests -p 'test_*.py' -v > suite.log 2>&1; echo "rc=$?"
      tail -n 5 suite.log                                   # expect: blank, "Ran N tests in X.XXXs", blank, "OK"
      grep -o '^Ran [0-9]* tests in [0-9.]*s' suite.log
      grep -c '\.\.\. skipped' suite.log || true            # expect 0 (grep exits 1 on zero matches — fine)
      grep -n "FAILED\|^OK" suite.log | tail -n 2           # the status line must be a bare "OK"
      date +%F
  - DECISION: write the row ONLY IF rc=0, the last non-empty line is exactly "OK", the skipped count is 0
    and a "Ran N tests" line exists. Otherwise leave the row unchanged and report why (append the last 40
    lines of suite.log to the report). NEVER type a number you did not read from suite.log.
  - SANITY: N is expected to be greater than 263 (see Gotchas). If not, check the copy for T3.S1's test
    before trusting it; report what you found either way.
  - CLEANUP: rm -rf "$parent"

Task 5: WRITE THE ROW (only after Task 4 succeeded)
  - EDIT README.md line 77 with the edit tool — the Suite cell's digits and the Date cell only:
      old: | 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — 263 tests, 0 skipped | 2026-12-18 | reference version: …
      new: | 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — <N> tests, 0 skipped | <YYYY-MM-DD> | reference version: …
  - KEEP: the leading cell "| 3.8a |", the OS cell, the Notes cell, the em dash, the trailing " |".
    If `uname -srm` differs from the OS cell, do NOT change the OS cell — report it.
  - The date may equal the old date (same day) — write the run's `date +%F` regardless.

Task 6: RE-RUN THE README-READING TESTS against the final text, then review the diff
  - RUN: the Task 1 command again → expect "OK", no skips (the row edit cannot change the count; it can
    only break a README-reading test if the row were malformed — this proves it is not).
  - RUN: diff /tmp/README.before.P1M1T4S2.md README.md    # expect: the row line, plus only justified drift fixes
  - RUN: git status --porcelain                           # README.md plus whatever T3.S1/T4.S1 left; nothing else from you

Task 7: REPORT (final message)
  - INCLUDE: the verdict table from Task 2; every edit with its justification; the run's
    "Ran N tests in Xs" and "OK" lines and the run date; `tmux -V` and `uname -srm`; the subset test
    results before/after; anything left unchanged with the reason (68, 79, validate.sh not in Development).
```

### Implementation Patterns & Key Details

```python
# The only edit pattern allowed on the row: same line, same cells, two values replaced.
# before
"| 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — 263 tests, 0 skipped | 2026-12-18 | reference version: timings in this README were measured on it |"
# after (N and the date come from suite.log / `date +%F` — never from a guess or a source count)
"| 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — 271 tests, 0 skipped | 2026-12-18 | reference version: timings in this README were measured on it |"   # 271 is an EXAMPLE, not the answer

# Decision rule for every sweep location
verdict = "edit" if statement_is_false_or_describes_changed_behaviour else "leave"
# "less complete than possible" is never "edit".
```

### Integration Points

```yaml
DOCUMENTS:
  - README.md: Supported tmux / OS row (line 77) — Suite + Date cells only
  - README.md: drift fixes only where a checklist statement is untrue (none are expected beyond the row)
DO NOT TOUCH:
  - CHANGELOG.md (P1.M1.T4.S1, parallel), SPEC.md, PRD.md, tests/*, scripts/*, bind_repeat.tmux, plan/**
  - README headings and troubleshooting-row first cells (anchors + CHANGELOG xrefs depend on them)
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
# Documentation has no linter in this repo; the structural checks are:
python3 - <<'EOF'
import re, pathlib
text = pathlib.Path("README.md").read_text(encoding="utf-8")
slug = lambda h: re.sub(r"[^\w\s-]", "", h.strip().lower()).replace(" ", "-")
heads = {slug(m.group(1)) for m in re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", text)}
used = set(re.findall(r"\]\(#([^)\s]+)\)", text))
assert not (used - heads), sorted(used - heads)
row = [l for l in text.splitlines() if l.startswith("| 3.8a |")]
assert len(row) == 1 and row[0].count("|") == 6 and "OK — " in row[0] and ", 0 skipped |" in row[0], row
print("structure ok")
EOF
# Expected: structure ok. A failing assertion means the row or an anchor is malformed — fix before proceeding.
```

### Level 2: The README-reading tests (component validation, foreground)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k TroubleshootingTests -k IsolationTraceTests -k InvalidInputTests -v 2>&1 | tail -n 4
# Expected: "Ran N tests in Xs" then "OK"; no line matching "... skipped". Run before (Task 1) and after (Task 6) the row edit.
```

### Level 3: Full suite — the count run (system validation, long)

```bash
parent=$(mktemp -d) && cp -a "$PWD" "$parent/bind repeat release" && cd "$parent/bind repeat release"
python3 -B -m unittest discover -s tests -p 'test_*.py' -v > suite.log 2>&1; echo "rc=$?"
tail -n 5 suite.log; grep -o '^Ran [0-9]* tests in [0-9.]*s' suite.log; grep -c '\.\.\. skipped' suite.log || true
cd / && rm -rf "$parent"
# Expected: rc=0; last line exactly "OK"; 0 skipped; one "Ran N tests in Xs". Timeout >= 1800 s.
# This N is the table number. Anything else → leave the row unchanged and report.
```

### Level 4: Orchestrator gates (run by the pipeline after you exit — required, never assumed skipped)

```bash
sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh          # shell-syntax
shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh                      # shellcheck
python3 -B -m unittest discover -s tests -p 'test_*.py' -v                             # test-suite (final)
# Expected: all green. A README-only change can only fail the suite through the README-reading tests,
# which Level 2 already covers in the foreground; the count in the row is not checked by any test —
# it is checked by the human reading your report against suite.log.
```

## Final Validation Checklist

### Technical Validation

- [ ] Task 0 pre-flight passed (all three fix items' README/test text present; `tmux -V` = 3.8a).
- [ ] Level 1 structure check prints `structure ok`.
- [ ] Level 2 subset run: `OK`, no skips, before and after the edit.
- [ ] Level 3 full run recorded: rc 0, final line `OK`, 0 skipped, `Ran N tests in Xs` — N written into the row.
- [ ] Orchestrator gates named above are green.

### Feature Validation

- [ ] The 3.8a row's Suite and Date cells equal the real run; no other cell or row changed.
- [ ] Every checklist location (a–j) has a verdict; edits are drift-only and justified.
- [ ] All anchors resolve; `SPEC.md#standalone-implementation-checklist` resolves; no heading changed.
- [ ] Report delivered with the run lines, verdict table and `uname -srm`.

### Code Quality / Scope Validation

- [ ] Only `README.md` changed by this item; CHANGELOG.md / SPEC.md / PRD.md / tests untouched.
- [ ] No test added or modified; nothing mocked; no number invented.
- [ ] No prose "improvements", rewraps or new table lines beyond drift fixes.

### Documentation & Deployment

- [ ] README consistent with the shipped gate (68-91, 174-189 of bind_repeat.tmux), the `'\;'` adapter
      escaping and the T1–T3 README rows.
- [ ] The temporary copy (`$parent`) was removed; `/tmp/README.before.P1M1T4S2.md` may stay or be removed.

## Anti-Patterns to Avoid

- ❌ Typing a test count you did not read from `suite.log` (or counting `def test_` lines — they do not match).
- ❌ Updating the row after a run that ended `FAILED …` or `OK (skipped=n)`, or after a subset run.
- ❌ Running the suite in the repo instead of a fresh copy at a path with a space, or with a short timeout.
- ❌ Editing line 104, 68, 79 or the Development section "to be more complete" — incompleteness is not drift.
- ❌ Rewrapping the floor paragraph or any troubleshooting row, renaming a heading, or adding a table line.
- ❌ Touching CHANGELOG.md (parallel item P1.M1.T4.S1 owns it) or "fixing" uncommitted sibling work.
- ❌ Writing T3.S1's text yourself if its input is missing — stop and report instead.
- ❌ Claiming the final suite gate will be skipped; it is run by the orchestrator after you exit.

---

**Confidence Score**: 8/10 — the sweep locations and pins are fully mapped and the count procedure is
deterministic; the residual risk is an input (T3.S1) that is not yet green when this item starts, which
Task 0 detects and stops on, and the long suite run, which Task 4's timeout and decision rule cover.
