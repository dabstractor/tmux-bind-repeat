# README validation gates — P1.M5.T3.S1 (all green)

- Level 1: no design-stage vocabulary (`grep -i -E "design stage|proposed|plan/|\.pi/|dotfiles|not an installable"` → empty);
  12 `##` headings in blueprint order (Installation → Supported tmux / OS → Public interface → Declaration rules →
  A different leader → Optional feedback with Tubular → Troubleshooting → Limitations → Reload and upgrade →
  Removal and uninstall → Development → See also); `unbind-key -a` appears once, inside the Never-sentence;
  no kill-server advice.
- Level 2: `python3 -B -m unittest test_packaging -v` → OK (15 tests, ReadmeRecipeTests intact);
  content checker → `README_CHECKS_OK 13 messages, 8 tmux blocks` (all four PRD §2/§5 tmux blocks byte-identical,
  15 needles present, every quoted `tmux-bind-repeat: …` message verified against `bind_repeat.tmux` /
  `scripts/bind-repeat.sh`, every example exactly three arguments, every link/anchor resolves).
- Level 3: `test_packaging test_release` → OK (263 tests); `MIN_SUPPORTED='3.8'` unchanged (bind_repeat.tmux:47);
  `git status --porcelain` outside `plan/` → only ` M README.md`; `git diff --stat -- bind_repeat.tmux scripts/` → empty.
- Matrix: README table carried verbatim from the `## Supported tmux / OS` section P1.M5.T2.S1 added; its single
  `pass` row (tmux 3.8a) matches `P1M5T2S1/research/matrix_report.md`.
- Notes: the version-gate message is quoted with a `<version>` placeholder (the scripts hold only
  `$gate_reported`/`$MIN_SUPPORTED`, no literal example, so a concrete invented value would fail the
  invented-message check). CHANGELOG.md/LICENSE do not exist yet → See-also links left for P1.M5.T3.S2.
