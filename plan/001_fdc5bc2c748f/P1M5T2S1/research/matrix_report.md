# tmux-bind-repeat release matrix

- date: 2026-12-18T02:39:20
- uname -srm: Linux 7.3.9-arch1-1 x86_64
- os: Arch Linux
- python: 3.14.10
- source mode: working-tree copy (uncommitted edits included)
- recursion guard: BIND_REPEAT_RELEASE_INNER=1 set (default: the release clone-suite recursion is short-circuited)
- command: `/usr/bin/python3 -B -m unittest discover -s tests -p 'test_*.py' -v`
- BR_TMUX_BINARIES: (unset; PATH tmux)
- pacman cache: /var/cache/pacman/pkg
- log dir: plan/001_fdc5bc2c748f/P1M5T2S1/research/logs

| tmux | binary | OS | verdict | tests | failures | errors | skipped | wall s | summary |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tmux 3.8a | /usr/bin/tmux | Linux 7.3.9-arch1-1 x86_64 | pass | 263 | - | - | - | 179.9 | OK |
| tmux 3.6a | /tmp/bind repeat matrix g_7i4yor/pkg tqyd8ais/usr/bin/tmux | Linux 7.3.9-arch1-1 x86_64 | fail | 263 | 88 | 34 | - | 133.5 | FAILED (failures=88, errors=34) |
| tmux 3.6b | /tmp/bind repeat matrix g_7i4yor/pkg v3c1koqv/usr/bin/tmux | Linux 7.3.9-arch1-1 x86_64 | fail | 263 | 88 | 34 | - | 131.3 | FAILED (failures=88, errors=34) |
| tmux 3.7c | /tmp/bind repeat matrix g_7i4yor/pkg n88q82fo/usr/bin/tmux | Linux 7.3.9-arch1-1 x86_64 | fail | 263 | 88 | 32 | - | 159.0 | FAILED (failures=88, errors=32) |
| tmux 3.8 | /tmp/bind repeat matrix g_7i4yor/pkg tx7jaqvt/usr/bin/tmux | Linux 7.3.9-arch1-1 x86_64 | fail | 263 | 56 | 7 | - | 157.8 | FAILED (failures=56, errors=7) |

Every row ran with BIND_REPEAT_RELEASE_INNER=1 (footnote: the matrix itself already is a fresh-copy run at a path with spaces; use --nested for the strictest run).

## Timing notes

### tmux 3.8a

- self-check: harness `TMUX_BIN=/usr/bin/tmux`; workspace `PATH=/usr/bin:/bin`
- red/skipped modules: none
- raw `[br4-timing]` lines (26):

```
[br4-timing] tmux=3.8a initial=0 repeat=0 no-window entry_to_root=0.001
[br4-timing] tmux=3.8a initial=0 repeat=600 entry=0.616 member=0.611 same_key=0.608
[br4-timing] tmux=3.8a initial=150 repeat=600 entry=0.159 member=0.166 same_key=0.615
[br4-timing] tmux=3.8a initial=600 repeat=0 no-window entry_to_root=0.003
[br4-timing] tmux=3.8a initial=600 repeat=150 entry=0.608 member=0.604 same_key=0.162
[br4-timing] tmux=3.8a initial=600 repeat=600 entry=0.600 member=0.607 same_key=0.602
[br4-timing] tmux=3.8a initial=0 repeat=0 root_shortcut=once
[br4-timing] tmux=3.8a initial=0 repeat=600 root_shortcut=once
[br4-timing] tmux=3.8a initial=150 repeat=600 root_shortcut=once
[br4-timing] tmux=3.8a initial=600 repeat=0 root_shortcut=once
[br4-timing] tmux=3.8a initial=600 repeat=150 root_shortcut=once
[br4-timing] tmux=3.8a initial=600 repeat=600 root_shortcut=once
[br4-timing] tmux=3.8a initial=0 repeat=0 rig=control no-window entry_to_root=0.020
[br4-timing] tmux=3.8a initial=0 repeat=0 rig=product no-window entry_to_root=0.018
[br4-timing] tmux=3.8a initial=0 repeat=600 rig=control entry=0.610 member=0.612 same_key=0.620
[br4-timing] tmux=3.8a initial=0 repeat=600 rig=product entry=0.613 member=0.608 same_key=0.609
[br4-timing] tmux=3.8a initial=150 repeat=600 rig=control entry=0.171 member=0.169 same_key=0.619
[br4-timing] tmux=3.8a initial=150 repeat=600 rig=product entry=0.158 member=0.159 same_key=0.605
[br4-timing] tmux=3.8a initial=600 repeat=0 rig=control no-window entry_to_root=0.005
[br4-timing] tmux=3.8a initial=600 repeat=0 rig=product no-window entry_to_root=0.022
[br4-timing] tmux=3.8a initial=600 repeat=150 rig=control entry=0.613 member=0.618 same_key=0.160
[br4-timing] tmux=3.8a initial=600 repeat=150 rig=product entry=0.616 member=0.616 same_key=0.159
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=control entry=0.605 member=0.613 same_key=0.619
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=product entry=0.617 member=0.608 same_key=0.619
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=control stale-reset=none
[br4-timing] tmux=3.8a initial=600 repeat=600 rig=product stale-reset=none
```

### tmux 3.6a

- self-check: harness `TMUX_BIN=/tmp/bind repeat matrix g_7i4yor/pkg tqyd8ais/usr/bin/tmux`; workspace `PATH=/tmp/bind repeat matrix g_7i4yor/pkg tqyd8ais/usr/bin:/usr/bin:/bin`
- red/skipped in dispatcher: FAIL 3
- red/skipped in fixtures: ERROR 6, FAIL 3
- red/skipped in input: ERROR 11
- red/skipped in isolation: FAIL 3
- red/skipped in member: FAIL 1
- red/skipped in packaging: FAIL 7
- red/skipped in registration: ERROR 1, FAIL 16
- red/skipped in reload: FAIL 5
- raw `[br4-timing]` lines (12):

```
[br4-timing] tmux=3.6a initial=0 repeat=0 no-window entry_to_root=0.002
[br4-timing] tmux=3.6a initial=0 repeat=600 entry=0.613 member=0.602 same_key=0.615
[br4-timing] tmux=3.6a initial=150 repeat=600 entry=0.167 member=0.160 same_key=0.615
[br4-timing] tmux=3.6a initial=600 repeat=0 no-window entry_to_root=0.004
[br4-timing] tmux=3.6a initial=600 repeat=150 entry=0.610 member=0.606 same_key=0.157
[br4-timing] tmux=3.6a initial=600 repeat=600 entry=0.612 member=0.608 same_key=0.610
[br4-timing] tmux=3.6a initial=0 repeat=0 root_shortcut=once
[br4-timing] tmux=3.6a initial=0 repeat=600 root_shortcut=once
[br4-timing] tmux=3.6a initial=150 repeat=600 root_shortcut=once
[br4-timing] tmux=3.6a initial=600 repeat=0 root_shortcut=once
[br4-timing] tmux=3.6a initial=600 repeat=150 root_shortcut=once
[br4-timing] tmux=3.6a initial=600 repeat=600 root_shortcut=once
```

### tmux 3.6b

- self-check: harness `TMUX_BIN=/tmp/bind repeat matrix g_7i4yor/pkg v3c1koqv/usr/bin/tmux`; workspace `PATH=/tmp/bind repeat matrix g_7i4yor/pkg v3c1koqv/usr/bin:/usr/bin:/bin`
- red/skipped in dispatcher: FAIL 3
- red/skipped in fixtures: ERROR 6, FAIL 3
- red/skipped in input: ERROR 11
- red/skipped in isolation: FAIL 3
- red/skipped in member: FAIL 1
- red/skipped in packaging: FAIL 7
- red/skipped in registration: ERROR 1, FAIL 16
- red/skipped in reload: FAIL 5
- raw `[br4-timing]` lines (12):

```
[br4-timing] tmux=3.6b initial=0 repeat=0 no-window entry_to_root=0.006
[br4-timing] tmux=3.6b initial=0 repeat=600 entry=0.602 member=0.602 same_key=0.612
[br4-timing] tmux=3.6b initial=150 repeat=600 entry=0.151 member=0.163 same_key=0.610
[br4-timing] tmux=3.6b initial=600 repeat=0 no-window entry_to_root=0.002
[br4-timing] tmux=3.6b initial=600 repeat=150 entry=0.608 member=0.602 same_key=0.154
[br4-timing] tmux=3.6b initial=600 repeat=600 entry=0.605 member=0.602 same_key=0.606
[br4-timing] tmux=3.6b initial=0 repeat=0 root_shortcut=once
[br4-timing] tmux=3.6b initial=0 repeat=600 root_shortcut=once
[br4-timing] tmux=3.6b initial=150 repeat=600 root_shortcut=once
[br4-timing] tmux=3.6b initial=600 repeat=0 root_shortcut=once
[br4-timing] tmux=3.6b initial=600 repeat=150 root_shortcut=once
[br4-timing] tmux=3.6b initial=600 repeat=600 root_shortcut=once
```

### tmux 3.7c

- self-check: harness `TMUX_BIN=/tmp/bind repeat matrix g_7i4yor/pkg n88q82fo/usr/bin/tmux`; workspace `PATH=/tmp/bind repeat matrix g_7i4yor/pkg n88q82fo/usr/bin:/usr/bin:/bin`
- red/skipped in dispatcher: FAIL 4
- red/skipped in fixtures: ERROR 5, FAIL 3
- red/skipped in input: ERROR 11
- red/skipped in isolation: FAIL 3
- red/skipped in member: FAIL 1
- red/skipped in packaging: FAIL 5
- red/skipped in registration: ERROR 1, FAIL 16
- red/skipped in reload: FAIL 5
- raw `[br4-timing]` lines (12):

```
[br4-timing] tmux=3.7c initial=0 repeat=0 no-window entry_to_root=0.002
[br4-timing] tmux=3.7c initial=0 repeat=600 entry=0.602 member=0.615 same_key=0.611
[br4-timing] tmux=3.7c initial=150 repeat=600 entry=0.159 member=0.154 same_key=0.614
[br4-timing] tmux=3.7c initial=600 repeat=0 no-window entry_to_root=0.006
[br4-timing] tmux=3.7c initial=600 repeat=150 entry=0.601 member=0.611 same_key=0.156
[br4-timing] tmux=3.7c initial=600 repeat=600 entry=0.607 member=0.605 same_key=0.603
[br4-timing] tmux=3.7c initial=0 repeat=0 root_shortcut=once
[br4-timing] tmux=3.7c initial=0 repeat=600 root_shortcut=once
[br4-timing] tmux=3.7c initial=150 repeat=600 root_shortcut=once
[br4-timing] tmux=3.7c initial=600 repeat=0 root_shortcut=once
[br4-timing] tmux=3.7c initial=600 repeat=150 root_shortcut=once
[br4-timing] tmux=3.7c initial=600 repeat=600 root_shortcut=once
```

### tmux 3.8

- self-check: harness `TMUX_BIN=/tmp/bind repeat matrix g_7i4yor/pkg tx7jaqvt/usr/bin/tmux`; workspace `PATH=/tmp/bind repeat matrix g_7i4yor/pkg tx7jaqvt/usr/bin:/usr/bin:/bin`
- red/skipped in fixtures: ERROR 5, FAIL 3
- red/skipped in isolation: FAIL 3
- red/skipped in registration: ERROR 1, FAIL 16
- raw `[br4-timing]` lines (26):

```
[br4-timing] tmux=3.8 initial=0 repeat=0 no-window entry_to_root=0.001
[br4-timing] tmux=3.8 initial=0 repeat=600 entry=0.602 member=0.608 same_key=0.605
[br4-timing] tmux=3.8 initial=150 repeat=600 entry=0.153 member=0.157 same_key=0.615
[br4-timing] tmux=3.8 initial=600 repeat=0 no-window entry_to_root=0.004
[br4-timing] tmux=3.8 initial=600 repeat=150 entry=0.614 member=0.613 same_key=0.151
[br4-timing] tmux=3.8 initial=600 repeat=600 entry=0.606 member=0.607 same_key=0.602
[br4-timing] tmux=3.8 initial=0 repeat=0 root_shortcut=once
[br4-timing] tmux=3.8 initial=0 repeat=600 root_shortcut=once
[br4-timing] tmux=3.8 initial=150 repeat=600 root_shortcut=once
[br4-timing] tmux=3.8 initial=600 repeat=0 root_shortcut=once
[br4-timing] tmux=3.8 initial=600 repeat=150 root_shortcut=once
[br4-timing] tmux=3.8 initial=600 repeat=600 root_shortcut=once
[br4-timing] tmux=3.8 initial=0 repeat=0 rig=control no-window entry_to_root=0.014
[br4-timing] tmux=3.8 initial=0 repeat=0 rig=product no-window entry_to_root=0.013
[br4-timing] tmux=3.8 initial=0 repeat=600 rig=control entry=0.624 member=0.611 same_key=0.605
[br4-timing] tmux=3.8 initial=0 repeat=600 rig=product entry=0.613 member=0.616 same_key=0.614
[br4-timing] tmux=3.8 initial=150 repeat=600 rig=control entry=0.168 member=0.169 same_key=0.621
[br4-timing] tmux=3.8 initial=150 repeat=600 rig=product entry=0.173 member=0.164 same_key=0.608
[br4-timing] tmux=3.8 initial=600 repeat=0 rig=control no-window entry_to_root=0.018
[br4-timing] tmux=3.8 initial=600 repeat=0 rig=product no-window entry_to_root=0.018
[br4-timing] tmux=3.8 initial=600 repeat=150 rig=control entry=0.618 member=0.609 same_key=0.173
[br4-timing] tmux=3.8 initial=600 repeat=150 rig=product entry=0.604 member=0.605 same_key=0.158
[br4-timing] tmux=3.8 initial=600 repeat=600 rig=control entry=0.621 member=0.623 same_key=0.616
[br4-timing] tmux=3.8 initial=600 repeat=600 rig=product entry=0.609 member=0.615 same_key=0.619
[br4-timing] tmux=3.8 initial=600 repeat=600 rig=control stale-reset=none
[br4-timing] tmux=3.8 initial=600 repeat=600 rig=product stale-reset=none
```

## Native differences vs reference (normalised lines)

The diff is over normalised lines — the `tmux=` token and every measured float are replaced, since the `%.3f` values are jitter; the per-version blocks above keep the raw lines.

- tmux 3.6a vs 3.8a differs:
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=0 rig=control no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=0 rig=product no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=150 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=150 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=0 rig=control no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=0 rig=product no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=150 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=150 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=control stale-reset=none`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=product stale-reset=none`
- tmux 3.6b vs 3.8a differs:
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=0 rig=control no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=0 rig=product no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=150 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=150 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=0 rig=control no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=0 rig=product no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=150 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=150 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=control stale-reset=none`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=product stale-reset=none`
- tmux 3.7c vs 3.8a differs:
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=0 rig=control no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=0 rig=product no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=0 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=150 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=150 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=0 rig=control no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=0 rig=product no-window entry_to_root=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=150 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=150 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=control entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=control stale-reset=none`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=product entry=F member=F same_key=F`
  - only in 3.8a: `[br4-timing] tmux=X initial=600 repeat=600 rig=product stale-reset=none`
- tmux 3.8 vs 3.8a: identical (26 normalised lines).
