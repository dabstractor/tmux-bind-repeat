# Research notes — P1.M4.T1.S1 (tests/test_input.py: two groups, two clients, resize fixture)

All facts below were MEASURED on tmux 3.8a against the REAL product loaded through the README explicit
recipe (`brharness.Server.load_entrypoint("explicit", checkout, declarations=<file>)`) — probe scripts in
this directory: `probe_input.py`, `probe_resize.py`, `probe_prefix_in_window.py`, `probe_vertical.py`
(run from the repository root with `python3 -B`). The product is loadable today: the entry returns
`stdout=''`, `list-keys -T alpha` shows the two `-r` members and `list-keys -1 -T prefix a` shows
`bind-key  -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client`.

## Facts

| # | Fact | Evidence |
| --- | --- | --- |
| F1 | alpha/beta (prefix C-b, repeat-time 600) on the product: `prefix a` → `@trace='A'`, client table `alpha`, pane `b''`; bare `b` → `'AB'`; bare `d` → table `root`, trace unchanged, pane `b'd'`; bare `a` → pane `b'da'`, trace `'AB'`; `prefix d` → `'ABD'`, table `beta`. Identical to the hand-written control (test_control.py). | probe_input.py |
| F2 | Two clients on one session: `client_key_table` is PER CLIENT. With A in `alpha`, B stays `root`; bare `b` on B → pane `b'b'`, trace unchanged (`'A'`), B still `root`, A still `alpha` (21 ms after the press). A's own `b` then → `'AB'`. B's `prefix d` → `'ABD'`, B in `beta`; bare `a` on B (member of alpha, nonmember of beta) → B `root`, pane `'ba'`. After both expiries, B `prefix d` then bare `d` → `'ABDDD'`. | probe_input.py |
| F3 | `PtyClient.send("Left")` types the four letters L, e, f, t. Arrow keys are bytes: for `TERM=xterm-256color` tmux decodes `\x1b[D` `\x1b[C` `\x1b[A` `\x1b[B` as Left/Right/Up/Down and the dispatcher's `send-keys -K` re-dispatches them as the same keys. `,` and `.` are single bytes. `validate_key` in scripts/bind-repeat.sh accepts `Left`, `,`, `.` (only whitespace/control and wildcard/mouse keys are refused); `validate_table` accepts `resize-repeat`, `resizev`. | probe_resize.py, probe_vertical.py, scripts/bind-repeat.sh 45–78 |
| F4 | `resize-pane` moves the DIVIDER in the arrow direction, regardless of which pane is active. Active RIGHT pane of a `split-window -h` (pane `%1`, geometry `left top width height` = `41 0 39 23` with window 80x24 and a status line; recorder `%0` = `0 0 40 23`): `-L n` → `left -= n, width += n` (41→39, 39→41 for n=2); `-R n` → `left += n, width -= n` (39→41, 41→49 for n=8). `%0` mirrors (its width changes by the same n the other way). With the LEFT pane active, `prefix Left` shrinks it (`%0` 30→28, `%1` 49→51). Each press = exactly ONE adjustment of exactly n. | probe_resize.py |
| F5 | Vertical split (`split-window -v`), active BOTTOM pane `%1` (`0 12 80 11`, `%0` = `0 0 80 11`): `-U n` → `top -= n, height += n` (12→10, 11→13 for n=2); `-D n` → `top += n, height -= n` (10→13, 13→10 for n=3). `%0` mirrors its height. | probe_vertical.py |
| F6 | README 'Try it' sequence on the product: `prefix Left`, bare `Right`, bare `.` → `41→39`, `39→41`, `41→49` — three adjustments, not four; the client sits in `resize-repeat`; after the native expiry (`wait_table("root")`) a bare `.` changes nothing and reaches the ACTIVE pane once (the split pane's own recorder file: `b'.'`); the harness recorder `%0` stays empty. Then `prefix ,` (41→… back), bare `Left`, bare `,` → direction and step changes with no further prefix. | probe_resize.py |
| F7 | **The prefix is NOT an entry while a group is active on that client.** In alpha (600 ms window) pressing C-b sets `client_key_table` to `prefix` and nothing reaches the pane, BUT the repeat timer still fires and the table returns to `root` ~600 ms after the last member press (prefix state lost). With repeat-time 2000, C-b inside the window → table `prefix`, then `b` immediately → pane `b'b'`, trace unchanged, table `root`: the key was judged by the repeat rule, not by the prefix table. Rule for tests: every entry starts from `root` (`wait_table("root")` first). P1.M4.T1.S2 owns the detailed characterization. | probe_prefix_in_window.py |
| F8 | `display-message -p` with no `-t` resolves to the active pane of the attached client's session (`41 0 39 24 1` == `-t %1`); with `-t %N` it is explicit. Before a client attaches the window is 80x24 (no status line); after attach the pane height is 23 — take geometry baselines AFTER `attach()`. | probe_resize.py |
| F9 | `split-window -h -P -F '#{pane_id}' '<cmd>'` prints `%1`; the new pane is ACTIVE (`pane_active` 1) and the recorder `%0` keeps running (`cat` is unaffected by SIGWINCH). A split pane command `stty raw -echo; cat >> <ws>/pane1.bin` creates the file at once (same readiness rule as `start_recorder`). A `sleep 600` pane works for layouts where no pane text is observed. | probe_resize.py |
| F10 | The geometry change lands within one CLI poll (~10–30 ms) after the key; reading it inside the same poll as `wait_table` is racy, so tests wait bounded until it moved, then hold a must-not window (the test_control `assertFalse(wait_until(..., 0.3))` idiom), then compare exact tuples. | probe_resize.py (`settled` column) |
| F11 | `@trace` is one GLOBAL user option (`set-option -ag`): two clients share it, so each client's scenario must use distinct markers (A uses `a`/`b` → `A`/`B`, B uses `d` → `D`). | brharness.Keymap.declarations |
| F12 | `command-alias[0]` on a default 3.8a server is tmux's own `split-pane=split-window`: the product's alias is at a recorded slot — never index it (P1.M3.T4.S1 gotcha; not needed by this item). | probe_input.py |

## Decisions

- New file `tests/test_input.py` (the P1.M4.T1 parent task's module). S1 writes the shared `ProductCase`
  base class; S2 and S3 append classes to the same file and reuse it.
- `tests/brharness.py` is FROZEN (md5 `acbb3dbe685c8906cfe919110b13e748`, pinned by P1.M3.T4.S1 running in
  parallel): the resize fixtures are module constants in test_input.py, not `brharness.Fixture` members.
- Only the explicit recipe is used (BR1 "both recipes" belongs to P1.M4.T2.S1).
- No fixed sleeps: bounded `wait_until` for the geometry to move, `assertFalse(wait_until(...))` as the
  must-not window (same idiom as DispatcherSeparatorTests in test_control.py).
- Level 4 mutations are live-server rebinds (`unbind-key`, a doubled `send-keys -K` dispatcher), never file
  edits of the product (S4 may have uncommitted work in the tree).

## References

- tmux(1) `resize-pane` ("-D, -L, -R, -U resize the current pane … adjustment defaults to 1"), `send-keys -K`
  ("If -K is given, keys are sent to target-client, so they are looked up in the client's key table … If no
  keys are given and the command is bound to a key, then that key is used"), `switch-client -T`,
  `display-message -p`, `split-window -P -F`, formats `pane_left pane_top pane_width pane_height pane_active
  pane_id` — https://man.openbsd.org/tmux.1#resize-pane, https://man.openbsd.org/tmux.1#send-keys,
  https://man.openbsd.org/tmux.1#switch-client, https://man.openbsd.org/tmux.1#FORMATS
- architecture/system_context.md §3 (mechanism proof table) and §6 (safety hazards); architecture/harness_design.md
- PRD.md §2 code block (lines 48–63): the 'Try it' declarations and "three adjustments, not four".
