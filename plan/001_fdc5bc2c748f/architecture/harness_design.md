# Isolated test harness design — tmux-bind-repeat v1

Derived from SPEC "Standalone implementation checklist" + "Test and release plan" and from the hazards in `system_context.md §6`. One command from the repo root: `python3 -B -m unittest discover -s tests -p 'test_*.py' -v`. Missing tmux or PTY capability is a **failure**, never a skip.

## Layout

| File | Responsibility |
| --- | --- |
| `tests/brharness.py` | shared stdlib module: `Workspace`, `Server` (private socket, fail-closed transport, identity, teardown), `PtyClient`, pane byte recorder, bounded-wait observers, fixture writers, keymap snapshots, product loaders |
| `tests/test_isolation.py` | transport refuses missing/foreign socket before spawning; empty HOME; nonstandard checkout path; teardown verifies identity |
| `tests/test_control.py` | hand-written native pair (no product code): entry/repeat/nonmember, expiry, zero intervals, root shortcut — the control for BR4 |
| `tests/test_adapter.py` | `scripts/bind-repeat.sh` unit tests with a PATH-shim `tmux` that records argv (no real server) |
| `tests/test_registration.py` | entry point: both loading recipes, reload/edit/collision, invalid input, ownership, two servers, concurrency, hot-path trace |
| `tests/test_input.py` | real product through a PTY: BR2/BR3/BR5/BR6 |
| `tests/fixtures/` | synthetic declarations ONLY (alpha/beta tables, `@trace` counters, arbitrary names); generated into the private workspace at run time; never a root-level `*.tmux` |

## Safety invariant (every test)

1. `Workspace`: `tempfile.mkdtemp()`; private `HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_RUNTIME_DIR`; environment whitelist (`PATH=/usr/bin:/bin`, `LANG=C`, `TERM`, `SHELL=/bin/sh`, the private `HOME`); `TMUX`, `TMUX_PANE`, `TMUX_TMPDIR` removed.
2. `Server.start()`: write a minimal conf in the workspace pinning `set -g default-shell /bin/sh` (plus fixture options), then `tmux -S <ws>/s.sock -f <conf> new-session -d -x 80 -y 24 <recorder>` **without** `-N` (only the spawn call), record `#{pid}` and `#{socket_path}`.
3. `Server.run(*args)`: refuses (raises, no subprocess) if the socket path is not the owned one or does not exist / is not a socket; otherwise `tmux -N -S <sock> <args>` as an argv list (never a shell string). `Server.tmux` path is the discovered binary; missing → `RuntimeError` at import, so the suite fails.
4. Before attaching a client, assert `pane_current_command` is the recorder (not `tmux`/`zsh`) — guards against nested attaches through user dotfiles.
5. Teardown: `kill-session` on the owned socket, then bounded wait for `#{pid}` to disappear; if still alive, `SIGTERM` the recorded server pid. Never an untargeted shutdown.
6. Test with the checkout at a nonstandard path containing spaces (copy/symlink the repo into the workspace) and with an empty `HOME`.

## Observers (bounded waits, no fixed short sleeps)

- `trace()` → `show-options -gv @trace` (string of appended markers; counters are user options written by fixture commands).
- `table(client)` → `list-clients -F '#{client_name} #{client_key_table}'`.
- `wait_until(predicate, timeout=5.0, interval=0.01)` → polls the above; `wait_table(name)` for entry/timeout transitions ("wait for actual expiry past the configured interval" = `table == root` after `repeat-time` + margin, observed by polling, not by sleeping a guess).
- Pane bytes: the pane command is `sh -c 'stty raw -echo; exec cat > pane.log'`? → use `exec od -c >> pane.log` hmm; keep it simplest: recorder = `stty raw -echo && cat >> pane.bin`; `pane_bytes()` reads the file (canonical mode buffers until newline, hence `raw`).
- Keymap snapshot: `list-keys` (all tables) + `show-options -s command-alias` + `show-options -g` → byte-compare before/after.
- PTY output: `PtyClient.read_until(pattern, timeout)` for `tmux-bind-repeat:` diagnostics (view mode / display-message).
- Process trace for the hot path: PATH-shim `sh` logging every exec + `strace -f -e trace=execve` when available, over a 20-key burst → zero plugin execs after setup (strace optional: absence of strace must not skip; use `/proc/<server pid>/task/*` sampling fallback or the PATH shim alone).

## Product loaders (the two README recipes, both per test on a fresh server)

- TPM-like: `set -g @plugin 'dabstractor/tmux-bind-repeat'` is irrelevant in isolation; emulate TPM's contract exactly: `run-shell "<checkout>/bind_repeat.tmux"` with stdout discarded, i.e. the entry point is executed by the server's `/bin/sh` with `TMUX` in the environment. Optionally vendor-free: a tiny `tpm_fixture.sh` in the workspace that mimics `silently_source_all_tmux_files` (executes `*.tmux`, discards output).
- Explicit: `run-shell '<checkout>/bind_repeat.tmux'` then `source-file <declarations>` in a separate `Server.run` (new parse).
- Fixture declarations: SPEC "Deterministic acceptance fixture" (alpha `a`,`b`; beta `d`; `@trace` counters; generous repeat interval in the fixture, never in the product). Second, unrelated keymap: different prefix (`C-a`), different chars/tables/commands, a root shortcut for the nonmember marker. Third run with no declarations for the keymap snapshot comparison.

## Timing parameters

Fixture sets `initial-repeat-time`/`repeat-time` explicitly (e.g. 600/600 for "member" steps; `0` variants for BR4); the product never touches them. Waits are relative to the configured interval with a margin and an upper bound (≥ 5 s) to stay CI-stable.

## Known gotchas encoded as tests

- Dispatcher separators must be argv `\;` (a bare `;` argv executes the next command immediately).
- Literal `;` KEY → `\;` at the tmux boundary.
- `show-options -s command-alias` output is tmux-quoted; compare raw `show-options -sv command-alias[N]`.
- Absent vs empty 4th alias argument are indistinguishable → the adapter only rejects a nonempty sentinel.
- `run-shell` without `-b` shows helper stdout/exit status in view mode → adapter prints nothing on success.
- Repo root must contain only `bind_repeat.tmux` as `*.tmux`.
