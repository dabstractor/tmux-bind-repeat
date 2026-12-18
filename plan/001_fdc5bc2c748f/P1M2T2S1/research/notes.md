# P1.M2.T2.S1 research notes — the group (member) binding

Host: tmux 3.8a, `/bin/sh -> bash`, GNU grep/coreutils. Probes: `probe_bind_member.sh|.log`, `probe_edges.log` (private `-S` server, `-f /dev/null`, pane blocked on a FIFO so teardown needs no kill command).

## 1. Verified facts (tmux 3.8a)

| Call (argv after `-N -S sock`) | exit / stderr | `list-keys -1 -T alpha …` prints |
| --- | --- | --- |
| `bind-key -r -T alpha -- Left 'set-option -ag @trace A; display-message hi'` | 0 | `bind-key -r -T alpha Left set-option -ag @trace A \; display-message hi` (one line, single spaces, `\n`) |
| `… -- Down 'resize-pane -D;'` and `'resize-pane -U ;'` | 0 | `… Down resize-pane -D --` — tmux renders an empty trailing command as `--` |
| `… -- Up 'resize-pane -L 3;;display-message two'` | 0 | `… Up resize-pane -L 3 \; display-message two` — the empty middle command is dropped |
| re-run `… -- Left 'set-option -ag @trace B'` | 0 | one `Left` line with B; `X` (non `-r`) line untouched |
| `… -- '\;' 'display-message semi'` | 0 | `bind-key -r -T alpha \; display-message semi` |
| `… -- - 'display-message dashonly'` | 0 | `bind-key -r -T alpha - display-message dashonly` (`-` is a real key) |
| `… -- NoSuchKey-xyz …`, `… -- C-Nope …` | 1 / `unknown key: NoSuchKey-xyz` | nothing bound |
| `… -- Left ';'` (lone separator = whole COMMAND) | **0, UNBINDS Left** | `list-keys -1 -T alpha Left` → 1 / `unknown key: Left` |
| `… -- Left ';' display-message hi` as separate argv (`;` own element) | 1 / `syntax error` | — (never do this: split) |
| `… -- Right ';display-message hi'`, `… -- Down '\;'` | 1 / `syntax error` | — |
| `-T 'bad table'` (space) | 0 | accepted — why S3 validates TABLE |
| `bind-key -r -T alpha -- Left` (no command) | 0 | unbinds |
| `list-keys -1 -T alpha NoSuchKey` / `-T beta Left` | 1 / `invalid key: NoSuchKey` ; `table beta doesn't exist` | |
| `list-keys -1 -T alpha -- -X` (vs without `--`: `unknown flag -X`) | 1 / `unknown key: -X` | `--` is honoured by list-keys → use it for the `-` key |
| `-N -S /nonexistent` | 1 / `error connecting to /tmp/x (No such file or directory)` | spawns nothing |

`show-options -gv key-table` → `root` on a fresh server. Every tmux failure message above is ONE line (stdout empty), so `$(… 2>&1)` + `|| die "… (tmux exit $?): ${VAR:-…}"` keeps S1's SHAPE.

## 2. Sibling-test impact (rejections stay strict; three success-path assertions change)

Valid declarations now make three tmux calls: probe → `bind-key` → `list-keys`. `assert_rejected` (`other_calls() == []`) is untouched (rejected input never reaches `bind_member`). Must change:
- test_adapter.py: the two success-path `other_calls() == []` → `install_calls() == []` (new AdapterCase method: neither probe nor `bind-key`/`list-keys`).
- test_key.py `read_back`: `other_calls() == []` → `install_calls() == []`.
- test_table.py: `test_valid_tables_pass_through_with_one_probe` (expects `[PROBE_ARGV]` only; last-probe index) and `test_diagnostic_shape_is_final`'s `assertNotIn(b"secret", <shim log>)` — the `bind-key` argv legitimately carries COMMAND now; the assertion moves to stdout+stderr.
Verification is by EXIT STATUS only (per the contract text), so S1/S2/S3 shims need not answer `list-keys` (a silent exit-0 shim verifies fine).

## 3. Design
- Lone `;` COMMAND is refused BEFORE any bind call (it would silently unbind, incl. on reload). Reported by length only (COMMAND is never echoed, S1).
- `KEY_ARG` from S2 (`\;` for `;`) is used for both calls; `--` precedes it in both (dash keys).
- COMMAND stays ONE argv element; tmux's own normalisation (`\;`, `--`) is what "intact" means in `list-keys`.
- New diagnostics (die, S1 format): `unsupported COMMAND (length 1) …`, `cannot bind KEY 'K' in TABLE 'T' (tmux exit N): <tmux>`, `cannot confirm KEY 'K' in TABLE 'T' after bind-key (tmux exit N): <tmux>`. DOCS: none (item contract); report them for P1.M5.T3.S1.
- Names: `tests/test_member.py` (this item); suggest `tests/test_dispatcher.py` (S2), `tests/test_reload.py` (S3).
