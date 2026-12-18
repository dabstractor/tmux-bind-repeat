---
name: "P1.M5.T3.S1 — README release rewrite"
description: |
  Rewrites README.md from the design-stage document into the release README of tmux-bind-repeat v1. Documentation
  only: no code, test or option change. Structure follows PRD §2 literally (TPM lines before the runner; non-TPM
  run-shell + source-file; choose ONE method; declarations examples; 'Try it'; 'Why not inline?'), then the public
  interface table (bind-repeat, @bind-repeat-file, @bind-repeat-ready + the owned @_bind_repeat_* records), the
  KEY/TABLE/COMMAND rules with the empty-argument arity limit (G2) and the readiness semantics (G1), the
  per-version leader notes measured on 3.8a, the Tubular snippet (PRD §5), a troubleshooting table that keeps
  every PRD §5 row and every existing remedy and adds the alias-refusal rows P1.M3.T2.S4 left for this item,
  the supported matrix carried from P1.M5.T2.S1's report, limitations (PRD §4), reload/upgrade, and
  removal/uninstall (SPEC "Reload and removal" + the validated recipe). Never recommends `unbind -a`, clearing
  the alias array or killing a server. Guarded by tests/test_packaging.py ReadmeRecipeTests plus the checks below.
---

## Goal

**Feature Goal**: A reader who knows nothing about this repository can install, declare, use, reload, upgrade and
remove tmux-bind-repeat from README.md alone, with every recipe, message and command in it verbatim-true to the
product — and nothing in it that describes a plan, a proposal or the author's own configuration.

**Deliverable**: `README.md` (repository root) — a complete rewrite (write tool) with the section skeleton of
"Implementation Blueprint" below. Only `README.md` changes in the repository; research notes live in
`plan/001_fdc5bc2c748f/P1M5T3S1/research/`.

**Success Definition**:
- `cd tests && python3 -B -m unittest test_packaging -v` → `ReadmeRecipeTests` OK (the four recipe lines, the
  `## Installation` heading, `Choose **one** file-loading method, not both`, `tmux 3.8` are all still present).
- Every check in "Validation Loop" passes, including: every `tmux-bind-repeat: …` message quoted in README exists
  verbatim in `bind_repeat.tmux` or `scripts/bind-repeat.sh`; every `bind-repeat` example line parses to exactly
  three arguments; every relative link resolves; no design-stage vocabulary remains.
- The supported matrix contains exactly the `pass` rows of `plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md`
  (or of the `## Supported tmux / OS` section that item added to README) — no version is added from memory.
- `git status --porcelain | grep -v '^.. plan/'` shows ` M README.md` and nothing else.

## User Persona

**Target User**: a tmux user (3.8+, any OS with `/bin/sh`) who wants prefix-triggered repeatable key groups, with
or without TPM; secondarily a plugin reviewer and the next work items (P1.M5.T3.S2 CHANGELOG/LICENSE,
P1.M5.T4.S1/S2 consistency sweep and cross-link check).

**Use Case / User Journey**: read the pitch → install with TPM or without → write a declarations file → press
prefix + a key, repeat with members → read the interface and rules → troubleshoot from the table → upgrade →
remove one key or uninstall cleanly.

**Pain Points Addressed**: "unknown command: bind-repeat" at startup (inline declarations); thinking a reload
unbinds deleted keys; not knowing which tmux versions were actually verified; no uninstall path; design-stage
wording ("proposed syntax") in a shippable plugin.

## Why

- PRD §6.3: "Ship working README recipes, supported tmux/OS matrix, limitations, upgrade and unbind steps …
  Remove design-stage banners only with runnable code and passing isolated tests." Both exist (M1–M5.T1 complete,
  `tests/test_release.py` green on 3.8a), so the banner goes now.
- PRD §2 is titled "First run, as it should appear in the release README" and PRD §5 is "Optional feedback and
  troubleshooting": the README is the product's contract with users; `tests/test_packaging.py::ReadmeRecipeTests`
  already pins README to PRD §2.
- PRD §0: no dependency on the author's config repository, no personal presets; §4: the boundaries must be stated
  (native lifetime, moving a key leaves the old entry, no root/Any/paste interception).
- G1/G2 (spec_gaps.md): the README is where "readiness = alias usability only" and the empty-argument arity
  limit are disclosed. G13: README mirrors SPEC's "Reload and removal". G19/G20: read-only clients and the
  Tubular ordering are README content.

## What

1. `README.md` is rewritten; it keeps, verbatim, the strings pinned by `tests/test_packaging.py`
   `ReadmeRecipeTests` (lines 286–300): `set -g @plugin 'dabstractor/tmux-bind-repeat'`,
   `set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"`,
   `run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'`,
   `source-file ~/.config/tmux/repeat-keys.conf`, the heading `## Installation`, the sentence
   `Choose **one** file-loading method, not both`, and the text `tmux 3.8`.
2. PRD §2 appears in structure and wording: requirements sentence, TPM block, non-TPM block (plus a
   `git clone https://github.com/dabstractor/tmux-bind-repeat …` line), declarations block, **Try it**,
   **Why not inline?** — see the verbatim blocks under "Implementation Patterns".
3. Public interface table with three rows (`bind-repeat`, `@bind-repeat-file`, `@bind-repeat-ready`) and an
   "owned records" list for `@_bind_repeat_alias`, `@_bind_repeat_slot`, `@_bind_repeat_sourcing`.
4. KEY/TABLE/COMMAND rules incl. the one-sentence arity limit and the readiness semantics.
5. Leader notes (measured on tmux 3.8a), Tubular snippet + ordering note (PRD §5), troubleshooting table
   (PRD §5 five rows + the existing detailed rows + alias-refusal rows), supported matrix, limitations,
   reload & upgrade, removal & uninstall, development (test commands), links.
6. Nothing in README recommends `unbind -a` / `unbind-key -a` on a shared table, clearing the alias array,
   killing a server, or resetting user options; nothing references `plan/`, `.pi/`, the author's dotfiles, or
   a "proposed"/"design stage" state.

### Success Criteria

- [ ] `ReadmeRecipeTests` passes unchanged; the whole `test_packaging` module passes
- [ ] All PRD §2 fenced blocks (code.0, code.1, code.2) and the §5 Tubular block (code.3) are in README byte-for-byte
- [ ] The troubleshooting table contains every PRD §5 row (same symptom wording) and every remedy the current
      README states (`unbind-key -q -T <TABLE> <KEY>` / `-T prefix <KEY>`, "fix the line and reload",
      `show-options -s command-alias`, synchronous load, `sh …/bind_repeat.tmux` inside a pane)
- [ ] Rows exist for: alias declared more than once; alias not installed by this checkout (foreign); alias changed
      since this checkout registered it; no server context; plugin path refused; `@bind-repeat-file` refused ×2
- [ ] Limitations list every item of PRD §4 plus G19 (read-only client), the arity limit, and "≤3.7 unsupported"
- [ ] Uninstall recipe = the validated five `set-option` lines + "remove the loader line", with the slot read-back
      instruction and the `command-alias[INDEX]` quoting note; `unbind -a` appears only inside a "never" sentence
- [ ] Supported matrix = `pass` rows only; the "3.7 and older are unsupported" sentence with the issue link
- [ ] Section order matches the blueprint; GitHub anchors resolve for every in-page link
- [ ] Only README.md changed outside `plan/`

## All Needed Context

### Context Completeness Check

Passes the "No Prior Knowledge" test: every mandatory string, file, line anchor and command is stated; the three
things the implementer must read at run time are named (the matrix report, `bind_repeat.tmux` refusal messages,
the current README paragraphs to carry). No product code is touched, so no codebase convention beyond Markdown and
the pinned test is needed.

### Documentation & References

```yaml
- file: README.md
  why: the CURRENT design-stage README — every paragraph except the line-3 banner and the "proposed syntax" wording
       is Mode-A text written by P1.M2.T1.S3, P1.M2.T2.S2, P1.M3.T1.S1/S2, P1.M3.T2.S3, P1.M3.T3.S1/S3,
       P1.M3.T4.S1, P1.M4.T1.S2/S3; carry ALL of it forward (reorganised), losing no remedy or message
  pattern: "Loading." (no-server refusal, never source-file the entry), "Declarations file (optional)." (both
           @bind-repeat-file errors), "**Supported tmux.**" (gate messages), "**Declaration rules.**",
           "**A different leader.**" (3.8a measurements, read-only client), "## Public interface" row,
           "## Troubleshooting" five detailed rows
  gotcha: line 3 banner and "proposed syntax" must go; the "[ ]" intro example may stay (syntax illustration only,
          PRD §0) but must not be called proposed

- file: PRD.md   (READ-ONLY; human-owned)
  why: §2 "First run, as it should appear in the release README" = code blocks 0–2 + "Try it" + "Why not inline?";
       §5 = Tubular block + the five-row troubleshooting table; §4 = boundaries → Limitations; §6.3 = what to ship
  pattern: copy the fenced blocks and the two paragraphs verbatim; the troubleshooting rows keep their Symptom text
  gotcha: tests compare README and PRD recipe lines after tmux-style quote stripping — keep the lines exactly

- file: tests/test_packaging.py
  why: lines 286–300 ReadmeRecipeTests: the pinned strings (Goal/What §1) — the only automated README gate
  pattern: script() strips quotes as tmux's lexer does; asserts on both README.md and PRD.md
  gotcha: do not edit the test; if a pinned string were missing the fix is in README

- file: plan/001_fdc5bc2c748f/P1M5T2S1/PRP.md  (parallel item — CONTRACT)
  why: it adds `## Supported tmux / OS` immediately before `## Installation` from
       plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md (rows: tmux | OS | suite | date | notes; pass rows
       only), a "Tested and rejected: …" line, the sentence "tmux **3.7 and older are unsupported** even if
       `list-keys` shows the bindings" + link https://github.com/tmux/tmux/issues/3476, and edits the
       "**Supported tmux.**" paragraph to link `#supported-tmux--os`
  pattern: lift that section as a whole into the new README at the same relative position (after Installation,
           before Public interface); keep its anchor text exactly `## Supported tmux / OS`
  gotcha: it is "Implementing" now. If the section/report is absent when you start: write every other section,
          leave a `## Supported tmux / OS` heading with only the mandatory ≤3.7 sentence and the reference row for
          3.8a IF `tests/run_matrix.py --dry-run` shows `/usr/bin/tmux` as 3.8a — and say so in the result. Never
          list 3.8/3.7c/3.6x from memory; never lower the floor.

- file: plan/001_fdc5bc2c748f/P1M4T2S3/research/uninstall_recipe.md
  why: the VALIDATED removal/uninstall text (pinned by test_the_removal_snippet_… / test_the_uninstall_recipe_…)
  pattern: quote its two tmux blocks and its bullets (read-back of the slot, `-su` not `-gu`, idempotent,
           bindings survive, `unknown command: bind-repeat` afterwards, remove the loader line)
  gotcha: the slot on 3.8a is 6 on a fresh server — always read it back, never assume

- file: SPEC.md  (READ-ONLY)
  why: "## Reload and removal" — the README removal/uninstall text mirrors it (G13); the last paragraph forbids
       `unbind -a`, clearing the alias array, killing a server, resetting user options
  section: "Reload and removal"

- file: bind_repeat.tmux  (READ-ONLY — the source of every quoted message)
  why: line 47 MIN_SUPPORTED='3.8'; lines 63–91 gate messages; 155–174 path/context refusals; 196–212 readiness;
       271/279/283 the three alias refusals (changed / declared more than once / not installed by this checkout);
       306/309 @bind-repeat-file refusals; 327 `failed to source`; 52 display-message mirror
  pattern: quote only prefixes that exist verbatim (`grep -F`); for the three alias refusals quote the first clause
           and state the remedy in your words (read lines 265–290 first)
  gotcha: run-shell shows the first line only, cut at terminal width — the README remedy is `sh …/bind_repeat.tmux`
          inside a pane (P1.M3.T3.S3)

- file: scripts/bind-repeat.sh  (READ-ONLY)
  why: line 8 usage format `tmux-bind-repeat: <problem>; expected bind-repeat KEY TABLE ...COMMAND...; <remedy>`;
       22–39 five tagged fields / empty / extra; 50–55 KEY rules; 72–87 TABLE rules + reserved tables + key-table;
       110 lone `;`; 114–133 bind/confirm/dispatcher failures naming the `unbind-key` remedy
  pattern: the "Declaration rules" section restates these; examples in README must satisfy them

- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md
  why: G1 readiness semantics; G2 arity limit sentence; G13 README mirrors SPEC; G19 read-only client; G20 Tubular
       ordering + distinct names; G21/G3 floor and matrix
  section: table rows G1, G2, G13, G19, G20, G21

- file: plan/001_fdc5bc2c748f/P1M5T3S1/research/notes.md
  why: this item's research: pinned strings, product message inventory, uninstall recipe, PRD-mandated content
  section: N2–N5

- url: https://github.com/tmux/tmux/issues/3476
  why: the `send-keys -K` dispatch change that makes 3.8 the floor; linked from the matrix section
  critical: cite only as P1.M5.T2.S1's section cites it; do not add version claims beyond the report

- url: https://github.com/tmux-plugins/tpm
  why: install chord (prefix + I) and update chord (prefix + U) used in Install/Upgrade
  critical: say "normally prefix + I/U" — TPM binds are user-configurable (PRD §2 wording)

- url: https://github.com/dabstractor/tubular-tmux
  why: the optional status-line integration the PRD §5 snippet targets
  critical: the snippet registers the table name; it does NOT install the binding (PRD sentence, keep it)
```

### Current Codebase tree (repository root)

```bash
├── bind_repeat.tmux          # entry point (sh); MIN_SUPPORTED line 47 — READ-ONLY
├── scripts/bind-repeat.sh    # config-time adapter — READ-ONLY
├── tests/                    # 16 modules + brharness.py (+ run_matrix.py from P1.M5.T2.S1, in flight)
│   └── test_packaging.py     # ReadmeRecipeTests lines 286–300 pin README ↔ PRD recipe lines
├── PRD.md  SPEC.md           # human-owned, read-only
├── README.md                 # design-stage (82 lines) — REWRITE (write tool)
├── .gitignore
└── plan/001_fdc5bc2c748f/    # pipeline (tracked); P1M5T2S1/research/matrix_report.md = matrix evidence (in flight)
```

### Desired Codebase tree

```bash
├── README.md                             # REWRITTEN — release README, sections in blueprint order
└── plan/001_fdc5bc2c748f/P1M5T3S1/research/
    ├── notes.md                          # research (exists)
    └── readme_checks.md                  # NEW (optional): output of the Validation Loop checks
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: pinned test. ReadmeRecipeTests requires these EXACT substrings (not just equivalent text):
#   set -g @plugin 'dabstractor/tmux-bind-repeat'
#   set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"
#   run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'
#   source-file ~/.config/tmux/repeat-keys.conf
#   "## Installation"   "Choose **one** file-loading method, not both"   "tmux 3.8"
# CRITICAL: README ≠ PRD edits. PRD.md is human-owned; if the PRD §2 text itself needs a change, report it in
# the result — never edit PRD.md to make the pair match.
# CRITICAL: the matrix is EVIDENCE, not prose. Only rows whose verdict is `pass` in matrix_report.md (or already
# in README's "## Supported tmux / OS") may be listed as supported. ≤3.7 stays "unsupported" even if list-keys
# looks right (G21). MIN_SUPPORTED stays '3.8'.
# CRITICAL: quote messages verbatim or quote only a prefix that `grep -F` finds in bind_repeat.tmux /
# scripts/bind-repeat.sh. `$MIN_SUPPORTED` expands to 3.8; write the literal "3.8" in README.
# GOTCHA: GitHub anchors: "## Supported tmux / OS" → #supported-tmux--os (slash dropped, spaces → hyphens);
# "## Reload and upgrade" → #reload-and-upgrade. Check every in-page link with the script in Level 3.
# GOTCHA: tmux expands aliases while PARSING; the declarations must be parsed after the alias exists — this is the
# whole reason for the separate file (PRD §2 "Why not inline?"). Do not "improve" the recipes.
# GOTCHA: the non-TPM recipe is `run-shell` (synchronous) — never `run-shell -b`; never `source-file` of the
# entry script (it is /bin/sh, tmux would parse it as commands).
# GOTCHA: `@bind-repeat-file` is the USER's global session option; everything the plugin writes is a SERVER option.
# Uninstall therefore uses `set-option -su` for owned records and `-gu` for `@bind-repeat-file`.
# GOTCHA: zsh globs `[ ]` — the recipe quotes 'command-alias[INDEX]'. Keep the quotes.
# GOTCHA: CHANGELOG.md / LICENSE do not exist yet (P1.M5.T3.S2 creates them). Link them only if present at
# implementation time (`ls CHANGELOG.md LICENSE`); otherwise omit and note it in the result for S2.
# GOTCHA: no markdown linter is configured; keep tables well-formed (one header separator row per table, pipes
# escaped as `\|` inside cells, no stray `|` in code spans that would break a row — prefer `\|` or backticks).
# GOTCHA: the environment denies `tmux kill-server`; nothing in README may suggest it either (SPEC forbids it).
```

## Implementation Blueprint

### Data models and structure

No code. The artifact is one Markdown document whose skeleton is fixed:

```markdown
# tmux-bind-repeat
<pitch: 2–3 paragraphs — what it does, the plain-key-after-repeat property, "No Python, Bash, TPM or status line
 required"; optional short syntax illustration; link to PRD.md/SPEC.md at the end, not here>

## Installation                      ← pinned heading; PRD §2 verbatim
   requirements sentence · With TPM (code.0) · install chord + reload · file-option note · Without TPM (git clone
   line + code.1) · "Choose **one** file-loading method, not both" · Declarations file (code.2) · Try it ·
   Why not inline? · How it loads (from current "Loading." paragraph)

## Supported tmux / OS               ← carried from P1.M5.T2.S1 (anchor #supported-tmux--os)
   table (pass rows only) · Tested-and-rejected line · ≤3.7 unsupported + issue link · gate paragraph (from
   current "**Supported tmux.**", with the `tmux 3.4 is not supported (need >= 3.8)` example)

## Public interface
   table: bind-repeat | @bind-repeat-file | @bind-repeat-ready (Kind, Scope, Meaning) · Owned records list ·
   readiness semantics (G1) in one short paragraph

## Declaration rules                ← KEY / TABLE / COMMAND; arity limit (G2); one-sentence-per-refusal style
## A different leader               ← carried paragraph (3.8a-measured notes, read-only client)
## Optional feedback with Tubular   ← PRD §5 sentence + code.3 verbatim + distinct-names note (G20)
## Troubleshooting                  ← merged table (PRD §5 rows + existing rows + alias-refusal rows)
## Limitations                      ← PRD §4 + G19 + G2 + ≤3.7 + per-version notes pointer
## Reload and upgrade               ← reload semantics (SPEC) · upgrade (TPM prefix + U / git pull, reload) ·
                                       changed-alias refusal → uninstall recipe → load again
## Removal and uninstall            ← SPEC snippet · validated recipe · what survives · concurrency note
## Development                      ← test commands (unittest discover; tests/run_matrix.py) · offline, no network
## See also                         ← PRD.md, SPEC.md, CHANGELOG.md/LICENSE if present
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: READ the inputs (no writes yet)
  - READ: README.md (all), PRD.md §2/§4/§5/§6, SPEC.md "Reload and removal",
          plan/001_fdc5bc2c748f/P1M4T2S3/research/uninstall_recipe.md, this item's research/notes.md
  - GREP: the exact refusal texts you will quote:
          grep -n 'gate_fail "\|rollback_fail "' bind_repeat.tmux ; grep -n 'die "' scripts/bind-repeat.sh
  - CHECK: ls CHANGELOG.md LICENSE ; grep -n "Supported tmux / OS" README.md ;
          ls plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md
  - DECIDE: matrix source = README section if present, else matrix_report.md, else the fallback in gotcha #3

Task 2: WRITE README.md — part 1: pitch, ## Installation, ## Supported tmux / OS
  - IMPLEMENT: the skeleton's first three sections; PRD §2 prose and fenced blocks VERBATIM (see Patterns)
  - KEEP: the five pinned strings; the git clone line in a ```sh block before code.1
  - CARRY: "How it loads" = current README "Loading." paragraph text, minus nothing; add "A second load is
          harmless (one alias)." and "Never `run-shell -b`."
  - NAMING: heading text exactly `## Installation` and `## Supported tmux / OS`

Task 3: WRITE part 2: ## Public interface, ## Declaration rules, ## A different leader, Tubular
  - IMPLEMENT: interface table rows:
      bind-repeat KEY TABLE 'COMMAND'  | command alias (server) | installed by the entry point | three arguments…
      @bind-repeat-file                 | user option, global session, optional | read once per load; absolute
                                        path without glob characters; unset/empty = alias only; refusal texts
      @bind-repeat-ready                | server option, owned | `1` once the alias is registered and read back;
                                        registration only — not "keys bound", not "every line succeeded";
                                        unset when the alias could not be installed/confirmed or is refused
  - IMPLEMENT: owned records list: @_bind_repeat_alias (exact alias value), @_bind_repeat_slot (array index),
          @_bind_repeat_sourcing (recursion guard while the file is sourced) — "read-only for users; remove
          with the uninstall recipe"
  - IMPLEMENT: readiness paragraph (G1): set right after the alias is confirmed, BEFORE the optional file is
          sourced; file errors never clear it; cleared only when the alias itself cannot be confirmed;
          `tmux show-options -sv @bind-repeat-ready`
  - IMPLEMENT: rules = current "**Declaration rules.**" content + the arity sentence (G2):
          "An explicitly empty fourth argument cannot be told from an absent one — tmux expands both to nothing —
          so exactly three arguments are enforced except for that empty case; any nonempty fourth argument is a
          usage error and nothing is bound."
  - IMPLEMENT: leader section = current "**A different leader.**" paragraph content; title the measurements
          "measured on tmux 3.8a"; keep the two-line user-owned example and the read-only client sentence (G19)
  - IMPLEMENT: Tubular = PRD §5 sentence + code.3 verbatim + "keep table names distinct from Tubular's style and
          leader names" (G20); "This snippet does not install the binding."

Task 4: WRITE part 3: ## Troubleshooting (merged table) and ## Limitations
  - IMPLEMENT: table columns `Symptom | Cause and first check | Fix`; rows, in this order:
      1–5: the five PRD §5 rows, Symptom text verbatim, "First check" text verbatim, Fix added from the current
           README's detailed rows (list-keys both entries; fix/reorder then source the file again; show-options
           -v repeat-time / initial-repeat-time / active table; terminal key translation + list-keys)
      6: bad declaration (`tmux-bind-repeat: …` names key/table while the file loads) — current row
      7: `tmux-bind-repeat: failed to source PATH: …` — current row incl. "run sh …/bind_repeat.tmux inside a
         tmux pane to read the whole diagnostic"
      8: `tmux-bind-repeat: no tmux server context` — load with TPM or run-shell, never source-file
      9: `tmux-bind-repeat: tmux X is not supported (need >= 3.8)` — see Supported tmux / OS
      10: `plugin path '…' contains …` — move the checkout (no quote, line break, `$NAME`, `#{`)
      11: `@bind-repeat-file must be an absolute path without glob characters` / `is not a readable file` — the
          two current refusal texts with their remedies (unset: `tmux set -gu @bind-repeat-file`)
      12: `command alias bind-repeat is declared more than once` — keep one entry, reload
      13: `… was not installed by this checkout (it does not match the ownership record)` — remove it or rename
          yours; readiness stays unset
      14: `… changed after this checkout registered it and no longer matches '@_bind_repeat_alias'` — restore the
          value or remove the entry and the owned records (uninstall recipe), then load again
      15: `declarations file must not load the plugin or TPM` — a concurrent load or a file that loads TPM;
          reload once more after it finishes
      16: Group remains after editing — current row (unbind both entries; never clear a shared table)
  - IMPLEMENT: Limitations bullets: native binding lifetime (deleting/renaming a declaration is not an unbind);
      moving a key leaves the old group entry; last explicit bind wins / one prefix meaning per key; users own
      their tables (no mixing unrelated bindings); not a mode manager (no leader key, Escape, timers, help);
      v1 has no root-entry option, source-table option, mouse, `Any` wildcard or copy-mode integration; a COMMAND
      is trusted tmux syntax (may switch tables, block, destroy — no safety claim); read-only clients (G19);
      paste/Unicode depend on terminal; arity limit (G2); `run-shell -b` unsupported; TPM discards output;
      leader behaviour measured on 3.8a only; tmux ≤3.7 unsupported

Task 5: WRITE part 4: ## Reload and upgrade, ## Removal and uninstall, ## Development, ## See also
  - IMPLEMENT: Reload (SPEC): unchanged reload → one alias, same two bindings per key; a declaration replaces
          the prefix key and (TABLE, KEY) only; last explicit bind wins; moving a key leaves the old entry
  - IMPLEMENT: Upgrade: TPM — `prefix + U` (TPM's update chord, if default), then reload the config; without TPM —
          `git -C ~/.config/tmux/plugins/tmux-bind-repeat pull --ff-only`, then `tmux source-file` your config or
          re-run the `run-shell` line; if the new version's alias template differs, the entry refuses with the
          "changed after this checkout registered it" message and clears readiness → run the uninstall recipe,
          then load again; nothing else of the user's changes on reload
  - IMPLEMENT: Removal = SPEC snippet (`unbind-key -q -T resize-repeat Left` / `-T prefix Left`, "restore your
          previous prefix binding, if any") + bullets from uninstall_recipe.md (-q keeps repeats silent; last
          member removes the table; alias + record stay)
  - IMPLEMENT: Uninstall = the five `set-option` lines VERBATIM from uninstall_recipe.md, the slot read-back
          instruction (`tmux show-options -s command-alias | grep bind-repeat` or `show-options -sv
          @_bind_repeat_slot`; built-ins occupy 0..5 on 3.8a), "remove the loader line from the configuration",
          what survives (native bindings; remove with the snippet or start a fresh server), afterwards
          `bind-repeat` is unknown; the NEVER sentence (`unbind -a`, clearing the alias array, killing a server,
          resetting user options); the concurrency note
  - IMPLEMENT: Development: `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` (needs tmux ≥3.8 on PATH;
          runs isolated servers, no network), `python3 -B tests/run_matrix.py --dry-run` if present
  - IMPLEMENT: See also: PRD.md, SPEC.md; CHANGELOG.md and LICENSE only if they exist (gotcha above)

Task 6: VERIFY — run every check in the Validation Loop; fix README until all pass
  - SAVE the check output to plan/001_fdc5bc2c748f/P1M5T3S1/research/readme_checks.md (optional but useful)
  - REPORT in the result: matrix source used; whether the S2 links are pending; any PRD §2 drift noticed
```

### Implementation Patterns & Key Details

**Verbatim PRD §2 material (copy from PRD.md, do not retype from memory — `sed -n` the §2 range and paste):**

```tmux
set -g @plugin 'dabstractor/tmux-bind-repeat'
set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"
# Later, as usual: run '~/.tmux/plugins/tpm/tpm'
```

```tmux
run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'
source-file ~/.config/tmux/repeat-keys.conf
```

```tmux
# Small and large steps belong to the same group.
bind-repeat Left  resize-repeat 'resize-pane -L 2'
bind-repeat Right resize-repeat 'resize-pane -R 2'
bind-repeat ,     resize-repeat 'resize-pane -L 8'
bind-repeat .     resize-repeat 'resize-pane -R 8'

# Two commands, one quoted argument. Bare M-n/M-p remain available.
bind-repeat M-n move-repeat 'swap-window -t +1; select-window -t +1'
bind-repeat M-p move-repeat 'swap-window -t -1; select-window -t -1'

# A single tmux command needs no quotes if it has no spaces.
bind-repeat M-Up   layout-repeat previous-layout
bind-repeat M-Down layout-repeat next-layout
```

PRD §2 prose to keep word-for-word: "Target tmux 3.8+ on Unix with `/bin/sh`; support for earlier releases must
be demonstrated, not inferred. No Python, Bash, TPM or statusline required by the plugin itself." · "Place these
lines before the existing TPM runner. Keep only one runner, in its existing location." · "After release, install
with the user's normal TPM install chord (normally prefix + `I`), then reload the config. The file option is
optional; it lets TPM be the last line. Use an absolute path after tmux expands `$HOME`." · "Without TPM: clone
the release into the path below, then load it synchronously. This also shows the explicit-source alternative for
users who need precise ordering after other plugins. Choose **one** file-loading method, not both." ·
"Declarations file (trusted tmux configuration, not a shell script)" · the **Try it** paragraph · the
**Why not inline?** paragraph ("… A separate parse is required. No generated shell fragments or delayed startup
sleeps.").

**PRD §5 material:** the sentence "For [Tubular](https://github.com/dabstractor/tubular-tmux), register the exact
table **before loading Tubular**. Append rather than replacing existing styles. This snippet does not install the
binding." + block:

```tmux
set -ag @tubular_tables ' resize-repeat:resize'
set -g @tubular_resize_color '#ffa066'
```

and the five rows (Symptom → First check): `unknown command: bind-repeat` on startup only · Prefix does the old
thing · First press works but repetition doesn't · Normal Meta shortcut fires · Group remains after editing —
copy the cell text from PRD.md exactly.

**Uninstall block (verbatim from uninstall_recipe.md):**

```tmux
set-option -su 'command-alias[INDEX]'     # quote it: zsh treats [ ] as a glob
set-option -su @_bind_repeat_alias
set-option -su @_bind_repeat_slot
set-option -su @bind-repeat-ready
set-option -gu @bind-repeat-file          # your own option (global session); optional
```

**Message quoting rule:** write `tmux-bind-repeat: ` + the literal prefix from the script; where the script has
`$var`, write a placeholder in angle brackets (e.g. `tmux X is not supported (need >= 3.8)`), never an invented
example value other than the `tmux 3.4` example already in the current README.

### Integration Points

```yaml
PIPELINE:   # no .prd/checks.json → the orchestrator's validation loop is the only gate; the checks below are the item's gates
TESTS:      # tests/test_packaging.py ReadmeRecipeTests (unchanged) — the only automated README consumer
PARALLEL:   # P1.M5.T2.S1 adds "## Supported tmux / OS" + one sentence in "**Supported tmux.**" — consume, do not duplicate
NEXT:       # P1.M5.T3.S2 (CHANGELOG.md, LICENSE) adds See-also links if absent; P1.M5.T4.S1/S2 sweep consistency and links
PRODUCT:    # bind_repeat.tmux / scripts/bind-repeat.sh byte-identical; no option added
GIT:        # do not commit or stage; only README.md (+ plan/) may change
```

## Validation Loop

### Level 1: Structure & style (after writing)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
grep -n -i -E "design stage|proposed|plan/|\.pi/|dotfiles|not an installable" README.md        # expected: no output
grep -n -E "^## " README.md                                                                     # expected order: Installation,
                                                                                                 # Supported tmux / OS, Public interface,
                                                                                                 # Declaration rules, A different leader,
                                                                                                 # Optional feedback with Tubular,
                                                                                                 # Troubleshooting, Limitations,
                                                                                                 # Reload and upgrade, Removal and uninstall,
                                                                                                 # Development, See also
grep -c 'unbind -a\|unbind-key -a' README.md                                                     # every hit must sit in a "never"/"Never" sentence
grep -n -i "kill-server\|kill server" README.md                                                  # only inside the never-sentence, if at all
```

### Level 2: The pinned test and the content checks

```bash
cd tests && python3 -B -m unittest test_packaging -v 2>&1 | tail -n 3; cd ..          # ReadmeRecipeTests ... OK
python3 -B - <<'EOF'
import re, pathlib
rd = pathlib.Path("README.md").read_text(); prd = pathlib.Path("PRD.md").read_text()
def blocks(t): return re.findall(r"```tmux\n(.*?)```", t, re.S)
missing = [b for b in blocks(prd) if b.strip() and b.strip() not in rd]
assert not missing, f"PRD tmux blocks missing from README: {missing[:1]}"
for needle in ["## Supported tmux / OS", "## Public interface", "## Troubleshooting", "## Limitations",
               "## Reload and upgrade", "## Removal and uninstall", "Choose **one** file-loading method, not both",
               "3.7 and older are unsupported", "https://github.com/tmux/tmux/issues/3476",
               "set-option -su 'command-alias[INDEX]'", "show-options -sv @bind-repeat-ready",
               "empty fourth argument", "unbind-key -q -T", "prefix + `U`", "run-shell -b"]:
    assert needle in rd, needle
# every quoted product message exists verbatim (prefix match) in the scripts
prod = pathlib.Path("bind_repeat.tmux").read_text() + pathlib.Path("scripts/bind-repeat.sh").read_text()
quoted = set(re.findall(r"tmux-bind-repeat: ([^`]*?)`", rd))
for q in quoted:
    q = q.split("<")[0].split(" X ")[0].split("…")[0].strip()
    if len(q) > 12 and "$" not in q and not q.startswith(("…", "PROBLEM")):
        assert q in prod, f"invented message: {q!r}"
# every bind-repeat example has exactly three arguments
for line in re.findall(r"^bind-repeat\s+(.*)$", rd, re.M):
    code = line.split("#")[0]; assert len(__import__("shlex").split(code)) == 3, line
# every relative link resolves; every in-page anchor exists
for target in re.findall(r"\]\(([^)]+)\)", rd):
    path, _, anchor = target.partition("#")
    if path and not path.startswith("http"): assert pathlib.Path(path).exists(), target
    if anchor and not path:
        heads = [re.sub(r"[^a-z0-9 -]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ (.*)$", rd, re.M)]
        assert anchor in heads, target
print("README_CHECKS_OK", len(quoted), "messages,", len(blocks(rd)), "tmux blocks")
EOF
```

### Level 3: Evidence consistency

```bash
# Matrix rows: the versions README lists as supported are exactly the `pass` rows of the report (if it exists)
R=plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md
[ -f "$R" ] && grep -E '\| *pass' "$R" | cut -c1-60            # compare with the README table by eye; no extra version
grep -n "MIN_SUPPORTED='3.8'" bind_repeat.tmux                  # unchanged; README says 3.8
# The whole packaging module and the fast hygiene tests still pass
cd tests && python3 -B -m unittest test_packaging test_release -v 2>&1 | tail -n 2; cd ..   # OK
git status --porcelain | grep -v '^.. plan/'                      # expected: only " M README.md"
git diff --stat -- bind_repeat.tmux scripts/                      # expected: empty
```

### Level 4: Reader validation (manual, no tools)

- A user who has only README: can they install without TPM? declare a group? tell why `unknown command:
  bind-repeat` happened once at startup? unbind one key? uninstall completely? upgrade with a changed alias?
  Each answer must be findable by heading in under a minute.
- Every "Try it" claim matches PRD §2 verbatim; every fix names a command that exists in this repository or in tmux.
- No sentence promises safety for destructive repeated commands (PRD §4); no sentence recommends what SPEC forbids.

## Final Validation Checklist

### Technical Validation
- [ ] `ReadmeRecipeTests` OK; `test_packaging` + `test_release` modules OK
- [ ] Level 2 Python check prints `README_CHECKS_OK`; no invented message, no 2- or 4-argument example
- [ ] Headings in blueprint order; all in-page anchors and relative links resolve; See-also links only to existing files
- [ ] `git status`: only README.md outside plan/; product files byte-identical

### Feature Validation
- [ ] PRD §2 blocks/prose and §5 block/table present verbatim; the pinned strings intact
- [ ] Interface table has the three public rows + owned records; G1 readiness and G2 arity sentences present
- [ ] Troubleshooting: 5 PRD rows + all current remedies + alias-refusal rows + concurrency row
- [ ] Limitations cover PRD §4, G19, G2, ≤3.7, per-version note
- [ ] Removal (SPEC) and uninstall (validated recipe) present; the NEVER sentence present; no kill-server advice
- [ ] Matrix: pass rows only; ≤3.7 unsupported sentence with the issue link

### Documentation & Deployment
- [ ] Design-stage banner and "proposed" wording gone; no plan/ or author-config references
- [ ] Result notes: matrix source used, pending CHANGELOG/LICENSE links for S2, any PRD drift

---

## Anti-Patterns to Avoid

- ❌ Editing PRD.md or tests to make the README/PRD pair match — report drift instead
- ❌ Listing a tmux version as supported that the matrix report does not show as `pass`; lowering the floor
- ❌ Inventing or paraphrasing a `tmux-bind-repeat: …` message, option name or remedy
- ❌ Recommending `unbind -a`, clearing `command-alias`, killing a server, or `run-shell -b`
- ❌ Presenting the `[`/`]` example, the leader example or any table name as a plugin default (PRD §0)
- ❌ Linking CHANGELOG.md/LICENSE before they exist; leaving relative links to plan/
- ❌ Rewriting the PRD §2 recipes "for clarity" — the packaging test runs them literally
- ❌ Touching `bind_repeat.tmux`, `scripts/bind-repeat.sh`, or any test

**Confidence Score**: 8/10 — documentation-only, every mandatory string and source is pinned; the residual risk is
the in-flight matrix section (handled by the explicit fallback) and the wording of the three alias-refusal rows
(read from `bind_repeat.tmux` 265–290 at implementation time).
