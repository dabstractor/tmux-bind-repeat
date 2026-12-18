# Validated removal / uninstall text for the README (P1.M5.T3.S1 publishes this)

Status: **confirmed** — every line below is pinned by P1.M4.T2.S3's tests
(`test_the_removal_snippet_…`, `test_the_uninstall_recipe_…`) on tmux 3.8a and matches the measured facts
(research notes R1–R2, re-measured while implementing: error texts are on **stderr**, rc 1; `source-file` after
the uninstall fails with `<file>:1: unknown command: bind-repeat` on stdout, rc 1).

## Remove one group (SPEC "Reload and removal", README line 82)

```tmux
unbind-key -q -T <TABLE> <KEY>
unbind-key -q -T prefix <KEY>
```

- `-q` keeps a second run (or an already-unbound key) silent (rc 0). Without it, an unbound key in an existing
  table is still rc 0, and a table that no longer exists answers `table <TABLE> doesn't exist` on stderr, rc 1 —
  that is the error `-q` spares a repeating user. (`list-keys -T <prefix-table> <KEY>` of an unbound key answers
  `unknown key: <KEY>` on stderr, rc 1.)
- Unbinding the last member of a table removes the table itself (`list-keys -T <TABLE>` → rc 1,
  `table <TABLE> doesn't exist` on stderr).
- The command alias and the ownership record stay registered: a later `source-file` of the declarations rebinds
  through them. Then restore your previous prefix binding, if any; never `unbind-key -a` on a shared table.

## Uninstall the plugin from a running server

Every artifact the entry writes is a **server** option, so the recipe is `set-option -su` (`-gu` leaves them in
place — measured). Replace `INDEX` with the slot shown by `tmux show-options -s command-alias | grep bind-repeat`
(or `tmux show-options -sv @_bind_repeat_slot`):

```tmux
set-option -su 'command-alias[INDEX]'     # quote it: zsh treats [ ] as a glob
set-option -su @_bind_repeat_alias
set-option -su @_bind_repeat_slot
set-option -su @bind-repeat-ready
set-option -gu @bind-repeat-file          # your own option (global session); optional
```

- Idempotent: unsetting what is already unset succeeds (all five calls rc 0 on a second run); a removed array
  element reads back as empty with rc 0 (`show-options -sv command-alias[INDEX]` — an empty line on 3.8a); nothing of the user's (other
  aliases, bindings, hooks, options) changes. Existing group bindings are native and survive — remove them with
  the snippet above, or start a fresh server.
- After the alias is gone, `bind-repeat` is an unknown tmux command (`<file>:1: unknown command: bind-repeat`,
  rc 1, on stdout of `source-file`).
- Slot note for this tmux (3.8a): the built-in aliases hold `command-alias[0..5]`, so a fresh server's first free
  slot is 6 — always read it back (`show-options -sv @_bind_repeat_slot`), never assume 1.
- Also remove the plugin loader line (`@plugin` / the `run-shell` line) from the configuration so the next server start
  does not re-register it.

## Concurrency note (for "Troubleshooting" / limitations)

Two loads of one checkout at the same instant leave one alias at one slot (readiness 1). If `@bind-repeat-file` is set,
a load that starts *while another load is still sourcing the file* is refused on purpose (`declarations file must not
load the plugin or TPM`); reload once more after it finishes.
