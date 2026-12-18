# PRP P1.M1.T2.S1 — Anchor the version parse and refuse foreign schemes, with tests and README text (BUG-002)

name: "PRP P1.M1.T2.S1 — BUG-002: anchored tmux -V parse in check_capabilities(); foreign schemes refused by the floor; GateTests/GateLoadTests/TroubleshootingTests; README row + floor paragraph"
description: |
Bug fix, test-first. `bind_repeat.tmux` `check_capabilities()` (lines 66-94) currently reads the FIRST `N.M` anywhere
in `tmux -V` output, so OpenBSD's `tmux openbsd-7.6` parses as (7, 6) >= (3, 8) and the build is later refused by a
capability probe with a misleading message. Replace that with an anchored parse — optional `tmux ` prefix, optional
`next-`, then `MAJOR.MINOR` at the very start, any suffix, integer-tuple comparison — so that every other prefix in front
of digits is refused with the documented floor message `tmux <reported> is not supported (need >= 3.8)` BEFORE the
probes and before any write, while output with no `MAJOR.MINOR` at all keeps `cannot determine the tmux version (tmux -V
printed '…')`. Three new/extended tests in `tests/test_registration.py` (scripted GateTests, real-server GateLoadTests,
README-pinning TroubleshootingTests) and two README edits (the "not supported" troubleshooting row, the "Why tmux 3.8a."
paragraph). POSIX sh + `LC_ALL=C` sed/`${var#word}` only. CHANGELOG and the README suite count belong to P1.M1.T4.

## Goal

**Feature Goal**: A `tmux -V` string is read as a version only when it is `[tmux ][next-]MAJOR.MINOR<suffix>`; anything else that contains a `MAJOR.MINOR` behind another prefix is refused by the floor with the documented message and `reported` = the output minus an optional leading `tmux `; output without any `MAJOR.MINOR` is still "cannot determine". Every accepted form the suite pins (`3.8`, `3.8a`, `3.9`, `3.10`, `4.0`, `next-3.9`) and their `tmux `-prefixed spellings keep passing as integer tuples. The refusal happens with exactly the same three tmux calls as the `3.4` refusal (guard read, `-V`, `display-message -l` mirror) — no probe, no scan, no write.

**Deliverable**: (1) `bind_repeat.tmux` — the body and comment block of `check_capabilities()` only (lines 66-94); (2) `tests/test_registration.py` — `GateTests.test_a_foreign_version_scheme_is_refused_by_the_floor_before_any_probe` (new), the passing tuple of `test_the_floor_and_newer_pass_by_integer_tuple` += `tmux 3.8a`, `tmux next-3.9`, the "cannot determine" tuple of `test_unparseable_version_output_fails_closed` += `tmux 7`, `GateLoadTests.test_a_foreign_version_scheme_refuses_on_a_real_server_and_binds_nothing` (new), `TroubleshootingTests.test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes` (new); (3) `README.md` — the troubleshooting row `| `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)` |` (~line 148) and one sentence of the `**Why tmux 3.8a.**` paragraph (~line 80). Nothing else.

**Success Definition**: TDD evidence: the three new tests fail before the shell change and pass after it. `cd tests && python3 -B -m unittest -v test_registration.GateTests test_registration.GateLoadTests test_registration.TroubleshootingTests` → `OK` (10 tests); `sh -n bind_repeat.tmux` and `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh` clean; `python3 -B -m unittest discover -s tests -p 'test_*.py'` green (the orchestrator's final `test-suite` gate); `git status --porcelain` lists only `bind_repeat.tmux`, `tests/test_registration.py`, `README.md` (plus whatever P1.M1.T1.S1 still shows); the two message constants `VERSION`/`UNDETERMINED` (tests/test_registration.py 51-52) are unchanged in wording.

## User Persona

**Target User**: (a) the tmux user on OpenBSD — or on any distro that patches `tmux -V` — who loads the plugin and today gets `tmux openbsd-7.6 has no 'command-alias' array option; tmux >= 3.8 is required`, a false statement about their server; (b) the dotfile author reading the README troubleshooting table; (c) the maintainer, who wants the floor to be the single place that decides what version strings mean.

**Use Case**: `tmux -V` prints something other than `tmux 3.8a`. The entry point must say which of two things is wrong: "older than the floor / not a version I can read" (the floor message, pointing at Supported tmux / OS) or "I could not read a version at all" (cannot determine).

**User Journey**: TPM or `run-shell` executes `bind_repeat.tmux` → recursion guard read → `t -V` → anchored parse → pass (five probes, scan, claim) | below floor | foreign scheme (mirror + stderr, exit 1, nothing bound) | cannot determine (same) → user reads the message line / stderr → README row → Supported tmux / OS.

**Pain Points Addressed**: PRD h3.1 (BUG-002): a misleading probe diagnostic for foreign version schemes; a floor that "passes" a 7.6 that is not a tmux 7.6; README text that only explains the "older than the floor" cause.

## Why

- **Business value**: the documented floor message is the one the README and SPEC publish; it is actionable (names the version, the floor and where to look). A capability-probe message for an unreadable version is a wrong diagnosis.
- **Integration**: lands in `check_capabilities()` (step 3 of the load flow, system_context.md §2) before `scan_alias`, the path gate (P1.M1.T1.S1's region, lines 158-180) and every write. Consumes `GateCase`/`GATE_SHIM`, `RegistrationCase.install_shim`, `VERSION`/`UNDETERMINED`, `mirror`, `assert_calls`, `GUARD_READ`. P1.M1.T4.S1 (CHANGELOG `### Fixed`) and P1.M1.T4.S2 (README suite count) summarise it afterwards; `tests/run_matrix.py`'s own `version_token()` only labels matrix rows and is out of scope.
- **Problems solved and for whom**: correct diagnosis for OpenBSD users; a single, test-pinned definition of "readable version" for the maintainer; README consistency for the dotfile author.

## What

1. **Anchored parse** (replace lines 69-82 of `bind_repeat.tmux`; keep `MIN_SUPPORTED`, `gate_fail`, the comment line "Context-free and read-only", the `min_major`/`min_minor` extraction, the tuple comparison and the five probes unchanged):
   - `gate_reported=${gate_version#tmux }` (unchanged) → `gate_scheme=${gate_reported#next-}` → `gate_rest` = `gate_scheme` with a LEADING `[0-9]+\.[0-9]+` removed (`LC_ALL=C sed -E 's/^[0-9]+\.[0-9]+//'`); `gate_rest == gate_scheme` ⟹ no anchored `MAJOR.MINOR`.
   - No anchored `MAJOR.MINOR`: if removing `[0-9]+\.[0-9]+` ANYWHERE from `gate_reported` changes it → `gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"` (foreign scheme); otherwise → the existing `cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required`.
   - Anchored: `gate_major`/`gate_minor` by two anchored seds on `gate_scheme` (`^([0-9]+)\.[0-9]+.*$` → `\1`; `^[0-9]+\.([0-9]+).*$` → `\1`), then the unchanged integer-tuple comparison → pass, or the same floor message.
   - Comment block above the parse lists the accepted schemes and the refusal rule (text in Implementation Blueprint).
2. **Scripted tests (`GateTests`)**: new `test_a_foreign_version_scheme_is_refused_by_the_floor_before_any_probe` — subTests over `("openbsd-7.6", "openbsd-7.6")`, `("tmux openbsd-7.6", "openbsd-7.6")`, `("foo-3.9", "foo-3.9")` (the scripted shim prints the answer verbatim, so these cover both spellings; `foo-3.9` is a number that would pass the floor and the probes): rc 1, empty stdout, stderr == `VERSION % reported`, calls == `[GUARD_READ, -V, mirror(VERSION % reported)]` only. Passing tuple += `"tmux 3.8a"`, `"tmux next-3.9"`. "Cannot determine" tuple += `("tmux 7", None, "tmux 7")` (a bare major is not a `MAJOR.MINOR`).
3. **Real-server test (`GateLoadTests`)**: new `test_a_foreign_version_scheme_refuses_on_a_real_server_and_binds_nothing` mirroring `test_an_older_tmux_answer_refuses_on_a_real_server_and_binds_nothing` with `self.install_shim("openbsd-7.6")` (the shim prints `tmux openbsd-7.6`), both recipes (`explicit` → `HarnessError`, `tpm` → swallowed), call list `[GUARD_READ, ["-V"], ["display-message", "-l", VERSION % "openbsd-7.6" stripped]]`, every argv names the owned socket, `self.keys()` unchanged.
4. **README (Mode A: edit in place, exact text)**:
   - Troubleshooting row (line ~148): cause becomes "older than the supported floor, or it reports its version in a scheme the entry point cannot read, such as OpenBSD's in-tree `tmux openbsd-7.6`"; fix mentions what is read (`MAJOR.MINOR…` or `next-MAJOR.MINOR…`, with or without a leading `tmux `). Exact old/new under Implementation Blueprint. Keep every substring `TroubleshootingTests` pins.
   - `**Why tmux 3.8a.**` paragraph (line ~80): "refuses anything older" → also any build whose `tmux -V` reports a scheme it cannot read, naming `tmux openbsd-7.6` and that it is never misread as 7.6.
5. **README-pinning test (`TroubleshootingTests`)**: new `test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes` — exactly one `| `tmux-bind-repeat: tmux <version> is not supported` row; it contains `` `tmux openbsd-7.6` `` and `scheme`; the `**Why tmux 3.8a.**` paragraph contains `` `tmux openbsd-7.6` ``.
6. **Not in this item**: CHANGELOG (`P1.M1.T4.S1`), README line 77 suite count (`P1.M1.T4.S2`), SPEC.md/PRD.md (gap recorded in spec_gaps.md item 3), `scripts/bind-repeat.sh`, `tests/run_matrix.py`, BUG-001 (P1.M1.T1.S1: path gate at lines 158-180, `WriteTests` ~752, new `PathSubstitutionTests`, README line 149) and BUG-003 (P1.M1.T3.S1: removal recipe).

### Success Criteria

- [ ] Before the shell change, the new `GateTests`/`GateLoadTests` methods fail: the entry exits 0 for `openbsd-7.6` and `foo-3.9` (old parse passes the floor) and the call log shows probes/scan/write; after the change they pass.
- [ ] `openbsd-7.6`, `tmux openbsd-7.6`, `foo-3.9` → rc 1, stderr `tmux-bind-repeat: tmux openbsd-7.6 is not supported (need >= 3.8)` / `… tmux foo-3.9 is not supported …`, calls `[GUARD_READ, -V, display-message -l]` only (scripted) and the same three on a real server through both recipes with `keys()` unchanged.
- [ ] `3.8`, `3.8a`, `3.9`, `3.10`, `4.0`, `next-3.9`, `tmux 3.8a`, `tmux next-3.9` still pass the floor as integer tuples (`3.10` > `3.8`); `3.4`, `3.7c` still refused with `VERSION`.
- [ ] `tmux garbage`, empty output, rc 127 and `tmux 7` still give `UNDETERMINED` with the RAW output (`tmux garbage`, `nothing`, `tmux 7`).
- [ ] `sh -n bind_repeat.tmux` clean; `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh` no findings; `EntryFileTests` BASHISMS regex still matches nothing (no `local`, `[[`, `${x//}`).
- [ ] README: the version row names `tmux openbsd-7.6`; the floor paragraph names it; `TroubleshootingTests` (all its methods, including P1.M1.T1.S1's `#(` assertion) green.
- [ ] `git status --porcelain` → only `bind_repeat.tmux`, `tests/test_registration.py`, `README.md` changed by this item; `VERSION`/`UNDETERMINED` constants untouched.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes: the current function is quoted in full, the replacement is given in full and was verified standalone (`sh -n`, shellcheck, 40+ inputs — research/parse_probe.sh, research/check_capabilities_probe.sh), the three test scaffolds are described with their exact helpers and quirks, the README old/new text is exact, and the neighbouring item's hunks are listed so the two cannot collide.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/bug_analysis.md
  why: "BUG-002" section — the fix contract (anchored `^(tmux )?(next-)?MAJOR.MINOR` + suffix; no MAJOR.MINOR → cannot
       determine; foreign prefix → floor message with <reported> = output minus optional leading 'tmux '; same call
       sequence as the 3.4 refusal; POSIX sh + LC_ALL=C sed/case only) and the DECISION to use "not supported"
       (PRD h2.5 permits either; switching to "cannot determine" would be a one-line change in the same branch).
  critical: the refusal must come before the probes and before any write; mock nothing beyond the existing shim.

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/system_context.md
  why: §2 load flow (step 3 = check_capabilities: guard read -> -V -> parse -> probes; gate_fail = display-message -l
       + stderr + exit 1); §3 harness patterns — GateCase/GATE_SHIM (188-243), GateTests (398-462), GateLoadTests
       (463-512), RegistrationCase.install_shim, TroubleshootingTests (1368-1382), the pinned version forms (415-441).
  gotcha: §4 sequencing — T1 then T2; T1 edits bind_repeat.tmux 158-180, WriteTests ~752, adds PathSubstitutionTests
       before TroubleshootingTests (+~32 lines from ~1365 on) and one assertIn line in TroubleshootingTests' existing
       method, and README line 149. Your hunks: bind_repeat.tmux 66-94, GateTests/GateLoadTests (lines unchanged by
       T1), a NEW TroubleshootingTests method, README lines 148 and 80.

- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/external_deps.md
  why: "tmux -V output strings" — `tmux 3.8a` reference, `tmux next-3.9` must pass, `tmux openbsd-7.6` is the foreign
       scheme; floor `MIN_SUPPORTED='3.8'` compared as an integer tuple, never a float (SPEC step 2).
- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/spec_gaps.md
  why: item 3 — SPEC step 2 does not say which diagnostic an unreadable scheme gets; this changeset uses the floor
       message. Items 1-2 belong to BUG-003/001. Never edit SPEC.md/PRD.md.
- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/P1M1T1S1/PRP.md
  why: the parallel item's contract (BUG-001): `-e '#('` in the path gate's grep (bind_repeat.tmux ~173), comment
       ~159-163, WriteTests tuple ~755, new PathSubstitutionTests(ProductCase), README line 149 cell.
  gotcha: it is IN FLIGHT in the working tree right now (git status showed M README.md, M bind_repeat.tmux,
       M tests/test_registration.py). Re-read every file before editing; use exact-text edits on YOUR lines only.

- file: bind_repeat.tmux
  why: lines 49-57 `fail`/`gate_fail` (mirror + exit 1); 60-66 recursion guard (first server call = GUARD_READ);
       66-94 `check_capabilities` — THE block to change (current text under Implementation Patterns); 97+ scan_alias.
  pattern: `[ "$a" != "$b" ] || gate_fail "…"` refusals; every server call through `t()`; `set -u` is on.
  gotcha: `EntryFileTests` runs BASHISMS (`local`, `[[`, `eval`, `declare`, `read -a`, `${x//}`) over the file — stay
       POSIX: `${var#word}`, `case`, `LC_ALL=C sed -E`.

- file: tests/test_registration.py
  why: constants `VERSION`/`UNDETERMINED` (51-52, wording unchanged); `GATE_SHIM` (~56-66) prints `answers/<cmd>.out`
       VERBATIM (no 'tmux ' prefix) — so the scripted test scripts both spellings; `GateCase` (~188-243): `answer(cmd,
       out=, rc=)`, `run_entry(tmux="abc,1,0")`, `assert_calls(expected)`, `reset_log()`, `self.mirror(text)` (in
       GateTests); `gate_calls(socket)` = GUARD_READ + the five probes; `GateTests` 398-462 (older refused; passing
       tuple; cannot-determine tuple; failed probes); `RegistrationCase.install_shim(version)` (~336-358): with a
       version the shim prints `tmux <version>` for -V and exits 0 for everything else (logged); `GateLoadTests`
       463-512 (`test_an_older_tmux_answer_refuses_on_a_real_server_and_binds_nothing` = the mirror template);
       `TroubleshootingTests` (~1368-1400 after T1 lands): reads README.md, asserts `|` rows' substrings.
  pattern: follow `test_older_tmux_is_refused_before_any_binding` and `test_unparseable_version_output_fails_closed`
       byte for byte in style (subTest loops, `(returncode, stdout, stderr)` tuples, `.encode("utf-8")`).
  gotcha: `cd tests && python3 -B -m unittest -v test_registration.GateTests …` is the way to run a subset;
       `python3 -m unittest tests.test_registration.GateTests` FAILS (no package/__init__.py; verified).

- file: README.md
  why: line ~80 `**Why tmux 3.8a.**` paragraph; line ~148 the "not supported" row; line ~149 is T1's row (do not touch);
       line 77 `OK — 263 tests` is T4.S2's (do not touch). Exact old/new text under Implementation Patterns.
  gotcha: `TroubleshootingTests.test_the_troubleshooting_table_…` pins substrings of OTHER rows; `test_packaging.py`
       (~287-295) extracts the two loading recipes from README — keep the table 3 cells per row, no `|` inside cells.

- url: https://cvsweb.openbsd.org/src/usr.bin/tmux/VERSION?annotate=HEAD
  why: OpenBSD's in-tree tmux VERSION file — the source of the `openbsd-7.N` string `tmux -V` prints there
       (`tmux.c` prints "tmux " + VERSION); the concrete foreign scheme this fix must refuse.
- url: https://github.com/tmux/tmux/blob/master/VERSION
  why: upstream master's VERSION file (`next-3.x`) — the optional `next-` prefix that must keep passing.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html
  why: POSIX Shell Command Language — §2.6.2 Parameter Expansion (`${parameter#word}`: remove the shortest matching
       prefix; unchanged when no match — the basis of the `#tmux ` / `#next-` steps) and §2.5.1 quoting of `\.` in
       sed patterns. §2.9.4 case; no bash-only constructs (the file's BASHISMS test).
  critical: `$(printf '%s\n' "$x" | sed …)` keeps trailing newlines out; sed leaves the input UNCHANGED on no match,
       which is exactly how "no anchored MAJOR.MINOR" is detected (rest == input).
```

### Current Codebase tree

```bash
# cwd /home/dustin/.config/tmux/plugins/tmux-bind-repeat (tmux 3.8a; /bin/sh -> bash in POSIX mode; shellcheck 0.12; ruff 0.14)
bind_repeat.tmux          330 lines  # entry point; check_capabilities 66-94 (THIS item); path gate 158-180 (T1, in flight)
scripts/bind-repeat.sh    140 lines  # adapter — untouched
README.md                 231 lines  # line 80 floor paragraph, 148 version row (THIS item); 149 path row (T1); 77 suite count (T4.S2)
CHANGELOG.md, LICENSE.md, PRD.md, SPEC.md         # CHANGELOG = T4.S1; PRD/SPEC human-owned
tests/  19 files, 263 tests  # test_registration.py 2088 lines (T1 is growing it by ~35): constants 51-52, GateCase 188-243,
                             # GateTests 398-462, GateLoadTests 463-512, install_shim ~336-358, TroubleshootingTests ~1368+
.prd/checks.json          # orchestrator gates: shell-syntax (subtask), shellcheck (subtask), test-suite (final)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: check_capabilities body + comment block (lines 66-94 only)
tests/test_registration.py# MODIFIED: +2 tuple entries (passing), +1 tuple entry (cannot-determine), +3 test methods
README.md                 # MODIFIED: version troubleshooting row (~148), one sentence of the "Why tmux 3.8a." paragraph (~80)
# no new files
```

### Known Gotchas of our codebase & Library Quirks

```sh
# CRITICAL: two shims, two spellings. GATE_SHIM (scripted GateTests) prints answers/-V.out VERBATIM; the scripted
#   test must script "openbsd-7.6" AND "tmux openbsd-7.6" itself. RegistrationCase.install_shim(version) prints
#   'tmux <version>' — the real-server leg only ever sees the prefixed spelling. The entry strips ONE optional
#   leading "tmux " with ${gate_version#tmux }; the floor message then re-adds it: "tmux openbsd-7.6 is not
#   supported" (never "tmux tmux openbsd-7.6").
# CRITICAL: "cannot determine" quotes the RAW output (${gate_version:-nothing}); the floor message quotes gate_reported.
#   Keep both message texts byte-identical to VERSION / UNDETERMINED (tests 51-52).
# CRITICAL: do not test numeric-ness with [ "$x" -ge 0 ] on strings that may be non-numeric (the old code needed
#   2>/dev/null for that): detect "no anchored MAJOR.MINOR" by the sed leaving the input UNCHANGED (rest == input).
#   A bare major ("tmux 7") is NOT a MAJOR.MINOR: it must stay "cannot determine", never (7, 7).
# GOTCHA: the GATE_SHIM answers display-message/run-shell from files; with a version shim on the real server every
#   call is logged and exits 0, so the display-message -l mirror appears in the log (explicit recipe: the job's
#   exit 1 propagates as HarnessError because load_entrypoint uses run(..., check=True); tpm: swallowed by the mimic).
# GOTCHA: subset runs work only from inside tests/ (no __init__.py, no package):
#   cd tests && python3 -B -m unittest -v test_registration.GateTests test_registration.GateLoadTests test_registration.TroubleshootingTests
#   (7 tests, ~1.5 s before this item; 10 after). `python3 -m unittest tests.test_registration.X` errors at import.
# GOTCHA: P1.M1.T1.S1 is modifying README.md (line 149), bind_repeat.tmux (158-180) and test_registration.py
#   (WriteTests ~752, new PathSubstitutionTests before TroubleshootingTests, one assertIn in TroubleshootingTests'
#   existing method) right now. Line numbers >= ~1365 in test_registration.py shift by ~+32 once it lands; your
#   GateTests/GateLoadTests lines (398-512) do not move. Re-read before each edit; never rewrite a whole file.
# GOTCHA: .prd/checks.json's shell-syntax gate runs `sh -n … validate.sh`, but no validate.sh exists at the repo root
#   (only plan/…/validate.sh). Pre-existing and not this item's: do NOT create it; report it if the gate fails there.
# GOTCHA: shellcheck -x on bind_repeat.tmux must stay at zero findings; `set -u` means every variable is assigned
#   before use (gate_scheme/gate_rest/gate_any all are). No `local`, `[[`, `${x//}` (BASHISMS test).
# GOTCHA: tests/run_matrix.py version_token() is the matrix labeller's own regex — NOT the gate; leave it alone.
# DOCS: README row must keep 3 cells and no '|' inside cells; keep every substring pinned by
#   TroubleshootingTests.test_the_troubleshooting_table_has_the_startup_stale_group_and_file_failure_rows
#   and T1's new `#(` assertion (verify with the subset run after your README edit).
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — the new shape of the parse (all variables global, set -u):
MIN_SUPPORTED='3.8'            # unchanged
gate_version  = raw stdout of `t -V` ('' when it fails)
gate_reported = ${gate_version#tmux }      # "3.8a" | "next-3.9" | "openbsd-7.6" | "garbage"
gate_scheme   = ${gate_reported#next-}     # MAJOR.MINOR must start here
gate_rest     = gate_scheme minus a LEADING [0-9]+\.[0-9]+ (sed);  gate_rest == gate_scheme  <=>  no anchored MAJOR.MINOR
gate_any      = gate_reported minus any [0-9]+\.[0-9]+ (sed);      gate_any  != gate_reported <=>  a MAJOR.MINOR exists somewhere (foreign scheme)
gate_major, gate_minor = integers from gate_scheme (only when anchored)
# outcomes: anchored -> tuple compare -> pass | VERSION ; not anchored -> (gate_any != gate_reported) ? VERSION : UNDETERMINED
```

```python
# tests/test_registration.py — additions (names are the contract)
class GateTests(GateCase):
    def test_a_foreign_version_scheme_is_refused_by_the_floor_before_any_probe(self)   # NEW; subTests (out, reported)
    def test_the_floor_and_newer_pass_by_integer_tuple(self)                          # tuple += "tmux 3.8a", "tmux next-3.9"
    def test_unparseable_version_output_fails_closed(self)                            # tuple += ("tmux 7", None, "tmux 7")
class GateLoadTests(RegistrationCase):
    def test_a_foreign_version_scheme_refuses_on_a_real_server_and_binds_nothing(self) # NEW; install_shim("openbsd-7.6")
class TroubleshootingTests(unittest.TestCase):
    def test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes(self)   # NEW
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: git status --porcelain            # expect T1's three files modified or clean (landed); never revert them
  - RUN: sed -n '66,94p' bind_repeat.tmux  # must match the "current" block below (if T1 landed, only lines >=158 moved)
  - RUN: cd tests && python3 -B -m unittest -v test_registration.GateTests test_registration.GateLoadTests test_registration.TroubleshootingTests
    EXPECT: OK (7 tests, ~1.5 s) — the baseline; note it, it is your "green before" evidence
  - RUN: sh -n bind_repeat.tmux && shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh   # both clean before you start

Task 1: RED — tests first (tests/test_registration.py)
  - ADD in GateTests (after test_older_tmux_is_refused_before_any_binding):
        test_a_foreign_version_scheme_is_refused_by_the_floor_before_any_probe   (code under Implementation Patterns)
  - EDIT GateTests.test_the_floor_and_newer_pass_by_integer_tuple: the loop tuple gains "tmux 3.8a", "tmux next-3.9"
  - EDIT GateTests.test_unparseable_version_output_fails_closed: the cases tuple gains ("tmux 7", None, "tmux 7")
  - ADD in GateLoadTests (after test_an_older_tmux_answer_refuses_on_a_real_server_and_binds_nothing):
        test_a_foreign_version_scheme_refuses_on_a_real_server_and_binds_nothing
  - ADD in TroubleshootingTests (a NEW method; do not edit T1's assertIn line in the existing method):
        test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes
  - RUN: the subset command  EXPECT: FAILED — the two foreign-scheme tests (entry exits 0; probes/scan/write in the log)
    and the README test fail; every other test still ok. Record which failed (TDD evidence).

Task 2: GREEN — bind_repeat.tmux check_capabilities (lines 66-94 ONLY)
  - REPLACE the block from the comment line "# Context-free and read-only…" through the tuple comparison's gate_fail
    with the new comment block + parse under Implementation Patterns; keep min_major/min_minor, the comparison and the
    five probes byte for byte
  - RUN: sh -n bind_repeat.tmux && shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh   # clean
  - RUN: cd tests && python3 -B -m unittest -v test_registration.GateTests test_registration.GateLoadTests test_registration.EntryFileTests
    EXPECT: OK (7 tests) — EntryFileTests proves BASHISMS/sh -n still pass

Task 3: README.md (Mode A, exact-text edits; re-read the file first — T1 edits line 149)
  - EDIT the version row (~148) and the "Why tmux 3.8a." sentence (~80) to the new text under Implementation Patterns
  - RUN: cd tests && python3 -B -m unittest -v test_registration.TroubleshootingTests   # EXPECT: OK (2 methods)

Task 4: VALIDATE (Validation Loop levels 1-4) and report
  - RUN: full suite; git status --porcelain; git diff --stat; confirm only your three files and only your hunks
  - REPORT for P1.M1.T4: a one-line CHANGELOG "### Fixed" suggestion and the new suite count from the actual run
```

### Implementation Patterns & Key Details

**Current block (bind_repeat.tmux 69-82, to be replaced):**

```sh
    gate_version=$(t -V) || gate_version=''   # "tmux 3.8a"; -V never contacts the server, -N -S are harmless
    gate_reported=${gate_version#tmux }        # what the user saw from tmux -V, e.g. 3.8a or next-3.9
    gate_major=$(printf '%s\n' "$gate_version" | LC_ALL=C sed -E 's/^[^0-9]*([0-9]+)\..*$/\1/')
    gate_minor=$(printf '%s\n' "$gate_version" | LC_ALL=C sed -E 's/^[^0-9]*[0-9]+\.([0-9]+).*$/\1/')
    if ! { [ "${gate_major:-x}" -ge 0 ] 2>/dev/null && [ "${gate_minor:-x}" -ge 0 ] 2>/dev/null; }; then
        gate_fail "cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required"
    fi
    min_major=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^([0-9]+)\..*$/\1/')
    min_minor=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+)$/\1/')
    if ! { [ "$gate_major" -gt "$min_major" ] || { [ "$gate_major" -eq "$min_major" ] && [ "$gate_minor" -ge "$min_minor" ]; }; }; then
        gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
    fi
```

**New block (verified: research/check_capabilities_probe.sh — `sh -n`, shellcheck clean, exercised with a stub `t()`):**

```sh
    # tmux -V output is read as: an optional "tmux " prefix, an optional "next-" (the master build), then MAJOR.MINOR at
    # the very start, then any suffix. Accepted schemes: 3.8, 3.8a, 3.9, 3.10, 4.0, next-3.9 and their "tmux "-prefixed
    # spellings; MAJOR.MINOR is compared as the integer tuple (3, 10) > (3, 8), never as a float or a string.
    # MAJOR.MINOR behind any other prefix (OpenBSD's in-tree "tmux openbsd-7.6", "foo-3.9") is a different versioning
    # scheme: refused here with the floor message, never misread as (7, 6) >= (3, 8) and diagnosed by a probe.
    # Output with no MAJOR.MINOR at all ("tmux garbage", nothing, rc 127) cannot be determined.
    gate_version=$(t -V) || gate_version=''   # -V never contacts the server; -N -S are harmless
    gate_reported=${gate_version#tmux }        # what the user saw from tmux -V, e.g. 3.8a or next-3.9
    gate_scheme=${gate_reported#next-}         # the optional "next-" dropped: MAJOR.MINOR must start here
    gate_rest=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.[0-9]+//')
    [ "$gate_rest" != "$gate_scheme" ] || gate_scheme=''   # sed left it unchanged: no MAJOR.MINOR at the start
    if [ -z "$gate_scheme" ]; then
        # Not anchored. A MAJOR.MINOR somewhere else is a foreign scheme; none at all cannot be determined.
        gate_any=$(printf '%s\n' "$gate_reported" | LC_ALL=C sed -E 's/[0-9]+\.[0-9]+//')
        [ "$gate_any" = "$gate_reported" ] || \
            gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
        gate_fail "cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required"
    fi
    gate_major=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^([0-9]+)\.[0-9]+.*$/\1/')
    gate_minor=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+).*$/\1/')
    min_major=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^([0-9]+)\..*$/\1/')   # unchanged from here on
    min_minor=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+)$/\1/')
    if ! { [ "$gate_major" -gt "$min_major" ] || { [ "$gate_major" -eq "$min_major" ] && [ "$gate_minor" -ge "$min_minor" ]; }; }; then
        gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
    fi
```

Verified classification (research/parse_probe.sh): `3.8 3.8a 3.9 3.10 4.0 next-3.9 tmux 3.8 tmux 3.8a tmux next-3.9 tmux 3.10 3.8-rc1` → pass; `3.4 3.7c tmux 3.4 0.0 2.99` → below floor (VERSION); `openbsd-7.6 tmux openbsd-7.6 foo-3.9 TMUX 3.9 v3.8 next-next-3.9` → foreign scheme (VERSION, reported = minus one `tmux `); `tmux garbage garbage '' 7 tmux 7 3 3.x x.8` → UNDETERMINED. With the stub `t()` the call log for every refusal is exactly `-V` then `display-message -l …` (plus the guard read, which lives above the function).

**Tests (tests/test_registration.py):**

```python
class GateTests(GateCase):
    # … existing tests unchanged except the two tuples …

    def test_a_foreign_version_scheme_is_refused_by_the_floor_before_any_probe(self):
        # BUG-002: "tmux openbsd-7.6" was read as (7, 6) >= (3, 8) and reached the probes. MAJOR.MINOR is now anchored
        # (optional "tmux ", optional "next-", digits at the very start); any other prefix is refused by the floor —
        # also "foo-3.9", a number that would pass the floor AND the probes — with the same three calls as the 3.4 refusal.
        for out, reported in (("openbsd-7.6", "openbsd-7.6"), ("tmux openbsd-7.6", "openbsd-7.6"), ("foo-3.9", "foo-3.9")):
            with self.subTest(out=out):
                self.reset_log()
                self.answer("-V", out=out)
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, (VERSION % reported).encode("utf-8"))
                self.assert_calls([["-N", "-S", "abc"] + GUARD_READ, ["-N", "-S", "abc", "-V"]]
                                  + [["-N", "-S", "abc"] + self.mirror(VERSION % reported)])   # no probe, no scan, no write

    def test_the_floor_and_newer_pass_by_integer_tuple(self):
        self.answer("show-options", out=alias_value(os.path.realpath(os.path.join(ROOT, HELPER))))   # the confirm read is answered
        self.answer_confirm()
        for reported in ("3.8", "3.8a", "3.9", "3.10", "4.0", "next-3.9", "tmux 3.8a", "tmux next-3.9"):   # 3.10 > 3.8 only as a tuple
            # … unchanged body …

    def test_unparseable_version_output_fails_closed(self):
        for out, rc, printed in (("tmux garbage", None, "tmux garbage"), ("", None, "nothing"), (None, 127, "nothing"),
                                 ("tmux 7", None, "tmux 7")):   # a bare major is no MAJOR.MINOR: still "cannot determine"
            # … unchanged body …


class GateLoadTests(RegistrationCase):
    # … assert_gate_only and the two existing tests unchanged …

    def test_a_foreign_version_scheme_refuses_on_a_real_server_and_binds_nothing(self):
        before = self.keys()
        self.install_shim("openbsd-7.6")   # the shim answers -V with "tmux openbsd-7.6" and nothing else
        refusal = [GUARD_READ, ["-V"],
                   ["display-message", "-l", "tmux-bind-repeat: tmux openbsd-7.6 is not supported (need >= 3.8)"]]
        for recipe in ("explicit", "tpm"):
            with self.subTest(recipe=recipe):
                n = len(self.calls())
                if recipe == "explicit":
                    with self.assertRaises(brharness.HarnessError):   # the job's exit 1 propagates
                        self.srv.load_entrypoint(recipe, self.checkout)
                else:
                    self.srv.load_entrypoint(recipe, self.checkout)   # the mimic swallows it: still no harm
                self.assertEqual([argv[3:] for argv in self.calls()[n:]], refusal)
                for argv in self.calls()[n:]:
                    self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)
        self.assertEqual(self.keys(), before)


class TroubleshootingTests(unittest.TestCase):
    # … the existing method (with T1's assertIn) unchanged …

    def test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes(self):
        # BUG-002 docs: the floor message is also what an unreadable tmux -V scheme gets; the README says so.
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        rows = [line for line in lines if line.startswith("| `tmux-bind-repeat: tmux <version> is not supported")]
        self.assertEqual(len(rows), 1, rows)
        self.assertIn("`tmux openbsd-7.6`", rows[0])   # the cause column names the foreign scheme
        self.assertIn("scheme", rows[0])
        paragraph = [line for line in lines if line.startswith("**Why tmux 3.8a.**")]
        self.assertEqual(len(paragraph), 1, paragraph)
        self.assertIn("`tmux openbsd-7.6`", paragraph[0])
```

**README.md edits (Mode A — exact old → new):**

```markdown
# (a) troubleshooting row, line ~148 — OLD:
| `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)` | The server's tmux is older than the supported floor. | See [Supported tmux / OS](#supported-tmux--os): 3.8 and older are unsupported, and the entry point refuses them before touching a binding. |
# NEW:
| `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)` | The server's tmux is older than the supported floor, or it reports its version in a scheme the entry point cannot read, such as OpenBSD's in-tree `tmux openbsd-7.6`. | See [Supported tmux / OS](#supported-tmux--os): 3.8 and older are unsupported; the entry point reads only `MAJOR.MINOR…` or `next-MAJOR.MINOR…` (with or without a leading `tmux `) and refuses everything else before touching a binding. |

# (b) "**Why tmux 3.8a.**" paragraph, line ~80 — OLD sentence (unique substring):
The entry point refuses anything older before touching a binding, on stderr and in the message line (for example `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)`), then asks the server
# NEW:
The entry point refuses anything older — and any build whose `tmux -V` reports a version scheme it cannot read, such as OpenBSD's in-tree `tmux openbsd-7.6` (never misread as 7.6) — before touching a binding, on stderr and in the message line (for example `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)`), then asks the server
```

### Integration Points

```yaml
CONFIG: none (no user-facing option; MIN_SUPPORTED unchanged at '3.8')
ENTRY POINT:
  - file: bind_repeat.tmux
    function: check_capabilities (lines 66-94) — the parse only; probes, messages' wording and call order unchanged
TESTS:
  - file: tests/test_registration.py
    add: GateTests.test_a_foreign_version_scheme_is_refused_by_the_floor_before_any_probe
         GateLoadTests.test_a_foreign_version_scheme_refuses_on_a_real_server_and_binds_nothing
         TroubleshootingTests.test_the_version_refusal_row_and_the_floor_paragraph_name_unreadable_version_schemes
    extend: passing tuple (+2), cannot-determine tuple (+1)
DOCS:
  - README.md: version troubleshooting row (~148), "Why tmux 3.8a." sentence (~80); CHANGELOG [Unreleased] "### Fixed"
    and README line 77 suite count are P1.M1.T4.S1/S2 — report text, do not edit
GATES (orchestrator, required): shell-syntax (subtask) `sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh`;
  shellcheck (subtask) `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh`; test-suite (final)
  `python3 -B -m unittest discover -s tests -p 'test_*.py' -v`
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n bind_repeat.tmux                                   # expected: no output
shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh    # expected: no findings (validate.sh is absent at the root — pre-existing)
ruff check tests/test_registration.py                     # expected: All checks passed! (defaults; pyflakes is broken on this host)
grep -n 'gate_scheme\|gate_rest\|gate_any' bind_repeat.tmux   # all inside check_capabilities (lines 66-110); nothing above 66 or below ~110
sed -n '66,94p' bind_repeat.tmux | grep -c '\-ge 0\] 2>/dev/null'   # expected: 0 (the old numeric-ness hack is gone)
```

### Level 2: Unit Tests (the deliverable; TDD)

```bash
cd tests
# RED (after Task 1, before Task 2): exactly these fail — the two foreign-scheme tests and the README test; all else ok
python3 -B -m unittest -v test_registration.GateTests test_registration.GateLoadTests test_registration.TroubleshootingTests
# GREEN (after Tasks 2-3): Ran 10 tests … OK
python3 -B -m unittest -v test_registration.GateTests test_registration.GateLoadTests test_registration.TroubleshootingTests test_registration.EntryFileTests
# Full suite — the orchestrator's final test-suite gate runs this too; it must be green when you exit:
cd .. && python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3     # expected: OK (no failures, no errors, no skipped)
```

### Level 3: Integration Testing (the PRD's own reproduction, by hand, on a disposable stub)

```bash
# A stub tmux first on PATH that answers ONLY the flag -V ($4 of `tmux -N -S sock -V`) with the OpenBSD string and fails
# everything else (PRD h3.1 "Steps to Reproduce"). Key on "$4": a `*" -V "*` pattern also matches the mirror's text
# "(tmux -V printed …)" and never matches a trailing -V (verified: both misfire).
STUB=$(mktemp -d); printf '#!/bin/sh\ncase "${4-}" in -V) printf "tmux openbsd-7.6\\n"; exit 0;; esac\nexit 1\n' > "$STUB/tmux"; chmod +x "$STUB/tmux"
PATH="$STUB:$PATH" TMUX=/tmp/nonexistent-socket,1,0 sh bind_repeat.tmux; echo "rc=$?"
# BEFORE the fix (verified during research) this printed the misleading
#   tmux-bind-repeat: tmux openbsd-7.6 has no 'command-alias' array option; tmux >= 3.8 is required
# AFTER (required):   tmux-bind-repeat: tmux openbsd-7.6 is not supported (need >= 3.8)      rc=1
PATH="$STUB:$PATH" TMUX=/tmp/nonexistent-socket,1,0 sh bind_repeat.tmux 2>&1 | grep -c 'command-alias'    # expected: 0
rm -rf "$STUB"
git status --porcelain            # only bind_repeat.tmux, tests/test_registration.py, README.md (+ T1's if still uncommitted)
git diff --stat                   # your hunks: bind_repeat.tmux ~66-94 (≈ +20/-8), test_registration.py (+3 methods, +3 tuple entries), README.md (2 lines)
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Mutation — re-introduce the "first N.M anywhere" prefix swallow in a COPY of the file, run the scripted test against
#     the real file path by swapping (backup -> mutate -> test -> restore -> verify):
cp bind_repeat.tmux /tmp/bind_repeat.tmux.bak && md5sum /tmp/bind_repeat.tmux.bak
sed -i "s|s/^\[0-9\]+\\\\.\[0-9\]+//|s/^[^0-9]*[0-9]+\\\\.[0-9]+//|" bind_repeat.tmux   # the old prefix swallow is back in the first sed
# (verified on an identical line: the mutation turns `s/^[0-9]+\.[0-9]+//` into `s/^[^0-9]*[0-9]+\.[0-9]+//`)
grep -c '\[\^0-9\]\*' bind_repeat.tmux          # 1 = mutated (the old swallow is back)
(cd tests && python3 -B -m unittest test_registration.GateTests) 2>&1 | tail -1     # expected: FAILED (the foreign-scheme test detects it)
cp /tmp/bind_repeat.tmux.bak bind_repeat.tmux && md5sum bind_repeat.tmux             # identical to the backup's md5
# 4b. Repeat the subset three times (subTests and the real-server shim must not flake):
for i in 1 2 3; do (cd tests && python3 -B -m unittest test_registration.GateTests test_registration.GateLoadTests 2>&1 | tail -1); done   # OK, OK, OK
# 4c. Optional, if another tmux build is installed (e.g. a cached 3.4 from the matrix): the real binary must be classified
#     by the SAME rule — "<path>/tmux -V" starts with "tmux " + digits; the real-server 3.4 case is already covered by the shim.
```

## Final Validation Checklist

### Technical Validation

- [ ] Levels 1-4 completed; `sh -n`, `shellcheck -x` clean; `ruff check tests/test_registration.py` clean; BASHISMS test green
- [ ] Subset: `Ran 10 tests … OK`; full suite: `OK`, zero skipped (the final `test-suite` gate)
- [ ] `VERSION`/`UNDETERMINED` constants and the five probe messages unchanged in wording; `MIN_SUPPORTED` unchanged
- [ ] Mutation 4a makes the scripted test FAIL; the file is restored byte-identical

### Feature Validation

- [ ] `openbsd-7.6`, `tmux openbsd-7.6`, `foo-3.9` → `VERSION % reported`, calls `[GUARD_READ, -V, mirror]` only (scripted); real server through both recipes with `keys()` unchanged
- [ ] Passing forms (incl. `tmux 3.8a`, `tmux next-3.9`) pass as integer tuples; `3.4`/`3.7c` refused; `tmux garbage`/empty/127/`tmux 7` → `UNDETERMINED` with the raw output
- [ ] PRD reproduction (Level 3) prints the floor message and never `command-alias`
- [ ] README row and paragraph name `tmux openbsd-7.6`; the new README test is green; T1's `#(` assertion still green

### Code Quality Validation

- [ ] Only `check_capabilities` changed in `bind_repeat.tmux` (lines 66-94 + comment); probes byte-identical; POSIX sh, `LC_ALL=C` sed, `${var#word}`; no `-ge 0 … 2>/dev/null`
- [ ] New test names exactly as in "Data models"; existing tests' bodies unchanged except the two tuples; style matches the neighbours
- [ ] No file beyond the three deliverables; T1's in-flight hunks untouched; CHANGELOG/README line 77/SPEC/PRD untouched

### Documentation & Deployment

- [ ] Comment block above the parse lists the accepted schemes and the refusal rule
- [ ] README row keeps 3 cells and every pinned substring; `**Why tmux 3.8a.**` keeps the rest of its paragraph
- [ ] Result reports the CHANGELOG line and the suite count for P1.M1.T4.S1/S2 (not edited here)

## Anti-Patterns to Avoid

- ❌ Don't "fix" the probes' messages or reorder the gate; don't touch `scan_alias`, the path gate (T1) or `scripts/bind-repeat.sh`
- ❌ Don't use `[ "$x" -ge 0 ] 2>/dev/null` on non-numeric strings, `[[`, `local`, `${x//}`, `expr`, `awk`, floats (`3.10` is ten, not 3.1)
- ❌ Don't treat a bare major (`tmux 7`) as a version, and don't send "no MAJOR.MINOR at all" to the floor message — it is "cannot determine"
- ❌ Don't change `VERSION`/`UNDETERMINED` wording or quote `gate_reported` in "cannot determine" (it quotes the RAW output)
- ❌ Don't script only `tmux openbsd-7.6` in GateTests — the GATE_SHIM prints verbatim, so the unprefixed spelling needs its own subTest; don't drop `foo-3.9` (the case that passes the probes today)
- ❌ Don't run subsets as `python3 -m unittest tests.test_registration.…` (import error) — run from inside `tests/`
- ❌ Don't rewrite whole files or reformat neighbouring lines; T1 is editing README line 149, bind_repeat.tmux 158-180 and test_registration.py ~755/~1365+ concurrently
- ❌ Don't edit CHANGELOG.md, README line 77, SPEC.md, PRD.md; don't create a root `validate.sh`; don't touch `tests/run_matrix.py`
- ❌ Don't mock beyond `self.answer` / `install_shim`, and don't skip anything — a missing tmux binary fails the suite, never skips it

---

**Confidence Score**: 9/10 — the replacement parse was exercised standalone over 40+ `tmux -V` forms with the exact expected messages and call order (`research/parse_probe.sh`, `research/check_capabilities_probe.sh`), the test scaffolds and their two-shim quirk are read from the current file, and the parallel item's hunks are mapped; the residual risk is only a merge-adjacency with T1's README line 149 if both land at once (sequential landing is the plan).
