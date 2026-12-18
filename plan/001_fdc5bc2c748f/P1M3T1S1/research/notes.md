# P1.M3.T1.S1 research notes — entry-point context resolution

Probe: `env -u TMUX python3 -B plan/001_fdc5bc2c748f/P1M3T1S1/research/probe_context.py` (private
`brharness` servers only; `entry_draft.sh` is the pre-verified script). Host: tmux 3.8a, `/bin/sh -> bash`,
Python 3.14, shellcheck present, no dash. The agent itself runs inside the live server
(`TMUX=/tmp/tmux-1000/default,…`): every probe used `env -u TMUX` and a whitelisted `ws.env`.

## 1. Verified facts (tmux 3.8a)

| # | Fact | Evidence |
| --- | --- | --- |
| 1 | A `run-shell` job gets `TMUX=<socket>,<pid>,0`; the socket equals the server's `-S` path byte for byte | probe §5: job `TMUX=/tmp/brharness-pimjdk71/s.sock,1569146,0` |
| 2 | A `tmux` shim first on the **server's** PATH intercepts every `tmux` a job (TPM mimic, entry) calls — including a default-server call (`display-message -p default-server` with no `-S`) → the shim log is the "never a default server" oracle and the safety net against the live server | probe §5 shim log |
| 3 | `run-shell '<entry>'` executes the file through `/bin/sh` → needs exec bit + shebang (else 126 → `HarnessError`); the TPM mimic runs `"$tmux_file" >/dev/null 2>&1` (126 swallowed) | brharness `load_entrypoint`, test_fixtures |
| 4 | `source-file <a /bin/sh program>` fails (rc 1), installs nothing, makes zero tmux calls: tmux parses it as configuration (`set -u`, `X=y` are unknown commands) | probe §5 `source-file rc=1` |
| 5 | `CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P` works from a spaced path, from any cwd, and resolves a directory symlink to the physical target | probe §3 |
| 6 | `${TMUX%%,*}` + `#`/`%%` chain classifies every malformed triple (table below); `case` patterns cannot express "exactly two commas" (`*` matches commas too — my first attempt wrongly accepted `abc`) | probe §1 |
| 7 | An EXIT trap (`trap '…' 0`) fires after a dot-sourced script calls `exit 1` → the dump/probe pattern survives later subtasks' fail-closed exits | probe §4 |
| 8 | `tmux -N -S /nonexistent -V` prints the version, rc 0 (S2 may query the version through `t`) | probe §6 |
| 9 | `ws.checkout()` copies the working tree with `copy2` (exec bit survives) into `<root>/check out dir`; `load_entrypoint` needs the entry at `<checkout>/bind_repeat.tmux` | brharness |
| 10 | `Workspace` overrides are PATH/LANG/TERM/SHELL only, so a job cannot carry `TMUX_SHIM_LOG`: a server-side shim must bake its log path in (direct-execution tests can reuse `test_adapter.SHIM`/`AdapterCase`) | brharness `OVERRIDABLE` |

TMUX classification (message chosen): unset/`''` → UNSET; `,` `,1,0` `abc` `abc,1` `abc,1,` `a,,0` `a,b,c,d` → MALFORMED;
`abc,1,0` and `/tmp/a b/s.sock,603788,0` → accepted (exit 0, silent, zero calls at S1).

## 2. Design decisions

- `TMUX_BIN=tmux` (PATH lookup at call time, exactly like `scripts/bind-repeat.sh`): the harness shims PATH; no env knob.
- `PLUGIN_DIR` is *proven* by `scripts/bind-repeat.sh` being present (fail closed naming the directory) — gives the
  variable a use at S1 (shellcheck SC2034), a real fail-closed path, and what T2.S2 needs anyway.
- Resolution tests use the EXIT-trap dump (`. "$0"`, then `t display-message -p probe` inside the trap) — robust against
  S2+ adding fail-closed exits after `t()` is defined; the `t` call proves the `-N -S "$SOCKET"` shape behaviourally.
- Server-side tests assert only permanent invariants (keys unchanged = BR1, silence on success, every call targets the
  invoking socket); at S1 the entry makes zero tmux calls — S2's gate makes that invariant non-vacuous.
- Two diagnostics: the item's verbatim UNSET line for unset/empty; a MALFORMED variant otherwise (BR8 precision).

## 3. Hazards
- Never pass `os.environ` to the entry: the agent's `TMUX` names the live server (my probe leaked it once — harmless
  there, fatal in a test). Build env from `ws.env` / `AdapterCase.env`.
- `%-formatting` Python strings that contain `${TMUX%%,*}` collapses `%%` (test_fixtures warning) — concatenate.
- Do not create any other root-level `*.tmux`; drafts live under `research/`.
