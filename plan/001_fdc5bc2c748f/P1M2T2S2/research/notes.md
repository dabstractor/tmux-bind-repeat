# P1.M2.T2.S2 research notes — prefix dispatcher (private tmux 3.8a, `-f /dev/null`, 2026-12-17)

## 1. Verified facts (probe transcripts below)

| argv (`tmux -N -S sock …`) | exit / stderr | `list-keys -1` line |
| --- | --- | --- |
| `bind-key -T prefix -- Left switch-client -T alpha '\;' send-keys -K '\;' refresh-client` | 0 | `bind-key  -T prefix Left switch-client -T alpha \; send-keys -K \; refresh-client` — **TWO spaces** after `bind-key` (tmux pads the absent `-r` flag column; `-r` lines have one space) |
| same with KEY `-` or `\;` | 0 | `bind-key  -T prefix - switch-client …`, `bind-key  -T prefix \; switch-client …` |
| same, re-run with another table | 0 | replaces the single entry (`-T beta`) |
| `bind-key -r -T prefix -- Down …` (what a wrong `-r` would list as) | 0 | `bind-key -r -T prefix Down switch-client …` — one space: the raw line check catches the mutation |
| bare `;` separators (the hazard, = tests/test_control.py DispatcherSeparatorTests) | **1** `no current client` | entry TRUNCATED to `bind-key  -T prefix Right switch-client -T alpha`; `send-keys`/`refresh-client` were executed immediately |
| `list-keys -1 -T prefix -- X` (unbound) | **1** `unknown key: X` | — (proof by exit status; note a bare server's `prefix` table is a COPY of the root table: `Left`/`Right`/`Up`/`Down`… are pre-bound to `select-pane -…`, so use a never-bound key such as `X` for "absent" checks) |
| dispatcher bind against a dead socket | **1** `error connecting to /tmp/x/gone.sock (No such file or directory)` | — |
| `bind-key -T prefix -- C-Nope …` | **1** `unknown key: C-Nope` | — (unreachable in the real flow: bind_member binds the same KEY_ARG first) |
| `unbind-key -q -T alpha Nokey` / without `-q` | 0 silent / **1** `unknown key: Nokey` | remedy uses `-q` (SPEC.md "Reload and removal" lines 102–103) |

`list-keys -1 -T prefix -` (no `--`) happened to work on 3.8a; keep `--` per contract — the shim argv test pins it.

## 2. Design

* Block appended after S1's `bind_member` call, replacing S1's marker comment. Function `bind_dispatcher`, two
  captures `$(tmux … 2>&1) || die "…" "…"`, nothing printed on success, `set -u` safe via `${VAR:-…}`.
* Partial-failure wording: `group binding for KEY 'K' installed in TABLE 'T'; prefix dispatcher failed (tmux exit N): <msg>`
  / remedy `undo it with: tmux unbind-key -q -T 'T' 'K'; then fix the cause and run the declaration again; …`.
  The adapter never unbinds anything itself (contract: never silently unbind). The unbind targets TABLE (the provably
  owned change), never `prefix` (which may hold the user's previous binding).
* Proof: `list-keys -1 -T prefix -- "$KEY_ARG"`; failure wording `… prefix dispatcher not confirmed (tmux exit N): <msg>`
  with an inspect remedy naming both list-keys calls.
* Call order for an accepted declaration: probe, bind-key(-r), list-keys, bind-key(prefix), list-keys(prefix).

## 3. Sibling impact (S1 PRP taken as the contract; S1 had NOT landed at research time)

* tests/test_member.py — three exact-argv assertions break with 5 calls: `tmux_argv() == [PROBE, BIND, LIST]`,
  `(len(calls), …) == (3, 10)`, `probe, bind, proof = …[before:]` → slice-based edits (no cross-import).
* tests/test_table.py — S1's edit makes `test_valid_tables…` assert `[argv[3] …] == ["show-options","bind-key","list-keys"]`
  → becomes the 5-word list.
* tests/test_adapter.py `install_calls()` already filters every bind-key/list-keys call → adapter/key suites untouched.
* S1's SHIM_MEMBER answers the dispatcher's bind-key/list-keys with exit 0 → S1 tests pass after the edits.

## 4. Probe transcript (commands in the table)

Private socket, `env -i PATH=/usr/bin:/bin HOME=$D`, `tmux -S $S -f /dev/null new-session -d … "sleep 60"`; `T()`
= the `tmux -N -S "$S"` wrapper; torn down with `kill-session -t t; rm -rf $D` (never kill-server). `cat -A` of
`list-keys -1 -T prefix` confirmed the padding (`bind-key  -T prefix Tab new-pane …$`, `bind-key -r -T prefix Up …`).
