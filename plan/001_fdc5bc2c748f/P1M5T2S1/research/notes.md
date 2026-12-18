# P1.M5.T2.S1 research notes — version/OS matrix

Host (measured, not to be re-verified): Arch Linux, `uname -srm` = `Linux 7.3.9-arch1-1 x86_64`, `/usr/bin/tmux` →
`tmux 3.8a` (pacman `3.8_a-1`), Python 3.14.10. Tools: bsdtar, zstd, git, shellcheck, ruff, unshare present; byacc absent.

## N1 — Which tmux binaries are obtainable offline

`/var/cache/pacman/pkg/`: `tmux-3.6_a-1`, `tmux-3.6_b-2`, `tmux-3.7_c-1`, `tmux-3.8-1`, `tmux-3.8_a-1` (`.pkg.tar.zst` + `.sig`).
`bsdtar -xf <pkg> -C <dir> usr/bin/tmux` yields a runnable binary linked against the system libevent 2.1.13 / ncursesw.
No tmux source tarball exists on disk (`/home`, `/tmp`, `/opt`, `/usr/src`, `/var/cache` searched) and `byacc` is
missing → "buildable from a vendored tarball" is not an option; the cache is the only offline source of older builds.

## N2 — The PATH trap (why BR_TMUX needs more than a lookup change)

- `bind_repeat.tmux:10` `TMUX_BIN=tmux   # looked up on PATH at call time, like the adapter the alias runs`.
- `brharness.Workspace._env["PATH"] = "/usr/bin:/bin"` (lines 104–114); `_find_tmux()` (65–81) honours only `BRHARNESS_TMUX`.
- `test_fixtures.py:40` already documents the gap: `STUB_TMUX = brharness.TMUX_BIN  # absolute: the workspace PATH is /usr/bin:/bin`.
- Consequence: an extracted 3.7c selected via env would run 3.7c **servers** but the product's `t -V` gate and every
  `run-shell` child would use `/usr/bin/tmux` = 3.8a. Fix: `workspace_path()` prepends the binary's directory unless
  `/usr/bin:/bin` already resolves to it (default host unchanged).

## N3 — Naming contract

P1.M5.T1.S1's PRP assumed the matrix sets `BRHARNESS_TMUX`; this item's contract names `BR_TMUX` /
`BR_TMUX_BINARIES`. Resolution: `BR_TMUX` wins, `BRHARNESS_TMUX` stays honoured (fallback). The release gate's
recursion guard `BIND_REPEAT_RELEASE_INNER=1` is set by the matrix by default (it already is a fresh spaced-path run).

## N4 — What the "native-difference notes" are

`[br4-timing] tmux=<server version> initial=<ms> repeat=<ms> …` lines printed to stdout by `test_control.py`
(3 sites) and `test_timing.py` (2 sites). The oracle (P1.M1.T2.S2 §1, P1.M4.T3.S1 F3): repeat 0 → no window;
(600,600)→600; (0,600)→600; (150,600)→150/150/600; (600,150)→600/600/150 for entry / different member / same key;
MARGIN_S = 0.30 s. Measured on 3.8a only — other versions' numbers are evidence, not bugs.

## N5 — Timing observations to carry (INPUT from P1.M4.T3.S1 / P1.M1.T2.S2)

`PtyClient.wait_table()` returns its own elapsed time biased low (~0.596 s for 600 ms); timings must start before
`send()`. Overshoot +2…+16 ms. Second member key RESETS the timer with the first-key interval. With repeat-time 0 a
CLI poll never sees the group table. → runs must be sequential; the matrix records these lines verbatim per version.

## Unknowns (to be filled by the implementer after the run)

- Suite wall time per binary (P1.M5.T1.S1 notes the inner `Ran N tests in Xs`; test_timing adds minutes).
- Verdicts for 3.8, 3.7c, 3.6b, 3.6a (hypothesis: 3.8 pass; ≤3.7 refused by the gate / dispatcher failures per G21).
- MIN_SUPPORTED verdict: expected "confirmed 3.8, not lowered".

## Matrix run (2026-12-18)

Command: `python3 -B tests/run_matrix.py --pacman-cache /var/cache/pacman/pkg --log-dir plan/001_fdc5bc2c748f/P1M5T2S1/research/logs`
(full stdout = `matrix_report.md`; raw per-version unittest output in `logs/<version>.{stdout,stderr}.log`). Working-tree
mode: each binary ran the suite from a fresh copy of the checkout INCLUDING `.git` and the uncommitted edits, at a path
containing a space, with `BR_TMUX=<binary>`; runs sequential.

- Inventory: 5 cached packages probed OK (`tmux-3.6_a-1`, `tmux-3.6_b-2`, `tmux-3.7_c-1`, `tmux-3.8-1`, `tmux-3.8_a-1`);
  the cached 3.8a package deduped against `/usr/bin/tmux` (system binary kept, first seen wins).
- PATH finding (N-gotcha confirmed mechanically): the per-version self-check lines show the harness resolving
  `TMUX_BIN` to the selected binary and the workspace PATH starting with that binary's directory for every extracted
  binary; for `/usr/bin/tmux` the PATH stays exactly `/usr/bin:/bin`. Without the prepend rule the older-version runs
  would have used 3.8a clients (false evidence).
- Verdicts / wall / unittest summary (263 tests each):
  - tmux 3.8a — `pass`, 179.9 s, `OK` (0 skipped); also `pass` with `--nested` (350.9 s, release clone-suite included).
  - tmux 3.8 — `fail`, 157.8 s, `FAILED (failures=56, errors=7)`. HYPOTHESIS REFUTED: 3.8 (non-a) does NOT pass.
  - tmux 3.7c — `fail`, 159.0 s, `FAILED (failures=88, errors=32)`; "not supported" gate refusal present in its log.
  - tmux 3.6b — `fail`, 131.3 s, `FAILED (failures=88, errors=34)`.
  - tmux 3.6a — `fail`, 133.5 s, `FAILED (failures=88, errors=34)`.
- Normalised `[br4-timing]` diff: every non-pass row printed no timing lines at all (the gate/dispatcher failures
  happen before any measured window), so the structural diff vs the 3.8a reference shows all 26 reference lines as
  "only in 3.8a"; the per-version blocks keep the raw (empty) blocks. 3.8a's own raw lines match N5's windows
  (150→0.16, 600→0.60, same_key→0.16/0.60 per the native rule; jitter +2…+20 ms).
- Harness defect found and fixed during the pre-check (misbehaved on 3.8a, reported per the PRP): the timing lower
  bound `interval <= elapsed` had zero tolerance for the server event loop's ms timer truncation — a 0.5996 s
  measurement for a 600 ms window flaked `test_intervals_initial_0_repeat_600` on 3.8a inside the matrix copy.
  Fix: `TIMER_JITTER_S = 0.01` lower-bound epsilon in `tests/test_control.py` (`assert_window`) and
  `tests/test_timing.py` (`assert_windows`), documented at the constant. No product file touched; upper bounds and
  MARGIN_S unchanged. Second pre-check failure (same category): `test_missing_tmux_binary_is_a_runtime_error_at_import`
  only popped `BRHARNESS_TMUX`, so it was red whenever `BR_TMUX` was set (i.e. under the matrix) — it now clears both
  hooks before asserting the RuntimeError.
- MIN_SUPPORTED verdict: **confirmed 3.8; not lowered; ≤3.7 unsupported per G21** — and 3.8 itself is rejected by
  evidence, so README lists only 3.8a. `bind_repeat.tmux` and `scripts/bind-repeat.sh` stayed byte-identical.
