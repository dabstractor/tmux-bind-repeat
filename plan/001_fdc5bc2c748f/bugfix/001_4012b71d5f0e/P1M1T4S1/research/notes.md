# P1.M1.T4.S1 research notes — CHANGELOG `### Fixed` under `[Unreleased]`

Verified on 2026-12-18 against the working tree (T1.S1 and T2.S1 Complete, T3.S1 Implementing).

## CHANGELOG.md today (3302 bytes, 55 lines)

- Keep a Changelog 1.1.0 header; `## [Unreleased]` on line 8, followed by ONE blank line, then
  `## [1.0.0] - 2026-12-18` (line 10) with `### Added` / `### Changed` / `### Known limitations`.
- Link refs at the bottom already exist and need no edit:
  `[Unreleased]: https://github.com/dabstractor/tmux-bind-repeat/compare/v1.0.0...HEAD`,
  `[1.0.0]: https://github.com/dabstractor/tmux-bind-repeat/releases/tag/v1.0.0`.
- Style of existing bullets: `- ` dash, em-dashes `—`, code in backticks, hard-wrapped at ≤120 columns with a
  two-space continuation indent, prose written for users (no internal plan IDs in the 1.0.0 section).
- Not pinned by any test: `grep -rn CHANGELOG tests/ validate.sh` → nothing. README links it (lines 222, 228).

## Shipped behaviour the three bullets describe (FINAL files)

| Bug | Source of truth | Message / text as shipped |
|-----|-----------------|----------------------------|
| BUG-001 | `bind_repeat.tmux` 172-190 (comment 174-176: `' #(cmd)' is process substitution, so the embedded command would run at every declaration`); grep on line 188 adds `-e '#('` | `plugin path '<dir>' contains '\$NAME', '\${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout`. README troubleshooting row 149 lists `#(`. |
| BUG-002 | `bind_repeat.tmux` 66-92 (`check_capabilities`): strip optional `tmux `, optional `next-`; `MAJOR.MINOR` must START the string; a `MAJOR.MINOR` elsewhere = foreign scheme; none at all = undeterminable | `tmux openbsd-7.6 is not supported (need >= 3.8)` (line 83) and `cannot determine the tmux version (tmux -V printed '…'); tmux >= 3.8 is required` (line 84). README line 82 paragraph and row 148 updated by T2.S1. |
| BUG-003 | `README.md` "## Removal and uninstall" (179-193). **At research time the `'\;'` bullet and the row-144 pointer are NOT yet on disk** (T3.S1 Implementing). The T3.S1 PRP is the contract: new bullet after "- Unbinding the last member of a table removes the table itself." and a clause appended to row 144 after `(see [Removal and uninstall](#removal-and-uninstall))`. Adapter escaping: `scripts/bind-repeat.sh` 59-74 `';') KEY_ARG='\;'`. | T3.S1 contract bullet: "A declared `;` key must be written `\;` — quoted as `'\;'` in a shell — in **both** calls: `tmux unbind-key -q -T <TABLE> '\;'` and `tmux unbind-key -q -T prefix '\;'`. That is the escaping the plugin itself uses when it binds the key. A bare `;` is tmux's command separator: with `-q` the command exits 0 in silence and the binding and its table stay." |

T3.S1's PRP asks its implementer to REPORT this line for T4.S1 (consistent with including the bug IDs):
`- Documented that a declared \`;\` key must be written \`'\;'\` in both \`unbind-key\` calls of the removal recipe: a bare \`;\` is a tmux command separator and \`-q\` hid that nothing was unbound (BUG-003).`

## Boundaries

- Sibling P1.M1.T4.S2 (after this) sweeps README and refreshes README line 77 "263 tests, 0 skipped" — do not
  touch README here. The "263 tests" sentence inside the `[1.0.0]` section is released history — never edit it.
- SPEC.md / PRD.md human-owned — never edit.
- No new version heading, no date, no SemVer bump (the human cuts the release). No test to add (docs only; "mock nothing").

## Orchestrator gates (`.prd/checks.json`, all must pass on exit)

- shell-syntax (subtask): `sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh` (validate.sh exists at repo root, 1170 bytes, executable)
- shellcheck (subtask): `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh`
- test-suite (final): `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` (long; tmux 3.8a; 263+ tests)

None of them reads CHANGELOG.md, so the only check that can FAIL on a wrong entry is an ad-hoc structural
check (see PRP Level 2) plus `git diff --numstat` proving a pure insertion under line 8.
