# P1.M3.T2.S3 research notes — readiness option and concurrent-initializer safety

Probed on tmux 3.8a (probe_ready.sh / probe_ready.log, throwaway server, never the user's TMUX).

| # | Fact | Evidence |
| --- | --- | --- |
| 1 | A command list passed as separate argv elements (`set-option … ';' set-option … ';' …`) executes as one client invocation; rc 0; every option set. | P3 |
| 2 | A list STOPS at its first failing command: alias written, later options not, rc 1 → the list's exit status alone proves nothing about the later options; a read-back (confirm) is required and a failure after the alias write needs the rollback. | P4 |
| 3 | `set-option -s -u command-alias[N]` on a free/never-set index → rc 0 (no-op): rollback is safe even when nothing was written. | P1 |
| 4 | `set-option -s -u @bind-repeat-ready` on a never-set option → rc 0; reading it unset → rc 1 "invalid option" (optional reads keep `2>/dev/null \|\| x=''`). | P2, P5 |
| 5 | 12 background `run-shell -b` jobs, each scan-then-list at the lowest free slot with an identical value → exactly one `bind-repeat=` entry, readiness 1. | P6 |
| 6 | S1's scan: "the record alone proves nothing" — a complete record with no `bind-repeat` entry classifies `none` (scripted ContextTests may answer the slot/ready reads with "1" before the write). | bind_repeat.tmux scan_alias |

Decisions:
- `@bind-repeat-ready` and the record are SERVER options (`-s`/`-sv`): SPEC calls it a "Server user option", S1 reads the record with `-sv`, S2 writes it with `-s`. The item text's `-g`/`-gu` is drift — report, do not follow.
- Uniform failure handling: list refused or a read-back that does not match → rollback_fail (restore/remove slot, clear readiness, gate_fail). Foreign/ambiguous → clear readiness (our alias is not usable), nothing else touched.
- Unchanged owned reload: readiness is READ; set only when missing (a failed earlier init cleared it). BR7 holds (no set-option on a healthy reload).
- Scope: `-g` vs `-s` drift; record never rolled back (S1/S2 decision kept); "file errors never clear readiness" is T3's behavior, not tested here.
