# Research notes — P1.M1.T1.S2 (Server lifecycle: pinned default-shell, identity, safe teardown)

Host: Python 3.14.10, tmux 3.8a, Linux (/proc available). All probes ran in a private `mktemp -d`
directory with `env -i PATH=/usr/bin:/bin LANG=C TERM=screen SHELL=… HOME=<private>` — never the live
server's socket. Sources read: `SPEC.md`, `architecture/{harness_design.md §Safety invariant 2/4/5,
system_context.md §5–§6}`, `P1M1T1S1/PRP.md` (the contract this item builds on), `external_deps.md`.

## Verified facts (probes on this host)

| # | Check | Result |
| --- | --- | --- |
| 1 | `tmux -S <sock> -f <conf> new-session -d -x 80 -y 24 'sleep 60'` with `set -g default-shell /bin/sh` as the conf's first line | rc 0; socket appears (`srw-------`); `display-message -p '#{pid}'` = server pid; `#{socket_path}` = the absolute `-S` path; `#{session_id}` = `$0`; `#{session_name}` = `0`; `#{pane_width}x#{pane_height}` = `80x24`; `exit-empty` = `on`; `default-shell` = `/bin/sh`; `pane_start_command` = `"sleep 60"` (tmux-quoted); `#{pane_current_command}` = `sleep` (dash `exec`s the single command; `#{pane_pid}` is the `sleep` itself). |
| 2 | Server process identity | `/proc/<pid>/comm` = `tmux: server`; `/proc/<pid>/cmdline` is the **client's argv**: `tmux\0-S\0<sock>\0-f\0<conf>\0new-session\0-d\0-x\080\0-y\024\0<pane_command>\0`; ppid = 1 (reparented to init). **`pgrep -fc '^tmux: serve[r]'` → 0** on this host, so S1's Level 3 "server count unchanged" check is vacuous here (S1's concern; reported, not fixed here). Reliable count: scan `/proc/[0-9]*/cmdline` for the owned socket path as an argv element. |
| 3 | `kill-session -t '$0'` (single session) | `/proc/<pid>` gone within ~20 ms (exit-empty); `#{pane_pid}` gone; **the socket file is LEFT BEHIND**. |
| 4 | `kill -TERM <server pid>` (server had a second session) | gone within ~40 ms; pane pids of **all** sessions gone (panes get HUP); **socket file LEFT BEHIND**. |
| 5 | Stale socket (server exited cleanly, file remains) | `tmux -N -S <sock> …` → `no server running on <path>` (rc≠0). A bound-but-not-listening socket → `error connecting …` (S1). |
| 6 | **`-f <conf>` is ignored when a server is already running on the socket** | `new-session -d … -f <pinned conf>` against a live server just added session `1` to it (same pid); the live server's `default-shell` stayed `/usr/bin/zsh`. A second `new-session` on a live server also just adds a session (double start = 2 sessions). |
| 7 | What `default-shell` resolves to without the pin | tmux uses `SHELL` from the server's environment when it is an executable absolute path, else the **passwd login shell** (`/usr/bin/zsh` here), else `/bin/sh`. Probe: `SHELL=/usr/bin/zsh`, private HOME, no pin → `pane_current_command` = `zsh`; with the pin → `sh`. `SHELL=/nonexistent/shell`, no pin → `default-shell` = `/usr/bin/zsh` (the hazard-1 login shell, with its startup files). |
| 8 | Recorder-style pane `stty raw -echo; cat > pane.bin` | `pane_current_command` = `sh` (the `;` keeps the shell; `cat` is a child), `pane_pid` comm = `sh`. (Relevant to S3: expected name for `assert_pane` is whatever process leads the pane's process group.) |
| 9 | `pane_command='true'` | `new-session` rc 0; server exits at once (exit-empty); stale socket remains; later `-N` calls → `no server running`. |
| 10 | `display-message -p '#{pid}\t#{socket_path}\t#{session_id}\t#{pane_pid}'` | works; real tabs in output; trailing newline. |
| 11 | Man page (local) | `-f file  Specify an alternative configuration file`; `exit-empty [on | off]`; `pane_current_command  Current command if available`; `-x width`/`-y height` on `new-session`. `/etc/tmux.conf` absent on this host. |
| 12 | Version floor | `external_deps.md`: tmux **3.8+** (because of `send-keys -K`). `-f`, `-N`, `-S`, `new-session -x/-y`, `kill-session -t`, all format variables used here predate 3.8 — nothing in S2 moves the floor. |
| 13 | Ad-hoc shell probe hygiene | `pgrep -f 'sleep 7000[12]'` self-matched the probe shell because the *literal* text `sleep 70001` appeared elsewhere in the same command line — the bracket trick only protects the pattern itself. In-process `/proc` scans from the test runner do not have this problem (`python3 -m unittest` argv never contains the socket path). |

## Consequences for the design (encoded in the PRP)

- `start()` must (a) refuse a socket that a **live** server answers on (`-N` probe: never starts a server), (b) unlink a **stale** socket (tmux leaves the file behind on both exit paths), (c) verify `show-options -gv default-shell == /bin/sh` after start — the pin is only applied when the conf is read, i.e. at server start.
- `stop()` must unlink the socket itself after the server is proven gone; otherwise "no socket" cannot hold.
- Teardown: `kill-session -t <recorded session id>` → bounded wait for the recorded pid to vanish (`os.kill(pid, 0)`; identity-checked via `/proc/<pid>/cmdline` or a `#{pid}` answer on the owned socket) → `SIGTERM` that pid only → bounded wait → unlink. No `kill-server`, no `SIGKILL`, no pgrep-based kills.
- Stale/live discrimination text: `no server running on …` vs a successful `#{pid}`.

## References

- tmux(1), client options `-N`, `-S`, `-f`; `new-session`; `kill-session -t`; formats `pid`, `socket_path`, `session_id`, `pane_pid`, `pane_current_command`; option `exit-empty` — https://man7.org/linux/man-pages/man1/tmux.1.html
- `os.kill(pid, 0)` presence check — https://docs.python.org/3/library/os.html#os.kill (raises `ProcessLookupError` when the pid does not exist; `PermissionError` when it exists but is not signalable)
- `time.monotonic` for bounded waits — https://docs.python.org/3/library/time.html#time.monotonic
- `signal.SIGTERM` — https://docs.python.org/3/library/signal.html#signal.SIGTERM
- `unittest.mock.patch(..., wraps=...)` / `call_args_list` — https://docs.python.org/3/library/unittest.mock.html#unittest.mock.patch
- `subprocess.CompletedProcess` fields used (`returncode`, `stdout`, `stderr`) — https://docs.python.org/3/library/subprocess.html#subprocess.CompletedProcess
