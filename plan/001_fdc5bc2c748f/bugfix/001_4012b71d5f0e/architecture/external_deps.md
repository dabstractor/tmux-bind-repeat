# External dependencies and platform facts (bugfix 001_4012b71d5f0e)

No new dependency is introduced by this changeset. The fixes rely only on what the plugin already uses: POSIX
`/bin/sh`, `sed -E`, `grep -E` (with `LC_ALL=C`), and tmux behaviour the bug hunt verified on tmux 3.8a. The PRD's
platform claims are taken as facts (project AGENTS.md) and are listed here so PRP agents do not re-derive them:

- **tmux format expansion — `#(cmd)`.** tmux expands the run-shell argument of the alias when the alias is invoked;
  `#(cmd)` is the process-substitution format. A checkout under a path like `/x#(touch /tmp/PWN)y/` passes the current
  path gate (rc 0, alias written, `@bind-repeat-ready=1`) and every bind-repeat declaration then executes the embedded
  command and fails to find the helper (declaration refused, nothing bound). `$NAME`, `${NAME}` (expanded at alias
  parse time) and `#{…}` are already refused; a plain `#` followed by other characters is not a format and installs
  intact (README/test-pinned: `tag #1;x`).
- **`tmux -V` output strings.** `tmux 3.8a` is the reference version; `tmux next-3.9` is the master/dev scheme the
  suite requires to pass the floor; OpenBSD's in-tree tmux prints `tmux openbsd-7.6`, which the current parser reads
  as (7, 6) ≥ (3, 8). The floor stays `MIN_SUPPORTED='3.8'`, compared as an integer tuple — never a float (SPEC step 2).
- **`;` at the tmux CLI boundary.** A bare `;` argument is a command separator; `\;` is the literal key (the adapter
  passes `KEY_ARG='\;'` as one argv element). `tmux unbind-key -q -T semi ';'` (the shell strips the quotes) therefore
  exits 0 silently and leaves the binding and its table; `tmux unbind-key -q -T semi '\;'` removes both.
- **Tooling for the gate:** Python 3 `unittest`, `shellcheck`, tmux 3.8a on `PATH` (README Development). `sh -n` on
  both scripts is already clean and must stay clean.
