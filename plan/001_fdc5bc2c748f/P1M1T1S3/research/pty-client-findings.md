# Research notes — P1.M1.T1.S3 (PTY client, raw pane recorder, bounded-wait observers)

Host: Python 3.14.10, tmux 3.8a (`/usr/bin/tmux`), Arch Linux, `/proc` available, ncurses terminfo for
`xterm-256color` present. Probe: `research/pty_probe.py` (run from `/tmp` with `python3 -B`; it uses the
landed S1 `Workspace`/`Server.run`, a pinned `default-shell /bin/sh` conf, and tears down with
`kill-session -t` + bounded wait + unlink — never `kill-server`). Sources read: `SPEC.md`,
`architecture/{system_context.md §3/§5/§6, harness_design.md}`, `P1M1T1S1/PRP.md`, `P1M1T1S2/PRP.md`
(the contract this item builds on), `tests/brharness.py` (landed S1 code), S2 research notes.

## Verified facts (probe output, 2025-12-17)

| # | Check | Result |
| --- | --- | --- |
| 1 | `list-clients -F '#{client_name} #{client_key_table}'` with no clients | rc 0, empty stdout, empty stderr → `tables()` returns `{}` (no special case needed). |
| 2 | `show-options -gv @trace` while unset | **rc 1**, stdout empty, stderr `invalid option: @trace` → `trace()` must call `run(..., check=False)` and return `''` on rc≠0. After `set-option -ag @trace X` → `X`. |
| 3 | Client via `pty.fork()` + child-side `ioctl(0, TIOCSWINSZ, 24x80)` + `os.execve(TMUX_BIN, ['tmux','-N','-S',sock,'-f',conf,'-u','attach-session','-t','$0'], env)` with `TERM=xterm-256color` | listed in `list-clients` **14 ms** after fork; `#{client_name}` = `/dev/pts/146` = `os.ptsname(master)`; `#{client_key_table}` = `root`; `#{client_width}x#{client_height}` = `80x24`; `#{client_termname}` = `xterm-256color`; `#{client_utf8}` = `1` (because of `-u`, even with `LANG=C`). |
| 4 | `-N` together with `attach-session` against a running server | works normally (client attached). Against a dead server: client exits with **status 256 (exit code 1)** and prints `no server running on <sock>\r\n` to the pty; **no server is started** (display-message still fails, pid dead). Without `-N` an attach can start a server from the conf — so `-N` is mandatory in the attach argv (same rule as `run()`). |
| 5 | `termios.tcgetattr(master)` after attach | `ICANON` clear, `ECHO` clear — the pty has one shared termios (a `tcsetattr` on the slave propagates to the master), so the master can be polled for "client switched its tty to raw mode". |
| 6 | Bytes drawn on attach | 836 bytes total (alternate screen init + one 80x24 frame). `display-message 'PROBE-PATTERN-42'` text appears **contiguous** in the pty output (`read_until(b'PROBE-PATTERN-42')` matched immediately). |
| 7 | Root-bound key `bind-key -T root x set-option -ag @trace X`, then `x` written to the master | `@trace == X` after **2 ms**; client table stays `root`; nothing reaches the pane. |
| 8 | Recorder pane `stty raw -echo; cat >> /tmp/…/pane.bin` | `#{pane_current_command}` = `sh` from the very start (the `sh -c` wrapper leads the pane); the recorder **file exists (empty) immediately** after `new-session` because the shell opens it for `>>` AFTER `stty` finished → "file exists" is the correct readiness signal (asserting the leader `sh` alone is NOT enough). Unbound `y` → file == `b'y'` after **10 ms**; `\x1b[Z` (S-Tab) and `\x7f` (Bspace) arrive as raw bytes too. |
| 9 | `switch-client -t /dev/pts/N -T alpha` | rc 1 `table alpha doesn't exist` when `alpha` has no bindings — a key table exists only once it has a key. Use `prefix` (always exists) or bind a key in the table first. `C-b` (`\x02`) → table `prefix` within 2 ms; an unbound key while in a table returns the client to `root` within 2 ms without touching `@trace`. |
| 10 | `detach-client -t /dev/pts/N` | rc 0; the client process is reaped with **status 0** after 10 ms; `#{session_attached}` = `0` right away; the next `read()` on the master raises `OSError EIO` (errno 5) once drained. |
| 11 | `os.close(master)` without detaching | client gone in 10 ms with exit **status 256 (exit code 1)** (SIGHUP handled by tmux), `tables()` = `{}`, server alive → the hang-up path works. |
| 12 | `kill-session -t '$0'` while a client is attached | client exits with **status 0** after ~110 ms, output ends with `[exited]\r\n`; master read → EIO; server exits (exit-empty); socket file left behind (S2's `stop()` unlinks it). |
| 13 | Second client on the same session | gets its own tty (`/dev/pts/147`) and its own `client_name`; both listed. |
| 14 | `pty.fork()` child and the master fd | the master fd is **closed in the child** by `forkpty` (an `os.close(master)` in the child fails with EBADF → verified by a child exiting 127 in the buffer-size probe). Never touch the master after `pid == 0`. |
| 15 | Process identity | client: `/proc/<pid>/comm` = `tmux: client`, cmdline `/usr/bin/tmux -N -S <sock> -f <conf> -u attach-session -t $0`; server: comm `tmux: server`. **S2's `server_pids(socket)` heuristic (socket path in argv + basename `tmux`) also matches an attached client process** — use `/proc/<pid>/comm == 'tmux: server'` to discriminate; S3 tests must not assert `server_pids(sock) == [srv.pid]` while a client is attached. |
| 16 | **`LANG=C` (the Workspace env) makes tmux rewrite TAB characters in `display-message -p` output to `_`** | `LANG=C` → `'823262_$0_823263_sh'`; `LANG=C.UTF-8` → `'822379\t$0\t…'`. Format strings in this item use `|` or spaces, never tabs. (S2's `IDENTITY_FORMAT` uses real tabs — see PRP gotcha.) |
| 17 | `TMUX` set in the client env | on 3.8a the client still attached (no refusal observed with this argv) — the harness never sets `TMUX` anyway (S1 strips it); no nested-attach test. |
| 18 | pty buffer | the harness never relies on a reader thread: the attach frame is 836 B, a status-line redraw ~100–300 B, Linux pty buffer ≥ 64 KB; `_drain()` is called before every `send()`, in every `wait_table`/`read_until`/`attach` poll iteration. |

## Consequences for the design (encoded in the PRP)

- `attach()` argv = `[tmux, '-N', '-S', socket, '-f', conf, '-u', 'attach-session', '-t', session_id]`; the child
  sets the winsize on fd 0 before `execve` and is wrapped in `try/except BaseException: os._exit(127)`.
  Readiness = listed in `list-clients` (by `os.ptsname(master)`) AND master termios has `ICANON|ECHO` clear;
  then `#{client_width}x#{client_height}` must be `80x24` (parent-side `TIOCSWINSZ` retry, else `HarnessError`).
  A child that exits before being listed is reaped and its pty output is quoted in the `HarnessError`.
- `detach()` = `detach-client -t <client_name>` (no prefix knowledge), bounded wait for the child, hang-up
  (`close(master)`) as the only escalation; `close()` additionally allows `SIGTERM` on our own forked child.
- `trace()` uses `check=False`; `tables()` parses space-separated `client_name key_table`.
- `start_recorder()` = `start(conf_lines, recorder_command())` + `assert_pane('sh')` + wait for the file to exist.
- No fixed sleeps anywhere: every wait is a `time.monotonic()` deadline loop with `POLL_INTERVAL`.

## References

- tmux(1): client flags `-N` ("Do not start the server even if the command would normally do so"), `-S`, `-f`, `-u`; `attach-session -t`; `detach-client -t target-client`; `switch-client -T key-table`; `display-message`; `list-clients`; formats `client_name`, `client_key_table`, `client_width/height`, `client_termname`, `client_utf8`, `session_attached` — https://man7.org/linux/man-pages/man1/tmux.1.html
- `pty.fork()` ("Connect the slave to stdin/stdout/stderr of the child; the child's return value is 0; the master fd is closed in the child") — https://docs.python.org/3/library/pty.html#pty.fork
- `os.ptsname(fd)` — https://docs.python.org/3/library/os.html#os.ptsname
- `os.execve` — https://docs.python.org/3/library/os.html#os.execve
- `os.waitpid` / `os.WNOHANG`, `ChildProcessError` — https://docs.python.org/3/library/os.html#os.waitpid
- `select.select` — https://docs.python.org/3/library/select.html#select.select
- `fcntl.ioctl` with `termios.TIOCSWINSZ` and `struct.pack('HHHH', rows, cols, 0, 0)` — https://docs.python.org/3/library/termios.html and https://docs.python.org/3/library/fcntl.html#fcntl.ioctl
- `termios.tcgetattr` (`lflag` is index 3) — https://docs.python.org/3/library/termios.html#termios.tcgetattr
- `shlex.quote` for the recorder path — https://docs.python.org/3/library/shlex.html#shlex.quote
