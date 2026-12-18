---
name: "P1.M5.T3.S2 — CHANGELOG.md and LICENSE"
description: |
  Creates the two missing release documents (SPEC.md line 36 lists them) and links them from README.md.
  Documentation only: CHANGELOG.md in Keep a Changelog 1.1.0 form with one `## [1.0.0] - <date>` entry (Added /
  Changed / Known limitations covering the alias, the entry point, the file option, the readiness option, both
  loading recipes, the supported matrix and the limitations); LICENSE = MIT, holder `dabstractor`, current year
  (the G14 default — a human decision to flag in the result); a short `## License` section in README placed
  directly before `## See also`, plus See-also links if absent. No product file, test or option changes.
---

## Goal

**Feature Goal**: A fresh clone carries the two release documents PRD §6.3 requires ("changelog and project
license") and README links to both, with every product name in the changelog verbatim-true to the scripts.

**Deliverable**: `CHANGELOG.md` and `LICENSE` (new, repository root) + a `## License` section and two links in
`README.md`. Only these three files change outside `plan/`.

**Success Definition**:
- `ls LICENSE CHANGELOG.md` succeeds; `grep -c 'MIT License' LICENSE` = 1;
  `grep -E '^## \[1\.0\.0\] - [0-9]{4}-[0-9]{2}-[0-9]{2}$' CHANGELOG.md` = 1 line.
- `grep -n '^## License' README.md` finds one heading immediately before `## See also` (the existing section,
  or the one this item creates when S1 has not landed), and both `](LICENSE)` and `](CHANGELOG.md)` resolve.
- `cd tests && python3 -B -m unittest test_packaging test_release` → OK (README recipes still pinned).
- The Level‑2 Python check prints `RELEASE_DOCS_OK`; the only `git status --porcelain` entries attributable to
  this item are ` M README.md`, `?? CHANGELOG.md`, `?? LICENSE`. Pre-existing ` M tests/brharness.py`,
  ` M tests/test_isolation.py`, `?? tests/run_matrix.py` belong to P1.M5.T2.S1 (in flight) and are left untouched —
  compare `git status --porcelain` before and after, not against an absolute list.

## User Persona

**Target User**: a plugin reviewer or downstream packager deciding whether tmux-bind-repeat may be redistributed
(reads LICENSE, then CHANGELOG to know what 1.0.0 is and which tmux it supports); secondarily the next work items
P1.M5.T4.S1 (README consistency sweep) and P1.M5.T4.S2 (cross-link check).

**Use Case**: open README → "License" → LICENSE; open CHANGELOG → the 1.0.0 entry lists the public interface,
both install recipes, the verified matrix and the limits — nothing not in the product.

**Pain Points Addressed**: a repository with no license is "all rights reserved" by default and cannot be
packaged; nothing states what 1.0.0 contains or that 3.7 and older are unsupported.

## Why

- PRD §6.3 ("… changelog and project license") is the last unmet delivery item; SPEC.md line 36 names the files.
- spec_gaps.md G14: license unnamed → "human decision; default MIT unless the maintainer names another; recorded
  in CHANGELOG". No document in the repository names one, so MIT is used and flagged.
- P1.M5.T3.S1 (README rewrite, in flight) links these files only if they exist and delegates the See-also links
  to this item; P1.M5.T4.S2 will cross-link them.

## What

1. `LICENSE`: the canonical MIT text, first line `MIT License`, third line `Copyright (c) <current year> dabstractor`.
2. `CHANGELOG.md`: `# Changelog` + the Keep a Changelog 1.1.0 / SemVer preamble, an empty `## [Unreleased]`,
   `## [1.0.0] - <implementation date, YYYY-MM-DD>` with `### Added`, `### Changed`, `### Known limitations`,
   then the `[Unreleased]` / `[1.0.0]` link references for `dabstractor/tmux-bind-repeat`.
3. `README.md`: new `## License` section (two sentences, links to `LICENSE` and `CHANGELOG.md`) immediately before
   `## See also`; `## See also` links both files if it does not already.

### Success Criteria

- [ ] LICENSE is byte-for-byte the MIT text below with the current year and `dabstractor`
- [ ] CHANGELOG has exactly one version heading `[1.0.0]` with an ISO date; `### Added` names `bind-repeat`,
      `bind_repeat.tmux`, `@bind-repeat-file`, `@bind-repeat-ready`, the TPM recipe and the run-shell +
      `source-file` recipe, and the supported matrix as README states it; `### Known limitations` lists ≥5 items
      that all appear in README `## Limitations` — or, when README has no such section, in the Task 4 `## Limitations`
      list of `plan/001_fdc5bc2c748f/P1M5T3S1/PRP.md` plus PRD §4; the license is recorded under Added
- [ ] No changelog bullet names a file, option or message that does not exist (checked by grep)
- [ ] README: `## License` present once, before `## See also`; both relative links resolve; S1's heading order
      remains a subsequence; `ReadmeRecipeTests` unchanged and green
- [ ] Only README.md modified and the two new files added outside `plan/`

## All Needed Context

### Context Completeness Check

Passes: the complete texts to write are inline (LICENSE verbatim; CHANGELOG as a filled skeleton), the README
insertion point and fallback are fixed, and the check script is executable as-is. No codebase convention beyond
Markdown is needed.

### Documentation & References

```yaml
- file: README.md  (rewritten by P1.M5.T3.S1 — CONTRACT; read it at implementation time)
  why: the INPUT. Insert `## License` directly before `## See also`; add the two links to `## See also` if absent.
  pattern: S1's order is … ## Reload and upgrade, ## Removal and uninstall, ## Development, ## See also
  gotcha: if `grep -q '^## See also' README.md` fails, S1 has not run (today: only ## Installation, ## Public
          interface, ## Troubleshooting). Then APPEND both a `## License` section AND a new `## See also` section
          holding the two links at the end of README, and say so in the result (S1's rewrite must carry both;
          T4.S2 cross-links them). The same README state decides the limitations source (next reference).

- file: SPEC.md  (READ-ONLY) line 36
  why: names `README.md`, `PRD.md`, `SPEC.md`, `CHANGELOG.md`, `LICENSE` as the release documentation set
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md  row G14
  why: the license default and "recorded in CHANGELOG"
- file: plan/001_fdc5bc2c748f/P1M5T3S1/PRP.md  sections "What" and "Limitations" bullets (Task 4)
  why: the limitation list and matrix rules the changelog must agree with; S1 links these files only if present.
       FALLBACK SOURCE: when README has no `## Limitations` (it has none today), take the bullets from this
       PRP's Task 4 `## Limitations` item (native binding lifetime / deleting a declaration is not an unbind;
       moving a key leaves the old group entry; no root/`Any`/paste interception, no mode manager; read-only
       clients lose one key after a group entry (G19); explicitly empty fourth argument (G2); `run-shell -b`
       unsupported; leader behaviour measured on 3.8a only; tmux ≤3.7 unsupported) and PRD §4
  gotcha: record in the result which limitations source was used (README, or S1's PRP Task 4 + PRD §4)
- file: tests/test_packaging.py  lines 286–300 ReadmeRecipeTests  (do not edit)
  why: pins README's recipe lines; must stay green after the edit
- file: tests/test_release.py  ReleaseHygieneTests  (do not edit)
  why: only `*.tmux` root files are counted — LICENSE/CHANGELOG at root break nothing
- file: bind_repeat.tmux line 47 `MIN_SUPPORTED='3.8'`; scripts/bind-repeat.sh
  why: source of the names quoted in the changelog; verify each with `grep -F` before writing it
- file: plan/001_fdc5bc2c748f/P1M5T3S2/research/notes.md
  why: measured facts (date, handle, no tags, local tmux 3.8a/Arch, no matrix_report.md yet)

- url: https://keepachangelog.com/en/1.1.0/
  why: format — preamble wording, `## [Unreleased]`, `## [1.0.0] - YYYY-MM-DD`, Added/Changed subsections,
       link references at the bottom
  critical: dates are ISO 8601; newest version first; do not invent other versions
- url: https://opensource.org/license/mit
  why: the exact MIT text (reproduced below — copy, do not retype)
  critical: keep "AS IS" and the warranty disclaimer verbatim
- url: https://github.com/tmux/tmux/issues/3476
  why: the cited reason the floor is 3.8 (same link README's matrix section uses)
- url: https://github.com/dabstractor/tmux-bind-repeat
  why: base for the release/compare links (matches the README clone URL; no tag exists yet)
```

### Current Codebase tree (repository root)

```bash
├── bind_repeat.tmux  scripts/bind-repeat.sh   # product — READ-ONLY
├── tests/            # test_packaging.py (ReadmeRecipeTests 286–300), test_release.py — READ-ONLY
├── PRD.md  SPEC.md   # human-owned — READ-ONLY
├── README.md         # S1's release README (or design-stage if S1 still running) — EDIT only
├── .gitignore        # ignores nothing matching LICENSE / CHANGELOG.md
└── plan/001_fdc5bc2c748f/P1M5T3S2/research/notes.md
```

### Desired Codebase tree

```bash
├── LICENSE           # NEW — MIT, "Copyright (c) <year> dabstractor"
├── CHANGELOG.md      # NEW — Keep a Changelog 1.1.0, one entry [1.0.0] - <date>
└── README.md         # EDIT — ## License (before ## See also) + two See-also links
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: LICENSE holder. Contract says `dabstractor`; git author is "Dustin Schultz". Write the handle,
# flag the choice (and MIT itself, G14) as a human decision in the result.
# CRITICAL: year/date are computed at implementation time (`date +%Y`, `date +%F`), not hardcoded here.
# CRITICAL: the supported matrix is EVIDENCE. Source = README `## Supported tmux / OS` at implementation time.
# If absent (S1 not done, no matrix_report.md), write ONLY: tmux 3.8a on Arch Linux (x86_64), per
# `python3 -B tests/run_matrix.py --dry-run` — never 3.8/3.7c/3.6x from memory.
# GOTCHA: no git tag exists; the `[1.0.0]` release link and `compare/v1.0.0...HEAD` resolve only after the
# maintainer tags v1.0.0 — say so in the result, do not tag.
# GOTCHA: README edit must keep S1's heading order (## License goes right before ## See also) and every
# relative link resolvable — S1's Level-2 check asserts both. With no ## See also, create it: ## License and
# ## See also become the last two headings, so S1's order check stays a valid subsequence.
# GOTCHA: the working tree already carries P1.M5.T2.S1's in-flight entries (` M tests/brharness.py`,
# ` M tests/test_isolation.py`, `?? tests/run_matrix.py`). Never revert, stage or "clean" them; diff git status
# before/after instead of expecting a fixed list.
# GOTCHA: `tests/test_release.py` runs the whole suite on a fresh clone (minutes). Not needed for a docs change;
# run only test_packaging + test_release.ReleaseHygieneTests while iterating.
```

## Implementation Blueprint

### Data models and structure

**LICENSE (complete file; replace YEAR with `date +%Y`):**

```text
MIT License

Copyright (c) YEAR dabstractor

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

**CHANGELOG.md skeleton (fill every bracket from the sources named):**

```markdown
# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - DATE

### Added
- `bind-repeat KEY TABLE 'COMMAND'` — a server command alias installed by the plugin; each declaration installs
  two native bindings (prefix entry + repeatable member in TABLE). (`scripts/bind-repeat.sh`)
- `bind_repeat.tmux` — the TPM entry point; also loadable without TPM. Registers one alias per server, records
  ownership in `@_bind_repeat_alias` / `@_bind_repeat_slot`, optionally sources one declarations file.
- `@bind-repeat-file` — global session option naming the declarations file to source after registration
  (absolute path, no glob characters; unset = alias only).
- `@bind-repeat-ready` — server option, `1` once the alias is registered and confirmed; signals registration,
  not that every line of the file succeeded.
- Installation with TPM (`set -g @plugin 'dabstractor/tmux-bind-repeat'` before the TPM runner) and without TPM
  (`run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'` followed by `source-file` of the
  declarations) — see README.
- Supported matrix: MATRIX_SUMMARY (README "Supported tmux / OS").
- Project license: MIT (see LICENSE).

### Changed
- README rewritten as the release README: recipes, public interface, declaration rules, troubleshooting,
  limitations, upgrade and uninstall; design-stage banners removed with the isolated test suite passing.
- Minimum supported tmux set to 3.8 from the matrix evidence (`send-keys -K` dispatch,
  https://github.com/tmux/tmux/issues/3476); 3.7 and older are unsupported.

### Known limitations
- LIMITATIONS (≥5 bullets, shortened): source = README `## Limitations` if that section exists; otherwise
  S1's PRP Task 4 `## Limitations` list + PRD §4 — e.g. deleting a declaration is not an unbind; moving a key
  leaves the old group entry; no root/`Any`/paste interception and no mode manager; read-only clients lose one
  key after a group entry; an explicitly empty fourth argument cannot be told from an absent one; tmux 3.7 and
  older unsupported

[Unreleased]: https://github.com/dabstractor/tmux-bind-repeat/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/dabstractor/tmux-bind-repeat/releases/tag/v1.0.0
```

**README insert (edit tool, before `## See also`):**

```markdown
## License

Released under the [MIT License](LICENSE); copyright © YEAR dabstractor. Notable changes are recorded in
[CHANGELOG.md](CHANGELOG.md).
```

and in `## See also`, add `- [CHANGELOG.md](CHANGELOG.md)` and `- [LICENSE](LICENSE)` if those links are absent.

**Fallback when `## See also` does not exist (S1 has not landed)** — append BOTH sections at the end of README
(same `## License` text, then):

```markdown
## See also

- [PRD.md](PRD.md) — product requirements
- [SPEC.md](SPEC.md) — technical specification
- [CHANGELOG.md](CHANGELOG.md) — notable changes
- [LICENSE](LICENSE) — MIT
```

so that `## License` is immediately before `## See also`, both links are present twice (License + See also), and
S1's heading order remains a subsequence. State in the result that both sections were created.

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: READ and decide (no writes)
  - RUN: date +%F ; date +%Y ; grep -n '^## ' README.md ; grep -c 'See also\|CHANGELOG\|LICENSE' README.md
  - RUN: sed -n '/^## Supported tmux \/ OS/,/^## Public interface/p' README.md   # MATRIX_SUMMARY source
  - RUN: python3 -B tests/run_matrix.py --dry-run | head -8                      # fallback evidence (3.8a, Arch)
  - GREP: bind-repeat, @bind-repeat-file, @bind-repeat-ready, @_bind_repeat_  in bind_repeat.tmux scripts/bind-repeat.sh
  - RUN: grep -n '^## Limitations' README.md ; sed -n '/^## Limitations/,/^## /p' README.md   # limitations source
  - DECIDE: README state — S1 done (`## See also` present) → insert `## License` before it and add the two links
          there; NOT done → append `## License` + a new `## See also` (blueprint fallback) and report it.
          Limitations source — README `## Limitations` if present, else S1's PRP Task 4 list + PRD §4; report it.
          Matrix source — README `## Supported tmux / OS` if present, else the 3.8a dry-run row.
  - RECORD: `git status --porcelain > /tmp/s2_status_before.txt` (compare after; leave P1.M5.T2.S1's entries alone)

Task 2: WRITE LICENSE  (complete text above, YEAR filled; file mode 644)
Task 3: WRITE CHANGELOG.md  (skeleton above; DATE filled; MATRIX_SUMMARY from README or the 3.8a dry-run;
        LIMITATIONS from README `## Limitations` or, if absent, S1's PRP Task 4 list + PRD §4;
        every backticked name verified by grep -F against the scripts or README)
Task 4: EDIT README.md — S1 done: insert ## License before the existing ## See also and add the two links
          there. S1 not done: APPEND ## License AND a new ## See also (blueprint fallback block) at the end
  - PRESERVE: every other byte of README; ReadmeRecipeTests pinned strings untouched; no other test file touched
Task 5: VERIFY — Level 1–3 below; fix until all pass; record the human decisions in the result
```

### Integration Points

```yaml
PIPELINE:   # no .prd/checks.json → the checks below are the item's gates
TESTS:      # tests/test_packaging.py ReadmeRecipeTests must stay green; no test is added or edited
PARALLEL:   # P1.M5.T3.S1 owns README's other sections — edit only the two spots named above
NEXT:       # P1.M5.T4.S1/S2 sweep README consistency and cross-links (LICENSE/CHANGELOG are in scope there)
GIT:        # do not stage, commit or tag; only README.md (+ plan/) may change, two new root files
PRODUCT:    # bind_repeat.tmux / scripts/bind-repeat.sh byte-identical
```

## Validation Loop

### Level 1: Structure & style

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ls -l LICENSE CHANGELOG.md && head -3 LICENSE && grep -nE '^## |^### ' CHANGELOG.md
grep -n '^## ' README.md | tail -n 3        # … Development, License, See also (S1 done) or … Troubleshooting, License, See also (fallback)
git status --porcelain | grep -v '^.. plan/'  # new vs /tmp/s2_status_before.txt: only " M README.md", "?? CHANGELOG.md", "?? LICENSE"
                                               # pre-existing " M tests/brharness.py", " M tests/test_isolation.py", "?? tests/run_matrix.py"
                                               # belong to P1.M5.T2.S1 — leave them untouched
diff <(sort /tmp/s2_status_before.txt) <(git status --porcelain | sort) | grep '^[<>]' | grep -v plan/   # expected: exactly the three lines above
git diff --stat -- bind_repeat.tmux scripts/ tests/   # expected: empty
```

### Level 2: Content checks

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
python3 -B - <<'EOF'
import re, pathlib, datetime
lic = pathlib.Path("LICENSE").read_text(); ch = pathlib.Path("CHANGELOG.md").read_text()
rd = pathlib.Path("README.md").read_text(); prod = pathlib.Path("bind_repeat.tmux").read_text() + pathlib.Path("scripts/bind-repeat.sh").read_text()
year = str(datetime.date.today().year)
assert lic.startswith("MIT License\n\nCopyright (c) %s dabstractor" % year), lic[:80]
for s in ['"AS IS"', "Permission is hereby granted, free of charge", "WITHOUT WARRANTY OF ANY KIND", " associated documentation files"]:
    assert s in lic, s
assert ch.startswith("# Changelog\n") and "keepachangelog.com/en/1.1.0/" in ch and "semver.org/spec/v2.0.0.html" in ch
assert re.search(r"^## \[Unreleased\]\n\n## \[1\.0\.0\] - \d{4}-\d{2}-\d{2}$", ch, re.M), "version heading / ISO date"
for h in ["### Added", "### Changed", "### Known limitations"]: assert h in ch, h
for name in ["bind-repeat", "bind_repeat.tmux", "@bind-repeat-file", "@bind-repeat-ready", "dabstractor/tmux-bind-repeat"]:
    assert name in ch, name
assert "set -g @plugin 'dabstractor/tmux-bind-repeat'" in ch and "run-shell " in ch and "source-file" in ch
assert "[1.0.0]: https://github.com/dabstractor/tmux-bind-repeat/releases/tag/v1.0.0" in ch and "[Unreleased]:" in ch
# every backticked identifier in CHANGELOG exists in the product or README
for tok in set(re.findall(r"`([^`]+)`", ch)):
    if re.match(r"^[@A-Za-z_][\w@.\-]*$", tok): assert tok in prod or tok in rd, "invented: " + tok
# matrix line of CHANGELOG matches README's supported versions
vers = set(re.findall(r"\| *(3\.\d+[a-z]?) *\|", rd)) or {"3.8a"}
assert any(v in ch for v in vers) and "3.7" in ch, "matrix summary"
# README: License section before See also; links resolve
heads = re.findall(r"^## (.*)$", rd, re.M)
assert "License" in heads and "See also" in heads, "## License and ## See also must both exist (create See also if S1 has not landed)"
assert heads.count("License") == 1 and heads.count("See also") == 1, "duplicate section"
i, j = heads.index("License"), heads.index("See also"); assert i == j - 1, "## License must directly precede ## See also"
for t in re.findall(r"\]\(([^)#]+)", rd):
    if not t.startswith("http"): assert pathlib.Path(t).exists(), t
assert rd.count("](LICENSE)") >= 1 and rd.count("](CHANGELOG.md)") >= 2, "links in License + See also"
assert len(re.findall(r"^## \[Unreleased\]", ch, re.M)) == 1
print("RELEASE_DOCS_OK")
EOF
cd tests && python3 -B -m unittest test_packaging test_release.ReleaseHygieneTests 2>&1 | tail -n 3; cd ..   # OK
```

### Level 3: Evidence consistency (manual)

- Every `### Known limitations` bullet corresponds to a bullet in README `## Limitations` (same fact, same
  option names) — or, when README has no `## Limitations`, to an item of S1's PRP Task 4 `## Limitations` list or
  PRD §4; record in the result which source was used. The matrix sentence names exactly the versions README's
  table lists as pass (or the single 3.8a dry-run row in the fallback).
- No sentence in CHANGELOG or LICENSE references `plan/`, the author's dotfiles, a design stage or a "proposed"
  state (`grep -niE 'design stage|proposed|plan/|dotfiles' CHANGELOG.md LICENSE` → no output).

### Level 4: Reader validation (manual)

A packager reading only LICENSE + CHANGELOG can tell: license (MIT), holder, what 1.0.0 provides, how it is
installed with and without TPM, which tmux is verified, that ≤3.7 is unsupported, and where the limits are.

## Final Validation Checklist

### Technical Validation
- [ ] Level 2 prints `RELEASE_DOCS_OK`; `test_packaging` + `ReleaseHygieneTests` OK
- [ ] `git status` diffed before/after: only ` M README.md`, `?? CHANGELOG.md`, `?? LICENSE` are new; P1.M5.T2.S1's
      in-flight entries untouched; product and tests untouched

### Feature Validation
- [ ] LICENSE = MIT, year current, holder dabstractor; CHANGELOG 1.0.0 entry covers alias, entry point, file
      option, readiness option, both recipes, matrix, limitations; license recorded
- [ ] README `## License` precedes `## See also`; links resolve; S1's heading order intact

### Documentation & Deployment
- [ ] Result flags: MIT default (G14), handle vs legal name, tag `v1.0.0` needed for links, date used,
      README state (S1 landed, or `## License` + `## See also` appended), limitations source used, matrix source used

---

## Anti-Patterns to Avoid

- ❌ Choosing a license other than MIT, or inventing a holder/year, instead of the contract default + result flag
- ❌ Listing a tmux version the README matrix (or the 3.8a dry-run fallback) does not show as supported
- ❌ Naming files, options or messages in CHANGELOG that `grep -F` cannot find in the scripts or README
- ❌ Rewriting README wholesale (S1 owns it) — use the edit tool for the two spots only
- ❌ Tagging, committing, or editing PRD.md / SPEC.md / tests / product files
- ❌ Adding a second version heading, a non-ISO date, or a "Fixed" section for a first release

**Confidence Score**: 9/10 — pure documentation with every text inline; residual risk is the in-flight README
(handled by the explicit fallback) and the human decision on the license holder.
