# P1.M1.T4.S2 research notes (README sweep + verified suite count)

Host at research time: `tmux 3.8a`, `uname -srm` = `Linux 7.3.9-arch1-1 x86_64`, `date +%F` = 2026-12-18
(same strings as the README's 3.8a row). Git: `ea593db` (T2.S1) and `1b3b0d4` (T1.S1) committed;
T3.S1 in flight as uncommitted hunks in README.md (troubleshooting "Group remains after editing" row +
one new bullet under **Remove one key.**) and tests/test_registration.py (+2 tests).

## Facts verified (no guessing needed at implementation time)

- README.md = 232 lines. Row to refresh is line 77:
  `| 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — 263 tests, 0 skipped | 2026-12-18 | reference version: … |`
  (U+2014 em dash before the count, not a hyphen). The 263 is the original plan's count
  (`plan/001_fdc5bc2c748f/checks/logs/test-suite-*.log`: `Ran 263 tests in 174.873s` inner,
  `Ran 350.687s` outer). Nothing in tests/ pins the count or the table text
  (`grep -n "263\|tests, 0 skipped\|Supported tmux" tests/*.py` → no hits); the count is hand-maintained.
- `Ran 263` ≠ sum of `    def test_` at HEAD (249): tests are also generated/indented otherwise, so the
  number can only come from a real run. Fix items add tests, so the new count is expected > 263.
- README-reading tests that pin text (tests/test_registration.py):
  - `TroubleshootingTests` (1447-1497): table built from EVERY README line starting with `|`;
    pins `| \`unknown command: bind-repeat\` on startup only |`, `show-options -s command-alias`,
    "synchronously", "(or a line break, or `$NAME`, `${NAME`, `#{` or `#(`)", the failed-to-source row,
    "`@bind-repeat-ready` is `1`", `| Group remains after editing |`, the two unbind-key calls verbatim,
    "never clear a shared table"; exactly one row starting
    "| `tmux-bind-repeat: tmux <version> is not supported" containing "`tmux openbsd-7.6`" and "scheme";
    exactly ONE line starting `**Why tmux 3.8a.**` containing "`tmux openbsd-7.6`";
    `## Removal and uninstall` exactly once, section holds `**Remove one key.**`, both `'\;'` calls,
    "command separator"; the Group row has 4 pipes (3 cells), the pinned pair, then `'\;'` AFTER it,
    and `#removal-and-uninstall`.
  - Recipe tests: `IsolationTraceTests.test_the_removal_snippet_unbinds_exactly_the_two_bindings_and_is_idempotent`
    (2147) and `...test_the_uninstall_recipe_removes_alias_record_and_readiness_only_and_is_idempotent` (2192);
    T3.S1's behaviour test `InvalidInputTests.test_a_bare_semicolon_argv_unbinds_nothing_and_the_escaped_form_unbinds`.
- tests/test_release.py: `SINGLE_COMMAND` = `python -B -m unittest discover -s tests -p test_*.py -v`
  (same as README L72-73 and L216). `FreshCloneSuiteTests` git-clones ROOT to a path with a space and
  runs the suite again inside with `BIND_REPEAT_RELEASE_INNER=1`; asserts rc 0, last stderr line exactly
  `OK`, no `... skipped`, `Ran N tests in Xs`, N >= 50. unittest writes the summary to STDERR.
  tests/ has no `__init__.py` → run subsets via `discover -s tests -k <pattern>`, never `-m unittest tests.x`.
- Shipped code the README describes:
  - T2.S1, bind_repeat.tmux 68-91: optional `tmux ` prefix, optional `next-`, `MAJOR.MINOR` at the very
    start, any suffix; any other prefix (`tmux openbsd-7.6`, `foo-3.9`) → `tmux <reported> is not supported
    (need >= 3.8)` (L91); empty `-V` → `cannot determine the tmux version …` (L84, PRE-EXISTING — not in
    the ea593db diff, so not drift T4.S2 must document).
  - T1.S1, bind_repeat.tmux 188-189: path gate refuses `$NAME`, `${NAME`, `#{`, `#(`. Commit 1b3b0d4 has no
    `command-alias[` change → alias text unchanged → README "Reload and upgrade" changed-alias paragraph
    stays true.
  - T3.S1, scripts/bind-repeat.sh 72-74 `KEY_ARG='\;'` → README bullet + row pointer (in flight).
- Anchors used in README: #supported-tmux--os, #declaration-rules, #limitations, #a-different-leader,
  #removal-and-uninstall; cross-file SPEC.md#standalone-implementation-checklist (SPEC.md:7 exists).
  Existing checker tool: `plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py` (stdlib, read-only;
  `selftest`, `headings`, `links`, readme→spec, `refs`, `prose-xref`, `xdoc-version`).
- validate.sh (root, from T1.S1): `sh -n` both scripts, requires shellcheck, then the suite — README's
  Development section does not mention it; T1.S1 is Complete without a README mention → not drift.
- P1.M1.T4.S1 PRP (parallel): docs-only, CHANGELOG.md only, "no README edit", written FROM the final
  README → T4.S2 must keep heading names and row first-cells stable and never touch CHANGELOG.md.

## Sweep verdict plan (drift = a statement the fixes made false; incompleteness alone is not drift)

| README location | Statement | Verdict |
| --- | --- | --- |
| L77 row | count/date | UPDATE from a real OK run only |
| L21 Installation | "refuses anything older than 3.8; 3.8 itself and older unsupported" | still true; no edit |
| L82 floor paragraph | refusal of older + unreadable schemes | matches bind_repeat.tmux 68-91; no edit |
| version troubleshooting row | "reads only MAJOR.MINOR… or next-MAJOR.MINOR… (± `tmux `)" | matches; no edit |
| L169 Limitations | "tmux 3.8 and older are unsupported" | true; no edit |
| L176 Reload and upgrade | changed-alias refusal | alias text untouched; no edit |
| L210-218 Development | suite command + run_matrix --dry-run | unchanged; no edit |
| L104 Declaration rules | quoted `;` is a KEY | consistent with T3.S1 bullet; no edit |
| L68 How it loads | "clone may live anywhere, spaces included" | pre-existing approximation; no edit, report |
| L79/L82 rejected-version failure counts | historical matrix results | not re-run here; no edit |
