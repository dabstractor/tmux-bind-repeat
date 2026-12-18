# P1.M3.T2.S1 research notes — scan and classify the command-alias array

Verified on tmux 3.8a, private server (`-f` pinned `default-shell /bin/sh`, empty `HOME`, `TMUX`/`TMUX_PANE` removed),
scripts and raw logs in this directory: `probe_alias_array.sh|.log`, `probe_record_scope.sh|.log`.

## 1. Verified facts (every test assertion traces to a row)

| # | Fact | Evidence |
| --- | --- | --- |
| 1 | Fresh 3.8a server: `show-options -s command-alias` prints SIX defaults at `[0]`..`[5]` (`split-pane`, `splitp`, `server-info`, `info`, `choose-window`, `choose-session`). "Empty array" is NOT the fresh state — a test must unset every listed index. On a real server FREE_INDEX is typically 6. | probe 1 |
| 2 | Listing format: `command-alias[N] value` — value tmux-quoted ONLY when it needs it (`split-pane=split-window` unquoted; `"server-info=show-messages -JT"`, `"bind-repeat=run-shell -E \"sh /p a/h.sh …\""` quoted). Never parse values from the listing; use `show-options -sv 'command-alias[N]'` (raw, rc 0, byte-identical to the stored value incl. spaces/quotes — roundtrip "same"). | probe 1 §7-10, 2 §D |
| 3 | Index extraction from the listing with `LC_ALL=C sed -nE 's/^command-alias\[([0-9]+)\] .*/\1/p'` yields `0 1 2 3 4 5 9 ` (after `tr '\n' ' '`); continuation lines of a multi-line value never start with `command-alias[` so they are ignored; a value containing `]`/`[2]` is harmless (only the prefix is parsed). | probe 1 §17, 2 §G |
| 4 | An EMPTIED array lists as the single bare line `command-alias` (no index, no value) → the sed yields no indices → FREE_INDEX 1. | probe 2 §E |
| 5 | `set -s -u command-alias` does NOT empty the array: it restores the six defaults. Unset per index (`set -s -u 'command-alias[N]'`, rc 0, also on an absent index). Index 0 is settable. | probe 1 §6/§14/§15, 2 §E2 |
| 6 | `show-options -sv 'command-alias[N]'` on an ABSENT index prints an empty line, rc 0 (not an error); an empty-valued entry is indistinguishable from an absent one by `-sv` (listing shows `[9] ''`). Both classify as "no alias" (name is empty); the index list comes from the listing. | probe 1 §3/§16, 2 §H |
| 7 | Ownership record scope: SPEC step 3 says "namespaced private **server** option". `show-options -gv @x` / `-v @x` → `invalid option: @x`, rc 1, even after `set -s @x v` — the work-item text's `-gv` is a scope mismatch. Read with `show-options -sv` (prints `v`, rc 0). An UNSET server user option → `invalid option: @x` on **stderr**, rc 1 (must be suppressed: the entry must stay silent on a first install); an empty-valued one → empty line, rc 0. | probe 2 §A-C |
| 8 | Two entries named `bind-repeat` (`[5]` helper, `[7]` `display-message second`): `tmux bind-repeat` ran the `[5]` one — tmux resolves duplicate names by LOWEST index. Still an error per SPEC ("ambiguous duplicate … preserve it and skip the file"). | probe 1 §12 |
| 9 | Alias names are case-sensitive: `Bind-Repeat` ≠ `bind-repeat` (a `Bind-Repeat=` entry ran under its own name). Exact match is the right rule; no case folding. | probe 2 §I |
| 10 | shellcheck (sh mode): `for n in $list` unquoted → no SC2086; `sed -nE`, `tr`, `case` membership idiom clean. | probe 2 §J |
| 11 | S1's DUMP pattern (`sh -c 'trap … 0; . "$0"' entry`) dot-sources the entry; the gate passes on a real 3.8a server through S2's server-side shim (delegates `show-options` to the real tmux), the scan runs, the script ends and the trap prints the globals. | S1/S2 PRPs (proven there) |

## 2. Decisions

- `scan_alias` lives in `bind_repeat.tmux` after `check_capabilities`; it is called once (so the load path is
  gate → scan → S2 marker) and leaves globals: `ALIAS_STATE`, `ALIAS_INDEX`, `ALIAS_MATCHES`, `FREE_INDEX`,
  `RECORD_ALIAS`, `RECORD_SLOT`.
- Name match: `case $raw in bind-repeat=*)` — the complete name followed by `=`; `bind-repeat-x=`, `xbind-repeat=`,
  `Bind-Repeat=`, a bare `bind-repeat` without `=` and empty values never match.
- Owned = raw value == `@_bind_repeat_alias` (read with `-sv`); no record ⇒ any `bind-repeat=` entry is `foreign`.
  A second `bind-repeat=` entry makes the state `ambiguous` whatever the first was.
- `ALIAS_INDEX` = lowest matching index ('' when none) — for `owned` this equals the recorded slot when the record
  is consistent; `ALIAS_MATCHES` lists all matching indices (S4's diagnostics). The record alone never makes `owned`.
- FREE_INDEX = lowest N ≥ 1 absent from the listing's index set (index 0 is just an occupied slot).
- Call sequence (deterministic, version-independent in shape): `show-options -s command-alias`,
  `show-options -sv @_bind_repeat_alias`, `show-options -sv @_bind_repeat_slot`, then one
  `show-options -sv command-alias[N]` per listed index in listing order. 3 + N read-only calls (9 on a fresh 3.8a).
  Every read is `2>/dev/null` (the unset-record "invalid option" line is expected on first install).
- Tests: real private server (RegistrationCase + S2's delegating shim), array state built through `srv.run`
  (unset every listed index, then set what the scenario needs), the entry dot-sourced with an EXIT-trap dump.

## 3. Spec drift to report (human-owned text; not edited here)

- Work item P1.M3.T2.S1 text says `show-options -gv @_bind_repeat_alias` — wrong scope for a server option
  (fact 7). This PRP uses `-sv`, consistent with SPEC step 3. If S2 writes the record with `set -g` instead,
  the pair must be changed together; the tests here pin `-sv`.

## 4. Hazards

- Never run the entry with the agent's own `TMUX` (names the live server). Server tests use a private brharness
  server with the shim first on PATH; direct tests only with S2's scripted shim.
- `set -s -u command-alias` looks like "clear" but restores defaults — fixtures must unset per index.
- The six defaults are a 3.8a detail: expected call sequences in tests are derived from the LIVE listing, never
  hard-coded, so the suite stays valid on other versions.
- The scan must not write anything: S1's "explicit recipe is silent" and the call-sequence oracles catch a stray
  `set`/missing `2>/dev/null` immediately.
