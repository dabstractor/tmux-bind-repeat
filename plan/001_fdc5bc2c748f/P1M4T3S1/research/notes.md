# P1.M4.T3.S1 research notes — generated pair vs hand-written pair (BR4 timing)

tmux 3.8a on this host. Everything below is read from the landed code or measured by the sibling items
(plan/001_fdc5bc2c748f/P1M1T2S2/research/notes.md §1–§2, plan/001_fdc5bc2c748f/P1M4T1S1/research/notes.md R2/R4/R7).

## F1 — one Workspace per rig (harness code, measured by reading)

`Server.recorder_command()` writes `<root>/pane.bin`, `Server.start()` writes `<root>/tmux.conf`, and
`PtyClient.attach()` passes `-f <that conf>` to every client. All three are per WORKSPACE ROOT, not per server.
Two servers in one workspace would interleave their recorder bytes and share one conf, so the control rig and
the product rig each need their own `brharness.Workspace()`. `Workspace.checkout()` refuses an existing
destination — only the product rig needs a checkout; the control rig binds by hand (`bind_control_pairs`).

## F2 — import sibling test modules as MODULES

`from test_control import ControlCase` would bind a `TestCase` subclass into `test_timing`'s namespace and
`unittest discover -s tests` would run those tests a second time under `test_timing`. Use `import test_control`
/ `import test_input` and attribute access. Subclassing `test_input.ProductCase` is fine: only the subclass
lands in this module. No `tests/__init__.py` (repo rule) — `discover -s tests` and `-m unittest test_timing`
from `tests/` both put `tests/` first on `sys.path`.

## F3 — the native window rule and the timing oracle (P1.M1.T2.S2, measured)

| conf (initial, repeat) | entry key | different member inside the window | same key again inside the window |
| --- | --- | --- | --- |
| repeat 0 (any initial) | no window at all: root right after the key, entry runs once | n/a | n/a |
| (600, 600) | 600 | 600 | 600 |
| (0, 600) | 600 (0 -> repeat-time) | 600 | 600 |
| (150, 600) | 150 | 150 | 600 |
| (600, 150) | 600 | 600 | 150 |

`test_control.native_window_ms(initial, repeat, same_key=)` encodes it. `PtyClient.wait_table()` returns ITS OWN
elapsed time, biased low (~0.596 s for 600 ms when another wait ran first) — every timing must start
`time.monotonic()` BEFORE `client.send()` (the `enter_to_root` / `member_to_root` pattern). Observed overshoot is
+2…+16 ms (10 ms poll + ~8 ms CLI round trip); `MARGIN_S = 0.30` discriminates 150 vs 600 and window vs no window.

With repeat-time 0 a CLI poll never sees the group table (switch + reset happen in one key event): never
`wait_table("alpha")` in the no-window branch; prove it behaviourally (bare member reaches the pane).

## F4 — "immediately" = one write, two presses

test_input R7 (measured on the product): `client.send(b"gg")` is two presses, not a paste. So the stale-reset
probe's "prefix d -> immediately bare b" is `press(prefix)` then `client.send(b"db")` in ONE write: d is
dispatched (switch-client -T beta, send-keys -K -> D runs, timer armed), then b is judged in beta.

## F5 — a key missing from the current table is re-judged in ROOT

test_input R2/R4: an unbound key in `prefix` is discarded by root's handling; a nonmember during a group goes to
root and is delivered to the pane. That is why the probe's b reaches the pane (b is alpha's member, not beta's)
and why a `bind-key -T root b …` mutation (Level 4 M2) makes the probe fail with a B marker.

## F6 — the stdout contract for P1.M5.T2.S1 (P1.M1.T2.S2 PRP "CONTRACT")

test_control prints, per pair: `[br4-timing] tmux=<v> initial=<I> repeat=<R> entry=<s> member=<s> same_key=<s>`
or `[br4-timing] tmux=<v> initial=<I> repeat=<R> no-window entry_to_root=<s>` (12 lines per run). This item
keeps the same tail and adds ONE token `rig=control|product` after `repeat=`: 14 lines per run (12 + 2 for the
explicit stale-reset test, which uses `stale-reset=none`). A single grep `\[br4-timing\]` collects both.

## Decisions

- New module `tests/test_timing.py` (harness_design.md's file table has no row for it — report as a human-owned
  doc observation; do not edit). FROZEN for this item: brharness.py, test_control.py, test_input.py,
  test_registration.py (S2/S3 edit it in parallel), all product files.
- `Rig` = one fresh server + recorder + one client + the timing helpers, built from the hand-written pairs or
  from the product; `run_script(rig, initial, repeat)` is THE keystroke script, identical for both rigs, with
  literal expectations; the caller compares the two `Record`s and judges each rig's windows.
- Generated test per `test_control.INTERVAL_CASES` pair (6) + one explicit stale-reset narrative test = 7 tests.
- Hand-off artifact: `research/timing_table.md` — the `[br4-timing]` lines of one green run as a table.
