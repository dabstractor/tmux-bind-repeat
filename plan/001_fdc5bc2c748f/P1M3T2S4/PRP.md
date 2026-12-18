---
name: "PRP P1.M3.T2.S4 — Reload idempotence, foreign and changed alias handling (bind_repeat.tmux, tests/test_registration.py)"
description: |
Builds on the landed S3 block (claim as one command list, confirm_alias, clear_ready, ensure_ready, @bind-repeat-ready).
Adds a fifth alias state, `changed`: S1's scan calls it `foreign`, but the entry sits at OUR recorded slot and the record
has a value — something altered our alias after we installed it (SPEC step 3 "changed owner value is an error: preserve
it"). The `changed` path clears OUR readiness and refuses, naming the slot and a remedy; the array and the record stay
byte for byte and no other slot is claimed (restoring the registered value makes the next load `owned` again). The
`foreign` and `ambiguous` refusals now name their slot(s) too (BR8). Tests (BR7/BR8/BR9 evidence at registration level,
against byte-for-byte `Server.snapshot()` from P1.M1.T1.S4): load ×3 → one `bind-repeat=` entry at the same index,
ready 1, identical snapshot; an occupied candidate slot is skipped and the occupant untouched; a manually changed alias
→ `changed`, preserved, not re-slotted, readiness cleared, restore round-trip; two private servers from one checkout →
independent alias/slot, no cross effect (second_server()/first_server() shim swap). The refusal oracle generalizes to
REFUSALS = foreign | ambiguous | changed with per-state messages. 35 → 39 tests. No README change (report the new
stderr texts for P1.M5.T3.S1).
---

## Goal

**Feature Goal**: Every load of `bind_repeat.tmux` after S3 is **idempotent on a healthy server** (BR7: three loads leave
exactly one `bind-repeat=` entry at the index the first load claimed, one record pair, `@bind-repeat-ready 1`, and a
byte-for-byte identical keymap/alias/option snapshot) and **honest on an unhealthy one** (BR8: a foreign, changed or
ambiguous `bind-repeat` alias is refused with the offending slot(s) and a remedy; only OUR readiness changes; the array,
the record, every binding and every option are preserved byte for byte). "Changed" is a new, distinct state: our alias
by position (the recorded slot) but not by value.

**Deliverable**: MODIFY `bind_repeat.tmux` (the `changed` refinement after `scan_alias`, `changed` in the state-validation
case, and the `foreign|ambiguous)` branch of S3's state `case` split into `changed)` / `ambiguous)` / `foreign)` with
slot-naming messages); MODIFY `tests/test_registration.py` (refusal constants + `refusal()` + `mirror_call()`, the
`ScanCase.scan()` refusal branch, S2/S3's foreign/ambiguous matrix test → five cases incl. `changed`, and a new
`ReloadTests(ScanCase)` ×4 with `second_server()`/`first_server()`). Nothing else.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 39 tests … OK`
×3, zero skips; full suite green; `sh -n` + `shellcheck` clean (no directives); bashism grep 0; `ruff check
tests/test_registration.py` clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged; the T3 marker
is still the last line of `bind_repeat.tmux`; every Level 4 mutation fails its named test; `git status --porcelain | grep
-v '^.. plan/'` shows only ` M bind_repeat.tmux` and ` M tests/test_registration.py` beyond whatever S3 left.

## User Persona

**Target User**: the implementing agent; then P1.M3.T3 (appends at the unchanged T3 marker; file errors must not touch the
`changed` branch or call `clear_ready`), P1.M4.T2.S1/S2/S3 (reuse `second_server()`/`first_server()`, `REFUSALS`,
`refusal()`, the snapshot idiom), P1.M5.T3.S1 (documents the refusal lines), and end users whose `bind-repeat` alias was
taken over or altered by another configuration and need to know **which slot** and **what to do**.

**Use Case**: (1) TPM and a hand-written `run-shell` both load the plugin, and the user reloads twice more: nothing moves.
(2) Another plugin already occupies `command-alias[1]` with `splitp=…`: we claim `[2]` and leave `[1]` alone.
(3) The user (or a tool) ran `set -s command-alias[1] 'bind-repeat=display-message …'` after our load: the next load says
the alias at `command-alias[1]` **changed**, keeps it, clears `@bind-repeat-ready`, and refuses; after the user restores
the registered value the next load is `owned` again, writes nothing but readiness, and proceeds.
(4) Two private servers share one checkout: each registers on its own array at its own slot; a reload or refusal on one
never reaches the other.

**User Journey**: tmux runs `bind_repeat.tmux` → gate, scan (S1) → **`changed` refinement (this item)** → S3's state case:
`none`/`owned` unchanged; `changed)`/`ambiguous)`/`foreign)` → `clear_ready` → `gate_fail "… command-alias[N] …"` → exit 1
with the slot-naming line on stderr and in the message line; the T3 marker follows.

**Pain Points Addressed**: a refusal that says only "owned by another configuration" when the alias is at *our* recorded
slot and we could say "it changed since we registered it — restore it"; a changed alias silently rewritten or re-slotted
to a second entry (tmux would run the lowest); a stale `1` readiness pointing at an altered alias; slot drift on reload;
tests that prove "untouched" only for the alias array, not bindings and options.

## Why

- **Business value**: BR7 ("Reloading unchanged declarations is idempotent … Preserve unrelated aliases, bindings, options
  and hooks"), BR8 ("Give the offending key/table or file and a remedy … Do not … silently hijack another alias"), BR9
  ("Test … two servers"); SPEC step 3 ("A foreign alias named `bind-repeat`, an ambiguous duplicate, or changed owner
  value is an error: preserve it and skip the file"); SPEC fixture row "Ownership and error paths" (occupied candidate
  slot, foreign alias, changed alias, second server, simultaneous reload; unrelated bindings/options byte-for-byte).
- **Integration**: consumes S1's scan globals (`ALIAS_STATE`, `ALIAS_INDEX`, `ALIAS_MATCHES`, `FREE_INDEX`,
  `RECORD_ALIAS`, `RECORD_SLOT`) and S3's block (`clear_ready`, `ensure_ready`, `confirm_alias`, `rollback_fail`,
  `write_alias`, `READY`, the state `case`). Produces: `changed` state + three slot-naming refusal messages; test helpers
  `REFUSALS`, `refusal(result)`, `mirror_call(text)`, `ReloadTests.second_server()/first_server()`,
  `bind_repeat_entries()`; the snapshot-equality idiom for P1.M4.T2.
- **Problems solved**: the S1 classifier cannot tell "someone else's alias" from "our alias, altered" — both are
  `foreign` today; S3's single refusal text names no slot; no test proves bindings/options untouched across refusals or
  independence across two servers.

## What

1. **Input**: the tree after S3 lands (preflight below). S1's `scan_alias` (read-only, unchanged: the refinement is a
   separate step after it, so `scan_calls()` is untouched). S3's `case $ALIAS_STATE in none) … owned) … foreign|ambiguous)`.
2. **Logic**:
   | Step | Behavior |
   | --- | --- |
   | after `scan_alias` | `if [ "$ALIAS_STATE" = foreign ] && [ -n "$RECORD_ALIAS" ] && [ "$ALIAS_INDEX" = "$RECORD_SLOT" ]; then ALIAS_STATE=changed; fi`. A record without a value is no record (S1); an entry elsewhere than the recorded slot is not ours (nothing of ours is left) and stays `foreign`. The validation `case` accepts `changed`. |
   | `changed)` | `clear_ready`; `gate_fail "the command alias at command-alias[$ALIAS_INDEX] changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload"`. Never `write_alias`, never `FREE_INDEX`; the array and the record byte-identical. The alias value is not echoed (it is command text). |
   | `ambiguous)` | `clear_ready`; build `ambiguous_at` = `command-alias[2] and command-alias[4]` from `ALIAS_MATCHES` (ascending — probed); `gate_fail "command alias bind-repeat is declared more than once (at $ambiguous_at); tmux would run only the lowest; remove every entry but one, then reload"`. |
   | `foreign)` | `clear_ready`; `gate_fail "command alias bind-repeat at command-alias[$ALIAS_INDEX] was not installed by this checkout (it does not match the ownership record); remove it or rename yours"`. |
   | `none` / `owned` | unchanged (S2/S3): the lowest free slot is claimed when the candidate slot is occupied; an owned unchanged reload reads only. |
3. **Output**: exit 0, silent, ready `1` on idempotent reloads; exit 1, one `tmux-bind-repeat: …` line naming the slot(s)
   on stderr and in the message line, ready unset, on every refusal; `SCAN_DUMP` prints `state=changed` for the new case.
4. **Docs**: none in this item (no config/API surface change). The stderr texts changed → report for P1.M5.T3.S1.
5. **Out of scope**: declarations file (T3), packaging/output discipline (T4), `owned` with `RECORD_SLOT ≠ ALIAS_INDEX`
   (an intact entry the user moved: S1/S3 treat it as `owned` where it is; pre-existing, reported as drift), the
   simultaneous-reload test (S3's `ReadyTests` owns it), README.

### Success Criteria

- [ ] Three loads from one checkout on an empty array: one `bind-repeat=` entry at index 1 after each load, record
      `(value, "1")`, ready `1` after each load, `srv.snapshot()` identical from the first load on (BR7)
- [ ] An unrelated alias at the would-be free slot 1: the claim goes to 2; the occupant, every binding and every option
      byte-identical (`snapshot("keys", "options")`); three reloads keep slot 2 and the full snapshot
- [ ] A `bind-repeat` entry at `RECORD_SLOT` with a different value (record nonempty) → `state=changed`, exit 1, the
      CHANGED line naming the slot on stderr and in the mirror, `clear_ready` issued, nothing else written, array +
      record byte-identical, `FREE_INDEX` not claimed; restoring the value → `owned`, ready restored to 1, then two
      reads and nothing written
- [ ] No record / half record / record pointing elsewhere → `foreign` with the slot in the message; two entries →
      `ambiguous` with every slot in the message; each: ready `1` pre-set → unset; `snapshot()` identical
- [ ] Two private servers, one checkout: server 1 (slot 1 occupied) claims 2, server 2 (reset) claims 1; each record
      `(value, its slot)`; every logged call during server 2's loads names server 2's socket; a reload and a `changed`
      refusal on server 2 leave server 1's snapshot, record and readiness exactly as left
- [ ] 39 tests, 0 skips; `sh -n`/shellcheck clean; bashism grep 0; ruff clean; brharness untouched; T3 marker last line

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete shell for every changed line of `bind_repeat.tmux` (anchored to S3's block), every Python change
relative to S3's landed test file (constants, the oracle branch, the matrix test, the new suite in full), the probed tmux
facts behind each assertion, the shim-swap technique for the second server, and mutations that prove the tests bite.
Where S3's landed names differ from its PRP text, preflight prints them and the PRP text is the fallback — never edit
`tests/brharness.py`, the adapter, or a sibling suite.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/P1M3T2S3/PRP.md   (the CONTRACT that lands before this item: clear_ready, ensure_ready, confirm_alias, rollback_fail, write_alias (ONE list + 4 reads), the state case, CLEAR_READY, READY, confirm_calls/write_calls, ScanCase.ready()/reset()/scan() oracle with readiness branches, ReadyTests)
  why: this item splits S3's `foreign|ambiguous)` branch into three and generalizes its refusal oracle; every S3 assertion that changes is spelled out below
  gotcha: S3's scan() asserts stderr == FOREIGN for both foreign and ambiguous and appends `head + MIRROR`; both are replaced here. S3's landed stderr comparison may or may not append b"\n" — keep whatever S3 landed, only the message lookup changes
- file: plan/001_fdc5bc2c748f/P1M3T2S4/research/notes.md + probe_reload.py/.log   (P1–P8 probed; the classification table; the messages)
  why: every assertion traces to a row; reproduce with `python3 -B plan/001_fdc5bc2c748f/P1M3T2S4/research/probe_reload.py`
- file: plan/001_fdc5bc2c748f/P1M3T2S1/PRP.md   (scan_alias: ALIAS_STATE/ALIAS_INDEX/ALIAS_MATCHES/FREE_INDEX/RECORD_ALIAS/RECORD_SLOT, "the record alone proves nothing", scan_calls, SCAN_DUMP, ScanTests)
  why: unchanged; the refinement reads exactly these globals. SCAN_DUMP already prints ALIAS_STATE, so `changed` is visible to the oracle with no change
- file: bind_repeat.tmux   (S3's block ends the file: `# P1.M3.T3.S1: read and validate @bind-repeat-file; load it and report failures go here.`)
  why: three anchored edits — after `scan_alias`, in the validation `case`, and S3's `foreign|ambiguous)` branch
  gotcha: set -u; S1's BASHISMS regex scans this file (no local/[[/eval/declare/read -a/${x//}); every server call through t(); functions are resolved at call time, so `clear_ready` (defined in S3's block above the case) is available
- file: tests/test_registration.py   (35 tests after S3; constants at lines ~79-120: SCAN_RECORD, SCAN_FIELDS, SCAN_DUMP, array_indices, scan_calls, DELEGATED, FOREIGN, MIRROR, alias_value, write_calls, read_log; RegistrationCase ~254: install_shim(version, refuse, corrupt), value(), calls(), keys(); ScanCase ~438: NONE, listing(), reset(), helper(), raw_values(), record(), ready(), scan(); WriteTests ~557; ReadyTests at the end)
  why: MODIFY per the exact code below; reuse S2/S3's helpers, never copy them
  gotcha: the shim log accumulates within a test (`n = len(self.calls())` before, slice after); the shim's delegated socket is baked per install_shim() — the second-server test swaps self.ws/self.srv and reinstalls it
- file: tests/brharness.py   (Server.snapshot(*sections) → bytes: keys=list-keys, aliases=show-options -s command-alias, options=show-options -g, all three when none named; Workspace(**overrides) with .env/.socket_path/.path()/.close(); Server(socket, env=, root=).start(conf_lines, pane_command); wait_until; ENTRY_POINT; md5 acbb3dbe685c8906cfe919110b13e748)
  why: the byte-for-byte oracle (P1.M1.T1.S4's snapshots) and the second server; DO NOT EDIT
- file: SPEC.md   step 3 ("A foreign alias named bind-repeat, an ambiguous duplicate, or changed owner value is an error: preserve it and skip the file"), "Reload and removal" (unchanged reloads → exactly one alias), Diagnostics ("Give the invalid argument or location, expected syntax and remedy. Do not echo full command text containing secrets."), test table row "Ownership and error paths"
  why: the requirement this item implements; do NOT edit SPEC.md
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md   G9 (ownership = name ∧ raw value == record; record pair; free slot = lowest absent), G12 (message-line mirror)
  why: the semantics the new state refines
- url: https://man.openbsd.org/tmux.1#show-options
  why: "-s server scope; -v value only; array options print indexed in index order" (probed P1). An unset user option answers `invalid option`, exit 1 → optional reads use `2>/dev/null || x=''`.
- url: https://man.openbsd.org/tmux.1#command-alias
  why: "command-alias[name]=value … aliases are expanded at parse time; if multiple, the lowest index wins" — why `ambiguous` refuses and why a second (re-slotted) entry must never be written.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_06_02
  why: `${var:+word}` and `${var%pattern}` are POSIX; used for the `ambiguous_at` list. For-loop word lists over an unquoted variable are S1's existing pattern (`for alias_n in $alias_indices`) — no SC2086 there.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh -> bash, Python 3.14, shellcheck 0.12.0, unittest, ruff)
bind_repeat.tmux          # T1.S1 dir/socket/fail/t, T1.S2 gate, T2.S1 scan_alias + validation case, S2 path check/ALIAS_VALUE, S3 clear_ready/ensure_ready/confirm_alias/rollback_fail/write_alias/state case, T3 marker
scripts/bind-repeat.sh    # the adapter (P1.M2) — DO NOT EDIT
tests/
  brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT (Server.snapshot, Workspace, Server)
  test_registration.py    # 35 tests after S3 (EntryFileTests 1, LoadTests 3, GateTests 4, ContextTests 6, GateLoadTests 2, ScanTests 7, WriteTests 9, ReadyTests 3)
  … other suites untouched
README.md                 # S3 added `## Public interface` with the @bind-repeat-ready row — UNCHANGED here
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: `changed` refinement after scan_alias; `changed` in the validation case; S3's `foreign|ambiguous)` → `changed)` / `ambiguous)` / `foreign)`; T3 marker still the last line
tests/test_registration.py   # MODIFIED: FOREIGN (names the slot), AMBIGUOUS, CHANGED, REFUSALS, refusal(), mirror_call(); scan() refusal branch; the five-case refusal matrix test; ReloadTests ×4 (+ second_server/first_server/bind_repeat_entries) → 39 tests
everything else           # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: "stale" (S3) ≠ "changed" (this item). Stale: the entry EQUALS the record but this checkout's ALIAS_VALUE
#   differs (the checkout moved) → rewritten in place. Changed: the entry DIFFERS from the record at the recorded slot
#   → preserved and refused. S1's scan reports both as `foreign`; the refinement separates them by the record.
# CRITICAL: the refinement must not touch RECORD_*/ALIAS_MATCHES/FREE_INDEX and must issue NO t call — scan_calls()
#   is pinned by S1's oracle and reused by every ScanCase test.
# CRITICAL: `${var:+word}` is POSIX; `local`, `[[`, `${x//` are not (BASHISMS regex). Quote nothing extra in
#   `for alias_n in $ALIAS_MATCHES` — the word split is intended (S1 does the same with $alias_indices).
# CRITICAL: never echo the alias value in a message (SPEC: "Do not echo full command text containing secrets") — name
#   the slot and the record option instead.
# CRITICAL: a fresh 3.8a server ships default aliases at command-alias[0]..[5] (probed P1). ScanCase.reset() unsets
#   every listed index, which is why "free slot 1" holds. The SECOND server must be reset() too before free == "1".
# CRITICAL: install_shim() bakes self.ws.socket_path into the shim. second_server() swaps self.ws/self.srv and reinstalls
#   the shim (log path and checkout unchanged); first_server() swaps back and reinstalls. reset()/scan()/raw_values()/
#   record()/ready()/keys() all resolve self.ws/self.srv at call time, so they follow the swap — self.checkout does not.
# CRITICAL: Server.snapshot() "options" section is `show-options -g` (global session options): @bind-repeat-ready is a
#   SERVER option and never appears there; snapshots therefore stay identical across readiness changes (probed P5).
# GOTCHA: readiness is cleared on all three refusal paths; the array and the record stay byte-identical (S2/S3's
#   assertions, extended to the full snapshot). Pre-set ready=1 in the matrix test to prove the clear.
# GOTCHA: `$(…)` strips trailing newlines: "1\n" reads back as "1". An unset option answers "invalid option" (rc 1).
# GOTCHA: `dict({1: 'x'}, **{2: 'y'})` raises TypeError (non-str keyword) — build expected arrays with
#   `expected = dict(aliases or {}); expected[slot] = self.value()` instead.
# GOTCHA: never %-format Python strings containing '${…}' or '#{'; the three messages contain neither, so `% int(…)` is
#   safe. Never create tests/__init__.py.
# GOTCHA: zsh startup on this host takes 2-4 s (G18 test polls up to 10 s) — unrelated; no new flake expected.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — states after this item
#   none       → claim FREE_INDEX (S2/S3: one command list + confirm)          → ready 1
#   owned      → unchanged: reads only (+ ensure_ready); stale: rewrite in place (S3)
#   changed    → clear_ready ; gate_fail "… command-alias[N] changed …"        → ready unset, array/record untouched
#   ambiguous  → clear_ready ; gate_fail "… (at command-alias[a] and command-alias[b]) …"
#   foreign    → clear_ready ; gate_fail "… at command-alias[N] was not installed by this checkout …"
```

```python
# tests/test_registration.py
FOREIGN = "tmux-bind-repeat: command alias bind-repeat at command-alias[%d] was not installed by this checkout (it does not match the ownership record); remove it or rename yours"
AMBIGUOUS = "tmux-bind-repeat: command alias bind-repeat is declared more than once (at %s); tmux would run only the lowest; remove every entry but one, then reload"
CHANGED = "tmux-bind-repeat: the command alias at command-alias[%d] changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload"
REFUSALS = ("foreign", "ambiguous", "changed")   # scan states that exit 1 after clear_ready, writing nothing else
def refusal(result)        # the state's exact line: slots from result["index"] / result["matches"]
def mirror_call(text)      # ["display-message", "-l", text] — gate_fail's message-line mirror (replaces MIRROR)
class ReloadTests(ScanCase):  bind_repeat_entries(), second_server(), first_server(); 4 tests
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && grep -nE '^clear_ready\(\)|^ensure_ready\(\)|^confirm_alias\(\)|^READY=|^case \$ALIAS_STATE|foreign\|ambiguous' bind_repeat.tmux; tail -1 bind_repeat.tmux
        # EXPECTED: the four S3 anchors + TWO `case $ALIAS_STATE` lines (S1's validation case, S3's state case) + the
        # `foreign|ambiguous)` branch; last line is the T3 marker. If clear_ready is absent, S3 has not landed — STOP and report.
  - RUN: grep -nE '^FOREIGN =|^MIRROR =|    def (scan|ready|reset|install_shim)\(|    def test_foreign_and_ambiguous|^class (ScanCase|WriteTests|ReadyTests)|^if __name__' tests/test_registration.py
        # the anchors the edits below refer to; adapt to the landed names if they differ
  - RUN: grep -c 'def test_' tests/test_registration.py; md5sum tests/brharness.py; python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3
        # 35 ; acbb3dbe685c8906cfe919110b13e748 ; OK before you start (otherwise STOP and report)

Task 1: MODIFY bind_repeat.tmux — three anchored edits (shell under "Implementation Patterns")
  - EDIT A: insert the `changed` refinement between the line `scan_alias` and S1's comment `# The slot logic that follows relies on a known state`; add `changed` to that case's pattern
  - EDIT B: replace S3's `foreign|ambiguous)` branch (through its `gate_fail` line) with the `changed)`, `ambiguous)`, `foreign)` branches
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # "clean" only; no findings, no directives
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: tail -1 bind_repeat.tmux     # "# P1.M3.T3.S1: read and validate @bind-repeat-file; load it and report failures go here."

Task 2: MODIFY tests/test_registration.py — (a) constants/helpers; (b) scan() refusal branch; (c) the matrix test;
        (d) ReloadTests ×4 before `if __name__ == "__main__":` (all code below)
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 39 "test_… ok", "Ran 39 tests", "OK", no "skipped"

Task 3: VALIDATE — Levels 1–4, then the Final Validation Checklist; report the drift notes (RECORD_SLOT ≠ ALIAS_INDEX
        stays `owned`; the stderr texts changed with no README row — for P1.M5.T3.S1) in the result.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux — EDIT A: between the line `scan_alias` and S1's validation case ----
# P1.M3.T2.S4: a changed alias — ours by position (it sits at the recorded slot) but not by value. The scan called it
# foreign; a record WITH a value turns it into "changed": something altered our alias after we installed it (SPEC step 3:
# "changed owner value is an error: preserve it"). A record without a value is no record (S1); an entry elsewhere than
# the recorded slot is not ours (nothing of ours is left) and stays foreign. No server call, no global but the state.
if [ "$ALIAS_STATE" = foreign ] && [ -n "$RECORD_ALIAS" ] && [ "$ALIAS_INDEX" = "$RECORD_SLOT" ]; then
    ALIAS_STATE=changed
fi

# The slot logic that follows relies on a known state; anything else is a bug, so stop before anything is written.
case $ALIAS_STATE in
    none|owned|foreign|changed|ambiguous) ;;
    *) fail "internal error: unexpected alias state '$ALIAS_STATE'" ;;
esac

# ---- EDIT B: S3's state case — replace the whole `foreign|ambiguous)` branch (its comment and gate_fail line) ----
    changed)
        # Ours by position, not by value: the entry at the recorded slot no longer equals @_bind_repeat_alias.
        # Preserve it and the record byte for byte (restoring the registered value makes the next load owned again),
        # claim no other slot (a second entry would make tmux run the lowest and leave a stray), and clear OUR
        # readiness: this checkout's alias is not usable. The value is not echoed: it is command text.
        clear_ready
        gate_fail "the command alias at command-alias[$ALIAS_INDEX] changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload" ;;
    ambiguous)
        # Two or more bind-repeat entries: tmux would run only the lowest; we touch neither. Name every slot, in array order.
        clear_ready
        ambiguous_at=''
        for alias_n in $ALIAS_MATCHES; do
            ambiguous_at="${ambiguous_at:+$ambiguous_at and }command-alias[$alias_n]"
        done
        gate_fail "command alias bind-repeat is declared more than once (at $ambiguous_at); tmux would run only the lowest; remove every entry but one, then reload" ;;
    foreign)
        # Not ours: no record, a record without a value, or an entry that is not the recorded one. Preserve it; name it.
        clear_ready
        gate_fail "command alias bind-repeat at command-alias[$ALIAS_INDEX] was not installed by this checkout (it does not match the ownership record); remove it or rename yours" ;;
esac
# (S1's scan_alias header comment may gain the line `#   changed     ours by position, not by value — see P1.M3.T2.S4`; nothing else in S1/S2/S3's code moves.)
```

**Why this shape**: the refinement is a pure reclassification of S1's read-only result (no call, so `scan_calls()` stays
S1's); `clear_ready` is already defined above the case (S3) and safe on an unset option (probed P6); every refusal goes
through `gate_fail`, so the mirror stays the last call and TPM users see the slot too (G12); the `none`/`owned` paths are
byte-identical to S3's.

```python
# ---- tests/test_registration.py: exact changes ----
# (a) replace S3's `FOREIGN = …` and `MIRROR = […]` lines with
FOREIGN = "tmux-bind-repeat: command alias bind-repeat at command-alias[%d] was not installed by this checkout (it does not match the ownership record); remove it or rename yours"
AMBIGUOUS = "tmux-bind-repeat: command alias bind-repeat is declared more than once (at %s); tmux would run only the lowest; remove every entry but one, then reload"
CHANGED = "tmux-bind-repeat: the command alias at command-alias[%d] changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload"
REFUSALS = ("foreign", "ambiguous", "changed")   # scan states that exit 1 after clear_ready, writing nothing else


def refusal(result):
    """The entry's exact refusal line for a refused scan: the state's message with its slot(s) filled in (never the value)."""
    if result["state"] == "ambiguous":
        return AMBIGUOUS % " and ".join("command-alias[%s]" % n for n in result["matches"].split())
    return (FOREIGN if result["state"] == "foreign" else CHANGED) % int(result["index"])


def mirror_call(text):
    """gate_fail's message-line mirror (TPM discards stderr)."""
    return ["display-message", "-l", text]

# (b) ScanCase.scan(): replace S3's `if result["state"] in ("foreign", "ambiguous"):` block with
        if result["state"] in REFUSALS:                  # refused: only OUR readiness goes; the mirror is the last call
            message = refusal(result)
            self.assertEqual((proc.returncode, proc.stderr), (1, message.encode("utf-8") + b"\n"), proc.stdout)
            expected += [head + CLEAR_READY, head + mirror_call(message)]
        #   (keep S3's newline handling exactly as landed; only the message lookup changes)
#   and the oracle's last line:  self.assertEqual(self.ready(), "" if result["state"] in REFUSALS else "1")
#   docstring: "… foreign | ambiguous | changed -> exit 1, the state's REFUSALS line on stderr and in the message line, nothing changed"

# (c) WriteTests: S2/S3's matrix test becomes
    def test_foreign_changed_and_ambiguous_entries_are_refused_and_left_alone(self):
        """BR8: every refusal names its slot(s) and a remedy, clears only OUR readiness and changes nothing else."""
        cases = (({1: "splitp=split-window", 5: "bind-repeat=display-message nope"}, None, "foreign"),           # no record
                 ({1: "bind-repeat=display-message nope"}, ("", 1), "foreign"),                                # half record
                 ({1: "bind-repeat=display-message nope"}, (OWNED_VALUE, 5), "foreign"),                       # record elsewhere
                 ({1: "splitp=split-window", 5: "bind-repeat=display-message nope"}, (OWNED_VALUE, 5), "changed"),  # at our slot
                 ({2: "bind-repeat=display-message one", 4: "bind-repeat=display-message two"}, (OWNED_VALUE, 2), "ambiguous"))
        for aliases, record, state in cases:
            with self.subTest(aliases=aliases, record=record):
                self.reset(aliases, record)
                self.srv.run("set", "-s", READY, "1")             # left by an earlier install of ours: must not survive
                before = self.srv.snapshot()
                result = self.scan()                               # pins exit 1, the state's line, CLEAR_READY, the mirror
                self.assertEqual(result["state"], state)
                self.assertEqual(result["matches"], " ".join(str(n) for n in sorted(aliases) if aliases[n].startswith("bind-repeat=")))
                self.assertEqual(self.srv.snapshot(), before)      # aliases, record, keys, options: byte for byte
                self.assertEqual(self.ready(), "")

# (d) new suite, appended before `if __name__ == "__main__":`
class ReloadTests(ScanCase):
    """P1.M3.T2.S4: BR7/BR8/BR9 evidence at registration level — reload idempotence, an occupied candidate slot, a
    changed alias and a second private server, each against byte-for-byte snapshots (P1.M1.T1.S4)."""

    def bind_repeat_entries(self):
        """[(index, raw value)] of every bind-repeat entry on the server under test, in index order."""
        return [(n, v) for n, v in sorted(self.raw_values().items()) if v.startswith("bind-repeat=")]

    def test_three_loads_leave_one_entry_at_the_same_slot_ready_and_an_identical_snapshot(self):
        """BR7: load x3 on an empty array. Exactly one bind-repeat entry, at the index the first load claimed; readiness
        1 after every load; the complete snapshot (list-keys, command-alias, show-options -g) identical from load 1 on."""
        self.reset()
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))        # load 1: the claim
        after_first = self.srv.snapshot()
        self.assertEqual(self.ready(), "1")
        for _ in range(2):                                               # loads 2 and 3: owned, nothing written
            self.assertEqual(self.scan()["state"], "owned")
            self.assertEqual(self.srv.snapshot(), after_first)
            self.assertEqual(self.ready(), "1")
        self.assertEqual(self.bind_repeat_entries(), [(1, self.value())])
        self.assertEqual(self.record(), (self.value(), "1"))

    def test_an_occupied_candidate_slot_is_skipped_and_the_occupant_left_byte_for_byte(self):
        """The lowest free slot holds an unrelated alias: the NEXT free slot is claimed, the occupant and every
        binding and option stay byte for byte, and three reloads keep that slot (no drift back to 1)."""
        self.reset({1: "splitp=split-window"})
        keys_options = self.srv.snapshot("keys", "options")
        result = self.scan()
        self.assertEqual((result["state"], result["free"]), ("none", "2"))
        self.assertEqual(self.raw_values(), {1: "splitp=split-window", 2: self.value()})
        self.assertEqual(self.record(), (self.value(), "2"))
        after_first = self.srv.snapshot()
        for _ in range(3):
            self.assertEqual(self.scan()["state"], "owned")
            self.assertEqual(self.srv.snapshot(), after_first)
        self.assertEqual(self.srv.snapshot("keys", "options"), keys_options)
        self.assertEqual(self.bind_repeat_entries(), [(2, self.value())])

    def test_a_changed_alias_is_reported_preserved_not_reslotted_and_clears_readiness(self):
        """SPEC "changed owner value": the alias at our recorded slot is altered after a load. The next load reports
        state 'changed', names the slot, preserves the entry and the record byte for byte, claims no other slot and
        clears OUR readiness; restoring the registered value makes the next load 'owned' again with nothing written."""
        self.reset()
        self.scan()                                                     # load: slot 1, ready 1
        self.assertEqual(self.ready(), "1")
        self.srv.run("set", "-s", "command-alias[1]", "bind-repeat=display-message tampered")
        tampered = self.srv.snapshot()
        for _ in range(2):                                              # reported every time; nothing absorbed
            result = self.scan()
            self.assertEqual((result["state"], result["index"], result["free"]), ("changed", "1", "2"))
            self.assertEqual(self.srv.snapshot(), tampered)             # the changed entry preserved; slot 2 NOT claimed
            self.assertEqual(self.record(), (self.value(), "1"))        # the record untouched
            self.assertEqual(self.ready(), "")                          # our alias is not usable
        self.srv.run("set", "-s", "command-alias[1]", self.value())     # the remedy: restore the registered value
        listing = self.listing()
        self.assertEqual(self.scan()["state"], "owned")                 # owned again: readiness restored, nothing else
        self.assertEqual(self.ready(), "1")
        self.assertEqual(self.listing(), listing)
        self.assertEqual(self.scan()["state"], "owned")                 # and now: two reads, nothing written

    def second_server(self):
        """A SECOND private server loaded from THIS server's checkout (one checkout, two servers). Swaps self.ws and
        self.srv to it and rewrites the shim so its jobs delegate to its socket only; the checkout and the log are
        shared. Call first_server() before asserting on the first server again."""
        ws2 = brharness.Workspace()
        self.addCleanup(ws2.close)
        srv2 = brharness.Server(ws2.socket_path, env=ws2.env, root=ws2.root)
        self.addCleanup(srv2.stop)
        srv2.start([], "sleep 60")
        self._first = (self.ws, self.srv)
        self.ws, self.srv = ws2, srv2
        self.install_shim(None)

    def first_server(self):
        self.ws, self.srv = self._first
        self.install_shim(None)

    def test_two_private_servers_loaded_from_one_checkout_register_independently(self):
        """BR9 (two servers): each server claims from ITS OWN array — server 1 skips an occupied slot 1, server 2
        starts empty — with its own record and readiness; a reload or a refusal on one never reaches the other."""
        self.reset({1: "splitp=split-window"})
        self.assertEqual(self.scan(), dict(self.NONE, free="2"))       # server 1: slot 2
        first = (self.srv.snapshot(), self.record(), self.ready())
        self.second_server()
        try:
            socket2 = self.ws.socket_path
            self.reset()                                                # fresh servers ship default aliases at 0..5
            n = len(self.calls())
            self.assertEqual(self.scan(), dict(self.NONE, free="1"))   # server 2: its own array, its own slot
            second = (self.srv.snapshot(), self.record(), self.ready())
            self.assertEqual(self.record(), (self.value(), "1"))
            self.assertEqual(self.ready(), "1")
            for argv in self.calls()[n:]:
                self.assertEqual(argv[:3], ["-N", "-S", socket2], argv)   # nothing was sent to server 1
            self.assertEqual(self.scan()["state"], "owned")             # a reload on server 2: nothing written
            self.assertEqual((self.srv.snapshot(), self.record(), self.ready()), second)
            self.srv.run("set", "-s", "command-alias[1]", "bind-repeat=display-message tampered")
            self.assertEqual(self.scan()["state"], "changed")           # a refusal on server 2 stays on server 2
            self.assertEqual(self.ready(), "")
        finally:
            self.first_server()
        self.assertEqual((self.srv.snapshot(), self.record(), self.ready()), first)   # server 1: exactly as left
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # EDIT A after `scan_alias`; EDIT B in S3's state case; T3 marker stays the last line
    contract: "P1.M3.T3 inserts at '# P1.M3.T3.S1: … go here.' — file errors MUST NOT call clear_ready (G1) or touch the refusal branches"
TESTS (consumed by T3, P1.M4.T2.S1/S2/S3, P1.M5.T3.S1):
  - tests/test_registration.py   # REFUSALS, refusal(result), mirror_call(text); ScanCase.scan() oracle (REFUSALS branch); ReloadTests.second_server()/first_server()/bind_repeat_entries(); snapshot-equality idiom `self.srv.snapshot()` before/after
  - contract: "P1.M4.T2.S3 reuses second_server() for its two-server row; P1.M5.T3.S1 documents the three refusal lines verbatim (FOREIGN, AMBIGUOUS, CHANGED) with their remedies"
README:
  - UNCHANGED in this item (S3's `## Public interface` row stays); the release rewrite is P1.M5.T3.S1
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
# After the shell edit
sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean        # "clean" only; no findings, no directives
grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'      # only TMUX_BIN=tmux and t()
tail -1 bind_repeat.tmux     # the T3 marker
# After the Python edit
ruff check tests/test_registration.py                                     # All checks passed!
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# expected: 39 "test_… ok" (ReloadTests ×4 visible), "Ran 39 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3      # ×3: OK every time
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3                  # full suite: OK, zero skips
md5sum tests/brharness.py                                                                # acbb3dbe685c8906cfe919110b13e748
# Expected: all green. If failing, debug root cause and fix the implementation — never the harness or a sibling suite.
```

### Level 3: Integration Testing (System Validation)

```bash
# The suite IS the integration test (disposable pinned servers through brharness; never a live or default server).
python3 -B plan/001_fdc5bc2c748f/P1M3T2S4/research/probe_reload.py     # reproduces P1–P8 (listing order, snapshot stability, in-place change, record survives, double unset)
grep -c 'def test_' tests/test_registration.py                           # 39
git status --porcelain | grep -v '^.. plan/'                             # only bind_repeat.tmux and tests/test_registration.py (plus whatever S3 left uncommitted)
# Expected: P1–P8 as in research/probe_reload.log; 39; no other file touched.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail its named tests)

```bash
S=$(mktemp -d) && cp -R bind_repeat.tmux scripts tests "$S"/ && cd "$S"     # scratch copy; the original stays untouched
# M1 delete the `changed` refinement (EDIT A's `if` block)        -> test_a_changed_alias_is_reported_… and the matrix test (case 4) FAIL
# M2 in `changed)` remove `clear_ready`                            -> test_a_changed_alias_… (ready "") and the matrix test FAIL
# M3 in `changed)` replace clear_ready+gate_fail with `write_alias "$FREE_INDEX" ''` -> test_a_changed_alias_… and the matrix test FAIL (snapshot/record moved)
# M4 in EDIT A drop `&& [ -n "$RECORD_ALIAS" ]`                   -> the matrix test (case 2, half record) FAIL
# M5 in `ambiguous)` make the message omit `$ambiguous_at`          -> the matrix test (case 5, stderr) FAIL
# M6 in scan_alias change `FREE_INDEX=$((FREE_INDEX + 1))` to `+ 2` -> test_an_occupied_candidate_slot_… and test_three_loads_… FAIL
# Run each: cd "$S" && python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3   ; cd -
# Expected: every mutation fails at least its named test; the unmodified tree passes all 39.
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean (no directives), bashism grep 0, mode 0755, the T3 marker is the last line
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 39 tests … OK` ×3, zero skips
- [ ] Full suite OK, zero skips; `ruff check tests/test_registration.py` clean; `md5sum tests/brharness.py` unchanged
- [ ] `grep -c 'def test_' tests/test_registration.py` → 39; `ReloadTests` present with 4 tests

### Feature Validation

- [ ] Load ×3: one entry, same index, ready 1, identical full snapshot (BR7)
- [ ] Occupied candidate slot: next free slot; occupant/bindings/options byte-identical; reloads keep the slot
- [ ] Changed alias: `changed` reported with the slot; preserved; not re-slotted; readiness cleared; restore → `owned`
- [ ] Foreign / ambiguous: slot(s) named; readiness cleared; nothing else changed
- [ ] Two servers, one checkout: independent slot/record/readiness; no cross effect (BR9)
- [ ] Error messages begin `tmux-bind-repeat:`, name a location and a remedy, never echo the alias value (BR8)

### Code Quality Validation

- [ ] Follows S1/S2/S3's patterns: every server call through `t()`; refusals through `gate_fail`; no new function except in the test file
- [ ] No README, SPEC, PRD, adapter, harness or sibling-suite change
- [ ] No `${x//}`/`local`/`[[`/`eval`; no `%`-format of strings containing `${` or `#{`; no `tests/__init__.py`

### Documentation & Deployment

- [ ] Result reports: (1) the stderr texts changed with no README row in this item → P1.M5.T3.S1 documents FOREIGN/AMBIGUOUS/CHANGED; (2) `owned` with `RECORD_SLOT ≠ ALIAS_INDEX` (an intact entry the user moved) stays `owned` with a stale recorded slot — pre-existing S1/S3 behaviour, flagged for the human; (3) the simultaneous-reload row is S3's `ReadyTests` evidence, not duplicated here

---

## Anti-Patterns to Avoid

- ❌ Don't rewrite or re-slot a changed alias "to fix it" — SPEC: preserve it; the user restores or removes it
- ❌ Don't echo the alias value in a diagnostic (command text; secrets)
- ❌ Don't add a `t` call in the refinement or touch `scan_alias` — `scan_calls()` is S1's pinned oracle
- ❌ Don't classify "stale" (entry == record, checkout moved) as `changed` — S3 rewrites stale in place by design
- ❌ Don't skip `reset()` on the second server and assert `free == "1"` — fresh servers carry default aliases at 0..5
- ❌ Don't assert "untouched" on the alias array alone — compare `self.srv.snapshot()` (keys + aliases + options)
- ❌ Don't catch all exceptions / don't edit the harness, the adapter, a sibling suite, README or SPEC to make a test pass
