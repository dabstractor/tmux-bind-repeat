# P1.M3.T1.S2 research notes — version floor and capability gate

Probes (private `brharness` servers only, run with `env -u TMUX`): `probe_gate.py`, `probe_gate2.py`. Host: tmux 3.8a,
`/bin/sh -> bash`, Python 3.14, shellcheck 0.12.0. S1 had landed when these were taken (`bind_repeat.tmux` 0755, 10 tests OK).

## 1. Verified facts (tmux 3.8a)

| # | Fact | Evidence |
| --- | --- | --- |
| 1 | `tmux -V` → `tmux 3.8a\n`, rc 0 — also as `tmux -N -S <any socket> -V` (nonexistent socket: rc 0, no error). `-V` never contacts a server, so `t -V` is safe and keeps S1's "every call is `-N -S`" oracle | probe1 §1–3, probe2 E |
| 2 | Two `LC_ALL=C sed -E` passes parse the tuple: `tmux 3.8a`→(3,8) `tmux 3.10`→(3,10) `tmux next-3.9`→(3,9) `tmux 3.4`→(3,4); `tmux garbage`/empty stay non-numeric. `[ "${x:-x}" -ge 0 ] 2>/dev/null` is a locale-free integer test | micro-check output |
| 3 | Integer tuple compare (`-gt`/`-eq`+`-ge`) accepts 3.8a, 3.10, next-3.9 and refuses 3.4. A float compare (`awk a+0>=b+0`) refuses 3.10 — the bug the PRD forbids | micro-check |
| 4 | `display-message -p '#{q:x}'` prints EMPTY (rc 0): `x` is a format VARIABLE name, not a literal. Unknown modifiers and unterminated formats also print empty, rc 0 — so "nonempty output" is the only observable for `q:`; `#{q:pid}` prints the pid | probe2 A, G, H; probe1 7 |
| 5 | `#{q:…}` does NOT quote: it backslash-escapes sh special characters (`a b` → `a\ b`, `a'b` → `a\'b`); `#{q:version}` → `3.8a` (nothing to escape) | probe2 A, C3, C4 |
| 6 | Synchronous `run-shell` propagates the job's exit status to the client: `exit 3` → rc 3; `test "#{1}" = x` with arg `x` → rc 0, with `y` → rc 1 and the message `'test "y" = x' returned 1` on the client's **stdout** (stderr empty) | probe1 6b, probe2 C |
| 7 | `run-shell -E 'printf %s "#{q:1}"' 'a b'` → client stdout `a\ b\n` (no `-E`: same here, but an unknown flag would be rc 1, so keeping `-E` proves the flag exists) | probe2 C2/C3, micro-check |
| 8 | `show-options -s command-alias` rc 0 (6 default lines); `show-options -s nosuch-option` → rc 1, stderr `invalid option: nosuch-option` | probe1 8, 10b |
| 9 | `display-message TEXT` and `display-message -l TEXT` with no attached client: rc 0, silent. `-l` prints formats literally (`#{q:}` survives) | probe2 B, micro-check |
| 10 | All of the above work through `tmux -N -S <socket>` (no server spawn, nothing written, no key touched) | probe2 (uses -N) |

## 2. Design decisions

- `MIN_SUPPORTED='3.8'` is the single source of truth; its tuple is parsed with the same sed as the reported version.
- `t -V` (not bare `tmux -V`): keeps S1's invariant that every tmux call names the socket; `-N`/`-S` are harmless with `-V`.
  A build lacking `-N` (< 3.8 anyway) gets "cannot determine the tmux version" — still correct and actionable.
- Five read-only calls, in order: `-V`, `show-options -s command-alias`, `display-message -p '#{q:pid}'`,
  `run-shell 'test "#{1}" = x' x`, `run-shell -E 'printf %s "#{q:1}"' 'a b'` (last two prove `argument …` + `#{N}` and the
  `#{q:N}` escape + `-E`). `-K`/`switch-client -T`/`-r`/`initial-repeat-time` are NOT probed (need a client): matrix.
- Every refusal: one `tmux-bind-repeat: …` stderr line AND `t display-message -l` with the same text (TPM discards
  stderr); the mirror is best-effort (`|| :`).
- Tests: direct execution with a scripted shim (answers from files named `<cmd>.out`/`<cmd>.rc`, so a test can fail
  each check); server-side shim that delegates ONLY the four read-only command words issued with `-N -S <owned socket>`
  to the real tmux (real 3.8a answers the gate) or, for the refusal test, answers `-V` with `tmux 3.4` and nothing else.

## 3. Corrections to earlier assumptions (external_deps.md G4)

- "display-message -p '#{q:x}' yields quoted output" is wrong twice: `x` is a variable (empty) and `q:` escapes, it does
  not quote. The gate uses `#{q:pid}` (nonempty ⇒ modifier known) and the `-E printf` check (observable escape).
- `run-shell` rc propagation is what makes the `test "#{1}" = x` probe observable without touching a file.

## 4. Hazards

- The S1 shims answer nothing: once the gate exists they make every valid-triple load fail. S2 must replace the direct
  shim (`GateCase`) and the server-side shim (`RegistrationCase.install_shim`); S1's "zero calls / exact one call"
  assertions become "the five gate calls, then the probe" (S1 wrote them expecting S2).
- Never pass `os.environ` to the entry; compute the real tmux path BEFORE prepending the shim dir to `ws.env["PATH"]`
  (S1's setUp mutates that dict in place).
- `$(t -V)` captures stdout even when the client exits nonzero — the "cannot determine" message shows what was printed.
