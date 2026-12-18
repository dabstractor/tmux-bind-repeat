# P1.M5.T3.S2 research notes — CHANGELOG.md and LICENSE

## N1 — Facts measured on this host (do not re-verify)
- `date +%Y-%m-%d` → 2026-12-18 (copyright year 2026; the 1.0.0 entry date is the implementation date).
- git author "Dustin Schultz <dustindschultz@gmail.com>"; remote `git@github.com:dabstractor/tmux-bind-repeat.git`;
  **no tags** yet (the `[1.0.0]` release link resolves only after the maintainer tags `v1.0.0`).
- `/usr/bin/tmux` → `tmux 3.8a`; `tests/run_matrix.py --dry-run` → Arch Linux, `Linux 7.3.9-arch1-1 x86_64`.
  `plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md` does NOT exist yet (P1.M5.T2.S1 Implementing).

## N2 — License decision (spec_gaps G14)
- PRD §6.3 asks for "changelog and project license" and names none; SPEC.md line 36 lists `CHANGELOG.md`, `LICENSE`
  as release documentation; system_context.md records "no LICENSE/CHANGELOG" as a design-stage trait.
- Nothing in PRD/SPEC/plan/.gitignore/git names a license or holder → **default MIT**, holder `dabstractor`
  (GitHub handle named in the contract and in the README clone URL). Flag in the result: legal name vs handle.

## N3 — Nothing conflicts with new root files
- `tests/test_packaging.py::ScriptHygieneTests::test_entry_is_the_only_root_tmux_file_…` globs `*.tmux` only;
  `tests/test_release.py::ReleaseHygieneTests::test_the_repository_root_holds_exactly_one_tmux_file` likewise.
  `.gitignore` ignores nothing matching `LICENSE`/`CHANGELOG.md`. No test references either file.

## N4 — README contract from P1.M5.T3.S1 (parallel, in flight)
- S1 rewrites README.md with sections … `## Development`, `## See also` (last). It links CHANGELOG.md/LICENSE in
  "See also" only if they exist at its implementation time; S1's PRP assigns S2 to "add See-also links if absent".
- S1 adds NO `## License` section → S2 adds it. Placement that keeps S1's heading-order check a valid subsequence:
  directly before `## See also`. Fallback if S1 is not done (`## See also` absent): append at the end, report it.
- S1's Level-2 check requires every relative link in README to resolve → S2's links resolve once files exist.

## N5 — Keep a Changelog conventions (https://keepachangelog.com/en/1.1.0/)
- `# Changelog` + preamble naming Keep a Changelog 1.1.0 and SemVer; `## [Unreleased]`; `## [1.0.0] - YYYY-MM-DD`
  (ISO 8601); subsections `### Added`, `### Changed`, … ; link refs at the bottom
  (`[1.0.0]: https://github.com/OWNER/REPO/releases/tag/v1.0.0`, `[Unreleased]: …/compare/v1.0.0...HEAD`).
- Newest first; a "Known limitations" subsection is not standard but accepted as a project-specific subsection.

## N6 — Product names the changelog must state (verbatim from the scripts)
- alias `bind-repeat KEY TABLE 'COMMAND'`; entry `bind_repeat.tmux`; adapter `scripts/bind-repeat.sh`;
  options `@bind-repeat-file` (user, global session) and `@bind-repeat-ready` (server, owned); owned records
  `@_bind_repeat_alias`, `@_bind_repeat_slot`, `@_bind_repeat_sourcing`; floor `MIN_SUPPORTED='3.8'`
  (bind_repeat.tmux:47); floor reason https://github.com/tmux/tmux/issues/3476.
- Recipes: TPM (`set -g @plugin 'dabstractor/tmux-bind-repeat'` before the runner) and non-TPM
  (`run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'` + `source-file` of the declarations).
