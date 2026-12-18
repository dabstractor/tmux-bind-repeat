# Research notes — P1.M4.T1.S2 (native prefix, user-owned root leader, prefix during repeat, copy mode, read-only client)

All facts were MEASURED on tmux 3.8a against the REAL product loaded through the README explicit recipe
(`brharness.Server.load_entrypoint("explicit", checkout, declarations=<file>)`), with `Fixture.second_keymap()`
(prefix C-a, gamma {f, g}, delta {h}, root `r` → `R`) and a `Keymap` subclass whose conf is
`set -g prefix None` + `set -g repeat-time N` + `bind-key -T root r set-option -ag @trace R` +
`bind-key -T root M-m switch-client -T prefix` (the USER-owned leader; `M-m` = bytes `b"\x1bm"`).
Probes (run from the repository root with `python3 -B`): `probe_br5.py` (P1–P6, first pass; shared helpers
`setup`, `attach_ro`, `obs`), `probe_br5b.py` (B1–B5, fresh entry per observation), `probe_br5c.py` (B6 leader
during a group, B7 copy mode), `probe_br5d.py` (D1–D4 copy mode step by step); outputs in `probe_output*.txt`.
Sequences use `repeat_ms=2000` so the "during the group" presses have a wide window; S1's 600 ms would work too
but leaves less margin after `wait_table("prefix")`.

## Facts

| # | Fact (tmux 3.8a, product) | Evidence |
| --- | --- | --- |
| R1 | Same script, native C-a: `C-a f` → `@trace 'F'`, table gamma, pane `b''`; bare `g` → `'FG'`, gamma; bare `h` (delta member) → root, pane `b'h'`, trace unchanged; bare `f` in root → pane `b'hf'`; bare `r` (root shortcut) → `'FGR'`, root; `C-a h` → `'FGRH'`, delta. Identical with the leader: `M-m f`, `g`, `h`, `f`, `r`, `M-m h` give the same trace/table/pane sequence; `show-options -gv prefix` is `None` and bare `C-a` is plain input (pane `b'hf\x01'`, table root, trace unchanged). | probe_br5.py P1/P2, probe_br5b.py B2 |
| R2 | Leader + unbound key is DISCARDED, exactly like the native prefix: `M-m` then `r` or `x` → table back to root, no marker, nothing in the pane (a 0.3 s must-not window). Leader + member (`M-m g`) enters gamma and runs G once. | B2 |
| R3 | A root shortcut works while a group is active: gamma + bare `r` → `'FR'`, root (the group ends with the nonmember). Same under the leader keymap. | B1, B2 |
| R4 | **Native prefix during an active group does NOT re-enter.** gamma + `C-a` → `client_key_table` is `prefix` momentarily, but the next key is judged at ROOT: bare `g` (member) → pane `b'g'`, trace unchanged, table root; bare `f` afterwards (in root) → pane `b'gf'`, not fired; `h` (bound in prefix as delta's entry) → pane `b'gfh'`, delta NOT entered; `f` → pane `b'gfhgf'`, not a re-entry; `r` (root shortcut) → fires once (`…R`), table root, pane unchanged. This is F7's "judged by the repeat rule, not by the prefix table" — the man-page sentence ("the next key will be looked up using key-table") does not describe this build inside a repeat window. | probe_br5.py P3, probe_br5b.py B1 |
| R5 | **A user-owned root leader DOES re-enter.** gamma + `M-m` → table `prefix` (the root binding fires from the group — unlike the native prefix, which is not a root binding); then `f` → gamma, `'FF'` (a fresh entry, executed once); `M-m` then `g` → gamma, `'…G'` (g's prefix binding fires). After `M-m` the client stays in `prefix` (0.15 s). | B6 |
| R6 | Bracketed paste `\x1b[200~g\x1b[201~` during gamma → pane `b'g'` once (brackets stripped), trace unchanged, table → ROOT (the paste ends the group). | B4 |
| R7 | Two member bytes in ONE write (`send("gg")`) are two presses, not a paste: `'…GG'`, table stays gamma, pane `b'g'` (bound keys are never assumed pasted). | B4 |
| R8 | Unicode during gamma: `é` → pane `b'\xc3\xa9'`, `€` → `b'\xe2\x82\xac'` (LANG=C: the raw UTF-8 bytes), trace unchanged, table → root. A bracketed paste containing `\x01f` from root → pane `b'…\x01f'`, trace unchanged: no prefix inside a paste. | B4, probe_br5.py P4 |
| R9 | `bind-repeat v view 'copy-mode'`: `C-a v` → pane_in_mode `1`, client table stays `view` (NOT `copy-mode`), trace `''`. | B3, B7, D1 |
| R10 | In that state a bare member `f` (or `h`) → not fired (trace unchanged), the group ends (table root), pane_in_mode still `1`. | B7, D2, D4 |
| R11 | `q` with the client in ROOT exits copy mode (pane_in_mode `0`); the next `q` is plain text (pane `b'q'`); `C-a f` then works (`'F'`). | D2, D4 |
| R12 | `q` pressed AT ONCE after `v` (client still in `view`) is a NONMEMBER of view: it ends the group (table root) but copy mode STAYS active; a second `q` (now in root) exits it. | D1, D4 |
| R13 | `Escape` between keys swallows the following key (`escape-time` 500 ms: `q` arrives as `M-q`) — a harness artifact, never use Escape in these tests. | D3 |
| R14 | Read-only client (`attach-session -r`): `C-a` → table `prefix` (switch-client works); `f` → `send-keys -K` fails: the client's terminal shows `Client is read-only`, nothing runs (trace `''`, pane `b''`), table back to root; the next key `g` produces no second error; `C-a f` again → the same error again (the client recovered). A writable client's `C-a f` → `'F'` works while the read-only one is attached; its `g` changes nothing. `list-clients -F '#{client_readonly}'` → `1`. | probe_br5.py P6, B5 |

## Decisions

- S2 APPENDS to `tests/test_input.py` (S1's module): imports `fcntl, pty, struct, termios`; constants `LEADER`,
  `BRACKETED_PASTE`, `WIDE_MS`, `PANE_MODE`; `RootLeaderKeymap` (a `brharness.Keymap` subclass whose `conf_lines`
  sets `prefix None` and binds the user-owned leader — the frozen fixture cannot express it); `ReadOnlyPtyClient`
  (a `brharness.PtyClient` subclass whose `attach()` repeats the frozen fork with `-r`: the harness has no flag);
  `LeaderCase(ProductCase)` with the BR5 helpers; four test classes (7 tests → 11 with S1's 4).
- `tests/brharness.py` stays FROZEN (md5 `acbb3dbe685c8906cfe919110b13e748`); S1's `ProductCase` is used as is
  (`load()` takes any object with `.conf_lines`/`.declarations`; `enter()` uses `self.km.prefix`).
- The README paragraph (Mode A) goes after "**Declaration rules.**" and before the link bullets; it states the
  measured re-entry difference (R4 vs R5), the discard rule (R2), the read-only limit (R14, G19) and the Tubular
  note (G20). PRD.md/SPEC.md are not edited; the item's hypothesis "the next key is looked up in prefix" is
  contradicted by R4 and the README documents the measured behavior instead.
- Every "during the group" press sends the next key immediately after `wait_table("prefix")`; must-not windows are
  `assertFalse(wait_until(...))`; no `time.sleep`, no Escape.

## References

- tmux(1) `switch-client -T`, `send-keys -K`, `copy-mode` (emacs `q` = `send-keys -X cancel`), `attach-session -r`,
  `assume-paste-time` ("bound keys are never assumed to be pasted"), `escape-time` —
  https://man.openbsd.org/tmux.1#switch-client, https://man.openbsd.org/tmux.1#send-keys,
  https://man.openbsd.org/tmux.1#attach-session, https://man.openbsd.org/tmux.1#assume-paste-time
- SPEC "Input and lifetime model" rows "New prefix, copy mode, …" and the root-leader sentence; PRD BR5, §4
  boundaries ("No … copy-mode integration in v1"); architecture/spec_gaps.md G19 (read-only), G20 (Tubular),
  G15 (paste/Unicode: assert bytes, not decoding).
