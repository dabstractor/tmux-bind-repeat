# Research notes — P1.M4.T1.S3 (tests/test_input.py: table name verbatim in a synthetic status line, BR6)

All facts below were MEASURED on tmux 3.8a against the REAL product loaded through the README explicit recipe
(`Server.start_recorder(conf)` + `Server.load_entrypoint("explicit", checkout, declarations=<file>)`, the same
steps as `ProductCase.load`). Probe: `probe_status.py`, log: `probe_status.log` (run from the repository root with
`PATH=/usr/bin:/bin LANG=C python3 -B plan/001_fdc5bc2c748f/P1M4T1S3/research/probe_status.py`).

Fixture: `Fixture.alpha_beta(repeat_ms=600)` (alpha {a, b}, beta {d}, prefix C-b) plus the conf lines
`set -g status-format[0] '[#{client_key_table}]'`, `set -g @tubular_tables ' alpha:resize'`,
`set -g @tubular_alpha_color '#ffa066'`. The pane is the harness raw recorder (no output of its own), so the
client's PTY byte stream carries nothing but status-line redraws. No theme, no Tubular (inert text, BR9).

## Facts

| # | Fact | Evidence |
| --- | --- | --- |
| R1 | On attach the status row is written whole and at once: `…\x1b[30m\x1b[42m\r\n[root]` (+0 ms). `read_until(b"[root]")` matches verbatim. | probe_status.log |
| R2 | Entry `prefix a` → the redraw shows `[alpha]` **1 ms** after the member key (`read_until(b"[alpha]")`); `tables()[client] == 'alpha'`. The text is contiguous in the bytes (one styled run); the default `status-style` colours (`\x1b[30m\x1b[42m`) are tmux's, not asserted. | probe_status.log |
| R3 | Native timeout (no key): the redraw shows `[root` … (written as `\x1b[24d[root]`, VPA to row 24 then the text) **602 ms** after the entry press with repeat-time 600. The table reads `root` at once. | probe_status.log |
| R4 | The redraw on table change is EVENT-DRIVEN, not periodic: identical +602/+603 ms with `status-interval` 15 (default) and 0. The test does not touch `status-interval`. | probe_status.log |
| R5 | After the expiry redraw the stream is silent for 0.5 s (a periodic redraw of unchanged content writes nothing). | probe_status.log |
| R6 | Early exit through the nonmember `d` inside alpha: `[root` **0 ms** after the key, table `root`, the pane recorder holds `b'd'` (delivered once). | probe_status.log |
| R7 | `Server.snapshot("options")` (`show-options -g`) is BYTE-IDENTICAL before and after the product load (both directions: nothing added, nothing removed) and again after entry + expiry + early exit, except the fixture's own `@trace` line (the member commands append to it with `set-option -ag`). The plugin's bookkeeping options are server-scoped (`set-option -s`), so `-g` never shows them. | probe_status.log |
| R8 | The seeded inert options survive verbatim; `show-options -g` prints them tmux-quoted and sorted: `@tubular_alpha_color "#ffa066"`, `@tubular_tables " alpha:resize"` (leading space INSIDE the quotes). `show-options -gv status-format[0]` → `[#{client_key_table}]` after the sequence (no restyling). | probe_status.log |
| R9 | `read_until(pattern, timeout)` CONSUMES the bytes up to and including the match (later bytes stay buffered) and raises `HarnessError` on timeout — a positive assertion must catch it to fail with a message. | brharness.py 698–704, S2 gotcha |
| R10 | `Keymap.conf_lines` is a METHOD (brharness.py 926); S2's `RootLeaderKeymap` (test_input.py 269–284) overrides it to add conf lines — the same hook fits a status-line keymap. `Fixture.alpha_beta` builds `Keymap("alpha_beta", b"\x02", {"alpha": "ab", "beta": "d"}, {}, repeat_ms, initial_ms)` (brharness.py 957–959). | brharness.py, test_input.py |
| R11 | `ProductCase.load` starts the server, writes the declarations and runs the product in one method; `Server.snapshot` needs a running server, so an options bracket AROUND the load cannot be done from a subclass without spelling the steps out (the server cannot be started twice). | test_input.py 50–62 |
| R12 | `tests/test_input.py` today: imports fcntl/os/pty/struct/termios/unittest/brharness (13–20; S2's work, already in the tree), `ProductCase` 38–143, S1 classes 144–268, S2 classes 269–555, `if __name__ == "__main__": unittest.main()` at 556. `time` is NOT imported yet. | grep -n |

## Decisions

- One new class `StatusLineTableTests(ProductCase)` + one small `StatusLineKeymap(brharness.Keymap)` in
  `tests/test_input.py`, appended right before `if __name__ == "__main__":` (after S2's block, whatever it holds
  when this item starts; S2 is implemented in parallel — never reformat or reorder existing code).
- Two tests: the three rendered states (entry, timeout, early exit) in one; the options bracket in the other —
  every acceptance criterion has a test that can fail alone.
- The expiry elapsed time is measured from BEFORE the member key is sent (`time.monotonic()` taken before
  `press(client, b"a", "alpha")`), never after `wait_table` returned: the poll may land a few ms late and an
  "at least repeat-time" assertion taken after it would be flaky.
- No `status-interval` change, no theme, no Tubular install: the fixture adds exactly one format line and two
  inert options; everything else is the product's native behaviour.
- README.md: expand the existing one-sentence Tubular mention (line 40) in place with the PRD §5 snippet and the
  ordering note; append-only edit (the release rewrite is P1.M5.T3.S1's).

## References

- tmux(1) `status-format`, `status-style`, format variable `client_key_table`, `switch-client -T` —
  https://man.openbsd.org/tmux.1#status-format, https://man.openbsd.org/tmux.1#FORMATS,
  https://man.openbsd.org/tmux.1#switch-client
- PRD.md §3 BR6, §5 (Tubular snippet and ordering note) — plan/001_fdc5bc2c748f/prd_snapshot.md
- architecture/spec_gaps.md G20 (Tubular replaces the prefix mechanism and names leader tables after styles)
- Tubular README (not fetched during this research; the PRD §5 text is authoritative for the snippet):
  https://github.com/dabstractor/tubular-tmux
- S1 facts F2/F7/F11 (client_key_table is per client; every entry starts from root; @trace is global) —
  plan/001_fdc5bc2c748f/P1M4T1S1/research/notes.md
