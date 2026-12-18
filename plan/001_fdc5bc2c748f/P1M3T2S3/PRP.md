---
name: "PRP P1.M3.T2.S3 — Readiness option and concurrent-initializer safety (bind_repeat.tmux, tests/test_registration.py, README.md)"
description: |
Builds on the landed S2 claim (alias at a free/owned slot, record pair, rollback). The claim becomes ONE tmux command list
— `set-option -s command-alias[N] V ';' set-option -s @_bind_repeat_alias V ';' set-option -s @_bind_repeat_slot N ';' set-option
-s @bind-repeat-ready 1` — issued by one client so the alias, its ownership record and the readiness flag land together (SPEC step 3,
G9). A new `confirm_alias` reads all four back byte for byte (a list stops at its first failing command, probed); any mismatch or
refused list → `rollback_fail` (slot restored/removed, readiness cleared with `set-option -s -u`, exit 1). An unchanged owned
reload only READS readiness and restores it if a failed init cleared it (BR7: no set-option on a healthy reload). A foreign or
ambiguous `bind-repeat` clears OUR readiness and touches nothing else. Tests: S2's oracle is reshaped (`write_calls` = list +
`confirm_calls`), GATE_SHIM gains per-option `-sv` answers, `install_shim(refuse=…, corrupt=…)`, `ScanCase.ready()`, reset also
clears readiness, and ReadyTests ×3 (two SIMULTANEOUS `run-shell -b` loads → exactly one entry, one slot, ready 1, no sleeps;
readiness restored on an unchanged reload; a lying read-back rolls back and clears). 32 → 35 tests. README gains the
`@bind-repeat-ready` public-interface row (signals registration, not file success).
---

## Goal

**Feature Goal**: After the gate and the scan, every successful load of `bind_repeat.tmux` leaves the server in a state other
configurations can rely on: `@bind-repeat-ready` is `1` **iff this installation's `bind-repeat` alias is installed and confirmed**
(raw value, record pair, readiness all read back), and it is unset whenever the alias is not usable — refused, foreign, ambiguous,
rolled back. Readiness is set in the same tmux command list as the alias and the record, so two initializers running at the same
time cannot leave an alias without its record or lose a registration between the steps.

**Deliverable**: MODIFY `bind_repeat.tmux` (replace everything from the line `rollback_fail() {` to the end of file with the block
under "Implementation Patterns": S3 helpers, the reshaped `rollback_fail`/`write_alias`, the state case; new last line = the T3
marker); MODIFY `tests/test_registration.py` (constants, GATE_SHIM, `install_shim`, `ScanCase`, two `ContextTests`, one
`GateLoadTests` sequence, three `WriteTests` bodies, new `ReadyTests` ×3 → 35 tests); MODIFY `README.md` (one new
`## Public interface` section with the `@bind-repeat-ready` row, nothing else — the release rewrite is P1.M5.T3.S1).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 35 tests … OK` ×3, zero
skips; full suite green; `sh -n` + `shellcheck` clean (no directives), bashism grep 0; `ruff check tests/test_registration.py`
clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged; `grep -c '@bind-repeat-ready' README.md` ≥ 1; every
Level 4 mutation fails its named test; `git status --porcelain | grep -v '^.. plan/'` shows only ` M bind_repeat.tmux`,
` M tests/test_registration.py`, ` M README.md`.

## User Persona

**Target User**: the implementing agent; then P1.M3.T3 (reads/clears nothing of readiness on file errors — G1 — and appends at the
new marker), P1.M3.T2.S4 (foreign/changed diagnostics reuse `clear_ready`, `ALIAS_MATCHES`, `corrupt=`), P1.M4.T2.S1/S2/S3 (cold
start asserts `ready == 1`; a pre-existing `bind-repeat` leaves it unset; the concurrency row), and end users who guard a
post-TPM `source-file` on `@bind-repeat-ready`.

**Use Case**: TPM and a hand-written `run-shell '…/bind_repeat.tmux'` both load the plugin during one `tmux.conf` parse (or two
tmux clients reload at once). Both jobs scan the array as `none`, both claim the lowest free slot; the server receives each claim
as one unit. Afterwards: one `bind-repeat=` entry, one record pair, `@bind-repeat-ready 1`, no output. If the second job finds
the first's alias unchanged, it writes nothing. A config whose `bind-repeat` was replaced by another plugin finds readiness
unset (never a stale `1` pointing at someone else's alias).

**User Journey**: (1) tmux runs `bind_repeat.tmux` → (2) gate, scan (S1) → (3) S2's path check and `ALIAS_VALUE` → (4) **this
item**: `write_alias` = one command list (alias + record + ready) → `confirm_alias` (4 reads) → success, silent; or
rollback + `clear_ready` + gate_fail → (5) a reload of an unchanged owned alias: one alias read + one readiness read, no write
→ (6) T3 sources the declarations file only after this point; readiness stays whatever this item left.

**Pain Points Addressed**: a consumer sourcing a declarations file against an alias that is not there (stale `1` after a failed
or replaced install); a half-installed alias (present, unrecorded → "foreign" at the next load with no remedy) when a list stops
midway; an interleaved second initializer finding the alias without its record; a `1` that means "the file ran" instead of "the
alias works".

## Why

- **Business value**: SPEC step 5 ("Confirm registration and set readiness"), Public interface row (`@bind-repeat-ready`: `1`
  only when this installation's alias is usable; signals registration, not file success), G1 (file errors never clear it; cleared
  only when the alias itself cannot be confirmed), G9 (compare+set as one tmux command list), BR7 (idempotent reload), BR8
  (never silently hijack; clear message + remedy).
- **Integration**: consumes `t`, `gate_fail`, `PLUGIN_DIR`, `ALIAS_STATE`/`ALIAS_INDEX`/`FREE_INDEX` (S1), `ALIAS_VALUE`,
  `write_alias`'s callers and `rollback_fail`'s messages (S2). Produces: `@bind-repeat-ready` (server user option) for T3
  (never cleared by file errors), P1.M4.T2.S3 (concurrency assertion) and the README; `clear_ready`, `confirm_calls`,
  `install_shim(refuse=, corrupt=)`, `ScanCase.ready()` for S4/T3/M4 tests.
- **Problems solved**: the readiness contradiction (G1) resolved as "alias usability only"; the two-write race (G9) closed by
  the single command list; the partial-list hazard (probed: a list stops at its first failing command) closed by the read-back.

## What

1. **Input**: S2's outputs (`ALIAS_VALUE`, the state case calling `write_alias SLOT PREVIOUS`, `rollback_fail PROBLEM`) and the
   landed S1 scan globals.
2. **Logic**:
   | Step | Behavior |
   | --- | --- |
   | claim (`none`, or `owned` with a stale value) | ONE `t` invocation: `set-option -s "command-alias[SLOT]" "$ALIAS_VALUE" ';' set-option -s @_bind_repeat_alias "$ALIAS_VALUE" ';' set-option -s @_bind_repeat_slot "$SLOT" ';' set-option -s @bind-repeat-ready 1`. Non-zero → `rollback_fail "cannot install the command alias at command-alias[SLOT] (tmux exit N)"`. Then `confirm_alias SLOT`: `-sv` reads of `command-alias[SLOT]` (== ALIAS_VALUE), `@_bind_repeat_alias` (== ALIAS_VALUE), `@_bind_repeat_slot` (== SLOT), `@bind-repeat-ready` (== 1); each mismatch → `rollback_fail "… does not read back as written"` / `"@bind-repeat-ready does not read back as 1 for command-alias[SLOT]"`. |
   | unchanged owned reload | `ensure_ready`: one `show-options -sv @bind-repeat-ready`; `set-option -s @bind-repeat-ready 1` ONLY when it is not already `1` (failure → gate_fail). No other write (BR7). |
   | `rollback_fail PROBLEM` | S2's body (restore PREVIOUS / `set-option -s -u command-alias[SLOT]`, build `write_note`) **+ `clear_ready`** before `gate_fail "$1; $write_note"`. Record never rolled back (S1: it proves nothing without its entry). |
   | `foreign` / `ambiguous` | `clear_ready` then S2's gate_fail (array and record untouched). Readiness is OUR option; our alias is not usable, so it must not say `1`. |
   | `clear_ready` | `t set-option -s -u @bind-repeat-ready 2>/dev/null \|\| :` (unset of an unset option succeeds — probed). Never called for declarations-file errors (T3, G1). |
3. **Output**: `@bind-repeat-ready` == `1` (server option) after every successful load; unset after every refusal in or after
   the claim; exit 0, no output on success; the exact call sequences in the table above.
4. **Docs**: README `## Public interface` table, one row for `@bind-repeat-ready` (what it signals, what it does not, how to
   read it). T3 adds `@bind-repeat-file` there later.
5. **Out of scope**: declarations file and its error semantics (T3, incl. "file errors never clear readiness" — only the
   comment here), richer foreign/changed/ambiguous diagnostics (S4), packaging/output discipline (T4), README release rewrite
   (P1.M5.T3.S1), removing the design-stage banner.

### Success Criteria

- [ ] `none` → one command list (alias + record + ready) + four confirm reads; `show-options -sv @bind-repeat-ready` == `1`; record == (value, slot)
- [ ] `owned` + unchanged, ready already `1` → gate + scan + ONE alias read + ONE ready read, no `set-option`; three loads identical (BR7)
- [ ] `owned` + unchanged, ready unset (a failed earlier init) → the same reads + ONE `set-option -s @bind-repeat-ready 1`; nothing else written
- [ ] `owned` + stale → list at `ALIAS_INDEX` (never `FREE_INDEX`) with the old value as rollback target; ready `1`
- [ ] `foreign` / `ambiguous` with ready `1` left by an earlier install → exit 1, FOREIGN line on stderr and in the message line, ready unset, array and record byte-identical
- [ ] refused list (shim exits 1 before tmux) → slot restored/removed, ready unset, `cannot install … ; command-alias[N] was removed again|was restored`, exit 1
- [ ] a lying read-back (shim answers the ready / record-slot read with something else) → rollback, ready unset, named message, exit 1; listing back to before
- [ ] two SIMULTANEOUS `run-shell -b` loads (one command list, two jobs), three rounds, no sleeps → exactly one `bind-repeat=` entry, one record pair, ready `1`, every logged call names the owned socket
- [ ] README has the `@bind-repeat-ready` row; 35 tests, 0 skips; brharness untouched

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete replacement shell block, every Python change relative to S2's PRP text (the contract that is landing in
parallel), the probed tmux facts behind each assertion, the README row text, and mutations that prove the tests bite. S2's
PRP is quoted where this item reshapes it; if S2 landed with different names, preflight prints them and the PRP text is the
fallback — never edit brharness.py, the adapter or a sibling suite.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/P1M3T2S2/PRP.md   (the CONTRACT landing in parallel: ALIAS_VALUE, rollback_fail, write_alias, the state case, write_calls, ScanCase.scan oracle, WriteTests (×9 as landed), install_shim(refuse=))
  why: this item replaces `rollback_fail`/`write_alias` (one command list + confirm) and the shape of `write_calls`; every S2 test assertion that changes is spelled out below
  gotcha: S2 writes the record as TWO set-option calls and leaves readiness to this item; S2's `install_shim(refuse=)` guards `${6-}` (first command's option) — useless against a list; replaced here by a "$*" match
- file: plan/001_fdc5bc2c748f/P1M3T2S1/PRP.md   (scan globals, scan_calls, SCAN_RECORD, SCAN_DUMP, "the record alone proves nothing")
  why: unchanged; the oracle extends gate_calls + scan_calls exactly
- file: plan/001_fdc5bc2c748f/P1M3T2S3/research/notes.md + probe_ready.sh/.log   (six probed facts; the decisions behind the block)
  why: every assertion traces to a row; reproduce with `sh plan/001_fdc5bc2c748f/P1M3T2S3/research/probe_ready.sh`
- file: bind_repeat.tmux   (T1.S1 dir/socket/fail/t, T1.S2 gate_fail, T2.S1 scan_alias; S2 appends its block ending with "# P1.M3.T2.S3: readiness option and concurrent-initializer safety go here.")
  why: after S2 lands, the file ends with rollback_fail, write_alias, the state case, that marker. This item replaces from `rollback_fail() {` to EOF
  gotcha: set -u; S1's BASHISMS regex scans this file: no local/[[/eval/declare/read -a/${x//}; every server call through t()
- file: tests/test_registration.py   (32 tests after S2 — EntryFileTests 1, LoadTests 3, GateTests 4, ContextTests 6, GateLoadTests 2, ScanTests 7, WriteTests 9: GATE_SHIM scripted answers, RegistrationCase.install_shim, ScanCase.reset/scan, GateLoadTests, ContextTests, WriteTests)
  why: MODIFY per the exact code below; S2's helpers (`alias_value`, `write_calls`, `ScanCase.raw_values/record`, `MIRROR`, `FOREIGN`) are reused, never copied
  gotcha: the shim log accumulates within a test (`n = len(self.calls())` before, slice after); the server's jobs also use the shim (PATH) — the concurrency test relies on it
- file: SPEC.md   lines 46 (Public interface: `@bind-repeat-ready` row), 58 (step 3: "Serialize concurrent initializers or use an atomic in-server check"), 66 (step 5: "Confirm registration and set readiness")
  why: the requirement this item implements; do NOT edit SPEC.md
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md   G1 (readiness = alias usability only; file errors never clear it), G9 (record contents; compare+set as one command list)
  why: the resolved semantics the README row states
- file: tests/brharness.py   (Server.run(*args, check=True) → CompletedProcess, no restriction on -b; Workspace.checkout(name); ws.path(); wait_until(predicate, timeout); ENTRY_POINT; md5 acbb3dbe685c8906cfe919110b13e748)
  why: fixtures and polling; DO NOT EDIT
- file: README.md   (design-stage README: `# tmux-bind-repeat`, one `## Troubleshooting` section at the end)
  why: add `## Public interface` immediately BEFORE `## Troubleshooting`; keep everything else, banner included
- url: https://man.openbsd.org/tmux.1#set-options
  why: "-s server option; -u unsets a option, existing or not; a command list is `cmd ; cmd` (the separator as its own argv element when passed from the shell)". Verified: list as argv executes as a unit; stops at its first failing command.
- url: https://man.openbsd.org/tmux.1#show-options
  why: "-v value only; -s server scope". An unset user option answers `invalid option` on stderr, exit 1 → optional reads use `2>/dev/null || x=''`.
- url: https://man.openbsd.org/tmux.1#run-shell
  why: "-b background; jobs get TMUX in their environment (the entry resolves the socket from it); without -b the queue waits" — the concurrency test uses two `-b` jobs from ONE command list and a marker file, never a sleep.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_06_05   (field splitting) and #tag_18_09 (exit status)
  why: `';'` is one literal argv element; `$?` inside `"… (tmux exit $?)"` is the failed call's status (expanded before the function runs).
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh -> bash, Python 3.14, shellcheck 0.12.0, unittest, ruff)
bind_repeat.tmux          # S1 of T1 + T1.S2 gate + T2.S1 scan_alias + (S2, landing in parallel) path check, ALIAS_VALUE, rollback_fail, write_alias, state case, S3 marker
scripts/bind-repeat.sh    # the adapter (P1.M2) — DO NOT EDIT
tests/
  brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT
  test_registration.py    # 32 tests after S2 (EntryFileTests 1, LoadTests 3, GateTests 4, ContextTests 6, GateLoadTests 2, ScanTests 7, WriteTests 9)
  … other suites untouched
README.md                 # design-stage; no options table yet
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: READY, clear_ready, ensure_ready, confirm_alias; rollback_fail (+clear_ready); write_alias (ONE list + confirm); case (ensure_ready / clear_ready); last line = T3 marker
tests/test_registration.py   # MODIFIED: READY/confirm_calls/write_calls/GATE_SHIM; install_shim(refuse=, corrupt=); ScanCase.ready/reset/scan; ContextTests answers; GateLoadTests; WriteTests: 3 bodies edited per (g), the other 6 reshape automatically through write_calls(); ReadyTests ×3 (35 tests)
README.md                 # MODIFIED: `## Public interface` table with the `@bind-repeat-ready` row (before `## Troubleshooting`)
everything else           # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: a tmux command list STOPS at its first failing command (probed: alias written, record and readiness NOT, rc 1).
#   So the list's exit status proves nothing about the later options: confirm_alias reads all four back; any failure after
#   the alias write goes through rollback_fail (restore/remove the slot, clear readiness).
# CRITICAL: `set-option -s -u` on a never-set option or a free array index succeeds (probed, rc 0). clear_ready and the
#   "was removed again" rollback are safe even when the refused list never reached tmux.
# CRITICAL: the record AND readiness are SERVER options: write with `set-option -s`, read with `show-options -sv` (S1 reads
#   the record with -sv; SPEC calls @bind-repeat-ready a "Server user option"). The item text's `-g`/`-gu` is drift: report it.
# CRITICAL: the list separator must be its own argv element: `';'` quoted in sh. `t … ';' set-option …` passes it through
#   the shim (which execs the real tmux with "$@") and tmux runs the four commands as one client invocation.
# CRITICAL: the shim logs ONE line per invocation (NUL-separated argv): a command list is ONE log line containing ";".
#   write_calls() is therefore [list] + confirm_calls(); the old four-call shape is gone.
# CRITICAL: `install_shim(refuse=NAME)` must match the WHOLE invocation (`" $* "`), not `${6-}`: the record/ready names sit
#   after the first `;`. The rollback calls never contain the record names. Do not refuse `@bind-repeat-ready` itself
#   (clear_ready would be refused too).
# CRITICAL: GATE_SHIM (scripted tests) answers every `show-options` from answers/<cmd>.out. S2 stores ALIAS_VALUE there, so
#   the alias and record-alias reads pass but the slot and ready reads need per-option answers: this item makes the shim
#   answer `-sv NAME` from answers/show-optionsNAME.out when present (fallback unchanged, so GateTests are untouched).
# CRITICAL: S1's scan reads the record BEFORE the write; with the slot answered "1" and no bind-repeat entry the state is
#   still `none` ("the record alone proves nothing") — so ContextTests may script the confirm answers up front.
# GOTCHA: readiness is cleared on the foreign/ambiguous path too — the array and the record stay byte-identical (S2's
#   assertions), only OUR option changes. Pre-set ready=1 in that test to prove the clear.
# GOTCHA: `$(…)` strips trailing newlines: "1\n" reads back as "1". An unset option answers "invalid option" (rc 1) -> 2>/dev/null.
# GOTCHA: zsh startup on this host takes 2-4 s (G18 test polls up to 10 s) — unrelated to this item; no new flake expected.
# GOTCHA: never %-format Python strings containing '${…}' or '#{'; build expected argv by concatenation. Never create tests/__init__.py.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — the contract after this item
READY=@bind-repeat-ready            # server user option; '1' iff this installation's alias is confirmed; unset otherwise
# claim (none | owned+stale):  t set-option -s command-alias[SLOT] V ';' set-option -s @_bind_repeat_alias V ';'
#                              set-option -s @_bind_repeat_slot SLOT ';' set-option -s @bind-repeat-ready 1
#                              then 4 reads: command-alias[SLOT], @_bind_repeat_alias, @_bind_repeat_slot, @bind-repeat-ready
# owned + unchanged:            1 read (alias) + 1 read (ready) [+ set-option -s @bind-repeat-ready 1 only when missing]
# foreign | ambiguous:          clear_ready ; display-message -l ; stderr ; exit 1
# any failure after the alias write: restore/remove slot ; clear_ready ; display-message -l ; stderr ; exit 1
```

```python
# tests/test_registration.py
READY = "@bind-repeat-ready"
CLEAR_READY                            # ["set-option", "-s", "-u", READY] — the entry's readiness clear (one t call)
confirm_calls(socket, slot)            # the four -sv reads of confirm_alias
write_calls(socket, slot, value)       # [the ONE command list] + confirm_calls(socket, slot)
RegistrationCase.install_shim(version=None, refuse=None, corrupt=None)
ScanCase.ready()                       # '' or '1' (the real tmux, not the shim); reset() also unsets READY
ReadyTests(ScanCase) ×3
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/' && tail -1 bind_repeat.tmux
        # EXPECTED: S2 landed: " M bind_repeat.tmux", " M tests/test_registration.py"; last line is the S3 marker. If S2 is NOT in the tree
        # (no rollback_fail/write_alias in bind_repeat.tmux), STOP and report — this item builds on S2's block and cannot precede it.
  - RUN: grep -nE '^rollback_fail\(\)|^write_alias\(\)|^case \$ALIAS_STATE|^class (ScanCase|GateLoadTests|ContextTests|WriteTests)|    def (install_shim|reset|scan|test_three_loads|test_foreign_and|test_a_failed_record|test_the_real_server_at_the_floor|test_a_valid_triple|dump)\(' bind_repeat.tmux tests/test_registration.py
        # the anchors the edits below refer to; adapt names to the landed ones if they differ
  - RUN: grep -c 'def test_' tests/test_registration.py; md5sum tests/brharness.py; python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3
        # 32 ; acbb3dbe685c8906cfe919110b13e748 ; OK before you start  (32 and `^class WriteTests` present; otherwise STOP and report)

Task 1: MODIFY bind_repeat.tmux — replace from the line `rollback_fail() {` through the end of file with the block under "Implementation Patterns" (sh)
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # "clean" only; no findings, no directives
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'      # only TMUX_BIN=tmux and t()
  - RUN: tail -1 bind_repeat.tmux     # "# P1.M3.T3.S1: read and validate @bind-repeat-file; load it and report failures go here."

Task 2: MODIFY tests/test_registration.py — (a) constants + write_calls; (b) GATE_SHIM; (c) install_shim; (d) ScanCase; (e) ContextTests;
        (f) GateLoadTests; (g) WriteTests edits; (h) ReadyTests before `if __name__ == "__main__":` (all code below)
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 35 "test_… ok", "Ran 35 tests", "OK", no "skipped"

Task 3: MODIFY README.md — insert the "Public interface" section (text below) immediately before `## Troubleshooting`
  - RUN: grep -n '^## ' README.md; grep -c '@bind-repeat-ready' README.md     # Public interface precedes Troubleshooting; ≥ 1

Task 4: VALIDATE — Levels 1–4, then the Final Validation Checklist; report the drift notes (-g vs -s; record never rolled back) in the result.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux: REPLACES from `rollback_fail() {` to the end of file (S2's ALIAS_VALUE line and the path refusals above it stay) ----
# P1.M3.T2.S3: readiness and concurrent-initializer safety.
# @bind-repeat-ready (server user option) is 1 ONLY while this installation's alias is confirmed usable: set in the SAME
# command list as the alias and the record (one client, one list: a competing initializer sees all or nothing — SPEC step 3,
# G9), read back with everything else, and cleared whenever the alias cannot be confirmed. Declarations-file errors
# (P1.M3.T3) never clear it (G1).
READY=@bind-repeat-ready

clear_ready() {
    # Unsetting an unset option succeeds (probed), so this is safe on every path.
    t set-option -s -u "$READY" 2>/dev/null || :
}

ensure_ready() {
    # An owned, unchanged alias writes nothing on reload (BR7) — except restoring readiness a failed init cleared.
    ready_current=$(t show-options -sv "$READY" 2>/dev/null) || ready_current=''
    [ "$ready_current" = 1 ] || t set-option -s "$READY" 1 || \
        gate_fail "cannot set $READY (tmux exit $?)"
}

confirm_alias() {
    # confirm_alias SLOT -> every artifact of the claim reads back byte for byte. A command list stops at its first
    # failing command (probed: alias written, later options not), so the list's exit status proves nothing by itself.
    confirm_back=$(t show-options -sv "command-alias[$1]" 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = "$ALIAS_VALUE" ] || \
        rollback_fail "the command alias at command-alias[$1] does not read back as written"
    confirm_back=$(t show-options -sv @_bind_repeat_alias 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = "$ALIAS_VALUE" ] || \
        rollback_fail "the ownership record for command-alias[$1] does not read back as written"
    confirm_back=$(t show-options -sv @_bind_repeat_slot 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = "$1" ] || \
        rollback_fail "the recorded slot for command-alias[$1] does not read back as written"
    confirm_back=$(t show-options -sv "$READY" 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = 1 ] || rollback_fail "$READY does not read back as 1 for command-alias[$1]"
}

rollback_fail() {
    # rollback_fail PROBLEM -> put the slot back the way this run found it (write_before, or nothing when it was
    # free), clear readiness (the alias is gone or not ours to use), then refuse the way the gate does. Safe even when
    # the refused list never reached tmux: unsetting a free index or an unset option succeeds. The record is not touched:
    # without its entry it proves nothing (S1).
    if [ -n "$write_before" ]; then
        if t set-option -s "command-alias[$write_slot]" "$write_before"; then
            write_note="command-alias[$write_slot] was restored"
        else
            write_note="restoring command-alias[$write_slot] FAILED; inspect 'tmux show-options -sv command-alias[$write_slot]'"
        fi
    else
        if t set-option -s -u "command-alias[$write_slot]" 2>/dev/null; then
            write_note="command-alias[$write_slot] was removed again"
        else
            write_note="removing command-alias[$write_slot] FAILED; inspect 'tmux show-options -sv command-alias[$write_slot]'"
        fi
    fi
    clear_ready
    gate_fail "$1; $write_note"
}

write_alias() {
    # write_alias SLOT PREVIOUS -> the alias value at SLOT (free, or ours already) with the ownership record and
    # readiness, as ONE command list: the server runs a list from one client as a unit, so a concurrent initializer never
    # finds or leaves the alias without its record, and two initializers of one checkout write identical bytes to the
    # identical slot (probed: 12 racing jobs, one entry). Then the read-back.
    write_slot=$1
    write_before=$2
    t set-option -s "command-alias[$write_slot]" "$ALIAS_VALUE" ';' \
        set-option -s @_bind_repeat_alias "$ALIAS_VALUE" ';' \
        set-option -s @_bind_repeat_slot "$write_slot" ';' \
        set-option -s "$READY" 1 || \
        rollback_fail "cannot install the command alias at command-alias[$write_slot] (tmux exit $?)"
    confirm_alias "$write_slot"
}

case $ALIAS_STATE in
    none)
        write_alias "$FREE_INDEX" '' ;;
    owned)
        # Ours already: the slot stays where it is. Only a stale value (the checkout moved, the template changed) is
        # rewritten, in place — never at FREE_INDEX — with the old value as the rollback target. An unchanged reload
        # writes nothing (BR7) except restoring a readiness a failed init cleared.
        alias_current=$(t show-options -sv "command-alias[$ALIAS_INDEX]" 2>/dev/null) || alias_current=''
        if [ "$alias_current" = "$ALIAS_VALUE" ]; then
            ensure_ready
        else
            write_alias "$ALIAS_INDEX" "$alias_current"
        fi ;;
    foreign|ambiguous)
        # Not ours to touch: not with a record that does not match, not when tmux would run the lowest of two. Our own
        # alias is not usable, so our readiness goes with it; the array and the record stay as they are.
        clear_ready
        gate_fail "command alias bind-repeat is owned by another configuration; remove it or rename yours" ;;
esac

# P1.M3.T3.S1: read and validate @bind-repeat-file; load it and report failures go here.
```

**Why this shape**: functions are defined before the `case` runs (sh resolves a function at call time; `READY` is set before any
call); every server call is a `t` call; a claim is exactly one log line (the list) plus four reads; the only paths that write
readiness are the list and `ensure_ready`; every path that ends in `gate_fail` after the alias write clears readiness first,
and the mirror stays the last call.

```python
# ---- tests/test_registration.py: exact changes ----
# (a) constants/helpers after scan_calls(): replace S2's write_calls with
READY = "@bind-repeat-ready"
CLEAR_READY = ["set-option", "-s", "-u", READY]   # what clear_ready issues (one t call)


def confirm_calls(socket, slot):
    """confirm_alias's exact reads, in order: the alias, the record pair, readiness."""
    head = ["-N", "-S", socket]
    return [head + ["show-options", "-sv", "command-alias[%d]" % slot],
            head + ["show-options", "-sv", SCAN_RECORD[0]],
            head + ["show-options", "-sv", SCAN_RECORD[1]],
            head + ["show-options", "-sv", READY]]


def write_calls(socket, slot, value):
    """The entry's claim: ONE command list (alias, record, readiness — one client, one log line) then the read-backs."""
    head = ["-N", "-S", socket]
    return [head + ["set-option", "-s", "command-alias[%d]" % slot, value, ";",
                    "set-option", "-s", SCAN_RECORD[0], value, ";",
                    "set-option", "-s", SCAN_RECORD[1], str(slot), ";",
                    "set-option", "-s", READY, "1"]] + confirm_calls(socket, slot)

# (b) GATE_SHIM: per-option -sv answers (fallback to <cmd>.out, so GateTests/LoadTests are unaffected)
GATE_SHIM = ('#!/bin/sh\n'
             '{{ printf \'%s\\0\' "$@"; printf \'\\n\'; }} >> "{log}"\n'
             'cmd=${{4-}}\n'
             'out="{answers}/$cmd.out"\n'
             '[ "${{5-}}" != "-sv" ] || [ ! -f "{answers}/$cmd${{6-}}.out" ] || out="{answers}/$cmd${{6-}}.out"\n'
             '[ ! -f "$out" ] || [ "${{5-}}" = "-l" ] || printf \'%s\\n\' "$(cat "$out")"\n'
             '[ ! -f "{answers}/$cmd.rc" ] || exit "$(cat "{answers}/$cmd.rc")"\n'
             'exit 0\n')

# (c) RegistrationCase.install_shim (replaces S2's)
    def install_shim(self, version=None, refuse=None, corrupt=None):
        """Server-side shim. version=None: delegate ONLY the listed command words (DELEGATED) issued with
        -N -S <owned socket> to the real tmux; a version string: answer -V with `tmux <version>`, nothing else.
        refuse: an option name — any invocation whose argv contains it is logged and exits 1 without reaching tmux
        (a refused claim: the whole command list). corrupt: an option name — `show-options -sv NAME` is logged and
        answered 'stale' without reaching tmux (a read-back that does not match). Everything is logged."""
        prefix = ['#!/bin/sh\n', '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "' + self.log + '"\n']
        if version is None:
            owned = '"-N -S ' + self.ws.socket_path + ' %s"'
            pattern = "|".join(owned % word for word in DELEGATED)
            guard = ""
            if refuse is not None:
                guard += 'case " $* " in *" ' + shlex.quote(refuse) + ' "*) exit 1 ;; esac; '
            if corrupt is not None:
                guard += 'case "${5-} ${6-}" in "-sv ' + shlex.quote(corrupt) + '") printf \'stale\\n\'; exit 0 ;; esac; '
            lines = prefix + ['case "$1 $2 $3 $4" in "-N -S ' + self.ws.socket_path + ' -V"|' + pattern
                              + ') ' + guard + 'exec ' + self.real_tmux + ' "$@" ;; esac\n', 'exit 0\n']
        else:
            lines = prefix + ['case " $* " in *" -V "*) printf \'tmux %s\\n\' ' + shlex.quote(version) + ' ;; esac\n',
                              'exit 0\n']
        with open(self.shim, "w", encoding="utf-8") as handle:
            handle.write("".join(lines))
        os.chmod(self.shim, 0o755)

# (d) ScanCase
    def ready(self):
        """'' or '1': readiness as the entry's reads see it (the real tmux, not the shim)."""
        return self.srv.run("show-options", "-sv", READY, check=False).stdout.rstrip("\n")

    def reset(self, aliases=None, record=None):          # S1's body, plus ONE line before `if record is not None:`
        ...
        for name in SCAN_RECORD:
            self.srv.run("set", "-s", "-u", name, check=False)
        self.srv.run("set", "-s", "-u", READY, check=False)   # readiness is this item's to reset too
        if record is not None:
            ...

    def scan(self):                                       # S2's oracle with the readiness branches
        """… (S2's docstring) … and readiness: '1' after every successful load (written with the claim, or restored when a
        failed init had cleared it, or already there), unset after a refusal; the exact call sequence."""
        socket = self.ws.socket_path
        value = alias_value(self.helper())
        before_keys, before_raw, before_record, before_ready = self.keys(), self.raw_values(), self.record(), self.ready()
        indices = array_indices(self.listing())
        n = len(self.calls())
        env = dict(self.ws.env, TMUX=socket + ",1,0")
        env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
        proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout_dir or self.checkout, brharness.ENTRY_POINT)],
                              env=env, cwd="/", capture_output=True, timeout=30)
        lines = proc.stdout.decode("utf-8", "surrogateescape").splitlines()
        self.assertEqual(len(lines), len(SCAN_FIELDS), lines)
        result = dict(zip(SCAN_FIELDS, lines))
        head = ["-N", "-S", socket]
        expected = gate_calls(socket) + scan_calls(socket, indices)
        slot = None
        if result["state"] in ("foreign", "ambiguous"):
            self.assertEqual((proc.returncode, proc.stderr), (1, FOREIGN.encode("utf-8")), proc.stdout)
            expected += [head + CLEAR_READY, head + MIRROR]            # our alias is not usable: readiness goes
        else:
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
            if result["state"] == "owned":
                expected.append(head + ["show-options", "-sv", "command-alias[%s]" % result["index"]])
            if result["state"] == "none" or result["record_alias"] != value:   # nothing ours yet, or a stale value
                slot = int(result["free"] if result["state"] == "none" else result["index"])
                expected += write_calls(socket, slot, value)            # the list + the read-backs
            else:                                                      # unchanged: readiness is read …
                expected.append(head + ["show-options", "-sv", READY])
                if before_ready != "1":                                # … and restored when something cleared it
                    expected.append(head + ["set-option", "-s", READY, "1"])
        self.assertEqual(self.calls()[n:], expected)
        self.assertEqual(self.keys(), before_keys)
        if slot is None:                       # refused, or an unchanged reload: nothing written anywhere
            self.assertEqual(self.raw_values(), before_raw)
            self.assertEqual(self.record(), before_record)
        else:                                  # exactly one slot changed, exactly to our value; the record is the pair
            self.assertEqual(self.raw_values(), dict(before_raw, **{slot: value}))
            self.assertEqual(self.record(), (value, str(slot)))
        self.assertEqual(self.ready(), "" if result["state"] in ("foreign", "ambiguous") else "1")
        return result

# (e) ContextTests: wherever S2 writes answers/show-options.out with the alias value BEFORE a run, also write the two
#     per-option answers the confirm reads need (the alias and record-alias reads fall back to show-options.out):
    def answer_confirm(self):                 # GateCase helper
        """What confirm_alias must read back after a claim: the record slot and readiness ('1'). The scan reads the same
        files first — harmless: a record without an entry classifies as none (S1)."""
        for name in (SCAN_RECORD[1], READY):
            with open(os.path.join(self.answers, "show-options" + name + ".out"), "w", encoding="utf-8") as handle:
                handle.write("1\n")
#     test_a_valid_triple_is_accepted_silently_and_names_only_that_socket: call self.answer_confirm() after S2's
#     show-options.out write; assertion: gate_calls(socket) + scan_calls(socket, []) + write_calls(socket, 1, <S2's value>)
#     test_resolution_uses_the_executable_not_cwd_and_the_socket_before_the_first_comma (dump()): same, before the run;
#     assertion: gate_calls(socket) + scan_calls(socket, []) + write_calls(socket, 1, <that value>) + [["-N", "-S", socket] + PROBE]

# (f) GateLoadTests.test_the_real_server_at_the_floor_passes_the_gate_through_both_recipes: the second-load branch becomes
                else:                    # second load: ours, unchanged, ready already 1 -> two reads, nothing written (BR7)
                    reads = [head + ["show-options", "-sv", "command-alias[%d]" % claimed] for head in [["-N", "-S", socket]]]
                    reads.append(["-N", "-S", socket] + ["show-options", "-sv", READY])
                    writes = reads
#         and after the loop:  self.assertEqual(self.srv.run("show-options", "-sv", READY).stdout.rstrip("\n"), "1")

# (g) WriteTests edits (S2's bodies otherwise unchanged)
#     test_three_loads_of_an_owned_alias_write_nothing: inside the loop also self.assertEqual(self.ready(), "1")
#     test_foreign_and_ambiguous_entries_are_refused_and_left_alone: after self.reset(aliases, record):
#         self.srv.run("set", "-s", READY, "1")      # left by an earlier install of ours: must not survive
#         and after the two assertions: self.assertEqual(self.ready(), "")   (scan()'s oracle pins CLEAR_READY + MIRROR)
#     test_a_failed_record_write_rolls_the_alias_back_and_names_the_slot  -> RENAME test_a_refused_claim_rolls_the_slot_
#         back_clears_readiness_and_names_the_slot; body:
    def test_a_refused_claim_rolls_the_slot_back_clears_readiness_and_names_the_slot(self):
        for option in (SCAN_RECORD[0], SCAN_RECORD[1]):
            with self.subTest(option=option):
                self.reset()
                self.install_shim(refuse=option)     # the whole list is logged, exits 1, never reaches tmux
                before = self.listing()
                socket = self.ws.socket_path
                n = len(self.calls())
                env = dict(self.ws.env, TMUX=socket + ",1,0")
                env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
                proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout, brharness.ENTRY_POINT)],
                                      env=env, cwd="/", capture_output=True, timeout=30)
                message = "tmux-bind-repeat: cannot install the command alias at command-alias[1] (tmux exit 1); command-alias[1] was removed again"
                self.assertEqual((proc.returncode, proc.stderr.decode("utf-8")), (1, message + "\n"))
                head = ["-N", "-S", socket]
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, [])
                                 + write_calls(socket, 1, self.value())[:1]            # the list, then the rollback
                                 + [head + ["set-option", "-s", "-u", "command-alias[1]"], head + CLEAR_READY, head + ["display-message", "-l", message]])
                self.assertEqual(self.listing(), before)   # nothing left behind
                self.assertEqual(self.record(), ("", ""))
                self.assertEqual(self.ready(), "")

# (h) new suite, appended before `if __name__ == "__main__":`
class ReadyTests(ScanCase):
    def test_two_simultaneous_loads_leave_one_entry_one_slot_and_readiness(self):
        """P1.M4.T2.S3's row: two initializers of one checkout race (two background jobs from ONE command list, as two
        clients reloading at once would). Outcome, with no sleep: exactly one bind-repeat entry at one slot, the record
        pair, readiness 1, and every logged call names the owned socket."""
        entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
        marker = self.ws.path("loaded")     # each job appends a line AFTER its entry exits (TPM runs it the same way)
        job = "'%s' >/dev/null 2>&1; echo x >> '%s'" % (entry, marker)
        for round in range(3):
            with self.subTest(round=round):
                self.reset()
                socket = self.ws.socket_path
                if os.path.exists(marker):
                    os.unlink(marker)
                self.srv.run("run-shell", "-b", job, ";", "run-shell", "-b", job)
                brharness.wait_until(lambda: os.path.exists(marker) and len(open(marker).read().splitlines()) == 2, timeout=10)
                entries = [line for line in self.listing().splitlines() if "bind-repeat=" in line]
                self.assertEqual(len(entries), 1, self.listing())
                slot = int(re.search(r"command-alias\[(\d+)\]", entries[0]).group(1))
                self.assertEqual(self.raw_values(), {slot: self.value()})
                self.assertEqual(self.record(), (self.value(), str(slot)))
                self.assertEqual(self.ready(), "1")
                for argv in self.calls():
                    self.assertEqual(argv[:3], ["-N", "-S", socket], argv)

    def test_an_unchanged_reload_restores_readiness_a_failed_init_cleared(self):
        self.reset()
        self.scan()                                        # claim: ready 1
        self.srv.run("set", "-s", "-u", READY)             # what a failed (rolled-back) init leaves behind
        listing, raw = self.listing(), self.raw_values()
        result = self.scan()                               # owned, unchanged: alias read + ready read + ONE set-option
        self.assertEqual(result["state"], "owned")
        self.assertEqual(self.ready(), "1")
        self.assertEqual(self.listing(), listing)          # the alias and the record were not rewritten
        self.assertEqual(self.raw_values(), raw)
        self.scan()                                        # and now: two reads, nothing written (the oracle pins it)

    def test_a_read_back_that_does_not_match_rolls_the_alias_back_and_clears_readiness(self):
        """The list runs for real (alias, record, readiness all written); one read lies — as after a list that stopped
        midway (probed). The claim must be undone and readiness cleared, with the slot named."""
        # written: honest reads + the lying read itself (the shim logs it before answering 'stale')
        for option, written, problem in ((READY, 4, "@bind-repeat-ready does not read back as 1 for command-alias[1]"),
                                         (SCAN_RECORD[1], 3, "the recorded slot for command-alias[1] does not read back as written")):
            with self.subTest(option=option):
                self.reset()
                self.install_shim(corrupt=option)         # the list reaches tmux; that one -sv read answers 'stale'
                socket = self.ws.socket_path
                n = len(self.calls())
                env = dict(self.ws.env, TMUX=socket + ",1,0")
                env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
                proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout, brharness.ENTRY_POINT)],
                                      env=env, cwd="/", capture_output=True, timeout=30)
                message = "tmux-bind-repeat: " + problem + "; command-alias[1] was removed again"
                self.assertEqual((proc.returncode, proc.stderr.decode("utf-8")), (1, message + "\n"))
                head = ["-N", "-S", socket]
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, [])
                                 + write_calls(socket, 1, self.value())[:1 + written]   # the list + the reads up to the lie
                                 + [head + ["set-option", "-s", "-u", "command-alias[1]"], head + CLEAR_READY, head + ["display-message", "-l", message]])
                self.assertEqual(self.raw_values(), {})   # the alias is gone again
                self.assertEqual(self.ready(), "")
```

```markdown
<!-- README.md: insert immediately BEFORE the line `## Troubleshooting` -->
## Public interface

| Option | Scope | Meaning |
| --- | --- | --- |
| `@bind-repeat-ready` | server | `1` once this installation's `bind-repeat` command alias is registered on the server and confirmed by reading it back. It signals registration only: not that any key is bound, and not that every line of an optional declarations file succeeded. It is unset when the alias could not be installed, was refused because another configuration owns `bind-repeat`, or was never installed — so a guarded post-TPM `source-file` can rely on it. Read it with `tmux show-options -sv @bind-repeat-ready`.
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # the block above replaces S2's rollback_fail/write_alias/state case; ends with the T3 marker
  - contract: "claim = ONE `t` command list (alias, record alias, record slot, readiness) + 4 `-sv` reads; unchanged owned = alias read + ready read [+ one set-option when readiness was missing]"
  - contract: "every refusal after the alias write: restore/remove slot -> clear_ready -> display-message -l (last call) -> stderr + exit 1; foreign/ambiguous: clear_ready -> gate_fail"
  - contract: "P1.M3.T3 inserts at '# P1.M3.T3.S1: … go here.' — readiness is already 1 there; file errors MUST NOT call clear_ready (G1)"
TESTS (consumed by T3, S4, P1.M4.T2.S1/S2/S3):
  - importable: "READY, CLEAR_READY, confirm_calls(socket, slot), write_calls(socket, slot, value) (list + confirm), install_shim(refuse=, corrupt=), ScanCase.ready()/scan()/reset(), ReadyTests"
  - note: "expected sequences are derived from the LIVE listing and the checkout's real path, never hard-coded"
DOCS:
  - README.md: "`## Public interface` table; T3 appends `@bind-repeat-file`; P1.M5.T3.S1 rewrites the rest"
NO CHANGE: scripts/bind-repeat.sh, tests/brharness.py, tests/test_adapter.py, PRD.md, SPEC.md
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
ls -l bind_repeat.tmux | cut -c1-10 && tail -1 bind_repeat.tmux            # -rwxr-xr-x ; the T3 marker
ruff check tests/test_registration.py                                     # All checks passed!
grep -n '^## ' README.md && grep -c '@bind-repeat-ready' README.md       # Public interface before Troubleshooting ; >= 1
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# Expected: 35 "test_… ok", "Ran 35 tests", "OK", no "skipped". Run three times (no flake expected: the concurrency test polls a marker).
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3
# Expected: OK, zero skips; every sibling count unchanged + registration 35.
```

### Level 3: Integration Testing (System Validation)

```bash
# ReadyTests, the edited WriteTests, GateLoadTests and ContextTests ARE the integration run (real 3.8a, both recipes, two racing
# background jobs, refusal and lying read-backs through the shim onto the real server). Manual echo on a THROWAWAY server:
sh plan/001_fdc5bc2c748f/P1M3T2S3/research/probe_ready.sh    # reproduces the six probed facts (P1..P6)
# Expected: P1/P2 rc=0; P3 rc=0 with all four values; P4 rc=1, alias[8] written, @after NOT written; P5 read rc=1; P6 one entry, ready 1.
# NEVER run the entry with your own environment's TMUX.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail the named tests)

```bash
S=$(mktemp -d) && git ls-files -z | xargs -0 -I{} cp --parents {} "$S"/ 2>/dev/null; cp bind_repeat.tmux "$S"/; cp tests/test_registration.py "$S"/tests/; rm -rf "$S/plan"
# (a) list without readiness: delete the line `set-option -s "$READY" 1 || \` and change the slot line's
#     `';' \` ending to `|| \`   (the list then carries alias + record only; confirm fails on the readiness read)
#     -> every write test (rollback: exit 1 instead of 0) and the concurrency test
# (b) clear_ready is a no-op:  sed -i 's/^    t set-option -s -u \"\$READY\" 2>\/dev\/null || :/    :/' "$S"/bind_repeat.tmux
#     -> refused-claim, lying-read-back and foreign tests (ready must be '')
# (c) readiness cleared AFTER gate_fail (never reached): move `clear_ready` below `gate_fail \"\$1; \$write_note\"` in rollback_fail
#     -> refused-claim and lying-read-back tests (sequence: the mirror is no longer last)
# (d) ensure_ready always writes:  sed -i 's/\[ \"\$ready_current\" = 1 \] || t set-option/if true; then t set-option/' (close the if)
#     -> test_three_loads_of_an_owned_alias_write_nothing, GateLoadTests (sequence)
# (e) confirm without the readiness read: delete the last two lines of confirm_alias
#     -> every write test (confirm_calls shape) + lying-read-back subTest READY
# (f) foreign keeps readiness: delete the `clear_ready` line in the foreign|ambiguous branch
#     -> test_foreign_and_ambiguous_entries_are_refused_and_left_alone (ready '', sequence)
# (g) claim split into S2's four calls: replace the `';' \` continuations so each set-option is its own `t` call
#     -> every write test (write_calls: ONE log line)
# Expected: every mutation fails at least its named test; the unmodified tree passes all 35. Run each: cd "$S" && python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean (no directives), bashism grep 0, mode 0755, the T3 marker is the last line
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 35 tests … OK` ×3, zero skips
- [ ] Full suite OK, zero skips; `ruff check tests/test_registration.py` clean; `md5sum tests/brharness.py` unchanged
- [ ] `git status --porcelain | grep -v '^.. plan/'` shows exactly ` M bind_repeat.tmux`, ` M tests/test_registration.py`, ` M README.md`

### Feature Validation

- [ ] none → one list + four reads, ready `1`; owned unchanged with ready `1` → two reads, no set-option (three loads, both recipes); owned unchanged with ready unset → two reads + one `set-option -s @bind-repeat-ready 1`
- [ ] owned stale → list at `ALIAS_INDEX`, ready `1`; foreign/ambiguous → `CLEAR_READY` + mirror, array/record byte-identical, ready unset
- [ ] refused list → slot removed again (rc 0 on a free index), ready unset, named message; lying read-back (ready / record slot) → rollback + clear, named message
- [ ] two simultaneous `run-shell -b` loads ×3 rounds → exactly one entry, one slot, one record pair, ready `1`, all calls on the owned socket, no sleeps
- [ ] README row states: signals registration; not key bindings; not file success; when unset; how to read

### Code Quality Validation

- [ ] No edit to brharness.py, the adapter, sibling tests, PRD.md or SPEC.md; S1/S2 helpers reused (`t`, `gate_fail`, `rollback_fail`, `alias_value`, `scan_calls`, `MIRROR`), nothing copied
- [ ] No arrays, `local`, `[[`, `eval`, `set -f`, IFS changes; every server call through `t`; the mirror is the last call of every refusal
- [ ] `@bind-repeat-ready` and the record are server options (`-s`/`-sv`) — consistent with SPEC and S1's reads

### Documentation & Deployment

- [ ] Report in the result: drift — the item text says `-g`/`-gu` for readiness and the record alias; SPEC ("Server user option") and S1/S2 use server scope, which this item follows; the record is still never rolled back (S1/S2 decision); T3 must not call `clear_ready` on file errors (G1)
- [ ] README: only the new section; design-stage banner and all other text unchanged

---

## Anti-Patterns to Avoid

- ❌ Don't issue readiness as a separate `set-option` after the alias write — the list is the point (G9); don't trust the list's exit status (it stops midway, probed)
- ❌ Don't write readiness with `-g` or read it with `-gv`; don't roll the record back; don't clear readiness on a declarations-file error (T3)
- ❌ Don't rewrite an unchanged alias or write readiness on a healthy reload (BR7); don't leave a stale `1` on a foreign/ambiguous or rolled-back install
- ❌ Don't test concurrency with sleeps or sequential `run-shell` (synchronous jobs serialize); use two `-b` jobs from one command list and poll a marker
- ❌ Don't weaken S1/S2 oracles — reshape `write_calls` to the list + reads and extend; don't edit brharness.py, the adapter or sibling suites to make this pass
- ❌ Don't rewrite the README (P1.M5.T3.S1) or remove the design-stage banner

---

**Confidence Score**: 8/10 — every tmux behavior the block rests on was probed on the real 3.8a (list as argv, stop-at-first-failure, unset semantics, 12 racing jobs), the S2 contract was read from its PRP (landing in parallel — preflight stops if it is absent), and the shell, Python and README changes are complete. Residual risks: S2's landed test bodies may differ in names from its PRP (preflight prints them; edits are given by rule and code), and the exact interleaving of two racing jobs is nondeterministic — the test asserts the outcome, which the design makes deterministic.
