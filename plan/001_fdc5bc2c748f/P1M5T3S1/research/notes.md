# Research notes — P1.M5.T3.S1 README release rewrite

## N1 Contract with the parallel item (P1.M5.T2.S1, read its PRP)
- Produces `tests/run_matrix.py`, `plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md` (+ `logs/`, `notes.md` `## Matrix run`).
- Its README change is ADDITIVE: a `## Supported tmux / OS` section inserted immediately before `## Installation`, rows = `pass` versions only, a "Tested and rejected: …" line, the mandatory sentence "tmux **3.7 and older are unsupported** even if `list-keys` shows the bindings" with the issue link https://github.com/tmux/tmux/issues/3476; one sentence in the "**Supported tmux.**" paragraph points at it. GitHub anchor: `#supported-tmux--os`.
- This item owns the rewrite: lift that section verbatim (or re-render it from `matrix_report.md` if the section is not yet in README when implementation starts), keep only `pass` rows, never add a version the report does not show as `pass`.
- `MIN_SUPPORTED='3.8'` (bind_repeat.tmux:47) is confirmed, never lowered (G3, G21).
- Host facts the report records: `/usr/bin/tmux` = tmux 3.8a, `uname -srm` = `Linux 7.3.9-arch1-1 x86_64`, Arch Linux; cached packages 3.6a/3.6b/3.7c/3.8/3.8a.

## N2 Current README.md (82 lines, design stage) and what pins it
- Line 3 banner: `**Design stage.** This repository contains the requirements and implementation plan, not an installable TPM plugin yet.` → must go (PRD §6.3: "Remove design-stage banners only with runnable code and passing isolated tests" — both exist: M1–M5.T1 complete).
- Existing sections: intro + example, "Loading.", "Declarations file (optional).", "**Supported tmux.**", "**Declaration rules.**", "**A different leader.**", links list, Tubular paragraph + snippet, tmux-soft-close note, `## Installation`, `## Public interface`, `## Troubleshooting`.
- `tests/test_packaging.py` `ReadmeRecipeTests.test_the_readme_shows_both_recipes_as_in_the_prd` (lines 286–300) asserts, in README **and** PRD:
  - `set -g @plugin 'dabstractor/tmux-bind-repeat'`
  - `set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"`
  - `run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'`
  - `source-file ~/.config/tmux/repeat-keys.conf`
  - `## Installation` heading; `Choose **one** file-loading method, not both`; `tmux 3.8`.
  → the rewrite MUST keep these five strings verbatim; `script()` in that test strips quotes the way tmux's lexer does, so keep the lines exactly as in PRD §2.
- Other tests only *mention* the README in docstrings/remedy strings (`test_dispatcher.py:45`, `test_member.py:37`): the remedy text `tmux unbind-key -q -T '<TABLE>' '<KEY>'` must stay the documented remedy.

## N3 Product interface (read from bind_repeat.tmux / scripts/bind-repeat.sh)
- Public options: `@bind-repeat-file` (user-set, global session; optional), `@bind-repeat-ready` (server; `1` = alias registered and read back; signals registration only).
- Private (owned) server options: `@_bind_repeat_alias` (exact alias value), `@_bind_repeat_slot` (N), `@_bind_repeat_sourcing` (recursion guard around `source-file`).
- Diagnostics are always one `tmux-bind-repeat: …` line: stderr (exit 1) and, once a socket is known, the same text via `display-message -l` (message line; first line only, cut at terminal width).
- Entry-point messages (bind_repeat.tmux): `tmux X is not supported (need >= 3.8)`; `has no 'command-alias' array option` / `does not know the #{q:} shell escape` / `does not pass arguments to run-shell` / `does not accept run-shell -E with escaped arguments` (all "; tmux >= 3.8 is required"); `plugin path '…' contains a single quote|a line break|'\$NAME', '\${NAME}' or '#{'`; `declarations file must not load the plugin or TPM`; `command alias bind-repeat is declared more than once (at …)`; `… was not installed by this checkout (it does not match the ownership record); remove it or rename yours`; `@bind-repeat-file must be an absolute path without glob characters: …`; `@bind-repeat-file is not a readable file: …; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only`; `failed to source FILE: <first line>`.
- Adapter usage line (bind-repeat.sh:8): `tmux-bind-repeat: <problem>; expected bind-repeat KEY TABLE ...COMMAND...; <remedy>`.
- Adapter rules (bind-repeat.sh:22–133): exactly 5 tagged fields; empty KEY / TABLE / COMMAND; blank COMMAND; `unexpected extra argument after COMMAND`; KEY with whitespace/control chars; `wildcard, mouse and wheel keys are not supported` (`Any`, `None`, mouse/wheel pseudo-keys); TABLE control chars/newlines/non-ASCII; regex `^[A-Za-z0-9_][A-Za-z0-9_-]*$`; reserved built-in tables (`root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode`) and the server's current `key-table`; a lone `;` COMMAND is refused (would unbind the key); bind/confirm/dispatcher failures name the key and table and name the `unbind-key` remedy.
- G2 arity limit: an explicitly empty fourth user argument is indistinguishable from an absent one (`#{q:4}` is empty either way) — README states this in ONE sentence; a nonempty extra argument is a usage error with no binding change.
- G1/G7 readiness: `@bind-repeat-ready` is set right after the alias is confirmed, BEFORE the optional file is sourced; file errors never clear it; it is cleared only when the alias itself cannot be confirmed. Loader reads `${TMUX%%,*}`; without a server context it refuses (no default server). Synchronous loading only (never `run-shell -b`).

## N4 Reload, removal, uninstall (SPEC "Reload and removal" + P1M4T2S3 research/uninstall_recipe.md, validated on 3.8a)
- Remove one entry: `unbind-key -q -T <TABLE> <KEY>` then `unbind-key -q -T prefix <KEY>`; restore the previous prefix binding if any. `-q` keeps a repeat run silent; unbinding the last member removes the table; alias + ownership record stay (a later `source-file` rebinds).
- Uninstall from a running server (all artifacts are SERVER options → `-su`; `-gu` leaves them): remove the loader line(s) from the config, then
  `set-option -su 'command-alias[INDEX]'` (INDEX from `tmux show-options -s command-alias | grep bind-repeat` or `show-options -sv @_bind_repeat_slot`; quote it — zsh globs `[ ]`), `set-option -su @_bind_repeat_alias`, `set-option -su @_bind_repeat_slot`, `set-option -su @bind-repeat-ready`, `set-option -gu @bind-repeat-file` (user's own, optional). Idempotent. Existing group bindings are native and survive; remove them with the snippet or start a fresh server. After the alias is gone, `source-file` of declarations fails with `<file>:1: unknown command: bind-repeat`.
- On 3.8a built-in aliases occupy `command-alias[0..5]`, so the first free slot is 6 — always read it back, never assume.
- NEVER recommend `unbind -a`, clearing the alias array, killing a server, or resetting user options (SPEC, PRD §4).
- Concurrency: two simultaneous loads → one alias at one slot; a load starting while another is still sourcing the file is refused on purpose (`declarations file must not load the plugin or TPM`); reload once more.

## N5 PRD-mandated README content (§2, §5, §6.3 — literal)
- §2 recipes and declarations block exactly as in PRD; "Try it" paragraph; "Why not inline?" paragraph (tmux expands aliases while parsing; separate parse required; no generated shell fragments or delayed startup sleeps).
- §5 Tubular snippet (`set -ag @tubular_tables ' resize-repeat:resize'`, `set -g @tubular_resize_color '#ffa066'`), "register the exact table **before loading Tubular**. Append rather than replacing existing styles. This snippet does not install the binding."; the five-row troubleshooting table (Symptom | First check) verbatim or superset.
- §4 boundaries to state as limitations: binding not a mode manager; users own their tables; one prefix meaning per key; no root-entry option/Any/copy-mode in v1; command is trusted tmux syntax; native lifetime (deleting a declaration is not an unbind); moving a key leaves the old entry.
- §6.3: ship recipes, matrix, limitations, upgrade and unbind steps; no dependency on the author's config repository.

## N6 Mode-A fragments — resolved by direct inspection (the delegated digest aborted: provider fault, no output)
- Every Mode-A fragment was appended to the CURRENT README by its own item (P1M3T4S1: `## Installation` recipes verbatim from PRD §2, run literally from their documented paths; P1M3T3S3: three troubleshooting rows; P1M3T2S3: `## Public interface` readiness row; P1M4T1S2: "**A different leader.**" paragraph with 3.8a measurements + read-only client; P1M4T1S3: PRD §5 Tubular snippet with `set -ag`). The rewrite therefore CARRIES all of it forward rather than recreating it.
- P1M3T2S4 (foreign | ambiguous | changed alias refusals) deliberately added no README row: "for P1.M5.T3.S1" → the PRP adds those three troubleshooting rows (messages at bind_repeat.tmux 271/279/283).
- No upstream PRP mentions "upgrade"; the Reload-and-upgrade section is new and derived from SPEC reload semantics + the changed-alias refusal + TPM's update chord.
- P1M4T1S2 requires its paragraph's content be kept; P1M4T1S3 requires the snippet verbatim from PRD §5 with the ordering note — both carried.
