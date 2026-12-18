# P1.M3.T3.S1 research notes — read and validate @bind-repeat-file

Probed on tmux 3.8a as uid 1000 against a private disposable server: `research/probe_file.py` → `research/probe_file.log`.

## Facts (P1–P8, every assertion in the PRP traces to one)

| # | Fact | Consequence in `load_file` / tests |
| --- | --- | --- |
| P1 | `show-options -gv @bind-repeat-file` on an unset option → rc 1, `invalid option: @bind-repeat-file` on stderr | `FILE=$(t show-options -gv @bind-repeat-file 2>/dev/null) \|\| FILE=''` — ONE `t` call, stderr dropped |
| P2 | a value with a space reads back raw with `-v` (`/tmp/x y.conf`); `show-options -g` quotes it | the entry compares the raw string; never re-quote |
| P3 | `set -g @bind-repeat-file ''` is a SET option: rc 0, prints `\n` → `$(…)` strips it | unset and `''` are the same branch: alias only |
| P4 | `set -g -u @bind-repeat-file` rc 0; read → rc 1 again | `reset()` unsets with `check=False` |
| P5 | the CLI stores `"$HOME/rk.conf"` literally (quotes stripped, `$HOME` NOT expanded) | the plugin never expands `$HOME`/`~`: a stored `$HOME/…` or `~/…` is not absolute → refused. The PRD recipe (`set -g … "$HOME/…"` in tmux.conf) is where tmux expands it — the README keeps the PRD's wording "after tmux expands `$HOME`" |
| P6 | `*?[` stored verbatim; `show-options -g` LISTS the option | `@bind-repeat-file` is a global SESSION option → it appears in `Server.snapshot("options")`; tests take `before` snapshots AFTER setting it |
| P7 | `source-file '/x/*.conf'` ran the one match (rc 0); a relative path → `No such file or directory` (server cwd); a directory → `Input/output error`; a missing file names the path | why G10 says reject, not escape: a glob can run several files, a relative path depends on the server's cwd. `-f` (regular file) refuses directories; S2's `source-file` must only ever see a validated `FILE` |
| P8 | `/bin/sh`: `case $f in /*) ;; *) bad ;; esac` + `case $f in *'*'*\|*'?'*\|*'['*) bad ;; esac` — `a.conf`, `~/a.conf`, `$HOME/a.conf` → abs; `/x/*.conf`, `/x/?.conf`, `/x/[a].conf`, `/x/*[?` → glob; `/x/].conf`, `/a.conf` ok | the quoted metacharacters match themselves in every POSIX shell; `]` stays legal |

## Codebase anchors (tree as of research; S3 implementing, S4 next — both land before this item)

- `bind_repeat.tmux`: `set -u`; `fail()` line 9; `t()` line 38 (`-N -S "$SOCKET"`); `gate_fail()` line 46
  (`t display-message -l "tmux-bind-repeat: $1" || :; fail "$1"` → stderr `tmux-bind-repeat: …\n`, exit 1);
  S3 block 158–248 (`READY`, `clear_ready`, `ensure_ready`, `confirm_alias`, `rollback_fail`, `write_alias`, the state
  `case`, which S4 splits into `changed)/ambiguous)/foreign)`); last line = the T3 marker
  `# P1.M3.T3.S1: read and validate @bind-repeat-file; load it and report failures go here.` No `FILE`/`file_bad` global exists yet.
- `tests/test_registration.py` (35 tests now; 39 after S4): `READY`/`CLEAR_READY` ~116; S4 adds `REFUSALS`, `refusal()`,
  `mirror_call()`, `ReloadTests` (`bind_repeat_entries`, `second_server`, `first_server`); `ScanCase` ~472 (`NONE`,
  `reset`, `raw_values`, `record`, `ready`, `scan`); `install_shim` delegates only `DELEGATED` command words
  (`show-options display-message run-shell set-option bind-key list-keys`) — a stray `source-file` would be logged and
  silently NOT delegated, so the exact-sequence oracle is what proves "nothing was sourced".
- Full-success call sequences that end at S3's last call (need `+ head + FILE_READ`): `scan()` (~545), ContextTests
  ~233/~275, GateLoadTests ~450, WriteTests ~698. Rollback-terminated sequences (~748, ~811) never reach `load_file` — unchanged.
- `README.md`: "**Loading.**" paragraph (install section, line ~19), `## Public interface` table (S3's `@bind-repeat-ready` row). No install heading yet.
- SPEC: Public interface row `@bind-repeat-file` ("Global session option read once per plugin invocation. Empty/unset:
  install only the alias. Otherwise an absolute, readable file … No glob expansion, list splitting or implicit search");
  step 5 ("Escape any tmux glob characters or reject an ambiguous path with a clear message … An invalid file does not
  uninstall a valid alias"); Diagnostics ("Missing file: name the path, leave alias usable"). spec_gaps G1 (file errors never
  clear readiness), G10 (reject `*?[`), G12 (message-line mirror).

## Decisions taken for the PRP

1. Function name `load_file` (contract), placed at the T3 marker and CALLED as the file's last line, after the state case → an alias refusal exits before the option is ever read (order is testable: no `FILE_READ` in the log).
2. `gate_fail`, not `fail`: the socket is known, TPM discards stderr (G12). Never `clear_ready` (G1) — readiness = alias usability.
3. One message for both "relative" and "glob" (the contract's exact text, value verbatim — the value is a path, not command text, so echoing it is fine); a second message for `-f`/`-r` with a remedy (`tmux set -gu …`).
4. Glob detection with quoted metacharacters (`*'['*`), not `[?[]` bracket trickery — readable, shellcheck-clean, proven in P8.
5. Tests reuse `ScanCase.scan()` through two new keywords (`file=`, `refused=`) so every existing oracle gains the trailing read; `FileTests` ×5 → 44 tests. Fixtures in `tempfile.mkdtemp()` (the entry checks `-f`/`-r` in its own process, cwd `/`, independent of the harness env).
6. README "[Mode A]" read as: edit the pre-release README in place, minimal — one paragraph after "**Loading.**"; the `## Public interface` table row and the release rewrite stay with P1.M5.T4.S1 / P1.M5.T3.S1 (reported in the result).
