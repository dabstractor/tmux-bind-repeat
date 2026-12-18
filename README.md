# tmux-bind-repeat

Press **prefix → Left → Right → Right** to resize three times. Now press `]` without the prefix: it should do whatever plain `]` normally does, **not** swap panes. Press **prefix → ] → [** to enter the swap group instead.

Native `bind -r` makes keys repeatable in a table. `bind-repeat` gives each group its own table and makes **any member** the entry key: one line per key, any member continues the group, and tmux decides when repeating ends — no extra leader, mode toggle, timer script or shell on the repeat path. The first press does useful work exactly once, and keys outside your groups (plain text, root shortcuts) keep their native tmux behavior. Load it with TPM or one synchronous `run-shell` line; an optional `@bind-repeat-file` option sources your declarations right after the alias exists. No Python, Bash, TPM or status line required.

Declarations look like this — every key, table and command is your choice:

```tmux
# ~/.config/tmux/repeat-keys.conf — KEY TABLE 'TMUX COMMANDS'
bind-repeat Left  resize-repeat 'resize-pane -L 2'
bind-repeat Right resize-repeat 'resize-pane -R 2'
bind-repeat '['   swap-repeat   'swap-pane -U'
bind-repeat ']'   swap-repeat   'swap-pane -D'
```

Declaring a key replaces its existing prefix binding, just like `bind`. In particular, `[` and `]` replace the usual copy/paste shortcuts. Pick your own keys.

## Installation

Runs on tmux 3.8a on Unix with `/bin/sh` — the only version the release suite has passed. The entry point refuses anything older than 3.8; tmux 3.8 itself and older are unsupported ([Supported tmux / OS](#supported-tmux--os)). No Python, Bash, TPM or statusline required by the plugin itself.

**With TPM:** create the declarations file first. Place these lines before the existing TPM runner. Keep only one runner, in its existing location.

```tmux
set -g @plugin 'dabstractor/tmux-bind-repeat'
set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"
# Later, as usual: run '~/.tmux/plugins/tpm/tpm'
```

Install with your normal TPM install chord (normally prefix + `I`), then reload the config. The file option is optional; it lets TPM be the last line. Use an absolute path after tmux expands `$HOME`.

**Without TPM:** clone the release into the path below, then load it synchronously. This also shows the explicit-source alternative for users who need precise ordering after other plugins. Choose **one** file-loading method, not both.

```sh
git clone https://github.com/dabstractor/tmux-bind-repeat ~/.config/tmux/plugins/tmux-bind-repeat
```

```tmux
run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'
source-file ~/.config/tmux/repeat-keys.conf
```

**Declarations file** (trusted tmux configuration, not a shell script):

```tmux
# Small and large steps belong to the same group.
bind-repeat Left  resize-repeat 'resize-pane -L 2'
bind-repeat Right resize-repeat 'resize-pane -R 2'
bind-repeat ,     resize-repeat 'resize-pane -L 8'
bind-repeat .     resize-repeat 'resize-pane -R 8'

# Two commands, one quoted argument. Bare M-n/M-p remain available.
bind-repeat M-n move-repeat 'swap-window -t +1; select-window -t +1'
bind-repeat M-p move-repeat 'swap-window -t -1; select-window -t -1'

# A single tmux command needs no quotes if it has no spaces.
bind-repeat M-Up   layout-repeat previous-layout
bind-repeat M-Down layout-repeat next-layout
```

`set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"` names one tmux configuration file that the plugin sources in its own parse right after the alias is registered, so TPM can stay the last line of `tmux.conf`. Use an absolute path, after tmux expands `$HOME`; the option is read once per load and is never glob-expanded or split into a list. Unset or empty registers only the alias and you `source-file` the declarations yourself. A value that is not an absolute path or contains `*`, `?` or `[` is refused as `tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: <value>`; one that names no readable file as `tmux-bind-repeat: @bind-repeat-file is not a readable file: <path>` with a remedy. Nothing is sourced in either case, and the registered alias stays usable: `@bind-repeat-ready` stays `1`.

**Try it:** with two panes side by side, press prefix + Left, then Right, then `.` quickly. Expect three adjustments, not four. Pause beyond both native repeat intervals. The next `.` is normal input. Press prefix + M-Up to start layout selection directly (expected, untested on tmux 3.8a: the suite proves resize groups through a real client, not `previous-layout`). Timing and decoded keys depend on tmux and the terminal; use `list-keys` and a real client to distinguish binding errors from terminal key translation.

**Why not inline?** tmux expands aliases while parsing, not while executing. Putting the declarations farther down the same file that runs TPM can appear to work on reload and fail on a fresh server. A separate parse is required. No generated shell fragments or delayed startup sleeps.

**How it loads.** `bind_repeat.tmux` is a `/bin/sh` program, not tmux configuration. TPM runs it, or load it yourself with `run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'`. It finds its own directory from its own path (the clone may live anywhere, spaces included) and talks only to the server that started it, through the socket tmux exports as `$TMUX` to `run-shell` jobs. Never `source-file` it: tmux would parse the shell script as commands, install nothing and report `unknown command` errors. Run without a server it refuses: `tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-shell`. Load synchronously — never `run-shell -b`. A second load is harmless (one alias).

## Supported tmux / OS

Verified, not inferred: each version below ran the full release suite (`python3 -B -m unittest discover -s tests -p 'test_*.py' -v`)
against that tmux binary, from a fresh copy of this repository at a path containing a space, on the OS shown.

| tmux | OS (`uname -srm`) | Suite | Date | Notes |
| --- | --- | --- | --- | --- |
| 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — 263 tests, 0 skipped | 2026-12-18 | reference version: timings in this README were measured on it |

Tested and rejected: tmux 3.8 (FAILED — 56 failures, 7 errors), 3.7c (FAILED — 88 failures, 32 errors), 3.6b (FAILED — 88 failures, 34 errors) and 3.6a (FAILED — 88 failures, 34 errors).
tmux **3.8 and older are unsupported** even if `list-keys` shows the bindings: the `send-keys -K` dispatch the two-binding expansion relies on changed in 3.8 ([tmux issue 3476](https://github.com/tmux/tmux/issues/3476)), and the entry point refuses those versions before touching a binding. Only the versions in the table have passed; newer versions are untested until they are added here.

**Why tmux 3.8a.** The floor is tmux 3.8 on Unix with `/bin/sh` — the first release whose `send-keys -K` dispatch the two-binding expansion relies on. The entry point refuses anything older — and any build whose `tmux -V` reports a version scheme it cannot read, such as OpenBSD's in-tree `tmux openbsd-7.6` (never misread as 7.6) — before touching a binding, on stderr and in the message line (for example `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)`), then asks the server — without a client, a key or any change — for what the alias needs: `command-alias` as an array option, the `#{q:}` shell escape and `run-shell` arguments with `-E`. The floor is not the verified version: tmux 3.8 itself FAILED the release suite (56 failures, 7 errors), 3.8a is the only version that has passed it, and tmux 3.8 and older are therefore unsupported. Which versions passed the release matrix is listed under [Supported tmux / OS](#supported-tmux--os); the test suite itself develops against tmux 3.8a.

## Public interface

| Name | Kind | Scope | Meaning |
| --- | --- | --- | --- |
| `bind-repeat KEY TABLE 'COMMAND'` | command alias (a `command-alias` entry) | server, global | The one command this plugin installs, registered by the entry point at load and expanded by tmux while parsing. Exactly three arguments — see [Declaration rules](#declaration-rules). |
| `@bind-repeat-file` | user option, optional | global session | Path of an optional declarations file, read once per load right after the alias is registered: an absolute path without glob characters (see Installation). Unset or empty registers only the alias. A refused value sources nothing and leaves the alias usable: `tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: <value>`; `tmux-bind-repeat: @bind-repeat-file is not a readable file: <path>`. |
| `@bind-repeat-ready` | server option, owned | server | `1` once this installation's `bind-repeat` alias is registered on the server and confirmed by reading it back. It signals registration only: not that any key is bound, and not that every line of an optional declarations file succeeded. It is unset when the alias could not be installed, was refused because another configuration owns `bind-repeat`, or was never installed — so a guarded post-TPM `source-file` can rely on it. Read it with `tmux show-options -sv @bind-repeat-ready`. |

Readiness is set immediately after the alias is confirmed and **before** the optional declarations file is sourced, so errors in that file never clear it; it is cleared only when the alias itself cannot be installed or confirmed, and by the [uninstall recipe](#removal-and-uninstall).

The plugin also writes three server options of its own, its ownership records. Treat them as read-only; remove them only with the uninstall recipe.

- `@_bind_repeat_alias` — the exact alias value this checkout registered (how a later load recognizes its own entry).
- `@_bind_repeat_slot` — the `command-alias` index it used.
- `@_bind_repeat_sourcing` — recursion guard, set only while the declarations file is being sourced.

## Declaration rules

Every `bind-repeat` line takes exactly three arguments: **KEY**, **TABLE** and **COMMAND**. An explicitly empty fourth argument cannot be told from an absent one — tmux expands both to nothing — so exactly three arguments are enforced except for that empty case; any nonempty fourth argument is a usage error and nothing is bound.

**KEY** is one tmux key such as `Left`, `M-Up`, `C-x`, `,` or a quoted `;`; whitespace, control characters and the `Any`, `None` and mouse/wheel pseudo-keys are refused, and tmux validates anything else.

**TABLE** is a name of your own matching `[A-Za-z0-9_][A-Za-z0-9_-]*` (ASCII letters, digits, `_` and `-`, not starting with `-`). `root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode` and the server's current `key-table` are refused because a group must own its table; also avoid tables other plugins use.

**COMMAND** is one nonblank tmux command string; a lone `;` is refused (it is tmux's command separator and would unbind the key). It is installed, never executed when the file loads, and never echoed in diagnostics.

A rejected declaration prints one `tmux-bind-repeat: …` line naming the key or table, with the expected syntax and a remedy, and skips only that declaration; the declarations already installed remain valid.

## A different leader

The plugin never sets or assumes a prefix: it binds in whatever table tmux uses as `prefix`. To enter your groups from a root key of your own instead, keep the leader user-owned and make it enter that table and nothing else — no `send-keys -K`, because the leader is not a member:

```tmux
set -g prefix None
bind-key -T root M-m switch-client -T prefix
```

`M-m` then `f` now enters `f`'s group exactly as `prefix f` would. Two behaviours, measured on tmux 3.8a, while a group is still active: the native prefix shows `prefix` but the next key is judged at root — a root shortcut fires, a member or another prefix binding does not, the key reaches the pane and the group ends — so wait for the group to end before starting a new sequence; a root leader such as `M-m` does re-enter, so `M-m` then a member is a fresh entry. After either leader an unbound key is discarded, as in tmux itself. These leader notes are measured on tmux 3.8a only (see [Limitations](#limitations)).

A read-only client (`attach -r`) sees `Client is read-only` on the entry press and runs nothing; it works again on the next key.

## Optional feedback with Tubular

For [Tubular](https://github.com/dabstractor/tubular-tmux), register the exact table **before loading Tubular**. Append rather than replacing existing styles. This snippet does not install the binding.

```tmux
set -ag @tubular_tables ' resize-repeat:resize'
set -g @tubular_resize_color '#ffa066'
```

Choose TABLE names distinct from Tubular's style and leader names: Tubular styles tables by name from `@tubular_tables`, and a collision would style (or hide) the wrong group.

## Troubleshooting

| Symptom | Cause and first check | Fix |
| --- | --- | --- |
| `unknown command: bind-repeat` on startup only | Separate the file; check the alias with `show-options -s command-alias` and confirm synchronous loading. | The declarations were parsed before the alias existed: tmux expands an alias while parsing, so a file sourced earlier (or lines inline in `tmux.conf`) cannot see it. Keep the declarations in their own file, point `@bind-repeat-file` at it **before** the TPM runner (or source the file after the plugin), and load the plugin synchronously — never `run-shell -b`. |
| Prefix does the old thing | Inspect `list-keys -T prefix Left` and `list-keys -T resize-repeat Left`; another config may bind later. | Another configuration bound the same key later (a later explicit bind wins, as in tmux itself). `tmux list-keys -T prefix <KEY>` must show `switch-client -T <TABLE> \; send-keys -K \; refresh-client` and `tmux list-keys -T <TABLE> <KEY>` the command. Fix or reorder the other configuration, then source the declarations file again; the rebind replaces the entry. |
| First press works but repetition doesn't | Check `show-options -v repeat-time`, `initial-repeat-time`, active table and whether the command switches tables. | The plugin never changes `repeat-time` or `initial-repeat-time` (zero values are honored). Repetition ends natively when the interval expires or the group's table is left; if the COMMAND itself switches tables, repetition ends — that behavior belongs to the command. |
| Normal Meta shortcut fires | Verify the terminal sends the intended key and the first key was prefixed. | A different group's root shortcut is supposed to keep working. Use `list-keys` and a real client to distinguish a binding error from terminal key translation, and declare the key your terminal actually sends. |
| Group remains after editing | Unbind both old entries explicitly; never clear a shared table. | A reload only adds and replaces: deleting or renaming a declaration leaves the old entries bound. Unbind both — `tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>` — then restore your previous prefix binding, if any (see [Removal and uninstall](#removal-and-uninstall)); for a declared `;` key write `'\;'` in both calls — a bare `;` is a command separator and `-q` hides that nothing was unbound. |
| Bad declaration: a `tmux-bind-repeat: …` line names a key or table while the file loads | Check the declaration rules above: KEY is one tmux key; TABLE is a fresh name matching `[A-Za-z0-9_][A-Za-z0-9_-]*` and not `root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode` or the server's `key-table`; COMMAND is one nonblank string. | Only that declaration is skipped; fix the line and source the file again. |
| `tmux-bind-repeat: failed to source PATH: …` in the message line at startup (TPM) or on stderr | The alias is registered and `@bind-repeat-ready` is `1` whatever the file did. For a bad declaration the other declarations are installed and only the named line was skipped; after a parse error (`PATH:LINE:`) nothing in the file ran. | Fix the file and load the plugin again. The message line shows the first line only (and tmux cuts it at the terminal width): run `sh ~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux` inside a tmux pane to read the whole diagnostic. |
| `tmux-bind-repeat: no tmux server context` on stderr | The entry point ran without a tmux server to talk to — typically because it was `source-file`d or run from a plain shell. | Load it with TPM or the synchronous `run-shell` line; never `source-file` the entry script (see How it loads). |
| `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)` | The server's tmux is older than the supported floor, or it reports its version in a scheme the entry point cannot read, such as OpenBSD's in-tree `tmux openbsd-7.6`. | See [Supported tmux / OS](#supported-tmux--os): 3.8 and older are unsupported; the entry point reads only `MAJOR.MINOR…` or `next-MAJOR.MINOR…` (with or without a leading `tmux `) and refuses everything else before touching a binding. |
| `tmux-bind-repeat: plugin path '…' contains a single quote` (or a line break, or `$NAME`, `${NAME}`, `#{` or `#(`) | The clone lives at a path tmux would break or expand inside the command alias. | Move the checkout to a path without that character and load again. |
| `tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: <value>` | The option holds a relative path or one containing `*`, `?` or `[`. | Set one absolute path without those characters, or unset it (`tmux set -gu @bind-repeat-file`) to register only the alias. Nothing was sourced. |
| `tmux-bind-repeat: @bind-repeat-file is not a readable file: <path>` | The option names no readable regular file. | Point it at one readable file by absolute path, or unset it (`tmux set -gu @bind-repeat-file`). Nothing was sourced and the alias stays usable. |
| `tmux-bind-repeat: command alias bind-repeat is declared more than once (at …)` | Two or more `command-alias` entries define `bind-repeat`; tmux would run only the lowest. | Remove every entry but one, then reload. Read the slots with `show-options -s command-alias`. |
| `tmux-bind-repeat: … was not installed by this checkout (it does not match the ownership record); remove it or rename yours` | The `bind-repeat` alias at this checkout's slot belongs to another configuration (no ownership record, or a different value). | This checkout installed nothing and `@bind-repeat-ready` stays unset. Remove that entry (read its slot with `show-options -s command-alias`, unset it as in the [uninstall recipe](#removal-and-uninstall)) or stop using the other one, then reload. |
| `tmux-bind-repeat: … changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload` | The alias value at this checkout's slot was edited after registration. | Restore the registered value (kept in `@_bind_repeat_alias`), or remove the entry and the owned records with the [uninstall recipe](#removal-and-uninstall), then load again; readiness stays unset until then. |
| `tmux-bind-repeat: declarations file must not load the plugin or TPM` | A load started while another load was still sourcing the declarations file, or the file itself loads the plugin or TPM. | Two simultaneous loads of one checkout are harmless; reload once more after the first finishes. Keep plugin and TPM lines out of the declarations file. |

## Limitations

- Native binding lifetime applies: deleting or renaming a declaration is **not** an unbind; the old entries stay bound until you remove them ([Removal and uninstall](#removal-and-uninstall)).
- Moving a key to a different group leaves the old group's entry in place.
- The last explicit bind wins, and a keyboard key has only one prefix meaning: avoid declaring the same key in two groups. The plugin does not back up or reconstruct anyone else's keymap.
- You own your tables: the plugin never mixes unrelated bindings into a group's table.
- It is a binding, not a mode manager: no launcher key, forced Escape binding, per-group timers, help overlay, keymap preset, or a way to keep a mode open indefinitely.
- v1 has no root-entry option, no arbitrary source-table option, no mouse handling, no `Any` wildcard and no copy-mode integration.
- A COMMAND is trusted tmux syntax, not a shell command string. It may itself change tables, switch clients, trigger hooks or block — such behavior belongs to the command, and nothing here makes repeated destruction safe. ([tmux-soft-close](https://github.com/dabstractor/tmux-soft-close) is a separate project; **never** put a destructive operation in a repeat group by accident.)
- Read-only clients (`attach -r`) cannot trigger entry.
- What your terminal actually sends for Meta, paste and Unicode keys is between you and the terminal.
- The three-argument limit holds (an explicitly empty fourth argument is the only permitted extra, because tmux cannot tell it from an absent one — see [Declaration rules](#declaration-rules)).
- `run-shell -b` (background load) is unsupported, and TPM may discard a load's output — hence the message-line mirror of errors.
- Leader behavior is measured on tmux 3.8a only ([A different leader](#a-different-leader)).
- tmux 3.8 and older are unsupported ([Supported tmux / OS](#supported-tmux--os)).

## Reload and upgrade

**Reload.** Reloading unchanged declarations is idempotent: exactly one alias and the same two bindings per key. An updated declaration replaces its prefix key and its `(TABLE, KEY)` entry only; the last explicit bind wins. Moving a key to a different group does **not** remove its old entry — remove it yourself ([Removal and uninstall](#removal-and-uninstall)). Nothing else of yours changes: unrelated aliases, bindings, options and hooks are preserved.

**Upgrade.** With TPM: update with TPM's update chord (normally prefix + `U`), then reload your config. Without TPM: `git -C ~/.config/tmux/plugins/tmux-bind-repeat pull --ff-only`, then reload your config — or re-run the `run-shell` line. If a new version's alias text differs from what your checkout registered, the next load refuses (`tmux-bind-repeat: … changed after this checkout registered it …`) and clears `@bind-repeat-ready`: run the [uninstall recipe](#removal-and-uninstall), then load again.

## Removal and uninstall

**Remove one key.** Before removing a key, inspect both entries with `list-keys`. Then, for a declared key (shown here for `Left` in `resize-repeat`):

```tmux
unbind-key -q -T resize-repeat Left
unbind-key -q -T prefix Left
# Then restore your previous prefix binding, if any.
```

- `-q` keeps a repeated or already-unbound key silent (rc 0); without it, a table that no longer exists answers with an error.
- Unbinding the last member of a table removes the table itself.
- A declared `;` key must be written `\;` — quoted as `'\;'` in a shell — in **both** calls: `tmux unbind-key -q -T <TABLE> '\;'` and `tmux unbind-key -q -T prefix '\;'`. That is the escaping the plugin itself uses when it binds the key. A bare `;` is tmux's command separator: with `-q` the command exits 0 in silence and the binding and its table stay.
- The command alias and the ownership record stay registered: a later `source-file` of the declarations rebinds through them.

**Uninstall the plugin from a running server.** First remove the loader line (`set -g @plugin …` or the `run-shell` line) from your configuration, so the next server start does not re-register it. Every artifact the entry writes is a **server** option, so the recipe is `set-option -su` (`-gu` would leave them in place). Replace `INDEX` with the slot shown by `tmux show-options -s command-alias | grep bind-repeat` (or `tmux show-options -sv @_bind_repeat_slot`; the built-in aliases occupy `command-alias[0..5]` on 3.8a, so a fresh server's first free slot is 6 — always read it back, never assume):

```tmux
set-option -su 'command-alias[INDEX]'     # quote it: zsh treats [ ] as a glob
set-option -su @_bind_repeat_alias
set-option -su @_bind_repeat_slot
set-option -su @bind-repeat-ready
set-option -gu @bind-repeat-file          # your own option (global session); optional
```

- Idempotent: unsetting what is already unset succeeds, and nothing of yours — other aliases, bindings, hooks, options — changes.
- Native group bindings survive the uninstall: remove them with the snippet above, or start with a fresh server.
- Afterwards `bind-repeat` is an unknown tmux command, and `source-file` of the declarations fails with `unknown command: bind-repeat`.

Never `unbind-key -a` on a shared table, never clear the whole `command-alias` array, never kill a server to uninstall, and never reset user options — remove only the entries this recipe names. (Validated on tmux 3.8a.)

## Development

Run the test suite against tmux 3.8a on `PATH`. Every test runs its own isolated server; there is no network access. It needs Python 3 and `shellcheck` on `PATH`; missing tooling fails the gate rather than skipping.

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

`python3 -B tests/run_matrix.py --dry-run` shows which tmux binaries the release matrix behind [Supported tmux / OS](#supported-tmux--os) would run, without running it.

## License

Released under the [MIT License](LICENSE); copyright © 2026 dabstractor. Notable changes are recorded in
[CHANGELOG.md](CHANGELOG.md).

## See also

- [Product requirements](PRD.md) — experience, examples, scope and acceptance criteria.
- [Technical specification](SPEC.md) — expansion, quoting, reloads, compatibility and isolated tests; the [standalone implementation checklist](SPEC.md#standalone-implementation-checklist) starts from a clean checkout.
- [CHANGELOG.md](CHANGELOG.md) — notable changes per release.
- [LICENSE](LICENSE) — the MIT license text.

Every key, table name and command in this file is caller input, never a plugin default or a required fixture.
