# BR4 timing table — P1.M4.T3.S1 (hand-off to P1.M5.T2.S1)

The 14 `[br4-timing]` lines of ONE green run of `tests/test_timing.py`
(`PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_timing -v`, three consecutive green runs on tmux **3.8a**;
the run below is the first of the three). Format per `tests/test_control.py`'s stdout contract plus the `rig=`
token; windows are seconds, each inside `[native_window_ms(...)/1000, +0.30]` (`MARGIN_S`), measured from just
before the key is sent until the client is back in root.

## Table — pair x rig x measure

| initial | repeat | rig     | entry (s) | member (s) | same_key (s) | no-window entry_to_root (s) |
|--------:|-------:|---------|----------:|-----------:|-------------:|----------------------------:|
|       0 |      0 | control | —         | —          | —            | 0.019                       |
|       0 |      0 | product | —         | —          | —            | 0.019                       |
|       0 |    600 | control | 0.610     | 0.606      | 0.617        | —                           |
|       0 |    600 | product | 0.614     | 0.620      | 0.611        | —                           |
|     150 |    600 | control | 0.168     | 0.158      | 0.612        | —                           |
|     150 |    600 | product | 0.173     | 0.166      | 0.617        | —                           |
|     600 |      0 | control | —         | —          | —            | 0.018                       |
|     600 |      0 | product | —         | —          | —            | 0.006                       |
|     600 |    150 | control | 0.611     | 0.617      | 0.168        | —                           |
|     600 |    150 | product | 0.611     | 0.608      | 0.166        | —                           |
|     600 |    600 | control | 0.614     | 0.612      | 0.617        | —                           |
|     600 |    600 | product | 0.625     | 0.609      | 0.605        | —                           |

Stale-reset probe (600/600, run inside every pair's script and spelled out once more in
`StaleResetTests`): `stale-reset=none` on both rigs — b reaches the pane while beta is active, the expired
alpha is never restored.

| initial | repeat | rig     | stale-reset |
|--------:|-------:|---------|-------------|
|     600 |    600 | control | none        |
|     600 |    600 | product | none        |

## Verbatim `[br4-timing]` lines of the source run

```
[br4-timing] tmux=3.8a initial=0 repeat=0 rig=control no-window entry_to_root=0.019
[br4-timing] tmux=3.8a initial=0 repeat=0 rig=product no-window entry_to_root=0.019
[br4-timing] tmux=3.8a initial=0 repeat=600 rig=control entry=0.610 member=0.606 same_key=0.617
[br4-timing] tmux=3.8a initial=0 repeat=600 rig=product entry=0.614 member=0.620 same_key=0.611
[br4-timing] tmux=3.8a initial=150 repeat=600 rig=control entry=0.168 member=0.158 same_key=0.612
[br4-timing] tmux=3.8a initial=150 repeat=600 rig=product entry=0.173 member=0.166 same_key=0.617
[br4-timing] tmux=3.8a initial=600 repeat=0 rig=control no-window entry_to_root=0.018
[br4-timing] tmux=3.8a initial=600 repeat=0 rig=product no-window entry_to_root=0.006
[br4-timing] tmux=3.8a initial=600 repeat=150 rig=control entry=0.611 member=0.617 same_key=0.168
[br4-timing] tmux=3.8a initial=600 repeat=150 rig=product entry=0.611 member=0.608 same_key=0.166
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=control entry=0.614 member=0.612 same_key=0.617
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=product entry=0.625 member=0.609 same_key=0.605
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=control stale-reset=none
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=product stale-reset=none
```

## Reading notes for P1.M5.T2.S1

- `entry` = first member key after the prefix (window = `initial-repeat-time`, 0 → `repeat-time`);
  `member` = a DIFFERENT member re-arming (window = `initial-repeat-time`, 0 → `repeat-time`);
  `same_key` = the same key again (window = `repeat-time`). Zero pairs: `entry_to_root` is printed, never
  judged (no window exists; proven behaviourally, not by a timing bound).
- Collect one such table per tmux version/OS; grep contract: `grep '\[br4-timing\]'`.
