# External dependencies and platform facts — tmux-bind-repeat v1

All runtime dependencies are platform binaries: `tmux` (3.8+), `/bin/sh` (POSIX), coreutils used by the adapter (`sed`/`grep`/`printf`/`dirname`), nothing else. Tests additionally use Python 3 stdlib only (`subprocess`, `pty`, `select`, `tempfile`, `unittest`). No network, no TPM, no theme, no `bc`/`jq`/Python at runtime.

## tmux 3.8a facts (verified from the local man page + probes)

| Feature | Fact | Version evidence |
| --- | --- | --- |
| `send-keys -K` dispatch | `-K` queue insertion/dispatch through the client's key table changed in **3.8** (CHANGES 3.7c→3.8, issue 3476); the redispatched key carries `KEYC_SENT`. Behavior on ≤3.7 is NOT equivalent — never claim dispatcher support below 3.8. | fusion research (CHANGES, truncated fetch) + PTY proof on 3.8a |
| `run-shell -E` / arguments | `-E` added 3.6 ("forward stderr as well as stdout"); `argument ...` expanded as `#{1}`, `#{2}` added 3.7; the shell-command string is parsed by the session `default-shell` (man says /bin/sh) → `#{q:}` quoting is the only injection defense; test with a non-POSIX `default-shell`. | CHANGES |
| Alias value `$NAME` | `$NAME`/`${NAME}` inside an alias value are environment-expanded at parse time → a helper path containing `$` followed by a name char is mangled; reject or document. | cmd-parse (truncated) |
| `command-alias[] name=value` | "aliases are expanded when a command is parsed rather than when it is executed, so binding an alias with bind-key will bind the expanded form." Extra arguments are appended to the alias value. | present (array form) |
| Alias arguments | `run-shell … [shell-command [argument …]]`: "If argument values are given, they are available as ‘#{1}’, ‘#{2}’ and so on." `#{q:N}` is the sh-escaped form (`‘q:’ will escape sh(1) special characters`). | `argument …` form verified on 3.8a; **confirm on the floor version before freezing the alias template** |
| `run-shell -E` | "redirects the command's stderr to stdout instead of ignoring it" (NOT an argv flag). `-b` background (forbidden on the registration path). `-C` = tmux command instead of shell. | verified |
| `send-keys -K` | "keys are sent to target-client, so they are looked up in the client's key table … If no keys are given and the command is bound to a key, then that key is used." | verified by PTY probe |
| `switch-client -T key-table` | "the next key will be looked up using key-table. After that key, the client is returned to its default key table (normally root)." | verified |
| `bind-key [-nr] [-N note] [-T key-table] key [command [argument …]]` | `-r` = may repeat; `--` accepted; `\;` argv de-escapes to a literal `;` for the key | verified |
| Semicolon rules (man "tmux" command-line section) | 1. separators must be shell-escaped; 2. "Individual semicolons or trailing semicolons that should be interpreted as arguments should be escaped twice: once according to the shell conventions and a second time for tmux" (`'foo\;'`); 3. embedded semicolons escaped once. | verified: bare `;` argv executed the following command immediately |
| `initial-repeat-time` | "time in milliseconds for the initial repeat when a key is bound with the -r flag … If initial-repeat-time is zero, repeat-time is used for the first key press." | present |
| `repeat-time` | default 500 ms; "Allow multiple commands to be entered without pressing the prefix key again" | present |
| `refresh-client` | "Refresh the current client if bound to a key, or a single client if one is given with -t" → usable as the entry-feedback command inside the dispatcher | present |
| `show-options -s command-alias` | prints `command-alias[N] "tmux-quoted value"`; `show-options -sv "command-alias[N]"` gives the raw value | verified |
| `list-keys [-1aNr] [-T key-table] [key]` | `-1` first match; without `-T` lists all tables (keymap snapshot) | present |
| `list-clients -F '#{client_key_table}'` | per-client current key table ("client_key_table  Current key table") | verified |
| `display-message -p '#{socket_path}'`, `#{pid}` | server identity for ownership checks | verified |
| Client `-N` | "Do not start the server even if the command would normally do so" | verified (`error connecting …`, no spawn) |
| `run-shell` environment | exports `TMUX=<socket>,<pid>,<n>` to the job | verified on 3.8a — **the entry point depends on it; confirm on the floor version** |
| Format `#{socket_path}` | usable inside the alias value at invocation time | verified |

Capability floor (what "supported" means): client `-N`; `command-alias[]` array with `argument ...` + `#{N}`/`#{q:N}`; `switch-client -T`; `send-keys -K` (no keys → bound key); `bind-key --` and `-r`; `initial-repeat-time`; `refresh-client`; `#{socket_path}`; `TMUX` exported to `run-shell` jobs. tmux `-V` reports `tmux 3.8a` → compare as integer tuple `(3, 8)` with a `MIN_SUPPORTED` constant; never float sort. **Version-introduction of `#{q:}`, client `-N` and `initial-repeat-time` could not be verified from CHANGES (truncated fetch)** → the gate relies on runtime probes (`tmux -N -S "$socket" display-message -p '#{q:socket_path}'` must print shell-quoted, non-empty output; a `q:` round-trip of `'`, `"`, `\`, `$`, spaces) and the hand-written native control is the authority for repeat semantics (record the tmux version next to every result). Alias placeholders are implemented by re-parsing the alias value as a command buffer (`cmd_parse_expand_alias`), and a token ending in `\;` has the backslash stripped → literal `;` (`cmd_parse_from_arguments`).

## TPM (tmux-plugins/tpm, upstream master, fetched 2025-12)

- Tubular (`dabstractor/tubular-tmux`) **replaces** the prefix mechanism (`prefix None`, rebinds the key via `@tubular_prefix_key`) and `@tubular_prefixes` creates leader tables named after styles → a user TABLE must not collide with those names; under Tubular, BR5's "custom root dispatcher entering prefix" is the normal case (PRD §5 says register tables before loading Tubular). Plugin never reads `@tubular_*`.
- `bind-key` parses its command argument as ONE command group (`CMD_PARSE_ONEGROUP`): a failed `switch-client` suppresses `send-keys`/`refresh-client` in the same press (desirable). Read-only clients: `send-keys -K` errors after `switch-client -T` ran, parking that client in the group table until the next key — document as a limitation.
- tmux 3.8 added default prefix bindings (e.g. `C-b T`, `C-b g`) that a declaration silently replaces (native, expected); `list-keys` no longer prints `;;` since 3.7.

- `scripts/source_plugins.sh`: `silently_source_all_tmux_files()` globs `$plugin_path*.tmux` and runs `$tmux_file >/dev/null 2>&1` — plugin entry files are **executed as shell scripts with all output discarded**. `plugin_path` comes from `plugin_path_helper` (default `~/.tmux/plugins/<name>/`, trailing slash).
- README recipe: `set -g @plugin 'dabstractor/tmux-bind-repeat'` **before** `run '~/.tmux/plugins/tpm/tpm'`. TPM install chord (prefix + `I`) only after the plugin is declared.
- Implications for this repo: exactly one root-level `*.tmux` (`bind_repeat.tmux`), executable, `#!/bin/sh`; setup errors duplicated via `tmux display-message`; `@bind-repeat-file` exists precisely because TPM's parse cannot see an alias registered during plugin sourcing.

## Tubular (dabstractor/tubular-tmux) — optional, never required

PRD §5 documents `set -ag @tubular_tables ' resize-repeat:resize'` and `@tubular_resize_color`. Tubular's documented form: `@tubular_tables` is space-separated `table` or `table:style` entries (an unsuffixed table uses its own name as style), the color option suffix is the STYLE name, options must be set before loading Tubular, registration binds no keys, and plain `refresh-client` is the documented trigger (no `@tubular_refresh`/`@tubular_end` needed). The plugin must not read, write or depend on any `@tubular_*` option; the harness verifies BR6 with a synthetic status line rendering `#{client_key_table}` (no theme) and additionally runs one pass with a synthetic `@tubular_*`-styled status to prove non-interference.

## Tooling available for verification on this host

`shellcheck` (run `shellcheck -s sh bind_repeat.tmux scripts/bind-repeat.sh`), `sh -n`, `python3 -B -m unittest discover`. No other tmux binaries are installed; older/newer versions for the matrix must be built offline from a vendored source tarball or the README must state the verified set only (PRD §2: "support for earlier releases must be demonstrated, not inferred").
