# tmux-bind-repeat

**Design stage.** This repository contains the requirements and implementation plan, not an installable TPM plugin yet. The examples below describe the v1 interface.

Press **prefix → Left → Right → Right** to resize three times. Now press `]` without the prefix: it should do whatever plain `]` normally does, **not** swap panes. Press **prefix → ] → [** to enter the swap group instead.

Native `bind -r` makes keys repeatable in a table. `bind-repeat` gives each group its own table and makes **any member** the entry key. No extra leader, mode toggle, timer script or shell on the repeat path.

```tmux
# ~/.config/tmux/repeat-keys.conf — proposed syntax: KEY TABLE 'TMUX COMMANDS'
bind-repeat Left  resize-repeat 'resize-pane -L 2'
bind-repeat Right resize-repeat 'resize-pane -R 2'
bind-repeat '['   swap-repeat   'swap-pane -U'
bind-repeat ']'   swap-repeat   'swap-pane -D'
```

The file is separate on purpose: tmux must know the alias **before it parses the file**. Declaring a key replaces its existing prefix binding, just like `bind`. In particular, `[` and `]` replace the usual copy/paste shortcuts. Pick your own keys.

**Loading.** `bind_repeat.tmux` is a `/bin/sh` program, not tmux configuration. TPM runs it, or load it yourself with `run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'`. It finds its own directory from its own path (the clone may live anywhere, spaces included) and talks only to the server that started it, through the socket tmux exports as `$TMUX` to `run-shell` jobs. Never `source-file` it: tmux would parse the shell script as commands, install nothing and report `unknown command` errors. Run without a server it refuses: `tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-shell`.

**Declarations file (optional).** `set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"` names one tmux configuration file that the plugin sources in its own parse right after the alias is registered, so TPM can stay the last line of `tmux.conf`. Use an absolute path, after tmux expands `$HOME`; the option is read once per load and is never glob-expanded or split into a list. Unset or empty registers only the alias and you `source-file` the declarations yourself. A value that is not an absolute path or contains `*`, `?` or `[` is refused as `tmux-bind-repeat: @bind-repeat-file must be an absolute path without glob characters: <value>`; one that names no readable file as `tmux-bind-repeat: @bind-repeat-file is not a readable file: <path>` with a remedy. Nothing is sourced in either case, and the registered alias stays usable: `@bind-repeat-ready` stays `1`.

**Supported tmux.** tmux 3.8 or newer on Unix with `/bin/sh` — the first release whose `send-keys -K` dispatch the two-binding expansion relies on. The entry point refuses anything older before touching a binding, on stderr and in the message line: `tmux-bind-repeat: tmux 3.4 is not supported (need >= 3.8)`. It then asks the server — without a client, a key or any change — for what the alias needs: `command-alias` as an array option, the `#{q:}` shell escape and `run-shell` arguments with `-E`. Which versions passed the release matrix is listed under [Supported tmux / OS](#supported-tmux--os); the test suite itself develops against tmux 3.8a.

**Declaration rules.** Every `bind-repeat` line takes exactly three arguments. **KEY** is one tmux key such as `Left`, `M-Up`, `C-x`, `,` or a quoted `;`; whitespace, control characters and the `Any`, `None` and mouse/wheel pseudo-keys are refused, and tmux validates anything else. **TABLE** is a name of your own matching `[A-Za-z0-9_][A-Za-z0-9_-]*` (ASCII letters, digits, `_` and `-`, not starting with `-`). `root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode` and the server's current `key-table` are refused because a group must own its table; also avoid tables other plugins use. **COMMAND** is one nonblank tmux command string. It is installed, never executed when the file loads, and never echoed in diagnostics. A rejected declaration prints one `tmux-bind-repeat: …` line naming the key or table and skips only that declaration.

**A different leader.** The plugin never sets or assumes a prefix: it binds in whatever table tmux uses as `prefix`. To enter your groups from a root key of your own instead, keep the leader user-owned and make it enter that table and nothing else — no `send-keys -K`, because the leader is not a member:

```tmux
set -g prefix None
bind-key -T root M-m switch-client -T prefix
```

`M-m` then `f` now enters `f`'s group exactly as `prefix f` would (tested on tmux 3.8a). Two things measured on that version while a group is still active: the native prefix shows `prefix` but the next key is judged at root — a root shortcut fires, a member or another prefix binding does not, the key reaches the pane and the group ends — so wait for the group to end before starting a new sequence; a root leader such as `M-m` does re-enter, so `M-m` then a member is a fresh entry. After either leader an unbound key is discarded, as in tmux itself. A read-only client (`attach -r`) sees `Client is read-only` on the entry press and runs nothing; it works again on the next key. With [Tubular](https://github.com/dabstractor/tubular-tmux), register the exact table before Tubular loads and keep table names distinct from Tubular's style and leader names.

- [Product requirements](PRD.md) — experience, proposed installation, examples, scope and acceptance criteria.
- [Technical specification](SPEC.md) — expansion, quoting, reloads, compatibility and isolated tests.
- [Implementation checklist](SPEC.md#standalone-implementation-checklist) — start in a clean checkout. All example keys, table names and commands are caller input, never plugin defaults or required fixtures.

For [Tubular](https://github.com/dabstractor/tubular-tmux), register the exact table **before loading Tubular**. Append rather than replacing existing styles. This snippet does not install the binding.

```tmux
set -ag @tubular_tables ' resize-repeat:resize'
set -g @tubular_resize_color '#ffa066'
```

[tmux-soft-close](https://github.com/dabstractor/tmux-soft-close) is a separate project; **never** put a destructive operation in a repeat group by accident.

## Supported tmux / OS

Verified, not inferred: each version below ran the full release suite (`python3 -B -m unittest discover -s tests -p 'test_*.py' -v`)
against that tmux binary, from a fresh copy of this repository at a path containing a space, on the OS shown.

| tmux | OS (`uname -srm`) | Suite | Date | Notes |
| --- | --- | --- | --- | --- |
| 3.8a | Linux 7.3.9-arch1-1 x86_64 | OK — 263 tests, 0 skipped | 2026-12-18 | reference version: timings in this README were measured on it |

Tested and rejected: tmux 3.8 (FAILED — 56 failures, 7 errors), 3.7c (FAILED — 88 failures, 32 errors), 3.6b (FAILED — 88 failures, 34 errors) and 3.6a (FAILED — 88 failures, 34 errors).
tmux **3.7 and older are unsupported** even if `list-keys` shows the bindings: the `send-keys -K` dispatch the two-binding expansion relies on changed in 3.8 ([tmux issue 3476](https://github.com/tmux/tmux/issues/3476)), and the entry point refuses those versions before touching a binding. Only the versions in the table have passed; newer versions are untested until they are added here.

## Installation

tmux 3.8 or newer on Unix with `/bin/sh`. The plugin needs no Python, Bash, TPM or status line.

**With TPM:** declare the plugin **before** your existing TPM runner and keep only that one runner, where it is. Install with your normal TPM chord (normally prefix + `I`), then reload the config. The file option is optional; it lets TPM stay the last line. Use an absolute path after tmux expands `$HOME`.

```tmux
set -g @plugin 'dabstractor/tmux-bind-repeat'
set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"
# Later, as usual: run '~/.tmux/plugins/tpm/tpm'
```

**Without TPM:** clone the release into the path below, then load it synchronously. The `run-shell` line is also the explicit-source alternative when you need precise ordering after other plugins. Choose **one** file-loading method, not both — a second load is harmless (one alias), but there is no reason for two.

```tmux
run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'
source-file ~/.config/tmux/repeat-keys.conf
```

## Public interface

| Option | Scope | Meaning |
| --- | --- | --- |
| `@bind-repeat-ready` | server | `1` once this installation's `bind-repeat` command alias is registered on the server and confirmed by reading it back. It signals registration only: not that any key is bound, and not that every line of an optional declarations file succeeded. It is unset when the alias could not be installed, was refused because another configuration owns `bind-repeat`, or was never installed — so a guarded post-TPM `source-file` can rely on it. Read it with `tmux show-options -sv @bind-repeat-ready`.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Bad declaration: a `tmux-bind-repeat: …` line names a key or table while the file loads | Check the declaration rules above: KEY is one tmux key; TABLE is a fresh name matching `[A-Za-z0-9_][A-Za-z0-9_-]*` and not `root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode` or the server's `key-table`; COMMAND is one nonblank string. Only that declaration is skipped; fix it and source the file again. |
| Prefix does the old thing | Another configuration bound the same key later (a later bind wins, as in tmux itself). Inspect both entries: `tmux list-keys -T prefix <KEY>` must show `switch-client -T <TABLE> \; send-keys -K \; refresh-client` and `tmux list-keys -T <TABLE> <KEY>` the command. Fix or reorder the other configuration, then source the declarations file again; the rebind replaces the entry. |
| `unknown command: bind-repeat` on startup only | The declarations were parsed before the alias existed: tmux expands an alias while parsing, so a file sourced earlier (or lines inline in `tmux.conf`) cannot see it. Keep the declarations in their own file, point `@bind-repeat-file` at it **before** the TPM runner (or source the file after the plugin), check `show-options -s command-alias` lists `bind-repeat`, and load the plugin synchronously — never `run-shell -b`. |
| `tmux-bind-repeat: failed to source PATH: …` in the message line at startup (TPM) or on stderr | The alias is registered and `@bind-repeat-ready` is `1` whatever the file did. For a bad declaration the other declarations are installed and only the named line was skipped; after a parse error (`PATH:LINE:`) nothing in the file ran. Fix the file and load the plugin again. The message line shows the first line only (and tmux cuts it at the terminal width): run `sh ~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux` inside a tmux pane to read the whole diagnostic. |
| Group remains after editing | A reload only adds and replaces: deleting or renaming a declaration leaves the old entries bound. Unbind both explicitly — `tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>` — then restore your previous prefix binding, if any; never clear a shared table (`unbind-key -a`). |
