---
name: "PRP P1.M3.T2.S1 — Scan and classify the command-alias array by exact name (bind_repeat.tmux, tests/test_registration.py)"
description: |
Adds `scan_alias` to the entry point right after the P1.M3.T1.S2 gate: it reads `show-options -s command-alias`
(the listing: `command-alias[N] "tmux-quoted value"`, or the bare line `command-alias` when the array is empty),
extracts the indices with one `LC_ALL=C sed -nE` pass into a space-separated list (no shell arrays, no IFS games),
reads the ownership record with `show-options -sv @_bind_repeat_alias` / `@_bind_repeat_slot` (SERVER options per
SPEC step 3 — the item text's `-gv` is a scope mismatch: `-gv` answers `invalid option`), then one raw
`show-options -sv "command-alias[N]"` per index and classifies: `ALIAS_STATE=none|owned|foreign|ambiguous`,
`ALIAS_INDEX` (lowest index whose name is EXACTLY `bind-repeat`, `case $raw in bind-repeat=*`),
`ALIAS_MATCHES`, `FREE_INDEX` (lowest N ≥ 1 absent). Read-only: 3 + N `t show-options` calls, every one
`2>/dev/null`, nothing set or bound. Tests (real private 3.8a server through S2's delegating shim, array state
built per index because `set -s -u command-alias` restores the six defaults): empty → none/free 1; foreign at [5]
with unrelated [1],[3] → foreign, no mutation; two entries → ambiguous whatever the record says; matching record →
owned at the recorded index; record without entry → none; substring/case/no-`=`/empty names → none; sparse
[0],[1],[2],[5] → free 3; a record without its slot proves nothing (foreign). S1/S2's three exact call-sequence assertions gain the scan's calls. 16 → 23 tests.
---

## Goal

**Feature Goal**: SPEC "Registration and parse order" step 3, first half, becomes real code: `bind_repeat.tmux` can
look at the invoking server's `command-alias` array and say exactly whether the `bind-repeat` alias is absent,
ours (proven by the `@_bind_repeat_*` record), someone else's, or duplicated — and which numeric slot is the lowest
free one — without changing anything. P1.M3.T2.S2 then claims the slot and writes the alias + record; S3/S4 build
on the same globals.

**Deliverable**: MODIFY `bind_repeat.tmux` (replace the T2 marker line with the `scan_alias` block under
"Implementation Patterns" verbatim, plus one call and a new S2 marker); MODIFY `tests/test_registration.py`
(add `SCAN_RECORD`, `SCAN_FIELDS`, `SCAN_DUMP`, `OWNED_VALUE`, `array_indices`, `scan_calls`, `ScanCase`,
`ScanTests` ×7; update three existing call-sequence assertions). No README change (no user-facing surface).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 23 tests … OK`
(zero skips); full suite green; `sh -n` + `shellcheck` clean, no directives; S1's bashism grep 0; `ruff check
tests/test_registration.py` clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged; every
Level 4 mutation fails a named test; `git status --porcelain | grep -v '^.. plan/'` shows only
` M bind_repeat.tmux`, ` M tests/test_registration.py`.

## User Persona

**Target User**: the implementing agent; then P1.M3.T2.S2 (consumes `ALIAS_STATE`, `FREE_INDEX`, `ALIAS_INDEX`,
`RECORD_*` at the S2 marker and writes the record with `set -s`, the scope these reads pin), P1.M3.T2.S4 (foreign /
changed / ambiguous diagnostics use `ALIAS_INDEX`, `ALIAS_MATCHES`), P1.M4.T2.S2 (the pre-existing `bind-repeat`
negative fixture reuses `ScanCase.reset`), and end users whose server already carries aliases (six by default!).

**Use Case**: a user loads the plugin on a server that has tmux's six built-in aliases and, perhaps, a leftover or
hand-written `bind-repeat=…` entry. The scan tells the loader what exists (and where a slot is free) so that S2
never overwrites an entry it does not own (BR7/BR8) and S4 can name the offending index.

**User Journey**: (1) tmux runs `bind_repeat.tmux` → (2) S1 resolves dir/socket, S2's gate passes → (3) the scan
reads the listing, the record and every raw value → (4) `ALIAS_STATE`/`ALIAS_INDEX`/`ALIAS_MATCHES`/`FREE_INDEX`
are set in the same shell → (5) S2's code at the marker decides (none → claim `FREE_INDEX`; owned → idempotent;
foreign/ambiguous → refuse, preserve). Nothing is visible to the user in this item.

**Pain Points Addressed**: substring matching (`bind-repeat-x` hijacked), unconditional `[100]` slots (SPEC forbids),
trust in the tmux-quoted listing text (quotes are only added when needed), unscoped record reads, "empty array"
fixtures that silently contain six defaults.

## Why

- **Business value**: BR7 ("Preserve unrelated aliases") and BR8 ("Do not … silently hijack another alias … a
  pre-existing `bind-repeat`") rest on a correct classification before any write; G9 defines ownership as
  "name `bind-repeat` ∧ raw value == recorded value" and "lowest N ≥ 1 absent" — this item implements exactly that.
- **Integration**: consumes `t()`, `SOCKET`, the gate's guarantee that `show-options -s command-alias` works; precedes
  T2.S2 (claim/write), T2.S3 (concurrency), T2.S4 (reload/foreign). Tests reuse S2's `RegistrationCase`
  (server + delegating shim + spaced checkout), `gate_calls`, `read_log`, S1's `SH`, and the DUMP pattern.
- **Problems solved**: one auditable read-only scan; a deterministic call sequence the tests can pin; fixtures that
  build array state regardless of tmux's built-in defaults.

## What

1. **Input**: `t`, `SOCKET` from S1; the server passed S2's gate (so `command-alias` is an array option).
2. **Logic**: `scan_alias` as written below; called once, after `check_capabilities`, before the S2 marker.
   | Server state | `ALIAS_STATE` | `ALIAS_INDEX` | `ALIAS_MATCHES` | `FREE_INDEX` |
   | --- | --- | --- | --- | --- |
   | no entry named `bind-repeat` (incl. empty array) | `none` | `` | `` | lowest N ≥ 1 absent (1 when empty) |
   | one `bind-repeat=` entry whose raw value == `@_bind_repeat_alias` AND `@_bind_repeat_slot` nonempty | `owned` | that index | that index | lowest absent |
   | one `bind-repeat=` entry, no record or a different recorded value | `foreign` | that index | that index | lowest absent |
   | two or more `bind-repeat=` entries (whatever the record says) | `ambiguous` | lowest match | all matches, ascending | lowest absent |
   Names are compared completely and case-sensitively: only `raw` starting with `bind-repeat=` counts
   (`bind-repeat-x=`, `xbind-repeat=`, `Bind-Repeat=`, a bare `bind-repeat` without `=`, `=x`, `''` never match).
   The record alone (entry gone) never yields `owned`; a record without its slot proves nothing (`foreign`).
   `RECORD_ALIAS`/`RECORD_SLOT` echo the record (`''` when unset).
3. **Output**: the six globals above, in `bind_repeat.tmux`, for P1.M3.T2.S2/S4. Exit 0, no output on success.
4. **Docs**: none (test infrastructure / internal logic only).
5. **Out of scope**: claiming the slot, writing alias or record (T2.S2), readiness and concurrent initializers
   (T2.S3), reload/foreign/changed error handling and `display-message` mirrors (T2.S4), file loading (T3),
   README (P1.M5.T3.S1).

### Success Criteria

- [ ] Empty array → `none`, `ALIAS_INDEX=''`, `FREE_INDEX=1`; sparse `[0],[1],[2],[5]` → `FREE_INDEX=3`
- [ ] `bind-repeat=display-message nope` at [5] with unrelated [1],[3] (with or without a non-matching record) →
      `foreign`, index 5, matches `5`, free 2; the array listing and `list-keys` are byte-identical before/after
- [ ] Two `bind-repeat=` entries → `ambiguous` (lowest index, both matches) even when one equals the record
- [ ] Matching record (value AND slot) → `owned` at the recorded index; record without its entry → `none`; record without its slot → `foreign`
- [ ] Substring / case / no-`=` / empty names → `none`; six defaults on a fresh server → 9 scan calls, free 6
- [ ] Every call of a successful load is exactly `gate_calls(socket) + scan_calls(socket, <indices of this server>)`;
      every argv begins `-N -S <owned socket>`; only `show-options` after the gate; explicit recipe still silent
- [ ] `sh -n`, shellcheck (no directives), bashism grep 0; brharness untouched; 23 tests, 0 skips; no README change

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete shell block, the complete new test code, the exact edits to three existing assertions, every
verified tmux fact the assertions rest on (notes §1, reproduced in Gotchas), the S1/S2 contracts (`t`, `fail`,
GateCase/`gate_calls`, RegistrationCase/`install_shim`/`self.shim`), the fixture hazard (`-u` restores defaults),
and mutations that prove the tests bite.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: bind_repeat.tmux   (S1 + S2 landed: last line is "# P1.M3.T2: alias ownership and slot management go here (after the gate; use t for every server call).")
  why: REPLACE that marker line with the block under "Implementation Patterns" verbatim (function + call + new marker).
  gotcha: set -u is active (S1); fail()/t() exist; S1's BASHISMS regex scans this file: no local/[[/eval/declare/read -a/${x//}.
- file: tests/test_registration.py   (S2 landed: 16 tests; GateCase with GATE_SHIM and answers/, gate_calls(), READ_ONLY,
       RegistrationCase with install_shim(version=None) delegating -V/show-options/display-message/run-shell on the owned
       socket to the real tmux, self.shim path, self.log, calls(), keys(), assert_only_invoking_socket(); GateLoadTests)
  why: MODIFY per the exact code below: add constants/helpers after gate_calls; append ScanCase + ScanTests before
       `if __name__`; update THREE assertions (two ContextTests call sequences, one GateLoadTests sequence).
  gotcha: `AdapterCase.setUp` prepends the shim dir to ws.env PATH in place; RegistrationCase builds its own env —
       ScanCase re-prepends `os.path.dirname(self.shim)` to a FRESH `ws.env` copy for the dot-sourced run.
- file: plan/001_fdc5bc2c748f/P1M3T1S2/PRP.md   ("Integration Points", "Implementation Patterns": gate_calls, GATE_SHIM, install_shim)
  why: the contract this item builds on. If S2's landed code differs in names (e.g. no `self.shim`), adapt to the
       landed file — preflight prints the relevant lines.
- file: plan/001_fdc5bc2c748f/P1M3T1S1/PRP.md   ("Implementation Patterns": DUMP pattern, read_log, RegistrationCase)
  why: the EXIT-trap dump idiom (`sh -c 'trap … 0; . "$0"' entry`) is reused for the scan's globals.
- file: plan/001_fdc5bc2c748f/P1M3T2S1/research/notes.md   (verified facts §1, decisions §2, spec drift §3, hazards §4)
  why: every assertion traces to a row; probe_alias_array.sh/.log and probe_record_scope.sh/.log reproduce them.
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§4 "Alias → helper argument protocol")
  why: "show-options -s command-alias prints command-alias[N] "value" with values tmux-quoted … Comparisons must use
       the raw value from show-options -sv" — the rule this item implements.
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md   (G9)
  why: ownership = name bind-repeat ∧ raw value == recorded value; free slot = lowest N ≥ 1 absent; no unconditional [100].
- file: SPEC.md line 58   ("Record ownership in a namespaced private server option (@_bind_repeat_*)")
  why: the record is a SERVER option → read with `show-options -sv`, never `-gv` (see drift note in the result).
- file: tests/brharness.py   (Server.run(*args, check=True) → CompletedProcess, text stdout; snapshot("keys"); md5 acbb3dbe685c8906cfe919110b13e748)
  why: fixtures set the array through srv.run("set", "-s", …) — the real tmux, not the shim; DO NOT EDIT.
- url: https://man.openbsd.org/tmux.1#show-options
  why: "-s server options; -v show only the value; an array option is shown as name[index]". Verified: an emptied
       array prints the bare name; -sv on an absent index prints an empty line, rc 0.
  critical: `show-options -gv @name` reads GLOBAL SESSION options and answers "invalid option" for a server-scoped
       @option (rc 1, stderr) — the record must be read with -sv.
- url: https://man.openbsd.org/tmux.1#set-options
  why: "-u unsets"; for `command-alias` (a non-empty default array) `-u` RESTORES the six defaults — fixtures must
       unset per index; `set -s command-alias[N] value` sets any N ≥ 0.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sed.html#tag_20_116_13_03
  why: `-n` (no default print), `-E` ERE, `s/…/…/p` print-only-on-match — the index extraction; `LC_ALL=C` for [0-9].
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_06_03  (case) and …#tag_18_06_04 (for)
  why: `case $raw in bind-repeat=*)` is the complete-name rule (prefix `bind-repeat=`: the name, then `=`);
       `for n in $list` field-splits a space-separated list (shellcheck emits no SC2086 in sh mode — verified).
- url: https://www.shellcheck.net/wiki/SC2034  and  https://www.shellcheck.net/wiki/SC2154
  why: shellcheck flags assigned-but-never-read variables; here every one is READ in the script (ALIAS_INDEX is the
       first-match test, RECORD_SLOT the owned test, ALIAS_STATE the `case` after the call) — no directives needed.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh -> bash, Python 3.14, shellcheck 0.12.0, unittest, ruff)
bind_repeat.tmux          # S1 (dir/socket/fail/t) + S2 (MIN_SUPPORTED, gate_fail, check_capabilities); LAST LINE = the T2 marker
tests/
  brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT (Workspace, Server.run/snapshot/load_entrypoint)
  test_adapter.py         # SHIM, AdapterCase (unchanged)
  test_registration.py    # S1 + S2: EntryFileTests, ContextTests(GateCase), RegistrationCase(install_shim), LoadTests, GateTests, GateLoadTests — 16 tests
  … other suites untouched
README.md                 # S1 "Loading", S2 "Supported tmux" paragraphs; unchanged by this item
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: scan_alias (read-only) + call; ends with "# P1.M3.T2.S2: … go here."
tests/test_registration.py   # MODIFIED: SCAN_* constants, OWNED_VALUE, array_indices, scan_calls, ScanCase, ScanTests ×7; 3 assertions updated (23 tests)
everything else           # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: a fresh 3.8a server has SIX default aliases at [0]..[5] (split-pane, splitp, server-info, info,
#   choose-window, choose-session). "Empty array" must be BUILT: `set -s -u 'command-alias[N]'` for every listed
#   index. `set -s -u command-alias` does NOT empty it — it restores the defaults. An emptied array lists as the
#   single bare line `command-alias` (no index) → the sed yields no indices → FREE_INDEX 1. Fresh server: FREE_INDEX 6.
# CRITICAL: the ownership record is a SERVER option (SPEC step 3). `show-options -gv @x` → "invalid option: @x",
#   rc 1, even when `set -s @x v` was done. Read with `show-options -sv`. Unset → "invalid option" on STDERR
#   (expected on first install) → every scan read is `2>/dev/null`, or the explicit recipe stops being silent.
# CRITICAL: the listing quotes values only when needed (`split-pane=split-window` is unquoted, `"info=… -JT"` is).
#   Never derive a name or value from the listing text — only the index; the value comes from -sv (byte-identical).
# CRITICAL: `-sv 'command-alias[N]'` on an absent index prints an empty line, rc 0 (not an error); an empty-valued
#   entry is indistinguishable from an absent one by -sv. Both classify as "no alias" (name ''). The index list
#   comes from the listing (an empty-valued [6] still occupies slot 6).
# CRITICAL: tmux resolves two aliases with the same name by LOWEST index (verified: [5] helper, [7] other → [5] ran).
#   The scan reports `ambiguous` whatever the record says; S4 refuses either way (SPEC: preserve and skip the file).
# CRITICAL: alias names are case-sensitive in tmux (`Bind-Repeat` ran as its own alias). Exact case match only.
# CRITICAL: never run the entry with the agent's own TMUX (names the live server). Server tests = private brharness
#   server, shim first on PATH; direct tests only with S2's scripted shim (answers `show-options` → empty list).
# CRITICAL: S2's server-side shim delegates ONLY -V/show-options/display-message/run-shell on the owned socket to the
#   real tmux; the scan uses `show-options` only, so it needs no shim change. A stray `set` in the scan is caught by
#   the exact call-sequence assertion (nothing is delegated) and by "listing unchanged".
# GOTCHA: `for n in $alias_indices` unquoted is the POSIX idiom; sed guarantees digits only (no globbing possible);
#   shellcheck in sh mode emits no SC2086 for it (verified). No `set -f`, no IFS changes needed.
# GOTCHA: `$(…)` strips trailing newlines: an alias value ending in '\n' would compare unequal to its record written
#   the same way only if the paths differed — both go through the same strip, so the compare is consistent.
# GOTCHA: the shim log accumulates within a test: `n = len(self.calls())` before the run, slice after.
# GOTCHA: dash is not installed: POSIX by inspection (sh -n, shellcheck, BASHISMS). Never create tests/__init__.py.
# GOTCHA: never %-format Python strings containing `${…%%…}` or `%s\0`; SCAN_DUMP uses concatenation only.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — what this item adds (the contract T2.S2/S3/S4 consume)
scan_alias                      # read-only: 3 + N `t show-options` calls; sets the six globals below and nothing else
ALIAS_STATE=none|owned|foreign|ambiguous
ALIAS_INDEX=N                   # lowest array index whose raw value starts with "bind-repeat=" ; '' when none
ALIAS_MATCHES="N N …"           # every such index, ascending (space-separated); '' when none
FREE_INDEX=N                    # lowest N >= 1 absent from the listing's index set
RECORD_ALIAS, RECORD_SLOT       # show-options -sv @_bind_repeat_alias / @_bind_repeat_slot ; '' when unset or empty
                                # owned requires both: the record is a pair (S2 writes both in one command list); a half record proves nothing
```

```python
# tests/test_registration.py
SCAN_RECORD, SCAN_FIELDS        # ("@_bind_repeat_alias", "@_bind_repeat_slot"); ("state","index","free","record_alias","record_slot","matches")
SCAN_DUMP                       # sh -c string: trap prints the six globals at exit, then dot-sources "$0" (the entry)
OWNED_VALUE                     # a realistic alias value with spaces, quotes, #{q:…} — the owned fixture
array_indices(listing) -> [int] # the same prefix the entry's sed reads, for fixtures and expected sequences
scan_calls(socket, indices)     # the exact argv lists of one scan (listing, two record reads, one -sv per index)
ScanCase(RegistrationCase)      # listing(), reset(aliases, record), scan() -> dict of the dumped globals
ScanTests(ScanCase) ×7          # the contract table
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/'
        # EXPECTED: clean. Anything else → STOP and report (another item is still landing).
  - RUN: tail -1 bind_repeat.tmux; grep -c 'def test_' tests/test_registration.py; md5sum tests/brharness.py
        # "# P1.M3.T2: alias ownership and slot management go here (after the gate; use t for every server call)." ; 16 ; acbb3dbe685c8906cfe919110b13e748
        # If the last line is still the S2 marker or the count is 10 → STOP: P1.M3.T1.S2 has not landed.
  - RUN: grep -nE 'def gate_calls|def assert_gate_only|def assert_calls|self\.shim =|def install_shim|gate_calls\(socket\)' tests/test_registration.py
        # the names the edits below refer to; adapt to the landed names if S2 differed (the PRP text is the fallback)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3      # OK before you start (baseline)

Task 1: MODIFY bind_repeat.tmux — replace the T2 marker line with the block under "Implementation Patterns" verbatim
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # "clean" only; no findings, no directives
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'      # only TMUX_BIN=tmux and t()
  - RUN: tail -1 bind_repeat.tmux     # "# P1.M3.T2.S2: encode the helper path; claim the slot; write the alias and the ownership record go here."

Task 2: MODIFY tests/test_registration.py — (a) constants/helpers after gate_calls; (b) three assertion updates;
        (c) ScanCase + ScanTests before `if __name__ == "__main__":` (all code under "Implementation Patterns")
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 23 "test_… ok", "Ran 23 tests", "OK", no "skipped"
        # a failure here is a bug in the TEST or the copy — never "fix" brharness.py, S1/S2's unrelated tests, or the adapter

Task 3: VALIDATE — Levels 1–4 below, then the Final Validation Checklist; report the drift note in the result.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux: REPLACES the line "# P1.M3.T2: alias ownership and slot management go here (after the gate; use t for every server call)." ----
# P1.M3.T2.S1: scan and classify the server's command-alias array against our ownership record. Read-only.
scan_alias() {
    # Sets, for the slot logic that follows:
    #   ALIAS_STATE   none | owned | foreign | ambiguous
    #   ALIAS_INDEX   the lowest array index whose alias name is exactly "bind-repeat" ('' when none)
    #   ALIAS_MATCHES every such index, ascending, space-separated ('' when none)
    #   FREE_INDEX    the lowest N >= 1 that is absent from the array
    #   RECORD_ALIAS, RECORD_SLOT   our recorded ownership value and slot ('' when unset or empty)
    # Ownership (G9): name "bind-repeat" AND raw value == @_bind_repeat_alias, with a recorded slot. The record alone proves nothing.
    # The listing is read for its indices only: its values are tmux-quoted only when needed. Raw values come from -sv.
    alias_list=$(t show-options -s command-alias 2>/dev/null) || alias_list=''
    alias_indices=$(printf '%s\n' "$alias_list" | LC_ALL=C sed -nE 's/^command-alias\[([0-9]+)\] .*/\1/p' | tr '\n' ' ')
    # The record is a server option (SPEC step 3): -sv, never -gv; an unset one answers "invalid option" (expected at first install).
    RECORD_ALIAS=$(t show-options -sv @_bind_repeat_alias 2>/dev/null) || RECORD_ALIAS=''
    RECORD_SLOT=$(t show-options -sv @_bind_repeat_slot 2>/dev/null) || RECORD_SLOT=''
    ALIAS_STATE=none
    ALIAS_INDEX=''
    ALIAS_MATCHES=''
    for alias_n in $alias_indices; do
        alias_raw=$(t show-options -sv "command-alias[$alias_n]" 2>/dev/null) || alias_raw=''
        case $alias_raw in
            bind-repeat=*) ;;             # the complete name, then '=': bind-repeat-x=, xbind-repeat=, Bind-Repeat=, a bare bind-repeat are not ours
            *) continue ;;
        esac
        if [ -z "$ALIAS_INDEX" ]; then
            ALIAS_INDEX=$alias_n
            if [ "$alias_raw" = "$RECORD_ALIAS" ] && [ -n "$RECORD_SLOT" ]; then
                ALIAS_STATE=owned        # the record is the pair (value, slot); an empty or half record never matches
            else
                ALIAS_STATE=foreign
            fi
        else
            ALIAS_STATE=ambiguous        # a second bind-repeat entry (tmux would run the lowest); we touch neither
        fi
        ALIAS_MATCHES="${ALIAS_MATCHES:+$ALIAS_MATCHES }$alias_n"
    done
    FREE_INDEX=1
    while :; do
        case " $alias_indices " in
            *" $FREE_INDEX "*) FREE_INDEX=$((FREE_INDEX + 1)) ;;
            *) break ;;
        esac
    done
}

scan_alias

# The slot logic that follows relies on a known state; anything else is a bug, so stop before anything is written.
case $ALIAS_STATE in
    none|owned|foreign|ambiguous) ;;
    *) fail "internal error: unexpected alias state '$ALIAS_STATE'" ;;
esac

# P1.M3.T2.S2: encode the helper path; claim the slot; write the alias and the ownership record go here.
```

**Why this shape**: the sed pass turns the listing into a plain space-separated list with no shell parsing of
values and no globbing risk (digits only); `case … bind-repeat=*` is the exact-name rule; the `-sv` reads make
every comparison byte-exact; `2>/dev/null` keeps the "silent on success" invariant that S1's explicit-recipe test
enforces; every call is a `t` call, so S1's "never a default server" oracle stays complete. 3 + N calls
(9 on a fresh server), at load time only.

```python
# ---- tests/test_registration.py: exact changes ----
# (a) docstring: append
P1.M3.T2.S1 adds scan_alias after the gate: the listing's indices (one sed pass), the ownership record
(show-options -sv, a server option), one raw -sv per index, then ALIAS_STATE/ALIAS_INDEX/ALIAS_MATCHES/FREE_INDEX.
Read-only; the exact call sequence of a successful load is gate_calls + scan_calls. Fixtures unset every listed
index first because `set -s -u command-alias` restores tmux's six built-in aliases.

# (b) after gate_calls(): constants and helpers
SCAN_RECORD = ("@_bind_repeat_alias", "@_bind_repeat_slot")   # the ownership record: SERVER options (SPEC step 3)
SCAN_FIELDS = ("state", "index", "free", "record_alias", "record_slot", "matches")
# Dot-sources the entry (S1's DUMP pattern): at shell exit, even after the entry's own exit, prints the scan's globals.
SCAN_DUMP = ('trap \'printf "%s\\n" "${ALIAS_STATE-}" "${ALIAS_INDEX-}" "${FREE_INDEX-}" '
             '"${RECORD_ALIAS-}" "${RECORD_SLOT-}" "${ALIAS_MATCHES-}"\' 0; . "$0"')
OWNED_VALUE = 'bind-repeat=run-shell -E "sh /p a/h.sh s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"'


def array_indices(listing):
    """Indices present in a `show-options -s command-alias` listing: the same prefix the entry's sed reads."""
    return [int(m) for m in re.findall(r"(?m)^command-alias\[(\d+)\] ", listing)]


def scan_calls(socket, indices):
    """scan_alias's exact server calls: the listing, the two record reads, then one -sv per array index (listing order)."""
    head = ["-N", "-S", socket, "show-options"]
    reads = [head + ["-s", "command-alias"], head + ["-sv", "@_bind_repeat_alias"], head + ["-sv", "@_bind_repeat_slot"]]
    return reads + [head + ["-sv", "command-alias[%d]" % n] for n in indices]

# (c) three existing assertions: a successful load/call sequence is now the gate's calls FOLLOWED by the scan's.
#   ContextTests.test_a_valid_triple_is_accepted_silently_and_names_only_that_socket:
self.assert_calls(gate_calls(socket) + scan_calls(socket, []))   # GATE_SHIM answers show-options with nothing: an empty array
#   ContextTests.test_resolution_uses_the_executable_not_cwd_and_the_socket_before_the_first_comma:
self.assertEqual(self.tmux_argv(), gate_calls(socket) + scan_calls(socket, []) + [["-N", "-S", socket] + PROBE])
#   GateLoadTests: keep assert_gate_only for the refusal test; the passing test uses this instead:
    def assert_load_calls(self, calls):
        """A successful load is exactly the gate's five read-only calls followed by the scan's (listing, two record reads,
        one -sv per index present on THIS server), all naming the owned socket, nothing mutating."""
        indices = array_indices(self.srv.run("show-options", "-s", "command-alias").stdout)
        self.assertEqual(calls, gate_calls(self.ws.socket_path) + scan_calls(self.ws.socket_path, indices))
#   and in test_the_real_server_at_the_floor_passes_the_gate_through_both_recipes:
            self.assert_load_calls(self.calls()[n:])   # was assert_gate_only

# (d) new suites, appended before `if __name__ == "__main__":`
class ScanCase(RegistrationCase):
    """The private server with its command-alias array and ownership record set EXPLICITLY through srv.run (the real
    tmux, not the shim), and the entry dot-sourced so the scan's globals can be read back."""

    def listing(self):
        return self.srv.run("show-options", "-s", "command-alias").stdout

    def reset(self, aliases=None, record=None):
        """aliases: {index: raw value}; record: (alias value, slot) or None. Unsets every listed index first
        (`set -s -u command-alias` would restore the six 3.8a defaults), then applies the scenario."""
        for n in array_indices(self.listing()):
            self.srv.run("set", "-s", "-u", "command-alias[%d]" % n)
        for n, value in sorted((aliases or {}).items()):
            self.srv.run("set", "-s", "command-alias[%d]" % n, value)
        for name in SCAN_RECORD:   # unset of an unset option: rc 1 "invalid option", harmless
            self.srv.run("set", "-s", "-u", name, check=False)
        if record is not None:
            self.srv.run("set", "-s", SCAN_RECORD[0], record[0])
            self.srv.run("set", "-s", SCAN_RECORD[1], str(record[1]))

    def scan(self):
        """Runs the checkout's entry against the owned server (delegating shim first on PATH, as for the server's jobs)
        and returns the dumped globals. Asserts: exit 0, silent, keys and array byte-identical, and the exact
        read-only call sequence gate + scan for the indices this server had."""
        socket = self.ws.socket_path
        before_keys, before_listing = self.keys(), self.listing()
        indices = array_indices(before_listing)
        n = len(self.calls())
        env = dict(self.ws.env, TMUX=socket + ",1,0")
        env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
        proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout, brharness.ENTRY_POINT)],
                              env=env, cwd="/", capture_output=True, timeout=30)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
        lines = proc.stdout.decode("utf-8", "surrogateescape").splitlines()
        self.assertEqual(len(lines), len(SCAN_FIELDS), lines)
        self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, indices))
        self.assertEqual(self.listing(), before_listing)   # the scan mutated nothing (a stray set is also caught above)
        self.assertEqual(self.keys(), before_keys)
        return dict(zip(SCAN_FIELDS, lines))


class ScanTests(ScanCase):
    NONE = {"state": "none", "index": "", "record_alias": "", "record_slot": "", "matches": ""}

    def test_empty_array_is_none_with_free_slot_1(self):
        self.reset()
        self.assertEqual(array_indices(self.listing()), [])   # the fixture really is empty (tmux lists a bare "command-alias")
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))

    def test_foreign_alias_among_unrelated_aliases_is_foreign_and_changes_nothing(self):
        aliases = {1: "splitp=split-window", 3: "info=show-messages -JT", 5: "bind-repeat=display-message nope"}
        self.reset(aliases)
        self.assertEqual(self.scan(), {"state": "foreign", "index": "5", "free": "2", "record_alias": "", "record_slot": "", "matches": "5"})
        self.reset(aliases, record=(OWNED_VALUE, 5))   # a record that does not match the entry: still foreign, never hijacked
        self.assertEqual(self.scan(), {"state": "foreign", "index": "5", "free": "2", "record_alias": OWNED_VALUE, "record_slot": "5", "matches": "5"})

    def test_two_bind_repeat_entries_are_ambiguous_whatever_the_record_says(self):
        self.reset({2: "bind-repeat=display-message one", 4: "bind-repeat=display-message two"})
        self.assertEqual(self.scan(), {"state": "ambiguous", "index": "2", "free": "1", "record_alias": "", "record_slot": "", "matches": "2 4"})
        self.reset({2: OWNED_VALUE, 4: "bind-repeat=display-message two"}, record=(OWNED_VALUE, 2))
        self.assertEqual(self.scan(), {"state": "ambiguous", "index": "2", "free": "1", "record_alias": OWNED_VALUE, "record_slot": "2", "matches": "2 4"})

    def test_matching_record_is_owned_at_the_recorded_index(self):
        self.reset({6: OWNED_VALUE}, record=(OWNED_VALUE, 6))
        self.assertEqual(self.scan(), {"state": "owned", "index": "6", "free": "1", "record_alias": OWNED_VALUE, "record_slot": "6", "matches": "6"})
        self.reset({6: OWNED_VALUE}, record=(OWNED_VALUE, ""))   # a record without its slot proves nothing: foreign, never hijacked
        self.assertEqual(self.scan(), {"state": "foreign", "index": "6", "free": "1", "record_alias": OWNED_VALUE, "record_slot": "", "matches": "6"})
        self.reset({1: "splitp=split-window", 3: "info=show-messages -JT", 6: OWNED_VALUE}, record=(OWNED_VALUE, 6))
        self.assertEqual(self.scan(), {"state": "owned", "index": "6", "free": "2", "record_alias": OWNED_VALUE, "record_slot": "6", "matches": "6"})

    def test_a_record_without_its_array_entry_is_not_ownership(self):
        self.reset(record=(OWNED_VALUE, 3))
        self.assertEqual(self.scan(), dict(self.NONE, record_alias=OWNED_VALUE, record_slot="3", free="1"))

    def test_only_the_complete_name_matches(self):
        self.reset({1: "bind-repeat-x=display-message a", 2: "xbind-repeat=display-message b",
                    3: "Bind-Repeat=display-message c", 4: "bind-repeat", 5: "=display-message d", 6: ""})
        self.assertEqual(self.scan(), dict(self.NONE, free="7"))   # every index 1..6 is occupied, none is ours

    def test_free_index_is_the_lowest_absent_slot_from_one(self):
        self.reset({0: "z=display-message", 1: "a=display-message", 2: "b=display-message", 5: "c=display-message"})
        self.assertEqual(self.scan(), dict(self.NONE, free="3"))   # index 0 occupied is irrelevant: 1,2,5 taken → 3
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # scan_alias block replaces the T2 marker; `scan_alias` runs once after the gate
  - contract: "ALIAS_STATE=none|owned|foreign|ambiguous; ALIAS_INDEX (lowest bind-repeat= index or ''); ALIAS_MATCHES; FREE_INDEX (lowest N>=1 absent); RECORD_ALIAS, RECORD_SLOT (from show-options -sv); owned <=> raw == RECORD_ALIAS and RECORD_SLOT nonempty (the record is a pair)"
  - contract: "P1.M3.T2.S2 inserts its code at '# P1.M3.T2.S2: … go here.' and writes the record with set -s (the -sv reads here pin that scope)"
  - contract: "the scan is read-only: 3 + N `t show-options` calls, all 2>/dev/null; no set-option, no bind-key, no display-message"
TESTS (consumed by P1.M3.T2.S3/S4, P1.M4.T2.S2):
  - importable: "ScanCase (reset(aliases, record) builds array state on a private server; scan() -> dict of globals with the call-sequence/no-mutation oracle), array_indices, scan_calls, OWNED_VALUE, SCAN_RECORD, SCAN_FIELDS"
  - note: "expected call sequences are derived from the LIVE listing, never hard-coded: tmux's built-in aliases differ by version"
  - note: "assert_load_calls is the sequence oracle for a successful load; S2/S3/S4 extend it by appending their own expected calls (set-option …), not by weakening it"
NO CHANGE: scripts/bind-repeat.sh, tests/brharness.py, tests/test_adapter.py (imported only), README.md, PRD.md, SPEC.md
```

## Validation Loop

The pipeline declares no checks of its own (no `.prd/checks.json`): the gates below ARE the item's required gates,
and the implementing agent runs Levels 1–2 in the foreground while iterating.

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean        # "clean" only; no findings, no directives
grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'        # only the TMUX_BIN=tmux line and t()
grep -cE '\bset-option\b|\bset -[sg]|\bbind-key\b|display-message' <(sed -n '/^scan_alias()/,/^}/p' bind_repeat.tmux)   # 0: read-only
ls -l bind_repeat.tmux | cut -c1-10 && tail -1 bind_repeat.tmux            # -rwxr-xr-x ; the S2 marker
ruff check tests/test_registration.py                                     # All checks passed!
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# Expected: 23 "test_… ok" (S1 10 + S2 6 + ScanTests 7), "Ran 23 tests", "OK", no "skipped". Run three times (no flake expected).
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3
# Expected: OK, zero skips; every sibling count unchanged + registration 23.
```

### Level 3: Integration Testing (System Validation)

```bash
# The ScanTests and the updated GateLoadTests ARE the integration run (real 3.8a, both recipes, spaced checkout, delegating shim).
# Manual echo of the scan's inputs on a THROWAWAY server (never the live one; no -N on the spawn):
D=$(mktemp -d); printf 'set -g default-shell /bin/sh\n' >"$D/c"
env -u TMUX -u TMUX_PANE HOME="$D" tmux -S "$D/s" -f "$D/c" new-session -d -s p 'sleep 60'
env -u TMUX -u TMUX_PANE HOME="$D" tmux -N -S "$D/s" show-options -s command-alias            # six default lines
env -u TMUX -u TMUX_PANE HOME="$D" tmux -N -S "$D/s" show-options -sv @_bind_repeat_alias; echo "rc=$?"   # invalid option, rc 1 (unset record)
env -u TMUX -u TMUX_PANE HOME="$D" tmux -N -S "$D/s" kill-session -t p; rm -rf "$D"
# Expected: the facts in Gotchas, reproduced. NEVER run the entry with your own environment's TMUX.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail the named tests)

```bash
S=$(mktemp -d) && git ls-files -z | xargs -0 -I{} cp --parents {} "$S"/ 2>/dev/null; cp bind_repeat.tmux "$S"/; cp tests/test_registration.py "$S"/tests/
# (a) substring match:      sed -i 's/bind-repeat=\*) ;;/*bind-repeat=*) ;;/' "$S"/bind_repeat.tmux   -> test_only_the_complete_name_matches
# (b) name without '=':     replace the case with: case ${alias_raw%%=*} in bind-repeat) ;; *) continue ;; esac   -> test_only_the_complete_name_matches ([4] 'bind-repeat')
# (c) FREE_INDEX from 0:    sed -i 's/^    FREE_INDEX=1$/    FREE_INDEX=0/' "$S"/bind_repeat.tmux   -> empty, foreign, owned tests ('0' vs '1')
# (d) record read with -gv: sed -i 's/show-options -sv @_bind_repeat_alias/show-options -gv @_bind_repeat_alias/' "$S"/bind_repeat.tmux  -> owned tests (foreign instead) + call sequences
# (e) owned for any entry:  sed -i 's/if \[ "$alias_raw" = "$RECORD_ALIAS" \] && \[ -n "$RECORD_SLOT" \]; then/if true; then/' "$S"/bind_repeat.tmux
#                                 -> test_foreign_alias_among_unrelated_aliases_is_foreign_and_changes_nothing (both subcases) and
#                                    test_matching_record_is_owned_at_the_recorded_index (half-record subcase) fail with state 'owned'
# (f) no ambiguous branch:  sed -i 's/ALIAS_STATE=ambiguous/:/' "$S"/bind_repeat.tmux   -> ambiguous tests (state stays owned/foreign)
# (g) sed prefix broken:    sed -i 's/\[0-9\]+/[a-z]+/' "$S"/bind_repeat.tmux   -> every ScanTests call sequence (no indices)
# (h) a write in the scan:  sed -i 's/^    ALIAS_STATE=none$/    t set -s @probe 1; ALIAS_STATE=none/' "$S"/bind_repeat.tmux   -> call sequences (set is not delegated)
# (j) half record accepted:  sed -i 's/ \&\& \[ -n "$RECORD_SLOT" \]//' "$S"/bind_repeat.tmux   -> test_matching_record_is_owned… (third subcase: owned instead of foreign)
# (i) stderr leak:          sed -i 's/show-options -sv @_bind_repeat_alias 2>\/dev\/null/show-options -sv @_bind_repeat_alias/' "$S"/bind_repeat.tmux   -> test_explicit_recipe_is_silent… + ScanTests (stderr)
# Expected: every mutation fails at least its named test; the unmodified tree passes all 23. Run each mutant: cd "$S" && python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean (no directives), bashism grep 0, no `set`/`bind`/`display-message` inside `scan_alias`, mode 0755, S2 marker is the last line
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 23 tests … OK` ×3, zero skips
- [ ] Full suite OK, zero skips; `ruff check tests/test_registration.py` clean; `md5sum tests/brharness.py` unchanged
- [ ] `git status --porcelain | grep -v '^.. plan/'` shows exactly ` M bind_repeat.tmux`, ` M tests/test_registration.py`

### Feature Validation

- [ ] Every "What" table row holds on the real server: none/empty (free 1), foreign [5] among [1],[3] (free 2, no mutation), ambiguous (lowest index, all matches), owned at the recorded index, record-without-entry → none
- [ ] Complete-name rule: `bind-repeat-x=`, `xbind-repeat=`, `Bind-Repeat=`, bare `bind-repeat`, `=x`, `''` → none; sparse `[0],[1],[2],[5]` → free 3
- [ ] Both README recipes: silent, keys unchanged, calls == gate + scan for this server's indices; refusal path unchanged
- [ ] Explicit recipe still silent (the unset-record "invalid option" line is suppressed)

### Code Quality Validation

- [ ] No edit to brharness.py, the adapter, sibling tests or README; S1/S2 helpers reused (`gate_calls`, `SH`, `self.shim`, `calls()`, `keys()`), nothing copied
- [ ] No arrays, `local`, `[[`, `eval`, `set -f`, IFS changes; every server call through `t`; expected sequences derived from the live listing
- [ ] Record reads use `-sv` (server scope) — the scope P1.M3.T2.S2 must write with `set -s`

### Documentation & Deployment

- [ ] Report in the result: the drift note (item text says `-gv`; SPEC step 3 says server option; this item reads `-sv` and the tests pin it) and the contracts for S2/S4 (globals, `assert_load_calls` extension rule)
- [ ] No PRD/SPEC change needed; no README change in this item

---

## Anti-Patterns to Avoid

- ❌ Don't match names by substring, case-insensitively, or without the `=`; don't trust the listing's value text
- ❌ Don't read the record with `-gv`/`-v` (session scope) or without `2>/dev/null`; don't fail when the record is unset — that is the first install
- ❌ Don't use bash arrays, `read -a`, `local`, `[[`, `eval`, `set -f`/IFS tricks; don't call `tmux` outside `t()`
- ❌ Don't write anything in the scan (no `set-option`, no `display-message`); don't hard-code the six default aliases or FREE_INDEX 6 in tests
- ❌ Don't "clear" fixtures with `set -s -u command-alias` (restores defaults); don't run the entry with your own `TMUX`
- ❌ Don't edit brharness.py, the adapter or sibling tests to make this pass; don't weaken S1's socket oracle or S2's refusal assertions

---

**Confidence Score**: 8/10 — every tmux fact is probed on the real 3.8a server, the shell and test code are complete, and the three assertion updates are pinned to S2's PRP contract (the one residual risk is S2 landing with different helper names, which Task 0 detects and the text tells the implementer how to absorb).
