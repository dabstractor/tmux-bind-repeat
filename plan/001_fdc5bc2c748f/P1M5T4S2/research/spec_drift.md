# Needed spec changes (human-owned) — P1.M5.T4.S2

Every quote below was verified verbatim at the stated line of the live file by
`doclink_check.py` (check `drift-quotes`). **PRD.md and SPEC.md were not edited** — the pipeline
never touches them; this table is the maintainer's edit list.

| # | File:line | Verbatim today | What shipped / tests show | Suggested change (for the human) | Evidence |
| --- | --- | --- | --- | --- | --- |
| D1 | PRD.md:3 | `**Status:** proposed public interface; implementation not shipped.` | v1.0.0 artifacts are in the tree; 263 tests pass on tmux 3.8a, 0 skipped | Delete or replace the status sentence (e.g. "Shipped — see CHANGELOG [1.0.0]"); keep the two links | CHANGELOG `## [1.0.0] - 2026-12-18`; plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md |
| D2 | SPEC.md:3 | `**Design, not current implementation.**` | same as D1 | Same as D1 | same as D1 |
| D3 | SPEC.md:31 | `\| Proposed file \| Responsibility \|` | every listed file exists at the repo root (`bind_repeat.tmux`, `scripts/bind-repeat.sh`, `tests/`, README/PRD/SPEC/CHANGELOG/LICENSE) | Retitle the column, e.g. `\| File \| Responsibility \|` — nothing is "proposed" any more | file tree of the shipped v1.0.0 checkout |
| D4 | PRD.md:87 | `[cleanup contract](SPEC.md#reload-and-removal)` | G13 (spec_gaps) claimed a broken `SPEC.md#cleanup-contract` — **not reproducible**: the anchor is `#reload-and-removal`, which exists (SPEC.md L96 `## Reload and removal`), and `git log --all -S'cleanup-contract' -- PRD.md SPEC.md` finds the string in no revision. The research note had confused the link *text* ("cleanup contract") with the anchor | none — the link already resolves | this run's `links` check (PRD.md:87 resolves); spec_gaps G13 |
| D5 | PRD.md:26 | ``Target tmux 3.8+ on Unix with `/bin/sh`; support for earlier releases must be demonstrated, not inferred.`` | tmux 3.8 itself FAILED the matrix (56 failures, 7 errors); only 3.8a passed; README now says "tmux 3.8 and older are unsupported" | Reword the target: floor 3.8, verified 3.8a, "3.8 and older unsupported"; keep the "demonstrated, not inferred" clause | matrix report fail rows (3.6a, 3.6b, 3.7c, 3.8); README "Supported tmux / OS" |
| D6 | SPEC.md:57 | `Target tmux 3.8+ initially.` | same matrix result; note `MIN_SUPPORTED='3.8'` in bind_repeat.tmux still *admits* 3.8, which the suite rejects — a product decision deliberately left open (product code was not touched here) | Reword to "Target tmux 3.8, verified on 3.8a"; if the human prefers floor = 3.8a, that is a product change to bind_repeat.tmux, not to this table | matrix report; `bind_repeat.tmux` MIN_SUPPORTED |
| D7 | PRD.md:36 | `After release, install with the user's normal TPM install chord` | pre-release wording; the release README is already time-neutral | Drop "After release, " | README Installation section (post-P1.M5.T4.S1 sweep) |
| D8 | PRD.md:63 | `Press prefix + M-Up to start layout selection directly.` | no real-client test exercises `previous-layout`/M-Up entry; README marks the same sentence "expected, untested on tmux 3.8a" | Add the same qualifier here, or drop the sentence | tests/test_input.py: test_try_it_three_adjustments_not_four_then_direction_and_step_changes (the tested Try-it path) |
| D9 | SPEC.md:46 | `Clear owned readiness on init failure.` | readiness tracks alias usability only: set right after alias confirmation, before sourcing; a missing/unreadable/invalid optional file never clears it (G1) | Reword, e.g. "Clear owned readiness only when registration itself fails; file errors leave the alias usable" | tests/test_registration.py: test_a_missing_or_unreadable_file_is_refused_with_its_path_and_the_alias_stays_usable |
| D10 | SPEC.md:44 | `Callers must supply exactly three arguments.` | an explicit **empty** fourth argument is indistinguishable from omission on 3.8a (G2); SPEC step 4 already discloses the limit; the adapter rejects a nonempty fourth with a usage error | Reword to "three arguments; an explicitly empty fourth is accepted but indistinguishable from omission (see step 4)" | tests/test_registration.py: test_an_empty_fourth_argument_installs_the_three_field_pair; tests/test_adapter.py: test_nonempty_extra |
| D11 | SPEC.md:85 | `\| State / event \| Expected transition \|` | this input table has no row for read-only clients: `attach -r` clients cannot trigger entry (`send-keys -K` errors after `switch-client -T`) and recover on the next key (G19); README lists it under Limitations | Add a read-only-client row describing the error and next-key recovery | tests/test_input.py: test_read_only_client_shows_the_error_and_recovers_on_the_next_key |
| D12 | SPEC.md:62 | `command-alias[FREE_INDEX] ← bind-repeat=run-shell -E "sh HELPER_PATH` | the outer double-quoted string of the schematic is parsed by the session's `default-shell`, not always `/bin/sh` (G18; proven under zsh); injection safety rests entirely on `#{q:}` quoting | Annotate the schematic with which shell parses the outer string and why `#{q:}` is sufficient | spec_gaps G18; dispatcher-install tests in tests/test_registration.py |
| D13 | SPEC.md:123 | `PTY + normal text, paste, Unicode, root Meta shortcut, prefix during repeat` | paste/Unicode expectations are not "version-dependent" in the shipped tests: identical bytes are replayed against the hand-written native control in the same server and pane bytes must match it (G15) | State the control-pair comparison instead of deferring to tmux version | tests/test_input.py: test_paste_and_unicode_reach_the_pane_once_and_end_the_group |
| D14 | PRD.md:110 | `changelog and project license.` | the license is chosen: MIT (G14), recorded in the CHANGELOG and shipped as LICENSE | Name it: "…changelog and MIT license (see LICENSE)" | LICENSE; CHANGELOG.md L30 ("Project license: MIT") |

Notes:

- PRD §6.3 ("Remove design-stage banners only with runnable code and passing isolated tests") is the
  condition the human set for acting on D1/D2: **it is met** — tmux 3.8a, 263 tests, 0 skipped
  (plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md).
- G13 (`SPEC.md#cleanup-contract`) is **not reproducible** and is listed as D4 only to close it out; no
  human change is needed.
- Informational, not PRD/SPEC drift: S1's contract phrase "`show-options -g` shows `@bind-repeat-ready`"
  is wrong (these are server options, read with `-s`/`-sv`) — but it appears in no PRD/SPEC line, and
  the README already points at `-s`/`-sv`, so there is nothing for this table to ask the human to change.
- Checked and *not* drift (consistent with the shipped code): G5 alias schematic mechanics, G9
  `@_bind_repeat_*` namespace, G10 glob rejection (SPEC allows "escape or reject"), G16 reserved tables,
  G11/G12 recursion guard + message line, SPEC checklist item 3 fail-not-skip, step 1 spaces path,
  step 3 no unconditional `[100]`, step 2 no float sorting.
