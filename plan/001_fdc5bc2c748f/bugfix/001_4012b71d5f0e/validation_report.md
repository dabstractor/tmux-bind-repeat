# Validation report — tmux-bind-repeat (bug-fix release for BUG-001/002/003)

Validator: validation agent, 2026-12-18. Environment: tmux 3.8a, Python 3, ShellCheck 0.12, Arch Linux.
Scope: the three Minor defects from the v1.0.0 bug hunt (`#(` in the plugin path, OpenBSD version scheme, `;`
removal recipe) as fixed in commits 1b3b0d4, ea593db, 2c3e69e, 1f34acb, 1fa4612, plus the whole runtime
(`bind_repeat.tmux`, `scripts/bind-repeat.sh`) and its documentation.

## Verdict

**2 Minor issues found, 0 Critical, 0 Major.** The three bug fixes are present and correct by code and
documentation inspection. The runtime verification was only partially completed in this session (see
"Validation coverage" below), so this report does **not** claim a measured pass of the test suite or the E2E
journeys.

## What was measured (completed before the run was interrupted)

| Phase | Check | Result |
| --- | --- | --- |
| 1 Syntax | `sh -n bind_repeat.tmux`, `sh -n scripts/bind-repeat.sh` | ok |
| 1 Syntax | exactly one root-level `*.tmux` (TPM globs and executes `*.tmux`) | ok |
| 2 Lint | `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh` | ok, zero findings |
| 3 Unit tests | `python3 -B -m unittest discover -s tests -p 'test_*.py'` | **not completed** — the background run was terminated during the suite; no result |
| 4 E2E | disposable-server journeys (README install paths, pty "Try it", refusals, BUG-001/002/003 repros, removal/uninstall) | **not executed** |

Note on the partial output: it contains one `FAIL` line, "bind_repeat.tmux has a /bin/sh shebang". That is a
defect in my own check (`head -c 11` reads the 9-byte shebang plus the newline and the next comment
character), not in the product — `bind_repeat.tmux` line 1 is `#!/bin/sh` and the file is executable
(`-rwxr-xr-x`). It is not counted as an issue.

## Issues

### Issue 1 — SPEC "Reload and removal" still omits the `'\;'` escaping the fix put in the README (Minor)

- **ID**: VAL-001
- **Location**: `SPEC.md:96-108` ("Reload and removal")
- **Evidence**: the section's recipe is only `unbind-key -q -T resize-repeat Left` / `unbind-key -q -T prefix
  Left`; `grep -c '\\;' SPEC.md` returns `0`. `README.md` ("Removal and uninstall", commit 2c3e69e) now says a
  declared `;` key must be written `'\;'` in **both** calls because a bare `;` is a command separator that
  `-q` silences. The bug-fix PRD's Issue 3 asked for exactly this statement in SPEC ("SPEC 'Reload and removal'
  should state the escaping the plugin itself relies on"). README and SPEC now disagree on the removal recipe
  for the supported `;` key; a reader following SPEC gets the silent no-op the fix was meant to end.
- **Recommendation**: add the same `\;` note (and the prefix-table call) to the SPEC recipe, mirroring the
  README bullet.

### Issue 2 — Diagnostics do echo tmux's error text, contradicting "COMMAND … never echoed in diagnostics" (Minor)

- **ID**: VAL-002
- **Location**: `scripts/bind-repeat.sh`, `bind_member` and `bind_dispatcher`
- **Evidence**: both functions capture tmux's stderr and pass it to `die`:
  `die "cannot bind KEY '$KEY' in TABLE '$TABLE' (tmux exit $?): ${TMUX_ERR:-tmux printed no message}"` and
  the `bind_dispatcher` equivalents. For a refused unknown command tmux's own message is
  `unknown command: <command>`, so the user's COMMAND text reaches the diagnostic. That contradicts the
  README's Declaration rules ("It is installed, never executed when the file loads, and never echoed in
  diagnostics") and the function's own comment ("COMMAND is ONE argv element … never echoed in a diagnostic").
- **Confidence**: the code path is certain from reading; the exact tmux message was not exercised on a live
  server in this session because Phase 4 did not run.
- **Recommendation**: either drop `${TMUX_ERR}` from the two `die` calls (keep the exit status and the
  remedy), or narrow the README/comment claim to "the plugin never echoes COMMAND itself; tmux's own error
  text is passed through".

## Validation coverage (not issues — stated so the reader knows what is unproven)

- The 269-test suite and all disposable-server E2E checks did not run to completion; their results are unknown,
  not passing. The README's own recorded run ("OK — 269 tests") was not reproduced here.
- BUG-001: confirmed by inspection — `bind_repeat.tmux` refuses `#(` next to `$NAME`, `${NAME}`, `#{`
  (`grep -q -e '[$][A-Za-z_0-9{]' -e '#{' -e '#('`) **before** any `set-option`, and the README
  troubleshooting row lists `#(`. Not reproduced live (`/x#(touch …)y/` checkout).
- BUG-002: confirmed by inspection — the gate strips only `tmux ` and `next-`, requires `MAJOR.MINOR` at the
  start, and sends anything else (`openbsd-7.6`, `foo-3.9`) to the "is not supported (need >= 3.8)" message,
  with "cannot determine the tmux version" for output without any `N.N`; README says the same. Not exercised
  with a stub binary.
- BUG-003: README fix present (both `unbind-key` calls, the `\;` bullet, the troubleshooting row). SPEC not
  updated — Issue 1 above.
- CHANGELOG `Unreleased` lists all three fixes (BUG-001, BUG-002, BUG-003).

## Operational note

The committed developer shortcut `validate.sh` (three gates: `sh -n`, `shellcheck`, the unittest suite) was
replaced by the temporary comprehensive validation script for this run. Restore it with
`git checkout -- validate.sh` once this validation's artifacts are removed. No other repository file was
modified.

## Summary

- Critical: 0
- Major: 0
- Minor: 2 (VAL-001 SPEC removal recipe lacks `'\;'`; VAL-002 diagnostics forward tmux error text)
- Total: 2
