---
name: "PRP P1.M2.T2.S2 — Prefix dispatcher with escaped separators and partial-failure reporting (scripts/bind-repeat.sh, tests/test_dispatcher.py, README)"
description: |
Appends `bind_dispatcher` to `scripts/bind-repeat.sh` (POSIX sh, `set -u`) right after P1.M2.T2.S1's `bind_member`,
installing the NON-repeatable prefix entry point with ONE argv command list
`tmux -N -S "$SOCKET" bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" '\;' send-keys -K '\;' refresh-client`
(the two separators are the argv element `\;` — a bare `;` truncates the binding and executes the rest at once:
verified `no current client`, exit 1) and proving it with `tmux -N -S "$SOCKET" list-keys -1 -T prefix -- "$KEY_ARG"`.
A failure after the member is installed is reported as the precise partial change —
`group binding for KEY 'K' installed in TABLE 'T'; prefix dispatcher failed (tmux exit N): <tmux msg>` — with the
exact remedy `undo it with: tmux unbind-key -q -T 'T' 'K'; …` (never unbinds itself, never touches `prefix`).
Creates `tests/test_dispatcher.py` (unittest, stdlib only: 6 shim tests pinning the exact 16-element argv incl.
`--` and the two literal `\;`, the partial-failure wording and call order; 4 private-server tests via `brharness`
pinning what 3.8a lists — `bind-key  -T prefix Left switch-client -T alpha \; send-keys -K \; refresh-client` with
TWO spaces — replacement, `-`/`;` keys, and a PTY proof: entry runs COMMAND once, the client table becomes TABLE, a
second member repeats, nothing reaches the pane). Relaxes three exact-argv assertions in S1's `tests/test_member.py`
and one in `tests/test_table.py`. Adds the README troubleshooting row "Prefix does the old thing".
---

## Goal

**Feature Goal**: after `bind_member` installed `TABLE[KEY] -> COMMAND` (P1.M2.T2.S1), install the second half of
the native pair — `prefix[KEY] -> switch-client -T TABLE ; send-keys -K ; refresh-client` (no `-r`) — as ONE
command list whose separators are the argv element `\;`, prove it is listed, and turn any tmux failure at this
step into one BR8 diagnostic that states exactly what the server now contains (the group binding IS installed) and
how to undo it. On success print nothing (run-shell shows helper output, system_context §4).

**Deliverable**: MODIFY `scripts/bind-repeat.sh` (replace S1's trailing marker comment with the `bind_dispatcher`
block below — byte-exact); CREATE `tests/test_dispatcher.py` (10 tests: `DispatcherBindingTests(AdapterCase)` with
a shim that fails the dispatcher call on demand, `DispatcherOnServerTests` on a private `brharness` server incl. one
PTY test); MODIFY `tests/test_member.py` (three assertions), `tests/test_table.py` (one assertion); MODIFY
`README.md` (one troubleshooting row under the existing table).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_dispatcher.py' -v` → `Ran 10 tests … OK`
three times; `test_member.py` `Ran 9 OK`, `test_table.py` `Ran 8 OK`, `test_adapter.py` `Ran 9 OK`,
`test_key.py` `Ran 6 OK`; full suite green from the repo root; `shellcheck scripts/bind-repeat.sh` clean; bashism
grep → 0; `ruff check` clean on the test files; `sh scripts/bind-repeat.sh s/tmp/x.sock kLeft talpha 'cresize-pane -L 2' x`
against a live private server prints nothing and `list-keys -1 -T prefix -- Left` prints
`bind-key  -T prefix Left switch-client -T alpha \; send-keys -K \; refresh-client`; `git status --porcelain |
grep -v '^.. plan/'` shows exactly ` M scripts/bind-repeat.sh`, ` M tests/test_member.py`, ` M tests/test_table.py`,
` M README.md`, `?? tests/test_dispatcher.py` (plus S1's own uncommitted files only if S1 has not been committed —
then STOP, see Task 0).

## User Persona

**Target User**: the implementing agent; then P1.M2.T2.S3 (reload/replacement/collision — relies on native
replacement of `prefix[KEY]` and on the member/dispatcher ordering), every P1.M4 test (`test_input.py` presses the
real entry point this item installs; `test_registration.py` snapshots `prefix`), P1.M5.T3.S1 (README consolidation).

**Use Case**: config-load time, once per accepted `bind-repeat KEY TABLE 'COMMAND'` declaration, immediately after
the member binding succeeded, inside the running server (alias passes `s#{q:socket_path}`). KEY may be a literal
`;` (S2 `KEY_ARG='\;'`), a dash key, `C-x`, `M-Up`.

**User Journey**: (1) the user writes `bind-repeat Left resize-repeat 'resize-pane -L 2'` → (2) S1–S3 validate,
`bind_member` installs `resize-repeat[Left]` → (3) `bind_dispatcher` installs `prefix[Left] -> switch-client -T
resize-repeat ; send-keys -K ; refresh-client` and proves it → (4) the user presses prefix then `Left`: the entry
runs `resize-pane -L 2` exactly once and the client sits in `resize-repeat`, so a bare `Left` repeats natively
(BR2). Or, if the dispatcher step fails: ONE line
`tmux-bind-repeat: group binding for KEY 'Left' installed in TABLE 'resize-repeat'; prefix dispatcher failed (tmux exit 1): error connecting … ; expected …; undo it with: tmux unbind-key -q -T 'resize-repeat' 'Left'; then fix the cause and run the declaration again; see the README troubleshooting table`
and exit 1 — the user sees precisely what is half-installed and how to revert.

**Pain Points Addressed**: a bare `;` argv element is a tmux CLI command separator (the binding is truncated to
`switch-client -T alpha` and `send-keys`/`refresh-client` run immediately: `no current client`); a `-r` dispatcher
would make the entry repeatable from `prefix` (BR2/BR3 violation); a silent exit 0 does not prove the entry
exists (a later config may rebind `prefix[KEY]` — the "Prefix does the old thing" symptom); a partial install
without a precise report leaves an orphan group table entry the user cannot name.

## Why

- **Business value**: BR2 (every member is a prefix entry point; entry runs exactly once), BR3 (no bare-key entry
  into other groups — the dispatcher is the only bridge and it is not repeatable), BR6 (the client table becomes the
  verbatim TABLE name), BR7 (re-running a declaration replaces both entries), BR8 (a failure is local, names
  KEY/TABLE, gives an exact remedy, never echoes COMMAND).
- **Integration**: consumes `SOCKET`, `KEY`, `KEY_ARG`, `TABLE` exactly as S1 leaves them and runs strictly after
  `bind_member` (so `TABLE[KEY]` exists before anything is bound in `prefix`). Produces the complete pair that
  P1.M2.T2.S3 (reload semantics) and every P1.M4 behavioral test consume; leaves the trailing marker for S3.
- **Problems solved**: the CLI separator hazard, the `-r` temptation, the proof step, the partial-failure report
  and the README symptom row (PRD §5 table).

## What

1. **Input**: globals exactly as left by S1's `bind_member` (`SOCKET`, `KEY`, `KEY_ARG`, `TABLE`, `COMMAND`,
  `DEFAULT_TABLE`); nothing above S1's `bind_member` call changes.
2. **Logic (pinned order, after S1's three calls)**:

| # | Step | On failure (S1 `die`, exit 1, empty stdout) | tmux calls so far |
| --- | --- | --- | --- |
| 3 | `tmux -N -S "$SOCKET" bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" '\;' send-keys -K '\;' refresh-client` — stderr captured (`2>&1`), the command list as 8 separate argv elements with `\;` literal | `group binding for KEY 'K' installed in TABLE 'T'; prefix dispatcher failed (tmux exit N): <tmux stderr, or "tmux printed no message">` / `undo it with: tmux unbind-key -q -T 'T' 'K'; then fix the cause and run the declaration again; see the README troubleshooting table` | 4 |
| 4 | proof: `tmux -N -S "$SOCKET" list-keys -1 -T prefix -- "$KEY_ARG"` (exit status is the check) | `group binding for KEY 'K' installed in TABLE 'T'; prefix dispatcher not confirmed (tmux exit N): <tmux stderr …>` / `inspect: tmux list-keys -T prefix 'K' and tmux list-keys -T 'T' 'K'; undo it with: tmux unbind-key -q -T 'T' 'K'; see the README troubleshooting table` | 5 |

3. **Success**: exit 0 (no `exit`), nothing on stdout/stderr, exactly five tmux calls in this order:
   `show-options -gv key-table` (S3), `bind-key -r …` (S1), `list-keys -1 -T TABLE …` (S1), `bind-key -T prefix …`,
   `list-keys -1 -T prefix …`, all with `-N -S "$SOCKET"`.
4. **What the server lists (tmux 3.8a, verified)**: `list-keys -1 -T prefix -- Left` →
   `bind-key  -T prefix Left switch-client -T alpha \; send-keys -K \; refresh-client` — **TWO spaces** after
   `bind-key` (tmux pads the absent `-r` flag column; `-r` lines have one space). KEY `-` → `bind-key  -T prefix - …`,
   KEY `;` → `bind-key  -T prefix \; …`. Re-running with another table replaces the single `prefix` entry; other
   `prefix` entries are untouched. A bare server's `prefix` table is a COPY of the root table (`Left`, `Right`,
   `Up`, `Down`, … pre-bound to `select-pane -…`), so tests use the never-bound key `X` for "absent" checks
   (`list-keys -1 -T prefix -- X` → exit 1 `unknown key: X`).
5. **Out of scope**: reload/collision policy beyond native replacement (P1.M2.T2.S3); the entry script
   `bind_repeat.tmux` (P1.M3); any `-r`, `set-option`, hook or timer change (BR4); the `send-keys -K`
   re-dispatch itself (native tmux behaviour — system_context §3: "If no keys are given and the command is bound
   to a key, then that key is used"; `switch-client -T` returns the client to root after the next key unless `-r`).
6. **DOCS (Mode A)**: README troubleshooting row `Prefix does the old thing`.

### Success Criteria

- [ ] `tests/test_dispatcher.py` has exactly the 10 tests below, passes 3× (`Ran 10 tests`, `OK`, zero skips)
- [ ] Accepted declaration: exit 0, silent, argv exactly `[PROBE_ARGV, BIND_ARGV, LIST_ARGV, DISPATCH_ARGV, PREFIX_LIST_ARGV]`; dispatcher argv is 16 elements, `--` before KEY_ARG, two literal `\;`, no `-r`, COMMAND text in none of them
- [ ] The two partial-failure rows reproduce byte-exact (one stderr line = S1 `SHAPE`, exit 1, empty stdout, COMMAND never echoed); the proof is skipped when the bind failed; no member failure ever reaches the dispatcher
- [ ] Private server: the listed line (two spaces), replacement on re-run, unrelated `prefix` entry untouched, `-` and `;` keys, PTY: entry once + table becomes TABLE + second member repeats + no pane bytes
- [ ] Sibling suites green with ONLY the listed assertion edits; every rejection assertion untouched
- [ ] README has the new row referencing `list-keys -T prefix <KEY>` and `list-keys -T <TABLE> <KEY>`
- [ ] `shellcheck` clean, bashism grep 0, `ruff check` clean; `tests/brharness.py` byte-identical (md5 `acbb3dbe685c8906cfe919110b13e748`)
- [ ] Level 4 mutations (a)–(g) each fail at least the named tests on a scratch copy

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the exact block to insert, the complete test file, the exact sibling edits against S1's PRP-specified file
content, every tmux message observed on 3.8a with exit codes (incl. the two-space listing and the bare-`;`
truncation), the preflight that proves S1 landed, and verified mutations. The only external dependency is S1's
committed file state, which preflight pins before any edit.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: scripts/bind-repeat.sh   (state after P1.M2.T2.S1 — Task 0 proves it)
  why: the file you modify. Its LAST line is EXACTLY
       `# P1.M2.T2.S2: the prefix dispatcher goes here (bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" \; send-keys -K \; refresh-client).`
       preceded by `bind_member` (S1's function) and the line `bind_member`. `die PROBLEM REMEDY` (line 6) prints
       one line to >&2 and exits 1. `KEY_ARG` is set at line 60 ('\;' iff KEY == ';').
  pattern: S1–S3 style — a function, `$(tmux -N -S "$SOCKET" … 2>&1) || die "… $? …" "…"`, nothing printed on
           success, no exit on success, `# shellcheck`-clean POSIX sh with `\`-continuations.
  gotcha: change nothing above S1's `bind_member` call; `set -u` is on (`${VAR:-…}` for every capture).
- file: plan/001_fdc5bc2c748f/P1M2T2S1/PRP.md   ("Implementation Patterns" → the bind_member block and the COMPLETE
      tests/test_member.py; "Contract" under Integration Points)
  why: S1 is being implemented in parallel — this is the contract. `bind_member` runs first; its tests
       `test_accepted_declaration_installs_the_member_then_proves_it`, `test_command_is_one_argv_element_and_is_never_split`,
       `test_key_arg_forms_reach_both_calls_after_the_separator` and its test_table edit assert the EXACT three/four-call
       shape and must be relaxed here (Task 2). `BIND_ARGV`, `LIST_ARGV`, `PROBE_ARGV`, `BIND_REMEDY` are importable.
  gotcha: if S1 has not landed (no `bind_member`, no tests/test_member.py) STOP at Task 0 and report — do not
          re-implement S1.
- file: plan/001_fdc5bc2c748f/P1M2T2S2/research/notes.md
  why: §1 the verified table (argv → exit/stderr/list-keys line incl. the TWO-space padding and the dead-socket
       message), §3 sibling impact. Probes ran on a private `-f /dev/null` server (transcript in §4).
- file: tests/test_adapter.py   (SH, SCRIPT, SHIM, DUMP, SHAPE, PROBE, fields(), class AdapterCase, INSTALL, install_calls())
  why: the importable contract: run_adapter(args) → CompletedProcess; tmux_argv() → list of argv lists (NUL-recorded);
       assert_rejected() → zero non-probe calls. `install_calls()` (S1) already filters EVERY bind-key/list-keys call,
       so test_adapter/test_key need NO edit.
  gotcha: never invoke the script by path — always via AdapterCase (/bin/sh SCRIPT); the shim log accumulates within a test.
- file: tests/test_control.py   (ESCAPED_SEPARATOR, dispatcher_argv, ControlCase.start/press/enter/wait_trace/wait_pane)
  why: the hand-written native pair this item reproduces from the adapter side, and the PTY pattern for the server
       test: `srv.start_recorder(conf)`, `brharness.PtyClient(srv)`, `client.attach()`, `client.send(b"\x02")`,
       `client.wait_table("alpha")`, `srv.trace()`, `srv.pane_bytes()`, `srv.tables()[client.name]`.
  gotcha: DispatcherSeparatorTests already proves the bare-`;` truncation — do not duplicate it; pin the argv instead.
- file: tests/brharness.py   (Workspace, Server.run/start/start_recorder/trace/tables/pane_bytes, PtyClient, ENV_WHITELIST)
  why: private server for the four real-tmux tests. `Server.run(*argv)` returns a CompletedProcess (text) and raises
       on nonzero; `start_recorder(conf_lines)` starts the recorder pane (raw, no echo) and waits for the file.
  gotcha: never edit brharness.py; `Server.run` refuses `kill-server`; teardown is `addCleanup(srv.stop)`;
         `trace()` is '' while `@trace` is unset; `send` takes bytes or str.
- file: README.md   (Troubleshooting table: header line 29, separator 30, one row at 31 "Bad declaration: …")
  why: DOCS (Mode A): append ONE row after line 31 — exact text under Task 5.
- file: SPEC.md   (line 79: "Install the nonrepeatable prefix dispatcher only after the first binding succeeds … If the
      second install fails, report the precise partial change … give exact unbind instructions"; lines 102–103: the
      `unbind-key -q -T resize-repeat Left` / `unbind-key -q -T prefix Left` removal recipe)
  why: the contract this item implements; the remedy reuses the SPEC's `-q` form.
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§3 "Semicolons at the tmux CLI boundary", §2, §4)
  why: why `\;` is mandatory; `send-keys -K` / `switch-client -T` semantics; run-shell shows helper output.
- url: https://man.openbsd.org/tmux.1#bind-key
  why: `-T` table, `--` ends options, `-r` repeat (NOT used here); "bind-key key [command]" — the command list.
  critical: a bare `;` element separates COMMANDS at the CLI: the binding ends there and the rest executes now.
- url: https://man.openbsd.org/tmux.1#switch-client
  why: `-T key-table`: "the next key will be looked up using key-table. After that key, the client is returned to its
       default key table" — why the dispatcher must not be `-r` and why no timer is needed.
- url: https://man.openbsd.org/tmux.1#send-keys
  why: `-K`: keys are looked up in the client's key table; "If no keys are given and the command is bound to a key,
       then that key is used" — the re-dispatch of KEY inside TABLE.
- url: https://man.openbsd.org/tmux.1#list-keys
  why: `-1` prints each binding as one `bind-key` line; exit 1 (`unknown key: K`) when absent — the proof.
  critical: the flag column is padded — a non-`-r` binding lists as `bind-key  -T prefix …` (two spaces).
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_02_03
  why: `VAR=$(cmd) || die "… $? … ${VAR:-…}"` — the assignment's status is cmd's; `$?` in the `||` operand is cmd's.
  critical: do NOT use `if ! VAR=$(cmd); then` — `$?` is 0 there.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, unittest, stdlib only)
scripts/
  bind-repeat.sh      # S1+S2+S3 validators + S1's bind_member; last line = the S2 marker comment (quoted above)
tests/
  test_adapter.py     # AdapterCase (run_adapter, tmux_argv, other_calls, install_calls, assert_rejected), SHAPE, PROBE, fields; 9 tests
  test_key.py  test_table.py  test_member.py   # 6 / 8 / 9 tests (S1's member suite: BIND_ARGV, LIST_ARGV, PROBE_ARGV, BIND_REMEDY, LONE)
  test_dispatcher.py  # does not exist yet (this item creates it)
  brharness.py test_isolation.py test_server.py test_client.py test_fixtures.py test_control.py   # untouched
README.md             # "## Troubleshooting" table with one row
plan/001_fdc5bc2c748f/P1M2T2S2/research/   # notes.md
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
scripts/
  bind-repeat.sh      # MODIFIED: + bind_dispatcher() and its call after `bind_member`; new trailing marker for S3
tests/
  test_dispatcher.py  # NEW: DispatcherBindingTests (shim, 6 tests) + DispatcherOnServerTests (private server + PTY, 4 tests)
  test_member.py      # MODIFIED: three exact-argv assertions (5 calls now)
  test_table.py       # MODIFIED: one command-word list (5 calls now)
  test_adapter.py test_key.py brharness.py …   # UNCHANGED (install_calls() already filters bind-key/list-keys)
README.md             # MODIFIED: one troubleshooting row
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: the two dispatcher separators MUST be the argv element '\;' (single-quoted in the script). A bare ';'
#   truncates the binding to `switch-client -T TABLE` and EXECUTES `send-keys -K ';' refresh-client` immediately
#   (exit 1 "no current client", verified) — the binding is then half-wrong with no proof failure.
# CRITICAL: never `-r` on the dispatcher. With -r the client stays in `prefix` after the key, so a bare KEY would
#   re-enter the group from root (BR3) and the entry could fire twice (BR2). tmux lists a -r binding with ONE space
#   after `bind-key`; the correct non-repeatable one with TWO — the raw-line assertion catches a stray -r.
# CRITICAL: `--` before KEY_ARG in BOTH dispatcher calls (KEY '-' and '\;' are real keys).
# CRITICAL: the dispatcher runs ONLY after bind_member succeeded. Every S1 guard (lone ';', bind failure, proof
#   failure) dies BEFORE this function — a member failure must never produce the partial-change wording.
# CRITICAL: a bare tmux server's `prefix` table is a COPY of the root table (Left/Right/Up/Down … pre-bound to
#   select-pane -…). "Absent" checks must use a never-bound key (X); "untouched" checks bind their own key (X).
# CRITICAL: tmux LISTINGS are tmux's rendering: `bind-key  -T prefix Left switch-client -T alpha \; send-keys -K \; refresh-client`.
# CRITICAL: every tmux failure here is ONE line on stderr with exit 1 and empty stdout ("unknown key: X",
#   "error connecting to <socket> (No such file or directory)", "no current client"). `$(… 2>&1)` strips the
#   newline → the die line keeps S1's SHAPE. `${VAR:-tmux printed no message}` covers a missing tmux (exit 127).
# CRITICAL: verification is by EXIT STATUS ONLY. A silent exit-0 shim verifies fine — no output-prefix check.
# GOTCHA: the shim log accumulates within a test; slice `self.tmux_argv()[before:]`. The shim must key on
#   POSITION, never "$*": `-N -S sock bind-key -r -T T -- K C` is the member ($5 == -r), `… bind-key -T prefix …`
#   the dispatcher ($5 == -T); `… list-keys -1 -T T -- K` the member proof ($7 == T), `… list-keys -1 -T prefix …`
#   the dispatcher proof ($7 == prefix). COMMAND may contain any of these words.
# GOTCHA: dash-cleanliness is by inspection (/bin/dash not installed): no local, arrays, [[ ]], eval, ${var//}.
# GOTCHA: running the full suite from a SCRATCH COPY fails test_repo_root_points_at_the_checkout — run it from the
#   repo root; scratch copies are for mutations only. Never create tests/__init__.py or a root-level *.tmux.
# GOTCHA: PTY timing: use `repeat-time`/`initial-repeat-time` ≥ 400 in the server conf and `wait_table`/bounded
#   waits (never sleep) exactly like tests/test_control.py; the control suite can flake — rerun once, never edit it.
```

## Implementation Blueprint

### Data models and structure

```sh
# scripts/bind-repeat.sh after this item (tail of the file)
parse_fields "$@"     # S1
validate_key          # S2 → KEY_ARG ('\;' iff KEY == ';')
validate_table        # S3 → DEFAULT_TABLE (the probe = tmux call 1)
validate_command      # S3
bind_member           # S1: tmux call 2 = bind-key -r, tmux call 3 = list-keys proof; dies on its three rows
bind_dispatcher       # THIS ITEM: tmux call 4 = bind-key -T prefix, tmux call 5 = list-keys -T prefix proof
# P1.M2.T2.S3: the S3 marker comment
# globals: KEY_ARG, TABLE, COMMAND (verbatim), DEFAULT_TABLE, TMUX_ERR, TMUX_LINE
```

```python
# tests/test_dispatcher.py
DISPATCH_ARGV       # the 16-element dispatcher bind-key argv for fields()
PREFIX_LIST_ARGV    # the dispatcher proof argv
SHIM_DISPATCHER     # recorder + positional case: dispatcher bind-key fails on TMUX_SHIM_PREFIX_FAIL (dead-socket text),
                    # dispatcher list-keys on TMUX_SHIM_PREFIX_LIST_FAIL ("unknown key: Left"); member calls as in S1
PARTIAL, UNDO, INSPECT   # the exact problem/remedy text builders
class DispatcherBindingTests(AdapterCase): setUp (rewrite shim) / assert_died(args, problem, remedy, words, secret) / 6 tests
class DispatcherOnServerTests(unittest.TestCase): private brharness server / adapter(key, table, command) / lines(table, key) / 4 tests
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes) — proves S1 landed exactly as its PRP says; STOP and report on any drift
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/'
        # expected: EMPTY (S1 committed). If it lists scripts/bind-repeat.sh, tests/test_member.py, tests/test_table.py
        # (S1 still uncommitted) or bind_member/test_member.py are missing → STOP and report "P1.M2.T2.S1 not landed".
  - RUN: tail -1 scripts/bind-repeat.sh
        # EXACTLY: # P1.M2.T2.S2: the prefix dispatcher goes here (bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" \; send-keys -K \; refresh-client).
  - RUN: grep -c '^bind_member$' scripts/bind-repeat.sh; grep -n 'test_accepted_declaration_installs_the_member_then_proves_it\|probe, bind, proof = \|(3, 10)' tests/test_member.py
        # 1 ; the three lines Task 2 edits are present
  - RUN: grep -n '\["show-options", "bind-key", "list-keys"\]' tests/test_table.py      # exactly one line (Task 2)
  - RUN: md5sum tests/brharness.py        # acbb3dbe685c8906cfe919110b13e748
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[akmt]*.py' 2>&1 | tail -1     # OK (Ran 32 tests)

Task 1: CREATE tests/test_dispatcher.py — copy the file under "Implementation Patterns" verbatim; it must FAIL first
  - RUN: ruff check tests/test_dispatcher.py && python3 -B -m unittest discover -s tests -p 'test_dispatcher.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'
        # expected: FAILED (no bind_dispatcher yet: DISPATCH/LIST argv missing; server tests see no prefix entry)

Task 2: RELAX the four sibling assertions (exact old → new under "Implementation Patterns"); the sibling suites must
        be GREEN after this, BEFORE the script changes (without the dispatcher there are 3 calls: slicing keeps that true)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[akmt]*.py' 2>&1 | tail -1     # OK (Ran 32 tests)

Task 3: MODIFY scripts/bind-repeat.sh — replace the LAST LINE (S1's marker comment) with the bind_dispatcher block
  - RUN: sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh      # no output = clean
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # 0
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[adkmt]*.py' 2>&1 | grep -E '^(Ran|OK|FAILED|FAIL:|ERROR:)'
        # expected: "Ran 42 tests", "OK"

Task 4: MODIFY README.md — append the troubleshooting row (Task 5 text) after the existing row.

Task 5: VALIDATE — Levels 1–4 below.
```

### Implementation Patterns & Key Details

```sh
# ---- REPLACE the last line of scripts/bind-repeat.sh (S1's marker) with exactly this block ----
# P1.M2.T2.S2: the prefix dispatcher (the non-repeatable entry point). P1.M2.T2.S3: reload semantics go here.
bind_dispatcher() {
    # bind_dispatcher -> installs prefix[KEY] -> switch-client -T TABLE ; send-keys -K ; refresh-client and proves it
    # is listed. Reached only after bind_member succeeded, so TABLE[KEY] exists. The two separators are the argv
    # element '\;' (a bare ';' is a command separator at the tmux CLI boundary and would run the rest at once).
    # Never -r, no copy of COMMAND, no send-keys to the pane, no timer. On failure the group binding stays installed:
    # report it and give the exact unbind — never unbind here.
    TMUX_ERR=$(tmux -N -S "$SOCKET" bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" '\;' send-keys -K '\;' refresh-client 2>&1) || \
        die "group binding for KEY '$KEY' installed in TABLE '$TABLE'; prefix dispatcher failed (tmux exit $?): ${TMUX_ERR:-tmux printed no message}" \
            "undo it with: tmux unbind-key -q -T '$TABLE' '$KEY'; then fix the cause and run the declaration again; see the README troubleshooting table"
    TMUX_LINE=$(tmux -N -S "$SOCKET" list-keys -1 -T prefix -- "$KEY_ARG" 2>&1) || \
        die "group binding for KEY '$KEY' installed in TABLE '$TABLE'; prefix dispatcher not confirmed (tmux exit $?): ${TMUX_LINE:-tmux printed no message}" \
            "inspect: tmux list-keys -T prefix '$KEY' and tmux list-keys -T '$TABLE' '$KEY'; undo it with: tmux unbind-key -q -T '$TABLE' '$KEY'; see the README troubleshooting table"
}

bind_dispatcher
# P1.M2.T2.S3: reload, replacement and collision semantics go here (the pair above is complete; re-binding replaces).
```

**Why this shape**: the command list is 8 argv elements (`switch-client -T "$TABLE" '\;' send-keys -K '\;' refresh-client`)
so tmux receives two separators as `\;` and binds ONE command list (system_context §3; verified listing). `-T prefix`
is fixed (BR5: no hardcoded prefix KEY, only the native `prefix` TABLE); `"$TABLE"` is the validated name verbatim
(BR6). No `-r`: `switch-client -T` already ends the prefix state after one key. The remedy unbinds the MEMBER (the
provably owned change) with SPEC's `-q` form (exit 0 even when absent, verified) and tells the user to re-run —
the adapter itself never calls `unbind-key` (contract: never silently unbind; PRD §4 "No attempt to back up and
reconstruct someone else's keymap").

```python
# ---- tests/test_member.py: the three edits (against S1's version) ----
# (1) test_accepted_declaration_installs_the_member_then_proves_it, last line:
#        self.assertEqual(self.tmux_argv(), [PROBE_ARGV, BIND_ARGV, LIST_ARGV])
#     →  calls = self.tmux_argv()
#        self.assertEqual(calls[:3], [PROBE_ARGV, BIND_ARGV, LIST_ARGV])   # then P1.M2.T2.S2's dispatcher pair
#        self.assertEqual([argv[3] for argv in calls[3:]], ["bind-key", "list-keys"])
# (2) test_command_is_one_argv_element_and_is_never_split:
#            self.assertEqual((len(calls), len(calls[1])), (3, 10), command)   # bind-key argv: -N -S sock bind-key -r -T T -- K C
#     →      self.assertEqual((len(calls), len(calls[1])), (5, 10), command)  # probe, member pair, dispatcher pair; bind-key argv: -N -S sock bind-key -r -T T -- K C
# (3) test_key_arg_forms_reach_both_calls_after_the_separator:
#            probe, bind, proof = self.tmux_argv()[before:]
#     →      probe, bind, proof = self.tmux_argv()[before:][:3]   # the member pair; the dispatcher pair is pinned by test_dispatcher
# ---- tests/test_table.py: one line (test_valid_tables_pass_through_with_one_probe) ----
#            self.assertEqual([argv[3] for argv in calls], ["show-options", "bind-key", "list-keys"], table)
#     →      self.assertEqual([argv[3] for argv in calls], ["show-options", "bind-key", "list-keys", "bind-key", "list-keys"], table)   # the P1.M2.T2 pair, each half proven
```

```python
# ---- tests/test_dispatcher.py (complete) ----
"""Prefix dispatcher tests for scripts/bind-repeat.sh (PRP P1.M2.T2.S2).

After bind_member (P1.M2.T2.S1) installed TABLE[KEY], the adapter installs the
non-repeatable entry point as ONE command list:
`tmux -N -S SOCKET bind-key -T prefix -- KEY switch-client -T TABLE \\; send-keys -K \\; refresh-client`
(the separators are the argv element '\\;' — a bare ';' truncates the binding at the tmux CLI
boundary) and proves it with `list-keys -1 -T prefix -- KEY`. A failure after the member is
installed is reported as the precise partial change with the exact unbind remedy; the adapter
never unbinds. Shim tests pin the exact argv and call order; private-server tests (brharness)
pin what tmux 3.8a lists (two spaces after `bind-key` for a non-repeatable binding), replacement
on re-run, literal keys, and through a real PTY client: entry once, table becomes TABLE, a
second member repeats, no pane bytes.
"""

import os
import subprocess
import unittest

import brharness
from test_adapter import SHAPE, SH, SCRIPT, AdapterCase, fields
from test_member import BIND_ARGV, BIND_REMEDY, LIST_ARGV, PROBE_ARGV

DISPATCH_ARGV = ["-N", "-S", "/tmp/br.sock", "bind-key", "-T", "prefix", "--", "Left",
                 "switch-client", "-T", "resize-repeat", "\\;", "send-keys", "-K", "\\;", "refresh-client"]
PREFIX_LIST_ARGV = ["-N", "-S", "/tmp/br.sock", "list-keys", "-1", "-T", "prefix", "--", "Left"]
# The recorder answers by POSITION ($4 command word, then $5/$7): a member bind-key carries -r first ($5 == -r),
# the dispatcher bind-key -T first ($5 == -T); a member list-keys names TABLE at $7, the dispatcher proof 'prefix'.
# TMUX_SHIM_PREFIX_FAIL fails the dispatcher bind with the dead-socket message; TMUX_SHIM_PREFIX_LIST_FAIL its proof.
SHIM_DISPATCHER = ('#!/bin/sh\n'
                   '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\n'
                   'case "$4:$5:$7" in\n'
                   'show-options:*) printf \'%s\\n\' "${TMUX_SHIM_KEYTABLE-root}" ;;\n'
                   # a member bind-key carries -r first ($5 == -r); the dispatcher bind-key -T first ($5 == -T)
                   'bind-key:-T:*) [ -z "${TMUX_SHIM_PREFIX_FAIL:-}" ] ||'
                   ' { printf \'error connecting to %s (No such file or directory)\\n\' "$3" >&2; exit 1; } ;;\n'
                   'bind-key:*) [ -z "${TMUX_SHIM_BIND_FAIL:-}" ] ||'
                   ' { printf \'unknown key: %s\\n\' "$TMUX_SHIM_BIND_FAIL" >&2; exit 1; } ;;\n'
                   # a member list-keys names TABLE at $7; the dispatcher proof names prefix there
                   'list-keys:*:prefix) [ -z "${TMUX_SHIM_PREFIX_LIST_FAIL:-}" ] ||'
                   ' { printf \'unknown key: %s\\n\' "$TMUX_SHIM_PREFIX_LIST_FAIL" >&2; exit 1; } ;;\n'
                   'list-keys:*) [ -z "${TMUX_SHIM_LIST_FAIL:-}" ] ||'
                   ' { printf \'invalid key: %s\\n\' "$TMUX_SHIM_LIST_FAIL" >&2; exit 1; } ;;\n'
                   'esac\n'
                   'exit 0\n')
UNDO = "undo it with: tmux unbind-key -q -T '%s' '%s'; then fix the cause and run the declaration again; see the README troubleshooting table"
INSPECT = ("inspect: tmux list-keys -T prefix '%s' and tmux list-keys -T '%s' '%s'; undo it with: "
           "tmux unbind-key -q -T '%s' '%s'; see the README troubleshooting table")
LISTED = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client"   # TWO spaces: no -r


def partial(key, table, what):
    return "group binding for KEY '%s' installed in TABLE '%s'; prefix dispatcher %s" % (key, table, what)


class DispatcherBindingTests(AdapterCase):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.ws.path("shim"), "tmux"), "w") as handle:  # same path, still executable
            handle.write(SHIM_DISPATCHER)

    def words(self):
        return [argv[3] for argv in self.tmux_argv()]

    def assert_died(self, args, problem, remedy, secret=None):
        """Exit 1, empty stdout, exactly `problem` + `remedy` in the S1 diagnostic; `secret` never echoed."""
        proc = self.run_adapter(args)
        self.stderr = proc.stderr.decode()
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(self.stderr)
        self.assertIsNotNone(match, proc.stderr)
        self.assertEqual((match.group("problem"), match.group("remedy")), (problem, remedy))
        if secret is not None:
            self.assertNotIn(secret, self.stderr)
        return match

    def test_accepted_declaration_installs_the_pair_and_proves_each(self):
        proc = self.run_adapter(fields())
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.tmux_argv(), [PROBE_ARGV, BIND_ARGV, LIST_ARGV, DISPATCH_ARGV, PREFIX_LIST_ARGV])
        before = len(self.tmux_argv())
        self.assertEqual(self.run_adapter(fields(socket="/tmp/br s.sock")).returncode, 0)
        self.assertEqual([argv[2] for argv in self.tmux_argv()[before:]], ["/tmp/br s.sock"] * 5)   # alias socket

    def test_dispatcher_is_a_fixed_native_list_plus_the_table_only(self):
        tail = DISPATCH_ARGV[8:]
        for command in ("resize-pane -L 2", "switch-client -T decoy \\; send-keys -K", "refresh-client",
                        "set-option -ag @trace secret-word", "bind-key -T prefix -- Q display-message x"):
            before = len(self.tmux_argv())   # the shim log accumulates within a test
            proc = self.run_adapter(fields(command=command))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), command)
            dispatcher, proof = self.tmux_argv()[before:][3:]
            self.assertEqual((len(dispatcher), dispatcher[4:8], dispatcher[8:]), (16, ["-T", "prefix", "--", "Left"], tail), command)
            self.assertNotIn("-r", dispatcher, command)                                   # never repeatable
            self.assertFalse(any(command in element for element in dispatcher), command)  # no copy of COMMAND
            self.assertEqual(proof, PREFIX_LIST_ARGV, command)

    def test_key_and_table_arg_forms_reach_the_dispatcher_after_the_separator(self):
        for key, key_arg in ((";", "\\;"), ("-", "-"), ("C-x", "C-x"), ("M-Up", "M-Up"), (",", ",")):
            before = len(self.tmux_argv())
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
            dispatcher, proof = self.tmux_argv()[before:][3:]
            self.assertEqual(dispatcher[7], key_arg, key)
            self.assertEqual(dispatcher[10], "resize-repeat", key)
            self.assertEqual(proof[7:], ["prefix", "--", key_arg], key)
        before = len(self.tmux_argv())
        self.assertEqual(self.run_adapter(fields(table="a_b-2")).returncode, 0)
        self.assertEqual(self.tmux_argv()[before:][3][10], "a_b-2")   # the table name verbatim (BR6)

    def test_dispatcher_failure_reports_the_partial_change_with_the_remedy(self):
        self.env["TMUX_SHIM_PREFIX_FAIL"] = "1"
        self.assert_died(fields(command="resize-pane -L 2; touch /tmp/x"),
                         partial("Left", "resize-repeat", "failed (tmux exit 1): error connecting to /tmp/br.sock (No such file or directory)"),
                         UNDO % ("resize-repeat", "Left"), secret="/tmp/x")
        self.assertEqual(self.words(), ["show-options", "bind-key", "list-keys", "bind-key"])   # member pair, no prefix proof
        before = len(self.tmux_argv())
        self.assert_died(fields(key=";", table="beta"), partial(";", "beta", "failed (tmux exit 1): error connecting to /tmp/br.sock (No such file or directory)"),
                         UNDO % ("beta", ";"))
        self.assertEqual(self.words()[before:], ["show-options", "bind-key", "list-keys", "bind-key"])

    def test_unconfirmed_dispatcher_fails_closed(self):
        self.env["TMUX_SHIM_PREFIX_LIST_FAIL"] = "Left"
        self.assert_died(fields(), partial("Left", "resize-repeat", "not confirmed (tmux exit 1): unknown key: Left"),
                         INSPECT % ("Left", "resize-repeat", "Left", "resize-repeat", "Left"))
        self.assertEqual(self.words(), ["show-options", "bind-key", "list-keys", "bind-key", "list-keys"])

    def test_member_failures_never_reach_the_dispatcher(self):
        self.env["TMUX_SHIM_BIND_FAIL"] = "NoSuchKey"
        self.assert_died(fields(key="NoSuchKey"), "cannot bind KEY 'NoSuchKey' in TABLE 'resize-repeat' (tmux exit 1): unknown key: NoSuchKey",
                         BIND_REMEDY % "NoSuchKey")
        self.assertEqual(self.words(), ["show-options", "bind-key"])
        self.env.pop("TMUX_SHIM_PREFIX_FAIL", None)
        self.assert_died(fields(command=";"), "unsupported COMMAND (length 1) for KEY 'Left' TABLE 'resize-repeat': a lone ';' is a tmux command separator and would unbind the key",
                         "write a tmux command such as 'resize-pane -L 2', or two joined by ';', e.g. bind-repeat Left resize-repeat 'resize-pane -L 2; display-message done'")
        self.assertEqual(self.words()[2:], ["show-options"])   # S1's guards run first; no partial-change wording, no prefix call
        self.assertNotIn("prefix dispatcher", self.stderr)


class DispatcherOnServerTests(unittest.TestCase):
    """A private pinned server (P1.M1.T1) and the REAL tmux binary: what the server lists is the contract."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.env = self.ws.env   # whitelisted: the real tmux on PATH, no TMUX, private HOME

    def start(self, conf=()):
        self.srv.start(list(conf), "sleep 60")

    def adapter(self, key="Left", table="alpha", command="display-message hi"):
        argv = [SH, SCRIPT] + fields(key=key, table=table, command=command, socket=self.srv.socket_path)
        return subprocess.run(argv, env=self.env, capture_output=True, timeout=10)

    def line(self, table, key):
        return self.srv.run("list-keys", "-1", "-T", table, "--", key).stdout.strip()

    def test_pair_is_listed_verbatim_and_replaced_on_rerun(self):
        self.start()
        self.srv.run("bind-key", "-T", "prefix", "--", "X", "display-message keep")
        self.assertEqual(self.srv.run("list-keys", "-1", "-T", "prefix", "--", "X", check=False).returncode, 0)
        proc = self.adapter(command="set-option -ag @trace A")
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.line("alpha", "Left"), "bind-key -r -T alpha Left set-option -ag @trace A")
        self.assertEqual(self.line("prefix", "Left"), LISTED % ("Left", "alpha"))   # two spaces: not -r
        proc = self.adapter(table="beta", command="resize-pane -D")
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.line("prefix", "Left"), LISTED % ("Left", "beta"))       # replaced
        self.assertEqual(self.line("prefix", "X"), "bind-key  -T prefix X display-message keep")   # untouched
        self.assertEqual(self.line("alpha", "Left"), "bind-key -r -T alpha Left set-option -ag @trace A")   # old member stays (S3)

    def test_dash_and_semicolon_keys_bind_both_entries(self):
        self.start()
        for key in ("-", ";"):
            proc = self.adapter(key=key, command="display-message %s" % key)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)
        self.assertEqual(self.line("prefix", "-"), LISTED % ("-", "alpha"))
        self.assertEqual(self.line("prefix", "\\;"), LISTED % ("\\;", "alpha"))
        self.assertEqual(self.srv.run("list-keys", "-1", "-T", "prefix", "--", "X", check=False).returncode, 1)   # absent → exit 1

    def test_entry_runs_once_switches_table_and_member_repeats(self):
        # ONE start: start_recorder() = start() with the raw recorder pane (start() refuses a second call).
        self.srv.start_recorder(["set -s repeat-time 400", "set -s initial-repeat-time 400"])
        for key, marker in (("a", "A"), ("b", "B")):
            proc = self.adapter(key=key, command="set-option -ag @trace %s" % marker)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)
        self.srv.run("bind-key", "-T", "root", "--", "x", "display-message root-x")
        self.assertEqual(self.srv.trace(), "")
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        self.assertEqual(self.srv.tables()[client.name], "root")
        client.send(b"\x02")            # C-b: the harness default prefix (never hard-coded by the product)
        client.wait_table("prefix")
        client.send("a")                # the entry point this item installs
        client.wait_table("alpha")      # the client is in the group: the table name, verbatim (BR6)
        self.assertEqual(self.srv.trace(), "A")   # exactly once (BR2)
        client.send("b")                # a second member repeats natively: the dispatcher is not involved
        self.assertTrue(brharness.wait_until(lambda: self.srv.trace() == "AB"))
        self.assertEqual(self.srv.tables()[client.name], "alpha")
        client.wait_table("root")       # the native repeat window closes on its own: no timer of ours
        self.assertEqual(self.srv.pane_bytes(), b"")   # nothing leaked to the pane
        self.assertNotIn("-r", self.line("prefix", "a"))   # the entry point is not repeatable
        self.assertIn("-r", self.line("alpha", "a"))       # the member is


if __name__ == "__main__":
    unittest.main()
```

**Notes on the test file**: `AdapterCase.setUp` writes S1's `SHIM` to `ws.path("shim")/tmux`; this suite rewrites the
same file with `SHIM_DISPATCHER` (still executable). `assert_died` records `self.stderr` so later assertions can
prove the ABSENCE of the partial-change wording. The PTY test starts the server exactly once with
`start_recorder()` (`start()` raises "already started" on a second call); the adapters then run against that
live server before the client attaches.

```markdown
<!-- README.md: append after the "Bad declaration" row (line 31) of the Troubleshooting table -->
| Prefix does the old thing | Another configuration bound the same key later (a later bind wins, as in tmux itself). Inspect both entries: `tmux list-keys -T prefix <KEY>` must show `switch-client -T <TABLE> \; send-keys -K \; refresh-client` and `tmux list-keys -T <TABLE> <KEY>` the command. Fix or reorder the other configuration, then source the declarations file again; the rebind replaces the entry. |
```

### Integration Points

```yaml
CONFIG: none
DATABASE: none
DOCS (Mode A): README.md Troubleshooting table +1 row "Prefix does the old thing" (text above). Nothing else in README.
HARNESS: tests/brharness.py byte-identical (md5 acbb3dbe685c8906cfe919110b13e748). No new AdapterCase vocabulary
  (INSTALL / install_calls() from S1 already cover the dispatcher's bind-key/list-keys calls).
CONTRACT (consumed by P1.M2.T2.S3, P1.M4.T1.T1/S1-S2, P1.M4.T2.S1 — keep names, order, the silent success path):
  - bind_dispatcher: reads SOCKET, KEY, KEY_ARG, TABLE; runs AFTER bind_member; dies via S1's die on the two
    partial-change rows; installs prefix[KEY] as `bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" '\;'
    send-keys -K '\;' refresh-client`; proof by exit status of `list-keys -1 -T prefix -- "$KEY_ARG"`
  - call order for an accepted declaration: probe, bind-key -r, list-keys, bind-key -T prefix, list-keys -T prefix
  - the dispatcher is never -r and never sends keys to the pane; re-running a declaration replaces both entries
    (native bind-key replacement, proven); the old TABLE member of a declaration whose TABLE changed stays (S3's
    business) — test_pair_is_listed… documents it
  - tests: DispatcherBindingTests, DispatcherOnServerTests, SHIM_DISPATCHER, DISPATCH_ARGV, PREFIX_LIST_ARGV, LISTED
    are importable under `unittest discover -s tests`; this item owns tests/test_dispatcher.py. Suggested name for
    S3: tests/test_reload.py.
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh                 # no output = clean
grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # 0
grep -n 'bind-key -T prefix' scripts/bind-repeat.sh | grep -c -- "-r "           # 0 (never -r on the dispatcher)
ruff check tests/test_dispatcher.py tests/test_member.py tests/test_table.py        # All checks passed!
tail -2 scripts/bind-repeat.sh    # `bind_dispatcher` then the S3 marker comment
ls *.tmux tests/__init__.py 2>/dev/null | wc -l                                  # 0
md5sum tests/brharness.py                                                        # acbb3dbe685c8906cfe919110b13e748
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_dispatcher.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_dispatcher[^)]*\)//'
# expected: 10 "test_… ok" lines, "Ran 10 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_member.py'  2>&1 | tail -1   # OK (Ran 9 tests)
python3 -B -m unittest discover -s tests -p 'test_table.py'   2>&1 | tail -1   # OK (Ran 8 tests)
python3 -B -m unittest discover -s tests -p 'test_adapter.py' 2>&1 | tail -1   # OK (Ran 9 tests)
python3 -B -m unittest discover -s tests -p 'test_key.py'     2>&1 | tail -1   # OK (Ran 6 tests)
PYTHONPATH=tests python3 -c "from test_dispatcher import DispatcherBindingTests, DispatcherOnServerTests, DISPATCH_ARGV, PREFIX_LIST_ARGV; assert sum(n.startswith('test_') for n in dir(DispatcherBindingTests)) - 1 == 6; assert sum(n.startswith('test_') for n in dir(DispatcherOnServerTests)) - 1 == 4; assert len(DISPATCH_ARGV) == 16 and DISPATCH_ARGV[11] == DISPATCH_ARGV[14] == '\\\\;'; print('contract ok')"
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'   # full suite FROM THE REPO ROOT
#   timing-sensitive control tests can flake — rerun once; never touch tests/test_control.py
```

### Level 3: Integration Testing (a live private server, by hand)

```bash
D=$(mktemp -d /tmp/brs2XXXX); tmux -S "$D/s.sock" -f /dev/null new-session -d -s t -x 80 -y 24 "sleep 120"
B=/home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kLeft talpha 'cset-option -ag @trace A' x; echo "exit=$?"   # nothing / exit=0
tmux -N -S "$D/s.sock" list-keys -1 -T alpha -- Left     # bind-key -r -T alpha Left set-option -ag @trace A
tmux -N -S "$D/s.sock" list-keys -1 -T prefix -- Left    # bind-key  -T prefix Left switch-client -T alpha \; send-keys -K \; refresh-client   (two spaces)
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kLeft tbeta 'cresize-pane -D' x
tmux -N -S "$D/s.sock" list-keys -1 -T prefix -- Left    # … switch-client -T beta …   (replaced); alpha's Left entry remains
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock k';' talpha 'cdisplay-message semi' x
tmux -N -S "$D/s.sock" list-keys -1 -T prefix -- '\;'    # bind-key  -T prefix \; switch-client -T alpha \; send-keys -K \; refresh-client
env -i PATH=/usr/bin:/bin sh $B s$D/gone.sock kLeft talpha 'cresize-pane -L 4' x; echo "exit=$?"
# → S3's fail-closed row (the probe runs first; no partial install): "cannot read the key-table option …" / exit=1
tmux -N -S "$D/s.sock" kill-session -t t; sleep 0.3; rm -rf "$D"    # teardown (owned socket only; never kill-server)
# Isolation, before AND after Level 2:
git status --porcelain | grep -v '^.. plan/'   # exactly:  M scripts/bind-repeat.sh  M tests/test_member.py  M tests/test_table.py  M README.md  ?? tests/test_dispatcher.py
grep -c 'Prefix does the old thing' README.md   # 1
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l   # 0 when idle
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs:
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_[adkmt]*.py' 2>&1 | tail -1; done   # OK / OK / OK (Ran 42 tests)
# 4b. Mutations on a SCRATCH COPY (never the real files; SCRIPT derives from __file__, so the copy is self-contained):
M=/tmp/brmut7; rm -rf $M && mkdir -p $M && cp -r scripts tests $M/
run() { python3 -B -m unittest discover -s $M/tests -p 'test_dispatcher.py' 2>&1 | grep -E '^(FAIL|ERROR):|^OK|^FAILED' | sed -E 's/ \(test_dispatcher[^)]*\)//' | tr '\n' ' '; echo; }
restore() { cp scripts/bind-repeat.sh $M/scripts/bind-repeat.sh; }
restore; sed -i "s/'\\\\;' send-keys -K '\\\\;' refresh-client/';' send-keys -K ';' refresh-client/" $M/scripts/bind-repeat.sh; echo "(a) bare ';' separators:"; run
#   expected: FAIL test_accepted…, test_dispatcher_is_a_fixed…, test_key_and_table… (argv), test_pair_is_listed…, test_dash… (server: truncated binding) FAILED
restore; sed -i 's/bind-key -T prefix -- /bind-key -r -T prefix -- /' $M/scripts/bind-repeat.sh; echo "(b) -r added:"; run
#   expected: FAIL test_accepted…, test_dispatcher_is_a_fixed… ("-r" in argv), test_key_and_table…, test_pair_is_listed…, test_dash…, test_entry_runs_once… FAILED
restore; sed -i 's/bind-key -T prefix -- /bind-key -T prefix /' $M/scripts/bind-repeat.sh; echo "(c) no -- before KEY:"; run
#   expected: FAIL test_accepted…, test_dispatcher_is_a_fixed…, test_key_and_table… (argv length 15) … FAILED
restore; sed -i 's/"\$KEY_ARG" switch-client -T "\$TABLE"/"$KEY" switch-client -T "$TABLE"/' $M/scripts/bind-repeat.sh; echo "(d) KEY instead of KEY_ARG:"; run
#   expected: FAIL test_key_and_table… (the ';' key arrives as '\\' incorrectly) … FAILED
restore; python3 - "$M/scripts/bind-repeat.sh" <<'EOF'
import sys; p = sys.argv[1]; s = open(p).read()
old = '    TMUX_LINE=$(tmux -N -S "$SOCKET" list-keys -1 -T prefix -- "$KEY_ARG" 2>&1) || \\\n        die "group binding for KEY \'$KEY\' installed in TABLE \'$TABLE\'; prefix dispatcher not confirmed (tmux exit $?): ${TMUX_LINE:-tmux printed no message}" \\\n            "inspect: tmux list-keys -T prefix \'$KEY\' and tmux list-keys -T \'$TABLE\' \'$KEY\'; undo it with: tmux unbind-key -q -T \'$TABLE\' \'$KEY\'; see the README troubleshooting table"\n'
assert old in s; open(p, "w").write(s.replace(old, ''))
EOF
echo "(e) prefix proof removed:"; run     # expected: FAIL test_unconfirmed_dispatcher_fails_closed … FAILED
restore; sed -i 's/refresh-client 2>&1) || \\/refresh-client 2>\\&1) || true \\/' $M/scripts/bind-repeat.sh; echo "(f) dispatcher failure swallowed:"; run
#   expected: FAIL test_dispatcher_failure_reports… (exit 0 instead of 1; proof call made) … FAILED
restore; sed -i 's/^bind_member$/bind_dispatcher\nbind_member/' $M/scripts/bind-repeat.sh; echo "(g) dispatcher ordered before the member:"; run
#   (the dispatcher now runs before bind_member and again after it) expected: FAIL test_accepted… (call order),
#   test_dispatcher_failure… and test_member_failures… (word order) FAILED; the server tests still pass (final state same)
restore; run; rm -rf $M                   # expected: OK
# 4c. Sibling suites keep their strict rejection assertions:
grep -c 'assert_rejected' tests/test_adapter.py tests/test_key.py tests/test_table.py | tr '\n' ' '; echo   # unchanged counts
grep -n 'other_calls() == \[\]' tests/test_dispatcher.py | wc -l   # 0 (failures use assert_died)
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n` + `shellcheck scripts/bind-repeat.sh` clean; bashism grep 0; no `-r` on the dispatcher; `ruff check` clean on the test files
- [ ] `test_dispatcher.py` → `Ran 10 tests`, `OK`, zero skips, ×3; `test_member.py` 9 OK; `test_table.py` 8 OK; `test_adapter.py` 9 OK; `test_key.py` 6 OK
- [ ] Full suite green from the repo root (or a non-reproducing timing flake in `test_control.py` — rerun once, report, never touch)
- [ ] `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748`; no `tests/__init__.py`; no root `*.tmux`
- [ ] Mutations (a)–(g) fail at least the named tests on the scratch copy

### Feature Validation

- [ ] Accepted declaration: exit 0, silent, exactly probe → member bind → member proof → `bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" '\;' send-keys -K '\;' refresh-client` → `list-keys -1 -T prefix -- "$KEY_ARG"`, all on the alias socket; 16-element dispatcher argv; COMMAND in none of them
- [ ] The two partial-failure rows byte-exact: one stderr line (S1 SHAPE), exit 1, empty stdout, COMMAND never echoed, the exact `unbind-key -q -T 'TABLE' 'KEY'` remedy; no proof call after a failed bind; the adapter never unbinds
- [ ] Member failures (lone `;`, bind failure, proof failure) die with S1's wording BEFORE any prefix call
- [ ] Private server: two-space listing, replacement on re-run, unrelated `prefix` entry untouched, `-` and `\;` keys, absent key → exit 1; PTY: entry once, table `alpha`, second member repeats, back to root with no pane bytes
- [ ] README row "Prefix does the old thing" present with both `list-keys` commands

### Code Quality Validation

- [ ] Block is POSIX sh: function, `$(…) || die`, parameter expansion only; no `local`/arrays/`[[`/`eval`/`${var//}`; nothing above S1's `bind_member` call changed; no output/exit on success
- [ ] Test module follows `tests/test_member.py` style (docstring naming the PRP, stdlib, %-formatting, ≤100 cols); imports the S1 contract instead of copying it; sibling tests changed only by the listed edits
- [ ] No PRD/SPEC change; no server option is set by the product (BR4); nothing bound in `root`

### Documentation & Deployment

- [ ] Trailing comment pins the S3 insertion point (reload semantics after `bind_dispatcher`; re-binding replaces)
- [ ] Result reports for P1.M5.T3.S1: the two new diagnostics ("… prefix dispatcher failed (tmux exit N): …", "… prefix dispatcher not confirmed …") and the README row

---

## Anti-Patterns to Avoid

- ❌ Don't pass the separators as bare `;` argv elements — tmux binds only `switch-client` and executes the rest at once (`no current client`)
- ❌ Don't add `-r` to the dispatcher (BR2/BR3: the entry must run once; `switch-client -T` ends the prefix state by itself)
- ❌ Don't use `"$KEY"` where `"$KEY_ARG"` belongs (`;` must reach tmux as `\;`), and don't omit `--` before the key
- ❌ Don't copy COMMAND into the dispatcher, send keys to the pane, bind in `root`, or add a timer/hook/option
- ❌ Don't call `unbind-key` from the adapter on failure — report the partial change and the exact remedy; never silently unbind (SPEC, PRD §4)
- ❌ Don't run the dispatcher before `bind_member` or let a member failure produce the partial-change wording
- ❌ Don't compare `list-keys` output with single-spaced `bind-key -T prefix …` — tmux pads to TWO spaces for a non-repeatable binding
- ❌ Don't use `Left`/`Right`/`Up`/`Down` for "absent" checks in a bare server — the `prefix` table is a copy of `root`; use `X`
- ❌ Don't key the shim on "$*" — COMMAND may contain `switch-client`, `prefix`, `bind-key`; use `$5`/`$7` positions
- ❌ Don't echo COMMAND in any diagnostic (S1); quote tmux's stderr and name KEY/TABLE instead
- ❌ Don't add an output-prefix check to the proof (exit status is the contract)
- ❌ Don't loosen `assert_rejected`/`other_calls()`; don't edit `tests/brharness.py`, `tests/test_control.py`, PRD.md or SPEC.md
- ❌ Don't run the full suite from a scratch copy; don't skip the failing-first run (Task 1) or the mutations (Level 4)

---

**Confidence Score**: 9/10 — the dispatcher argv, its `list-keys` rendering (two spaces), replacement, literal `-`/`\;`
keys, the dead-socket and `unknown key:` failure shapes, the `-q` remedy and the bare-`;` truncation were all
reproduced on a private tmux 3.8a server (research/notes.md §1); the mechanism (entry once, table becomes TABLE,
member repeats) is already proven by `tests/test_control.py` with the identical argv, and this item's PTY test reuses
that harness. Residual risk: S1 is "Implementing" in parallel — if its marker, `tests/test_member.py` or the
test_table edit drift, Task 0's greps stop the agent before any edit; `/bin/dash` is not installed, so
dash-cleanliness is by inspection.
