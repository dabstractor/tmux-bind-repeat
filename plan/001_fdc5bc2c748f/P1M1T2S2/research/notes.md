# Research notes — P1.M1.T2.S2 (control: expiry, initial vs repeat intervals incl. zero, root shortcut)

Host: Arch Linux, `/usr/bin/tmux` → `tmux 3.8a` (also `display-message -p '#{version}'` → `3.8a` through
`Server.run`), Python 3.14, ruff 0.14.13. Harness: S1–S4 complete; `tests/test_control.py` (S1) has landed with the
contract surface (`ESCAPED_SEPARATOR`, `member_argv`, `dispatcher_argv`, `bind_control_pairs`, `ControlCase`).
Probes (all run with the real `brharness` + S4 `Fixture`, bindings hand-written exactly as S1's argv functions):

- `research/probe_expiry.py` + `probe_expiry.log` — six (initial, repeat) pairs on alpha_beta, three on second_keymap.
- `research/probe_repeat_window.py` + `.log` — same key vs different key pressed inside the window.
- `research/probe_member_reset.py` + `.log` — does a different member reset the timer or leave it running.
- `research/probe_member_reset.log` lines starting with `I=` are the decisive ones; the `[alpha_beta …]` block above
  them is `probe_expiry` re-running on import (its `version()`/scenario calls execute at import) — harmless.

## 1. Measured native behaviour (tmux 3.8a), monotonic clock started BEFORE `send()`

| conf (initial, repeat) | entry key `a` | different member `b` inside the window | same key `a` again inside the window |
| --- | --- | --- | --- |
| (600, 600) | alpha, `A`, root after 0.603–0.610 s | root 0.605–0.616 s after `b` | 0.607 s |
| (0, 600) | alpha, `A`, root after 0.602–0.609 s | 0.601–0.613 s | 0.606 s |
| (600, 0) | **never observed in alpha**, `A` once, root immediately (wait_table 2–6 ms) | bare `b` → pane `b"b"`, trace `A` | bare `a` → pane |
| (0, 0) | same as (600, 0) | same | same |
| (150, 600) | alpha, root after 0.154–0.166 s | **0.151–0.169 s** (initial again) | **0.606 s** (repeat-time) |
| (600, 150) | alpha, root after 0.604–0.610 s | **0.602–0.612 s** (initial again) | **0.151 s** (repeat-time) |

Decisive reset check (wait 0.30 s inside a 600 ms window, then a DIFFERENT key): (600,150) → 0.611 s after `b`
(reset+initial 0.60, untouched 0.30, reset+repeat 0.15); (150,600) with 0.05 s wait → 0.160 (reset+initial 0.15,
untouched 0.10). So the second member key RESETS the timer with the first-key interval.

**Rule (the control's oracle)**: `repeat-time 0` → no window at all (the table is root right after the entry key; the
entry still runs exactly once; even the same key does not repeat). Otherwise the window after a member press is
`repeat-time` when the SAME key is pressed again inside the running window, else `initial-repeat-time`, and
`initial-repeat-time 0` means `repeat-time` for that case too. This is tmux 3.8a; the matrix (P1.M5.T2.S1) records the
numbers per version via the `[br4-timing]` lines the test prints.

## 2. Measurement gotcha

`PtyClient.wait_table()` returns the elapsed time of ITS OWN call. Called after an intermediate observation it is
biased low by that observation (0.596–0.606 s for a 600 ms window when `wait_table("alpha")` ran first): a lower bound
`elapsed >= interval` would fail. Every timing in the test therefore uses `time.monotonic()` started before
`client.send()`; observed overshoot over the interval is +2…+16 ms (poll 10 ms + one tmux CLI round trip ~8 ms).
Margin used: `MARGIN_S = 0.30` → 150 ms windows must land in [0.15, 0.45], 600 ms in [0.60, 0.90]: discriminates
initial vs repeat and window vs no window, far above the observed jitter.

## 3. Root shortcut during an active group (second_keymap, r → R from the fixture conf)

(600,600) and (150,600): prefix `f` → gamma `F`; `g` → `FG`; bare `r` → root, `FGR` (once), pane unchanged; bare
`g` after that → pane `g`, trace unchanged. (600,0): entry → `F`, root immediately; `r` from root → `FR`, pane
unchanged; bare `g` → pane `g`.

## 4. Facts for the PRP

- `Fixture.alpha_beta(repeat_ms=R, initial_ms=I)` (keyword-only) → conf_lines `("set -g prefix C-b", "set -g
  initial-repeat-time I", "set -g repeat-time R")`; `initial_ms=None` means "same as repeat_ms" — always pass both.
- `Server.run("display-message", "-p", "#{version}").stdout.strip()` → `"3.8a"`; `Server.run("-V")` also works.
- Each fresh server per (I, R) is required (the intervals live in the conf); one `Workspace`/`Server` per combo via
  `ControlCase.setUp`, generated test methods `test_intervals_initial_<I>_repeat_<R>`.
- No leaks after any run (`grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline | wc -l` → 0).
- 150 ms window budget: entry `wait_table` ≈ 3–8 ms, `wait_trace` ≈ 8 ms → press the second member right after
  `wait_table(alpha)` (≈130 ms margin); verify the trace afterwards.
