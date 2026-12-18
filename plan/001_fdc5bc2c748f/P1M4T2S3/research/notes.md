# P1.M4.T2.S3 research notes — ownership/error paths, two servers, concurrency, hot-path trace

Host: Arch Linux, `tmux 3.8a`, Python 3.14, pytest 9.2 present but the suite is **stdlib `unittest`** (`python3 -B -m unittest …` from `tests/`).
Everything below was measured on a private `-S` server (`-f` conf pinning `default-shell /bin/sh`, `exit-empty on`, empty private `HOME`, `TMUX`/`TMUX_PANE` stripped; torn down with `kill-session`, never `kill-server`).

## R1 — `set-option -gu` does NOT remove server options (why the README must publish `-su`)

The entry writes `command-alias[N]`, `@_bind_repeat_alias`, `@_bind_repeat_slot` and `@bind-repeat-ready` as **server** options (`set-option -s`, one command list; `clear_ready` uses `set-option -s -u`). Probe:

```
set-option -s @_bind_repeat_alias v ; set-option -s @_bind_repeat_slot 7 ; set-option -s @bind-repeat-ready 1
set-option -gu @_bind_repeat_alias ; set-option -gu @_bind_repeat_slot ; set-option -gu @bind-repeat-ready
show-options -sv …  -> v / 7 / 1          (all three still present)
set-option -su 'command-alias[7]' ; -su the three names
show-options -s       -> no [7], command-alias[8] "nav=…" intact, no @… lines
show-options -sv 'command-alias[7]' -> '' exit 0   (a removed element reads back empty, rc 0)
set-option -su 'command-alias[7]' again -> rc 0 ; set-option -s -u @bind-repeat-ready again -> rc 0   (idempotent)
```

Slot rule for the tests: **always read `@_bind_repeat_slot`; never hardcode a fresh server's slot** (S1/S2 say the builtins hold 0..5 on 3.8a, so a bare server's slot is 1 — PRP Task 0 confirms). In the two-server test the peer gets a hand-occupied `command-alias[1]`, so its slot MUST be `"2"` while server 1's is `"1"` — that difference proves per-server slot claims.

## R2 — the SPEC removal snippet, exactly as printed (SPEC lines 102–103, README line 82)

```
bind-key -r -T alpha a display-message -p A ; bind-key -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client
unbind-key -q -T alpha a ; unbind-key -q -T prefix a     -> rc 0, rc 0
list-keys -T alpha a   -> rc 1 "table alpha doesn't exist"   (a one-key table vanishes with its last key)
list-keys -T prefix a  -> rc 1 "unknown key: a"
unbind-key -q … again  -> rc 0, rc 0                          (idempotent: -q swallows the unknown key/table)
unbind-key -T alpha a  -> rc 1 "table alpha doesn't exist"    (without -q: the error a user would see)
```

With two members, removing one leaves the table: `list-keys -T alpha` prints only the remaining line. `list-keys` output
is table order, so "table text minus the removed line" is a byte-exact check. The alias, record and readiness are
untouched by the snippet (it names only key tables). Re-declaring afterwards (`source-file` the declarations) rebinds
through the still-registered alias.

## R3 — `run-shell -b` jobs (the concurrency vehicle)

A background job's environment carries `TMUX=<socket>,<pid>,0` and the **server's** `PATH`. The entry is run as a program
(`/bin/sh -c '<entry>'` exec's the shebang), so wrapping it as `run-shell -b "<entry>; echo done >> LOG"` keeps the entry
path in the job's `/proc/<pid>/cmdline` (usable as the process-trace needle) and gives a deterministic completion signal
(LOG gains one line per job). 12 racing entry points were the probe behind the entry's `write_alias` comment.

**Guard interaction (by design):** `load_file` sets `@_bind_repeat_sourcing` (global session option) around
`source-file`; an entry that STARTS while another job is inside that window is refused by the recursion guard (first
server call of every load). With a declarations file the end state after a race is still deterministic (identical bytes,
idempotent `bind-key`), but individual jobs may legitimately be refused — so the race test asserts silence only in the
alias-only phase.

## R4 — the PATH shim (process trace without strace)

The alias value is `bind-repeat=run-shell -E "sh '<HELPER>' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"`. tmux runs
the outer string through the session's `default-shell` (the harness pins `/bin/sh`, absolute — not resolved through PATH),
and that shell resolves the inner `sh` through **PATH**. A shim directory first on the server's PATH therefore logs every
adapter invocation and nothing else:

```sh
#!/bin/sh
printf '%s\n' "$*" >> "<LOG>"
exec /bin/sh "$@"
```

Logged line: `<HELPER> s<socket> k<a> t<alpha> c<set-option -ag @trace A> x`. The entry point (`run-shell '<entry>'` →
absolute `/bin/sh` → shebang), its `tmux`/`sed`/`grep`/`tr` calls, the pane recorder (`stty`, `cat`) and the harness's
own `tmux` clients (argv lists, absolute binary) never resolve `sh` through PATH. The harness exposes the override:
`brharness.Workspace(**overrides)` accepts `PATH` (`OVERRIDABLE`), and `Server(socket, env=…, root=…)` starts the server
with that environment.

## R5 — the burst (SPEC fixture, `initial-repeat-time 600` / `repeat-time 600` pinned by the test conf)

Declarations (SPEC lines 22–24): `bind-repeat a alpha 'set-option -ag @trace A'`, `bind-repeat b alpha '… B'`,
`bind-repeat d beta '… D'`. Default prefix `C-b` (`\x02`). 20 keys, one `send()`:

| keys | meaning |
| --- | --- |
| `C-b a b b z` | entry alpha (A), member ×2 (BB), nonmember → pane (`z`), table back to root |
| `C-b d d d y` | entry beta (D), member ×2 (DD), nonmember (`y`) |
| `C-b a b z` | A, B, `z` |
| `C-b d d y` | D, D, `y` |
| `C-b a` | A |

`@trace` = `ABBDDDABDDA`; pane bytes = `zyzy` (recorder in raw mode: `stty raw -echo; cat >> pane.bin`). The client
returns to `root` by native expiry ~600 ms after the last key (`wait_table("root")`) — no plugin timer.

## R6 — facts the tests rely on (from the code, read-only)

- `bind_repeat.tmux`: `scan_alias` → states none/owned/foreign/changed/ambiguous; `write_alias` = ONE command list
  (`command-alias[N]`, `@_bind_repeat_alias`, `@_bind_repeat_slot`, `@bind-repeat-ready 1`) + `confirm_alias`;
  `ensure_ready` on an unchanged owned reload; `rollback_fail` uses `set-option -s -u "command-alias[N]"`; the CHANGED
  message already tells users to "remove the entry and both '@_bind_repeat_*' options".
- `tests/test_registration.py`: `ProductCase` 1193–1296 (see PRP), `ColdStartTests` 1436–1577 (S1, landed:
  `bind_repeat_aliases(server)` 1429, `second_server()` 1447, `assert_one_alias` 1473), `InvalidInputTests` (S2, in
  progress — appended as the last block; it defines `state`, `bindings`, `VALID_DECLARATION`, `OK_MEMBER`,
  `OK_DISPATCHER`, `REFUSED`: **do not reuse these names**). Module constants reused: `READY` (144), `FILE_OPTION`
  (113), `HELPER` (123), `alias_value()` (138), `bind_repeat_aliases()` (1429).
- `brharness`: `Workspace(**overrides)`/`.env`/`.path()`/`.checkout()`, `Server(socket, env=, root=)`,
  `start([], "sleep 60")`, `start_recorder(conf_lines)`, `run(*args, check=True)`, `snapshot(*sections)` with
  `keys|options|aliases`, `trace()`, `pane_bytes()`, `clear_pane_bytes()`, `PtyClient(server).attach()/.send()/
  .wait_table()`, `wait_until(pred, timeout)`, `REPEAT_MS = 600`, `HarnessError`.
