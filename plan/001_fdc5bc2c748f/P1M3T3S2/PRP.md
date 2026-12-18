---
name: "PRP P1.M3.T3.S2 — Synchronous source-file with recursion guard and error propagation (bind_repeat.tmux, tests/test_registration.py)"
description: |
Adds to `bind_repeat.tmux` (a) a recursion guard as the FIRST server call of every load — `t show-options -gv
@_bind_repeat_sourcing` is `1` → `gate_fail "declarations file must not load the plugin or TPM"` (G11), placed right
after `t()` and before the capability gate; (b) inside S1's `load_file()`, replacing its S2 marker: `t set-option -g
@_bind_repeat_sourcing 1; file_err=$(t source-file "$FILE" 2>&1); file_rc=$?; t set-option -gu …; ` then fail iff
`file_rc != 0` OR `$file_err` matches `*" returned "[1-9]*` (PROBED: `source-file` exits 0 when a failing
declaration is followed by a successful one — rc alone cannot detect it) → `gate_fail "failed to source $FILE: <first
line>"`, exit 1, alias/record/readiness untouched (G1). ONE tmux argument, synchronous, never `sh -c`, never `-b`.
Tests: `DELEGATED` gains `source-file`; `gate_calls()` prepends `GUARD_READ` (10 sequences) + the one literal at
~486; `reset()` unsets the flag; `scan(file=, refused=, source_error=, inner=)`; S1's "nothing is sourced yet" test
becomes "sourced once"; new `SourceTests` ×5. 44 → 49 tests. Docs: none.
---

## Goal

**Feature Goal**: After P1.M3.T3.S1 has validated `FILE`, `bind_repeat.tmux` sources exactly that path synchronously in
a **new tmux parse**, as ONE argv element (`t source-file "$FILE"` — never a constructed shell command, never `eval`,
never `sh -c`, never `run-shell -b`), wrapped in a recursion flag the entry refuses to run under. Every failure of the
file — tmux parse error, a failing `bind-repeat` declaration, a `run-shell` inside the file that fails, a file that
loads the plugin or TPM — is reported as one `tmux-bind-repeat: failed to source FILE: <first error line>` on stderr
and in the message line, exit 1, **without touching the registered alias, the ownership record or
`@bind-repeat-ready`** (G1). A valid file yields exit 0, silent, its declarations bound.

**Deliverable**: MODIFY `bind_repeat.tmux` (guard block after `t()`; the source block inside `load_file()` replacing
S1's `# P1.M3.T3.S2: …` marker); MODIFY `tests/test_registration.py` (constants, `DELEGATED`, `gate_calls()`,
GateTests ~486, `ScanCase.reset()/sourcing()/scan()`, S1's fixture default + one test name, new `SourceTests` ×5).
Nothing else — no README/SPEC/PRD/adapter/harness change.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 49 tests … OK`
×3, zero skips; full suite green; `sh -n` + `shellcheck` clean (no directives); bashism grep 0; `ruff check
tests/test_registration.py` clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged; both probes
reproduce; every Level 4 mutation fails a named test; `git status --porcelain | grep -v '^.. plan/'` shows only
` M bind_repeat.tmux`, ` M tests/test_registration.py` (plus whatever S1 left uncommitted).

## User Persona

**Target User**: the implementing agent; then P1.M3.T3.S3 (file-failure semantics and TPM-visible diagnostics — builds
on this item's `gate_fail` line and the mirror), P1.M3.T4.S1 (orchestration, output discipline, double-load guard),
P1.M4.T2.S1 (cold start via both recipes — the TPM recipe relies on the file being sourced here), P1.M5.T3.S1
(documents the new stderr line), and end users who want TPM to be the last line of `tmux.conf`.

**Use Case**: (1) `set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"` before the TPM runner: the plugin
registers the alias, then sources the file in a fresh parse so `bind-repeat` resolves (PRD "Why not inline?": tmux
expands aliases while parsing). (2) A typo in one declaration: the other declarations are installed, one line names
the file and the adapter's diagnostic for the bad key (BR8), the alias still works. (3) The file (or TPM, run from
the file) loads the plugin again: the inner entry refuses immediately with "declarations file must not load the plugin
or TPM", the outer load reports it with the path, one alias remains.

**User Journey**: tmux runs `bind_repeat.tmux` → **guard read** (flag set? → refuse now, nothing else) → gate → scan →
state case → `load_file`: read `@bind-repeat-file` → `''`: done → validate → **set flag → `source-file "$FILE"` →
unset flag** → no failure: exit 0 silent, declarations bound / failure: `display-message -l` + one stderr line, exit 1,
alias and readiness intact.

**Pain Points Addressed**: `source-file` exit status that hides a bad declaration followed by a good one (probed);
infinite recursion when the file runs the plugin or TPM; a file error uninstalling a good alias (G1); TPM discarding
stderr (G12); errors without a path (tmux gives line info only for parse errors).

## Why

- **Business value**: PRD §2 ("Without TPM: … `source-file ~/.config/tmux/repeat-keys.conf`" and "**Why not inline?**
  tmux expands aliases while parsing, not while executing … A separate parse is required"), BR7 (reload idempotence:
  the file is re-sourced on every load), BR8 (bad input local to the offending declaration; give the file and a
  remedy), SPEC step 5 ("source the one literal file synchronously in a **new parse** using tmux arguments, not a
  constructed shell command … Guard recursive sourcing; the file must not load the plugin or TPM. Propagate file
  errors with path/line where available. An invalid file does not uninstall a valid alias"), step 6 ("Never load
  asynchronously (`run-shell -b`) on the registration path"), Diagnostics ("TPM may discard stdout/stderr; also
  surface a concise tmux message").
- **Integration**: consumes S1's `FILE`, `load_file()`, `FileTests`, `scan(file=, refused=)`; S3's `gate_fail`,
  `t()`, `LF`; S4's refusal branches. Produces: the guard (`GUARD_READ`), the three sourcing calls (`GUARD_SET`,
  `source-file PATH`, `GUARD_UNSET`), the message `SOURCE_FAILED`, `scan(source_error=, inner=)`, `SourceTests`.
- **Problems solved**: nothing sources the file yet (S1 stops at validation); no guard exists (G11); rc-based failure
  detection would silently pass the most common error shape.

## What

1. **Input**: the tree after S1 lands (44 tests: `load_file()` with `FILE`/`file_bad`, `FILE_READ`, `FileTests` ×5;
   preflight verifies). `@_bind_repeat_sourcing` is a **global session** option (probed: a `run-shell` job inside a
   sourced file reads it with `-gv`; `-sv` does not see it).
2. **Logic**:
   | Step | Behavior |
   | --- | --- |
   | guard (top of file, after `t()`) | `case $(t show-options -gv "$SOURCING" 2>/dev/null) in 1) gate_fail "declarations file must not load the plugin or TPM" ;; esac` — the FIRST server call of every load; an unset option (rc 1) or any other value passes. |
   | set | `t set-option -g "$SOURCING" 1` |
   | source | `file_err=$(t source-file "$FILE" 2>&1); file_rc=$?` — ONE argv element; stdout and stderr merged; the file is parsed by the server in a new parse, so the alias S3/S4 just wrote is expanded (probed P9). |
   | unset | `t set-option -gu "$SOURCING" 2>/dev/null \|\| :` — ALWAYS, before any decision (unsetting an unset option is rc 0). |
   | decide | `[ "$file_rc" -ne 0 ]` OR `case $file_err in *" returned "[1-9]*) …` → `gate_fail "failed to source $FILE: ${file_err%%"$LF"*}"`; `[ -n "$file_err" ] || file_err="tmux exited $file_rc"` first. First line only (probed P4: tmux prints only the first parse error; P5/P7: the job's stderr line is first, `'CMD' returned N` second). |
   | never | `clear_ready`, `write_alias`, `eval`, `sh -c`, `run-shell -b`, a second read of `@bind-repeat-file`, leaving the flag set on any path, uninstalling anything. |
3. **Output**: success → exit 0, silent, the flag unset, bindings present; failure → exit 1, one `tmux-bind-repeat:`
   line on stderr and in the message line (the mirror is the last call), the flag unset, alias/record/ready untouched.
4. **Docs**: none (no user-facing/config/API surface change). Report the new stderr line for P1.M5.T3.S1.
5. **Out of scope**: TPM-visible diagnostics fixtures and file-failure semantics beyond this contract (S3); output
   discipline, double-load guard (T4.S1); README (P1.M5).

### Success Criteria

- [ ] A valid declarations file is sourced once per load: `list-keys -T TABLE` shows the members, `prefix` the
      dispatchers, exit 0 silent, ready `1`, flag unset afterwards; a reload re-sources it, still silent
- [ ] A bad `bind-repeat` line between good ones: the good ones (before AND after) are installed; exit 1; stderr =
      `failed to source PATH: <adapter's diagnostic line>`; ready `1`; alias and record byte-identical; flag unset
- [ ] A tmux parse error: nothing in the file runs; exit 1; the line contains `PATH:2:` from tmux; ready `1`
- [ ] A file that runs the plugin: the inner entry makes exactly two calls (guard read, mirror) and exits 1 with
      `declarations file must not load the plugin or TPM`; the outer load reports it with the path; ONE alias; ready `1`
- [ ] An entry started while the flag is set refuses with exactly two calls before the gate; `reset()` clears the flag
- [ ] 49 tests, 0 skips; shellcheck/ruff clean; harness untouched; no `eval`/`sh -c`/`-b`

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete shell for both blocks, every Python change relative to S1's landed file (constants, the shim word,
the sequence builder, the one literal, `reset`, the full new `scan()` success branch, S1's two edits, the new suite in
full), the probed tmux facts behind each assertion with the reproduction commands, and mutations that prove the tests
bite. Where S1's landed names differ from its PRP text, preflight prints them and the PRP text is the fallback.

### Documentation & References

```yaml
# MUST READ - Include these in context window
- file: plan/001_fdc5bc2c748f/P1M3T3S2/research/notes.md + probe_source.py + probe_source.log + probe_rc.py + probe_rc.log   (P1–P14, A–I)
  why: every assertion traces to a probed row; reproduce with `python3 -B plan/001_fdc5bc2c748f/P1M3T3S2/research/probe_source.py | sed -E 's#/tmp/br-s2-[a-z]+-[A-Za-z0-9_]+#/tmp/PROBE#g' | diff - <(sed -E 's#/tmp/br-s2-[a-z]+-[A-Za-z0-9_]+#/tmp/PROBE#g' plan/001_fdc5bc2c748f/P1M3T3S2/research/probe_source.log)` (same for probe_rc)
  critical: fact B — `source-file` exits 0 when a failing declaration is followed by a successful one; the output decides. P2 — a parse error runs NOTHING in the file and prints `PATH:LINE:` on stdout; P3/P5 — runtime failures continue and print on stderr/stdout respectively, hence `2>&1`
- file: plan/001_fdc5bc2c748f/P1M3T3S1/PRP.md   (the CONTRACT that lands before this item: load_file(), FILE, FILE_READ, FileTests.fixture()/commands()/file_reads(), scan(file=, refused=), the marker `# P1.M3.T3.S2: source "$FILE" here …`)
  why: this item replaces that marker and extends that oracle; S1's contract said S2 "appends source-file after FILE_READ" — this item appends THREE calls (set flag, source, unset flag) because the guard needs them
  gotcha: S1's tests assert `assertNotIn("source-file", …)` only for unset/refused files — still true; its "accepted and nothing is sourced yet" test must change (Task 2g)
- file: bind_repeat.tmux   (line 9 fail; 38 t(); 46 gate_fail = `t display-message -l "tmux-bind-repeat: $1" || :; fail "$1"`; LF ~160; S1's load_file at the end)
  why: two anchored edits — the guard goes between `t()` and `# P1.M3.T1.S2`, the source block replaces the marker inside load_file
  gotcha: set -u (assign file_err/file_rc before use); the BASHISMS regex scans this file (no local/[[/eval/declare/read -a/${x//}); `${x%%"$LF"*}` is POSIX; every server call through t(); gate_fail exits
- file: tests/test_registration.py   (44 tests after S1; DELEGATED 102; gate_calls 72; GateTests literal ~486; mirror_call 119; ScanCase.reset ~496, scan ~526; FileTests at the end before `if __name__`)
  why: MODIFY per the exact code below; reuse self.srv.run, self.calls(), mirror_call(), raw_values(), record(), ready()
  gotcha: the shim delegates DELEGATED words to the OWNED server and logs everything; the server's run-shell jobs inherit the shim-first PATH, so the adapter and any entry the file runs also go through it (one log, in order)
- file: tests/brharness.py   (md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT; ENTRY_POINT, REPO_ROOT; load_entrypoint(recipe, checkout, declarations=None))
  why: `load_entrypoint` already takes a declarations path — read its docstring before using it in Level 3
- file: SPEC.md   step 5, step 6, Diagnostics; plan/001_fdc5bc2c748f/architecture/spec_gaps.md   G1, G11, G12
  why: the contract; do NOT edit
- url: https://man.openbsd.org/tmux.1#source-file
  why: "path … expanded as a format"; the file is parsed and executed by the server; `-q` is not used
- url: https://man.openbsd.org/tmux.1#run-shell
  why: without -b the job is synchronous and the command waits for it; -E merges the job's stderr into what is shown (why the adapter's diagnostic reaches source-file's output)
- url: https://man.openbsd.org/tmux.1#show-options
  why: -v value only; -g global session scope; an unset option is an error (rc 1) — the guard's `$(… 2>/dev/null)` yields '' then
- url: https://github.com/tmux/tmux/blob/3.8a/cmd-source-file.c   and   https://github.com/tmux/tmux/blob/3.8a/cmd-run-shell.c
  why: the code behind facts B/P5 — run-shell reports `'CMD' returned N` as a message and the CLI exit status follows the last reported job; the probe is the ground truth, this explains it
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh, Python 3.14, shellcheck 0.12.0, unittest, ruff; tests run as uid 1000)
bind_repeat.tmux          # T1 gate, T2.S1 scan_alias, S2 path/ALIAS_VALUE, S3 readiness+write_alias+state case, S1 load_file (FILE validated; S2 marker inside)
scripts/bind-repeat.sh    # the adapter (P1.M2) — DO NOT EDIT
tests/
  brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT
  test_registration.py    # 44 tests after S1 (… FileTests ×5); DELEGATED lacks source-file
  … other suites untouched
README.md                 # unchanged by this item
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: guard block after t(); load_file sources FILE behind the flag and propagates failures
tests/test_registration.py   # MODIFIED: SOURCING/GUARD_*/RECURSION/SOURCE_FAILED; DELEGATED+source-file; gate_calls(); ~486; reset()/sourcing(); scan(file=, refused=, source_error=, inner=); SourceTests ×5 → 49 tests
everything else           # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: `tmux source-file FILE` exits 0 when a failing run-shell line is followed by a successful one (fact B, P10).
#   NEVER decide on rc alone: also match `*" returned "[1-9]*` in the captured output.
# CRITICAL: config-file errors arrive on BOTH streams: parse errors and run-shell failures on stdout (messages),
#   runtime errors like `can't find window` on stderr. Capture with 2>&1 and report the first line only.
# CRITICAL: a parse error runs NOTHING in the file (P2) — the entry does not need to (and must not) pre-validate
#   tmux syntax; it reports tmux's `PATH:LINE:` line. A failing declaration is a run-shell failure: tmux continues.
# CRITICAL: the flag is a GLOBAL SESSION option (-g); the guard reads -gv. -sv would never see it (P6g).
# CRITICAL: never `clear_ready` on a file problem (G1, S4's contract): readiness is alias usability; the alias is fine.
# CRITICAL: `set -u`: `file_err=$(…)`, `file_rc=$?` — `$?` must be read IMMEDIATELY after the assignment (the next
#   command overwrites it); assign both before the unset call.
# CRITICAL: `${file_err%%"$LF"*}` needs LF (defined in the T2.S2 block); `$(…)` strips trailing newlines only.
# GOTCHA: gate_fail issues exactly ONE call (`display-message -l TEXT`) then exits 1 — the mirror is the last logged
#   call of a failing load; the inner entry's mirror is logged between the outer `source-file` and the outer unset.
# GOTCHA: `display-message -l` with no attached client is silent and rc 0 (P13) — it never pollutes captured output.
# GOTCHA: the GATE_SHIM (GateCase) answers `show-options` from <answers>/show-options.out or .rc when a test writes
#   them; the guard's read gets the same answer (≠ '1', or an rc that yields '') and passes — only the sequence
#   changes (one leading call), which `gate_calls()` absorbs.
# GOTCHA: SCAN_DUMP's trap prints `${VAR-}` — an entry that dies at the guard prints six empty fields; test the
#   guard directly with subprocess (not through scan()).
# GOTCHA: the checkout path has a SPACE (ws.checkout()); inside the fixture's tmux double-quoted run-shell string a
#   space is fine, and `sh '<path>'` single-quotes it for /bin/sh.
# GOTCHA: never %-format Python strings containing '${…}' or '#{'; never create tests/__init__.py.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — the load after this item
#   GUARD read ─(flag=1)→ gate_fail "declarations file must not load the plugin or TPM", exit 1 (two calls total)
#      │ flag unset/other
#      └→ gate → scan → case: none|owned → alias + ready 1 ─→ load_file: '' → done ; valid → FILE
#                                                           └→ set flag → source-file "$FILE" → unset flag
#                                                                ├→ clean → exit 0, declarations bound
#                                                                └→ failed → gate_fail "failed to source FILE: <line>", exit 1 (alias, ready untouched)
```

```python
# tests/test_registration.py
SOURCING = "@_bind_repeat_sourcing"                       # GLOBAL SESSION option (probed P6): 1 only while load_file sources
GUARD_READ = ["show-options", "-gv", SOURCING]            # the FIRST call of every load (gate_calls() prepends it)
GUARD_SET = ["set-option", "-g", SOURCING, "1"]
GUARD_UNSET = ["set-option", "-gu", SOURCING]
RECURSION = "tmux-bind-repeat: declarations file must not load the plugin or TPM"
SOURCE_FAILED = "tmux-bind-repeat: failed to source %s: %s"   # (file, first line of what source-file reported)
# scan(file=None, refused=None, source_error=None, inner=None)
#   source_error: the exact stderr line (exit 1) when sourcing a validated file fails; inner: the calls a run-shell
#   inside the file makes through the shim, expected between source-file and the flag's removal
class SourceTests(ScanCase):  fixture = FileTests.fixture; adapter_line(key, table, command); table(name); 5 tests
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && grep -nE '^t\(\)|^gate_fail\(\)|^LF=|^load_file\(\)|^load_file$|P1\.M3\.T3\.S2|SOURCING' bind_repeat.tmux
        # EXPECTED: t(), gate_fail, LF, load_file(), `load_file` as the last line, the S2 marker inside load_file; no SOURCING yet.
        #   If load_file is absent, S1 has not landed — STOP and report (do not implement S1).
  - RUN: grep -nE '^DELEGATED =|^def gate_calls|^def mirror_call|^class (FileTests|GateTests|ScanCase)|^FILE_READ =|^    def (scan|reset|fixture)\(|^if __name__' tests/test_registration.py; grep -c 'def test_' tests/test_registration.py; md5sum tests/brharness.py
        # DELEGATED (no source-file yet), gate_calls, mirror_call, GateTests, ScanCase, FileTests, FILE_READ present; 44; acbb3dbe685c8906cfe919110b13e748
  - RUN: grep -nE 'gate_calls\(' tests/test_registration.py | wc -l; grep -nE '\[\x27-V\x27\]|\["-V"\]' tests/test_registration.py
        # 10 uses of gate_calls(); the only literal `-V` outside gate_calls is GateTests' version-shim refusal (~486) — note its line and `head` spelling
  - RUN: grep -nE 'nothing_is_sourced|display-message -p loaded|assertNotIn\("source-file"' tests/test_registration.py      # S1's pieces Task 2 edits
  - RUN: python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3      # OK (44) before you start, else STOP and report
  - RUN (both reproduce; the sed normalises the random temp-dir names):
        for p in probe_source probe_rc; do python3 -B plan/001_fdc5bc2c748f/P1M3T3S2/research/$p.py | sed -E 's#/tmp/br-s2-[a-z]+-[A-Za-z0-9_]+#/tmp/PROBE#g' | diff - <(sed -E 's#/tmp/br-s2-[a-z]+-[A-Za-z0-9_]+#/tmp/PROBE#g' plan/001_fdc5bc2c748f/P1M3T3S2/research/$p.log) && echo "$p reproduced"; done
        # EXPECTED: both "reproduced" (facts B, P2, P5, P6, P7, P9 are the ones the tests lean on)

Task 1: MODIFY bind_repeat.tmux — (a) INSERT the guard block right after the `t()` function and BEFORE the line
        `# P1.M3.T1.S2: version floor and capability gate …`; (b) REPLACE S1's marker line inside load_file()
        (`# P1.M3.T3.S2: source "$FILE" here …`) with the source block (both in "Implementation Patterns")
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # "clean" only; no findings, no directives
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: grep -nE '(^|[^-])\btmux\b|sh -c|run-shell -b' bind_repeat.tmux | grep -v '^[0-9]*:#'    # only TMUX_BIN=tmux and t(); no sh -c, no -b
  - RUN: tail -1 bind_repeat.tmux && grep -nE 'SOURCING|source-file' bind_repeat.tmux            # `load_file`; SOURCING at the guard and in load_file
  - NOTE: the suite is RED now (one leading call everywhere, three trailing calls on sourced loads) — Task 2's job

Task 2: MODIFY tests/test_registration.py — (a) constants after S1's `NOT_READABLE = …`; (b) `DELEGATED` gains
        `"source-file"`; (c) `gate_calls()` prepends `head + GUARD_READ` (docstring: "the guard read, then the gate's
        exact five server calls"); (d) GateTests ~486: prepend the guard read to the literal list; (e) `reset()` unsets
        the flag + `sourcing()`; (f) `scan()` new signature and success branch; (g) S1's `FileTests`: default fixture
        text `# no declarations\n` and rename `test_a_readable_absolute_file_is_accepted_and_nothing_is_sourced_yet` →
        `…_and_is_sourced_once` (its docstring: "S2 sources it right after the read"); (h) `SourceTests` before
        `if __name__ == "__main__":` (all code below)
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 49 "test_… ok" (SourceTests ×5 visible), "Ran 49 tests", "OK", no "skipped"

Task 3: VALIDATE — Levels 1–4, then the Final Validation Checklist; report for P1.M5.T3.S1: the new stderr lines
        (`SOURCE_FAILED % (path, line)` and `RECURSION`), and for P1.M3.T3.S3: the mirror is already issued here.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux (a): INSERT immediately after the closing `}` of t() and before `# P1.M3.T1.S2: …` ----
# P1.M3.T3.S2: recursion guard (G11). load_file below sources the declarations file with @_bind_repeat_sourcing set;
# that file must not load the plugin or TPM — an entry started from inside it would source the file again, without
# end. Refuse FIRST: before the gate and before any read of the alias array, so such an entry writes nothing. The
# flag is a global session option (probed: a run-shell job inside a sourced file reads it with -gv; -sv cannot).
SOURCING=@_bind_repeat_sourcing
case $(t show-options -gv "$SOURCING" 2>/dev/null) in    # unset: "invalid option", exit 1 -> '' -> not sourcing
    1) gate_fail "declarations file must not load the plugin or TPM" ;;
esac

# ---- bind_repeat.tmux (b): REPLACES S1's marker inside load_file() ----
    # P1.M3.T3.S2: source FILE synchronously in a NEW parse, as ONE tmux argument — never a constructed shell
    # command, never run-shell -b (the load must not return before the declarations are bound, and the alias must
    # exist when tmux parses the file: tmux expands aliases while parsing). The flag marks the parse for the guard at
    # the top of this file and is cleared on every path. tmux continues past a declaration that fails and reports it
    # as a message; source-file's exit status is that of the LAST job that reported one, so a bad declaration
    # followed by a good one exits 0 (probed): the output decides, not the status. A parse error rejects the whole
    # file and names path and line; the path is added here either way. Nothing here uninstalls the alias (G1).
    t set-option -g "$SOURCING" 1
    file_err=$(t source-file "$FILE" 2>&1)   # stdout (messages) and stderr (runtime errors) in one stream
    file_rc=$?
    t set-option -gu "$SOURCING" 2>/dev/null || :   # always; unsetting an unset option succeeds (probed)
    case $file_err in
        *" returned "[1-9]*) file_rc=1 ;;    # a job inside the file failed: "'CMD' returned N" is tmux's report
    esac
    if [ "$file_rc" -ne 0 ]; then
        [ -n "$file_err" ] || file_err="tmux exited $file_rc"
        gate_fail "failed to source $FILE: ${file_err%%"$LF"*}"   # the first reported line only (a path is fine to echo)
    fi
```

**Why this shape**: the guard is the first `t` call so "an entry started from the file writes nothing" is one
assertion on the log (`[GUARD_READ, mirror]`); `gate_fail` gives the mirror TPM users see (G12) and exits, so there
is no fall-through and no `clear_ready`; the flag is unset BEFORE the decision so a failure never leaves it behind
(the next load must not be refused by a stale flag); `${x%%"$LF"*}` is POSIX (no `head`, no `${x//}`); `file_rc=$?`
directly after the assignment (the unset call would overwrite `$?`).

```python
# ---- tests/test_registration.py: exact changes ----
# (a) after S1's `NOT_READABLE = …` line
SOURCING = "@_bind_repeat_sourcing"   # the recursion flag (G11): a GLOBAL SESSION option — a job inside a sourced file reads it with -gv (probed)
GUARD_READ = ["show-options", "-gv", SOURCING]   # the FIRST server call of every load: the guard at the top of the entry
GUARD_SET = ["set-option", "-g", SOURCING, "1"]
GUARD_UNSET = ["set-option", "-gu", SOURCING]
RECURSION = "tmux-bind-repeat: declarations file must not load the plugin or TPM"
SOURCE_FAILED = "tmux-bind-repeat: failed to source %s: %s"   # (file, first line of what source-file reported)

# (b)
DELEGATED = ("show-options", "display-message", "run-shell", "set-option", "bind-key", "list-keys", "source-file")
#   source-file reaches the OWNED server: the declarations file is parsed for real; the adapter jobs it runs go through this shim too

# (c)
def gate_calls(socket):
    """The guard's read, then the gate's exact five server calls, in order: the complete read-only sequence (no set/bind)."""
    head = ["-N", "-S", socket]
    return [head + GUARD_READ, head + ["-V"],
            head + ["show-options", "-s", "command-alias"],
            head + ["display-message", "-p", "#{q:pid}"],
            head + ["run-shell", 'test "#{1}" = x', "x"],
            head + ["run-shell", "-E", 'printf %s "#{q:1}"', "a b"]]

# (d) GateTests, the version-shim refusal (~486): its expected list starts at ["-V"]; the version shim answers EVERY
#     call with `tmux <version>` only for -V and nothing otherwise, so the guard read passes silently:
#         refusal = [["-N", "-S", socket] + GUARD_READ, ["-V"], ["display-message", "-l", …   (adapt to that test's spelling)

# (e) ScanCase.reset(): after S1's `self.srv.run("set", "-g", "-u", FILE_OPTION, check=False)`
        self.srv.run("set", "-g", "-u", SOURCING, check=False)   # the recursion flag is P1.M3.T3.S2's to reset too

    def sourcing(self):
        """'' or '1': the recursion flag as the guard reads it (the real tmux, not the shim)."""
        return self.srv.run("show-options", "-gv", SOURCING, check=False).stdout.rstrip("\n")

# (f) ScanCase.scan(): new signature; the success branch of the oracle (the REFUSALS branch is unchanged and gains NO call)
    def scan(self, file=None, refused=None, source_error=None, inner=None):
        """Loads the checkout's entry against the owned server (delegating shim first on PATH) and returns the dumped
        scan globals. file: @bind-repeat-file's value during the load (None: left unset). refused: the exact line the
        load must print, exit 1, AFTER registration — the file is refused, nothing is sourced, the alias stays usable.
        source_error: the exact line the load must print, exit 1, when sourcing a VALIDATED file fails — tmux may
        still have installed the declarations around the bad one (P1.M3.T3.S2). inner: the calls a run-shell inside
        the file makes through the shim, in order, expected between source-file and the flag's removal ([]: none).
        Asserts the WHOLE load against the state the scan reported: none | owned -> … the exact call sequence, ending
        with ONE read of @bind-repeat-file; a validated file is then sourced behind the flag (set, source-file, the
        inner calls, unset) or, when refused, with that line's mirror and nothing else; foreign | ambiguous | changed
        -> exit 1, the state's REFUSALS line on stderr and in the message line, nothing changed, the option not read;
        and readiness: '1' after every successful load, after every file refusal and after every file failure."""
        if file is not None:
            self.srv.run("set", "-g", FILE_OPTION, file)
        socket = self.ws.socket_path
        … (unchanged through the REFUSALS branch and the none/owned write/ready logic) …
        else:
            self.assertEqual((proc.returncode, proc.stderr),                      # S1's refused line OR this item's
                             (1, (refused or source_error).encode("utf-8") + b"\n") if (refused or source_error) else (0, b""),
                             proc.stdout)                                         # source_error line; never both
            … (the none/owned call sequence, unchanged) …
            expected.append(head + FILE_READ)
            if refused:                                          # load_file refused the file: the mirror is the last call;
                expected.append(head + mirror_call(refused))    # nothing was written, cleared or sourced (G1)
            elif file is not None:                               # a validated file: sourced ONCE, behind the flag (G11)
                expected += [head + GUARD_SET, head + ["source-file", file]]
                expected += [head + call for call in inner]     # what the file's run-shell did through the shim
                expected.append(head + GUARD_UNSET)             # always, before any decision
                if source_error:                                # the failure's mirror is the last call
                    expected.append(head + mirror_call(source_error))
        … (keys/raw_values/record assertions unchanged: slot stays None on source_error — nothing was written) …
        self.assertEqual(self.ready(), "" if result["state"] in REFUSALS else "1")   # a failed file KEEPS readiness

# (g) S1's FileTests: `def fixture(self, name="repeat-keys.conf", text="# no declarations\n")` (the old default printed
#     into the capture once sourced); rename test_a_readable_absolute_file_is_accepted_and_nothing_is_sourced_yet ->
#     test_a_readable_absolute_file_is_accepted_and_is_sourced_once, docstring: "… S2 sources it right after the read."

# (h) new suite, before `if __name__ == "__main__":`
class SourceTests(ScanCase):
    """P1.M3.T3.S2: source-file in a new parse behind the recursion guard. A valid file binds its declarations; a bad
    declaration installs the good ones around it and names the file; a parse error rejects the whole file with tmux's
    line; a file that loads the plugin is refused by the guard and leaves ONE alias. Readiness survives all of it (G1)."""

    fixture = FileTests.fixture   # a readable file in a directory this test owns (self.addCleanup)

    def adapter_line(self, key, table, command):
        """The adapter's exact stderr line for one declaration — what tmux carries (-E) into source-file's output."""
        cp = subprocess.run([SH, self.helper(), "s" + self.ws.socket_path, "k" + key, "t" + table, "c" + command, "x"],
                            capture_output=True, timeout=30)
        self.assertEqual(cp.returncode, 1, cp.stdout)
        return cp.stderr.decode("utf-8").rstrip("\n")

    def table(self, name):
        """`list-keys -T NAME` from the real server."""
        return self.srv.run("list-keys", "-T", name).stdout

    def members(self, name):
        """Keys bound with -r in table NAME."""
        return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name), self.table(name)))

    def test_a_valid_file_installs_its_declarations_and_keeps_readiness(self):
        """Sourced once per load in a new parse (the alias was written by a previous CLI call): members and dispatchers
        exist, exit 0 silent, ready '1', the flag never outlives the load; a reload sources it again, still silent."""
        self.reset()
        path = self.fixture(text="bind-repeat Left alpha 'resize-pane -L 2'\nbind-repeat Right alpha 'resize-pane -R 2'\n")
        self.assertEqual(self.scan(file=path)["state"], "none")
        self.assertEqual(self.members("alpha"), ["Left", "Right"])
        self.assertIn("-T prefix Left", self.table("prefix"))
        self.assertEqual((self.ready(), self.record(), self.sourcing()), ("1", (self.value(), "1"), ""))
        self.assertEqual(self.scan(file=path)["state"], "owned")
        self.assertEqual(self.members("alpha"), ["Left", "Right"])          # BR7: no duplicates, nothing else
        self.assertEqual((self.ready(), self.sourcing()), ("1", ""))

    def test_one_bad_declaration_among_good_ones_installs_the_good_ones_and_names_the_file(self):
        """The contract case: line 2 is refused by the adapter, lines 1 and 3 are installed — and source-file still
        exits 0 (probed), so only the output tells. The line names the file and carries the adapter's BR8 diagnostic."""
        self.reset()
        path = self.fixture(text="bind-repeat Up beta 'display-message -p up'\n"
                                 "bind-repeat Any beta 'display-message -p any'\n"
                                 "bind-repeat Down beta 'display-message -p down'\n")
        first = self.adapter_line("Any", "beta", "display-message -p any")
        self.assertEqual(self.scan(file=path, source_error=SOURCE_FAILED % (path, first))["state"], "none")
        self.assertEqual(self.members("beta"), ["Down", "Up"])             # tmux continued past line 2
        self.assertEqual((self.ready(), self.record(), self.raw_values(), self.sourcing()),
                         ("1", (self.value(), "1"), {1: self.value()}, ""))

    def test_a_parse_error_rejects_the_whole_file_and_names_path_and_line(self):
        """tmux parses the whole file before running any of it: nothing is bound, and tmux's own `PATH:LINE:` text
        (on stdout) is the first reported line."""
        self.reset()
        path = self.fixture(text="bind-repeat Up beta 'display-message -p up'\nthis-is-not-a-command\n")
        line = "%s:2: unknown command: this-is-not-a-command" % path
        self.assertEqual(self.scan(file=path, source_error=SOURCE_FAILED % (path, line))["state"], "none")
        self.assertEqual(self.table("beta"), "")
        self.assertEqual((self.ready(), self.raw_values(), self.sourcing()), ("1", {1: self.value()}, ""))

    def test_a_file_that_loads_the_plugin_is_refused_by_the_recursion_guard_and_leaves_one_alias(self):
        """run-shell of the entry from inside the declarations file: the inner entry reads the flag and refuses with
        exactly two calls (no gate, no scan, no write, no second source-file); the outer load reports it with the
        path; the one alias, the record and readiness are untouched; the flag is gone."""
        self.reset()
        self.assertEqual(self.scan()["state"], "none")
        path = self.fixture(text='run-shell -E "sh \'%s\'"\n' % os.path.join(self.checkout, brharness.ENTRY_POINT))
        n = len(self.calls())
        self.assertEqual(self.scan(file=path, source_error=SOURCE_FAILED % (path, RECURSION),
                                   inner=[GUARD_READ, mirror_call(RECURSION)])["state"], "owned")
        inner = [argv for argv in self.calls()[n:] if argv[3:] == GUARD_READ]
        self.assertEqual(len(inner), 2)                                      # the outer guard read, then the inner entry's only read
        self.assertNotIn(["set-option", "-s", "command-alias[2]", self.value()], self.calls()[n:])   # no second slot
        self.assertEqual((self.raw_values(), self.record(), self.ready(), self.sourcing()),
                         ({1: self.value()}, (self.value(), "1"), "1", ""))

    def test_the_guard_refuses_an_entry_started_while_the_flag_is_set_before_any_other_call(self):
        """The guard is the first call of the entry: with the flag set, the entry makes exactly the read and the
        mirror, prints RECURSION, exits 1 — before the gate, the scan, any write or any read of @bind-repeat-file."""
        self.reset()
        self.srv.run("set", "-g", SOURCING, "1")
        env = dict(self.ws.env, TMUX=self.ws.socket_path + ",1,0")
        env["PATH"] = os.path.dirname(self.shim) + os.pathsep + env["PATH"]
        n = len(self.calls())
        proc = subprocess.run([SH, os.path.join(self.checkout, brharness.ENTRY_POINT)], env=env, cwd="/",
                              capture_output=True, timeout=30)
        head = ["-N", "-S", self.ws.socket_path]
        self.assertEqual((proc.returncode, proc.stderr), (1, RECURSION.encode("utf-8") + b"\n"), proc.stdout)
        self.assertEqual(self.calls()[n:], [head + GUARD_READ, head + mirror_call(RECURSION)])
        self.assertEqual((self.raw_values(), self.ready()), ({}, ""))     # nothing was registered by this entry
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # guard after t(); source block inside load_file
    contract: "P1.M3.T3.S3 builds its file-failure semantics on SOURCE_FAILED (it may add the TPM-visible diagnostics fixture around this mirror) and must not add clear_ready; P1.M3.T4.S1 keeps the flag set/unset around the ONE source-file call and never makes it -b; neither may move the guard below the gate"
TESTS (consumed by S3, P1.M4.T2.S1, P1.M5.T3.S1):
  - tests/test_registration.py   # SOURCING, GUARD_READ/SET/UNSET, RECURSION, SOURCE_FAILED, scan(source_error=, inner=), ScanCase.sourcing(), SourceTests.fixture/adapter_line/table/members
  - contract: "every later suite that counts the entry's calls starts from gate_calls() (guard read included); P1.M4.T2.S1's cold-start snapshots must take 'options' AFTER a load (the flag is unset by then — no trace)"
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean        # "clean" only; no findings, no directives
grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
grep -nE '(^|[^-])\btmux\b|sh -c|run-shell -b' bind_repeat.tmux | grep -v '^[0-9]*:#'      # only TMUX_BIN=tmux and t()
tail -1 bind_repeat.tmux                                                  # load_file
ruff check tests/test_registration.py                                     # All checks passed!
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# expected: 49 "test_… ok" (SourceTests ×5 visible), "Ran 49 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3      # ×3: OK every time
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3                  # full suite: OK, zero skips
md5sum tests/brharness.py                                                                # acbb3dbe685c8906cfe919110b13e748
# Expected: all green. If failing, debug root cause and fix the implementation — never the harness or a sibling suite.
```

### Level 3: Integration Testing (System Validation)

```bash
# The suite IS the integration test (disposable pinned servers through brharness; never a live or default server).
for p in probe_source probe_rc; do python3 -B plan/001_fdc5bc2c748f/P1M3T3S2/research/$p.py | sed -E 's#/tmp/br-s2-[a-z]+-[A-Za-z0-9_]+#/tmp/PROBE#g' | diff - <(sed -E 's#/tmp/br-s2-[a-z]+-[A-Za-z0-9_]+#/tmp/PROBE#g' plan/001_fdc5bc2c748f/P1M3T3S2/research/$p.log) && echo "$p reproduced"; done
grep -c 'def test_' tests/test_registration.py                           # 49
grep -c 'class SourceTests' tests/test_registration.py                    # 1
git status --porcelain | grep -v '^.. plan/'                              # only bind_repeat.tmux, tests/test_registration.py (plus whatever S1 left uncommitted)
# Optional (read brharness.load_entrypoint's docstring first): a TPM-recipe load with declarations=<fixture> through
# the mimic, then srv.snapshot("keys") shows the members — the real "TPM stays last" flow P1.M4.T2.S1 will assert.
# Expected: both probes reproduce; 49; 1; no other file touched.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail its named tests)

```bash
S=$(mktemp -d) && cp -R bind_repeat.tmux scripts tests "$S"/ && cd "$S"     # scratch copy; the original stays untouched
# M1 delete the `case $file_err in *" returned "[1-9]*` block      -> test_one_bad_declaration_… FAIL (rc 0, silent success)
# M2 decide on $file_err non-empty instead of the " returned " rule -> test_a_valid_file_… with a `display-message -p` line in the fixture FAIL (false failure) [optional check]
# M3 move the guard block below `check_capabilities`               -> test_the_guard_refuses_… and test_a_file_that_loads_… FAIL (inner calls ≠ 2)
# M4 read the guard with -sv                                        -> test_a_file_that_loads_… FAIL (the flag is never seen; recursion continues)
# M5 set the flag with -s instead of -g                             -> same as M4
# M6 delete `t set-option -gu "$SOURCING"`                          -> test_a_valid_file_… FAIL (second scan refused: flag still 1)
# M7 use `fail` instead of `gate_fail` in the guard                 -> test_the_guard_refuses_… and test_a_file_that_loads_… FAIL (no mirror)
# M8 add `clear_ready` before the source gate_fail                  -> SourceTests tests 2/3/4 FAIL (ready '' and CLEAR_READY in the log)
# M9 `t source-file "$FILE"` -> `t run-shell -b "tmux source-file $FILE"` -> grep -b FAIL; test_one_bad_declaration_… FAIL (no error seen)
# Run each: cd "$S" && python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3   ; cd -
# Expected: every mutation fails at least its named test; the unmodified tree passes all 49.
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean (no directives), bashism grep 0, no `sh -c`/`run-shell -b`, `load_file` is the last line
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 49 tests … OK` ×3, zero skips
- [ ] Full suite OK, zero skips; `ruff check tests/test_registration.py` clean; `md5sum tests/brharness.py` unchanged
- [ ] `grep -c 'def test_' tests/test_registration.py` → 49; `SourceTests` present with 5 tests; both probes reproduce

### Feature Validation

- [ ] Valid file: members + dispatchers bound, exit 0 silent, ready `1`, flag unset; reload re-sources it silently
- [ ] Bad declaration among good: good ones installed (before and after), exit 1, `SOURCE_FAILED` with the path and the
      adapter's line, ready `1`, alias/record byte-identical, flag unset (BR7, BR8, G1)
- [ ] Parse error: nothing bound, exit 1, `PATH:2:` from tmux in the line, ready `1`
- [ ] File that loads the plugin: inner entry = `[GUARD_READ, mirror(RECURSION)]`, outer reports with the path, ONE
      alias, ready `1`, flag unset (G11); entry started with the flag set refuses with exactly two calls
- [ ] Every sequence built from `gate_calls()` passes (guard read first); GateTests ~486 updated

### Code Quality Validation

- [ ] Follows S3/S4/S1's patterns: every server call through `t()`; refusals through `gate_fail`; no `clear_ready` on a
      file problem; no new function in the entry
- [ ] No SPEC, PRD, README, adapter, harness or sibling-suite change
- [ ] No `${x//}`/`local`/`[[`/`eval`; no `%`-format of strings containing `${` or `#{`; no `tests/__init__.py`

### Documentation & Deployment

- [ ] Result reports: (1) the new stderr lines — `SOURCE_FAILED % (path, <line>)` and `RECURSION` — for P1.M5.T3.S1;
      (2) P1.M3.T3.S3 can wrap its TPM-visible diagnostics around the existing mirror; (3) no README change needed here
      (S1's paragraph already says "the plugin sources in its own parse right after the alias is registered")

---

## Anti-Patterns to Avoid

- ❌ Don't decide on `source-file`'s exit status alone — a bad declaration followed by a good one exits 0 (probed)
- ❌ Don't pre-validate tmux syntax or parse the adapter's diagnostic — report tmux's/adapter's first line with the path
- ❌ Don't `clear_ready` (or `write_alias`) on a file problem — G1: readiness is alias usability; the alias is fine
- ❌ Don't leave the flag set on any path — unset before deciding; a stale flag refuses the next load
- ❌ Don't read the guard with `-sv` or set it with `-s` — it is a global session option; the inner job reads `-gv`
- ❌ Don't build the path into `sh -c`/`eval` or use `run-shell -b` — one argv element, synchronous (SPEC step 5/6)
- ❌ Don't move the guard below the gate — "an entry started from the file writes nothing" is a two-call assertion
- ❌ Don't use `fail` for a post-socket refusal — TPM discards stderr; `gate_fail` mirrors it (G12)
- ❌ Don't test the guard through `scan()` — the DUMP trap prints empty fields when the entry dies first; use subprocess
- ❌ Don't skip the "bad then good" fixture "because rc is 1" — it is the case the contract's rc rule would miss
