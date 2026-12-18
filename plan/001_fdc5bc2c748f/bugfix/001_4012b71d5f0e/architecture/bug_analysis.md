# Bug analysis and fix contracts — BUG-001..003 (bugfix 001_4012b71d5f0e)

Companion to system_context.md (code map, harness patterns, sequencing), external_deps.md (platform facts) and
spec_gaps.md (human-owned documents). Every PRD claim is a verified fact (project AGENTS.md); nothing below re-runs the
bug hunt. TDD is implied for every subtask (failing test → implementation → green).

## BUG-001 — plugin-path gate misses tmux's `#()` format (PRD h3.0; P1.M1.T1.S1)

- **Where:** `bind_repeat.tmux` ~151-153 — `if LC_ALL=C printf '%s\n' "$HELPER" | LC_ALL=C grep -q -e '[$][A-Za-z_0-9{]' -e '#{' ; then gate_fail …`;
  the hazard comment above it (~140-146); README troubleshooting row
  `` `tmux-bind-repeat: plugin path '…' contains a single quote` (or a line break, or `$NAME`, `${NAME}` or `#{`) `` (~line 150).
- **Root cause:** the gate enumerates what tmux rewrites in the alias value (`$NAME`/`${NAME}` at parse time, `#{…}` at
  invocation) but not `#(cmd)`, the process-substitution format tmux expands in the alias's run-shell argument when the
  alias runs. A checkout under `/x#(cmd)y/` registers (rc 0, alias written, `@bind-repeat-ready=1`); every later
  declaration runs `cmd` and then cannot find the helper (declaration refused, nothing bound).
- **Contract:** refuse `#(` exactly like `#{` (a third `-e '#('` or the bracket expression `#[({]` in the same grep),
  before any write; message becomes
  `plugin path '$PLUGIN_DIR' contains '$NAME', '${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout`;
  comment states the invocation-time hazard. Do NOT widen to "any `#`": `tag #1;x` installs byte for byte and runs
  (tests/test_registration.py ~747) and SPEC step 4 asks for hash coverage.
- **Tests:** `WriteTests.test_a_dollar_tmux_would_expand_is_refused_before_any_write_and_other_dollars_stay_literal`
  names tuple (~755) += `pay#(x)` (message, call sequence `gate_calls + scan_calls + mirror`, listing unchanged);
  real-server `ProductCase` regression: checkout under `px#(touch <private tmp>/MARKER)y`, loaded through both recipes
  → refusal on stderr and in the message line, readiness unset, no `bind-repeat` alias, no table, MARKER absent.
- **Docs:** README row above (+ `#(`). SPEC step 4 gap → spec_gaps.md item 2.

## BUG-002 — version floor misreads `tmux openbsd-7.6` (PRD h3.1; P1.M1.T2.S1)

- **Where:** `bind_repeat.tmux` 70-82 — `gate_major`/`gate_minor` from the first `N.M` anywhere
  (`sed -E 's/^[^0-9]*([0-9]+)\..*$/\1/'` and the minor twin), `gate_reported=${gate_version#tmux }`.
- **Root cause:** `^[^0-9]*` swallows any non-digit prefix, so a foreign scheme is read as (7, 6) ≥ (3, 8) and the server
  is later refused by a capability probe with a misleading message instead of the documented floor message.
- **Contract:** anchored parse `^(tmux )?(next-)?MAJOR.MINOR` + any suffix (keeps `3.8`, `3.8a`, `3.9`, `3.10`, `4.0`,
  `next-3.9`, and their `tmux `-prefixed spellings; integer-tuple comparison, never a float). No `MAJOR.MINOR` at all →
  the existing `cannot determine the tmux version (tmux -V printed '…')` message. `MAJOR.MINOR` behind any other prefix
  (`openbsd-`, `TMUX `, `foo `) → `tmux <reported> is not supported (need >= 3.8)` with `<reported>` = output minus an
  optional leading `tmux `. Refuse before the probes and before any write — call sequence identical to the 3.4 refusal
  (`GUARD_READ`, `-V`, `display-message -l`). POSIX sh + `LC_ALL=C` sed/case only.
- **Decision:** PRD h2.5 allows "not supported" or "cannot determine"; chosen **"not supported"** because the PRD
  description asks for the floor to refuse the scheme with the documented message, and README/SPEC document that text.
  Switching to "cannot determine" is a one-line change in the same branch if the human prefers it.
- **Tests:** `GateTests` — subTests for `openbsd-7.6`, `tmux openbsd-7.6`, `foo-3.9` → `VERSION % reported` + the 3-call
  sequence; the passing tuple and the "cannot determine" cases stay green. `GateLoadTests` — an
  `install_shim("openbsd-7.6")` leg mirroring `test_an_older_tmux_answer_refuses_on_a_real_server_and_binds_nothing`
  (both recipes, `self.keys()` unchanged). Check `AdapterCase.install_shim` / `GATE_SHIM` for whether the shim prints
  the `tmux ` prefix; the scripted test covers both spellings.
- **Docs:** README row for the "not supported" message and the "Why tmux 3.8a." paragraph. SPEC step 2 gap → spec_gaps.md item 3.

## BUG-003 — removal recipe no-ops for the supported `;` key (PRD h3.2; P1.M1.T3.S1)

- **Where:** README.md 187-193 ("Remove one key": `unbind-key -q -T resize-repeat Left` / `unbind-key -q -T prefix Left`),
  the "Group remains after editing" troubleshooting row (~145), the adapter's own escaping
  `';') KEY_ARG='\;'` (scripts/bind-repeat.sh 72-74). README line 104 admits "a quoted `;`" as a KEY.
- **Root cause:** the README never states the tmux-CLI escaping the adapter relies on. A bare `;` argument is a command
  separator, so `tmux unbind-key -q -T semi ';'` (the shell strips the quotes) exits 0 silently and leaves the binding
  and its table; `'\;'` removes both.
- **Contract (docs-only):** README states that a `;` key is written `\;` (quoted `'\;'` in a shell) in BOTH unbind-key
  calls, with the reason (separator, `-q` hides the no-op); the troubleshooting row gains a pointer AFTER the substring
  `TroubleshootingTests` line ~1381 pins. SPEC "Reload and removal" has the same gap → human-owned (spec_gaps.md item 1).
- **Tests:** README assertion that the section contains `'\;'` for both calls; real-server proof beside the existing `;`
  fixture (~1723-1745, ~2008): bare `;` argv → rc 0 and the binding stays; `'\;'` → binding and table gone (member and
  prefix).
- **Adjacent, out of PRD scope:** the dispatcher-failure remedy in `bind_dispatcher` prints `'$KEY'` un-escaped; for `;`
  it pastes as the same silent no-op (tests/test_dispatcher.py:45-47 pin the text). Follow-up, not a task here.
