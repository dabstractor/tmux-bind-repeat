---
name: "PRP P1.M3.T3.S1 — Read and validate @bind-repeat-file (bind_repeat.tmux, tests/test_registration.py, README.md)"
description: |
Adds `load_file` at the T3 marker of `bind_repeat.tmux`, called as the file's last line AFTER the alias state case: the
global session option `@bind-repeat-file` is read ONCE per invocation through `t()`; unset/'' → alias only (FILE='');
otherwise the value must be an absolute path without `*?[` (G10: `source-file` globs — probed) naming a readable
regular file (`-f` and `-r`), else `gate_fail` names the value/path (the unreadable case adds a remedy) and exits 1 with
NO source-file attempt, NO `clear_ready` (G1: readiness = alias usability; the alias stays usable). S2 sources FILE
after this; S3 reports. Tests: `ScanCase.scan(file=…, refused=…)` so every existing oracle gains the trailing read;
`FileTests` ×5 (unset/'' alias only; readable absolute accepted incl. space `]` `$` in names; relative + glob refused
verbatim incl. `~`, `$HOME`, a two-path list; missing/directory/chmod-000/list refused with path + remedy, alias and
readiness intact, recovery; read exactly once, never read after an alias refusal). 39 → 44 tests. README: one
"Declarations file (optional)" paragraph after "**Loading.**".
---

## Goal

**Feature Goal**: After the alias is registered (or refused) on every load of `bind_repeat.tmux`, the plugin consults
`@bind-repeat-file` exactly once and validates it before anything is tried: unset or empty → the alias alone is the
product of the load; otherwise a single absolute path free of glob characters that names a readable regular file, made
available as `FILE` for P1.M3.T3.S2. Any other value is refused with one `tmux-bind-repeat:` line naming it (plus a
remedy when the file is not readable) on stderr and in the message line, exit 1, nothing sourced, and the registered
alias, the ownership record and `@bind-repeat-ready` untouched.

**Deliverable**: MODIFY `bind_repeat.tmux` (new `load_file()` + its call replacing the T3 marker; an S2/S3 marker inside
the function); MODIFY `tests/test_registration.py` (`FILE_OPTION`, `FILE_READ`, `NOT_ABSOLUTE`, `NOT_READABLE`,
`reset()` unsets the option, `scan(file=None, refused=None)`, four full-success sequences gain the trailing read, new
`FileTests(ScanCase)` ×5 with `fixture()`/`commands()`); MODIFY `README.md` (one paragraph). Nothing else.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 44 tests … OK`
×3, zero skips; full suite green; `sh -n` + `shellcheck` clean (no directives); bashism grep 0; `ruff check
tests/test_registration.py` clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged; `load_file`
is the last line of `bind_repeat.tmux`; every Level 4 mutation fails a named test; `git status --porcelain | grep -v
'^.. plan/'` shows only ` M bind_repeat.tmux`, ` M tests/test_registration.py`, ` M README.md`.

## User Persona

**Target User**: the implementing agent; then P1.M3.T3.S2 (sources `$FILE` at the marker inside `load_file`),
P1.M3.T3.S3 (propagates file errors), P1.M4.T2.S1 (cold start via both recipes — the TPM recipe relies on this read),
P1.M5.T3.S1/T4.S1 (README consistency), and end users who want TPM to stay the last line of `tmux.conf`.

**Use Case**: (1) `set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"` before the TPM runner: the
declarations are loaded after the alias exists, so TPM can be last. (2) The option is unset: the plugin registers the
alias only and the user sources the file themselves. (3) A typo (`~/.config/…`, `*.conf`, a missing file): one line
names the value or path, the alias still works, nothing random is sourced.

**User Journey**: tmux runs `bind_repeat.tmux` → gate → scan → state case (S4: `none`/`owned` → alias + ready `1`;
`changed`/`ambiguous`/`foreign` → `gate_fail`, exit 1 — **the option is never read**) → `load_file`: one
`show-options -gv @bind-repeat-file` → empty: done, silent; valid: `FILE` set, done (S2 sources here); invalid:
`display-message -l` + one stderr line, exit 1, alias and readiness intact.

**Pain Points Addressed**: `source-file` globbing a `*.conf` pattern or resolving a relative path from the server's cwd
(probed: both happen); TPM users never seeing stderr (mirror, G12); a bad path silently uninstalling or disabling a
perfectly good alias (G1); the option read repeatedly or before the alias verdict.

## Why

- **Business value**: PRD §2 ("The file option is optional; it lets TPM be the last line. Use an absolute path after
  tmux expands `$HOME`"), BR8 ("Give the offending … file and a remedy"), BR9 (no configuration writes); SPEC Public
  interface row `@bind-repeat-file` ("Global session option read once per plugin invocation. Empty/unset: install only
  the alias. Otherwise an absolute, readable file … No glob expansion, list splitting or implicit search"); SPEC step 5
  ("Escape any tmux glob characters or reject an ambiguous path with a clear message … An invalid file does not uninstall
  a valid alias"); SPEC Diagnostics ("Missing file: name the path, leave alias usable").
- **Integration**: consumes S3/S4's `t()`, `gate_fail`, `READY`, the state case and the `ScanCase` oracle. Produces:
  `FILE` (validated absolute path or ''), `load_file()`, the S2/S3 marker inside it; test vocabulary `FILE_OPTION`,
  `FILE_READ`, `NOT_ABSOLUTE`, `NOT_READABLE`, `scan(file=…, refused=…)`, `FileTests.fixture()/commands()`.
- **Problems solved**: nothing reads the option yet; a glob or relative value would be passed straight to `source-file`
  by S2 without this gate.

## What

1. **Input**: the tree after S4 lands (39 tests; preflight below). `@bind-repeat-file` is a **global session** option
   (`-g`), unlike `READY` (server, `-s`).
2. **Logic** (`load_file`, called after the state case):
   | Step | Behavior |
   | --- | --- |
   | read | `FILE=$(t show-options -gv @bind-repeat-file 2>/dev/null) \|\| FILE=''` — ONE `t` call. Unset → `invalid option`, rc 1 (probed P1); `''` → rc 0, empty (P3). |
   | empty | `[ -n "$FILE" ] \|\| return 0` — alias only. |
   | shape | not `/*` → bad; contains `*`, `?` or `[` (quoted-pattern `case`) → bad. Bad → `gate_fail "@bind-repeat-file must be an absolute path without glob characters: $FILE"` — the value verbatim, no expansion, no list split, no `~`/`$HOME` translation by the plugin (P5: the CLI stores `$HOME` literally; the PRD recipe relies on tmux.conf expansion). |
   | file | `[ ! -f "$FILE" ] \|\| [ ! -r "$FILE" ]` → `gate_fail "@bind-repeat-file is not a readable file: $FILE; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only"`. `-f` refuses directories, dangling symlinks, devices (P7: `source-file` on a directory → `Input/output error`). |
   | valid | `FILE` stays set; return. S2 inserts `source-file "$FILE"` at the marker inside the function. |
   | never | `clear_ready`, `write_alias`, any `set-option`, any `source-file`, a second read. |
3. **Output**: success → exit 0, silent, the read is the LAST call of every successful load; refusal → exit 1, one
   `tmux-bind-repeat: …` line on stderr and in the message line (`display-message -l`, the last call), readiness `1`.
4. **Docs**: README "**Declarations file (optional).**" paragraph (Mode A: in place, minimal).
5. **Out of scope**: sourcing (`source-file`, recursion guard G11, error propagation) — S2/S3; the Public interface table
   row and the release rewrite — P1.M5.T4.S1 / P1.M5.T3.S1; output discipline — T4.

### Success Criteria

- [ ] Unset and `''`: the alias is installed/confirmed exactly as before, the option is read exactly once, nothing
      sourced, exit 0 silent, ready `1` — on the first load and on reloads
- [ ] A readable file by absolute path (also with a space, `]`, `$` in its name) is accepted: exit 0 silent, `FILE`
      validated, nothing sourced yet, the read is the last call
- [ ] Relative (`x.conf`, `./x`, `~/x`, `$HOME/x`) and glob (`/etc/*.conf`, `/etc/?.conf`, `/etc/[a].conf`) values →
      exit 1, `NOT_ABSOLUTE` with the value verbatim on stderr + mirror, no `source-file`, no `set-option`, ready `1`,
      alias/record byte-identical
- [ ] Absolute without glob but missing / a directory / unreadable (mode 000) / a two-path list → exit 1, `NOT_READABLE`
      naming the whole value with a remedy, same "nothing else" guarantees; fixing the option recovers silently
- [ ] After an alias refusal (`foreign`) the option is not read at all; exactly one read per successful load
- [ ] README paragraph present after "**Loading.**"; 44 tests, 0 skips; shellcheck/ruff clean; harness untouched

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete shell of `load_file` and its call site, every Python change relative to S4's landed file (constants,
`reset()`, the two new keywords of `scan()`, the four other sequences to extend, the new suite in full), the probed
tmux/sh facts behind each assertion, the exact README paragraph, and mutations that prove the tests bite. Where S3/S4's
landed names differ from their PRP text, preflight prints them and the PRP text is the fallback — never edit
`tests/brharness.py`, the adapter, or a sibling suite.

### Documentation & References

```yaml
# MUST READ - Include these in context window
- file: plan/001_fdc5bc2c748f/P1M3T3S1/research/notes.md + probe_file.py + probe_file.log   (P1–P8)
  why: every assertion and every shell line traces to a probed row; reproduce with `python3 -B plan/001_fdc5bc2c748f/P1M3T3S1/research/probe_file.py`
  critical: P7 — `source-file '/x/*.conf'` RUNS the match and a relative path resolves from the server's cwd: that is why the entry rejects before S2 ever sources
- file: plan/001_fdc5bc2c748f/P1M3T2S4/PRP.md   (the CONTRACT that lands before this item: `changed)/ambiguous)/foreign)` branches, REFUSALS, refusal(result), mirror_call(text), ReloadTests, 39 tests)
  why: `scan(file=…, refused=…)` extends ITS oracle; the alias-refusal branch stays byte-identical and gains no file read
  gotcha: its validation gate "T3 marker is the last line" is S4's — this item replaces that marker; S4 also requires that file errors never call clear_ready (G1)
- file: plan/001_fdc5bc2c748f/P1M3T2S3/PRP.md   (clear_ready, ensure_ready, confirm_alias, rollback_fail, write_alias, the state case, READY, CLEAR_READY, confirm_calls/write_calls)
  why: the functions `load_file` must NOT use; `write_calls()` ends with the confirm reads — the file read is appended after them
- file: bind_repeat.tmux   (line 9 fail; 38 t; 46 gate_fail = `t display-message -l "tmux-bind-repeat: $1" || :; fail "$1"`; S3 block 158–248; last line `# P1.M3.T3.S1: … go here.`)
  why: two anchored edits — the function replaces the marker, the call is the new last line
  gotcha: set -u (initialise `file_bad=''`); the BASHISMS regex scans this file (no local/[[/eval/declare/read -a/${x//); every server call through t(); `gate_fail` exits, so no fall-through
- file: tests/test_registration.py   (39 tests after S4; READY/CLEAR_READY ~116; REFUSALS/mirror_call from S4; `reset()` ~482; `scan()` ~512; full-success sequences ~233, ~275, ~450, ~698; `if __name__ == "__main__":` at the end)
  why: MODIFY per the exact code below; reuse `self.srv.run`, `self.calls()`, `mirror_call`, `raw_values()`, `record()`, `ready()`
  gotcha: the shim logs EVERY invocation and delegates only DELEGATED words — `source-file` would be logged and dropped, so the exact-sequence oracle is the proof that nothing was sourced; `install_shim` bakes the socket per install (unchanged here)
- file: tests/brharness.py   (Server.run(*argv, check=True); Server.snapshot(*sections) → bytes, "options" = `show-options -g`)
  why: `@bind-repeat-file` is a global session option and therefore APPEARS in `snapshot("options")` (P6) — take `before` snapshots after setting it (scan() does: the option is set first)
  critical: DO NOT EDIT; md5 acbb3dbe685c8906cfe919110b13e748
- file: README.md   ("**Loading.**" paragraph line ~19; `## Public interface` table with S3's `@bind-repeat-ready` row)
  why: the paragraph goes right after "**Loading.**", before "**Supported tmux.**"; do not touch the table (P1.M5.T4.S1)
- file: SPEC.md   Public interface row `@bind-repeat-file`; step 5; Diagnostics
  why: the contract; do NOT edit SPEC.md
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md   G1, G10, G12
  why: readiness survives file errors; reject `*?[`; mirror the message
- url: https://man.openbsd.org/tmux.1#show-options
  why: "-v value only; -g global session scope; an unknown/unset option is an error" (P1)
- url: https://man.openbsd.org/tmux.1#source-file
  why: "path … expanded as a format" and glob-expanded — the behaviour G10 rejects instead of escaping (P7)
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_09_04_05
  why: `case` patterns — a quoted metacharacter matches itself (`*'['*`), proven in P8 under /bin/sh
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh, Python 3.14, shellcheck 0.12.0, unittest, ruff; tests run as uid 1000)
bind_repeat.tmux          # T1 gate, T2.S1 scan_alias, S2 path/ALIAS_VALUE, S3 readiness+write_alias+state case, T3 marker (last line)
scripts/bind-repeat.sh    # the adapter (P1.M2) — DO NOT EDIT
tests/
  brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT
  test_registration.py    # 39 tests after S4 (EntryFileTests 1, LoadTests 3, GateTests 4, ContextTests 6, GateLoadTests 2, ScanTests 7, WriteTests 9, ReadyTests 3, ReloadTests 4)
  … other suites untouched
README.md                 # intro with "**Loading.**"; `## Public interface` (@bind-repeat-ready row); `## Troubleshooting`
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: load_file() + `load_file` as the last line (marker for S2/S3 inside the function)
tests/test_registration.py   # MODIFIED: FILE_OPTION/FILE_READ/NOT_ABSOLUTE/NOT_READABLE; reset(); scan(file=, refused=); 4 sequences + FILE_READ; FileTests ×5 → 44 tests
README.md                 # MODIFIED: one "**Declarations file (optional).**" paragraph after "**Loading.**"
everything else           # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: an unset user option answers "invalid option" with exit 1 (P1) — the read MUST be `$(t … 2>/dev/null) || FILE=''`;
#   `''` is a SET option and reads back as '' (P3): both are "alias only".
# CRITICAL: @bind-repeat-file is a GLOBAL SESSION option (-g). READY and the record are SERVER options (-s). The tests set
#   it with `srv.run("set", "-g", …)` and it shows up in `snapshot("options")` (P6) — snapshot AFTER setting it.
# CRITICAL: the plugin never expands `~` or `$HOME` (P5: tmux's CLI stores them literally). A stored `~/x` or `$HOME/x`
#   is not absolute → refused. The PRD's `"$HOME/…"` works because tmux expands it when parsing tmux.conf.
# CRITICAL: `source-file` globs and resolves relative paths (P7). load_file runs BEFORE any source-file exists in the
#   file (S2 adds it at the marker) — never move the `load_file` call above the state `case`.
# CRITICAL: never `clear_ready` on a file problem (G1, S4's contract): readiness means "the alias is usable", and it is.
# CRITICAL: `set -u`: initialise `file_bad=''`; `${x//}`, `local`, `[[`, `eval`, `declare`, `read -a` are bashisms (regex).
# GOTCHA: gate_fail issues exactly ONE call (`display-message -l TEXT`) then exits 1 — the mirror is the last logged call;
#   `fail` (no mirror) is for the pre-socket path only. Never echo alias VALUES (command text); a path is fine to echo.
# GOTCHA: the test shim logs every invocation and delegates only DELEGATED words; `source-file` would be logged and NOT
#   executed. The exact-sequence oracle (no `source-file`, no `set-option`, exactly one FILE_READ) is the proof.
# GOTCHA: rollback-terminated sequences (S3's ReadyTests ~748/~811: `write_calls(...)[:1 + …]`) never reach load_file —
#   do not append the read there. Only sequences ending in the confirm reads (success) gain it.
# GOTCHA: chmod 000 proves `-r` only as a regular user (root bypasses it); this host and the matrix run as uid 1000.
#   Restore the mode in a cleanup so the temp dir can be removed.
# GOTCHA: `dict(self.NONE, free="1")` is the idiom for the scan result of a first load; `self.value()` is ALIAS_VALUE.
# GOTCHA: never %-format Python strings containing '${…}' or '#{'; the two messages contain neither. Never create tests/__init__.py.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — the load after this item
#   gate → scan → (S4) case: none|owned → alias + ready 1 ─┐
#                    changed|ambiguous|foreign → exit 1     │ (option never read)
#                                                          └→ load_file: read once → '' → done ; valid → FILE set (S2 sources)
#                                                                                         ; bad → gate_fail, exit 1, alias+ready intact
```

```python
# tests/test_registration.py
FILE_OPTION = "@bind-repeat-file"                       # GLOBAL SESSION option (SPEC); READY is a server option
FILE_READ = ["show-options", "-gv", FILE_OPTION]        # load_file reads it exactly once per invocation, after the alias
NOT_ABSOLUTE = "tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: %s"
NOT_READABLE = "tmux-bind-repeat: @bind-repeat-file is not a readable file: %s; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only"
# ScanCase.scan(file=None, refused=None)  — file: the option's value during the load; refused: the line the load must print (exit 1) after registration
class FileTests(ScanCase):  fixture(), commands(); 5 tests
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && grep -nE '^clear_ready\(\)|^ensure_ready\(\)|^gate_fail\(\)|changed\)|^# P1\.M3\.T3' bind_repeat.tmux; tail -1 bind_repeat.tmux
        # EXPECTED: S3's functions, S4's `changed)` branch, last line is the T3 marker. If clear_ready is absent, S3 has not landed — STOP and report.
  - RUN: grep -nE '^REFUSALS =|^def mirror_call|^class ReloadTests|^CLEAR_READY =|    def (scan|reset)\(|^if __name__' tests/test_registration.py; grep -c 'def test_' tests/test_registration.py; md5sum tests/brharness.py
        # REFUSALS + mirror_call + ReloadTests present (S4 landed); 39 ; acbb3dbe685c8906cfe919110b13e748
  - RUN: grep -nE '\bFILE\b|file_bad' bind_repeat.tmux; grep -nE '^(import|from) ' tests/test_registration.py
        # no FILE/file_bad yet (0 lines); note whether shutil/tempfile are imported
  - RUN: python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3      # OK (39) before you start, else STOP and report
  - RUN: python3 -B plan/001_fdc5bc2c748f/P1M3T3S1/research/probe_file.py | diff - plan/001_fdc5bc2c748f/P1M3T3S1/research/probe_file.log && echo same   # P1–P8 reproduce

Task 1: MODIFY bind_repeat.tmux — replace the last line (the T3 marker) with `load_file()` + `load_file` (shell below)
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # "clean" only; no findings, no directives
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'     # only TMUX_BIN=tmux and t()
  - RUN: tail -1 bind_repeat.tmux                                                  # load_file
  - NOTE: the suite is RED now (every successful load has one more call) — that is Task 2's job

Task 2: MODIFY tests/test_registration.py — (a) constants after S4's `REFUSALS = …`; (b) `reset()`; (c) `scan()` signature,
        success branch and docstring; (d) the four other full-success sequences; (e) imports; (f) FileTests before
        `if __name__ == "__main__":` (all code below)
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 44 "test_… ok" (FileTests ×5 visible), "Ran 44 tests", "OK", no "skipped"

Task 3: MODIFY README.md — insert the paragraph (Docs) right after the "**Loading.**" paragraph; `## Public interface` untouched

Task 4: VALIDATE — Levels 1–4, then the Final Validation Checklist; report the drift notes (Public interface table row
        for @bind-repeat-file left to P1.M5.T4.S1; the two new stderr lines for P1.M5.T3.S1) in the result.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux: REPLACES the last line (`# P1.M3.T3.S1: … go here.`) ----
# P1.M3.T3.S1: read and validate @bind-repeat-file — a GLOBAL SESSION option (SPEC Public interface), read ONCE per
# invocation, after the alias is registered or refused (the state case above exits on every alias refusal, so the option
# is never consulted then). Unset or empty: the alias alone is this load's product (FILE=''). Otherwise the value must be
# an absolute path without glob characters naming a readable regular file: source-file (P1.M3.T3.S2) takes a tmux-expanded
# path — a relative path resolves from the server's working directory and `*`, `?` or `[` match several files or none
# (G10; probed: source-file '/x/*.conf' runs every match). Nothing is tried on bad input, and the plugin never expands
# `~` or `$HOME` itself (tmux does that when it parses tmux.conf). A refused file never touches the alias, the record or
# OUR readiness (G1): the alias is registered and usable without the file.
load_file() {
    FILE=$(t show-options -gv @bind-repeat-file 2>/dev/null) || FILE=''   # unset: "invalid option", exit 1 (probed)
    [ -n "$FILE" ] || return 0                                           # unset or '': alias only
    file_bad=''
    case $FILE in
        /*) ;;
        *) file_bad=1 ;;
    esac
    case $FILE in
        *'*'*|*'?'*|*'['*) file_bad=1 ;;    # the quoted metacharacters match themselves (POSIX; `]` stays legal)
    esac
    if [ -n "$file_bad" ]; then
        gate_fail "@bind-repeat-file must be an absolute path without glob characters: $FILE"
    fi
    if [ ! -f "$FILE" ] || [ ! -r "$FILE" ]; then
        gate_fail "@bind-repeat-file is not a readable file: $FILE; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only"
    fi
    # P1.M3.T3.S2: source "$FILE" here as ONE tmux argument, in a new parse behind the recursion guard (G11); P1.M3.T3.S3 reports its failures.
}
load_file
```

**Why this shape**: one `t` call (the "read once" contract, visible in every oracle); `gate_fail` gives the mirror
TPM users see (G12) and exits, so no fall-through and no `clear_ready`; the quoted `case` patterns are readable and
shellcheck-clean; `-f` before `-r` refuses directories and other non-files (P7); `load_file` as the last line keeps
the order testable (no read after an alias refusal) and leaves S2 one marker.

```python
# ---- tests/test_registration.py: exact changes ----
# (a) after S4's `REFUSALS = (…)` line
FILE_OPTION = "@bind-repeat-file"   # a GLOBAL SESSION option (SPEC Public interface); READY is a server option
FILE_READ = ["show-options", "-gv", FILE_OPTION]   # load_file reads it exactly once per invocation, after the alias
NOT_ABSOLUTE = "tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: %s"
NOT_READABLE = "tmux-bind-repeat: @bind-repeat-file is not a readable file: %s; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only"

# (b) ScanCase.reset(): after `self.srv.run("set", "-s", "-u", READY, check=False)`
        self.srv.run("set", "-g", "-u", FILE_OPTION, check=False)   # the declarations file is P1.M3.T3.S1's to reset too

# (c) ScanCase.scan(): new signature and the success branch (S4's REFUSALS branch is byte-identical and gains NO read)
    def scan(self, file=None, refused=None):
        """Loads the checkout's entry against the owned server (delegating shim first on PATH) and returns the dumped
        scan globals. file: @bind-repeat-file's value during the load (None: left unset). refused: the exact line the
        load must print, exit 1, AFTER registration — the file is refused, nothing is sourced, the alias stays usable.
        Asserts the WHOLE load against the state the scan reported: none | owned -> … the exact call sequence, ending
        with ONE read of @bind-repeat-file (P1.M3.T3.S1; S2 sources FILE after it) or, when refused, with that line's
        mirror and nothing else; foreign | ambiguous | changed -> exit 1, the state's REFUSALS line on stderr and in the
        message line, nothing changed, the option not read; and readiness: '1' after every successful load and after
        every file refusal, unset after an alias refusal."""
        if file is not None:
            self.srv.run("set", "-g", FILE_OPTION, file)
        socket = self.ws.socket_path
        … (unchanged through the REFUSALS branch) …
        else:
            self.assertEqual((proc.returncode, proc.stderr),
                             (1, refused.encode("utf-8") + b"\n") if refused else (0, b""), proc.stdout)
            … (the none/owned call sequence, unchanged) …
            if refused:                                          # load_file refused the file: the mirror is the last call;
                expected.append(head + mirror_call(refused))    # nothing was written, cleared or sourced (G1)
            else:                                                # read once; nothing is sourced yet (S2 adds it here)
                expected.append(head + FILE_READ)
        … (keys/raw_values/record assertions unchanged) …
        self.assertEqual(self.ready(), "" if result["state"] in REFUSALS else "1")   # a refused file KEEPS readiness
#   keep S4's stderr-newline handling exactly as landed (only the tuple is new)

# (d) the four other FULL-SUCCESS sequences: append the read as their last call — ContextTests (~233, ~275),
#     GateLoadTests.assert_gate_only's caller (~450), WriteTests (~698): each ends in `write_calls(socket, slot, value)`
#     or `… + confirm_calls(…)`; add `+ [["-N", "-S", socket] + FILE_READ]` (adapt to each test's `head`/socket spelling).
#     ReadyTests ~748/~811 end in a ROLLBACK (gate_fail exits before load_file): leave them.

# (e) imports: add `import shutil` and `import tempfile` to the stdlib block if absent (alphabetical; both are used)

# (f) new suite, before `if __name__ == "__main__":`
class FileTests(ScanCase):
    """P1.M3.T3.S1: @bind-repeat-file — read once per load, validated before anything is tried, refused with its value
    or path and a remedy; the alias, the record and OUR readiness survive every file problem (G1; SPEC Diagnostics
    "Missing file: name the path, leave alias usable"). P1.M3.T3.S2 sources FILE after this validation."""

    def fixture(self, name="repeat-keys.conf", text="display-message -p loaded\n"):
        """A readable declarations file in a directory this test owns; returns its absolute path."""
        directory = tempfile.mkdtemp(prefix="br-file-")
        self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def commands(self):
        """The command word of every logged call, in order."""
        return [argv[3] for argv in self.calls()]

    def file_reads(self):
        return [argv for argv in self.calls() if argv[3:] == FILE_READ]

    def test_unset_or_empty_file_registers_the_alias_only(self):
        """Unset and '' are one decision: the alias is installed and confirmed, the option is read exactly once and
        nothing is sourced — on the first load and on reloads, where nothing is written (BR7)."""
        for value in (None, ""):
            with self.subTest(file=value):
                self.reset()
                self.assertEqual(self.scan(file=value), dict(self.NONE, free="1"))
                self.assertEqual((self.ready(), self.record()), ("1", (self.value(), "1")))
                n = len(self.calls())
                self.assertEqual(self.scan(file=value)["state"], "owned")
                self.assertEqual(len([argv for argv in self.calls()[n:] if argv[3:] == FILE_READ]), 1)
                self.assertEqual(self.ready(), "1")
                self.assertNotIn("source-file", self.commands())

    def test_a_readable_absolute_file_is_accepted_and_nothing_is_sourced_yet(self):
        """A readable file by absolute path passes validation; a space, ']' and '$' in a name are not glob characters.
        S1 stops at the read (S2 adds the source-file after it); the alias is installed exactly as with no file."""
        for name in ("repeat-keys.conf", "my keys.conf", "a]b$.conf"):
            with self.subTest(name=name):
                self.reset()
                path = self.fixture(name)
                self.assertEqual(self.scan(file=path), dict(self.NONE, free="1"))
                self.assertEqual((self.ready(), self.raw_values()), ("1", {1: self.value()}))
                self.assertEqual(self.file_reads()[-1][-1], path)   # the exact value, once, as the last call

    def test_relative_paths_and_glob_characters_are_refused_before_any_file_is_tried(self):
        """Anything but an absolute path free of `*?[` is refused with the value verbatim: no glob expansion, no list
        split, no `~` or `$HOME` translation by the plugin. The alias of the previous load stays registered and usable."""
        self.reset()
        self.assertEqual(self.scan()["state"], "none")
        for value in ("repeat-keys.conf", "./repeat-keys.conf", "~/repeat-keys.conf", "$HOME/repeat-keys.conf",
                      "/etc/*.conf", "/etc/?.conf", "/etc/[a].conf", "/etc/*[?", "/etc/tmux.conf /etc/hosts[0]"):
            with self.subTest(file=value):
                self.assertEqual(self.scan(file=value, refused=NOT_ABSOLUTE % value)["state"], "owned")
                self.assertEqual(self.ready(), "1")
                self.assertEqual(self.raw_values(), {1: self.value()})
                self.assertEqual(self.record(), (self.value(), "1"))
                self.assertNotIn("source-file", self.commands())

    def test_a_missing_or_unreadable_file_is_refused_with_its_path_and_the_alias_stays_usable(self):
        """Absolute, no glob characters, but not a readable regular file: named with a remedy, nothing sourced, the
        alias and readiness untouched. A list of paths is ONE value — never split. Fixing the option recovers silently."""
        self.reset()
        self.assertEqual(self.scan()["state"], "none")
        good = self.fixture()
        locked = self.fixture("locked.conf")
        os.chmod(locked, 0)                                  # `-r` is false for a regular user (the suite runs as uid 1000)
        self.addCleanup(os.chmod, locked, 0o600)             # so the directory can be removed afterwards
        for value in (os.path.join(os.path.dirname(good), "nope.conf"), os.path.dirname(good), locked,
                      "%s %s" % (good, good)):
            with self.subTest(file=value):
                self.assertEqual(self.scan(file=value, refused=NOT_READABLE % value)["state"], "owned")
                self.assertEqual((self.ready(), self.record()), ("1", (self.value(), "1")))
                self.assertEqual(self.raw_values(), {1: self.value()})
                self.assertNotIn("source-file", self.commands())
        self.assertEqual(self.scan(file=good)["state"], "owned")   # the remedy applied: accepted again, still silent
        self.assertEqual(self.ready(), "1")

    def test_the_option_is_read_once_and_only_after_the_alias_is_settled(self):
        """Exactly one read per successful load — first load and reloads. After an alias refusal the option is not
        consulted at all: load_file sits after the state case, so the alias verdict wins and no file is ever read."""
        self.reset()
        good = self.fixture()
        for expected_state in ("none", "owned"):
            n = len(self.calls())
            self.assertEqual(self.scan(file=good)["state"], expected_state)
            reads = [argv for argv in self.calls()[n:] if argv[3:] == FILE_READ]
            self.assertEqual(reads, [["-N", "-S", self.ws.socket_path] + FILE_READ])
        self.reset({1: "bind-repeat=display-message nope"})          # foreign, no record: refused before the file is read
        n = len(self.calls())
        result = self.scan(file="/nope/*.conf")                       # a bad file too — never reached
        self.assertEqual(result["state"], "foreign")
        self.assertEqual([argv for argv in self.calls()[n:] if argv[3:] == FILE_READ], [])
        self.assertEqual(self.ready(), "")
```

### Docs — README.md paragraph (insert immediately after the "**Loading.**" paragraph, before "**Supported tmux.**")

```markdown
**Declarations file (optional).** `set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"` names one tmux configuration file that the plugin sources in its own parse right after the alias is registered, so TPM can stay the last line of `tmux.conf`. Use an absolute path, after tmux expands `$HOME`; the option is read once per load and is never glob-expanded or split into a list. Unset or empty registers only the alias and you `source-file` the declarations yourself. A value that is not an absolute path or contains `*`, `?` or `[` is refused as `tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: <value>`; one that names no readable file as `tmux-bind-repeat: @bind-repeat-file is not a readable file: <path>` with a remedy. Nothing is sourced in either case, and the registered alias stays usable: `@bind-repeat-ready` stays `1`.
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # load_file() replaces the T3 marker; `load_file` is the last line; S2/S3 marker inside the function
    contract: "P1.M3.T3.S2 inserts `t source-file \"$FILE\"` at the marker (one tmux argument, new parse, G11 guard) and appends `head + ['source-file', path]` after FILE_READ in every success oracle (test 2 here, first); P1.M3.T3.S3 propagates its errors. Neither may add clear_ready or move the call above the state case."
TESTS (consumed by S2/S3, P1.M4.T2.S1, P1.M5.T3.S1):
  - tests/test_registration.py   # FILE_OPTION, FILE_READ, NOT_ABSOLUTE, NOT_READABLE; scan(file=, refused=); FileTests.fixture()/commands()/file_reads()
  - contract: "P1.M4.T2.S1's TPM recipe sets @bind-repeat-file before the load and expects the same trailing read; P1.M5.T3.S1 documents the two lines verbatim"
README:
  - README.md   # the paragraph above; the `## Public interface` row for @bind-repeat-file is P1.M5.T4.S1's (report in the result)
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean        # "clean" only; no findings, no directives
grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'      # only TMUX_BIN=tmux and t()
tail -1 bind_repeat.tmux                                                  # load_file
ruff check tests/test_registration.py                                     # All checks passed!
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# expected: 44 "test_… ok" (FileTests ×5 visible), "Ran 44 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3      # ×3: OK every time
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3                  # full suite: OK, zero skips
md5sum tests/brharness.py                                                                # acbb3dbe685c8906cfe919110b13e748
# Expected: all green. If failing, debug root cause and fix the implementation — never the harness or a sibling suite.
```

### Level 3: Integration Testing (System Validation)

```bash
# The suite IS the integration test (disposable pinned servers through brharness; never a live or default server).
python3 -B plan/001_fdc5bc2c748f/P1M3T3S1/research/probe_file.py | diff - plan/001_fdc5bc2c748f/P1M3T3S1/research/probe_file.log && echo reproduced   # P1–P8
grep -c 'def test_' tests/test_registration.py                           # 44
grep -c 'Declarations file (optional)' README.md                          # 1
git status --porcelain | grep -v '^.. plan/'                              # only bind_repeat.tmux, tests/test_registration.py, README.md (plus whatever S3/S4 left uncommitted)
# Expected: the probe reproduces; 44; 1; no other file touched.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail its named tests)

```bash
S=$(mktemp -d) && cp -R bind_repeat.tmux scripts tests "$S"/ && cd "$S"     # scratch copy; the original stays untouched
# M1 drop `|*'['*` from the glob case            -> test_relative_paths_and_glob_… (rows `[a].conf`, `*[?`: NOT_READABLE ≠ NOT_ABSOLUTE) FAIL
# M2 delete the `/*) ;; *) file_bad=1 ;;` case    -> test_relative_paths_… (rows `repeat-keys.conf` … `$HOME/…`: cwd is `/`, not readable) FAIL
# M3 drop `|| [ ! -r "$FILE" ]`                   -> test_a_missing_or_unreadable_… (the chmod-000 row) FAIL
# M4 drop `[ ! -f "$FILE" ] ||`                   -> test_a_missing_or_unreadable_… (the directory row: `-r` is true → exit 0) FAIL
# M5 add `clear_ready` before the first gate_fail -> tests 3/4 (ready "" and CLEAR_READY in the log) FAIL
# M6 add a second `t show-options -gv @bind-repeat-file` -> every scan() test FAIL (two reads); test_the_option_is_read_once_… FAIL
# M7 move the `load_file` call above `case $ALIAS_STATE` -> test_the_option_is_read_once_… (a read after the foreign refusal) FAIL
# Run each: cd "$S" && python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3   ; cd -
# Expected: every mutation fails at least its named test; the unmodified tree passes all 44.
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean (no directives), bashism grep 0, `load_file` is the last line of `bind_repeat.tmux`
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 44 tests … OK` ×3, zero skips
- [ ] Full suite OK, zero skips; `ruff check tests/test_registration.py` clean; `md5sum tests/brharness.py` unchanged
- [ ] `grep -c 'def test_' tests/test_registration.py` → 44; `FileTests` present with 5 tests

### Feature Validation

- [ ] Unset / `''`: alias only; one read; nothing sourced; exit 0 silent; ready `1` (first load and reloads)
- [ ] Readable absolute file accepted (space, `]`, `$` in names included); `FILE` is the exact value; nothing sourced yet
- [ ] Relative and glob values refused verbatim with `NOT_ABSOLUTE`; missing / directory / unreadable / list refused
      with `NOT_READABLE` and a remedy; each: stderr + mirror, exit 1, no `source-file`, no `set-option`, ready `1`,
      alias and record byte-identical (BR8, G1, G10)
- [ ] Exactly one read per successful load; no read after an alias refusal; recovery after the remedy is silent
- [ ] README paragraph after "**Loading.**"; messages begin `tmux-bind-repeat:`, name the value/path and a remedy

### Code Quality Validation

- [ ] Follows S3/S4's patterns: every server call through `t()`; refusals through `gate_fail`; no `clear_ready` on a
      file problem; no new function in the entry except `load_file`
- [ ] No SPEC, PRD, adapter, harness or sibling-suite change; `## Public interface` table untouched
- [ ] No `${x//}`/`local`/`[[`/`eval`; no `%`-format of strings containing `${` or `#{`; no `tests/__init__.py`

### Documentation & Deployment

- [ ] Result reports: (1) the two new stderr lines (NOT_ABSOLUTE, NOT_READABLE) for P1.M5.T3.S1; (2) the
      `@bind-repeat-file` Public interface table row is still missing → P1.M5.T4.S1; (3) S2 must extend the oracle of
      `test_a_readable_absolute_file_is_accepted_and_nothing_is_sourced_yet` (and the four other success sequences) with
      the `source-file` call it adds

---

## Anti-Patterns to Avoid

- ❌ Don't pass an unvalidated value to `source-file` "to see if it works" — tmux globs it (P7); refuse first
- ❌ Don't expand `~`/`$HOME` or split a list in the plugin — SPEC: no implicit search; a non-absolute value is refused
- ❌ Don't call `clear_ready` (or `write_alias`) on a file problem — G1: readiness is alias usability; the alias is fine
- ❌ Don't read the option before the alias state case, or twice — the order and the single read are tested
- ❌ Don't use `fail` for a post-socket refusal — TPM discards stderr; `gate_fail` mirrors it (G12)
- ❌ Don't use `[?[]` bracket trickery or `${x//}`/`[[`/`local` — quoted `case` patterns are POSIX and readable
- ❌ Don't snapshot before setting the option in a test — it is a global session option and appears in `show-options -g`
- ❌ Don't append the read to rollback-terminated sequences — `gate_fail` exits before `load_file`
- ❌ Don't skip the chmod-000 row or the `[a].conf` row "because it's obvious" — they are the `-r` and `[` evidence
