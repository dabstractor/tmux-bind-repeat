---
name: "P1.M5.T2.S1 — Run the matrix on available tmux versions and capture evidence"
description: |
  Adds tests/run_matrix.py (stdlib, not a test module): for each tmux binary in BR_TMUX_BINARIES (default: PATH tmux;
  optional --pacman-cache DIR extracts every cached tmux-*.pkg.tar.zst), copies the checkout WITH its .git to a path
  with spaces and runs the release suite there with BR_TMUX=<binary>; prints a Markdown evidence table (tmux -V, uname -srm, exact
  command, test/failure/error/skip counts, [br4-timing] native-difference notes). tests/brharness.py gains BR_TMUX
  (precedence over BRHARNESS_TMUX) AND puts the selected binary's directory first on the workspace PATH so the
  product's own `tmux` lookups see the same version; unit tests in tests/test_isolation.py. Executes the matrix on
  every binary obtainable offline (pacman cache 3.6a/3.6b/3.7c/3.8 + installed 3.8a), records the 3.8a row, confirms
  MIN_SUPPORTED=3.8 (never below; G21), and populates README "Supported tmux / OS" with verified versions only.
---

## Goal

**Feature Goal**: A reproducible, one-command evidence run that answers "which tmux versions and which OS has this
plugin actually passed on?" — not inferred from `list-keys`, but from the whole release suite executing against each
binary. Every binary obtainable **offline** on this host is run; each run produces one Markdown table row carrying
`tmux -V`, `uname -srm`, the exact command, test/failure/error/skip counts from the unittest summary and the
`[br4-timing]` native-difference notes the tests print.

**Deliverable**:
1. `tests/run_matrix.py` — NEW, stdlib only, **not** a `test_*` module (never discovered). CLI: `--dry-run`,
   `--pacman-cache DIR`, `--clone`, `--nested`, `--timeout S`, `--log-dir DIR`; env `BR_TMUX_BINARIES` (space-separated binary paths;
   default `shutil.which("tmux")`). Prints Markdown to stdout.
2. `tests/brharness.py` — MODIFY `_find_tmux()` and the module docstring's "Environment hook" paragraph: `BR_TMUX`
   (the matrix knob) takes precedence over the legacy `BRHARNESS_TMUX`; plus a `workspace_path()` helper used by
   `Workspace.__init__` so the selected binary's directory is first on `PATH` **unless** it is already what
   `/usr/bin:/bin` resolves to (default host: unchanged, still `/usr/bin:/bin`).
3. `tests/test_isolation.py` — ADD three unit tests next to the existing `BRHARNESS_TMUX`/`TMUX_BIN` tests
   (~lines 305–335), following their `importlib.reload(brharness)` + env restore + try/finally pattern.
4. `plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md` — NEW: the captured table (stdout of the full run),
   plus the raw per-version logs (`--log-dir`, `research/logs/`). `research/notes.md` ALREADY EXISTS (the research
   agent's N1–N5 notes, cited below): EXTEND it by appending a `## Matrix run` section (inventory, PATH finding,
   per-version verdict / wall time / `Ran N tests`, normalised timing-diff summary, MIN_SUPPORTED verdict). Never
   overwrite or rewrite it; `matrix_report.md` and `logs/` are the only new files in that directory.
5. `README.md` — ADDITIVE only: a `## Supported tmux / OS` section inserted immediately before `## Installation`
   (line 49) populated from the report (verified versions only, the "3.7 and older unsupported" statement, the OS
   line), and ONE sentence edited in the "**Supported tmux.**" paragraph (line 23) to point at the section.
   Nothing else in README changes — P1.M5.T3.S1 owns the release rewrite and carries the table over.
6. `MIN_SUPPORTED` in `bind_repeat.tmux` (line 47, `'3.8'`): **confirmed, not changed**. Lowering is impossible
   under the contract (floor 3.8, G21); the only binaries below the floor (3.7c, 3.6b, 3.6a) must be reported as
   unsupported regardless of how their `list-keys` looks.

**Success Definition**: On this host (Arch Linux, `uname -srm` = `Linux 7.3.9-arch1-1 x86_64`, Python 3.14.10,
installed tmux 3.8a), all of the following hold:
- `python3 -B tests/run_matrix.py --dry-run` prints the resolved binary list (≥ 5 distinct versions when
  `--pacman-cache /var/cache/pacman/pkg` is given) with each `tmux -V` and exits 0 — without running any suite.
- `python3 -B tests/run_matrix.py --pacman-cache /var/cache/pacman/pkg` (background, hours) ends with exit 0, the
  **3.8a row is `pass`** (final unittest line exactly `OK`, zero skipped), and every other binary has a verdict
  (`pass` / `fail` / `skipped` / `harness error` / `binary unusable`) — a failing older version is a **valid row**,
  never a crash.
- The single-row pre-check (`BR_TMUX_BINARIES=/usr/bin/tmux … --log-dir /tmp/one-row-logs`) is `pass` with `OK`, and
  its `3.8a.stderr.log` shows `test_packaging` and `test_release` test ids with no `FAIL`/`ERROR`/`skipped` — proof
  the copy is a git repository (both modules run `git` at the copy root). It runs BEFORE the full matrix.
- `cd tests && python3 -B -m unittest test_isolation -v` → OK with the three new tests; the full suite
  `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` still ends in exactly `OK`.
- README lists only versions whose row is `pass`; states 3.7-and-older unsupported; names the OS.
- `bind_repeat.tmux` and `scripts/bind-repeat.sh` are byte-identical to before this task.

## Why

- PRD §2: "Target tmux 3.8+ … support for earlier releases must be demonstrated, not inferred." §6.1: "Set the
  version floor from evidence." §6.3: ship a "supported tmux/OS matrix". This item IS that evidence; without it the
  README's version claim is a guess.
- spec_gaps.md G3: only 3.8a is installed; the README "supported" list must contain exactly the versions the matrix
  ran and passed. G21: `send-keys -K` dispatch changed in 3.8 (tmux issue 3476) → ≤3.7 unsupported even when
  `list-keys` looks right — the matrix rows for 3.7c prove this mechanically.
- The pacman cache on this host holds prebuilt 3.6a, 3.6b, 3.7c, 3.8 and 3.8a packages: older binaries ARE
  obtainable offline (no network, no build). No tmux source tarball exists on disk and `byacc` is absent, so
  "buildable from a vendored tarball" is not an option here — the cached packages are the only offline source.
- The harness today cannot test an out-of-`/usr/bin` tmux correctly: the product resolves `tmux` on PATH at call
  time (`bind_repeat.tmux:10 TMUX_BIN=tmux`, "looked up on PATH at call time, like the adapter the alias runs"),
  and `Workspace._env["PATH"]` is the fixed whitelist `/usr/bin:/bin`. Without the PATH change the matrix would
  run 3.7c **servers** but gate and dispatch through the **3.8a client** — false evidence. Fixing this is the
  core of "BR_TMUX support".

## What

1. `BR_TMUX` selects the harness binary (absolute, executable, same usability checks as today) and wins over
   `BRHARNESS_TMUX`; both fall back to `shutil.which("tmux")`; nothing found → `RuntimeError` at import (unchanged).
2. Every child environment the harness builds (`Workspace.env`) resolves `tmux` to the selected binary: PATH =
   `<dir of TMUX_BIN>:/usr/bin:/bin` when the selected binary is not what `/usr/bin:/bin` already resolves to,
   else `/usr/bin:/bin` exactly (today's value, so no existing test changes meaning). Explicit `PATH` overrides
   passed to `Workspace(...)` still win.
3. `run_matrix.py` per binary: `tmux -V` probe (unusable → row `binary unusable`, continue); copy the checkout
   (`--clone`: `git clone --quiet`, HEAD only; default: `shutil.copytree` of the working tree **including `.git`** —
   HEAD plus the uncommitted edits, exactly the tree that will ship — ignoring `__pycache__`, `.ruff_cache`, `*.pyc`,
   `.pi`; when the source has no `.git`, `git init -q && git add -A && git -c user.name=matrix -c
   user.email=matrix@invalid commit -q -m matrix` inside the copy, so `git ls-files -s` and `git clone` work at the
   copy root) into `<tmpdir with spaces>/matrix <version>/checkout`; run the discovery command
   `[sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]` with `cwd` = that
   copy, `stdin=DEVNULL`, `capture_output=True, text=True`, env = `os.environ` verbatim + `BR_TMUX=<binary>` (+ the
   release recursion guard, see gotcha). Runs are **sequential** — the timing tests measure 150 ms vs 600 ms windows.
4. Parsed per run: `Ran N tests in Xs`, the final line (`OK` / `OK (skipped=n)` / `FAILED (failures=F, errors=E,
   skipped=S)`), return code, wall seconds, timeout/crash; and all stdout lines matching `^\[br4-[a-z-]+\] `
   (printed by `test_control.py` and `test_timing.py`: the native window timings per (initial, repeat) pair and rig);
   plus a per-module count of `... FAIL` / `... ERROR` / `... skipped` verbose lines (WHICH tests go red on an older
   version).
5. Output: a header (date, `uname -srm`, `/etc/os-release PRETTY_NAME`, python, source mode, guard note, the exact
   command), the table, a per-version block of the raw `[br4-timing]` lines, and a cross-version diff of those lines
   against the reference (system-binary) row, AFTER normalising the `tmux=<version>` token AND every float
   (`\b\d+\.\d+\b` → `F`; the measured `%.3f` elapsed values are jitter, so raw lines could never diff "identical"):
   "identical" or the differing normalised lines — that structural diff is the "native-difference note"; the report
   states that the diff is over normalised lines while the per-version block keeps the raw lines.
6. Exit code: 0 iff the system-binary row is `pass` and every row has a verdict; 1 otherwise; 2 usage error.
7. `--pacman-cache DIR`: for each `tmux-*.pkg.tar.zst` (never `.sig`) run `bsdtar -xf <pkg> -C <tmp> usr/bin/tmux`,
   probe `usr/bin/tmux -V`, de-duplicate by version string (keep the first seen — the system binary wins for 3.8a),
   then run the matrix over the union of `BR_TMUX_BINARIES` + extracted binaries.
8. README (Mode A): `## Supported tmux / OS` — a table of **passing** versions only (tmux | OS | suite | date |
   notes), one line naming the versions that were run and failed, and the mandatory statement that tmux ≤3.7 is
   unsupported even if `list-keys` looks right (reason: `send-keys -K` dispatch changed in 3.8, issue 3476).
9. `MIN_SUPPORTED` stays `'3.8'`; record "confirmed" in notes.md. If 3.8 (non-a) passes, README lists 3.8 and 3.8a.

### Success Criteria

- [ ] `--dry-run` with `--pacman-cache /var/cache/pacman/pkg` lists 3.6a, 3.6b, 3.7c, 3.8 and 3.8a (five
      distinct `tmux -V` strings) and exits 0 in < 10 s, with no suite run
- [ ] The copy root is a git repository in default mode (`tests/test_packaging.py` `git ls-files -s` and
      `tests/test_release.py` `git clone` both succeed there); `--clone` is documented as HEAD-only
- [ ] The 3.8a row: `pass`, `OK`, `skipped=0`; its `Ran N tests` ≥ the count the single command reports on 3.8a
- [ ] Rows for 3.7c, 3.6b, 3.6a exist with honest verdicts and failure/error counts; the script never aborts on them
- [ ] A `BR_TMUX_BINARIES=/nonexistent/tmux` run yields one `binary unusable` row, exit 1, no traceback
- [ ] `Workspace().env["PATH"]` is exactly `/usr/bin:/bin` for the installed tmux and starts with the binary's own
      directory for a stub `tmux` at a path containing a space (unit-tested; both branches)
- [ ] README's supported table contains exactly the versions whose rows are `pass`; says ≤3.7 unsupported; shows OS
- [ ] `git diff --stat` touches only: tests/run_matrix.py (new), tests/brharness.py, tests/test_isolation.py,
      README.md, plan/001_fdc5bc2c748f/P1M5T2S1/research/*

## All Needed Context

### Context Completeness Check

Passes the "No Prior Knowledge" test: every path, line anchor, regex, command, env name and the reason for the PATH
change are stated. The only facts an implementer needs from the environment are the pacman cache path, the installed
tmux version and `uname -srm` — the script records all three itself.

### Documentation & References

```yaml
- url: https://docs.python.org/3/library/unittest.html#command-line-interface
  why: the discovery command (-s/-p/-v), "Ran N tests in Xs", exit status 0 on success, non-zero otherwise
  critical: everything (per-test lines + summary) is on STDERR; the final line is exactly "OK" only when nothing
            failed and nothing was skipped — "OK (skipped=n)" is NOT a pass for the matrix.

- url: https://docs.python.org/3/library/subprocess.html#subprocess.run
  why: capture_output/text/timeout/stdin=DEVNULL/cwd/env semantics; TimeoutExpired carries partial output
  critical: always stdin=DEVNULL (shellcheck-style stdin readers hang), argv lists (never shell strings), and
            inherit os.environ verbatim + BR_TMUX — a whitelist would drop the guard and the harness's own hooks.

- url: https://docs.python.org/3/library/shutil.html#shutil.copytree
  why: copy of the working tree with ignore= (patterns matched per directory level; ".git" matches the dir name)
  critical: copytree of the WORKING TREE (default) includes uncommitted edits — the matrix must test the tree that
            will ship; `--clone` (git clone) tests HEAD only and silently lacks uncommitted changes.

- url: https://docs.python.org/3/library/shutil.html#shutil.which
  why: which(cmd, path=...) resolves against a given PATH string; used for the workspace PATH rule and the default binary
  critical: which() with path="/usr/bin:/bin" returns None if tmux is not there — treat as "differs", not as error.

- url: https://github.com/tmux/tmux/blob/master/CHANGES
  why: 3.7c→3.8 entries for send-keys -K (dispatch change; the G21 reason the floor cannot go below 3.8)
  critical: do not cite from memory — quote only what the matrix shows plus the existing spec_gaps.md G21 wording.

- url: https://github.com/tmux/tmux/issues/3476
  why: the issue spec_gaps.md G21 cites for the -K dispatch change; the README statement links it
  critical: README must say ≤3.7 is unsupported EVEN IF list-keys looks right (PRD: "Do not mark a behavior
            supported just because list-keys looks correct").

- url: https://archlinux.org/packages/extra/x86_64/tmux/
  why: provenance of the cached packages the matrix extracts (prebuilt, signed by Arch; .sig files are skipped)
  critical: these binaries link the system libevent 2.1.13 / ncursesw 6.6 — they run unmodified; no build step.

- file: tests/brharness.py
  why: _find_tmux() lines 65–81 (BRHARNESS_TMUX → shutil.which → RuntimeError "Set BRHARNESS_TMUX or PATH");
        TMUX_BIN line 81; docstring "Environment hook" lines 26–29; Workspace._env lines 104–114 ("PATH": "/usr/bin:/bin")
  pattern: keep _find_tmux's usability checks exactly; add BR_TMUX as the first lookup, BRHARNESS_TMUX second
  gotcha: REPO_ROOT is a pathlib.Path; Workspace.env returns a fresh dict per access; OVERRIDABLE still wins.

- file: tests/test_isolation.py
  why: lines ~305–335: existing TMUX_BIN tests (absolute, X_OK; BRHARNESS_TMUX popped, mock.patch("brharness.shutil.which"),
        return_value=None) + importlib.reload(brharness) in try/finally → RuntimeError)
  pattern: mirror that try/finally reload + env restore for the three new tests
  gotcha: lines 336–353 scan brharness.py and test_isolation.py for network needles built by concatenation — do not
          add the bare words; "BR_TMUX" is not a needle.

- file: tests/test_fixtures.py
  why: line 40 STUB_TMUX = brharness.TMUX_BIN with the comment "absolute: the workspace PATH is /usr/bin:/bin and
        BRHARNESS_TMUX may differ" — documents the very limitation this task removes for PATH lookups
  gotcha: leave it; the stub is still correct (absolute path works under both PATH forms).

- file: bind_repeat.tmux  (READ-ONLY here)
  why: line 10 TMUX_BIN=tmux resolved on PATH at call time; line 47 MIN_SUPPORTED='3.8'; lines 68–91 the version and
        capability gate (t -V, command-alias array, #{q:}, run-shell args, run-shell -E)
  gotcha: on ≤3.7 the gate refuses before touching a binding — so the 3.7c row will show many failures/errors
          from tests that expect a registered alias. That is the evidence, not a bug to fix.

- file: tests/test_control.py  and  tests/test_timing.py
  why: the "[br4-timing] tmux=%s initial=%d repeat=%d …" print() lines (test_control ~250, ~283; test_timing ~226, ~277)
        are the native-difference notes the matrix must collect; test_timing's self.version() (line 197) reads the
        server version, so the lines carry the SERVER version being tested
  gotcha: P1.M4.T3.S1 is landing test_timing.py in parallel — treat it as present; collect by regex, never by name.

- file: plan/001_fdc5bc2c748f/P1M5T1S1/PRP.md
  why: the release gate contract — SINGLE_COMMAND, the fresh-copy-at-a-path-with-spaces pattern, summary parsing
        (stderr, exact "OK"), the BIND_REPEAT_RELEASE_INNER recursion guard (terminus asserts cwd/tests/test_release.py)
  gotcha: that PRP assumed the matrix would set BRHARNESS_TMUX; THIS contract names BR_TMUX. Resolution: BR_TMUX wins,
          BRHARNESS_TMUX stays honoured. test_release.py may not exist yet when you start — nothing here may depend on it.

- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md
  why: G3 (MIN_SUPPORTED=(3,8); README lists exactly the matrix-passing versions), G21 (-K dispatch changed in 3.8)
  section: table rows G3, G21

- file: plan/001_fdc5bc2c748f/P1M1T2S2/research/notes.md  and  plan/001_fdc5bc2c748f/P1M4T3S1/research/notes.md (F3)
  why: the native window rule the timing notes encode: repeat-time 0 → no window; (600,600)→600; (0,600)→600;
        (150,600)→150/150/600; (600,150)→600/600/150 (entry / different member / same key); MARGIN_S = 0.30 s
  critical: these windows are measured on 3.8a; a different version may legitimately print different numbers —
            record them in the notes block and the diff; do not "fix" tests to make them match.
```

### Current Codebase tree (repository root; `.pi/` untracked, `plan/` tracked)

```bash
├── bind_repeat.tmux            # entry point; MIN_SUPPORTED='3.8' (line 47); TMUX_BIN=tmux on PATH (line 10) — READ-ONLY
├── scripts/bind-repeat.sh      # config-time adapter — READ-ONLY
├── tests/
│   ├── brharness.py            # _find_tmux() 65–81 (BRHARNESS_TMUX only); Workspace._env PATH="/usr/bin:/bin" 104–114
│   ├── test_isolation.py       # TMUX_BIN / BRHARNESS_TMUX tests ~305–335 (reload + env-restore pattern)
│   ├── test_control.py         # prints "[br4-timing] …" (3 print sites)
│   ├── test_timing.py          # P1.M4.T3.S1 (parallel): prints "[br4-timing] …" (2 print sites); slow
│   ├── test_release.py         # P1.M5.T1.S1 (parallel): clone-suite + hygiene; may not exist yet
│   └── test_*.py (14 more)     # adapter client dispatcher fixtures input key member packaging registration reload server table
├── README.md                   # design-stage; line 23 "**Supported tmux.** …" paragraph; "## Installation" at line 49
└── plan/001_fdc5bc2c748f/P1M5T2S1/research/   # empty — your notes.md and matrix_report.md go here
```

Host facts (measured): `/usr/bin/tmux` → `tmux 3.8a`; `uname -srm` → `Linux 7.3.9-arch1-1 x86_64`;
`/var/cache/pacman/pkg/`: `tmux-3.6_a-1`, `tmux-3.6_b-2`, `tmux-3.7_c-1`, `tmux-3.8-1`, `tmux-3.8_a-1` (`.pkg.tar.zst`,
plus `.sig`); tools present: `bsdtar`, `zstd`, `git`, `shellcheck`, `ruff`, `unshare`; `byacc` MISSING, no tmux source
tarball anywhere under `/home`, `/tmp`, `/opt`, `/usr/src`, `/var/cache` → building from source offline is impossible.

### Desired Codebase tree with files to be added and responsibility of file

```bash
├── tests/run_matrix.py                     # NEW — the matrix runner (stdlib; argparse; Markdown to stdout)
├── tests/brharness.py                      # MODIFIED — BR_TMUX precedence; workspace_path(); docstring hook paragraph
├── tests/test_isolation.py                 # MODIFIED — +3 unit tests for BR_TMUX / PATH rule
├── README.md                               # MODIFIED — + "## Supported tmux / OS" section before "## Installation"; 1 sentence at line 23
└── plan/001_fdc5bc2c748f/P1M5T2S1/research/
    ├── notes.md                            # EXISTING (N1–N5 research notes) — EXTEND: append "## Matrix run"; never overwrite
    ├── matrix_report.md                    # NEW — stdout of the full run (the evidence table)
    └── logs/                               # NEW — <version>.stdout.log / .stderr.log per binary (--log-dir)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: PATH. The product resolves `tmux` on PATH at call time (bind_repeat.tmux:10) and run-shell children inherit
# the SERVER's environment. The harness spawns servers with Workspace.env (PATH="/usr/bin:/bin"). Selecting an extracted
# binary via BR_TMUX without changing PATH = 3.7c servers driven by the 3.8a client and gated as 3.8a → FALSE evidence.
# Rule (workspace_path): if shutil.which("tmux", path="/usr/bin:/bin") and os.path.samefile(it, TMUX_BIN) → "/usr/bin:/bin"
# else os.path.dirname(TMUX_BIN) + ":/usr/bin:/bin". Prepending a directory that contains ONLY the selected tmux is safe.

# CRITICAL: recursion cost. test_release.py (P1.M5.T1.S1) re-runs the whole suite from a fresh clone unless
# BIND_REPEAT_RELEASE_INNER=1 is set; its terminus then asserts cwd/tests/test_release.py exists and returns "ok".
# The matrix already IS a fresh-copy run at a path with spaces, so set the guard by default (footnote it in the table);
# --nested leaves it unset for the strictest run. Harmless if test_release.py does not exist yet.

# CRITICAL: sequential only. test_timing/test_control measure 150 ms vs 600 ms windows with MARGIN_S=0.30; a parallel
# run per binary would load the host and turn timing rows red for the wrong reason. One binary at a time; fresh copy
# per binary (no shared __pycache__, no cross-version socket reuse — the harness uses a private -S socket per Workspace).

# CRITICAL: what the copy contains — and that it is a git repo. (a) git clone = HEAD only: your uncommitted
# brharness.py/run_matrix.py edits would be ABSENT and BR_TMUX silently unsupported. (b) Dropping .git from the copy
# breaks tests/test_packaging.py:75 (`git ls-files -s <entry>`) and tests/test_release.py:99 (`git clone --quiet`,
# asserts .git exists) — the 3.8a row would be fail/skipped, never pass. Default = copytree of the working tree WITH
# .git (ignore only __pycache__, .ruff_cache, *.pyc, .pi — .pi holds large logs); no .git in the source → init +
# commit IN THE COPY ONLY (never in the repository). --clone = HEAD only, after the orchestrator has committed everything.

# CRITICAL: the no-network scan. test_release.py walks tests/*.py for the needles "urllib", "socket.AF_INET",
# "socket.create_connection", "import http", "http.client", "http.server". run_matrix.py lives in tests/ — it must
# not contain those literals, not even in comments/docstrings. It needs no socket: subprocess + files only.

# CRITICAL: no tmux kill-server in your shell commands — the environment's deny rule blocks it; the harness tears its
# own servers down (Workspace.close / Server.stop). Never touch the user's tmux server: extracted binaries only ever
# run with -S <private socket> inside the harness.

# CRITICAL: a failing older version is a RESULT, not a bug. Do not edit bind_repeat.tmux, scripts/bind-repeat.sh, or
# any product test to make 3.7c/3.6x greener. Only a harness defect that ALSO misbehaves on 3.8a may be fixed (report it).

# GOTCHA: unittest prints to STDERR; parse cp.stderr. "OK (skipped=1)" and "FAILED (failures=3, errors=1, skipped=2)"
# are the non-pass forms; the counts can appear in any combination (regex all `key=(\d+)` pairs on the last line).
# GOTCHA: TimeoutExpired — catch, record verdict "harness error", include cp output if available (exc.stdout/.stderr are
# bytes even with text=True), kill the whole process group is NOT needed: subprocess.run kills the child on timeout, but
# tmux servers it started may linger in the temp dir — remove the temp tree with ignore_errors=True afterwards.
# GOTCHA: bsdtar -xf pkg -C dir usr/bin/tmux extracts to dir/usr/bin/tmux. Probe with [binary, "-V"]; a missing soname
# yields a non-zero rc → verdict "binary unusable", continue.
# GOTCHA: dedupe by `tmux -V` string: the 3.8a package equals /usr/bin/tmux; keep the first seen (system binary first).
# GOTCHA: paths with spaces everywhere (tmp prefix "bind repeat matrix "); always argv lists; cwd= is the copy root.
# GOTCHA: `ruff check` only. Never `ruff format`, never py_compile (writes tests/__pycache__, not gitignored). Syntax-check
# with ast.parse. Run discovery with -p 'test_*.py' quoted in your own shell (zsh glob).
# GOTCHA: README anchor for "## Supported tmux / OS" on GitHub is "#supported-tmux--os" (slash dropped, spaces → hyphens).
# GOTCHA: the user's AGENTS.md: unhedged statements are facts — do not re-verify the pacman cache or versions by hand;
# run_matrix.py records them at run time anyway.
```

## Implementation Blueprint

### Data models and structure

No ORM/pydantic. Two small dataclasses-free structures: a `Row` dict per binary and the module constants.

```python
"""Version/OS matrix for tmux-bind-repeat (PRP P1.M5.T2.S1). stdlib only; NOT a test module (never matched by
-p 'test_*.py'). For each tmux binary: copy this checkout to a path with spaces and run the release suite there with
BR_TMUX=<binary>; print one Markdown evidence row per binary. Older versions failing is a valid result."""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))        # repository root (tests/..)
DISCOVERY = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
RELEASE_INNER = "BIND_REPEAT_RELEASE_INNER"                               # test_release.py's recursion guard (P1.M5.T1.S1)
IGNORE = shutil.ignore_patterns("__pycache__", ".ruff_cache", "*.pyc", ".pi")   # .git is COPIED (Task 4)
FAILLINE = re.compile(r"\((test_[a-z0-9_]+)\.[\w.]+) \.\.\. (FAIL|ERROR|skipped)")   # per-module red/skip list
RAN = re.compile(r"^Ran (\d+) tests? in ([0-9.]+)s$", re.M)
COUNTS = re.compile(r"\b(failures|errors|skipped)=(\d+)")
NOTE = re.compile(r"^\[br4-[a-z-]+\] .*$", re.M)                          # native-difference notes from the tests
VERDICTS = ("pass", "fail", "skipped", "harness error", "binary unusable")
DEFAULT_TIMEOUT = 3600                                                   # per binary, upper bound; record the real time
```

In `brharness.py` (modify, keep everything else):

```python
BASE_PATH = "/usr/bin:/bin"          # the whitelist PATH every workspace used until now

def workspace_path(tmux_bin=None):
    """PATH for child processes: the selected tmux's directory goes first unless /usr/bin:/bin already resolves to it."""
    tmux_bin = tmux_bin or TMUX_BIN
    on_path = shutil.which("tmux", path=BASE_PATH)
    if on_path and os.path.samefile(on_path, tmux_bin):
        return BASE_PATH
    return os.path.dirname(tmux_bin) + ":" + BASE_PATH
# Workspace.__init__: "PATH": workspace_path(),   (overrides still replace it)
# _find_tmux(): explicit = os.environ.get("BR_TMUX") or os.environ.get("BRHARNESS_TMUX");  error text names both.
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: MODIFY tests/brharness.py — BR_TMUX precedence and the PATH rule
  - IMPLEMENT: in _find_tmux() (lines 65–81) read BR_TMUX first, then BRHARNESS_TMUX, then shutil.which("tmux");
    keep every existing usability check; update the RuntimeError text to "Set BR_TMUX or PATH". Add BASE_PATH and
    workspace_path() right after TMUX_BIN = _find_tmux() (line 81); in Workspace.__init__ replace the literal
    "PATH": "/usr/bin:/bin" with "PATH": workspace_path(). Update the docstring paragraph (lines 26–29):
    "BR_TMUX (preferred; used by tests/run_matrix.py) or BRHARNESS_TMUX may be set to the absolute path of a tmux
    binary; the selected binary's directory is put first on every workspace PATH so the product's own `tmux` lookups
    and run-shell children see the same version."
  - GOTCHA: workspace_path() must not raise when tmux is not on /usr/bin:/bin (which() → None → prepend branch).
  - GOTCHA: os.path.samefile needs both to exist; TMUX_BIN is validated absolute by _find_tmux.

Task 2: ADD to tests/test_isolation.py (next to the ~305–335 tests) — three tests, same reload/restore pattern
  - test_br_tmux_puts_a_binary_outside_the_workspace_path_first_on_path:
      stub = ws.path("bin dir", "tmux")  (a Workspace temp dir gives cleanup; the dir name has a space);
      write "#!/bin/sh\necho tmux 3.8a\n", chmod 0o755; save+set os.environ["BR_TMUX"]=stub, pop BRHARNESS_TMUX;
      try: importlib.reload(brharness); assertEqual(brharness.TMUX_BIN, stub);
           with brharness.Workspace() as w: assertEqual(w.env["PATH"], os.path.dirname(stub) + ":/usr/bin:/bin")
      finally: restore env; importlib.reload(brharness)
  - test_br_tmux_wins_over_brharness_tmux_and_both_fall_back_to_path: set both env vars to two stubs → TMUX_BIN is
      the BR_TMUX one; pop both → TMUX_BIN is absolute, X_OK, and brharness.workspace_path() == "/usr/bin:/bin"
      on this host (the installed tmux is /usr/bin/tmux); also assert Workspace().env["PATH"] == "/usr/bin:/bin".
  - test_workspace_path_override_still_wins: Workspace(PATH="/x") → env["PATH"] == "/x" (if PATH is in OVERRIDABLE;
      read OVERRIDABLE first — if it is not, assert instead that the override raises HarnessError, same as other keys)
  - FOLLOW pattern: test_isolation.py lines ~323–334 (unittest.mock, importlib.reload in try/finally)
  - GOTCHA: never write the network needles; never skip — if /usr/bin/tmux is absent the test fails (that is correct)

Task 3: CREATE tests/run_matrix.py — resolution + probes (no suite yet)
  - IMPLEMENT: resolve_binaries(spec, pacman_cache) → list of absolute paths: BR_TMUX_BINARIES split (fallback
    [shutil.which("tmux")] or fail with exit 2); if pacman_cache: for name in sorted(os.listdir(cache)) if
    re.fullmatch(r"tmux-.*\.pkg\.tar\.zst", name): bsdtar -xf into a temp dir (argv list, stdin=DEVNULL), take
    usr/bin/tmux; dedupe by tmux_version() string keeping the first. tmux_version(binary) → ("3.8a", rc) or
    (None, rc) when unusable. A --dry-run prints: date, uname -srm, PRETTY_NAME, python, source mode, the command,
    and one line per binary "path  →  tmux X.Y" then exits 0.
  - GOTCHA: the temp dir prefix has a space; extracted dirs are deleted by the finally/atexit cleanup.

Task 4: CREATE in run_matrix.py — copy + run + parse
  - IMPLEMENT: copy_checkout(dest, clone): --clone → git clone --quiet ROOT dest (assert rc 0, "", ""); default →
    shutil.copytree(ROOT, dest, ignore=IGNORE) WITH .git; if dest/.git is then absent (source is a tarball), run
    git -C dest init -q, git -C dest add -A, git -C dest -c user.name=matrix -c user.email=matrix@invalid
    commit -q -m matrix (each stdin=DEVNULL; assert rc 0). red = FAILLINE.findall(cp.stderr) → per-module counter
    {module: n} printed in the per-version block. --log-dir DIR writes <version>.stdout.log / <version>.stderr.log
    (raw unittest output; the Level 3 pre-check reads them). run_suite(cwd, binary, timeout, nested) → cp or TimeoutExpired:
    env = dict(os.environ, BR_TMUX=binary) (+ RELEASE_INNER="1" unless nested); subprocess.run(DISCOVERY, cwd=cwd,
    env=env, stdin=DEVNULL, capture_output=True, text=True, timeout=timeout).
    summarize(cp): last line of cp.stderr.strip(); ran = RAN.search; counts = dict(COUNTS.findall(last line));
    verdict: "pass" if rc==0 and last=="OK"; "skipped" if last.startswith("OK ("); "fail" if last.startswith("FAILED");
    "harness error" otherwise (no RAN line / rc!=0 with OK). notes = NOTE.findall(cp.stdout).
  - GOTCHA: a self-check line per run: also run [sys.executable, "-B", "-c",
    "import brharness,sys;print(brharness.TMUX_BIN);print(brharness.Workspace().env['PATH'])"] in the copy with the
    same env and record both values in the per-version block — proves harness binary and product PATH agree.

Task 5: CREATE in run_matrix.py — Markdown report + main()
  - IMPLEMENT: header lines (ISO date, uname -srm, PRETTY_NAME, python, source mode, guard on/off, DISCOVERY joined
    with shell quoting, BR_TMUX_BINARIES, copy mode, log dir); table columns: tmux | binary | OS | verdict | tests |
    failures | errors | skipped | wall s | summary line; then "## Timing notes" per version (fenced block of the raw
    lines with their floats, the PATH self-check, the per-module red/skip counter) and a "## Native differences vs
    reference (normalised lines)" list: normalise() each NOTE line (version token → X, every float → F) and compare
    to the reference (system-binary) row → "identical" or the differing normalised lines.
  - main(): argparse (--dry-run, --pacman-cache DIR, --clone, --nested, --timeout S); sequential loop; cleanup every
    temp tree (ignore_errors=True); exit 0 iff reference row is pass and every row has a verdict in VERDICTS, else 1;
    argparse errors exit 2 (default behaviour).

Task 6: RUN — dry run, single row, then the full matrix (background)
  - SEE Validation Loop Level 3. Save stdout to plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md.

Task 7: WRITE README section + research notes (only after the full run completed)
  - README: insert before "## Installation" (line 49) exactly the section skeleton below, table rows = pass rows
    only; the "run and failed" line lists the non-pass versions with their verdict; edit the sentence at line 23
    "Which versions passed the release matrix is listed in the matrix table, completed at release;" →
    "Which versions passed the release matrix is listed under [Supported tmux / OS](#supported-tmux--os);".
  - notes.md EXISTS (N1–N5): APPEND a "## Matrix run" section — inventory (cache contents), the PATH finding,
    per-version verdict + wall time + Ran N tests, the normalised [br4-timing] diff summary, the MIN_SUPPORTED
    verdict ("confirmed 3.8; not lowered; ≤3.7 unsupported per G21"). Use the edit tool; never `write` it.
```

### Implementation Patterns & Key Details

```python
# Pattern A — every subprocess call (argv list, no stdin, captured):
cp = subprocess.run(DISCOVERY, cwd=copy_root, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=t)

# Pattern B — verdict from the unittest summary (stderr):
lines = cp.stderr.strip().splitlines()
last = lines[-1] if lines else ""
m = RAN.search(cp.stderr)
if cp.returncode == 0 and last == "OK":            verdict = "pass"
elif last.startswith("OK ("):                      verdict = "skipped"      # OK (skipped=n) — never a pass
elif last.startswith("FAILED"):                    verdict = "fail"
else:                                              verdict = "harness error"  # no summary, rc!=0, crash
tests = int(m.group(1)) if m else None; secs = float(m.group(2)) if m else None
counts = {k: int(v) for k, v in COUNTS.findall(last)}      # failures / errors / skipped, any combination

# Pattern C — the workspace PATH rule (brharness.py):
def workspace_path(tmux_bin=None):
    tmux_bin = tmux_bin or TMUX_BIN
    on_path = shutil.which("tmux", path=BASE_PATH)
    if on_path and os.path.samefile(on_path, tmux_bin):
        return BASE_PATH
    return os.path.dirname(tmux_bin) + ":" + BASE_PATH

# Pattern D — timing-note normalisation for the cross-version diff: the version token AND every measured float
# (entry_to_root=%.3f, entry=, member=, same_key= …) vary run to run; only structural tokens may drive the diff.
def normalise(line):
    line = re.sub(r"^(\[br4-[a-z-]+\] tmux=)\S+", r"\1X", line)
    return re.sub(r"\b\d+\.\d+\b", "F", line)
# diff = {normalise(l) for l in row.notes} ^ {normalise(l) for l in reference.notes}; raw lines stay in the block.

# Pattern E — pacman cache extraction (no network, no build):
cp = subprocess.run(["bsdtar", "-xf", os.path.join(cache, name), "-C", dest, "usr/bin/tmux"],
                    stdin=subprocess.DEVNULL, capture_output=True, text=True)
binary = os.path.join(dest, "usr", "bin", "tmux")   # bsdtar keeps the package's relative path
```

### README section skeleton (Task 7 — fill every `<<…>>` from the report; delete no statement)

```markdown
## Supported tmux / OS

Verified, not inferred: each version below ran the full release suite (`python3 -B -m unittest discover -s tests -p 'test_*.py' -v`)
against that tmux binary, from a fresh copy of this repository at a path containing a space, on the OS shown.

| tmux | OS (`uname -srm`) | Suite | Date | Notes |
| --- | --- | --- | --- | --- |
| <<3.8a>> | <<Linux 7.3.9-arch1-1 x86_64>> | OK — <<N>> tests, 0 skipped | <<YYYY-MM-DD>> | reference version: timings in this README were measured on it |
| <<3.8 — only if its row is pass>> | <<…>> | <<…>> | <<…>> | <<normalised [br4-timing] lines identical to 3.8a, or the structural differences…>> |

Tested and rejected: tmux <<3.7c, 3.6b, 3.6a — verdicts>>. tmux **3.7 and older are unsupported** even if `list-keys`
shows the bindings: the `send-keys -K` dispatch the two-binding expansion relies on changed in 3.8
([tmux issue 3476](https://github.com/tmux/tmux/issues/3476)), and the entry point refuses those versions before
touching a binding. Only the versions in the table have passed; newer versions are untested until they are added here.
```

### Integration Points

```yaml
DISCOVERY:   # run_matrix.py is NOT a test module; nothing to register. Its name must not start with "test_".
PIPELINE:    # no .prd/checks.json → the orchestrator's validation loop is the gate; this item's gate is the matrix run itself.
GATE:        # consumes P1.M5.T1.S1's single command verbatim (DISCOVERY) and its recursion guard; works if test_release.py is absent.
DOCS:        # README "Supported tmux / OS" (additive). P1.M5.T3.S1 owns the release README rewrite — leave everything else.
PRODUCT:     # bind_repeat.tmux / scripts/bind-repeat.sh untouched; MIN_SUPPORTED stays '3.8'.
GIT:         # do not commit or stage.
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback) — after each file

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/run_matrix.py tests/brharness.py tests/test_isolation.py        # "All checks passed!"
for f in tests/run_matrix.py tests/brharness.py tests/test_isolation.py; do
  python3 -B -c "import ast,sys; ast.parse(open('$f').read(), '$f')" && echo "SYNTAX_OK $f"; done
grep -nE "skipTest|skipIf|skipUnless|expectedFailure" tests/test_isolation.py tests/run_matrix.py   # no new hits
# expected: no tests/__pycache__ created (ast.parse, not py_compile)
```

### Level 2: Unit Tests (the harness change)

```bash
cd tests && python3 -B -m unittest test_isolation -v 2>&1 | tail -n 4; cd ..      # 3 new tests ... OK
cd tests && python3 -B -m unittest test_client test_fixtures test_server -v 2>&1 | tail -n 2; cd ..   # PATH consumers still OK
# Negative probe (must FAIL, then revert): temporarily hardcode workspace_path() to return BASE_PATH and re-run the
# stub-path test → AssertionError on PATH; restore.
```

### Level 3: Integration (the matrix itself — run in the background; each suite run is minutes, five are longer)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
python3 -B tests/run_matrix.py --dry-run --pacman-cache /var/cache/pacman/pkg
# expected: header (uname -srm = Linux 7.3.9-arch1-1 x86_64, PRETTY_NAME = Arch Linux) and five lines
#   /var/cache/pacman/pkg/tmux-3.6_a-1…  → tmux 3.6a ; 3.6b ; 3.7c ; 3.8 ; /usr/bin/tmux → tmux 3.8a ; exit 0

BR_TMUX_BINARIES=/nonexistent/tmux python3 -B tests/run_matrix.py; echo "rc=$?"
# expected: one row "binary unusable", no traceback, rc=1

BR_TMUX_BINARIES=/usr/bin/tmux python3 -B tests/run_matrix.py --log-dir /tmp/one-row-logs > /tmp/one-row.md; echo "rc=$?"
# PRE-CHECK — required BEFORE the full matrix. Verbose unittest lines read "test_x (test_mod.Class.test_x) ... ok":
grep -c '(test_packaging\.' /tmp/one-row-logs/3.8a.stderr.log; grep -c '(test_release\.' /tmp/one-row-logs/3.8a.stderr.log
# expected: both counts > 0 (both git-using modules discovered in the copy) — then:
grep -cE '\(test_(packaging|release)\.[^)]*\) \.\.\. (FAIL|ERROR|skipped)' /tmp/one-row-logs/3.8a.stderr.log   # expected: 0
grep -E '3\.8a' /tmp/one-row.md | head -n 2; tail -n 3 /tmp/one-row.md
# expected: 3.8a row pass / OK / skipped=0, rc=0. If test_packaging or test_release is red here, STOP: the copy is not
# a git repo — fix copy_checkout (Task 4), never the tests. Only after this passes, launch the full matrix.

python3 -B tests/run_matrix.py --pacman-cache /var/cache/pacman/pkg --log-dir plan/001_fdc5bc2c748f/P1M5T2S1/research/logs \
  > plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md 2> /tmp/matrix.err; echo "rc=$?"
# expected: five rows; 3.8a pass; 3.8 pass (hypothesis — verify); 3.7c/3.6b/3.6a: fail or harness error with counts;
# rc=0. Run this via a background task (bg_run, isAgent:false) — it is long. Do not run binaries in parallel.

python3 -B -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tail -n 2       # whole suite still ends "OK"
```

### Level 4: Creative & Domain-Specific Validation

```bash
# Evidence integrity: the harness binary and the product PATH agree, per version — read the self-check lines in the report
grep -n -A2 "self-check" plan/001_fdc5bc2c748f/P1M5T2S1/research/matrix_report.md | head -n 20
# expected for 3.7c: TMUX_BIN=/…/3.7c/usr/bin/tmux and PATH beginning with that directory

# Older-version gate really fires (read-only product): run the entry point's own gate against 3.7c in a throwaway
# server — the suite's registration tests already assert the refusal message; confirm the summary shows them red, e.g.
grep -c "not supported" plan/001_fdc5bc2c748f/P1M5T2S1/research/logs/3.7c.stderr.log || true     # informational only

# Strictest 3.8a row (nested clone-suite included): once, in the background
BR_TMUX_BINARIES=/usr/bin/tmux python3 -B tests/run_matrix.py --nested > /tmp/strict.md; tail -n 2 /tmp/strict.md

# Offline proof (manual, informational): the matrix never uses the network — the no-network scan in test_release covers tests/
grep -nE "urllib|AF_INET|create_connection|http\.client" tests/run_matrix.py    # expected: no output

# README sanity
grep -n "Supported tmux / OS" README.md && grep -c "3.7 and older are unsupported" README.md   # heading present; statement = 1
git diff --stat    # only tests/run_matrix.py tests/brharness.py tests/test_isolation.py README.md plan/…/P1M5T2S1/research/*
```

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check` clean on the three files; `ast.parse` OK; no `tests/__pycache__` created
- [ ] `test_isolation` → OK with three new tests; whole suite → final line exactly `OK`
- [ ] `--dry-run` lists five distinct versions, exits 0, runs no suite
- [ ] `BR_TMUX_BINARIES=/nonexistent/tmux` → `binary unusable`, rc 1, no traceback
- [ ] Full matrix completed sequentially; rc 0; `matrix_report.md` saved; per-version wall times and `Ran N tests` in notes.md
- [ ] 3.8a row `pass` with `skipped=0`; the self-check line shows `PATH` starting with the selected binary's directory for every non-system binary
- [ ] Single-row pre-check ran first: `test_packaging` and `test_release` discovered and green in `3.8a.stderr.log`

### Feature Validation

- [ ] Every binary obtainable offline has a row (3.6a, 3.6b, 3.7c, 3.8, 3.8a); older-version failures recorded, nothing "fixed"
- [ ] `[br4-timing]` lines captured per version and diffed against the reference row
- [ ] README "Supported tmux / OS" lists exactly the `pass` versions; names rejected versions; states ≤3.7 unsupported with the issue link; shows `uname -srm`
- [ ] `MIN_SUPPORTED` unchanged at `'3.8'`; verdict recorded in notes.md; `bind_repeat.tmux`/`scripts/bind-repeat.sh` byte-identical
- [ ] Line 23 of README points at the new section; no other README text changed
- [ ] `research/notes.md` was extended with `## Matrix run` (N1–N5 intact); `matrix_report.md` + `logs/` are the only new files there

### Code Quality Validation

- [ ] run_matrix.py: stdlib only, no `test_` prefix, no network needles, argv lists, `stdin=DEVNULL`, env inherited verbatim
- [ ] brharness.py change is minimal: precedence + `workspace_path()` + docstring; default host PATH still `/usr/bin:/bin`
- [ ] New tests follow the existing reload/restore pattern; no skip directives; temp dirs cleaned (ignore_errors=True)

### Documentation & Deployment

- [ ] No new environment variable outside tests (`BR_TMUX`, `BR_TMUX_BINARIES` are test-side only; the product gains none)
- [ ] P1.M5.T3.S1 can lift the section verbatim (self-contained; no references to plan/ paths in README)

---

## Anti-Patterns to Avoid

- ❌ Selecting an out-of-`/usr/bin` tmux without the PATH rule — servers on 3.7c, gate and dispatch on 3.8a: false evidence
- ❌ `git clone` as the default copy while your edits are uncommitted — the copy silently lacks BR_TMUX support
- ❌ Dropping `.git` from the copy — `test_packaging`/`test_release` go red and the 3.8a row can never be `pass`
- ❌ Diffing raw `[br4-timing]` lines — `%.3f` jitter would read as a native difference; normalise floats first
- ❌ Overwriting `research/notes.md` — append `## Matrix run` instead
- ❌ Treating `OK (skipped=n)` as pass, or reading the summary from stdout
- ❌ Running binaries in parallel — timing tests measure 150/600 ms windows; load turns them red for the wrong reason
- ❌ Editing the product, MIN_SUPPORTED, or product tests to make an older version green; lowering MIN_SUPPORTED below 3.8
- ❌ Marking a version supported because `list-keys` looked right (PRD §6.1, G21)
- ❌ Network use: downloading tmux tarballs or building from source (none available offline; BR9)
- ❌ Rewriting README beyond the one section and one sentence (P1.M5.T3.S1 owns the rewrite)
- ❌ `tmux kill-server` in your own shell commands (deny rule; the harness owns teardown)
- ❌ Writing the network needles literally inside tests/run_matrix.py (the release scan covers tests/ recursively)
