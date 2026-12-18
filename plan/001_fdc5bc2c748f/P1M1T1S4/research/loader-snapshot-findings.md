# P1.M1.T1.S4 research notes — fixtures, keymap snapshots, product loaders

Host: tmux 3.8a (`/usr/bin/tmux`), Python 3.14.10, `/bin/sh -> bash` (Debian). Every row below was
probed against the landed `tests/brharness.py` (S1+S2) from `/tmp` with `python3 -B`.

## Verified facts (tmux 3.8a)

| # | Fact | Evidence |
| --- | --- | --- |
| 1 | `list-keys` (no `-T`) prints **all** tables incl. `-T root` as whitespace-aligned `bind-key    -T table    key ...` lines (308 lines on a fresh 3.8a server) | probe |
| 2 | `list-keys`, `show-options -s command-alias`, `show-options -g` are **byte-identical on two fresh servers** with the same conf and stable across repeated calls → snapshot() is deterministic | probe (True/True) |
| 3 | A fresh server already has **default command aliases** (`command-alias[0] split-pane=split-window`, `[2] "server-info=show-messages -JT"`, …). `show-options -s command-alias` is never empty; values are tmux-quoted (`show-options -sv 'command-alias[N]'` gives the raw value) | probe |
| 4 | `set -g prefix C-a` does **not** change `list-keys`; it shows in `show-options -g` (`prefix C-a`) → a snapshot must include `show-options -g` to see prefix changes | probe |
| 5 | `set-option -s command-alias[81] name=value` from a job works (rc 0); `show-options -sv command-alias[81]` is rc 0 **even when the slot is empty** (prints `''`) — never use its rc as "is set" | probe |
| 6 | `run-shell '<shlex-quoted path with spaces>'` (one argv element through `Server.run`) executes the file under the server's `/bin/sh`: 5 ms, **synchronous** (effects visible when `run()` returns). Job env: `TMUX=<socket>,<pid>,<n>`, `PWD=<workspace root>` (the session cwd), the server's whitelisted env (`HOME=<ws>/home`, `PATH=/usr/bin:/bin`) | probe (`ARGC=0`, `PWD=/tmp/brharness-…`) |
| 7 | A synchronous `run-shell` from a command-line client: the job's **stdout is captured in the client's stdout** (`cp.stdout == 'VIEW-MODE-TEXT'`), and the job's **exit status becomes the client's exit status** (`exit 3` → `tmux exited 3` → `HarnessError` under `check=True`). Non-executable file → rc 126. | probe |
| 8 | TPM mimic (`for f in "$@"; do "$f" >/dev/null 2>&1; done`, `#!/bin/sh`, 0755) executes a checkout entry at `<ws>/check out dir/bind_repeat.tmux` (spaces) → works. Output is discarded; with a trailing `exit 0` the exit status is swallowed too (TPM's own script exits 0 regardless of plugin failures). | probe |
| 9 | `${TMUX%%,*}` yields the socket path (`/tmp/brharness-…/s.sock`) inside the job. **Python probe gotcha:** `%`-formatting the stub text turns `%%` into `%` (`${TMUX%,*}` → wrong); build stubs by concatenation/replace, never `%`. | probe (bug found and fixed) |
| 10 | **Separate parse**: after a `run-shell` entry point registered `command-alias[81] stub-repeat=set-option -ag @trace S`, `tmux -N -S sock source-file <declarations>` with the single line `stub-repeat` → rc 0, `@trace == S`. | probe |
| 11 | **Why not inline**: on a fresh server, `source-file` of a conf whose line 1 is the `run-shell` and line 2 `stub-repeat` → rc 1, stdout `…/bad.conf:2: unknown command: stub-repeat` (stderr empty). Sourcing the same file again once the alias exists → rc 0 (works "on reload"). Whether line 1 executed during the failed parse was NOT determined (the first probe was contaminated) — leave to P1.M3.T3.S3. | probe |
| 12 | `source-file` of a missing file → rc 1, stderr `No such file or directory: <path>`; unknown command → rc 1 with `<file>:<line>: unknown command: X` on **stdout**. `Server.run(..., check=True)` turns both into `HarnessError`. | probe |
| 13 | The SPEC declarations are valid tmux syntax: through a stub alias `bind-repeat=run-shell -b 'echo "#{1}\|#{2}\|#{3}\|#{q:3}" >> log'`, `source-file` of the three SPEC lines produced `a\|alpha\|set-option -ag @trace A\|set-option\ -ag\ @trace\ A` etc. — KEY, TABLE, COMMAND arrive as three arguments, COMMAND as ONE (quoted) argument; `#{q:3}` shell-escapes it. `run-shell -b` is asynchronous → `wait_until` on the log (3 lines, < 5 s). | probe |
| 14 | Default keymap/options/alias snapshot contains none of `alpha`, `beta`, `gamma`, `delta`, `bind-repeat`, `@trace`, `stub` → a baseline "no accidental binds" comparison is meaningful. `set -g initial-repeat-time 600` + `set -g repeat-time 600` are accepted as session options. | probe |
| 15 | `set -g @plugin 'dabstractor/tmux-bind-repeat'` is an ordinary user option; harmless in isolation (the mimic ignores it). | probe |

## TPM reference (local clone, read-only)

`~/.tmux/plugins/tpm/scripts/source_plugins.sh`:

```sh
silently_source_all_tmux_files() {
	local plugin_path="$1"
	local plugin_tmux_files="$plugin_path*.tmux"
	if plugin_dir_exists "$plugin_path"; then
		for tmux_file in $plugin_tmux_files; do
			[ -f "$tmux_file" ] || continue
			$tmux_file >/dev/null 2>&1
		done
	fi
}
```

Contract copied by the harness mimic: entry files are **executed** (need `#!/bin/sh` + exec bit), stdout
and stderr discarded, a missing file is skipped silently. TPM's unquoted `$tmux_file` cannot carry a
path with spaces — the harness mimic takes the exact entry path as an argument (we test *our* product's
handling of spaces, not TPM's glob).

## Design decisions

- Intervals/prefix/root shortcut live in `Keymap.conf_lines` (server conf), `bind-repeat` lines in
  `Keymap.declarations` (the declarations file) — the hand-written control pair (P1.M1.T2) reuses the
  conf lines without any declarations file.
- `Server.snapshot(*sections)` = `keys` (`list-keys`) + `aliases` (`show-options -s command-alias`) +
  `options` (`show-options -g`), each with a `# <command>` header; the product legitimately adds an
  alias and options, so "no declarations ⇒ no key change" compares `snapshot("keys")` only.
- `load_entrypoint(recipe, checkout, *, declarations=None)`: `tpm` = `@plugin`, `@bind-repeat-file`
  (if given), `run-shell '<ws>/tpm_fixture.sh' '<entry>'`; `explicit` = `run-shell '<entry>'` then
  `source-file <declarations>` as a separate `Server.run`. Returns the run-shell stdout/paths.
- Stubs are written into the **workspace copy** of the repo (`Workspace.checkout()` →
  `<ws>/check out dir/`), never into `REPO_ROOT` (TPM would execute any root-level `*.tmux`).
- The loader pre-checks only that the entry file exists; the exec bit is left to the recipes so tests
  can show: explicit → rc 126 refusal, tpm → silent no-op.
