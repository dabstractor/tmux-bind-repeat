# Research notes — P1.M5.T4.S2 cross-link check and human-owned spec drift

Baseline: commit `2678bfe` (README as left by P1.M5.T3.S1/S2 — P1.M5.T4.S1 was still *Implementing* when
this was written). `git status --porcelain PRD.md SPEC.md` → empty. Re-run the inventory with the checker once
P1.M5.T4.S1 lands; line numbers will shift.

## 1. Link inventory (pre-S1 README, current CHANGELOG)

### README.md — 26 inline links

| Line | Destination | Kind | Resolves to |
| --- | --- | --- | --- |
| 36 | `https://github.com/dabstractor/tmux-bind-repeat` | bare URL **inside a ```sh fence** | not a link — must be ignored |
| 80 | `https://github.com/tmux/tmux/issues/3476` | external | — |
| 82, 148, 171, 217 | `#supported-tmux--os` | anchor | `## Supported tmux / OS` (L70) ✓ |
| 88, 168 | `#declaration-rules` | anchor | `## Declaration rules` (L100) ✓ |
| 92, 144, 153, 154, 159, 175, 177 | `#removal-and-uninstall` | anchor | `## Removal and uninstall` (L179) ✓ |
| 121 | `#limitations` | anchor | `## Limitations` (L157) ✓ |
| 127 | `https://github.com/dabstractor/tubular-tmux` | external | — |
| 165 | `https://github.com/dabstractor/tmux-soft-close` | external (link sits inside a prose parenthesis) | — |
| 170 | `#a-different-leader` | anchor | `## A different leader` (L112) ✓ |
| 221, 229 | `LICENSE` | relative file | exists ✓ |
| 222, 228 | `CHANGELOG.md` | relative file | exists ✓ |
| 226 | `PRD.md` | relative file | exists ✓ |
| 227 | `SPEC.md` | relative file | exists ✓ |
| 227 | `SPEC.md#standalone-implementation-checklist` | relative file + anchor | SPEC L7 `## Standalone implementation checklist` ✓ |

README ATX headings (outside fences): L1 `# tmux-bind-repeat`, L19, L70, L84, L100, L112, L125, L136, L157,
L173, L179, L209, L219 `## License`, L224 `## See also`. S1 adds one more `#supported-tmux--os` link in the
Installation lead (its Task 2) and may retitle nothing — the checker recomputes.

**Gotcha:** README L10, L28, L47, L53, L57 and L186 are `#`-comment lines *inside* ```tmux fences. SPEC L101
and L104 likewise. A `^#{1,6} ` regex over the raw file invents six fake README headings and two fake SPEC
headings. Strip fenced blocks first.

### CHANGELOG.md — 5 inline links + 2 reference definitions

| Line | Destination | Kind | Resolves to |
| --- | --- | --- | --- |
| 5 | `https://keepachangelog.com/en/1.1.0/` | external | — |
| 6 | `https://semver.org/spec/v2.0.0.html` | external | — |
| 29, 35 | `https://github.com/tmux/tmux/issues/3476` | external | — |
| 30 | `LICENSE` | relative file | exists ✓ |
| 52 | `[Unreleased]: https://github.com/dabstractor/tmux-bind-repeat/compare/v1.0.0...HEAD` | reference definition (external) | used by L8 `## [Unreleased]` |
| 53 | `[1.0.0]: https://github.com/dabstractor/tmux-bind-repeat/releases/tag/v1.0.0` | reference definition (external) | used by L10 `## [1.0.0] - 2026-12-18` |

Prose cross-reference (not a link): L43 "(README, Removal and uninstall)" → README `## Removal and uninstall` ✓.

### PRD.md / SPEC.md (human-owned — audit only, never edit)

| File:line | Destination | Resolves |
| --- | --- | --- |
| PRD L3 | `SPEC.md`, `README.md` | ✓ |
| PRD L87 | `SPEC.md#reload-and-removal` | SPEC L96 `## Reload and removal` ✓ |
| PRD L91 | tubular-tmux | external |
| SPEC L3 | `PRD.md`, `PRD.md#product-boundary--mandatory` | PRD L5 `## Product boundary — mandatory` → slug `product-boundary--mandatory` ✓ |
| SPEC L5 | `#public-interface`, `#registration-and-parse-order`, `#the-two-bindings`, `#input-and-lifetime-model`, `#reload-and-removal`, `#test-and-release-plan` | SPEC L40/54/69/83/96/115 ✓ |

## 2. G13 correction (the work-item contract is stale on this point)

`architecture/spec_gaps.md` G13 and the tasks.json context_scope say "PRD links `SPEC.md#cleanup-contract`".
Evidence against:

- `grep -n cleanup-contract PRD.md SPEC.md` → nothing.
- `git log --all -S'cleanup-contract' -- PRD.md SPEC.md` → nothing (the string never existed in any revision).
- `plan/001_fdc5bc2c748f/prd_snapshot.md` L87 and `PRD.md` L87 both read `[cleanup contract](SPEC.md#reload-and-removal)`
  — the *link text* is "cleanup contract"; the anchor was always correct.

Resolution for the PRP: the checker must verify the anchor live and the drift report must say
"G13 not reproducible — PRD L87 already resolves; no human change needed", never list a break that does not exist.

## 3. Human-owned drift — seed list (verify each live before reporting)

| # | File:line | Verbatim today | What shipped / what the tests show | Evidence |
| --- | --- | --- | --- | --- |
| D1 | PRD L3 | `**Status:** proposed public interface; implementation not shipped.` | v1.0.0 artifacts are in the tree; 263 tests pass on 3.8a | CHANGELOG `## [1.0.0]`; `P1M5T2S1/research/matrix_report.md` |
| D2 | SPEC L3 | `**Design, not current implementation.**` | same | same; PRD §6.3 authorises removing banners "with runnable code and passing isolated tests" |
| D3 | SPEC L31 | `\| Proposed file \| Responsibility \|` | every listed file exists (`bind_repeat.tmux`, `scripts/bind-repeat.sh`, `tests/`, README/PRD/SPEC/CHANGELOG/LICENSE) | `find` tree |
| D4 | PRD L87 (G13) | `[cleanup contract](SPEC.md#reload-and-removal)` | **resolves** — not drift | see §2 |
| D5 | PRD §2 L26 | `Target tmux 3.8+ on Unix with /bin/sh; support for earlier releases must be demonstrated, not inferred.` | 3.8 itself FAILED the suite (56 failures, 7 errors); only 3.8a passed; README (post-S1) says "3.8 and older are unsupported" | matrix report; S1 PRP F2 |
| D6 | SPEC L56 (step 2) | `Target tmux 3.8+ initially.` | same; `MIN_SUPPORTED='3.8'` still admits 3.8, which the suite rejects — product decision for humans | `bind_repeat.tmux` L47; matrix |
| D7 | PRD §2 L31 | `After release, install with the user's normal TPM install chord…` | pre-release wording; README made it time-neutral | S1 PRP F1 |
| D8 | PRD §2 (Try-it) | `Press prefix + M-Up to start layout selection directly.` | no real-client test exercises `previous-layout`/M-Up; README marks it "expected, untested on tmux 3.8a" | S1 PRP F3; `tests/test_input.py` |
| D9 | SPEC L44 (`@bind-repeat-ready`) | `1 only when this installation's alias is usable. Clear owned readiness on init failure.` | readiness = alias usability only; a failing optional file never clears it (G1) | `tests/test_registration.py` (P1.M3.T3.S3) |
| D10 | SPEC L42 (row 1) | `Callers must supply exactly three arguments.` | an explicit **empty** fourth argument is indistinguishable from omission; nonempty fourth → usage error (G2) — SPEC step 4 already discloses the limit | `tests/test_adapter.py`, `tests/test_key.py` |
| D11 | SPEC L96–106 (Input table) | no row for read-only clients | `attach -r` clients: `send-keys -K` errors after `switch-client -T`; recovers on next key (G19); README lists it as a limitation | `test_read_only_client_shows_the_error_and_recovers_on_the_next_key` |
| D12 | SPEC L58 (step 4) | `run-shell -E "sh HELPER_PATH …"` | outer string is parsed by the session `default-shell`, not always `/bin/sh` (G18); proven under zsh; injection safety rests on `#{q:}` | `tests/test_registration.py`/dispatcher tests |
| D13 | SPEC L118 table | paste/Unicode "version-dependent" | tests compare against the hand-written control in the same server rather than absolute values (G15) | `tests/test_input.py`, `tests/test_control.py` |
| D14 | PRD §6.3 L110 | `…project license.` (unnamed) | MIT chosen (G14), recorded in CHANGELOG | `LICENSE`, CHANGELOG L30 |
| — | contract phrase (not PRD/SPEC) | "`show-options -g` shows `@bind-repeat-ready`…" | false — they are server options (`-s`/`-sv`); README is right (S1 PRP F6). Informational only. | probe in S1 PRP |

Not drift (checked, consistent): G5 schematic, G9 `@_bind_repeat_*`, G10 glob rejection (SPEC allows "escape or
reject"), G16 reserved tables, G11/G12 recursion guard + message line, SPEC checklist item 3 fail-not-skip,
step 1 spaces path, step 3 no `[100]`, step 2 no float sort.

## 4. CHANGELOG consistency with the post-S1 README

CHANGELOG L27–28, L36, L50 say "tmux 3.7 and older are unsupported" while its own L27 says "tmux 3.8, 3.7c,
3.6b and 3.6a were tested and rejected" and S1 makes README say "tmux 3.8 and older are unsupported". Nobody
owns CHANGELOG prose after P1.M5.T3.S2 (S1 is README-only). The PRP makes the alignment a bounded, conditional
edit (wording only; counts, dates, links untouched) gated on S1 having landed.

## 5. GitHub slug vectors for the checker's self-test

| Heading | Expected slug |
| --- | --- |
| `## Supported tmux / OS` | `supported-tmux--os` |
| `## Product boundary — mandatory` | `product-boundary--mandatory` |
| `## 1. The problem` | `1-the-problem` |
| `## Reload and removal` | `reload-and-removal` |
| `## Standalone implementation checklist` | `standalone-implementation-checklist` |
| `## [1.0.0] - 2026-12-18` | `100---2026-12-18` (PRP vector said `1000---2026-12-18` — typo: `[`, `]`, `.` are deleted, leaving digits 1·0·0; the algorithm regex in the PRP confirms `100`) |
| second occurrence of any heading | `<slug>-1` |

Algorithm (github-slugger): lowercase → delete every char that is not `\w`, space or `-` (em dash, `·`, `/`, `.`,
`[`/`]` vanish; two spaces stay two spaces) → each whitespace run becomes one `-` → duplicate Nth gets `-N`.
