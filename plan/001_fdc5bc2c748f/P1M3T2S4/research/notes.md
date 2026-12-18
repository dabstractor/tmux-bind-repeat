# P1.M3.T2.S4 research notes — reload idempotence, foreign and changed alias handling

Probe: `python3 -B plan/001_fdc5bc2c748f/P1M3T2S4/research/probe_reload.py` (log: `probe_reload.log`). Disposable
brharness server, tmux 3.8a. Facts, each tied to a decision:

| # | Fact (probed) | Decision it backs |
| --- | --- | --- |
| P1 | `show-options -s command-alias` lists indices in ascending order whatever the set order; a fresh 3.8a server ships default aliases at `[0]`..`[5]` | `ALIAS_MATCHES` is ascending, so the ambiguous message lists slots in array order; `ScanCase.reset()` (unsets every index) is what makes slot 1 the free slot — a second server must be `reset()` too before `free == "1"` is asserted |
| P2 | `Server.snapshot()` (keys = `list-keys`, aliases, `show-options -g`) is byte-stable across reads; 308 `bind-key` lines, 3 headers | the BR7 oracle: the full snapshot after load 1 must equal the snapshot after loads 2 and 3 |
| P3 | setting `command-alias[1]` to a new value keeps index 1; `-sv` reads the new value | "changed" is detected at the recorded slot; no index churn to reason about |
| P4 | the record pair survives an in-place alias change untouched | after a `changed` refusal the record must still read `(value, slot)` — restoring the value makes the next load `owned` |
| P5 | `snapshot("keys", "options")` is byte-identical across an alias change; the full snapshot differs only in the aliases section | "unrelated bindings/options byte-for-byte" = full `snapshot()` equality around a load/refusal (aliases are scripted by the fixture before the snapshot) |
| P6 | `set-option -s -u @bind-repeat-ready` succeeds twice (0, 0) | `clear_ready` on the `changed` path is safe when readiness is already unset (S3's probe, re-confirmed) |
| P7 | plain `list-keys` covers root, prefix, copy-mode, copy-mode-vi, move… | the "keys" section really is the whole keymap (P1.M1.T1.S4's snapshot design) |
| P8 | index 0 is a normal array index | S1's `[0-9]+` index regex and FREE_INDEX from 1 are consistent; nothing to change |

## Classification after this item (SPEC step 3, G9)

| State | Evidence in the array + record | Action |
| --- | --- | --- |
| `none` | no `bind-repeat=` entry | claim `FREE_INDEX` (S2/S3) |
| `owned` | entry == `@_bind_repeat_alias`, slot recorded | unchanged: reads only; stale (≠ this checkout's value): rewrite in place (S3) |
| `changed` (NEW) | S1 said `foreign`, but the entry sits at `RECORD_SLOT` and `RECORD_ALIAS` is nonempty | `clear_ready` + `gate_fail` naming the slot; array and record preserved; never `write_alias`, never `FREE_INDEX` |
| `foreign` | a `bind-repeat=` entry that is not the recorded one (no record, half record, or record pointing elsewhere) | `clear_ready` + `gate_fail` naming the slot (text now carries `command-alias[N]`) |
| `ambiguous` | two or more `bind-repeat=` entries, whatever the record says | `clear_ready` + `gate_fail` naming every slot in `ALIAS_MATCHES` |

"Stale" (S3: entry == record, this checkout moved) and "changed" (this item: entry ≠ record) are different facts; the
PRP spells the difference out because the word "changed" invites confusing the two.

## Messages (BR8: location + remedy, never the alias value — it is command text)

- FOREIGN: `tmux-bind-repeat: command alias bind-repeat at command-alias[N] was not installed by this checkout (it does not match the ownership record); remove it or rename yours`
- AMBIGUOUS: `tmux-bind-repeat: command alias bind-repeat is declared more than once (at command-alias[2] and command-alias[4]); tmux would run only the lowest; remove every entry but one, then reload`
- CHANGED: `tmux-bind-repeat: the command alias at command-alias[N] changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload`

## Second server

`RegistrationCase.install_shim` bakes `self.ws.socket_path` into the shim. Two servers from one checkout therefore need
the shim rewritten per server: `ReloadTests.second_server()` creates a second `Workspace`/`Server`, swaps `self.ws`/
`self.srv` to it and reinstalls the shim (same checkout `self.checkout`, same log); `first_server()` swaps back. `scan()`,
`reset()`, `raw_values()`, `record()`, `ready()` all resolve `self.ws`/`self.srv` at call time, so they follow the swap.

## Not touched here

- S3's simultaneous-reload test (`ReadyTests.test_two_simultaneous_loads_leave_one_entry_one_slot_and_readiness`) is the
  "simultaneous reload" evidence row; this item does not duplicate it.
- `owned` with `RECORD_SLOT ≠ ALIAS_INDEX` (the user moved our intact entry to another index): S1/S3 classify it `owned`
  and keep it where it is; the recorded slot stays stale. Pre-existing behaviour; reported as drift, not changed here
  (S3's oracle forbids extra writes on a healthy reload).
- README: the item says DOCS none, but the stderr texts change → P1.M5.T3.S1 must document the three refusal lines.
