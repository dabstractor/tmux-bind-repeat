---
name: "P1.M5.T4.S2 — Cross-link check and report human-owned spec drift"
description: |
  Mode B final doc sweep. Prove every relative link/anchor in README.md and CHANGELOG.md resolves with an
  ad-hoc stdlib checker kept under plan/ (never product code), prove the checker itself can fail, keep
  PRD.md/SPEC.md byte-identical, and hand the human a verified "Needed spec changes" list. Last item of P1.
---

## Goal

**Feature Goal**: Every relative link and anchor in `README.md` and `CHANGELOG.md` is proven to resolve
(GitHub-style slugs, fenced code excluded) by a reproducible stdlib check; README links into `PRD.md`/`SPEC.md`
land on existing headings; `PRD.md` and `SPEC.md` are byte-identical to `HEAD`; and the human receives one
consolidated, evidence-backed list of spec text that no longer matches the shipped v1.0.0 artifacts.

**Deliverable**:
1. `plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py` — the ad-hoc checker (research tool, stdlib only).
2. `plan/001_fdc5bc2c748f/P1M5T4S2/research/findings.md` — its report (`--report`).
3. `plan/001_fdc5bc2c748f/P1M5T4S2/research/spec_drift.md` — the human-owned change list (table).
4. Optionally `README.md` / `CHANGELOG.md` — only to repair a broken link/anchor, plus one bounded
   conditional edit aligning CHANGELOG's version story with the post-S1 README (Task 4).
5. Result message: checker verdict line, suite verdict line, `git status --porcelain` output, the drift list.

**Success Definition**:
- `python3 -B plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py --selftest` prints `DOCLINK_SELFTEST_OK`, exit 0.
- `python3 -B plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py --report plan/001_fdc5bc2c748f/P1M5T4S2/research/findings.md` prints `DOCLINK_OK (…)` as its last line, exit 0, no `FAIL` line.
- `git status --porcelain -- PRD.md SPEC.md` is empty; `git status --porcelain` outside `plan/` shows at most ` M README.md` and/or ` M CHANGELOG.md`.
- `python3 -B -m unittest discover -s tests -p 'test_packaging.py' -v` and `… -p 'test_release.py' -v` → `OK`; full suite `Ran 263 tests` / `OK` if any file outside `plan/` changed.
- Every verbatim quote in `spec_drift.md` is found in the named file at the named line (checker `drift-quotes`).

## User Persona

**Target User**: (1) the maintainer who owns `PRD.md`/`SPEC.md` and must decide which sentences to update now that v1.0.0 exists; (2) a reader clicking any README/CHANGELOG link on GitHub; (3) the release gate (humans reading the P1 result).

**Use Case**: Open the result, see "every link resolves" with the evidence file, and get a short table of exact line-level edits to the two human-owned documents.

**User Journey**: Read verdict line → open `findings.md` to see each link and where it resolved → open `spec_drift.md` → apply the suggested PRD/SPEC edits by hand (outside the pipeline).

**Pain Points Addressed**: A broken anchor nobody clicked before release; a "drift list" scattered over five task results and a research note that contains at least one false finding (G13 — see Gotchas); CHANGELOG still saying "3.7 and older" after README was corrected.

## Why

- PRD §6.3 requires shipped README/changelog; the PRD and SPEC remain human-owned and were written as *design*
  documents. The pipeline must never edit them, so the last item's job is to verify the pipeline-owned docs
  mechanically and to hand the human an exact, verified edit list.
- PRD §6.1 / §2 ("support for earlier releases must be demonstrated, not inferred"): the drift list is where the
  "Target tmux 3.8+" sentences in both human-owned files get flagged against the matrix evidence.
- P1.M5.T4.S1 (README consistency sweep) edits README prose only and explicitly defers the cross-link sweep and
  the drift consolidation to this item; P1.M5.T3.S2 wrote CHANGELOG and nobody owns its prose afterwards.

## What

### Verified facts from research (commit `2678bfe`, README pre-S1)

- All 26 README inline links and all 5 CHANGELOG inline links + 2 reference definitions resolve today
  (inventory: `plan/001_fdc5bc2c748f/P1M5T4S2/research/link_inventory_and_drift.md` §1). S1 will add one more
  `(#supported-tmux--os)` link in the Installation lead; re-run the checker after it lands.
- **G13 is false.** The work-item contract says PRD links a broken `SPEC.md#cleanup-contract`. Live evidence:
  `PRD.md` L87 reads `[cleanup contract](SPEC.md#reload-and-removal)` and resolves to SPEC L96 `## Reload and
  removal`; `git log --all -S'cleanup-contract' -- PRD.md SPEC.md` finds the string in **no** revision. The
  research note confused link *text* ("cleanup contract") with the anchor. Report "not reproducible", do not
  list a break that does not exist.
- Both drift banners are present verbatim: `PRD.md` L3 `**Status:** proposed public interface; implementation not
  shipped.` and `SPEC.md` L3 `**Design, not current implementation.**`; `SPEC.md` L31 still heads its file table
  `| Proposed file | Responsibility |`.
- `PRD.md` L26 (§2) `Target tmux 3.8+ on Unix with \`/bin/sh\`; support for earlier releases must be demonstrated,
  not inferred.` and `SPEC.md` L56 (step 2) `Target tmux 3.8+ initially.` contradict the matrix: tmux 3.8 FAILED
  (56 failures, 7 errors), only 3.8a passed. `MIN_SUPPORTED='3.8'` still admits 3.8 (product code; not yours).
- CHANGELOG L27–28, L36, L50 say "tmux 3.7 and older are unsupported" while L27 says 3.8 was "tested and
  rejected" and S1 makes README say "tmux 3.8 and older are unsupported".
- `#` comment lines inside fenced code blocks (README L10/28/47/53/57/186, SPEC L101/104) look like headings to a
  naive regex. The checker must strip fences before collecting headings.

### Success criteria

- [ ] SC1 Slugger passes the vectors in "Implementation Patterns" (checker `selftest`, FAIL if any differs).
- [ ] SC2 The checker detects a synthetic broken anchor and a synthetic missing file and exits 1 on them
      (checker `selftest`, fixture built in a temp dir — proves the gate is not vacuous).
- [ ] SC3 Heading sets of README/SPEC/PRD equal the known sets; no fence-comment leaked in (checker `headings`).
- [ ] SC4 Every anchor link resolves in its own file; every relative link resolves to an existing file; every
      `path#anchor` resolves to a heading of that file (checker `links`, `readme→spec`).
- [ ] SC5 Every reference-style use in CHANGELOG has a definition (checker `refs`).
- [ ] SC6 README and CHANGELOG agree with each other and with `P1M5T2S1/research/matrix_report.md` on verified
      version, unsupported set, rejected versions and test count (checker `xdoc-version`).
- [ ] SC7 `PRD.md` and `SPEC.md` unmodified; nothing outside `plan/` changed except README/CHANGELOG (checker `scope`).
- [ ] SC8 Every quote in `spec_drift.md` exists verbatim at the stated line of PRD.md/SPEC.md; every cited test
      name exists in `tests/` (checker `drift-quotes`).
- [ ] SC9 The result message contains the "Needed spec changes (human-owned)" list and the G13 correction.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
— Yes: the exact files to read, the exact links and headings present today, the slug algorithm with test
vectors, the checker's check list and output contract, the known false finding, the full drift seed list with
evidence, the conditional CHANGELOG edit, and the gates.

### Documentation & References

```yaml
- file: README.md
  why: THE audited doc (S1 has just rewritten prose). Sections in order: blurb, ## Installation, ## Supported tmux / OS,
       ## Public interface, ## Declaration rules, ## A different leader, ## Optional feedback with Tubular,
       ## Troubleshooting, ## Limitations, ## Reload and upgrade, ## Removal and uninstall, ## Development,
       ## License, ## See also.
  pattern: inline links `[text](dest)`; dest is `#anchor`, `relative/path`, `path#anchor` or https URL
  gotcha: six `#`-comment lines live INSIDE ```tmux fences (not headings); L36 is a bare URL inside a ```sh fence
          (not a link); L80 and L165 have links nested in prose parentheses — capture the URL up to the first `)`.

- file: CHANGELOG.md
  why: audited doc; also the ONLY doc you may edit beyond link repair (Task 4)
  pattern: Keep-a-Changelog; `## [Unreleased]` and `## [1.0.0] - 2026-12-18` are shortcut reference uses whose
          definitions sit at L52–53 (`[label]: https://…`) — these are external, never fetched
  gotcha: L43 "(README, Removal and uninstall)" is a prose mention, not a link — soft check only

- file: PRD.md
  why: human-owned. Links: L3 → SPEC.md, README.md; L87 → SPEC.md#reload-and-removal (RESOLVES); L91 external.
       Drift lines: L3 status banner; L26 "Target tmux 3.8+…"; L31 "After release, install…"; Try-it M-Up sentence;
       L110 §6.3 "Remove design-stage banners only with runnable code and passing isolated tests" (the human's
       authorisation to act on the list).
  critical: NEVER edit. `git status --porcelain -- PRD.md SPEC.md` must stay empty.

- file: SPEC.md
  why: human-owned. Links: L3 → PRD.md, PRD.md#product-boundary--mandatory; L5 → six internal anchors (all resolve).
       Drift lines: L3 "Design, not current implementation."; L31 "| Proposed file |"; L44 @bind-repeat-ready
       "Clear owned readiness on init failure"; L42 "exactly three arguments"; L56 "Target tmux 3.8+ initially";
       L58 alias schematic (default-shell, G18); L96–106 input table (no read-only row, G19); L118 fixture table
       (paste/Unicode, G15).
  critical: NEVER edit.

- file: plan/001_fdc5bc2c748f/P1M5T4S1/PRP.md
  why: CONTRACT of the dependency. Its Task 2 fixes the version story in README (floor 3.8 / verified 3.8a /
       rejected "3.8 and older"); Task 7 reports a drift list meant for you. Its F6 note (`show-options -g` phrase
       in a task contract is loose) is informational, not PRD/SPEC drift.
  gotcha: if the S1 result text is not available to you, the seed list below already contains every drift item
          its PRP names (D5, D7, D8, the gate-admits-3.8 observation, the `-g` note).

- file: plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py
  why: style to mirror (stdlib only, `ROOT` from `__file__`, one `ok|FAIL|WARN` line per check, `--report PATH.md`,
       exit 0 iff no FAIL). It has NO link checks — you are not duplicating it.

- file: plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md
  why: source of truth for verified/rejected versions (pass row 3.8a · 263 tests · 0 skipped; fail rows 3.6a, 3.6b,
       3.7c, 3.8). Read, never edit.

- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md
  why: G1–G21 — each row is a place the implementation deliberately deviates from SPEC/PRD text; the drift seed
       list selects the ones that are visible in the human-owned files.

- file: plan/001_fdc5bc2c748f/P1M5T4S2/research/link_inventory_and_drift.md
  why: YOUR research notes — full link inventory with expected resolution, the G13 correction, drift seed list
       (D1–D14) with evidence test names, slug vectors. Read first.

- file: tests/test_packaging.py
  why: ReadmeRecipeTests pins README substrings (four recipe lines, "## Installation", "Choose **one** file-loading
       method, not both", "tmux 3.8") and the PRD tmux blocks byte-for-byte — do not touch them when repairing a link

- file: tests/test_release.py
  why: hygiene gate (one root-level *.tmux, POSIX, mandatory shellcheck). Your checker lives under plan/, so it is
       invisible to it — keep it there.

- url: https://github.com/Flet/github-slugger/blob/main/index.js
  why: the exact anchor algorithm GitHub renders (lowercase; strip everything but letters/digits/underscore/space/hyphen;
       spaces → hyphens; Nth duplicate gets -N)
  critical: em dash and `/` are deleted, so "Supported tmux / OS" → `supported-tmux--os` and
            "Product boundary — mandatory" → `product-boundary--mandatory`

- url: https://spec.commonmark.org/0.31.2/#links
  why: inline links, reference definitions `[label]: dest`, shortcut references `[label]`, fenced code blocks
  critical: links inside fenced code are NOT links; a `)` inside the URL ends an inline dest unless angle-bracketed
```

### Current codebase tree

```bash
tmux-bind-repeat/
├── bind_repeat.tmux  scripts/bind-repeat.sh  tests/ (brharness.py run_matrix.py test_*.py — 263 tests)   # product — read only
├── README.md  CHANGELOG.md  LICENSE        # pipeline-owned release docs — README/CHANGELOG audited here
├── PRD.md  SPEC.md                         # human-owned — audited for links, NEVER edited
└── plan/001_fdc5bc2c748f/
    ├── P1M5T4S1/PRP.md, P1M5T4S1/research/{readme_consistency_check.py, findings*.md}   # dependency
    ├── P1M5T2S1/research/matrix_report.md                                             # version truth
    ├── architecture/spec_gaps.md                                                       # G1–G21
    └── P1M5T4S2/research/link_inventory_and_drift.md                                  # your research notes (exist)
```

### Desired codebase tree

```bash
plan/001_fdc5bc2c748f/P1M5T4S2/research/
├── link_inventory_and_drift.md   # exists — research notes
├── doclink_check.py              # CREATE — ad-hoc stdlib link/anchor/drift checker (research tool, not product code)
├── findings.md                   # CREATE via --report — one row per link/check with resolution
└── spec_drift.md                 # CREATE — "Needed spec changes (human-owned)" table, quotes verified by the checker
README.md / CHANGELOG.md          # only if a link was broken, plus the conditional CHANGELOG version alignment (Task 4)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: PRD.md and SPEC.md are human-owned. `git status --porcelain -- PRD.md SPEC.md` must print nothing when
#           you finish. If a link in them is broken, it goes into spec_drift.md — never into the file.
# CRITICAL: G13 ("broken SPEC.md#cleanup-contract") is NOT reproducible. PRD.md L87 links #reload-and-removal,
#           which exists (SPEC L96). Report "not reproducible", never a phantom break.
# CRITICAL: fenced code contains '#' comment lines (README ×6, SPEC ×2). Collect headings only outside ``` fences,
#           or six fake README headings appear and every "heading set" check lies.
# GOTCHA:   S1 edits README prose in parallel/just before you. Recompute everything from the live file; never
#           re-write README prose (that is S1's job). Only link repair is yours.
# GOTCHA:   CHANGELOG's `## [Unreleased]` / `## [1.0.0] - …` headings are reference USES; their definitions are
#           external URLs. Do not try to resolve them as anchors.
# GOTCHA:   Run python with -B (no __pycache__ under plan/). The checker must stay under plan/…/research/: tests/
#           is the product tree (test_release.py gate).
# GOTCHA:   README L80's "tmux **3.7 and older are unsupported**" becomes "**3.8 and older**" only after S1 lands;
#           if it still says 3.7 when you start, STOP after Task 0 and report that S1 has not landed.
# CRITICAL: no pipeline checks are configured (no .prd/checks.json) — the orchestrator runs nothing declared; the
#           Validation Loop below IS the gate. Offline check: external http(s) links are counted, never fetched
#           (a curl pass is optional and informational only).
```

## Implementation Blueprint

### Data models and structure

None in the product. Inside the checker, plain dicts/tuples: `Link(src_file, line, text, dest, kind)` with
`kind ∈ {anchor, relative, external, definition}`; `slugs: dict[file -> set[str]]`; `results: list[(status, check, detail)]`.

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: BASELINE (no edits)
  - RUN: git status --porcelain PRD.md SPEC.md          # expect empty
  - RUN: grep -nE '3\.8 and older are unsupported|After release|Target tmux 3\.8\+' README.md
  - EXPECT: README contains "3.8 and older are unsupported" and neither "After release" nor "Target tmux 3.8+"
            → S1 has landed. Otherwise STOP: report "P1.M5.T4.S1 has not landed", write nothing else.
  - RUN: python3 -B plan/001_fdc5bc2c748f/P1M5T4S1/research/readme_consistency_check.py   # expect README_CONSISTENCY_OK
  - RECORD: the link inventory of the live README (your notes' §1 is the pre-S1 baseline).

Task 1: CREATE plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py — parser + slugger + self-test
  - IMPLEMENT: strip_fences(text) (toggle on lines starting with ``` or ~~~), headings(text) → [(level, text, line)]
    outside fences (ATX only; also detect setext underlines and FAIL if any exist, so the assumption is checked),
    slug(text) per the algorithm below with a per-file duplicate counter.
  - IMPLEMENT: links(text) → inline `[text](dest)` (dest up to the first `)`; ignore `![…]`? no — treat images the
    same, none exist), reference definitions `^\s{0,3}\[label\]:\s*dest`, reference uses `[text][label]` and
    shortcut `[label]` where label ∈ definitions. Skip everything inside fences.
  - IMPLEMENT: --selftest: (a) the seven slug vectors; (b) build a temp dir with README.md containing
    `[a](#nope)`, `[b](missing.md)`, `[c](SPEC.md#gone)`, a ``` fence with a `# fake` line, and `SPEC.md` with
    `## Real`; run the core on it; EXPECT exactly three FAILs (anchor, file, anchor-in-file) and NO slug for `fake`;
    (c) a clean fixture exits 0. Print DOCLINK_SELFTEST_OK / DOCLINK_SELFTEST_FAIL.
  - FOLLOW pattern: readme_consistency_check.py (ROOT from __file__, read(), results list, --report writer)
  - NAMING: lowercase snake_case functions; file name doclink_check.py
  - PLACEMENT: plan/001_fdc5bc2c748f/P1M5T4S2/research/ — never tests/

Task 2: EXTEND doclink_check.py — the repository checks (each prints one line; FAIL where stated)
  - links:        for README.md, CHANGELOG.md, PRD.md, SPEC.md: anchors must be in own-file slugs (FAIL);
                  relative paths must exist as files (FAIL); path#anchor must hit a heading of that file (FAIL);
                  http(s) → INFO with count only. Links in PRD/SPEC → WARN instead of FAIL (human-owned).
  - readme→spec:  every README link whose dest starts with PRD.md or SPEC.md and carries an anchor resolves (FAIL).
  - refs:         every reference use in CHANGELOG has a definition (FAIL); unused definition → WARN.
  - prose-xref:   CHANGELOG "(README, <Section>)" names an existing README heading (WARN).
  - headings:     README H2 set == {Installation, Supported tmux / OS, Public interface, Declaration rules,
                  A different leader, Optional feedback with Tubular, Troubleshooting, Limitations, Reload and
                  upgrade, Removal and uninstall, Development, License, See also} (FAIL if any differs — this is
                  what catches a leaked fence comment); SPEC and PRD H2 sets as in the notes' §1 (FAIL).
  - xdoc-version: README and CHANGELOG both contain "3.8a"; neither contains "3.7 and older are unsupported"
                  (FAIL); both contain "3.8 and older are unsupported" (FAIL → do Task 4); both contain "263 tests"
                  (FAIL); CHANGELOG's rejected version tokens == fail rows of matrix_report.md (FAIL).
  - drift-quotes: parse spec_drift.md table rows `| Dn | FILE:LINE | \`quote\` | …`; each quote (backticks
                  stripped, `**` kept) must occur on that line of that file (FAIL); each `test_*` name cited in the
                  evidence cell must exist as `def test_…` in tests/ (FAIL).
  - scope:        `git status --porcelain -- PRD.md SPEC.md` empty (FAIL); porcelain lines outside plan/ ⊆
                  { M README.md, M CHANGELOG.md } (FAIL); no __pycache__ under plan/ (WARN).
  - OUTPUT: one line `ok|FAIL|WARN|INFO  <check>  <detail>` per item; last line
            `DOCLINK_OK (N links: a anchor, b relative, c external, d definitions)` exit 0 iff no FAIL,
            else `DOCLINK_FAIL (n FAIL)` exit 1. `--report PATH.md` writes a markdown table of every line.

Task 3: RUN the checker; repair links only if something is red
  - RUN: python3 -B plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py --report plan/001_fdc5bc2c748f/P1M5T4S2/research/findings.md
  - EXPECT: DOCLINK_OK on the first run (research found every link resolving). If a FAIL names a README/CHANGELOG
    link: fix THAT link (retarget the anchor or path) and nothing else; never touch the four pinned recipe lines,
    the PRD tmux blocks, "## Installation", "tmux 3.8", "Choose **one** file-loading method, not both".
  - IF a FAIL names a PRD/SPEC link: do NOT edit; add it to spec_drift.md as a new row.

Task 4: CONDITIONAL — align CHANGELOG's version story with the README (only if xdoc-version is red)
  - EDIT CHANGELOG.md L27–28: "…were tested and rejected, and tmux 3.7 and older are unsupported because the
    `send-keys -K` dispatch…" → "…were tested and rejected; tmux 3.8 and older are unsupported because the
    `send-keys -K` dispatch…"
  - EDIT CHANGELOG.md L36: "tmux 3.7 and older are unsupported even if `list-keys` still shows the bindings, and the
    entry point refuses them." → "tmux 3.8 and older are unsupported even if `list-keys` still shows the bindings;
    the entry point refuses versions below 3.8."
  - EDIT CHANGELOG.md L50: "Leader behavior is measured on tmux 3.8a only, and tmux 3.7 and older are unsupported."
    → "…and tmux 3.8 and older are unsupported."
  - KEEP: L34 "Minimum supported tmux set to 3.8" (that is the floor — true), every count, date, link and the
    Keep a Changelog header. If S1's final README uses different wording, mirror the README's exact phrase.

Task 5: CREATE plan/001_fdc5bc2c748f/P1M5T4S2/research/spec_drift.md — the human-owned change list
  - TABLE columns: # | File:line | Verbatim today | What shipped / tests show | Suggested change (for the human) | Evidence
  - SEED with D1–D14 from link_inventory_and_drift.md §3, after grepping each quote in the live PRD.md/SPEC.md
    (line numbers may differ from the notes — use the live ones) and confirming each cited test name exists.
  - ALWAYS include, with the outcome of your live check:
      D1 PRD L3 status line; D2 SPEC L3 banner; D3 SPEC L31 "Proposed file"; D5 PRD §2 "Target tmux 3.8+";
      D6 SPEC step 2 "Target tmux 3.8+ initially" + the observation that MIN_SUPPORTED='3.8' admits 3.8 which the
      suite rejects (product decision); D7 PRD §2 "After release…"; D8 the M-Up Try-it sentence; D9 readiness on
      file failure; D10 empty fourth argument; D11 read-only clients row; D12 default-shell parsing; D13
      paste/Unicode control comparison; D14 license = MIT.
  - D4 (G13): row present with outcome "not reproducible — PRD L87 → #reload-and-removal resolves; no change needed".
  - DO NOT include the `show-options -g` contract phrase as PRD/SPEC drift (it is not in those files) — one
    informational line at the bottom of the file is fine.
  - NOTE under the table: PRD §6.3 ("Remove design-stage banners only with runnable code and passing isolated
    tests") is the condition the human set; state that the condition is met on tmux 3.8a (263 tests, 0 skipped).

Task 6: VALIDATE (Validation Loop) — re-run the checker after every edit; findings.md must be the final run's.

Task 7: REPORT (result message):
  - the checker's last line and the path of findings.md;
  - the unit-test verdict lines (packaging, release; full suite if run);
  - `git status --porcelain` verbatim;
  - the "Needed spec changes (human-owned)" list (paste the table);
  - the G13 correction and the note that external URLs were counted, not fetched.
```

### Implementation Patterns & Key Details

```python
# PATTERN: GitHub slug (github-slugler). CRITICAL: em dash, '/', '.', '[' ']' vanish; two spaces stay two spaces.
import re
def slug(text):
    s = text.strip().lower()
    s = re.sub(r'[^\w\s-]', '', s)        # \w is Unicode-aware: letters, digits, '_'
    s = re.sub(r'\s', '-', s)
    return s
# vectors (self-test): 'Supported tmux / OS'→'supported-tmux--os'; 'Product boundary — mandatory'→'product-boundary--mandatory';
# '1. The problem'→'1-the-problem'; 'Reload and removal'→'reload-and-removal';
# 'Standalone implementation checklist'→'standalone-implementation-checklist'; '[1.0.0] - 2026-12-18'→'1000---2026-12-18';
# duplicate Nth heading → f'{slug}-{n}' (n = 1, 2, …)

# PATTERN: fenced code is invisible. Toggle on lines matching ^\s*(```|~~~); drop lines while inside.
def strip_fences(text):
    out, fence = [], None
    for line in text.splitlines():
        m = re.match(r'^\s*(`{3,}|~{3,})', line)
        if m and fence is None: fence = m.group(1)[0]; out.append(''); continue
        if m and fence and m.group(1)[0] == fence: fence = None; out.append(''); continue
        out.append('' if fence else line)
    return '\n'.join(out)
# headings: re.finditer(r'^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$', stripped, re.M)  — keep the line number for messages.
# setext guard: re.search(r'^ {0,3}(=+|-+)\s*$', stripped, re.M) → FAIL 'setext heading present; extend headings()'.

# PATTERN: links in stripped text
INLINE = re.compile(r'!?\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')   # dest up to first ')' or space; L80/L165 nested parens OK
DEFINITION = re.compile(r'^ {0,3}\[([^\]]+)\]:\s*(\S+)', re.M)          # CHANGELOG L52–53
REF_USE = re.compile(r'\[([^\]]+)\]\[([^\]]+)\]')                       # [text][label]
# kind: dest.startswith('#') → anchor; re.match(r'[a-z]+:', dest) → external; else relative (split on '#').
# resolve relative against the repo root (all docs live there); anchor must be in slug set of the target file.

# PATTERN: xdoc-version reads README/CHANGELOG with '**' stripped and whitespace squashed, then compares tokens
# with P1M5T2S1/research/matrix_report.md fail rows (3.6a, 3.6b, 3.7c, 3.8) and the pass row (3.8a, 263 tests).
# PATTERN: drift-quotes parses rows of spec_drift.md: split('|'), cells[1] = 'PRD.md:3', cells[2] = quote in backticks;
# open the file, read that line, assert quote in line. Evidence cell: re.findall(r'\btest_[a-z0-9_]+', cell) → grep 'def NAME' in tests/.
```

```text
# Expected steady state (exit 0):
#   ok   selftest        7 slug vectors; broken fixture produced 3 FAIL; clean fixture 0 FAIL
#   ok   headings        README 13 H2 (+1 H1); SPEC 9 H2; PRD 7 H2; no fence-comment slugs
#   ok   links           README: 15 anchor + 7 relative (+1 after S1); CHANGELOG: 1 relative; PRD/SPEC: all resolve
#   info links           10 external URLs counted, not fetched (offline check)
#   ok   readme→spec     SPEC.md#standalone-implementation-checklist → SPEC.md L7
#   ok   refs            2 uses / 2 definitions
#   ok   xdoc-version    3.8a verified; 3.8 and older unsupported; 263 tests; rejected == matrix fail rows
#   ok   drift-quotes    N quotes verified in PRD.md/SPEC.md; M test names found
#   ok   scope           PRD.md SPEC.md clean; outside plan/: M CHANGELOG.md (if Task 4 ran)
#   DOCLINK_OK (N links: …)
```

### Integration Points

```yaml
DOCUMENTS:
  - audits: README.md, CHANGELOG.md (pipeline-owned) and PRD.md, SPEC.md (human-owned, WARN-only)
  - modifies: README.md / CHANGELOG.md for link repair; CHANGELOG.md version wording (Task 4, conditional)
  - consumes: P1M5T4S1 README (contract), P1M5T2S1/research/matrix_report.md, architecture/spec_gaps.md
  - produces: research/doclink_check.py, research/findings.md, research/spec_drift.md
  - next: none in the pipeline — the human applies spec_drift.md by hand
CONFIG: none.  ROUTES: none.  DATABASE: none.
```

## Validation Loop

No pipeline checks are declared (no `.prd/checks.json`), so the orchestrator runs nothing of its own: the gates
below are the item's required gates. Run every level; each can fail.

### Level 1: The checker proves it can fail (run first, ~1 s)

```bash
python3 -B plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py --selftest
# Expected: DOCLINK_SELFTEST_OK, exit 0. The broken-fixture step must report exactly 3 FAILs; if it reports 0,
# the parser is blind — fix the checker, not the fixture.
```

### Level 2: The repository run (after every edit; ~1 s)

```bash
python3 -B plan/001_fdc5bc2c748f/P1M5T4S2/research/doclink_check.py \
  --report plan/001_fdc5bc2c748f/P1M5T4S2/research/findings.md
# Expected: last line DOCLINK_OK (…), exit 0, findings.md rewritten. A FAIL line names file:line and the dest.
```

### Level 3: Docs that tests pin (fast; mandatory if README/CHANGELOG changed)

```bash
python3 -B -m unittest discover -s tests -p 'test_packaging.py' -v   # ReadmeRecipeTests — pinned README text intact
python3 -B -m unittest discover -s tests -p 'test_release.py' -v     # hygiene gate
# Expected: OK for both. Then, ONLY if any file outside plan/ changed (background, ~2.5 min on tmux 3.8a):
python3 -B -m unittest discover -s tests -p 'test_*.py' -v           # Expected: Ran 263 tests / OK, 0 skipped
```

### Level 4: Scope and human-eye checks

```bash
git status --porcelain -- PRD.md SPEC.md bind_repeat.tmux scripts tests LICENSE   # Expected: empty
git status --porcelain | grep -v 'plan/'                                               # Expected: at most M CHANGELOG.md
git diff --stat                                                                         # review every hunk by hand
grep -n 'cleanup-contract' PRD.md SPEC.md plan/001_fdc5bc2c748f/P1M5T4S2/research/spec_drift.md
# Expected: only the D4 row in spec_drift.md, phrased as "not reproducible"
# Optional, informational, needs network — never a gate:
for u in $(grep -ohE 'https?://[^ )]+' README.md CHANGELOG.md | sort -u); do printf '%s ' "$u"; curl -sI -o /dev/null -w '%{http_code}\n' "$u"; done
```

## Final Validation Checklist

### Technical Validation

- [ ] `--selftest` → `DOCLINK_SELFTEST_OK`; broken fixture yields exactly 3 FAILs.
- [ ] Repository run → `DOCLINK_OK`, exit 0; `findings.md` is the final run's output.
- [ ] `test_packaging.py` and `test_release.py` green; full suite `Ran 263 tests` / `OK` if README/CHANGELOG changed.
- [ ] `git status --porcelain -- PRD.md SPEC.md` empty; no file outside `plan/` changed except README/CHANGELOG.

### Feature Validation

- [ ] SC1–SC9 ticked; each has a checker line that would be red if wrong.
- [ ] README links into PRD.md/SPEC.md land on existing headings (named `readme→spec` line).
- [ ] CHANGELOG and README tell the same version story (verified 3.8a; 3.8 and older unsupported; 263 tests).
- [ ] Every quote in `spec_drift.md` exists at the stated line; every cited test exists.

### Code Quality Validation

- [ ] Checker is stdlib-only, under `plan/…/research/`, mirrors `readme_consistency_check.py`'s output style, run with `-B`.
- [ ] No fence-comment heading counted; setext guard present.
- [ ] Pinned README substrings and PRD tmux blocks byte-identical.

### Documentation & Deployment

- [ ] `spec_drift.md` reads as an actionable edit list for the maintainer, with the G13 correction and the PRD §6.3 note.
- [ ] Result message contains the verdict lines, `git status --porcelain`, and the human-owned list.

---

## Anti-Patterns to Avoid

- ❌ Never edit `PRD.md` or `SPEC.md` — not even to fix a link; the fix goes into `spec_drift.md`.
- ❌ Never list `SPEC.md#cleanup-contract` as broken without a live FAIL from the checker — it is not broken.
- ❌ Do not count `#` comment lines inside code fences as headings or the bare `git clone` URL inside a fence as a link.
- ❌ Do not put the checker in `tests/` or anywhere outside `plan/…/P1M5T4S2/research/`; do not add product code.
- ❌ Do not re-sweep README prose (S1's job) or rewrite CHANGELOG beyond the three version sentences.
- ❌ Do not fetch external URLs as part of the gate (offline requirement); do not claim they were verified if you only counted them.
- ❌ Do not change `MIN_SUPPORTED`, the matrix report, dates, counts or the Keep a Changelog header.
- ❌ Do not ship a checker that cannot fail: if `--selftest`'s broken fixture passes, the gate is vacuous.
