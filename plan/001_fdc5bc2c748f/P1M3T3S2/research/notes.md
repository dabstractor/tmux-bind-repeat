# P1.M3.T3.S2 research notes — synchronous source-file, recursion guard, error propagation

Probed on tmux 3.8a as uid 1000 against private disposable servers (`-f /dev/null`, private socket, empty HOME,
`PATH=/usr/bin:/bin`, no TMUX/TMUX_PANE). Scripts: `probe_source.py` → `probe_source.log` (P1–P14),
`probe_rc.py` → `probe_rc.log` (A–I). Temp-dir names are random; diff after normalising `#/tmp/br-s2-[a-z]+-[A-Za-z0-9_]+#`.

## Facts (every assertion in the PRP traces to one)

| # | Fact | Consequence |
| --- | --- | --- |
| P1 | `source-file good.conf` → rc 0, no stdout, no stderr | success is silent: the entry can treat ANY output as worth inspecting |
| P2 | parse error (`this-is-not-a-command`) on line 2 of 3 → rc **1**, **stdout** `PATH:2: unknown command: …`; **nothing in the file ran** (`@p1` unset too) | a parse error rejects the whole file; the path AND line come from tmux |
| P3 | runtime error (`select-window -t :999`) on line 2 of 3 → rc 1, **stderr** `can't find window: 999` (no path/line); lines 1 and 3 ran | "path/line where available" (SPEC): the entry always adds the path itself |
| P4 | two parse errors → only the FIRST is printed (`PATH:1: …`), rc 1 | `<first error line>` is the right summary |
| P5a/b | synchronous `run-shell` of a failing job (line 2 of 3) → rc 1; stdout `'CMD' returned 1`; without `-E` the job's stderr is dropped, with `-E` it is merged into the message; lines 1 and 3 ran | tmux continues past a failing declaration; `-E` carries the adapter's diagnostic into `source-file`'s output |
| **B** | failing `run-shell` followed by a **successful** `run-shell` → rc **0** (output still has `'…' returned 1`); failing then `set-option` → rc 1 (H); bad `bind-repeat` last → rc 1 (D); good then bad → rc 1 (F); bad then `set-option` → rc 1 (G); the first probe's P10 (bad line 2, good line 3) → rc **0** | **the exit status is that of the LAST job that reported one** — rc alone cannot detect a bad declaration followed by a good one; the output decides |
| P6a–g | `set-option -g @_bind_repeat_sourcing 1` → `show-options -gv` reads `1`; `show-options -sv` of the same name → rc 1 `invalid option` (different scope); a `run-shell -E` job inside a sourced file reads it with `-gv` (TMUX=`SOCKET,PID,0` is exported); `-gu` unsets (rc 0), unsetting again rc 0 | the flag is a GLOBAL SESSION option; the guard reads `-gv`, never `-sv`; `|| :` on the unset is harmless |
| P7a–d | emulated guard inside a sourced file: with the flag set the job's stderr line (`tmux-bind-repeat: declarations file must not …`) appears as the first line of `source-file` stdout followed by `'…' returned 1`, rc 1 (with `-E`); without `-E` only `'…' returned 1`; lines after it ran; flag unset → `ok`, rc 0 | `<first line>` names the reason when the fixture uses `-E`; the recursion never reaches a second source-file |
| P8 | missing file → rc 1 stderr `No such file or directory: PATH`; a directory → `Input/output error: PATH` | S1 refuses both earlier; the rc is non-zero anyway (defence in depth) |
| P9 | alias written with `set-option -s command-alias[77] …`, then `source-file` of `bind-repeat` lines → rc 0, silent, `list-keys -T alpha` shows both `-r` members and `prefix` has the dispatchers | the alias is expanded at parse time of the NEW parse (PRD "Why not inline?") — the whole point of S2 |
| P10/P11 | the adapter's stderr line for `Any` is the full BR8 diagnostic (KEY, TABLE, remedy) | the propagated `<first line>` is informative without the entry parsing it |
| P12 | `-q` changes neither rc nor the text | not used |
| P13 | `display-message -l` with no attached client → rc 0, silent | the inner entry's mirror never pollutes captured output |
| P14 | `tmux … source-file FILE 2>&1` merges stdout and stderr into one stream; rc 0 in the "bad then good" case | `file_err=$(t source-file "$FILE" 2>&1)` + the ` returned ` rule |

## Codebase anchors (tree as of research: S3/S4 committed, S1 landing — 44 tests in the working tree)

- `bind_repeat.tmux`: `set -u`; `fail()` line 9; `t()` line 38 (`-N -S "$SOCKET"`); `gate_fail()` line 46 (one
  `display-message -l` then `fail`); `LF` defined in the T2.S2 block (~line 160) before `load_file`; `load_file()`
  and its call land with S1 (FILE, FILE_READ, the `# P1.M3.T3.S2: source "$FILE" here …` marker inside).
- `tests/test_registration.py`: `DELEGATED` line 102 (`set-option` and `show-options` ARE delegated; `source-file` is
  not → must be added); `gate_calls()` line 72 — the ONLY builder of the gate's `-V` sequence (10 uses) except the
  version-shim refusal at ~486 (GateTests); `mirror_call()`; `ScanCase.reset()/scan()` (~496/~526; S1 adds
  `file=`/`refused=` and `FILE_READ`); S1's `FileTests.fixture()/commands()/file_reads()`; default fixture text
  `display-message -p loaded` (prints into the capture once sourced → change to a comment).
- `tests/brharness.py`: md5 `acbb3dbe685c8906cfe919110b13e748` — DO NOT EDIT. `load_entrypoint(recipe, checkout,
  declarations=None)` exists for the two recipes (read its docstring before using).
- Spec: SPEC step 5 (new parse, tmux arguments, guard recursion, propagate path/line, alias survives), step 6 (never
  `run-shell -b`), Diagnostics; spec_gaps G1, G11, G12; PRD §2 "Why not inline?" (aliases expand while parsing).

## Decisions taken for the PRP

1. **Output decides, not rc**: `file_err=$(t source-file "$FILE" 2>&1); file_rc=$?`; fail iff `file_rc != 0` OR
   `$file_err` matches `*" returned "[1-9]*` (tmux's run-shell failure suffix). The contract's "on non-zero rc" alone
   would miss the common case (fact B). Message: `failed to source $FILE: <first line>` + mirror, exit 1.
2. **Guard at the very top**, right after `t()` and before the capability gate, as the FIRST server call of every load:
   `show-options -gv @_bind_repeat_sourcing` = `1` → `gate_fail "declarations file must not load the plugin or TPM"`.
   "No second alias" is then provable from the shim log: the inner entry makes exactly two calls (read, mirror).
   `gate_fail` (not `fail`): TPM-style loaders discard the job's stderr; the mirror is the visible signal.
3. The flag is set and ALWAYS unset around the one `source-file` call (`-g`, `-gu`); the unset is the second-to-last
   call of every sourced load and precedes the failure mirror, so a failure never leaves the flag behind.
4. `source-file` joins `DELEGATED` (the shim delegates it to the owned server); `reset()` unsets the flag;
   `gate_calls()` prepends the guard read so all ten sequences gain it at once; the one literal at ~486 is edited.
5. Tests: S1's `FileTests` are S2's vocabulary; `scan(file=, refused=, source_error=, inner=)`; new `SourceTests` ×5
   (valid file → bindings + ready 1 + flag gone; bad declaration among good → good ones installed, message names the
   file; parse error → whole file refused, `PATH:2:` in the message; file that loads the plugin → guard, one alias,
   two inner calls; entry started with the flag set → refuses with exactly two calls). 44 → 49 tests.
