# PRP P1.M1.T4.S1 — Add the three fixes to CHANGELOG `[Unreleased]` as `### Fixed`

name: "PRP P1.M1.T4.S1 — docs-only: one '### Fixed' block with three Keep-a-Changelog bullets under '## [Unreleased]' in CHANGELOG.md, written from the FINAL bind_repeat.tmux and README.md; nothing else touched"
description: |
Mode B changeset-level changelog entry. It summarises the three shipped fixes — P1.M1.T1.S1 (BUG-001: the
plugin-path gate refuses `#(`), P1.M1.T2.S1 (BUG-002: the anchored version parse refuses foreign schemes) and
P1.M1.T3.S1 (BUG-003: the README `'\;'` removal note) — in `CHANGELOG.md` under the existing, empty
`## [Unreleased]` heading. No version heading, no date, no SemVer bump (the human cuts the release), no link-ref
change (both refs already exist), no test (the CHANGELOG is not test-pinned; "mock nothing"), no README edit
(that is sibling P1.M1.T4.S2). Must run after T1.S1, T2.S1 and T3.S1.

## Goal

**Feature Goal**: A reader of `CHANGELOG.md` sees, under `## [Unreleased]`, a `### Fixed` block whose three bullets
state — in user-facing prose, from the shipped files — (1) the plugin-path gate refuses a `#(` in the checkout path
because tmux's `#(cmd)` process substitution in the command alias would run a command at every `bind-repeat`
declaration; (2) the version floor refuses unknown version schemes such as `tmux openbsd-7.6` with the
`is not supported (need >= 3.8)` message instead of misreading them as a supported version; (3) the README removal
recipe states that a declared `;` key must be written `\;` (quoted `'\;'` in a shell) in both `unbind-key` calls.

**Deliverable**: `CHANGELOG.md` — exactly one new `### Fixed` block (heading, blank line, three `- ` bullets,
trailing blank line) inserted between `## [Unreleased]` (line 8) and `## [1.0.0] - 2026-12-18` (line 10).
No other file; no other section of CHANGELOG.md.

**Success Definition**: The structural check in Validation Loop Level 2 passes (`changelog structure OK`);
`git diff --numstat -- CHANGELOG.md` shows `N 0` (pure insertion, zero deletions); `git diff --stat` lists
`CHANGELOG.md` as the only file carrying this item's hunk; every factual claim in the bullets is confirmed against
the final `bind_repeat.tmux` / `README.md` by the grep commands in Task 1; the three orchestrator gates
(shell-syntax, shellcheck, test-suite) are green on exit.

## User Persona

**Target User**: the tmux user or packager reading the changelog to decide whether to upgrade past 1.0.0, and the
maintainer who cuts the release.

**Use Case**: They open `CHANGELOG.md` (linked from README lines 222 and 228) and want to know what was fixed since
`v1.0.0` without reading the bug-hunt report.

**User Journey**: README → CHANGELOG.md → `## [Unreleased]` → `### Fixed` → three bullets naming the symptom and
the fix, in bug order (path gate, version floor, removal recipe).

**Pain Points Addressed**: today `[Unreleased]` is empty although three Minor defects were fixed; a release cut
from it would have no "Fixed" history.

## Why

- **Business value**: Keep a Changelog discipline — "Keep an Unreleased section at the top" and a `Fixed` category
  "for any bug fixes" — so the human can turn `[Unreleased]` into `1.0.1` with a date and nothing else to write.
- **Integration**: consumes the FINAL output of T1.S1 (`bind_repeat.tmux` 172-190, README row 149), T2.S1
  (`bind_repeat.tmux` 66-92, README line 82 and row 148) and T3.S1 (README removal bullet + row 144 clause, contract
  in `plan/…/P1M1T3S1/PRP.md`). Produces nothing downstream items consume except the entry itself; T4.S2 owns the
  README sweep and the README line-77 suite count.
- **Problems solved and for whom**: users get an accurate, user-readable account of the three fixes; the maintainer
  gets a release-ready Unreleased section.

## What

1. `CHANGELOG.md`: under `## [Unreleased]`, add `### Fixed` with three bullets (BUG-001, BUG-002, BUG-003 in that
   order), hard-wrapped ≤120 columns with a two-space continuation indent, code in backticks, bug ID in parentheses
   at the end of each bullet — matching the line T3.S1's PRP asks its implementer to report for this item.
2. Nothing else changes: `[1.0.0]` section byte-identical (including its "263 tests" sentence — released history),
   header paragraphs byte-identical, both link refs byte-identical, no `## [x.y.z]` heading, no date.

### Success Criteria

- [ ] `## [Unreleased]` is followed by a blank line, `### Fixed`, a blank line, exactly three `- ` bullets, a blank
      line, then `## [1.0.0] - 2026-12-18`; no other `### ` block under `[Unreleased]`.
- [ ] Bullet 1 contains `#(` and "process substitution" and explains the every-declaration execution; bullet 2
      contains `openbsd-7.6` and `not supported (need >= 3.8)`; bullet 3 contains `unbind-key` and `` `'\;'` `` and
      "command separator"; bullets end with `(BUG-001)`, `(BUG-002)`, `(BUG-003)` respectively.
- [ ] Every line of the new block is ≤120 columns; no tab characters.
- [ ] `git diff --numstat -- CHANGELOG.md` → deletions `0`; `git diff --stat` shows only `CHANGELOG.md` for this
      item's hunk (T3.S1's in-flight `README.md` / `tests/test_registration.py` hunks may also be present — never
      revert them).
- [ ] Level 4 mutations each make the structural check FAIL; file restored byte-identical.
- [ ] Orchestrator gates green on exit: `sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh`;
      `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh`;
      `python3 -B -m unittest discover -s tests -p 'test_*.py' -v`.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the exact insertion point with surrounding lines, the final bullets written out, the grep commands that prove
each claim against the shipped files, the T3.S1 contract text (its README bullet may not be on disk yet), the
structural check that can fail, the mutation proofs, the sibling boundaries and the gate commands are all below.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- url: https://keepachangelog.com/en/1.1.0/#unreleased
  why: "Keep an Unreleased section at the top" — this item fills the existing '## [Unreleased]' and must NOT add a
       version heading or date.
  critical: the human cuts the release; adding '## [1.0.1]' or a date here is a failure.
- url: https://keepachangelog.com/en/1.1.0/#fixed
  why: "'Fixed' for any bug fixes" — the only category this item adds.
  critical: do not add Added/Changed blocks; the README wording changes belong to the fix bullets.
- url: https://keepachangelog.com/en/1.1.0/#how
  why: "Changelogs are for humans … notable … written in prose, not machine-generated" — bullets name the symptom
       and the fix in sentences, like the existing 1.0.0 entries.
  critical: no internal plan paths, task IDs or line numbers in the bullets.

- file: CHANGELOG.md
  why: lines 1-10 are the insertion site; lines 10-54 the untouched [1.0.0] block; lines 56-57 the link refs.
  pattern: '- ' bullets, em-dash '—', backticked code, hard-wrapped at ≤120 cols, continuation lines indented 2 spaces
  gotcha: '## [Unreleased]' (line 8) is currently followed by ONE blank line then '## [1.0.0] - 2026-12-18';
     keep exactly one blank line on each side of the new block (no double blanks).

- file: bind_repeat.tmux
  why: FINAL source for bullets 1 and 2. Lines 172-190 (comment 174-176: "' #(cmd)' is process substitution, so the
       embedded command would run at every declaration (BUG-001)"; line 188 grep adds -e '#('; line 189 message
       "contains '\$NAME', '\${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout").
       Lines 66-92 (comment 68-73: optional 'tmux ' prefix, optional 'next-', MAJOR.MINOR at the very start; a
       MAJOR.MINOR 'behind any other prefix (OpenBSD's in-tree "tmux openbsd-7.6")' is 'refused here with the floor
       message, never misread as (7, 6) >= (3, 8)'; line 83 'tmux $gate_reported is not supported (need >= …)';
       line 84 'cannot determine the tmux version …').
  gotcha: READ ONLY. The shell-syntax and shellcheck gates run on this file; it must be untouched.

- file: README.md
  why: FINAL source for bullet 3 and for the README clauses of bullets 1-2: row 149 (path gate now lists '#('),
       line 82 and row 148 (unreadable schemes, openbsd-7.6), "## Removal and uninstall" 179-193 (T3.S1's bullet).
  gotcha: at research time README lines 191-193 still showed only the three original bullets and row 144 had no
     ';\'' pointer — T3.S1 is Implementing. Re-read at implementation time (Task 0); if landed, write from it; if
     not, use the T3.S1 contract text in Implementation Patterns and say so in the report.

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/P1M1T3S1/PRP.md
  why: the contract for the README bullet this item summarises; its "CHANGELOG line to REPORT" ends in '(BUG-003)' —
       the reason the bullets carry the bug IDs.
  section: "README.md edits (exact old → new)" and "CHANGELOG line to REPORT"

- file: scripts/bind-repeat.sh
  why: lines 59-74 validate_key — "';') KEY_ARG='\;'" — "the escaping the plugin itself uses" that bullet 3 cites.
  gotcha: READ ONLY; do not touch.

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/system_context.md
  why: §1 line 15 — "CHANGELOG.md | Keep a Changelog 1.1.0; '## [Unreleased]' (line 8) is empty; … | new '### Fixed'
       entries go under '[Unreleased]'".

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/P1M1T4S1/research/notes.md
  why: the verification table (message text with line numbers, README state, boundaries, gates) behind this PRP.

- file: .prd/checks.json
  why: the three orchestrator gates (shell-syntax, shellcheck: subtask; test-suite: final). None reads CHANGELOG.md.
```

### Current Codebase tree

```bash
# cwd /home/dustin/.config/tmux/plugins/tmux-bind-repeat (tmux 3.8a; Python 3; ruff 0.14; shellcheck 0.12)
CHANGELOG.md              # 55 lines; '## [Unreleased]' (8) empty; '## [1.0.0] - 2026-12-18' (10); link refs (56-57)  ← ONLY file this item edits
README.md                 # ~231 lines; T1/T2 rows landed (82, 148, 149); T3.S1 bullet (~192) + row 144 in flight; T4.S2 owns line 77
bind_repeat.tmux          # FINAL: path gate 172-190 ('#(' on 188-189); check_capabilities 66-92 — untouched
scripts/bind-repeat.sh    # FINAL: validate_key 59-74 (KEY_ARG='\;') — untouched
validate.sh               # exists at the root (executable) — the shell gates include it
tests/  19 files          # 263+ tests; none references CHANGELOG
.prd/checks.json          # gates
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
CHANGELOG.md              # MODIFIED: + '### Fixed' block (heading + 3 bullets + blank lines) under '## [Unreleased]'
# no new files
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: Markdown. A backslash outside backticks is an escape: '\;' outside code spans renders as ';'. Every
# '\;', '#(', '#{', '${NAME' in the bullets MUST sit inside backticks: `'\;'`, `#(`, `#{`, `${NAME}`.
# CRITICAL: inside backticks in the PRP's Python check, '\;' is three characters: backtick, quote, backslash, semicolon,
# quote, backtick → in Python source write "'\\\\;'" only inside a normal string; prefer "'\\;'" in a raw string:
#   r"`'\;'`"  (six chars). The check below uses the raw form.
# GOTCHA: the insertion is between two blank-line-separated blocks; the result must be
#   "## [Unreleased]\n\n### Fixed\n\n- …\n- …\n- …\n\n## [1.0.0] - 2026-12-18\n"  — exactly one blank on each side.
# GOTCHA: [Unreleased] link ref already exists (compare/v1.0.0...HEAD). Do NOT add a second ref, do NOT add '## [1.0.1]'.
# GOTCHA: the "263 tests" sentence inside [1.0.0] is released history. T4.S2 refreshes README line 77 only. Never edit
#   the [1.0.0] block — a re-wrap there makes `git diff --numstat` show deletions and fails the Success Definition.
# GOTCHA: T3.S1 may still be editing README.md and tests/test_registration.py while you run. `git status --porcelain`
#   may list them — never revert, stash or reformat those files. Your hunk is CHANGELOG.md only.
# GOTCHA: `python3 -m unittest tests.test_x` fails (no package) — the suite command uses `discover -s tests`.
# GOTCHA: the test-suite gate is long (real tmux servers). It is the orchestrator's final gate; run it once at the end.
```

## Implementation Blueprint

### Data models and structure

None (docs-only). The artifact is this block, inserted after line 8 of `CHANGELOG.md`:

```markdown
## [Unreleased]

### Fixed

- <bullet 1 — BUG-001>
- <bullet 2 — BUG-002>
- <bullet 3 — BUG-003>

## [1.0.0] - 2026-12-18
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: git status --porcelain        # note in-flight files (README.md, tests/test_registration.py from T3.S1); never revert
  - RUN: sed -n '1,12p' CHANGELOG.md   # expect: line 8 '## [Unreleased]', line 9 blank, line 10 '## [1.0.0] - 2026-12-18'
  - RUN: sed -n '179,195p' README.md   # is T3.S1's "A declared `;` key must be written `\;` …" bullet there yet?
        # landed → write bullet 3 from it; not landed → use the contract text in Task 1 and say so in the report

Task 1: VERIFY each claim against the FINAL files (read-only; these exact greps)
  - RUN: sed -n '172,190p' bind_repeat.tmux   # expect: -e '#(' on line 188; the comment is hard-wrapped — "is process" ends 174,
        "# substitution, so the embedded command would run at every declaration (BUG-001)" opens 175
  - RUN: sed -n '66,92p' bind_repeat.tmux     # expect: "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)" (83, 91);
                                              #        "cannot determine the tmux version" (84); openbsd-7.6 in comment (71)
  - RUN: grep -n '#(' README.md               # expect: row 149 lists '#('
  - RUN: grep -n -E 'openbsd-7.6|not supported \(need >= 3.8\)|cannot determine' README.md   # expect: lines 82 and 148
  - RUN: grep -n -F "KEY_ARG='\;'" scripts/bind-repeat.sh   # expect: line 72 — "the escaping the plugin itself uses"
  - RUN (Task 0 answer): grep -n -F "unbind-key -q -T <TABLE> '\;'" README.md   # hit = T3.S1 landed

Task 2: EDIT CHANGELOG.md — insert the '### Fixed' block (exact text under Implementation Patterns)
  - FIND: the unique two-line sequence "## [Unreleased]\n\n## [1.0.0] - 2026-12-18"
  - REPLACE with: "## [Unreleased]\n\n### Fixed\n\n<3 bullets>\n\n## [1.0.0] - 2026-12-18"
  - USE the edit tool with oldText = "## [Unreleased]\n\n## [1.0.0] - 2026-12-18" (unique); nothing else in the file
  - ADJUST bullet 3 only if Task 0 found T3.S1's landed README wording differs from the contract (write from the file)

Task 3: VALIDATE (Validation Loop) and report
  - RUN: the structural check (Level 2) → "changelog structure OK"
  - RUN: git diff --numstat -- CHANGELOG.md   # second column MUST be 0
  - RUN: the three gates (Level 1 / Level 2 full suite)
  - REPORT: the bullet count, the numstat line, whether T3.S1's README bullet was on disk, the suite's "Ran N tests"
```

### Implementation Patterns & Key Details

**The block to insert (exact text; wrapped ≤120 cols, 2-space continuation; bug IDs last):**

```markdown
### Fixed

- The plugin-path gate refuses a `#(` in the checkout path, next to `$NAME`, `${NAME}` and `#{`. tmux format-expands
  the `run-shell` argument of the command alias at every `bind-repeat` declaration, and `#(cmd)` is tmux's
  process substitution, so a path such as `/x#(cmd)y/` would have run the embedded command each time a declaration
  was parsed and then failed to find the helper. Such a checkout is now refused before anything is written, with the
  existing "contains … move the checkout" message, and the README troubleshooting table lists the new case (BUG-001).
- The version floor reads `tmux -V` as a `MAJOR.MINOR` anchored at the start, behind at most an optional `tmux ` or
  `next-` prefix, and refuses every other scheme — OpenBSD's in-tree `tmux openbsd-7.6` for example, which was parsed
  as 7.6 and so passed the floor — with `tmux openbsd-7.6 is not supported (need >= 3.8)` instead of a misleading
  missing-option diagnostic; output with no `MAJOR.MINOR` at all is reported as `cannot determine the tmux version`.
  The README's floor paragraph and version-refusal row say the same (BUG-002).
- The README removal recipe states that a declared `;` key must be written `\;` — quoted as `'\;'` in a shell — in
  both `unbind-key` calls, the escaping the plugin itself uses when it binds the key. A bare `;` is tmux's
  command separator: with `-q` the command exited 0 in silence and the binding and its table stayed in place (BUG-003).
```

Why each sentence is there (all verified by Task 1 greps): "format-expands the run-shell argument … at every
declaration" ← `bind_repeat.tmux` 174-176; "refused before anything is written" ← comment 176-177 and the gate
running before any `set-option`; "README troubleshooting table lists the new case" ← README row 149; "anchored at the
start … optional `tmux ` or `next-` prefix" ← 68-78; "misleading missing-option diagnostic" ← PRD h3.1 and comment
71-72; "README's floor paragraph and version-refusal row" ← README 82 and 148; "the escaping the plugin itself uses" ←
`scripts/bind-repeat.sh` 72; bullet 3 ← T3.S1 contract / landed README bullet.

**If T3.S1 has landed with different wording**, keep bullet 3's facts (both calls, `'\;'`, "the escaping the plugin
itself uses", bare `;` = command separator, `-q` hid it) and mirror the README's terms — do not invent behaviour.

### Integration Points

```yaml
DOCS:
  - CHANGELOG.md: '### Fixed' block under '## [Unreleased]' (lines 9-21 after the edit). ONLY change.
  - README.md: NOT edited (line 77 suite count, sweep → P1.M1.T4.S2). SPEC.md, PRD.md: never.
TESTS: none added (docs only; CHANGELOG is not test-pinned; "mock nothing")
CONFIG: none
RUNTIME: none — bind_repeat.tmux, scripts/bind-repeat.sh, validate.sh untouched
GATES (orchestrator, required, run after you exit):
  shell-syntax (subtask): sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh
  shellcheck  (subtask): shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh
  test-suite  (final):   python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
# no tabs, every new line ≤120 cols, no CR
grep -nP '\t|\r' CHANGELOG.md && echo "FAIL: tab/CR" || echo "ok: no tab/CR"
awk 'length > 120 {print FILENAME": line "NR" is "length" cols"; bad=1} END {exit bad}' CHANGELOG.md && echo "ok: width"
# released block and refs byte-identical: the diff must be a pure insertion
git diff --numstat -- CHANGELOG.md          # expected: "<N> 0  CHANGELOG.md"  (second column 0 = nothing deleted/re-wrapped)
git diff -U0 -- CHANGELOG.md | grep -E '^[-+]' | grep -v -E '^(\+\+\+|---)' | grep -c '^-'   # expected: 0
# the gates (files untouched → must stay clean)
sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh && echo "ok: sh -n"
shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh && echo "ok: shellcheck"
```

### Level 2: Structural check (the only check that can FAIL on a wrong entry) + the full suite

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
python3 -B - <<'PY'
import re
t = open("CHANGELOG.md", encoding="utf-8").read()
head, rest = t.split("\n## [Unreleased]\n", 1)
unrel, rel = rest.split("\n## [1.0.0] - 2026-12-18\n", 1)
assert unrel.startswith("\n### Fixed\n\n"), "### Fixed must open [Unreleased], one blank line on each side"
flat = " ".join(unrel.split())   # tokens are matched on the unwrapped text, so a hard wrap cannot hide a phrase
assert unrel.endswith("\n") and not unrel.endswith("\n\n"), "exactly one blank line before [1.0.0]"   # the split leaves one "\n"; a double blank leaves "\n\n"
assert unrel.count("\n### ") == 1, "exactly one ### block under [Unreleased]"
bullets = [l for l in unrel.splitlines() if l.startswith("- ")]
assert len(bullets) == 3, bullets
need = ["`#(`", "process substitution", "every `bind-repeat` declaration", "BUG-001",
        "openbsd-7.6", "is not supported (need >= 3.8)", "cannot determine the tmux version", "BUG-002",
        "unbind-key", r"`'\;'`", "command separator", "BUG-003"]
missing = [tok for tok in need if tok not in flat]
assert not missing, f"missing tokens: {missing}"
ids = re.findall(r"\(BUG-00[123]\)", flat); assert ids == ["(BUG-001)", "(BUG-002)", "(BUG-003)"], ids   # one ID per bullet, in order
assert "\t" not in unrel and all(len(l) <= 120 for l in unrel.splitlines()), "tab or >120 cols"
# released section and link refs untouched
assert rel.count("263 tests") == 1 and "### Known limitations" in rel
assert "[Unreleased]: https://github.com/dabstractor/tmux-bind-repeat/compare/v1.0.0...HEAD" in rel
assert rel.rstrip().endswith("[1.0.0]: https://github.com/dabstractor/tmux-bind-repeat/releases/tag/v1.0.0")
assert "## [1.0.1]" not in t and not re.search(r"^## \[[0-9.]+\] - 2026-12-(?!18)", t, re.M), "no new version heading"
print("changelog structure OK")
PY
# expected: changelog structure OK

# Full suite — the orchestrator's final test-suite gate runs exactly this; it must be green when you exit
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3     # expected: OK (no failures, no errors, no skipped)
```

### Level 3: "Says what shipped" — cross-check each bullet against the FINAL files

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
grep -n -e "'#('" bind_repeat.tmux          # 188: the refused pattern; 189: the message the bullet paraphrases
grep -n -E 'is process$|^# substitution' bind_repeat.tmux   # 174-175: the phrase is hard-wrapped — the reason in bullet 1
grep -n "openbsd-7.6" bind_repeat.tmux      # 71: the example in bullet 2
grep -n "not supported (need >=" bind_repeat.tmux   # 83, 91: the floor message
grep -n "cannot determine the tmux version" bind_repeat.tmux   # 84
grep -n '#(' README.md                      # 149: "README troubleshooting table lists the new case"
grep -n -E 'openbsd-7.6' README.md          # 82, 148: "floor paragraph and version-refusal row"
grep -n -F "unbind-key -q -T <TABLE> '\;'" README.md   # T3.S1's bullet (hit once landed)
grep -n -F "KEY_ARG='\;'" scripts/bind-repeat.sh       # 72: "the escaping the plugin itself uses"
# a Markdown preview sanity check (if available; optional): python3 -m markdown CHANGELOG.md >/dev/null
```

### Level 4: "The check can fail" (Creative & Domain-Specific Validation)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
cp CHANGELOG.md /tmp/CHANGELOG.bak
# 4a. drop bullet 3 (its 3 lines) → re-run the Level 2 heredoc → FAIL at `assert len(bullets) == 3`
sed -i '/^- The README removal recipe/,+2d' CHANGELOG.md
cp /tmp/CHANGELOG.bak CHANGELOG.md
# 4b. add a version heading → re-run Level 2 → FAIL ("no new version heading")
sed -i 's/^## \[Unreleased\]$/## [Unreleased]\n\n## [1.0.1] - 2026-12-19/' CHANGELOG.md
cp /tmp/CHANGELOG.bak CHANGELOG.md
# 4c. re-wrap a released line → FAIL (numstat deletions > 0; rel.count("263 tests") may change)
sed -i 's/^- Minimum supported tmux set to 3.8 from the matrix evidence — the first release whose `send-keys -K` dispatch$/- Minimum supported tmux set to 3.8 from the matrix evidence — the first release whose `send-keys -K`/' CHANGELOG.md
git diff --numstat -- CHANGELOG.md | awk '$2 != 0 {print "FAIL: deletions="$2}'; cp /tmp/CHANGELOG.bak CHANGELOG.md
# 4d. insert a second blank line before [1.0.0] → re-run Level 2 → FAIL ("exactly one blank line before [1.0.0]")
sed -i 's/^## \[1.0.0\] - 2026-12-18$/\n&/' CHANGELOG.md     # GNU sed: an empty line now precedes the heading
cp /tmp/CHANGELOG.bak CHANGELOG.md
# 4e. restored? expected: identical to your edit (numstat deletions 0; Level 2 OK)
git diff --numstat -- CHANGELOG.md
```

## Final Validation Checklist

### Technical Validation

- [ ] Levels 1-4 completed; `changelog structure OK`; `git diff --numstat -- CHANGELOG.md` deletions = 0
- [ ] No tabs, no CR, every new line ≤120 columns; blank-line layout exactly as in "Data models"
- [ ] `sh -n` and `shellcheck -x` clean (shell files untouched); full suite `OK`, zero skipped (final `test-suite` gate)
- [ ] Mutations 4a-4d each FAIL the corresponding check; file restored byte-identical

### Feature Validation

- [ ] Three bullets in order BUG-001, BUG-002, BUG-003; each names the symptom and the shipped fix; bug ID last
- [ ] Bullet 1: `#(` next to `$NAME`/`${NAME}`/`#{`, process substitution, runs at every declaration, refused before write
- [ ] Bullet 2: anchored `MAJOR.MINOR`, `tmux `/`next-` prefixes, `tmux openbsd-7.6 is not supported (need >= 3.8)`,
      `cannot determine the tmux version`
- [ ] Bullet 3: `'\;'` in both `unbind-key` calls, "the escaping the plugin itself uses", bare `;` = command separator, `-q`
- [ ] `[1.0.0]` block, header and both link refs byte-identical; no `## [x.y.z]`, no date

### Code Quality Validation

- [ ] Only `CHANGELOG.md` changed by this item; T3.S1's in-flight hunks untouched
- [ ] Markdown style matches the 1.0.0 entries (dash bullets, em-dashes, backticked code, 2-space continuation)
- [ ] No internal paths, task IDs or line numbers in the bullets

### Documentation & Deployment

- [ ] Report states: bullet count, the numstat line, whether T3.S1's README bullet was on disk (and bullet 3's source),
      the suite's "Ran N tests" result — for P1.M1.T4.S2

## Anti-Patterns to Avoid

- ❌ Don't add `## [1.0.1]`, a date, or a SemVer bump; don't add a second `[Unreleased]` link ref (it exists)
- ❌ Don't edit the `[1.0.0]` block (its "263 tests" is history), the header, README.md, SPEC.md, PRD.md, or any shell/test file
- ❌ Don't write `'\;'`, `#{`, `${NAME}` outside backticks (Markdown eats the backslash / renders braces oddly)
- ❌ Don't copy the PRD's issue text verbatim — the bullets come from the FINAL files (Task 1 greps prove each claim)
- ❌ Don't add a test, a mock, or a CHANGELOG-pinning harness — docs only; the structural check is ad hoc, not committed
- ❌ Don't revert, stash or reformat T3.S1's in-flight `README.md` / `tests/test_registration.py`
- ❌ Don't run `python3 -m unittest tests.…` (import error) — the suite command is `discover -s tests`
- ❌ Don't promise the orchestrator gates are skipped — name them as required and leave the tree green for them

---

**Confidence Score**: 9/10 — docs-only, the exact block is written out and every claim is backed by a line-verified
grep against the shipped files; the structural check and three mutations make a wrong entry fail. The residual risk is
T3.S1's README bullet not yet being on disk (handled by the contract text and Task 0's branch) and a double blank
line on insertion (caught by the structural check).
