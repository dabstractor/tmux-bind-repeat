# P1.M3.T3.S3 research notes — file-failure semantics and TPM-visible diagnostics

Probes (all run against the REAL product on this host: tmux 3.8a, Python 3.14.10, ruff 0.14.13; P1.M3.T3.S2 landed in the
working tree during research — `M bind_repeat.tmux`, `M tests/test_registration.py`, 49 tests; harness md5
`acbb3dbe685c8906cfe919110b13e748` unchanged):

| file | what it does |
| --- | --- |
| `probe_tpm_visible.py` / `.log` | scenarios A–E: a PTY client attached to the owned server while `@bind-repeat-file` fails, through the TPM mimic and through the explicit recipe; 80 vs 160 cols; by-hand run |
| `probe_draft_suite.py` / `.log` | first draft of the suite on `RegistrationCase`/`ScanCase` (PATH shim) — unreliable, see T12 |
| `probe_shimfree_suite.py` / `.log` | shim-free draft, 3/3 green (the design decision) |
| `probe_final_suite.py` / `.log` | the EXACT suite text the PRP prescribes (plus the one-line fix of F841 noted in the PRP), 3/3 green, 4 tests ≈ 4.5 s |

## Facts (every assertion in the PRP traces to one)

| # | Fact | Consequence |
| --- | --- | --- |
| T1 | A TPM-like load (harness mimic, `load_entrypoint("tpm", …)`) → `run-shell` rc 0, stdout and stderr both `''`, ~0.2 s: the entry's output is discarded and its exit swallowed | under TPM, assert effects only — never rc or output |
| T2 | An attached `PtyClient` has `tmux-bind-repeat: …` in its byte stream by the time the load returns (`read_until` matches at 0.00 s): the mirror is painted in the message line (status row, `\x1b[30m\x1b[43m`), cleared after `display-time` (750 ms) with `\x1b[m\x1b[1;1H\x1b[K`; the bytes stay in the pty | G12 is provable with `read_until` right after the load |
| T3 | The message line is TRUNCATED at the client width, never wrapped: 80 cols cuts the missing-file path after ~23 chars (`/tmp/brharness-u0oyg`); 160 cols shows the whole NOT_READABLE path and `failed to source <path>: tmux-bind-repeat: unsupported KEY 'Any' for TABLE 'alpha': wildcard, mouse and whee` | the suite attaches with `cols=160`; assert path + the adapter's prefix, not the whole line |
| T4 | `'…' returned 1` NEVER reaches the client (either recipe). Explicit recipe `run-shell "'<entry>'"` → rc **1**, **stdout** `''<entry>'' returned 1\n` (tmux quotes the already-shlex-quoted argument), stderr `''`; valid file → rc 0, both empty | "non-zero when the file failed" is the explicit recipe with `check=False`; expected stdout = `"'%s' returned 1\n" % shlex.quote(entry)` |
| T5 | The entry's own stderr line is dropped by tmux's run-shell in both recipes. By hand (`/bin/sh entry`, env `TMUX=<sock>,<pid>,0` as in a pane): rc 1, stderr = the full line — missing: `tmux-bind-repeat: @bind-repeat-file is not a readable file: PATH; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only`; mixed: `tmux-bind-repeat: failed to source PATH: tmux-bind-repeat: unsupported KEY 'Any' for TABLE 'alpha': wildcard, mouse and wheel keys are not supported; expected bind-repeat KEY TABLE ...COMMAND...; write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left alpha 'resize-pane -L 2'` | "stderr names the path" is observable only by hand (the README remedy) or through S1/S2's direct `scan()` runs |
| T6 | Default 3.8a server: tmux's built-in aliases occupy `command-alias[1..5]` (`splitp=split-window`, …); ours lands at the recorded slot 6 (`@_bind_repeat_slot` = 6). `@bind-repeat-ready` is `1` after every failing load; `@_bind_repeat_sourcing` unset after | real-server tests find our alias through the recorded slot, never index 1 |
| T7 | Mixed file (S2 block): `list-keys -T alpha` → `bind-key -r -T alpha Up   display-message -p up`, `… Down display-panes`; `list-keys -T prefix` has `bind-key    -T prefix Up      switch-client -T alpha \; send-keys -K \; refresh-client` (and Down); no `Any` in either table | "no group binding and no dispatcher" = `assertNotIn("-T alpha Any")` + `assertNotIn("-T prefix Any")`; members regex `bind-key -r -T alpha (\S+)` |
| T8 | Valid file through TPM: no `tmux-bind-repeat:` in the client stream (5 s); explicit rc 0 silent; member `Left` bound; a valid load paints NOTHING (0 occurrences in 78–799 bytes drained) | control test; the product is silent on success |
| T9 | `load_entrypoint` refuses a `declarations` argument that is not a file → for the missing-file TPM load, set `@plugin` + `@bind-repeat-file` by hand and run the mimic exactly as its "tpm" branch does | `ProductCase.tpm_load(file=None)` |
| T10 | `PtyClient.read_until` consumes forward only: patterns must follow the stream order (`tmux-bind-repeat:` → `is not a readable file` → path) | `message_line(*patterns)` in order |
| T11 | `list-keys -T NAME` of a nonexistent table exits 1 (`table NAME doesn't exist`) → `Server.run` with `check=True` raises HarnessError | `table()` uses `check=False` (S2's `SourceTests.table()` does not — see PRP gotcha) |
| T12 | `RegistrationCase`'s PATH shim does not delegate `attach-session`: a `PtyClient` through it exits 0 before attaching. Rebinding `self.srv.tmux` to the real binary lets the client attach, but with the entry and the adapter still behind the shim the evidence was unreliable in research (mirror seen 1/4, adapter bindings landed 0/2 — while S2 was editing `test_registration.py` concurrently, so the shim itself may have been in flux). The shim-free suite was 3/3 green | DECISION: a shim-free `ProductCase(unittest.TestCase)` — real tmux for the test, the entry, the adapter and the client |
| T13 | The message line REPAINTS a message ~4 times within its 750 ms display window: one mirror leaves several `tmux-bind-repeat:` occurrences in the stream; `read_until` consumes only the first painting; `read_until` on timeout discards nothing; `detach()` keeps the pid (no re-attach), `close()` is documented idempotent | after any earlier diagnostic, a silence check needs a FRESH client: `fresh_client()` = `close()` + new `PtyClient(...).attach()` |
| T14 | A reload after fixing the bad line is silent and installs the new member (`["Down", "Left", "Up"]`), readiness 1, flag unset | the README remedy is testable |

## Decisions taken for the PRP
- Tests: `ProductCase` (shim-free base, reusable by P1.M4.T2) + `FileFailureTests` ×4 + `TroubleshootingTests` ×1, appended
  after S2's `SourceTests`, before `if __name__ == "__main__":`. No product change: S2's `gate_fail` mirror already gives
  TPM users the diagnostic; S3 proves it (G12) and the file-failure semantics (G1, BR8) and documents where to look.
- README: three troubleshooting rows (the two the PRD §5 names + the file-failure row G1 asks to see documented:
  "readiness = alias usability only … Documented in README").
- Conditional cohesion fix: S2's `SourceTests.table()` (`check=True`) errors with `table beta doesn't exist` if its
  parse-error test reaches it on a real server — if that happens in the implementer's tree, the one-word fix is allowed.
