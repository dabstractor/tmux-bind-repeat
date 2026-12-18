---
name: "P1.M5.T4.S1 — README overview/features/options consistency sweep"
description: |
  Mode B changeset-level doc sync. Re-read README.md top to bottom against the SHIPPED artifacts
  (bind_repeat.tmux, scripts/bind-repeat.sh, tests/, the matrix report) and make every sentence
  true of what was actually built and proven. Docs only: README.md is the only file this item edits.
---

## Goal

**Feature Goal**: Every claim in `README.md` is traceable to a shipped artifact, a passing test or the executed version matrix — or is explicitly marked `expected, untested on tmux 3.8a`. The version story (entry-point floor vs. verified version vs. rejected versions) is stated consistently in all four places it appears.

**Deliverable**: A modified `README.md` (nothing else outside `plan/`). In the result message: a short list of *human-owned spec drift* items (PRD.md wording that no longer matches reality) for P1.M5.T4.S2 to consolidate — PRD.md and SPEC.md are never edited.

**Success Definition**:
- `python3 -B plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py --report plan/001_fdc5bc2c748f/P1M5T4S1/research/findings-after.md` exits 0 and prints `README_CONSISTENCY_OK`, with only the constant WARN lines listed under "Expected steady state".
- The full release suite is green: `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` → `OK (263 tests)` on tmux 3.8a (it pins README text through `tests/test_packaging.py::ReadmeRecipeTests`).
- `git status --porcelain` outside `plan/` shows only ` M README.md` (plus `?? CHANGELOG.md` / `?? LICENSE` if P1.M5.T3.S2 has landed).

## User Persona

**Target User**: (1) a tmux user reading the README to decide whether to install and how; (2) the maintainer publishing v1.0.0; (3) the next agent, P1.M5.T4.S2 (cross-link check + drift report), which consumes this README.

**Use Case**: Install from the README without reading the source; troubleshoot from the table; know exactly which tmux versions are proven.

**User Journey**: Read blurb → Installation (TPM or run-shell) → Supported tmux / OS → Public interface → Troubleshooting. Every step's statements must match what the plugin really does on a fresh server.

**Pain Points Addressed**: A README that says "tmux 3.8+" while the matrix shows tmux 3.8 itself FAILED the suite; a "Try it" step no test proved; pre-release framing ("After release, install…"); a test-suite prerequisite (`shellcheck`) the Development section never mentions.

## Why

- PRD §6.3: "Ship working README recipes, supported tmux / OS matrix, limitations…". The README rewrite (P1.M5.T3.S1) is done; this item is the final consistency pass over the whole changeset (SOW §5 Mode B: whole-changeset docs only make sense once everything is in place).
- PRD §2: "support for earlier releases must be demonstrated, not inferred" — the README must say what was demonstrated, nothing more.
- The research run of the checker (below) found 5 concrete FAILs in the current README; all are fixable with prose edits.

## What

### Findings of the research run (the punch list)

Produced by `python3 -B plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py --report …/research/findings.md` against the README as left by P1.M5.T3.S1 (commit `08c2bd3`). Line numbers are that revision's.

| # | Check | Finding | Required resolution |
| --- | --- | --- | --- |
| F1 | `vocabulary` FAIL | L31: "**After release**, install with the user's normal TPM install chord…" — pre-release framing (PRD §2 wording carried verbatim). | Make it time-neutral: "Install with your normal TPM install chord (normally prefix + `I`), then reload the config." Report the PRD wording as drift. |
| F2 | `version floor` FAIL + 2 WARN | L21 "Target tmux 3.8+ on Unix…", the "**Why tmux 3.8.** tmux 3.8 or newer…" paragraph, L80 "tmux **3.7 and older are unsupported**", L211 "Run the test suite against tmux 3.8+ on `PATH`" — all imply 3.8 works, while the same section says "Tested and rejected: tmux 3.8 (FAILED — 56 failures, 7 errors)" and the matrix report agrees. | State three distinct facts everywhere the version is mentioned: **floor** = 3.8 (what `bind_repeat.tmux` enforces: `MIN_SUPPORTED='3.8'`, message `need >= 3.8`), **verified** = 3.8a only, **rejected** = 3.8 and older (3.8: 56 failures, 7 errors). See Task 2 for the exact wording. Do **not** change `MIN_SUPPORTED` (product code, owned by P1.M3.T1.S2); report "gate admits a version the suite rejects" as drift. |
| F3 | `proven claims` FAIL | Try-it sentence "Press prefix + M-Up to start layout selection directly." — no real-client test presses M-Up / runs `previous-layout` (only adapter unit tests use the string `M-Up`). Resize through a real client *is* proven (`test_try_it_three_adjustments_not_four_then_direction_and_step_changes`). | Mark it: "(expected, untested on tmux 3.8a — the suite proves resize groups through a real client, not `previous-layout`)" or delete the sentence. The checker requires `untested` in the Try-it paragraph while `M-Up` is there. |
| F4 | `version floor` (new check) | Development says nothing about `shellcheck`, but `tests/test_release.py:40–46` **fails the gate** when it is missing ("it is not optional"). | Add one sentence to `## Development`: the suite needs Python 3 and `shellcheck` on `PATH`; missing tooling fails rather than skips. Do not state a minimum Python version (none was tested). |
| F5 | `overview` (new check) | The blurb (everything before `## Installation`) names the alias and "no Python, Bash, TPM or status line required", but not the two loading recipes nor `@bind-repeat-file` — the contract's "features list names both loading recipes and the file option". | Add one sentence to the blurb: loads with TPM or one synchronous `run-shell` line; optional `@bind-repeat-file` sources the declarations right after the alias exists. |
| F6 | `live` WARN (constant) | The work-item contract says "`show-options -g` on a private server shows `@bind-repeat-ready` and `@_bind_repeat_*` after a load". **Probed: false.** `show-options -g | grep -ci bind` → 0. They are *server* options: `show-options -sv @bind-repeat-ready` → `1`; `show-options -s` lists `@_bind_repeat_alias`, `@_bind_repeat_slot`, `@bind-repeat-ready`. Only `@bind-repeat-file` is global-session (read with `-gv`). | **Do not change the README to match the contract phrase** — the README is right (Public interface: "server option", `tmux show-options -sv @bind-repeat-ready`). Leave as is; mention in the result. |
| F7 | `matrix` | README table (3.8a · Linux 7.3.9-arch1-1 x86_64 · OK — 263 tests, 0 skipped · 2026-12-18) and the rejected list (3.8: 56/7, 3.7c: 88/32, 3.6b: 88/34, 3.6a: 88/34) already equal `P1M5T2S1/research/matrix_report.md` (header: date 2026-12-18T02:39:20, uname Linux 7.3.9-arch1-1 x86_64). | Keep those two elements byte-for-byte. The checker re-verifies them; never edit the report. |

Everything else checked green in the research run (44 `ok` lines): all 13 quoted `tmux-bind-repeat: …` messages exist in the scripts (the exact "(TMUX is unset)" text was confirmed by running the entry point outside a server: rc 1); option names and scopes match the code; the three PRD tmux declaration/recipe blocks and the Tubular block are byte-identical; the four recipe lines pinned by `ReadmeRecipeTests` are present; the documented commands run on a private server after a load; fresh-server first free slot is 6 as the README says; `run_matrix.py --dry-run` exits 0.

### Claim → evidence map (use it to judge any sentence you touch)

| README claim | Proven by |
| --- | --- |
| Any member is an entry; direction change on the second key; entry and each press run exactly once; non-member delivered once (BR2/BR3) | `tests/test_input.py::test_prefix_a_b_d_a_then_prefix_d_entry_once_member_repeat_nonmember_delivered_once`, `test_try_it_three_adjustments_not_four_then_direction_and_step_changes`; control pair `tests/test_control.py` (P1.M1.T2) |
| "three adjustments, not four" | `test_try_it_three_adjustments_not_four_then_direction_and_step_changes` (TRY_IT_RESIZE lines are the PRD block verbatim) |
| "Why not inline?" (alias expands at parse time; fails on a fresh server, works on reload) | `tests/test_fixtures.py::test_inline_declarations_fail_on_a_fresh_server_and_pass_on_reload` |
| Leader section: native prefix during a group does not re-enter; a root leader re-enters; paste/Unicode; copy mode | `test_native_prefix_during_a_group_does_not_re_enter`, `test_root_leader_during_a_group_re_enters`, `test_paste_and_unicode_reach_the_pane_once_and_end_the_group`, `test_copy_mode_member_stays_in_the_group_until_a_nonmember_then_q_exits`, `test_same_script_with_a_user_owned_root_leader_and_prefix_none` |
| Read-only client sees `Client is read-only`, recovers on the next key | `test_read_only_client_shows_the_error_and_recovers_on_the_next_key` |
| Table name reaches the status line verbatim, no theme (BR6) | `test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit` |
| No shell/option write on the repeat path | `test_neither_the_load_nor_the_hot_path_writes_an_option`; hot-path trace `tests/test_registration.py` (P1.M4.T2.S3) |
| Native `repeat-time` / `initial-repeat-time` incl. zero; no stale reset (BR4) | `tests/test_timing.py` (P1.M4.T3.S1), `tests/test_control.py` |
| Readiness before file sourcing; file failure TPM-visible; recursion guard | `tests/test_registration.py` (P1.M3.T3.S2/S3, P1.M4.T2.S2) |
| Reload idempotent, replacement, collision, foreign alias, two servers | `tests/test_reload.py`, `tests/test_registration.py` (P1.M2.T2.S3, P1.M3.T2.S4, P1.M4.T2.S3) |
| Uninstall recipe (`set-option -su`, slot read-back, built-ins occupy 0..5 on 3.8a) | `P1M4T2S3/research/uninstall_recipe.md`; probed live: `@_bind_repeat_slot` = 6 on a fresh server |
| POSIX, interpreter-free, offline, single `*.tmux`; `shellcheck` mandatory | `tests/test_release.py` (P1.M5.T1.S1) |
| Matrix rows | `P1M5T2S1/research/matrix_report.md` |
| "Bare M-n/M-p remain available" (comment inside the PRD declarations block) | Follows from the proven mechanism: the adapter binds only in `prefix` and the group table (`scripts/bind-repeat.sh` step 3; root-shortcut evidence above). It is PRD-verbatim inside a tmux block → **keep, do not edit**. |
| Tubular snippet | PRD §5 content; not testable here → keep as is. |

### Success criteria

- [ ] SC1 Matrix table rows == pass rows of the report; rejected list == fail rows; counts, OS and date equal (checker `matrix`).
- [ ] SC2 Floor / verified / rejected stated consistently; Development names tmux 3.8a (checker `version floor`).
- [ ] SC3 Every quoted `tmux-bind-repeat:` message exists in the scripts (checker `diagnostics`).
- [ ] SC4 Option names and scopes match the code; server options are documented as read with `-s`/`-sv`, never `-g` (checker `options`, `live`).
- [ ] SC5 Try-it, Why-not-inline, blurb, leader and read-only claims map to named tests; the M-Up sentence is marked or gone (checker `proven claims`).
- [ ] SC6 No stale or pre-release wording (checker `vocabulary`).
- [ ] SC7 Overview names both loading recipes and `@bind-repeat-file`; PRD tmux blocks byte-identical; headings in blueprint order (checker `overview`, `pinned recipes`, `headings`; `tests/test_packaging.py`).
- [ ] SC8 Documented commands and flags run on a private server after a real load (checker `live`).
- [ ] SC9 Only `README.md` changes outside `plan/` (checker `scope`; `git status --porcelain`).

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" — Yes: the artifact to edit, every source of truth it must agree with (with line references), the mechanical checker that encodes each rule, the known findings, the exact wording to produce, and what must not change.

### Documentation & References

```yaml
- file: README.md
  why: THE artifact. Edit only this file. Sections in order: blurb, ## Installation, ## Supported tmux / OS
       (contains the bold "Why tmux 3.8." paragraph), ## Public interface, ## Declaration rules, ## A different leader,
       ## Optional feedback with Tubular, ## Troubleshooting, ## Limitations, ## Reload and upgrade, ## Removal and uninstall,
       ## Development, ## See also.
  pattern: one diagnostic per Troubleshooting row, quoted in backticks with … / <placeholder> wildcards
  gotcha: tests/test_packaging.py pins these substrings — the four recipe lines, "## Installation",
          "Choose **one** file-loading method, not both", "tmux 3.8" — and the four PRD tmux blocks must stay byte-identical.

- file: bind_repeat.tmux
  why: source of truth for messages, options, the version floor
  pattern: fail() L13-14 prints 'tmux-bind-repeat: %s'; gate_fail() L50-52 (stderr + message line); die() in the adapter prints
          'tmux-bind-repeat: PROBLEM; expected bind-repeat KEY TABLE ...COMMAND...; REMEDY'
  critical: L47 MIN_SUPPORTED='3.8' (product code — do not edit); message L78 "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)";
          L28 "(TMUX is unset)"; L63 recursion guard; L168/171/174 plugin-path refusals; L271/279/283 alias ownership;
          L306/309 @bind-repeat-file; L327 "failed to source"; READY L185 set with `set-option -s` (L189/195/247);
          SOURCING L61; FILE read with `show-options -gv @bind-repeat-file` (L295) → global session option.

- file: scripts/bind-repeat.sh
  why: the "Bad declaration" row's message family
  pattern: die PROBLEM REMEDY at L50-133 (invalid KEY / reserved TABLE / bind failures)
  gotcha: the prefix is never adjacent to the message body in source — that is why the checker strips it before matching.

- file: tests/test_packaging.py
  why: ReadmeRecipeTests (L286-301) — the unit tests that FAIL if the pinned README text changes
  pattern: four LINES + "## Installation" + "Choose **one** file-loading method, not both" + "tmux 3.8"

- file: tests/test_release.py
  why: the release hygiene gate; L40-46 make shellcheck mandatory (README Development must say so)

- file: tests/test_input.py
  why: the real-client evidence for the blurb, Try-it, leader and read-only claims (13 tests, names in the map above)

- file: tests/test_fixtures.py
  why: L450-473 prove "Why not inline?"

- file: plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md
  why: the executed matrix — the ONLY source for which versions may appear as supported
  critical: header date 2026-12-18T02:39:20, uname Linux 7.3.9-arch1-1 x86_64; fail rows 3.6a/3.6b (88/34), 3.7c (88/32),
          3.8 (56/7); one pass row 3.8a (263 tests). Never edit it.

- file: plan/001_fdc5bc2c748f/P1M5T3S1/research/readme_checks.md
  why: what the README rewrite already verified (gates it passed) — keep all of it true

- file: plan/001_fdc5bc2c748f/P1M5T3S2/PRP.md
  why: CONTRACT of the parallel item: it adds CHANGELOG.md, LICENSE and a `## License` section in README directly before
       `## See also`, plus two See-also links. It may land before or after this sweep.
  gotcha: do NOT add, remove or move `## License` or edit `## See also`; the checker accepts the heading with or without it.

- file: plan/001_fdc5bc2c748f/P1M5T4S2 (tasks.json context_scope)
  why: the NEXT item verifies every relative link/anchor in README/CHANGELOG and reports human-owned spec drift.
  pattern: collect drift items in your result (do not edit PRD.md / SPEC.md, do not do the link sweep yourself).

- file: plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py
  why: the mechanical gate for this item (research tool, stdlib only, not product code; ~5 s; starts and kills a private server)
  pattern: prints one line per check; exit 0 only when no FAIL; --report PATH.md writes a findings table

- docfile: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §2 runtime architecture (alias → adapter → two native bindings; entry point → alias/ownership/readiness → optional file)
  section: "## 2. Runtime architecture (target)"

- file: PRD.md
  why: content source (§2 first run, §5 troubleshooting, §6.3 delivery). Human-owned: read, never edit.
```

### Current codebase tree

```bash
tmux-bind-repeat/
├── bind_repeat.tmux          # entry point (POSIX sh, run by TPM or run-shell)
├── scripts/bind-repeat.sh    # config-time adapter (alias target)
├── README.md                 # ← the only file this item edits
├── PRD.md  SPEC.md           # human-owned, read-only for the pipeline
├── CHANGELOG.md LICENSE      # arrive from P1.M5.T3.S2 (parallel) — not yours
└── tests/                    # brharness.py run_matrix.py test_*.py (263 tests)
```

### Desired codebase tree

```bash
README.md                                      # modified: consistent with the shipped artifacts
plan/001_fdc5bc2c748f/P1M5T4S1/research/
├── readme_consistency_check.py                # the gate (exists; run it, do not weaken it)
├── findings.md                                # research run (before) — exists
└── findings-after.md                          # produced by your final run (--report)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: `show-options -g` is GLOBAL SESSION scope: it never shows @bind-repeat-ready or @_bind_repeat_*
#           (server options). The work-item contract's "-g" phrase is loose; README's "-sv"/server wording is correct.
# CRITICAL: tmux 3.8 passes the entry-point floor (MIN_SUPPORTED='3.8') but FAILED the suite (56 failures, 7 errors).
#           Only 3.8a passed. README must say so in every place it mentions a version.
# GOTCHA:   `fail`/`gate_fail`/`die` print the prefix via printf, so grep for the message BODY, not "tmux-bind-repeat: <body>".
# GOTCHA:   the adapter's die() format is "tmux-bind-repeat: PROBLEM; expected bind-repeat KEY TABLE ...COMMAND...; REMEDY".
# GOTCHA:   the version-gate message is quoted with a <version> placeholder on purpose (scripts hold only $gate_reported).
# GOTCHA:   the README's rejected sentence lists versions without the "tmux " prefix after the first; keep that shape.
# CRITICAL: no pipeline checks are configured (no .prd/checks.json) — the orchestrator runs nothing declared; the
#           Validation Loop below IS the gate. Run all of it; the full suite takes ~2.5 minutes on 3.8a.
```

## Implementation Blueprint

### Data models and structure

None — documentation only. No code, tests, options or product files change.

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: BASELINE (no edits)
  - RUN: git status --porcelain            # expect: plan/ items only, possibly README/CHANGELOG/LICENSE from P1.M5.T3.S2
  - RUN: python3 -B plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py
  - EXPECT: README_CONSISTENCY_FAIL with exactly the F1–F5 FAIL lines (vocabulary L31, version floor ×2 incl. Development,
    proven claims M-Up, overview ×2). If a FAIL names anything else, resolve it the same way (remove or mark) and note it.

Task 1: FIX README.md L31 — pre-release framing (F1)
  - REPLACE: "After release, install with the user's normal TPM install chord (normally prefix + `I`), then reload the config."
  - WITH:     "Install with your normal TPM install chord (normally prefix + `I`), then reload the config."
  - KEEP: "clone the release into the path below" (noun; fine) and every other PRD §2 sentence.

Task 2: FIX the version story in all four places (F2, F4)
  - L21: REPLACE "Target tmux 3.8+ on Unix with `/bin/sh`; support for earlier releases must be demonstrated, not inferred."
    WITH "Runs on tmux 3.8a on Unix with `/bin/sh` — the only version the release suite has passed. The entry point refuses
    anything older than 3.8; tmux 3.8 itself and older are unsupported ([Supported tmux / OS](#supported-tmux--os))."
    (must still contain the substring "tmux 3.8" — pinned by ReadmeRecipeTests)
  - "Why tmux 3.8." paragraph: RETITLE the bold lead to "**Why tmux 3.8a.**" and make the body say: the floor is 3.8
    (quote the real gate message "(need >= 3.8)" exactly — the checker reads MIN_SUPPORTED); 3.8a is the verified version;
    3.8 itself failed the suite (56 failures, 7 errors) and is unsupported like 3.7 and older. Keep the capability sentence
    ("asks the server … for `command-alias` as an array option, the `#{q:}` shell escape and `run-shell` arguments with `-E`"
    — matches bind_repeat.tmux L83-91) and the sentence "the test suite itself develops against tmux 3.8a".
  - L80: REPLACE "tmux **3.7 and older are unsupported**" WITH "tmux **3.8 and older are unsupported**"; keep the
    send-keys -K / issue 3476 explanation and the "Only the versions in the table have passed; newer versions are untested
    until they are added here" sentence.
  - Troubleshooting row for the gate message: keep the quoted message; adjust the Fix cell to "3.8 and older are unsupported".
  - Limitations bullet "tmux 3.7 and older are unsupported" → "tmux 3.8 and older are unsupported".
  - L211 (## Development): REPLACE "Run the test suite against tmux 3.8+ on `PATH`." WITH "Run the test suite against tmux 3.8a
    on `PATH`." ADD: "It needs Python 3 and `shellcheck` on `PATH`; missing tooling fails the gate rather than skipping."
  - NEVER: edit MIN_SUPPORTED, any script, any test, or the matrix report.

Task 3: FIX the Try-it paragraph (F3)
  - REPLACE "Press prefix + M-Up to start layout selection directly."
    WITH "Press prefix + M-Up to start layout selection directly (expected, untested on tmux 3.8a: the suite proves resize
    groups through a real client, not `previous-layout`)."
  - KEEP every other Try-it sentence verbatim (the "three adjustments, not four" claim is tested).

Task 4: FIX the blurb (F5)
  - ADD one sentence after "…keep their native tmux behavior.":
    "Load it with TPM or one synchronous `run-shell` line; an optional `@bind-repeat-file` option sources your declarations
    right after the alias exists."
  - KEEP: "No Python, Bash, TPM or status line required by the plugin itself."

Task 5: SWEEP every other section top to bottom against the claim → evidence map
  - FOR each sentence that states behaviour: find it in the map or in a test name; if neither, REMOVE it or mark
    "expected, untested on tmux 3.8a".
  - DO NOT: change Public interface scopes (already correct), any quoted message, the matrix table, the rejected sentence,
    the PRD tmux blocks, the four recipe lines, ## See also, or add ## License (P1.M5.T3.S2's).
  - RECORD every PRD.md sentence you had to deviate from (L31 "After release", §2 "Target tmux 3.8+", the M-Up sentence)
    as a human-owned drift item for P1.M5.T4.S2 — in your result, not in PRD.md.

Task 6: VALIDATE (see Validation Loop) and write findings-after.md

Task 7: REPORT: result = list of README edits (line-level), the checker verdict line, the suite's final "OK" line,
         `git status --porcelain` output, the drift list, and the note that the contract's `show-options -g` phrase is
         loose (F6) and was intentionally not applied.
```

### Implementation Patterns & Key Details

```markdown
<!-- Before (L31) -->
After release, install with the user's normal TPM install chord (normally prefix + `I`), then reload the config.
<!-- After -->
Install with your normal TPM install chord (normally prefix + `I`), then reload the config.

<!-- Before (L21) -->
Target tmux 3.8+ on Unix with `/bin/sh`; support for earlier releases must be demonstrated, not inferred.
<!-- After: says what was demonstrated; keeps "tmux 3.8" -->
Runs on tmux 3.8a on Unix with `/bin/sh` — the only version the release suite has passed. The entry point refuses anything
older than 3.8; tmux 3.8 itself and older are unsupported ([Supported tmux / OS](#supported-tmux--os)).
```

```text
# Expected steady state of the checker (exit 0):
#   README_CONSISTENCY_OK (N ok, 2 warn)
#   WARN live  show-options -g does not show server options: README must point at -s/-sv for these   ← constant, informational
#   WARN live  README "fresh server first free slot is 6" claim: slot here is '6'                  ← constant on 3.8a
# Any other WARN (version floor: "states the floor without the verified version nearby") means a floor
# sentence still lacks "3.8a" on the same line — fix the wording until only the two constant WARNs remain.
```

### Integration Points

```yaml
DOCUMENTS:
  - modifies: README.md (only)
  - consumes: P1M5T2S1/research/matrix_report.md (read), tests/ (read), bind_repeat.tmux + scripts/bind-repeat.sh (read)
  - parallel: P1.M5.T3.S2 adds CHANGELOG.md, LICENSE, README `## License` before `## See also` — preserve whatever landed
  - next:     P1.M5.T4.S2 cross-links README/CHANGELOG and consolidates the drift list you report
CONFIG: none.  ROUTES: none.  DATABASE: none.
```

## Validation Loop

No pipeline checks are declared for this repository (no `.prd/checks.json`), so the orchestrator runs no checks of its own: the gates below are the item's required gates. Run every level; each can fail.

### Level 1: Mechanical README consistency (run after every edit; ~5 s)

```bash
python3 -B plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py \
  --report plan/001_fdc5bc2c748f/P1M5T4S1/research/findings-after.md
# Expected: last line README_CONSISTENCY_OK (N ok, 2 warn), exit 0, only the two constant WARN lines above.
# A FAIL line names the check and the offending text — fix README, never the scripts, tests or report.
```

### Level 2: The unit tests that pin README text (fast)

```bash
python3 -B -m unittest discover -s tests -p 'test_packaging.py' -v     # ReadmeRecipeTests must stay green (15 tests)
python3 -B -m unittest discover -s tests -p 'test_release.py' -v       # hygiene gate incl. mandatory shellcheck
# Expected: OK for both. A ReadmeRecipeTests failure means a pinned line or PRD block was altered — restore it.
```

### Level 3: Full release suite (the required gate; ~2.5 min on tmux 3.8a — run it in the background)

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
# Expected: "Ran 263 tests" and a bare "OK" final line, 0 skipped. Same command the matrix ran.
```

### Level 4: Scope and live spot checks

```bash
git status --porcelain -- PRD.md SPEC.md bind_repeat.tmux scripts tests     # Expected: empty
git status --porcelain | grep -v '^?? plan/\|^ M plan/\|tasks.json'          # Expected: only " M README.md"
                                                                            # (+ "?? CHANGELOG.md", "?? LICENSE" from P1.M5.T3.S2)
grep -nE 'design stage|proposed|After release|once released|TODO|placeholder' README.md   # Expected: no output
S=$(mktemp -d)/s; tmux -S "$S" -f /dev/null new-session -d -x 80 -y 24 'cat'              # private server
tmux -S "$S" run-shell "$PWD/bind_repeat.tmux"; sleep 0.5
tmux -S "$S" show-options -sv @bind-repeat-ready            # 1
tmux -S "$S" show-options -s | grep -E '@_bind_repeat|@bind-repeat-ready'   # three records + readiness
tmux -S "$S" show-options -g | grep -ci bind               # 0  (why README says -s/-sv, never -g)
tmux -S "$S" kill-server
```

## Final Validation Checklist

### Technical Validation

- [ ] Checker: `README_CONSISTENCY_OK`, exit 0, only the two constant WARN lines; `findings-after.md` written.
- [ ] `test_packaging.py` and `test_release.py` green.
- [ ] Full suite: `Ran 263 tests` / `OK` on tmux 3.8a.
- [ ] No product, test, PRD or SPEC file modified (`git status --porcelain -- PRD.md SPEC.md bind_repeat.tmux scripts tests` empty).

### Feature Validation

- [ ] SC1–SC9 all ticked; each has a checker line that was red before and is green now.
- [ ] Matrix table and rejected sentence unchanged byte-for-byte from the P1.M5.T3.S1 README.
- [ ] Four places that mention the version (Installation lead, "Why tmux 3.8a.", rejected sentence, Development) agree with each other and with the matrix report.
- [ ] Every sentence in Try-it, the blurb, the leader section and Limitations is in the claim → evidence map or marked untested.
- [ ] `## License` / `## See also` untouched whether or not P1.M5.T3.S2 has landed.

### Code Quality Validation

- [ ] Headings in blueprint order (checker `headings`); no new sections.
- [ ] PRD tmux blocks byte-identical; pinned recipe lines intact.
- [ ] Drift list for P1.M5.T4.S2 present in the result (PRD §2 "After release…", "Target tmux 3.8+", the M-Up sentence; the gate-admits-3.8 observation; the `show-options -g` contract phrase).

### Documentation & Deployment

- [ ] README reads as present-tense documentation of the shipped v1.0.0 artifacts.
- [ ] No minimum Python version claimed; `shellcheck` prerequisite documented.

---

## Anti-Patterns to Avoid

- ❌ Do not edit `PRD.md`, `SPEC.md`, `bind_repeat.tmux`, `scripts/`, `tests/` or the matrix report to make the README true — fix the README, report the drift.
- ❌ Do not change `MIN_SUPPORTED` or "tighten" the gate because 3.8 failed; that is a product decision for humans.
- ❌ Do not rewrite README to say `show-options -g` shows the plugin's server options — it does not.
- ❌ Do not weaken or edit the checker to get green; if a check is genuinely wrong, say so in the result and leave it red.
- ❌ Do not touch `## See also`, add `## License`, or create CHANGELOG/LICENSE — P1.M5.T3.S2 owns them.
- ❌ Do not alter the four PRD tmux blocks or the pinned recipe lines (unit tests fail).
- ❌ Do not claim a minimum Python version, a newer tmux, or any OS the matrix did not execute.
- ❌ Do not add features, options, rows or sections "for completeness"; remove or mark unproven claims instead.

## Supervisor Amendments

2026-12-18 — supervisor, round 1 (procedural; scope, tasks, success criteria unchanged).

- **The `failed to source PATH: …` row is settled — bare `PATH:` is canonical.** README L146 keeps the
  suite-pinned wording (tests/test_registration.py::TroubleshootingTests L1378 pins it byte-exact; the suite's
  `REFUSED` fragments use the same spelling). Do NOT restyle it to `<PATH>`, do NOT touch the test.
- **The checker's diagnostics check was corrected by the supervisor** (not by you): its placeholder split now also
  treats the bare `PATH` of that one message as a wildcard, exactly like `…` and `<placeholder>`. It was a false
  positive — the message does exist in bind_repeat.tmux L327 as `failed to source $FILE: …`. The check is not
  weakened: all 13 quoted messages are still verified against the scripts. Current verdict on HEAD: `README_CONSISTENCY_OK (52 ok, 2 warn)`, exit 0.
  The rule "do not edit the checker" still binds you; the supervisor edit is the only exception and is already done.
- **No human decision is needed on this row.** Drop the "HUMAN DECISION NEEDED" / "one gate stays red" paragraph and
  drift item 6 from the result; keep drift items 1–5 for P1.M5.T4.S2. Report the outcome as a normal success.
- **Tree state:** your README work is already committed as `529f4ca` (hooks ran, clean). Leave that commit alone —
  do not amend, re-commit or add anything. Level 4's "only ` M README.md`" expectation is therefore met by an
  empty `git status --porcelain` outside `plan/`; say so in the result.
