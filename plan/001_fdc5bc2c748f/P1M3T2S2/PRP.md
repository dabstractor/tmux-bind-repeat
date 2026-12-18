---
name: "PRP P1.M3.T2.S2 — Encode helper path; claim slot; write alias and ownership metadata (bind_repeat.tmux, tests/test_registration.py)"
description: |
Replaces the S2 marker of `bind_repeat.tmux` with the slot logic that consumes S1's `ALIAS_STATE`/`ALIAS_INDEX`/`FREE_INDEX`:
validates the physical helper path (`'`, CR/LF, and `$NAME`/`${NAME}`/`#{…}` that tmux would expand when the alias is
parsed are refused with a clear message, mirrored to the message line), builds `ALIAS_VALUE` (`bind-repeat=run-shell -E
"sh '<abs helper>' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"`) as ONE argv element, and: none → claims
`FREE_INDEX`; owned → one `-sv` read, rewrite at `ALIAS_INDEX` only when the value is stale; foreign/ambiguous → exact
item message, exit 1, nothing touched. Every claim is `set-option -s` → `show-options -sv` byte-for-byte confirm →
record pair (`@_bind_repeat_alias`, `@_bind_repeat_slot`); a failure after the alias write rolls the slot back and names it.
Tests (real 3.8a through the delegating shim, which now also delegates `set-option`/`bind-key`/`list-keys`): S1's
`ScanCase.scan()` becomes the full-load oracle (expectations derived from the dumped state; S1 test bodies unchanged);
GateLoadTests/ContextTests sequences gain `write_calls`; 8 new WriteTests incl. spaces/`#`/`;`/`\` install intact,
refused `$name`/`${name}`/`#{x}`/`'` paths vs literal `$.`, G18 run of the REAL adapter under `default-shell /usr/bin/zsh`
(five fields intact), and the record-write rollback. 23 → 31 tests. No README change.
---

## Goal

**Feature Goal**: After the gate and S1's scan, `bind_repeat.tmux` installs the one server-side artifact the product
needs — the `bind-repeat` command alias at a free or already-owned `command-alias[]` slot — with a byte-for-byte
confirmation and the ownership record that S1's next scan will read as `owned`; it refuses paths tmux would rewrite,
refuses slots it does not own (BR7/BR8), writes nothing on an unchanged reload, and never leaves a half-installed slot.

**Deliverable**: MODIFY `bind_repeat.tmux` (replace the line `# P1.M3.T2.S2: encode the helper path; claim the slot; write the alias and the ownership record go here.` with the block under "Implementation Patterns", ending in a new S3 marker); MODIFY `tests/test_registration.py` (constants/helpers; `install_shim(refuse=…)` + `DELEGATED`; `RegistrationCase.value()`; `ScanCase` oracle rewrite + `raw_values`/`record`/`helper`; three existing sequence assertions; `WriteTests` ×8). No README change (no user-facing/config surface: the alias is internal infrastructure).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 31 tests … OK` ×3, zero skips; full suite green; `sh -n` + `shellcheck` clean, no directives; S1's bashism grep 0; `ruff check tests/test_registration.py` clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged; every Level 4 mutation fails its named test; `git status --porcelain | grep -v '^.. plan/'` shows only ` M bind_repeat.tmux`, ` M tests/test_registration.py` (S1's own diff is already in the tree — build on it).

## User Persona

**Target User**: the implementing agent; then P1.M3.T2.S3 (readiness/concurrency — reads the same record and runs after this block), P1.M3.T2.S4 (richer foreign/changed diagnostics reuse `ALIAS_INDEX`/`ALIAS_MATCHES` and the `gate_fail` mirror), P1.M3.T3 (file loading runs only after this block succeeded), P1.M4.T2.S1/S2 (cold start installs the alias at the lowest free slot; a pre-existing `bind-repeat` is refused, never hijacked), and end users whose checkout lives under an odd path.

**Use Case**: TPM or `run-shell '<plugin>/bind_repeat.tmux'` loads the plugin on a server that already carries tmux's six built-in aliases (maybe a leftover `bind-repeat=` from an older install at a moved path). The entry encodes the absolute helper path into the alias template, takes the lowest free slot (or rewrites its own stale slot), records ownership, and stays silent. On the next reload nothing is written.

**User Journey**: (1) tmux runs `bind_repeat.tmux` → (2) S1 resolves dir/socket, S2's gate passes → (3) S1's scan classifies the array → (4) **this item**: path check → `ALIAS_VALUE` → claim/rewrite/refuse → confirm → record → (5) the alias `bind-repeat KEY TABLE COMMAND` now exists on the invoking server, ready for T3's declarations file.

**Pain Points Addressed**: silently running a different helper because tmux expanded `$X` or `#{x}` in the path; breaking the sh string with a `'`; overwriting another configuration's `bind-repeat`; a reload that rewrites an unchanged alias (not idempotent, noisy call sequence); a failed record write that leaves an alias that reads as "foreign" at the next load with no hint which slot.

## Why

- **Business value**: BR1 (the `bind-repeat` command must exist to register anything), BR7 (preserve unrelated aliases; idempotent reload), BR8 (never silently hijack another alias; clear message + remedy), BR9 (no install-location assumptions — any path tmux can carry).
- **Integration**: consumes `t`, `gate_fail`, `fail`, `PLUGIN_DIR` (S1 of T1), the gate's guarantees (T1.S2), `ALIAS_STATE`/`ALIAS_INDEX`/`FREE_INDEX`/`RECORD_*` (T2.S1, landed). Produces the installed alias + `@_bind_repeat_alias`/`@_bind_repeat_slot` for T2.S3/S4 and the `bind-repeat` parser entry for T3 and every M4 suite.
- **Problems solved**: the exact byte encoding across two boundaries (tmux option value → tmux alias parser → `default-shell -c`), probed on the real server (research/notes.md §1).

## What

1. **Input**: `ALIAS_STATE=none|owned|foreign|ambiguous`, `ALIAS_INDEX`, `FREE_INDEX` from S1's `scan_alias`; `PLUGIN_DIR` (physical, S1-proven to contain `scripts/bind-repeat.sh`); `t`, `gate_fail`.
2. **Logic**:
   | Step | Behavior |
   | --- | --- |
   | path check | `HELPER=$PLUGIN_DIR/scripts/bind-repeat.sh`. Refuse (gate_fail: stderr line + `display-message -l` mirror, exit 1, nothing written) when HELPER contains `'`, CR or LF, or matches `[$][A-Za-z_0-9{]` or `#{` — tmux expands those in an alias value when the alias is parsed (probed), so the alias would run a different file. Other `$` (`$/`, `$.`) stay literal and are accepted. |
   | value | `ALIAS_VALUE="bind-repeat=run-shell -E \"sh '$HELPER' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""` — `#{q:…}` kept literal; passed as ONE argv element (tmux stores argv values byte for byte; probed). |
   | none | `write_alias "$FREE_INDEX" ''` |
   | owned | `alias_current=$(t show-options -sv "command-alias[$ALIAS_INDEX]")`; if `!= ALIAS_VALUE` → `write_alias "$ALIAS_INDEX" "$alias_current"`; else nothing (one read, no write). |
   | foreign / ambiguous | `gate_fail "command alias bind-repeat is owned by another configuration; remove it or rename yours"` — the array and the record are not touched ("skip the file": the entry exits here). |
   | `write_alias SLOT PREVIOUS` | `t set-option -s "command-alias[$SLOT]" "$ALIAS_VALUE"` (failure → gate_fail, no rollback needed: tmux rejected the write) → `t show-options -sv` must equal ALIAS_VALUE (else rollback) → `t set-option -s @_bind_repeat_alias "$ALIAS_VALUE"` → `t set-option -s @_bind_repeat_slot "$SLOT"` (each failure → rollback). Rollback = put SLOT back (PREVIOUS value, or `set-option -s -u` when it was free), then gate_fail naming the slot and what happened to it. The record is never rolled back (without its entry it proves nothing — S1). |
3. **Output**: the installed alias (raw value == ALIAS_VALUE at SLOT) and `@_bind_repeat_alias=ALIAS_VALUE`, `@_bind_repeat_slot=SLOT` for P1.M3.T2.S3; exit 0, no output on success.
4. **Docs**: none.
5. **Out of scope**: readiness/concurrency (T2.S3), richer foreign/changed/ambiguous diagnostics (T2.S4), declarations file (T3), packaging/output discipline (T4), README (P1.M5.T3.S1). Backslash in a helper path installs intact but is broken at run time by tmux's own parser (probed) — document as drift, do NOT "fix" the template here.

### Success Criteria

- [ ] none → alias at `FREE_INDEX`, raw `show-options -sv` byte-identical to `ALIAS_VALUE`, record == (value, slot); every other entry byte-identical; keys unchanged
- [ ] owned + same value → exactly gate + scan + one `-sv` read, nothing written, three loads identical (BR7)
- [ ] owned + stale value → rewritten at `ALIAS_INDEX` (not `FREE_INDEX`), record updated, other entries untouched
- [ ] foreign / ambiguous → exit 1, stderr == `tmux-bind-repeat: command alias bind-repeat is owned by another configuration; remove it or rename yours`, same text via `display-message -l`, array and record byte-identical
- [ ] Checkouts named `tag #1;x` and `back\slash` install intact (stored value == expected); the spaced checkout and `tag #1;x` also run the real adapter successfully under `/bin/sh`
- [ ] Checkouts named `pay$name`, `pay${name}`, `pay#{x}`, `it's` are refused before any write with the path named; `pay$.load` installs and runs
- [ ] G18: under session `default-shell /usr/bin/zsh` the installed alias delivers all five fields to the REAL adapter (`rep[Left] → resize-pane -L 2`, `prefix[Left] → switch-client -T rep …` on the owned server)
- [ ] A record write that fails rolls the slot back (`set-option -s -u command-alias[N]` / previous value), names the slot, exits 1; nothing left behind
- [ ] `sh -n`, shellcheck (no directives), bashism grep 0; brharness untouched; 31 tests, 0 skips; no README change

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete shell block, the complete new/changed Python, the exact edits to the existing assertions, every probed
tmux fact the assertions rest on (Gotchas), the landed S1 contract (verified in the working tree: `scan_alias`, `ScanCase`,
`scan_calls`, `OWNED_VALUE`, `install_shim(version=None)` delegating `show-options|display-message|run-shell`), and
mutations that prove the tests bite.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: bind_repeat.tmux   (landed S1 of T1 + T1.S2 gate + T2.S1 scan_alias; LAST LINE is the S2 marker quoted in Deliverable)
  why: replace that marker with the block under "Implementation Patterns" verbatim (helper-path check, ALIAS_VALUE, rollback_fail, write_alias, the state case, new S3 marker).
  gotcha: set -u is active; fail()/t()/gate_fail() exist; S1's BASHISMS regex scans this file: no local/[[/eval/declare/read -a/${x//}.
- file: tests/test_registration.py   (23 tests landed: EntryFileTests, ContextTests(GateCase, GATE_SHIM scripted answers), LoadTests, GateTests, GateLoadTests, ScanCase(reset/listing/scan), ScanTests)
  why: MODIFY per the exact code below: DELEGATED + FOREIGN/MIRROR/HELPER/alias_value/write_calls after scan_calls(); install_shim(refuse=); RegistrationCase.value(); ScanCase (NONE moved here, checkout_dir, helper, raw_values, record, scan rewritten); GateLoadTests body; two ContextTests sequences; WriteTests ×8.
  gotcha: the shim's scripted answers (GATE_SHIM) print answers/<cmd>.out for EVERY show-options call — a successful end now needs that file to hold the exact ALIAS_VALUE (confirm read).
- file: plan/001_fdc5bc2c748f/P1M3T2S1/PRP.md   (the contract: scan globals, scan_calls, ScanCase, OWNED_VALUE, "S2/S3/S4 extend assert_load_calls by appending their own calls")
  why: the inputs this item consumes and the oracles it must extend, never weaken.
- file: plan/001_fdc5bc2c748f/P1M3T2S2/research/notes.md   (verified facts §1, decisions §2, hazards §3, drift §4)
  why: every assertion traces to a row; probe_alias_write.sh/.log reproduce them.
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§4 "Alias → helper argument protocol", §5 TPM context)
  why: "#{q:N} shell-quotes each alias argument … $HOME, \", #, spaces, \; inside COMMAND arrive verbatim"; run-shell without -b shows output/exit status; TPM discards stderr → display-message mirror.
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md   (G5, G6, G17, G18)
  why: the alias template is fixed by G6; G17 = $NAME hazard; G18 = default-shell test.
- file: scripts/bind-repeat.sh   (the adapter the alias runs: parse_fields needs exactly 5 args; validates; installs `bind-key -r -T TABLE -- KEY COMMAND` and `prefix[KEY] -> switch-client -T TABLE \; send-keys -K \; refresh-client`; prints NOTHING on success; all its calls are `tmux -N -S "$SOCKET" …`)
  why: the G18 and "runs once" tests prove the five fields through this real code (the bindings appearing on the owned server is the proof); DO NOT EDIT.
- file: tests/brharness.py   (Server.run(*args, check=True, text stdout), Workspace.checkout(name), ws.path(), wait_until(predicate, timeout), ENTRY_POINT; md5 acbb3dbe685c8906cfe919110b13e748)
  why: fixtures and polling; DO NOT EDIT.
- url: https://man.openbsd.org/tmux.1#set-options
  why: "-s server option; -u unsets; NAME=VALUE; array options are NAME[INDEX]=VALUE". Verified: an argv-passed value is stored byte for byte (no format/`$` expansion at set time).
- url: https://man.openbsd.org/tmux.1#command-alias
  why: alias values are expanded when the command is parsed; arguments via #{N}; tmux also expands environment variables and formats in the value — the reason for the path refusal (probed: $x, ${x}, #{x} replaced from the server env).
- url: https://man.openbsd.org/tmux.1#run-shell
  why: "-E stderr to stdout; without -b the command queue waits and output/exit status are shown". The job runs with the target session's default-shell (job_run), /bin/sh when there is none.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/grep.html#tag_20_91_13
  why: `-e` multiple patterns; a bracket expression `[$]` is a literal `$` (no backslash ambiguity); `{` inside brackets is literal.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_06_02  (quoting)
  why: inside sh double quotes `\"` → `"`, `\$` → `$`, `#` and `'` are literal — how ALIAS_VALUE and the messages are built.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh -> bash, Python 3.14, shellcheck 0.12.0, unittest, ruff; zsh at /usr/bin/zsh)
bind_repeat.tmux          # T1.S1 (dir/socket/fail/t) + T1.S2 (gate_fail, check_capabilities) + T2.S1 (scan_alias + state guard); LAST LINE = the S2 marker
scripts/bind-repeat.sh    # the adapter (P1.M2, landed): 5 tagged fields → two bindings; silent on success
tests/
  brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT
  test_adapter.py         # AdapterCase (the adapter's own shim) — untouched
  test_registration.py    # 23 tests; RegistrationCase.install_shim(version=None) delegates show-options|display-message|run-shell
  … other suites untouched
README.md, SPEC.md, PRD.md  # untouched by this item
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: path check + ALIAS_VALUE + rollback_fail + write_alias + state case; ends with "# P1.M3.T2.S3: … go here."
tests/test_registration.py   # MODIFIED: DELEGATED/FOREIGN/MIRROR/HELPER/alias_value/write_calls; install_shim(refuse=); RegistrationCase.value(); ScanCase oracle; 3 sequence edits; WriteTests ×8 (31 tests)
everything else           # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: tmux expands $NAME, ${NAME} and #{…} INSIDE an alias value when the alias is parsed (probed on 3.8a: a
#   helper at '/x/$brp/h.sh' with brp=ZZZ in the server env ran '/x/ZZZ/h.sh'). set-option itself stores the value
#   byte for byte — the hazard is at USE time, which is why the path is refused, not escaped. '$/' and '$.' stay literal.
# CRITICAL: a backslash in the helper path installs intact but is eaten at run time by tmux's double-quoted string
#   parser (probed: 'a\b/h.sh' -> 'ab/h.sh', "No such file", rc 127, shown in view mode). Do not test run time for '\';
#   report as SPEC drift (G6 lists '\' as a fixture character). A single quote breaks the sh string (probed, rc 2).
# CRITICAL: the shim delegates by "$1 $2 $3 $4" == "-N -S <owned socket> WORD". This item adds set-option (the entry's
#   writes) and bind-key/list-keys (the adapter job's calls when a test RUNS the alias). Exact-sequence assertions
#   still catch any call the entry should not make; delegated writes land on the REAL server, so before/after state is real.
# CRITICAL: zsh startup on this host takes 2-4 s (/etc/zsh/*). The G18 job is asynchronous for the client: poll
#   (brharness.wait_until, timeout >= 10). `list-keys -1 -T rep -- Left` exits 1 while nothing is bound -> check=False.
# CRITICAL: a detached session has no key table: `send-keys C-b h` never enters prefix. The alias can only be exercised
#   through the command parser (srv.run("bind-repeat", …)) here; "by key" is P1.M4 (PTY client).
# CRITICAL: `set -s -u command-alias` (whole option) RESTORES tmux's six built-in aliases; `set -s -u command-alias[N]`
#   removes one entry. S1's reset() unsets per index. Never hard-code the defaults or FREE_INDEX 6.
# CRITICAL: the record is a SERVER option (SPEC step 3): write with `set-option -s`, read with `show-options -sv`.
#   An unset record answers "invalid option" on stderr (expected at first install) -> every optional read is 2>/dev/null.
# GOTCHA: `$(…)` strips trailing newlines on both write-time and read-time comparisons; consistent, harmless here.
# GOTCHA: `$?` in `cmd || rollback_fail "… (tmux exit $?)"` is expanded while building the argument — the failed call's status.
# GOTCHA: gate_fail's mirror uses `display-message -l` (literal: '#' and '{' in a path are not formats). The mirror is the
#   LAST call of a refusal; the shim logs it; on a real server it is silent (no client).
# GOTCHA: GATE_SHIM (scripted tests) prints answers/<cmd>.out for EVERY `show-options` call unless $5 is "-l". With that
#   file holding ALIAS_VALUE: the listing read yields no indices (no "command-alias[N] " prefix), both record reads yield
#   the value (no entry -> state none, FREE_INDEX 1), and the confirm read passes. Sequence: gate + scan([]) + write_calls(1).
# GOTCHA: the shim log accumulates within a test: `n = len(self.calls())` before the run, slice after. The adapter job's
#   calls appear in the log AFTER the entry's; assert them with their own slice.
# GOTCHA: never %-format Python strings containing `${…}` or `%s\0`; build expected argv by concatenation.
# GOTCHA: dash is not installed: POSIX by inspection (sh -n, shellcheck, BASHISMS). Never create tests/__init__.py.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — what this item adds (the contract T2.S3/S4, T3 and M4 consume)
HELPER=$PLUGIN_DIR/scripts/bind-repeat.sh        # the absolute, physical helper path
ALIAS_VALUE                                      # the alias template with HELPER single-quoted inside the tmux "…"
#   installed: command-alias[SLOT]  raw == ALIAS_VALUE   (SLOT = FREE_INDEX when none, ALIAS_INDEX when owned+stale)
#   record:    @_bind_repeat_alias  == ALIAS_VALUE ;  @_bind_repeat_slot == SLOT   (server options; S1 reads them with -sv)
#   on success: exit 0, no output, no bind-key. On refusal: gate_fail (stderr + message line), exit 1, nothing changed.
```

```python
# tests/test_registration.py
DELEGATED                       # ("show-options", "display-message", "run-shell", "set-option", "bind-key", "list-keys")
FOREIGN, MIRROR                 # the exact refusal line; ["display-message", "-l", FOREIGN]
HELPER                          # "scripts/bind-repeat.sh"
alias_value(helper) -> str      # the entry's ALIAS_VALUE for a helper path (the one place the template lives in tests)
write_calls(socket, slot, value)# the four exact argv lists of one claim
RegistrationCase.value()        # alias_value(realpath(checkout/HELPER))
RegistrationCase.install_shim(version=None, refuse=None)   # refuse: an option name; `set-option … NAME` logs and exits 1
ScanCase.NONE, checkout_dir, helper(), raw_values(), record(), scan()   # the full-load oracle
WriteTests(ScanCase) ×8         # load(), member_line(), run_alias() helpers; the contract table
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/'
        # EXPECTED: exactly " M bind_repeat.tmux" and " M tests/test_registration.py" (S1's landed diff). Anything else → STOP and report.
  - RUN: tail -1 bind_repeat.tmux; grep -c 'def test_' tests/test_registration.py; md5sum tests/brharness.py
        # "# P1.M3.T2.S2: encode the helper path; claim the slot; write the alias and the ownership record go here." ; 23 ; acbb3dbe685c8906cfe919110b13e748
  - RUN: grep -nE 'def install_shim|def scan\(|def assert_load_calls|def test_a_valid_triple|def test_resolution_uses|def dump\(self|def test_the_real_server_at_the_floor|^class ScanTests|^    NONE = |^def scan_calls|^READ_ONLY' tests/test_registration.py
        # the names the edits below refer to; adapt to the landed bodies if they differ (the PRP text is the fallback)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3      # OK before you start (baseline, 23 in registration)

Task 1: MODIFY bind_repeat.tmux — replace the S2 marker line with the block under "Implementation Patterns" verbatim
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # "clean" only; no findings, no directives
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'      # only TMUX_BIN=tmux and t()
  - RUN: tail -1 bind_repeat.tmux     # "# P1.M3.T2.S3: readiness option and concurrent-initializer safety go here."

Task 2: MODIFY tests/test_registration.py — (a) constants/helpers after scan_calls; (b) install_shim + value(); (c) ScanCase oracle;
        (d) GateLoadTests body + two ContextTests sequences; (e) WriteTests before `if __name__ == "__main__":` (all code under "Implementation Patterns")
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 31 "test_… ok", "Ran 31 tests", "OK", no "skipped"
        # a failure here is a bug in the TEST or the copy — never "fix" brharness.py, the adapter, or a sibling suite

Task 3: VALIDATE — Levels 1–4, then the Final Validation Checklist; report the drift notes in the result.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux: REPLACES the line "# P1.M3.T2.S2: encode the helper path; claim the slot; write the alias and the ownership record go here." ----
# P1.M3.T2.S2: encode the helper path; claim a slot; write the alias and the ownership record.
# The alias value is a tmux template. tmux expands #{…} when the alias runs (each alias argument shell-quoted), and it
# ALSO expands $NAME, ${NAME} and #{…} in the value when the alias is parsed (probed on 3.8a: '/x/$HOME/h' ran
# '/x//home/u/h'). set-option stores the value byte for byte, so the hazard is at use time: a path tmux would rewrite
# is refused here, before anything is written. The outer string is parsed by the session's default-shell, where only
# ' quotes everything — so a ' in the path cannot be carried. CR/LF cannot live in an option value.
HELPER=$PLUGIN_DIR/scripts/bind-repeat.sh
CR=$(printf '\r')
LF=$(printf '\n')
case $HELPER in
    *"'"*) gate_fail "plugin path '$PLUGIN_DIR' contains a single quote; the command alias cannot quote it; move the checkout" ;;
esac
case $HELPER in
    *"$CR"*|*"$LF"*) gate_fail "plugin path '$PLUGIN_DIR' contains a line break; move the checkout" ;;
esac
if LC_ALL=C printf '%s\n' "$HELPER" | LC_ALL=C grep -q -e '[$][A-Za-z_0-9{]' -e '#{'; then
    gate_fail "plugin path '$PLUGIN_DIR' contains '\$NAME', '\${NAME}' or '#{'; tmux would expand it in the command alias; move the checkout"
fi
# ALIAS_VALUE: -E merges the helper's stderr into what run-shell shows; without -b run-shell is synchronous and shows
# the exit status. Passed as one argv element: tmux never re-parses it.
ALIAS_VALUE="bind-repeat=run-shell -E \"sh '$HELPER' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""

rollback_fail() {
    # rollback_fail PROBLEM -> put the slot back the way this run found it (write_before, or nothing when it was
    # free), then refuse the way the gate does. Reached only AFTER the alias write succeeded, so the slot exists and
    # the restore can succeed; a half-installed slot must never read as ours nor as a foreign alias to hunt down.
    # The record is not touched: without its entry it proves nothing (S1).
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
    gate_fail "$1; $write_note"
}

write_alias() {
    # write_alias SLOT PREVIOUS -> the alias value at SLOT (free, or ours already), confirmed byte for byte, then the
    # record (value, slot) that proves ownership at the next load. Exactly four server calls.
    write_slot=$1
    write_before=$2
    t set-option -s "command-alias[$write_slot]" "$ALIAS_VALUE" || \
        gate_fail "cannot install the command alias at command-alias[$write_slot] (tmux exit $?); command-alias[$write_slot] was left as it was"
    alias_back=$(t show-options -sv "command-alias[$write_slot]" 2>/dev/null) || alias_back=''
    [ "$alias_back" = "$ALIAS_VALUE" ] || \
        rollback_fail "the command alias at command-alias[$write_slot] does not read back as written"
    t set-option -s @_bind_repeat_alias "$ALIAS_VALUE" || \
        rollback_fail "cannot record ownership of command-alias[$write_slot] (tmux exit $?)"
    t set-option -s @_bind_repeat_slot "$write_slot" || \
        rollback_fail "cannot record ownership of command-alias[$write_slot] (tmux exit $?)"
}

case $ALIAS_STATE in
    none)
        write_alias "$FREE_INDEX" '' ;;
    owned)
        # Ours already: the slot stays where it is. Only a stale value (the checkout moved, the template changed) is
        # rewritten, in place — never at FREE_INDEX — with the old value as the rollback target. An unchanged reload
        # writes nothing (BR7): one read, no set-option.
        alias_current=$(t show-options -sv "command-alias[$ALIAS_INDEX]" 2>/dev/null) || alias_current=''
        if [ "$alias_current" != "$ALIAS_VALUE" ]; then
            write_alias "$ALIAS_INDEX" "$alias_current"
        fi ;;
    foreign|ambiguous)
        # Not ours to touch: not with a record that does not match, not when tmux would run the lowest of two.
        gate_fail "command alias bind-repeat is owned by another configuration; remove it or rename yours" ;;
esac

# P1.M3.T2.S3: readiness option and concurrent-initializer safety go here.
```

**Why this shape**: the three refusals and the state case are one `case`/`if` chain with no loops; every server call is
a `t` call (S1's "never a default server" oracle stays complete); a claim is exactly four calls so tests pin it
byte for byte; the only `$` in messages are escaped for sh and printed literally by `display-message -l`.

```python
# ---- tests/test_registration.py: exact changes ----
# (a) after scan_calls(): constants and helpers
DELEGATED = ("show-options", "display-message", "run-shell", "set-option", "bind-key", "list-keys")
#   the entry's writes and the adapter job's bind-key/list-keys reach the owned server through the shim; the exact
#   call-sequence assertions still catch any call the entry should not make
FOREIGN = "tmux-bind-repeat: command alias bind-repeat is owned by another configuration; remove it or rename yours"
MIRROR = ["display-message", "-l", FOREIGN]   # gate_fail's message-line mirror (TPM discards stderr)
HELPER = "scripts/bind-repeat.sh"


def alias_value(helper):
    """The entry's ALIAS_VALUE for HELPER: the physical helper path single-quoted inside the tmux double-quoted
    string; #{q:…} stays literal (tmux expands them, each alias argument shell-quoted, when the alias runs)."""
    return "bind-repeat=run-shell -E \"sh '" + helper + "' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""


def write_calls(socket, slot, value):
    """The entry's exact calls to claim a slot: the alias write, the byte-for-byte read-back, the record pair."""
    head = ["-N", "-S", socket]
    return [head + ["set-option", "-s", "command-alias[%d]" % slot, value],
            head + ["show-options", "-sv", "command-alias[%d]" % slot],
            head + ["set-option", "-s", SCAN_RECORD[0], value],
            head + ["set-option", "-s", SCAN_RECORD[1], str(slot)]]

# (b) RegistrationCase
    def install_shim(self, version=None, refuse=None):
        """Server-side shim. version=None: delegate ONLY the listed command words (DELEGATED) issued with
        -N -S <owned socket> to the real tmux; a version string: answer -V with `tmux <version>`, nothing else.
        refuse: an option name — `set-option … NAME` is logged and exits 1 without reaching tmux (failure injection).
        Everything is logged; nothing else ever reaches a binary."""
        prefix = ['#!/bin/sh\n', '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "' + self.log + '"\n']
        if version is None:
            owned = '"-N -S ' + self.ws.socket_path + ' %s"'
            pattern = "|".join(owned % word for word in DELEGATED)
            guard = "" if refuse is None else 'case "${6-}" in %s) exit 1 ;; esac; ' % shlex.quote(refuse)
            lines = prefix + ['case "$1 $2 $3 $4" in "-N -S ' + self.ws.socket_path + ' -V"|' + pattern
                              + ') ' + guard + 'exec ' + self.real_tmux + ' "$@" ;; esac\n', 'exit 0\n']
        else:
            lines = prefix + ['case " $* " in *" -V "*) printf \'tmux %s\\n\' ' + shlex.quote(version) + ' ;; esac\n',
                              'exit 0\n']
        with open(self.shim, "w", encoding="utf-8") as handle:
            handle.write("".join(lines))
        os.chmod(self.shim, 0o755)

    def value(self):
        """ALIAS_VALUE as the entry computes it for this suite's checkout (PLUGIN_DIR is a physical path)."""
        return alias_value(os.path.realpath(os.path.join(self.checkout, HELPER)))

# (c) ScanCase: move ScanTests.NONE here (ScanTests inherits it); add the helpers; REPLACE scan()
    NONE = {"state": "none", "index": "", "record_alias": "", "record_slot": "", "matches": ""}
    checkout_dir = None   # a test may point the load at another checkout (odd path characters); default: self.checkout

    def helper(self):
        return os.path.realpath(os.path.join(self.checkout_dir or self.checkout, HELPER))

    def raw_values(self):
        """{index: raw value} of every command-alias entry on the owned server (the real tmux, not the shim)."""
        return {n: self.srv.run("show-options", "-sv", "command-alias[%d]" % n).stdout.rstrip("\n")
                for n in array_indices(self.listing())}

    def record(self):
        """(recorded alias value, recorded slot) as the entry's scan reads them: '' when unset."""
        return tuple(self.srv.run("show-options", "-sv", name, check=False).stdout.rstrip("\n") for name in SCAN_RECORD)

    def scan(self):
        """Loads the checkout's entry against the owned server (delegating shim first on PATH, as for the server's
        jobs) and returns the dumped scan globals. Asserts the WHOLE load against the state the scan reported:
        none | owned -> exit 0, silent, the alias at the claimed slot (none: FREE_INDEX; owned: ALIAS_INDEX when the
        value was stale) is byte for byte this checkout's value, the record is the pair (value, slot) or untouched
        when nothing was written, every other entry and the keys unchanged, and the exact call sequence;
        foreign | ambiguous -> exit 1, the FOREIGN line on stderr and in the message line, nothing changed."""
        socket = self.ws.socket_path
        value = alias_value(self.helper())
        before_keys, before_raw, before_record = self.keys(), self.raw_values(), self.record()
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
            expected.append(head + MIRROR)
        else:
            self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
            if result["state"] == "owned":
                expected.append(head + ["show-options", "-sv", "command-alias[%s]" % result["index"]])
            if result["state"] == "none" or result["record_alias"] != value:   # nothing ours yet, or a stale value
                slot = int(result["free"] if result["state"] == "none" else result["index"])
                expected += write_calls(socket, slot, value)
        self.assertEqual(self.calls()[n:], expected)
        self.assertEqual(self.keys(), before_keys)
        if slot is None:                       # refused, or an unchanged reload: nothing written anywhere
            self.assertEqual(self.raw_values(), before_raw)
            self.assertEqual(self.record(), before_record)
        else:                                  # exactly one slot changed, exactly to our value; the record is the pair
            self.assertEqual(self.raw_values(), dict(before_raw, **{slot: value}))
            self.assertEqual(self.record(), (value, str(slot)))
        return result

# (d) GateLoadTests: REPLACE the body of test_the_real_server_at_the_floor_passes_the_gate_through_both_recipes and DELETE assert_load_calls
    def test_the_real_server_at_the_floor_passes_the_gate_through_both_recipes(self):
        before = self.keys()
        value = self.value()
        claimed = None
        for recipe in ("tpm", "explicit"):
            with self.subTest(recipe=recipe):
                socket = self.ws.socket_path
                indices = array_indices(self.srv.run("show-options", "-s", "command-alias").stdout)   # BEFORE the load
                n = len(self.calls())
                result = self.srv.load_entrypoint(recipe, self.checkout)
                self.assertEqual((result["stdout"], result["stderr"]), ("", ""))
                self.assertEqual(self.keys(), before)
                if claimed is None:      # first load: no alias of ours -> claim the lowest free slot …
                    claimed = next(k for k in range(1, len(indices) + 2) if k not in indices)
                    writes = write_calls(socket, claimed, value)
                else:                    # … second load: ours with the same value -> one read, nothing written (BR7)
                    writes = [head + ["show-options", "-sv", "command-alias[%d]" % claimed] for head in [["-N", "-S", socket]]]
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, indices) + writes)
        self.assertEqual(self.srv.run("show-options", "-sv", "command-alias[%d]" % claimed).stdout.rstrip("\n"), value)

#   ContextTests.test_a_valid_triple_is_accepted_silently_and_names_only_that_socket:
#     BEFORE run_entry:  with open(os.path.join(self.answers, "show-options.out"), "w", encoding="utf-8") as h:
#                            h.write(alias_value(os.path.realpath(os.path.join(ROOT, HELPER))) + "\n")   # the confirm read is answered
#     REPLACE the assertion:  self.assert_calls(gate_calls(socket) + scan_calls(socket, []) + write_calls(socket, 1, alias_value(os.path.realpath(os.path.join(ROOT, HELPER)))))
#     (if the landed test runs the entry with argv0= or a copied entry, use THAT entry's directory instead of ROOT)
#   ContextTests.test_resolution_uses_the_executable_not_cwd_and_the_socket_before_the_first_comma (via dump(entry, tmux)):
#     in dump(), BEFORE the run: write answers/show-options.out with alias_value(os.path.realpath(os.path.join(os.path.dirname(entry), HELPER))) + "\n"
#     REPLACE the assertion:  expected = gate_calls(socket) + scan_calls(socket, []) + write_calls(socket, 1, <that value>) + [["-N", "-S", socket] + PROBE]

# (e) new suite, appended before `if __name__ == "__main__":`
class WriteTests(ScanCase):
    OLD = alias_value("/old/scripts/bind-repeat.sh")   # a previous install at a moved path: stale, ours, rewritten

    def load(self, checkout_dir):
        """scan() with the entry taken from another checkout of the repository (odd path characters)."""
        self.checkout_dir = checkout_dir
        try:
            return self.scan()
        finally:
            self.checkout_dir = None

    def member_line(self):
        return self.srv.run("list-keys", "-1", "-T", "rep", "--", "Left", check=False).stdout.strip()

    def run_alias(self, timeout=5.0):
        """Runs the installed alias once through the real parser and waits for the REAL adapter's work: rep[Left] and
        prefix[Left] bound on the owned server => s, k, t and c arrived intact (x empty: a nonempty extra would have
        been refused and nothing bound). The job's own tmux calls went through the shim to THIS server only."""
        n = len(self.calls())
        self.srv.run("bind-repeat", "Left", "rep", "resize-pane -L 2")   # run-shell job: asynchronous for the client
        brharness.wait_until(self.member_line, timeout=timeout)
        self.assertRegex(self.member_line(), r"(?s)^bind-key\s+-r\s+-T rep\s+Left\s+resize-pane -L 2$")
        self.assertIn("switch-client -T rep", self.srv.run("list-keys", "-1", "-T", "prefix", "--", "Left").stdout)
        for argv in self.calls()[n:]:
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)

    def test_none_claims_the_lowest_free_slot_with_the_template_and_the_record(self):
        self.reset()
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))
        self.assertEqual(self.raw_values(), {1: self.value()})
        self.assertEqual(self.record(), (self.value(), "1"))
        self.assertIn('command-alias[1] "bind-repeat=run-shell -E \\"sh \'%s\' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\\""' % self.helper(), self.listing())
        self.reset({2: "splitp=split-window", 4: "info=show-messages -JT"})   # unrelated aliases stay byte for byte
        self.assertEqual(self.scan(), dict(self.NONE, free="1"))
        self.assertEqual(self.raw_values(), {1: self.value(), 2: "splitp=split-window", 4: "info=show-messages -JT"})

    def test_a_fresh_server_keeps_its_builtin_aliases_and_the_alias_runs_the_real_adapter(self):
        result = self.scan()                      # no reset(): tmux's own default aliases stay; the lowest free slot is claimed
        self.assertEqual(result["state"], "none")
        self.run_alias()

    def test_three_loads_of_an_owned_alias_write_nothing(self):
        self.reset()
        self.scan()
        listing, raw = self.listing(), self.raw_values()
        for _ in range(2):                        # BR7: gate + scan + one read, no set-option (the oracle pins the calls)
            self.assertEqual(self.scan()["state"], "owned")
            self.assertEqual(self.listing(), listing)
            self.assertEqual(self.raw_values(), raw)

    def test_an_owned_alias_with_a_stale_value_is_rewritten_in_place(self):
        self.reset({2: "splitp=split-window", 6: self.OLD}, record=(self.OLD, 6))
        result = self.scan()
        self.assertEqual(result["state"], "owned")
        self.assertEqual(result["free"], "1")                       # FREE_INDEX exists but is NOT where the rewrite goes
        self.assertEqual(self.raw_values(), {2: "splitp=split-window", 6: self.value()})
        self.assertEqual(self.record(), (self.value(), "6"))

    def test_foreign_and_ambiguous_entries_are_refused_and_left_alone(self):
        cases = (({1: "splitp=split-window", 5: "bind-repeat=display-message nope"}, None, "foreign"),
                 ({1: "splitp=split-window", 5: "bind-repeat=display-message nope"}, (OWNED_VALUE, 5), "foreign"),
                 ({2: "bind-repeat=display-message one", 4: "bind-repeat=display-message two"}, (OWNED_VALUE, 2), "ambiguous"))
        for aliases, record, state in cases:
            with self.subTest(aliases=aliases, record=record):
                self.reset(aliases, record)
                before_listing, before_record = self.listing(), self.record()
                self.assertEqual(self.scan()["state"], state)   # exit 1, stderr == FOREIGN, mirror call, nothing changed
                self.assertEqual(self.listing(), before_listing)
                self.assertEqual(self.record(), before_record)

    def test_paths_with_spaces_hash_semicolon_and_backslash_install_intact(self):
        self.load(self.ws.checkout("tag #1;x"))          # installs byte for byte …
        self.run_alias()                                # … and runs (under the harness's /bin/sh)
        self.reset()
        self.load(self.ws.checkout("back\\slash"))       # installs byte for byte; run time is tmux's own limitation (drift)
        self.assertEqual(self.raw_values(), {1: alias_value(os.path.realpath(os.path.join(self.ws.root, "back\\slash", HELPER)))})

    def test_a_dollar_tmux_would_expand_is_refused_before_any_write_and_other_dollars_stay_literal(self):
        for name in ("pay$name", "pay${name}", "pay#{x}", "it's"):
            with self.subTest(name=name):
                self.reset()
                before_listing = self.listing()
                checkout = self.ws.checkout(name)
                socket = self.ws.socket_path
                indices = array_indices(before_listing)
                n = len(self.calls())
                env = dict(self.ws.env, TMUX=socket + ",1,0")
                env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
                proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(checkout, brharness.ENTRY_POINT)],
                                      env=env, cwd="/", capture_output=True, timeout=30)
                self.assertEqual(proc.returncode, 1)
                self.assertIn("plugin path '" + os.path.realpath(checkout) + "'", proc.stderr.decode("utf-8"))
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, indices) + [["-N", "-S", socket] + ["display-message", "-l", proc.stderr.decode("utf-8").rstrip("\n")]])
                self.assertEqual(self.listing(), before_listing)
        self.reset()
        self.load(self.ws.checkout("pay$.load"))         # '$' followed by '.' is literal: installs …
        self.run_alias()                                # … and runs

    def test_the_alias_runs_the_helper_with_all_five_fields_intact_under_zsh(self):   # G18
        self.reset()
        self.scan()
        session = self.srv.run("list-sessions", "-F", "#{session_name}").stdout.strip()
        self.srv.run("set", "-t", session, "default-shell", "/usr/bin/zsh")
        probe = self.ws.path("jobshell")               # control: a job in that session really runs under zsh
        self.srv.run("run-shell", "-t", session + ".0", 'printf %s "${ZSH_VERSION:-not-zsh}" > "%s"' % probe)
        brharness.wait_until(lambda: os.path.exists(probe))
        with open(probe, encoding="utf-8") as handle:
            self.assertNotEqual(handle.read(), "not-zsh")
        self.run_alias(timeout=10.0)                   # zsh startup on this host takes 2-4 s

    def test_a_failed_record_write_rolls_the_alias_back_and_names_the_slot(self):
        for option, written in ((SCAN_RECORD[0], 3), (SCAN_RECORD[1], 4)):
            with self.subTest(option=option):
                self.reset()
                self.install_shim(refuse=option)     # logged, exit 1, never reaches tmux; the rollback does reach it
                before = self.listing()
                socket = self.ws.socket_path
                n = len(self.calls())
                env = dict(self.ws.env, TMUX=socket + ",1,0")
                env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
                proc = subprocess.run([SH, "-c", SCAN_DUMP, os.path.join(self.checkout, brharness.ENTRY_POINT)],
                                      env=env, cwd="/", capture_output=True, timeout=30)
                message = "tmux-bind-repeat: cannot record ownership of command-alias[1] (tmux exit 1); command-alias[1] was removed again"
                self.assertEqual((proc.returncode, proc.stderr.decode("utf-8")), (1, message + "\n"))
                head = ["-N", "-S", socket]
                rollback = head + ["set-option", "-s", "-u", "command-alias[1]"]
                mirror = head + ["display-message", "-l", message]
                self.assertEqual(self.calls()[n:], gate_calls(socket) + scan_calls(socket, [])
                                 + write_calls(socket, 1, self.value())[:written] + [rollback, mirror])
                self.assertEqual(self.listing(), before)   # nothing left behind
                self.assertEqual(self.record(), ("", ""))
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # the block above replaces the S2 marker; runs once, after scan_alias, before the S3 marker
  - contract: "claim = 4 `t` calls: set-option -s command-alias[N] V ; show-options -sv command-alias[N] (== V) ; set-option -s @_bind_repeat_alias V ; set-option -s @_bind_repeat_slot N"
  - contract: "owned + unchanged = 1 `t show-options -sv` read, no set-option (BR7). foreign/ambiguous = gate_fail (display-message -l + stderr + exit 1), nothing touched"
  - contract: "P1.M3.T2.S3 inserts its code at '# P1.M3.T2.S3: … go here.' — the alias and the record pair exist there (S1 reads them as `owned`)"
  - contract: "refusals name the path or the slot and a remedy; the mirror is always the last call (TPM discards stderr)"
TESTS (consumed by P1.M3.T2.S3/S4, P1.M4.T2.S1/S2):
  - importable: "alias_value(helper), write_calls(socket, slot, value), FOREIGN, MIRROR, DELEGATED, ScanCase.scan() (full-load oracle: derives expectations from the dumped state), raw_values(), record(), load(checkout_dir), WriteTests.run_alias(timeout)"
  - note: "expected sequences are derived from the LIVE listing and the checkout's real path, never hard-coded"
  - note: "install_shim(refuse=OPTION) injects a failing record write; S3/S4 reuse it for their failure paths"
NO CHANGE: scripts/bind-repeat.sh, tests/brharness.py, tests/test_adapter.py, README.md, PRD.md, SPEC.md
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
ls -l bind_repeat.tmux | cut -c1-10 && tail -1 bind_repeat.tmux            # -rwxr-xr-x ; the S3 marker
ruff check tests/test_registration.py                                     # All checks passed!
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# Expected: 31 "test_… ok", "Ran 31 tests", "OK", no "skipped". Run three times (the zsh test polls up to 10 s; no flake expected).
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3
# Expected: OK, zero skips; every sibling count unchanged + registration 31.
```

### Level 3: Integration Testing (System Validation)

```bash
# WriteTests, the rewritten GateLoadTests and the updated ContextTests ARE the integration run (real 3.8a, both
# recipes, spaced checkout, delegating shim, real adapter job, zsh). Manual echo on a THROWAWAY server:
D=$(mktemp -d); printf 'set -g default-shell /bin/sh\n' > "$D/c"
env -u TMUX -u TMUX_PANE HOME="$D" tmux -S "$D/s" -f "$D/c" new-session -d -s p 'sleep 60'
V="bind-repeat=run-shell -E \"sh '$D/no such/x.sh' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""
env -u TMUX -u TMUX_PANE HOME="$D" tmux -N -S "$D/s" set-option -s 'command-alias[9]' "$V"
env -u TMUX -u TMUX_PANE HOME="$D" tmux -N -S "$D/s" show-options -sv 'command-alias[9]'; echo "rc=$?"   # byte-identical to V
env -u TMUX -u TMUX_PANE HOME="$D" tmux -N -S "$D/s" set-option -s -u 'command-alias[9]'; echo "unset rc=$?"   # the rollback's call
env -u TMUX -u TMUX_PANE HOME="$D" tmux -N -S "$D/s" kill-session -t p; rm -rf "$D"
# Expected: the facts in Gotchas, reproduced. NEVER run the entry with your own environment's TMUX.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail the named tests)

```bash
S=$(mktemp -d) && git ls-files -z | xargs -0 -I{} cp --parents {} "$S"/ 2>/dev/null; cp bind_repeat.tmux "$S"/; cp tests/test_registration.py "$S"/tests/; rm -rf "$S/plan"
# (a) no path refusal:   delete the three refusal blocks (case *"'"*, CR/LF, grep)   -> test_a_dollar_tmux_would_expand… (exit 0 instead of 1)
# (b) grep misses '{':   sed -i "s/\[A-Za-z_0-9{\]/[A-Za-z_0-9]/" "$S"/bind_repeat.tmux   -> same test, subTest pay${name}
# (c) no '#{' pattern:   sed -i "s/ -e '#{'}'//" "$S"/bind_repeat.tmux   -> same test, subTest pay#{x}
# (d) always rewrite:    sed -i 's/if \[ "$alias_current" != "$ALIAS_VALUE" \]; then/if true; then/' "$S"/bind_repeat.tmux   -> test_three_loads_of_an_owned_alias_write_nothing (calls)
# (e) claim at 100:      sed -i 's/^        write_alias "\$FREE_INDEX"/        write_alias 100/' "$S"/bind_repeat.tmux   -> test_none_claims… + ScanTests (slot)
# (f) no confirm read:   sed -i '/alias_back=\$(t show-options -sv "command-alias\[\$write_slot\]"/d' "$S"/bind_repeat.tmux   -> every write sequence + rollback test
#   (also delete the following two lines '[ "$alias_back" …' and 'rollback_fail "the command alias …' so sh -n passes)
# (g) no rollback:       sed -i 's/^    if \[ -n "\$write_before" \]; then/    if false; then/' "$S"/bind_repeat.tmux   -> rollback test (calls, listing)
# (h) template without quotes: replace `\"sh '$HELPER' s#{q:` with `\"sh $HELPER s#{q:` in the ALIAS_VALUE line   -> test_none_claims… (raw value) + fresh-server test (job fails)
# (i) foreign treated as none: sed -i 's/^    foreign|ambiguous)$/    ambiguous)/' "$S"/bind_repeat.tmux   -> test_foreign_and_ambiguous… + S1's foreign tests
# (j) record slot not written: sed -i '/set-option -s @_bind_repeat_slot "\$write_slot"/d' "$S"/bind_repeat.tmux   -> oracle record() in every write test + ScanTests owned case
# Expected: every mutation fails at least its named test; the unmodified tree passes all 31. Run each: cd "$S" && python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean (no directives), bashism grep 0, mode 0755, S3 marker is the last line
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 31 tests … OK` ×3, zero skips
- [ ] Full suite OK, zero skips; `ruff check tests/test_registration.py` clean; `md5sum tests/brharness.py` unchanged
- [ ] `git status --porcelain | grep -v '^.. plan/'` shows exactly ` M bind_repeat.tmux`, ` M tests/test_registration.py`

### Feature Validation

- [ ] none → lowest free slot, raw value == template, record pair, unrelated entries byte-identical; fresh server claims after the six built-ins and the alias runs the real adapter
- [ ] owned unchanged → one read, nothing written, three identical loads; owned stale → rewritten at `ALIAS_INDEX`, record updated, `FREE_INDEX` untouched
- [ ] foreign / ambiguous → exit 1, exact message on stderr and in the message line, array and record byte-identical
- [ ] Path refusals (`'`, `$name`, `${name}`, `#{x}`) name the path and precede any write; `$.`, spaces, `#`, `;` install (and run, except `\` which installs intact only)
- [ ] G18: under `default-shell /usr/bin/zsh` (control job proves it) the five fields reach the real adapter intact

### Code Quality Validation

- [ ] No edit to brharness.py, the adapter, sibling tests or README; S1/S2 helpers reused (`t`, `gate_fail`, `scan_calls`, `self.shim`, `calls()`, `keys()`, `reset()`), nothing copied
- [ ] No arrays, `local`, `[[`, `eval`, `set -f`, IFS changes; every server call through `t`; expected sequences derived from the live server and the real checkout path
- [ ] Record written with `set-option -s` — the scope S1's `-sv` reads pin; S1's test bodies unchanged (only the shared oracle and three sequence assertions changed)

### Documentation & Deployment

- [ ] Report in the result: the drift notes (research/notes.md §4 — `#{…}` refusal beyond G17; `\` installs intact but is broken at run time by tmux; two record writes instead of one command list; `$N` refused conservatively) and the contracts for S3/S4 (record pair, `install_shim(refuse=)`, oracle extension rule)
- [ ] No PRD/SPEC change made; no README change in this item

---

## Anti-Patterns to Avoid

- ❌ Don't escape the path into the template and hope — refuse what tmux would expand; don't drop the single quotes or `#{q:…}`
- ❌ Don't pass the value through a shell string that tmux re-parses (one argv element via `t`), and don't skip the byte-for-byte confirm
- ❌ Don't write at `FREE_INDEX` when the alias is owned (rewrite in place), don't rewrite an unchanged value, don't touch a foreign or ambiguous entry
- ❌ Don't leave a half-installed slot on failure, don't roll the record back, don't suppress the message-line mirror
- ❌ Don't hard-code slot 6 or the six defaults; don't "clear" fixtures with `set -s -u command-alias`; don't run the entry with your own `TMUX`
- ❌ Don't weaken S1's exact-sequence oracles — extend them (`write_calls`, the owned read, the mirror); don't edit brharness.py, the adapter or sibling suites to make this pass

---

**Confidence Score**: 8/10 — every tmux behavior the code and tests rest on was probed on the real 3.8a server (write round-trip, `$`/`#{…}` expansion layer, path characters, zsh), the landed S1 contract was read from the working tree, and the shell and test code are complete. Residual risks: the two ContextTests bodies are adapted by rule (preflight prints them), and `$N` positional expansion is refused conservatively without a probe.
