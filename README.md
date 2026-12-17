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

- [Product requirements](PRD.md) — experience, proposed installation, examples, scope and acceptance criteria.
- [Technical specification](SPEC.md) — expansion, quoting, reloads, compatibility and isolated tests.
- [Implementation checklist](SPEC.md#standalone-implementation-checklist) — start in a clean checkout. All example keys, table names and commands are caller input, never plugin defaults or required fixtures.

Optional: [Tubular](https://github.com/dabstractor/tubular-tmux) can style these tables. [tmux-soft-close](https://github.com/dabstractor/tmux-soft-close) is a separate project; **never** put a destructive operation in a repeat group by accident.
