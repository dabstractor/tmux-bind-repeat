# System context — tmux-bind-repeat v1

Research baseline: repo at `/home/dustin/.config/tmux/plugins/tmux-bind-repeat`, host Arch Linux, `tmux 3.8a` (`/usr/bin/tmux`), Python 3.14 (stdlib `pty` available), `/bin/sh -> bash`, `shellcheck` present, no `expect`/`dash`/`busybox`. The Pi agent itself runs inside the user's live tmux server (`TMUX=/tmp/tmux-1000/default,...`); every probe used a private `-S` socket with `TMUX`/`TMUX_PANE` removed from the environment.

## 1. Current codebase state (greenfield)

| Path | State | Notes |
| --- | --- | --- |
| `PRD.md`, `SPEC.md`, `README.md` | design-stage documents only | README banner "Design stage"; no code, no tests, no LICENSE/CHANGELOG |
| `bind_repeat.tmux`, `scripts/bind-repeat.sh`, `tests/` | **do not exist** | the whole backlog is new work |
| `plan/` | orchestrator workspace (prd snapshot, agents, this architecture dir) | not part of the product |

There is no framework, no build system, no existing test harness and no patterns to preserve. The only "architecture" to follow is the SPEC's proposed file table (`bind_repeat.tmux`, `scripts/bind-repeat.sh`, `tests/`, release docs) and its safety invariant. **Nothing in the backlog may change PRD.md/SPEC.md**; discovered spec gaps are listed in `spec_gaps.md` and go to `context_scope` text only.

## 2. Runtime architecture (target)

```
declarations file (user-owned, trusted tmux config)
  bind-repeat a alpha 'set-option -ag @trace A'
        │  tmux parser expands the server command-alias at PARSE time
        ▼
command-alias[N]  bind-repeat=run-shell -E "sh /abs/scripts/bind-repeat.sh s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"
        │  run-shell expands formats (#{q:N} = sh-quoted alias argument), runs /bin/sh -c synchronously (no -b)
        ▼
scripts/bind-repeat.sh  (config-time adapter; POSIX sh; one process per declaration at load time only)
  1. validate five tagged fields, KEY, TABLE, COMMAND
  2. tmux -N -S "$socket" bind-key -r -T "$TABLE" -- "$KEY" $COMMAND...      (group member, repeatable)
  3. tmux -N -S "$socket" bind-key -T prefix -- "$KEY" switch-client -T "$TABLE" \; send-keys -K \; refresh-client
        ▼
server key tables (native, survive loader removal)
  prefix[KEY]  → switch-client -T TABLE ; send-keys -K ; refresh-client     (non-repeatable dispatcher)
  TABLE[KEY]   → COMMAND  (-r)                                               (what actually runs, every press)

bind_repeat.tmux (TPM entry point; POSIX sh; executed by TPM or by `run-shell`)
  resolve dir from $0 → socket from $TMUX → version/capability gate → claim command-alias slot
  → write alias + @_bind_repeat_* ownership + @bind-repeat-ready → optionally `source-file` @bind-repeat-file
```

Hot path (every keypress after setup) is **100% native tmux**: zero plugin processes, no hooks, no option writes. Verified in the probe below: the only external command ever spawned is the adapter at load time.

## 3. Mechanism proof on tmux 3.8a (real PTY client, private server)

Probe setup: `-f` minimal config (`default-shell /bin/sh`), empty `HOME`, `initial-repeat-time 400`, `repeat-time 400`, members `a`,`b` in `alpha` (`-r`, each appends to `@trace`), `d` in `beta`, root `M-m` appends `R`, dispatchers bound with argv `\;` separators. Observed with `list-clients -F '#{client_key_table}'` and `show-options -gv @trace`:

| Keystrokes | `@trace` | client table after | Interpretation |
| --- | --- | --- | --- |
| `prefix` | `` | `prefix` | native |
| `prefix a` | `A` | `alpha` | **entry executed exactly once**; client now in group |
| bare `b` | `AB` | `alpha` | member repeats natively |
| bare `d` (nonmember) | `AB` | `root` | no cross-group entry; `d` delivered to the pane once |
| bare `a` (unbound) | `AB` | `root` | ordinary input delivered once |
| `prefix d` | `ABD` | `beta` | second group entry |
| wait 0.6 s (> repeat) | `ABD` | `root` | native expiry; no plugin timer |
| bare `a` after expiry | `ABD` | `root` | pane gets `a`; no stale reset |
| `prefix a`, then `M-m` | `ABDAR` | `root` | root shortcut fires once during repeat |

Conclusions: the SPEC's two-binding expansion is feasible on 3.8a with no root interceptors. Key facts that implementers must not re-derive:

- **Semicolons at the tmux CLI boundary.** A bare `;` argv element is a top-level command separator even when passed as its own argument (`tmux bind-key -T prefix -- a switch-client -T alpha ';' send-keys -K ';' refresh-client` bound only the first command and then *executed* `refresh-client`, failing with `no current client`). The adapter must pass the two dispatcher separators as the argv element `\;` (backslash + semicolon); `list-keys` then shows `bind-key -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client`. A literal `;` KEY must be passed to `bind-key` as `\;` too (`list-keys` shows `bind-key -r -T alpha \; …`).
- `bind-key … -- KEY` works on 3.8a (dash-leading keys).
- `send-keys -K` (man 3.8a): "If -K is given, keys are sent to target-client, so they are looked up in the client's key table … If no keys are given and the command is bound to a key, then that key is used." `switch-client -T`: "the next key will be looked up using key-table. After that key, the client is returned to its default key table".
- `initial-repeat-time`: "time in milliseconds for the initial repeat when a key is bound with -r … If zero, repeat-time is used for the first key press." `repeat-time` default 500.
- **Nonmember in a repeat table resets the client to root** and the key is looked up in root (root bindings fire; unbound keys reach the pane exactly once). This is the native "repeat fallback" BR3 relies on — the plugin must add nothing here.
- Pane byte recording: a pane running `cat > file` in canonical mode buffers until newline (bytes were not observable). The harness recorder must run `stty raw -echo` first (or use `od`/`dd`) so single keystrokes are captured immediately.

## 4. Alias → helper argument protocol (proven)

Registered `command-alias[77] "bind-repeat=run-shell -bE \"sh /tmp/…/helper.sh s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""` and invoked through the real parser. The helper received, as **separate argv elements**: `s/tmp/br-probe/alias.sock`, `ka`, `talpha`, `cset-option -ag @trace A`, `x` for `bind-repeat a alpha 'set-option -ag @trace A'`. Observations:

- `#{q:N}` shell-quotes each alias argument; `$HOME`, `"`, `#`, spaces, `\;` inside COMMAND arrive verbatim (no shell `eval` needed).
- **Absent 4th argument and explicitly empty 4th argument are indistinguishable** on 3.8a (`#{q:4}` expands to empty in both cases → sentinel `x` alone). Only a *nonempty* trailing argument is detectable (`xextra`). The README must state exactly this limit; the adapter enforces "exactly three" only for visible nonempty extras.
- Missing COMMAND still reaches the helper as `c` (empty) → the adapter must reject it (BR8).
- `M-Up` style keys pass through unchanged.
- `show-options -s command-alias` prints `command-alias[N] "value"` with values **tmux-quoted** (inner `"` escaped, whole value in `"…"`). Comparisons must use the raw value from `show-options -sv "command-alias[N]"`, not parsed listing text.
- `run-shell` (no `-b`) is synchronous for the command queue; stdout of the helper is shown in view mode and a nonzero exit also shows the exit status — so the adapter must print **nothing** on success, and `run-shell -E` merges stderr into that surface.

## 5. Execution context of the entry point (proven)

- `run-shell` jobs receive `TMUX=/tmp/br-probe/e.sock,603788,0` in their environment and `#{socket_path}` expands in the shell string. → `bind_repeat.tmux` resolves the invoking server from `${TMUX%%,*}` and fails closed when unset; every follow-up call is `tmux -N -S "$socket"`.
- TPM (`scripts/source_plugins.sh`, upstream master) loads plugins with `silently_source_all_tmux_files`: `for tmux_file in $plugin_path*.tmux; do $tmux_file >/dev/null 2>&1; done`. Consequences: (a) the entry point is **executed**, so it needs `#!/bin/sh` and the exec bit; (b) it runs under TPM's bash which itself runs via `run-shell`, so `$TMUX` is inherited; (c) stdout/stderr are discarded → setup failures must also be surfaced with `tmux display-message`; (d) **any root-level `*.tmux` file in the repo would be executed by TPM** — test fixtures must live under `tests/fixtures/` and use a non-`.tmux` suffix or a subdirectory; (e) the non-TPM recipe `run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'` works identically (tmux executes the path through `/bin/sh`).
- `tmux -N -S <nonexistent>` fails with `error connecting … (No such file or directory)` and spawns nothing — the harness transport relies on it.

## 6. Safety hazards discovered (feed the harness design)

1. **Nested attach through user dotfiles.** A probe pane created with default `default-shell=/usr/bin/zsh` and the real `HOME` ran `zsh -c cat`; the user's shell startup auto-attached a nested tmux client to the live `main` server because `TMUX` was unset. The pane became a window into the user's session and stray probe keystrokes reached it. The harness MUST start servers with `-f <generated conf>` that pins `default-shell /bin/sh`, set `HOME`/`XDG_*` to private temp dirs, strip `TMUX`/`TMUX_PANE`, and verify `pane_current_command` before attaching any client.
2. **Never `kill-server`** (also blocked by a shell deny rule here). Teardown is `kill-session` on the owned socket; the server exits when its last session dies (`exit-empty on`), verified by `#{pid}` disappearing.
3. Self-matching `pgrep -f` patterns kill the calling shell; use `br-prob[e]`-style patterns or recorded PIDs.
