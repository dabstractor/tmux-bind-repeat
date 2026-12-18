# Research notes — P1.M1.T2.S1 (control: entry once, member repeat, nonmember delivered once)

Host: Arch Linux, `tmux 3.8a` (`/usr/bin/tmux`), Python 3.14.10, ruff 0.14.13 (`~/.local/bin`), pyflakes broken (ImportError), shellcheck + strace present. Harness state: S1–S3 complete in `tests/brharness.py` (86 tests, S1–S3 green); S4 (`Fixture`/`Keymap`/`write_declarations`/`snapshot`/`load_entrypoint`, `tests/test_fixtures.py`) in flight in parallel — two of its tests were red while this research ran.

## 1. Empirical probe (research/probe_control.py, run with `PYTHONPATH=tests`)

Inline stand-in for the S4 keymap data; bindings hand-written via `Server.run` with the argv element `"\\;"`; recorder pane; one `PtyClient`. One line per keystroke (settle loop 50 ms in the probe only; the real test uses bounded waits):

```
[alpha_beta] start trace='' pane=b'' table=root
[alpha_beta] prefix  -> trace=''   pane=b''    table=prefix  (58 ms)
[alpha_beta] a       -> trace='A'  pane=b''    table=alpha   (58 ms)   entry executed exactly once
[alpha_beta] b       -> trace='AB' pane=b''    table=alpha   (58 ms)   member repeats natively
[alpha_beta] d       -> trace='AB' pane=b'd'   table=root    (58 ms)   nonmember of alpha: fallback to root, delivered once
[alpha_beta] a       -> trace='AB' pane=b'da'  table=root    (58 ms)   plain text in root, delivered once
[alpha_beta] prefix  -> trace='AB' pane=b'da'  table=prefix  (60 ms)
[alpha_beta] d       -> trace='ABD' pane=b'da' table=beta    (59 ms)   second group entry
[second]     start trace='' pane=b'' table=root
[second]     prefix  -> trace=''   pane=b''    table=prefix  (57 ms)   prefix C-a
[second]     f       -> trace='F'  pane=b''    table=gamma   (58 ms)
[second]     g       -> trace='FG' pane=b''    table=gamma   (57 ms)
[second]     r       -> trace='FGR' pane=b''   table=root    (59 ms)   root shortcut (r -> R) fires once, no pane bytes
[second]     x       -> trace='FGR' pane=b'x'  table=root    (58 ms)   unbound nonmember delivered once
[second]     prefix  -> trace='FGR' pane=b'x'  table=prefix  (57 ms)
[second]     h       -> trace='FGRH' pane=b'x' table=delta   (58 ms)
```

Each step including the probe's 50 ms settle took ~58 ms, i.e. one `wait_table` round trip is ~8 ms: a member sequence at the 600 ms fixture interval has >450 ms margin per press. No leaked process after the run (`grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline | wc -l` → 0).

Probe pitfall (made and fixed): `d` is a member of beta but a NONmember of the current table alpha; waiting for `beta` after bare `d` times out ("client /dev/pts/N is in table 'root', never 'beta'"). The control test must wait for `root`.

## 2. CLI-boundary separator check (private server, no client attached)

```
tmux -N -S sock bind-key -T prefix -- a switch-client -T alpha ';' send-keys -K ';' refresh-client
  -> "no current client", rc 1; list-keys -T prefix: `bind-key -T prefix a switch-client -T alpha` (TRUNCATED)
tmux -N -S sock bind-key -T prefix -- a switch-client -T alpha '\;' send-keys -K '\;' refresh-client
  -> rc 0; list-keys: `bind-key -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client`
list-keys -T alpha: `bind-key -r -T alpha a set-option -ag @trace A`
show-options -gv @trace (unset) -> rc 1 "invalid option"; set-option -ag @trace A on an UNSET option -> rc 0 -> "A"
set -g @trace '' -> show-options -gv @trace rc 0 "" ; then -ag B -> "B"
```

Consequence for the test: a dispatcher bound with bare `;` is a table switch only — `prefix a` enters alpha but `@trace` stays empty. That is the behavioural assertion of the negative control (no binding-text read needed).

## 3. Decisions

- Consume S4's `Fixture.alpha_beta()` / `Fixture.second_keymap()` as data (prefix bytes, groups, markers, conf_lines, root). The item text says "root M-m marker"; the S4 contract defines the second keymap's root shortcut as `r -> R` ("markers are the key's upper-case letter"). The PRP follows the S4 contract and derives it from the fixture (`km.conf_lines` already contains `bind-key -T root r set-option -ag @trace R`).
- `@trace ''` in the item text is read as the precondition `trace() == ""`, not a conf line (the fixture conf does not set it; `-ag` on an unset option is proven to work).
- "Exactly once" is proven by counter values (`A`, not `AA`) plus the FINAL pane bytes (`b"da"` / `b"x"`: nothing else ever reached the pane). No settle windows between member presses; the single bounded "must not happen" window (0.3 s) is in the negative control only.
- Module-level, importable surface for S2 and P1.M4: `ESCAPED_SEPARATOR`, `member_argv`, `dispatcher_argv` (13 elements), `bind_control_pairs`, `ControlCase` (`start(km)` accepts any Keymap, so S2 can pass zero/other intervals).

## 4. Verified validation commands

- `ruff check tests/<file>` (0.14.13, default rules) passes on the current tests; the PRP's code sketch was ruff-checked and `ast.parse`d.
- `python3 -B -m unittest discover -s tests -p 'test_*.py'` → 86 tests in ~12.5 s (baseline).
- Leak count one-liner: `grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l` (bracket trick avoids self-match) → 0 when idle.
- Mutation dry run: `sed 's/"\\\\;"/";"/'` turns `ESCAPED_SEPARATOR = "\\;"` into `";"` (verified on the sketch) — running the mutated copy from `/tmp/brmut` with `PYTHONPATH=tests` must FAIL.
