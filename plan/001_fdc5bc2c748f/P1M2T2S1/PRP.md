---
name: "PRP P1.M2.T2.S1 — Group binding: bind-key -r -T TABLE -- KEY COMMAND (scripts/bind-repeat.sh, tests/test_member.py)"
description: |
Appends `bind_member` to the config-time adapter `scripts/bind-repeat.sh` (POSIX sh, `set -u`) right after
P1.M2.T1.S3's `validate_command`, installing the repeatable group member with
`tmux -N -S "$SOCKET" bind-key -r -T "$TABLE" -- "$KEY_ARG" "$COMMAND"` — COMMAND is ONE argv element, never split —
then proving it with `tmux -N -S "$SOCKET" list-keys -1 -T "$TABLE" -- "$KEY_ARG"`. tmux's stderr is quoted in S1's
`die PROBLEM REMEDY` (`cannot bind KEY 'K' in TABLE 'T' (tmux exit N): unknown key: …`, exit 1, nothing on stdout);
a COMMAND that is exactly `;` is refused BEFORE any bind call (verified: it silently UNBINDS the key). Creates
`tests/test_member.py` (unittest, stdlib only: 6 shim tests pinning the exact argv incl. `--` and literal `\;`, 3
private-server tests via `brharness` pinning what 3.8a lists, replacement on re-run, untouched unrelated entries).
Relaxes four success-path assertions in `tests/test_adapter.py`, `tests/test_key.py`, `tests/test_table.py`
(an accepted declaration now makes probe → bind-key → list-keys); every rejection assertion stays "zero calls other
than the probe". No README change (item contract: DOCS none). The prefix dispatcher is P1.M2.T2.S2.
---

## Goal

**Feature Goal**: after all S1–S3 validators accept a `bind-repeat KEY TABLE 'COMMAND'` declaration, install the
repeatable member binding `TABLE[KEY] -> COMMAND` on the invoking server exactly as the user wrote it, prove it is
listed, and turn every tmux failure into one actionable BR8 diagnostic line that names KEY and TABLE and quotes
tmux's own message — never the COMMAND text.

**Deliverable**: MODIFY `scripts/bind-repeat.sh` (replace S3's trailing marker comment with the `bind_member` block
in `research/notes.md` §4 / below — byte-exact); CREATE `tests/test_member.py` (9 tests: `MemberBindingTests
(AdapterCase)` with a command-word-answering shim, `MemberOnServerTests` on a private `brharness` server);
MODIFY `tests/test_adapter.py` (+`INSTALL`, `install_calls()`, two assertions), `tests/test_key.py` (one
assertion), `tests/test_table.py` (three assertions) — exact edits below.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_member.py' -v` → `Ran 9 tests … OK`
three times; `test_adapter.py` `Ran 9 OK`, `test_key.py` `Ran 6 OK`, `test_table.py` `Ran 8 OK`; full suite green
from the repo root; `shellcheck scripts/bind-repeat.sh` clean; bashism grep → 0; `ruff check` clean on the four
test files; `sh scripts/bind-repeat.sh s/tmp/x.sock kLeft talpha 'cresize-pane -L 2' x` against a live private
server prints nothing and `list-keys -1 -T alpha Left` prints `bind-key -r -T alpha Left resize-pane -L 2`;
`git status --porcelain | grep -v '^.. plan/'` shows exactly ` M scripts/bind-repeat.sh`,
` M tests/test_adapter.py`, ` M tests/test_key.py`, ` M tests/test_table.py`, `?? tests/test_member.py`.

## User Persona

**Target User**: the implementing agent; then P1.M2.T2.S2 (consumes `bind_member`'s slot — the dispatcher is
appended after it, same `KEY_ARG`/`TABLE`), P1.M2.T2.S3 (reload/replacement — relies on the verified fact that
re-binding a key replaces its entry), P1.M4.T2.S1 (keymap snapshots of installed bindings), P1.M5.T3.S1 (README
consolidation of the three new diagnostics).

**Use Case**: config-load time, once per accepted `bind-repeat` declaration, inside the running server (alias passes
`s#{q:socket_path}`). The user's COMMAND may be one command, several joined by `;`, end with a separator, or carry
quotes/`#{…}`; KEY may be a literal `;` or a dash key.

**User Journey**: (1) user writes `bind-repeat Left resize-repeat 'resize-pane -L 2; display-message done'` →
(2) S1–S3 validate, read `key-table` → (3) `bind_member` installs `resize-repeat[Left]` as ONE command list and
proves it with `list-keys` → (4) nothing printed; or, on a bad key name, ONE line
`tmux-bind-repeat: cannot bind KEY 'C-Nope' in TABLE 'resize-repeat' (tmux exit 1): unknown key: C-Nope; expected …; check that …`
and only that declaration is skipped.

**Pain Points Addressed**: splitting COMMAND into argv makes a bare `;` a tmux CLI separator (binds the first
command and *executes* the rest — system_context §3); a lone `;` COMMAND silently unbinds the key (verified); a
missing `--` breaks dash keys; a silent exit 0 from `bind-key` does not prove the entry exists; without the quoted
tmux message the user cannot tell a bad key from a dead server.

## Why

- **Business value**: BR1 (the declaration registers the binding), BR2 (every member is repeatable: `-r`), BR7
  (updated commands replace old ones — native `bind-key` replacement, proven here), BR8 (local failure with the
  offending key/table and a remedy; COMMAND never echoed, never run).
- **Integration**: consumes `SOCKET`, `KEY`, `KEY_ARG` (S2: `\;` iff KEY is `;`), `TABLE` (S3: validated, never a
  built-in nor the server default), `COMMAND` (verbatim), `die` and `LC_ALL=C`. Produces the installed member for
  P1.M2.T2.S2's dispatcher to enter and the trailing marker where S2 appends.
- **Problems solved**: the tmux CLI boundary (`;`, `--`), the silent-unbind, the proof step, and the exact
  diagnostic text for tmux's three observed failure shapes (`unknown key: …`, `syntax error`,
  `error connecting …`).

## What

1. **Input**: globals exactly as left by S3's `validate_command` (nothing above the S3 marker changes).
2. **Logic (pinned order)**:

| # | Step | On failure (S1 `die`, exit 1, empty stdout) | tmux calls so far |
| --- | --- | --- | --- |
| 0 | COMMAND is exactly `;` → refuse before any bind (it is a tmux command separator that unbinds the key, exit 0) | `unsupported COMMAND (length 1) for KEY 'K' TABLE 'T': a lone ';' is a tmux command separator and would unbind the key` / `write a tmux command such as 'resize-pane -L 2', or two joined by ';', e.g. bind-repeat K T 'resize-pane -L 2; display-message done'` | 1 (the probe) |
| 1 | `tmux -N -S "$SOCKET" bind-key -r -T "$TABLE" -- "$KEY_ARG" "$COMMAND"` — stderr captured (`2>&1`) | `cannot bind KEY 'K' in TABLE 'T' (tmux exit N): <tmux stderr, or "tmux printed no message">` / `check that 'K' is a tmux key name and 'T' is a table of your own; see the README troubleshooting table` | 2 |
| 2 | proof: `tmux -N -S "$SOCKET" list-keys -1 -T "$TABLE" -- "$KEY_ARG"` (exit status is the check) | `cannot confirm KEY 'K' in TABLE 'T' after bind-key (tmux exit N): <tmux stderr …>` / `check that 'tmux list-keys -1 -T T' works on this server; see the README troubleshooting table` | 3 |

3. **Success**: exit 0 (no `exit`), nothing on stdout/stderr, exactly three tmux calls in this order:
   `show-options -gv key-table` (S3), `bind-key …`, `list-keys …`, all with `-N -S "$SOCKET"`.
4. **What the server lists (tmux 3.8a, verified — "intact" = tmux's own rendering of the ONE command list)**:
   `'set-option -ag @trace A; display-message hi'` → `bind-key -r -T alpha Left set-option -ag @trace A \; display-message hi`;
   `'resize-pane -D;'` → `bind-key -r -T alpha Down resize-pane -D --` (empty trailing command prints as `--`);
   `'resize-pane -L 3;;display-message two'` → `… resize-pane -L 3 \; display-message two`; KEY `;` (as `\;`) →
   `bind-key -r -T alpha \; …`; KEY `-` → `bind-key -r -T alpha - …`; re-binding a key replaces its one entry; other
   entries in the table are untouched. `list-keys -1` needs `--` before a dash key (without it: `unknown flag -`).
5. **Out of scope**: the prefix dispatcher (`bind-key -T prefix … switch-client -T "$TABLE" \; send-keys -K \; refresh-client`,
   P1.M2.T2.S2); reload/collision policy beyond native replacement (P1.M2.T2.S3); README text (item: DOCS none —
   report the three diagnostics for P1.M5.T3.S1); any `set-option`/hook/`-r` timing change (BR4).

### Success Criteria

- [ ] `tests/test_member.py` has exactly the 9 tests below, passes 3× (`Ran 9 tests`, `OK`, zero skips)
- [ ] Accepted declaration: exit 0, silent, argv exactly `[-N, -S, SOCK, show-options, -gv, key-table]`, `[-N, -S, SOCK, bind-key, -r, -T, TABLE, --, KEY_ARG, COMMAND]`, `[-N, -S, SOCK, list-keys, -1, -T, TABLE, --, KEY_ARG]` — COMMAND ONE element, `--` present in both, `\;` literal for KEY `;`
- [ ] The three failure rows reproduce byte-exact (one stderr line = S1 `SHAPE`, exit 1, empty stdout, COMMAND text never echoed); the proof is skipped when the bind failed
- [ ] Private server: the four listed shapes, replacement on re-run (one entry), unrelated entry untouched, real `unknown key:` failure quoted, lone `;` refused with the previous entry preserved
- [ ] Sibling suites still green with ONLY the listed assertion changes; every rejection test still asserts zero calls other than the probe
- [ ] `shellcheck` clean, bashism grep 0, `ruff check` clean; `tests/brharness.py` byte-identical (md5 `acbb3dbe685c8906cfe919110b13e748`)
- [ ] Level 4 mutations (a)–(g) each fail at least the named tests on a scratch copy

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the exact block to insert, the complete test file, the exact sibling edits against S3's byte-exact end state,
every tmux message observed on 3.8a with exit codes, the preflight that proves S3 landed, and verified mutations.
The only external dependency is S3's committed file state, which preflight pins before any edit.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: scripts/bind-repeat.sh   (state after P1.M2.T1.S3 — preflight proves it)
  why: the file you modify. Its LAST line is EXACTLY
       `# P1.M2.T2: the two bind-key calls go here (always -- "$KEY_ARG"; pass "$TABLE" and "$COMMAND" verbatim).`
       and the two lines above are `validate_table` and `validate_command`. `die PROBLEM REMEDY` prints one line
       to >&2 and exits 1.
  pattern: S1–S3 style — a function, `case`, `[ … ] || die "…" "…"`, `$(tmux -N -S "$SOCKET" …) || die "… $? …"`,
           nothing printed on success, no exit on success, `# shellcheck`-clean POSIX sh.
  gotcha: change nothing above the marker; keep the `\`-continuations exactly; `set -u` is on.
- file: plan/001_fdc5bc2c748f/P1M2T2S1/research/notes.md
  why: §1 the verified table (every argv → exit/stderr/list-keys line), §2 sibling impact, §3 design rationale,
       §4 the exact block. Probes: probe_bind_member.sh/.log, probe_edges.sh/.log.
  gotcha: `resize-pane -D;` is LISTED AS `resize-pane -D --` — that is tmux normalising, not a bug.
- file: plan/001_fdc5bc2c748f/P1M2T1S3/PRP.md   ("Contract" under Integration Points; research/probe_bind_repeat.sh,
      research/probe_test_table.py, research/test_adapter.diff)
  why: what S3 leaves behind and the byte-exact base this item's edits are written against: the trailing marker,
       `validate_table` (sets DEFAULT_TABLE via the probe), `assert_probe_rejected`, `other_calls()`, PROBE_ARGV.
  gotcha: S3 is "Implementing" while this is researched — preflight diffs the three files against S3's probes;
          if they differ, STOP and report drift instead of improvising.
- file: tests/test_adapter.py   (SH, SCRIPT, SHIM, DUMP, SHAPE, PROBE, fields(), class AdapterCase)
  why: the importable contract: run_adapter(args) → CompletedProcess; tmux_argv() → list of argv lists;
       other_calls() → calls that are not the probe; assert_rejected() → zero other calls (rejections).
  gotcha: never invoke the script by path — always /bin/sh SCRIPT; the shim log ACCUMULATES within a test.
- file: tests/test_key.py   (read_back, DUMP_KEY)  and  tests/test_table.py   (read_back, DUMP_TABLE, SHIM_TABLE)
  why: the two sibling suites whose success-path assertions this item relaxes (exact lines under Task 3).
  gotcha: S3's SHIM_TABLE matches `*show-options*` on "$*" — this item's own shim matches on $4 instead.
- file: tests/brharness.py   (Workspace, Server.run/start/stop, ENV_WHITELIST, TMUX_BIN)
  why: the private server for the three real-tmux tests: `brharness.Workspace()` → `Server(ws.socket_path,
       env=ws.env, root=ws.root)` → `srv.start([], "sleep 60")` (conf lines, pane command) → `srv.run(*argv)`
       returns a CompletedProcess (text mode) and raises on a nonzero exit. ws.env has PATH=/usr/bin:/bin (the
       REAL tmux), no TMUX/TMUX_PANE, private HOME.
  gotcha: never edit brharness.py; `Server.run` refuses `kill-server`; teardown is `addCleanup(srv.stop)`.
- file: tests/test_control.py   (member_argv, dispatcher_argv, ESCAPED_SEPARATOR)
  why: the hand-written native pair this item reproduces from the adapter side (`bind-key -r -T table -- key …`).
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§3 "Semicolons at the tmux CLI boundary", §4)
  why: why `\;` and `--` are mandatory; run-shell shows helper output, so success must print nothing.
- url: https://man.openbsd.org/tmux.1#bind-key
  why: `-r` = repeatable; `-T` table; "bind-key key [command] — if command is not given, the binding is removed"
       (the lone `;` / missing-command hazard); `--` ends option parsing.
  critical: a key bound with no command is UNBOUND, exit 0 — the adapter must never hand tmux an empty command list.
- url: https://man.openbsd.org/tmux.1#list-keys
  why: `-1` prints bindings in the exact `bind-key` form (one line per binding, single spaces) — the proof output.
  critical: `list-keys` needs `--` before a dash-leading key (`-`): `-X`/`-` otherwise parse as a flag.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_02_03
  why: `VAR=$(cmd) || die "… $? … ${VAR:-…}"` — the assignment's status is cmd's, VAR is set before `||` runs.
  critical: do NOT use `if ! VAR=$(cmd); then` — `$?` is 0 there.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, unittest, stdlib only)
scripts/
  bind-repeat.sh      # S1+S2(+S3): parse_fields, validate_key, validate_table, validate_command; ends with the S3 marker comment
tests/
  test_adapter.py     # S1 (+S3 diff): AdapterCase, fields, SHAPE, PROBE, tmux_argv(), other_calls(); 9 tests
  test_key.py         # S2 (+S3 diff): 6 tests          test_table.py  # S3: 8 tests
  test_member.py      # does not exist yet (this item creates it)
  brharness.py test_isolation.py test_server.py test_client.py test_fixtures.py test_control.py   # untouched
plan/001_fdc5bc2c748f/P1M2T2S1/research/   # notes.md, probe_bind_member.sh|.log, probe_edges.sh|.log
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
scripts/
  bind-repeat.sh      # MODIFIED: + bind_member() and its call after `validate_command`; new trailing marker for S2
tests/
  test_member.py      # NEW: MemberBindingTests (shim, 6 tests) + MemberOnServerTests (private server, 3 tests)
  test_adapter.py     # MODIFIED: INSTALL, install_calls(); two success-path assertions
  test_key.py         # MODIFIED: read_back's one assertion
  test_table.py       # MODIFIED: three success-path assertions (probe index, install pair, secret-in-log)
  brharness.py …      # UNCHANGED (md5 identical)
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: a lone ';' argv element is a tmux COMMAND SEPARATOR. As the whole COMMAND it makes bind-key UNBIND the
#   key (exit 0, verified) — refuse it first. As KEY it arrives from S2 as KEY_ARG='\;'. Never split COMMAND.
# CRITICAL: `--` must precede KEY in BOTH bind-key and list-keys: KEY '-' is a real key (binds as `-`), and without
#   `--` list-keys answers "unknown flag -". bind-key without `--` on '-X' says "unknown key: -X" (fine) but the
#   dash KEY '-' would be a flag error.
# CRITICAL: tmux LISTINGS are tmux's rendering, not the user's bytes: ';' between commands prints as '\;', an empty
#   trailing command prints as '--', ';;' collapses. Tests expect exactly those strings (notes §1).
# CRITICAL: every tmux failure here is ONE line on stderr with exit 1 and empty stdout ("unknown key: X",
#   "syntax error", "error connecting … (No such file or directory)", "invalid key: X", "table T doesn't exist").
#   `$(… 2>&1)` strips the trailing newline → the die line keeps S1's SHAPE. `${VAR:-tmux printed no message}`
#   covers a tmux that is missing (exit 127, empty output) under `set -u`.
# CRITICAL: verification is by EXIT STATUS ONLY (contract text). A silent exit-0 shim (S1/S2/S3 shims) verifies
#   fine — do not add an output-prefix check, it would force every sibling shim to answer list-keys.
# CRITICAL: accepted declarations now make three tmux calls. `assert_rejected` (other_calls() == []) stays STRICT
#   for rejections — this item's failures are checked with a local assert_died() that expects the bind-key call.
# GOTCHA: the shim log accumulates within a test; slice `self.tmux_argv()[before:]`. The shim must key its answers
#   on $4 (the command word of `-N -S sock <cmd>`), never on "$*", because COMMAND/TABLE may contain "show-options".
# GOTCHA: the harness server's key-table is `root`; use tables like `alpha` (never `root`) so S3's probe passes.
#   Server tests resolve the REAL tmux through ws.env PATH (/usr/bin:/bin); never put a shim there.
# GOTCHA: dash-cleanliness is by inspection (/bin/dash not installed): no local, arrays, [[ ]], eval, ${var//}.
# GOTCHA: running the full suite from a SCRATCH COPY fails test_repo_root_points_at_the_checkout — run it from the
#   repo root; scratch copies are for mutations only. Never create tests/__init__.py or a root-level *.tmux.
```

## Implementation Blueprint

### Data models and structure

```sh
# scripts/bind-repeat.sh after this item (tail of the file)
parse_fields "$@"     # S1
validate_key          # S2 → KEY_ARG ('\;' iff KEY == ';')
validate_table        # S3 → DEFAULT_TABLE (the probe = tmux call 1)
validate_command      # S3
bind_member           # THIS ITEM: tmux call 2 = bind-key, tmux call 3 = list-keys proof; dies with the three rows
# P1.M2.T2.S2: the prefix dispatcher goes here.
# globals: KEY_ARG, TABLE, COMMAND (verbatim), DEFAULT_TABLE, and after bind_member also TMUX_ERR / TMUX_LINE
```

```python
# tests/test_member.py
BIND_ARGV, LIST_ARGV, PROBE_ARGV   # the exact three calls for fields()
SHIM_MEMBER   # S1's recorder + `case $4 in show-options|bind-key|list-keys)` answers (fail on env vars)
LONE          # the lone-';' REMEDY text
class MemberBindingTests(AdapterCase): setUp (rewrite shim) / assert_died(args, problem, remedy, words, secret) / 6 tests
class MemberOnServerTests(unittest.TestCase): private brharness server / adapter(key, table, command) / lines(table) / 3 tests
# tests/test_adapter.py (this item): INSTALL = ("bind-key", "list-keys"); AdapterCase.install_calls()
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes) — proves S3 landed exactly as its PRP says; STOP and report on any drift
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/'
        # expected: empty (S1–S3 committed)
  - RUN: diff scripts/bind-repeat.sh plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_bind_repeat.sh
        diff tests/test_table.py plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_test_table.py   # both: no output
  - RUN: tail -1 scripts/bind-repeat.sh   # EXACTLY the S3 marker quoted under "Documentation & References"
  - RUN: md5sum tests/brharness.py        # acbb3dbe685c8906cfe919110b13e748
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[akt]*.py' 2>&1 | tail -1     # OK (Ran 23 tests)

Task 1: CREATE tests/test_member.py — copy the file under "Implementation Patterns" verbatim; it must FAIL first
  - RUN: ruff check tests/test_member.py && python3 -B -m unittest discover -s tests -p 'test_member.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'
        # expected: FAILED (no bind_member yet: BIND/LIST argv missing; server tests see no binding)

Task 2: RELAX the sibling success-path assertions (exact old → new under "Implementation Patterns"); all three
        sibling suites must be GREEN after this, BEFORE the script changes (the pre-S1-of-M2 script still makes only
        the probe, which satisfies "no call other than probe/bind-key/list-keys")
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[akt]*.py' 2>&1 | tail -1     # OK (Ran 23 tests)

Task 3: MODIFY scripts/bind-repeat.sh — replace the LAST LINE (S3's marker comment) with the bind_member block
  - RUN: sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh      # no output = clean
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # 0
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[akmt]*.py' -v 2>&1 | grep -E '^(Ran|OK|FAILED|FAIL:|ERROR:)'
        # expected: "Ran 32 tests", "OK"

Task 4: VALIDATE — Levels 1–4 below. Nothing else is written (no README change: item contract DOCS none).
```

### Implementation Patterns & Key Details

```sh
# ---- REPLACE the last line of scripts/bind-repeat.sh (S3's marker) with exactly this block ----
# P1.M2.T2.S1: the group binding (the repeatable member). P1.M2.T2.S2: the prefix dispatcher goes here.
bind_member() {
    # bind_member -> installs TABLE[KEY] -> COMMAND (-r) and proves it is listed. COMMAND is ONE argv element (the
    # user's tmux command list, separators included); it is never split or re-parsed here, never echoed in a diagnostic.
    case $COMMAND in
        ';') die "unsupported COMMAND (length 1) for KEY '$KEY' TABLE '$TABLE': a lone ';' is a tmux command separator and would unbind the key" \
             "write a tmux command such as 'resize-pane -L 2', or two joined by ';', e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2; display-message done'" ;;
    esac
    TMUX_ERR=$(tmux -N -S "$SOCKET" bind-key -r -T "$TABLE" -- "$KEY_ARG" "$COMMAND" 2>&1) || \
        die "cannot bind KEY '$KEY' in TABLE '$TABLE' (tmux exit $?): ${TMUX_ERR:-tmux printed no message}" \
            "check that '$KEY' is a tmux key name and '$TABLE' is a table of your own; see the README troubleshooting table"
    TMUX_LINE=$(tmux -N -S "$SOCKET" list-keys -1 -T "$TABLE" -- "$KEY_ARG" 2>&1) || \
        die "cannot confirm KEY '$KEY' in TABLE '$TABLE' after bind-key (tmux exit $?): ${TMUX_LINE:-tmux printed no message}" \
            "check that 'tmux list-keys -1 -T $TABLE' works on this server; see the README troubleshooting table"
}

bind_member
# P1.M2.T2.S2: the prefix dispatcher goes here (bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" \; send-keys -K \; refresh-client).
```

**Why this shape**: the `case` guard runs before tmux because tmux answers exit 0 while unbinding — nothing tmux
prints could reveal it and the proof would only say `unknown key: K` after the damage (fatal on reload: BR7).
`KEY_ARG` (S2) is used for both calls so `;` never becomes a separator; `--` precedes it so `-` is a key. Both
captures use `2>&1` because the only thing tmux prints on these paths is the one-line error; `$?` inside the `||`
operand is tmux's exit status (the assignment's status); `${VAR:-…}` keeps `set -u` safe when tmux is absent. The
proof's exit status is the whole check — `list-keys -1 -T T -- K` exits 1 (`invalid key: K` / `table T doesn't
exist`) precisely when the entry is absent.

```python
# ---- tests/test_adapter.py: the edits (against S3's version) ----
# (1) after the PROBE line:
# The P1.M2.T2.S1 install calls that follow the probe for an accepted declaration.
INSTALL = ("bind-key", "list-keys")
# (2) after other_calls():
    def install_calls(self):
        """tmux invocations that are neither the probe nor a P1.M2.T2 install call (bind-key, list-keys)."""
        return [argv for argv in self.other_calls() if len(argv) < 4 or argv[3] not in INSTALL]
# (3) test_valid_fields_exit_zero_silently, last line:
#        self.assertEqual(self.other_calls(), [])  # P1.M2.T1.S2/S3 install nothing; P1.M2.T2 adds the bind-key calls
#     →  self.assertEqual(self.install_calls(), [])  # the probe, then the P1.M2.T2.S1 install calls, nothing else
# (4) test_command_text_is_never_executed, last line:
#        self.assertEqual(self.other_calls(), [])  # the key-table probe only
#     →  self.assertEqual(self.install_calls(), [])  # the probe and the P1.M2.T2.S1 install calls only
# ---- tests/test_key.py (read_back), one line ----
#        self.assertEqual(self.other_calls(), [])  # P1.M2.T1.S3 reads the default key table once
#     →  self.assertEqual(self.install_calls(), [])  # the probe, then the P1.M2.T2.S1 install calls
# ---- tests/test_table.py, three lines (in test_valid_tables_pass_through_with_one_probe ×2, test_diagnostic_shape_is_final ×1) ----
#            self.assertEqual(self.tmux_argv()[before:], [PROBE_ARGV], table)   # exactly one call: the key-table read
#     →      calls = self.tmux_argv()[before:]   # the key-table read, then the P1.M2.T2.S1 install pair
#            self.assertEqual(calls[0], PROBE_ARGV, table)
#            self.assertEqual([argv[3] for argv in calls], ["show-options", "bind-key", "list-keys"], table)
#        self.assertEqual(self.tmux_argv()[-1][:4], ["-N", "-S", "/tmp/br s.sock", "show-options"])
#     →      probes = [argv for argv in self.tmux_argv() if argv[3] == "show-options"]   # the last declaration's probe
#            self.assertEqual(probes[-1][:4], ["-N", "-S", "/tmp/br s.sock", "show-options"])
#        self.assertNotIn(b"secret", open(self.log, "rb").read() if os.path.exists(self.log) else b"")
#     →      self.assertNotIn(b"secret", proc.stdout + proc.stderr)  # bind-key argv carries COMMAND; diagnostics never do
```

```python
# ---- tests/test_member.py (complete) ----
"""Group (member) binding tests for scripts/bind-repeat.sh (PRP P1.M2.T2.S1).

After the validators (P1.M2.T1.S1-S3) the adapter installs the repeatable member with
`tmux -N -S SOCKET bind-key -r -T TABLE -- KEY COMMAND`: COMMAND is ONE argv element (the
user's tmux command list, separators included) and is never split or re-parsed; KEY is the
S2 KEY_ARG (a literal ';' arrives as '\\;'). tmux's stderr is quoted in the P1.M2.T1.S1
diagnostic on failure; the entry is then proven with `list-keys -1 -T TABLE -- KEY`. A
lone ';' COMMAND is refused first: it is a tmux command separator that unbinds the key
silently. Shim tests pin the exact argv; private-server tests (brharness) pin what tmux
3.8a lists, replacement on re-run and that unrelated entries survive.
"""

import os
import subprocess
import unittest

import brharness
from test_adapter import SHAPE, AdapterCase, SH, SCRIPT, fields

BIND_ARGV = ["-N", "-S", "/tmp/br.sock", "bind-key", "-r", "-T", "resize-repeat", "--", "Left",
             "resize-pane -L 2"]
LIST_ARGV = ["-N", "-S", "/tmp/br.sock", "list-keys", "-1", "-T", "resize-repeat", "--", "Left"]
PROBE_ARGV = ["-N", "-S", "/tmp/br.sock", "show-options", "-gv", "key-table"]
# S1's recorder, answering by COMMAND WORD ($4 of every `-N -S <socket> <command>` call): the S3 key-table
# probe; bind-key / list-keys fail on demand with the message shape of the real tmux (exit 1, one stderr line).
SHIM_MEMBER = ('#!/bin/sh\n'
               '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\n'
               'case $4 in\n'
               'show-options) printf \'%s\\n\' "${TMUX_SHIM_KEYTABLE-root}" ;;\n'
               'bind-key) [ -z "${TMUX_SHIM_BIND_FAIL:-}" ] ||'
               ' { printf \'unknown key: %s\\n\' "$TMUX_SHIM_BIND_FAIL" >&2; exit 1; } ;;\n'
               'list-keys) [ -z "${TMUX_SHIM_LIST_FAIL:-}" ] ||'
               ' { printf \'invalid key: %s\\n\' "$TMUX_SHIM_LIST_FAIL" >&2; exit 1; } ;;\n'
               'esac\n'
               'exit 0\n')
BIND_REMEDY = ("check that '%s' is a tmux key name and 'resize-repeat' is a table of your own; "
               "see the README troubleshooting table")
LIST_REMEDY = ("check that 'tmux list-keys -1 -T resize-repeat' works on this server; "
               "see the README troubleshooting table")
LONE = ("write a tmux command such as 'resize-pane -L 2', or two joined by ';', "
        "e.g. bind-repeat Left resize-repeat 'resize-pane -L 2; display-message done'")


class MemberBindingTests(AdapterCase):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.ws.path("shim"), "tmux"), "w") as handle:  # same path, still executable
            handle.write(SHIM_MEMBER)

    def assert_died(self, args, problem, remedy, words, secret=None):
        """Exit 1, empty stdout, exactly `problem` + `remedy` in the S1 diagnostic, and the command words
        ($4) of the tmux calls made, in order. `secret` must not appear in the diagnostic."""
        proc = self.run_adapter(args)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(proc.stderr.decode())
        self.assertIsNotNone(match, proc.stderr)
        self.assertEqual((match.group("problem"), match.group("remedy")), (problem, remedy))
        self.assertEqual([argv[3] for argv in self.tmux_argv()], words)
        if secret is not None:
            self.assertNotIn(secret, proc.stderr.decode())
        return match

    def test_accepted_declaration_installs_the_member_then_proves_it(self):
        proc = self.run_adapter(fields())
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertEqual(self.tmux_argv(), [PROBE_ARGV, BIND_ARGV, LIST_ARGV])

    def test_command_is_one_argv_element_and_is_never_split(self):
        for command in ("resize-pane -L 2; display-message ok", "run-shell 'echo hi'", "resize-pane -D;",
                        "resize-pane -L 3;;display-message two", " ;display-message lead"):
            before = len(self.tmux_argv())   # the shim log accumulates within a test
            proc = self.run_adapter(fields(command=command))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), command)
            calls = self.tmux_argv()[before:]
            self.assertEqual((len(calls), len(calls[1])), (3, 10), command)   # bind-key argv: -N -S sock bind-key -r -T T -- K C
            self.assertEqual(calls[1][9], command, command)                  # the whole string as ONE element
            self.assertEqual(calls[2], LIST_ARGV, command)
        before = len(self.tmux_argv())
        self.assertEqual(self.run_adapter(fields(socket="/tmp/br s.sock")).returncode, 0)
        self.assertEqual([argv[2] for argv in self.tmux_argv()[before:]], ["/tmp/br s.sock"] * 3)   # alias socket

    def test_key_arg_forms_reach_both_calls_after_the_separator(self):
        for key, key_arg in ((";", "\\;"), ("-", "-"), ("C-x", "C-x"), ("M-Up", "M-Up"), (",", ",")):
            before = len(self.tmux_argv())
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)
            probe, bind, proof = self.tmux_argv()[before:]
            self.assertEqual(bind[4:], ["-r", "-T", "resize-repeat", "--", key_arg, "resize-pane -L 2"], key)
            self.assertEqual(proof[3:], ["list-keys", "-1", "-T", "resize-repeat", "--", key_arg], key)

    def test_bind_failure_quotes_tmux_with_key_table_and_remedy(self):
        self.env["TMUX_SHIM_BIND_FAIL"] = "NoSuchKey"
        self.assert_died(fields(key="NoSuchKey", command="resize-pane -L 2; touch /tmp/x"),
                         "cannot bind KEY 'NoSuchKey' in TABLE 'resize-repeat' (tmux exit 1): unknown key: NoSuchKey",
                         BIND_REMEDY % "NoSuchKey", ["show-options", "bind-key"], secret="/tmp/x")   # no proof call
        self.env["TMUX_SHIM_BIND_FAIL"] = "C-Nope"
        self.assert_died(fields(key="C-Nope", table="beta"),
                         "cannot bind KEY 'C-Nope' in TABLE 'beta' (tmux exit 1): unknown key: C-Nope",
                         BIND_REMEDY.replace("resize-repeat", "beta") % "C-Nope",
                         ["show-options", "show-options", "bind-key"])

    def test_unconfirmed_binding_fails_closed(self):
        self.env["TMUX_SHIM_LIST_FAIL"] = "Left"
        self.assert_died(fields(), "cannot confirm KEY 'Left' in TABLE 'resize-repeat' after bind-key "
                                   "(tmux exit 1): invalid key: Left", LIST_REMEDY,
                         ["show-options", "bind-key", "list-keys"])

    def test_lone_separator_command_is_refused_before_any_bind(self):
        self.assert_died(fields(command=";"), "unsupported COMMAND (length 1) for KEY 'Left' TABLE "
                                              "'resize-repeat': a lone ';' is a tmux command separator and "
                                              "would unbind the key", LONE, ["show-options"])
        self.assert_rejected(fields(command=";", key="Any"), "unsupported KEY 'Any'")          # validators win
        self.assert_rejected(fields(command=";", table="root"), "reserved TABLE 'root'")     # zero tmux calls


class MemberOnServerTests(unittest.TestCase):
    """A private pinned server (P1.M1.T1) and the REAL tmux binary: what the server lists is the contract."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.env = self.ws.env   # whitelisted: the real tmux on PATH, no TMUX, private HOME

    def adapter(self, key="Left", table="alpha", command="display-message hi"):
        argv = [SH, SCRIPT] + fields(key=key, table=table, command=command, socket=self.srv.socket_path)
        return subprocess.run(argv, env=self.env, capture_output=True, timeout=10)

    def lines(self, table):
        return self.srv.run("list-keys", "-1", "-T", table).stdout.splitlines()

    def test_commands_reach_the_server_as_one_command_list(self):
        cases = (("Left", "set-option -ag @trace A; display-message hi",
                  "bind-key -r -T alpha Left set-option -ag @trace A \\; display-message hi"),
                 ("Down", "resize-pane -D;", "bind-key -r -T alpha Down resize-pane -D --"),
                 ("Up", "resize-pane -L 3;;display-message two",
                  "bind-key -r -T alpha Up resize-pane -L 3 \\; display-message two"))
        for key, command, line in cases:
            proc = self.adapter(key=key, command=command)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), command)
            self.assertIn(line, self.lines("alpha"), command)

    def test_rerun_replaces_the_entry_and_leaves_other_entries(self):
        self.srv.run("bind-key", "-T", "alpha", "--", "X", "display-message unrelated")
        self.assertEqual(self.adapter(command="set-option -ag @trace A").returncode, 0)
        self.assertEqual(sorted(self.lines("alpha")), ["bind-key -T alpha X display-message unrelated",
                                                       "bind-key -r -T alpha Left set-option -ag @trace A"])
        self.assertEqual(self.adapter(command="set-option -ag @trace B").returncode, 0)   # reload: replaces
        self.assertEqual(sorted(self.lines("alpha")), ["bind-key -T alpha X display-message unrelated",
                                                       "bind-key -r -T alpha Left set-option -ag @trace B"])
        proc = self.adapter(command=";")   # refused before tmux: the existing entry survives
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        self.assertIn("unsupported COMMAND (length 1) for KEY 'Left' TABLE 'alpha'", proc.stderr.decode())
        self.assertIn("bind-key -r -T alpha Left set-option -ag @trace B", self.lines("alpha"))

    def test_literal_keys_and_tmux_failures_on_a_real_server(self):
        self.assertEqual(self.adapter(key=";", command="display-message semi").returncode, 0)
        self.assertEqual(self.adapter(key="-", command="display-message dash").returncode, 0)
        self.assertEqual(sorted(self.lines("alpha")), ["bind-key -r -T alpha - display-message dash",
                                                       "bind-key -r -T alpha \\; display-message semi"])
        proc = self.adapter(key="C-Nope", command="display-message x")
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        self.assertEqual(proc.stderr.decode(),
                         "tmux-bind-repeat: cannot bind KEY 'C-Nope' in TABLE 'alpha' (tmux exit 1): "
                         "unknown key: C-Nope; expected bind-repeat KEY TABLE ...COMMAND...; check that "
                         "'C-Nope' is a tmux key name and 'alpha' is a table of your own; see the README "
                         "troubleshooting table\n")
        self.assertEqual(len(self.lines("alpha")), 2)   # nothing bound for C-Nope


if __name__ == "__main__":
    unittest.main()
```

### Integration Points

```yaml
CONFIG: none
DATABASE: none
DOCS: none (item contract). Report for P1.M5.T3.S1: three new diagnostics — "unsupported COMMAND (length 1) … a
  lone ';'", "cannot bind KEY … (tmux exit N): <tmux message>", "cannot confirm KEY … after bind-key" — plus the
  README troubleshooting rows they imply.
HARNESS: tests/brharness.py byte-identical (md5 acbb3dbe685c8906cfe919110b13e748). tests/test_adapter.py gains
  INSTALL + install_calls() (the P1.M4 vocabulary for "an accepted declaration made only probe/bind/list calls").
CONTRACT (consumed by P1.M2.T2.S2/S3 — keep names, order, the silent success path):
  - bind_member: reads SOCKET, KEY, KEY_ARG, TABLE, COMMAND; dies via S1's die on the three rows; installs
    TABLE[KEY] as `bind-key -r` with COMMAND verbatim; proof by exit status of `list-keys -1 -T "$TABLE" -- "$KEY_ARG"`
  - file tail: parse_fields → validate_key → validate_table → validate_command → bind_member → S2 appends the
    dispatcher AFTER the new marker comment, reusing "$KEY_ARG" (with `--`) and "$TABLE"; S3 relies on native
    replacement (proven: re-binding a key replaces its single entry, other entries untouched)
  - call order for an accepted declaration: probe, bind-key, list-keys — all `tmux -N -S "$SOCKET"`
  - tests: MemberBindingTests, MemberOnServerTests, SHIM_MEMBER, assert_died are importable under
    `unittest discover -s tests`; tests/test_member.py owns the name test_member.py. Suggested names for the
    siblings: tests/test_dispatcher.py (S2), tests/test_reload.py (S3).
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh                 # no output = clean
grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # 0
ruff check tests/test_member.py tests/test_adapter.py tests/test_key.py tests/test_table.py        # All checks passed!
tail -2 scripts/bind-repeat.sh    # `bind_member` then the S2 marker comment
ls *.tmux tests/__init__.py 2>/dev/null | wc -l                                  # 0
md5sum tests/brharness.py                                                        # acbb3dbe685c8906cfe919110b13e748
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_member.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_member[^)]*\)//'
# expected: 9 "test_… ok" lines, "Ran 9 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_adapter.py' 2>&1 | tail -1   # OK (Ran 9 tests)
python3 -B -m unittest discover -s tests -p 'test_key.py'     2>&1 | tail -1   # OK (Ran 6 tests)
python3 -B -m unittest discover -s tests -p 'test_table.py'   2>&1 | tail -1   # OK (Ran 8 tests)
PYTHONPATH=tests python3 -c "from test_member import MemberBindingTests, MemberOnServerTests, SHIM_MEMBER; from test_adapter import AdapterCase, INSTALL; assert sum(n.startswith('test_') for n in dir(MemberBindingTests)) - 1 == 6; assert sum(n.startswith('test_') for n in dir(MemberOnServerTests)) - 1 == 3; assert INSTALL == ('bind-key', 'list-keys') and hasattr(AdapterCase, 'install_calls'); print('contract ok')"
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'   # full suite FROM THE REPO ROOT
#   timing-sensitive control tests can flake — rerun once; never touch tests/test_control.py
```

### Level 3: Integration Testing (a live private server, by hand)

```bash
# 3a. A throwaway server (no user config), the adapter from / with absolute paths, then what the server lists
D=$(mktemp -d /tmp/brm2XXXX); tmux -S "$D/s.sock" -f /dev/null new-session -d -s t -x 80 -y 24 "sleep 120"
B=/home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kLeft talpha 'cset-option -ag @trace A; display-message hi' x; echo "exit=$?"   # nothing / exit=0
tmux -N -S "$D/s.sock" list-keys -1 -T alpha -- Left      # bind-key -r -T alpha Left set-option -ag @trace A \; display-message hi
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kLeft talpha 'cresize-pane -L 4' x
tmux -N -S "$D/s.sock" list-keys -1 -T alpha -- Left      # bind-key -r -T alpha Left resize-pane -L 4   (replaced)
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock k';' talpha 'cdisplay-message semi' x
tmux -N -S "$D/s.sock" list-keys -1 -T alpha              # … \; display-message semi  (and the Left line, untouched)
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kC-Nope talpha 'cdisplay-message x' x; echo "exit=$?"
# tmux-bind-repeat: cannot bind KEY 'C-Nope' in TABLE 'alpha' (tmux exit 1): unknown key: C-Nope; expected bind-repeat KEY TABLE ...COMMAND...; check that 'C-Nope' is a tmux key name and 'alpha' is a table of your own; see the README troubleshooting table   / exit=1
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kLeft talpha 'c;' x; echo "exit=$?"
# tmux-bind-repeat: unsupported COMMAND (length 1) for KEY 'Left' TABLE 'alpha': a lone ';' is a tmux command separator and would unbind the key; expected …; write a tmux command such as 'resize-pane -L 2', or two joined by ';', e.g. bind-repeat Left alpha 'resize-pane -L 2; display-message done'   / exit=1
env -i PATH=/usr/bin:/bin sh $B s$D/nonexistent.sock kLeft talpha 'cresize-pane -L 4' x; echo "exit=$?"
# … cannot read the key-table option … (S3's fail-closed row: the probe runs first)   / exit=1
tmux -S "$D/s.sock" kill-session -t t; sleep 0.3; rm -rf "$D"    # teardown of the throwaway server (owned socket only)
# 3b. Isolation, before AND after Level 2:
git status --porcelain | grep -v '^.. plan/'   # exactly:  M scripts/bind-repeat.sh  M tests/test_adapter.py  M tests/test_key.py  M tests/test_table.py  ?? tests/test_member.py
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l   # 0 when idle (servers are stopped by cleanup)
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs (~4 s: three private servers):
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_[akmt]*.py' 2>&1 | tail -1; done   # OK / OK / OK (Ran 32 tests)
# 4b. Mutations on a SCRATCH COPY (never the real files; SCRIPT derives from __file__, so the copy is self-contained):
M=/tmp/brmut6; rm -rf $M && mkdir -p $M && cp -r scripts tests $M/
run() { python3 -B -m unittest discover -s $M/tests -p 'test_member.py' 2>&1 | grep -E '^(FAIL|ERROR):|^OK|^FAILED' | sed -E 's/ \(test_member[^)]*\)//' | tr '\n' ' '; echo; }
restore() { cp scripts/bind-repeat.sh $M/scripts/bind-repeat.sh; }
restore; sed -i 's/bind-key -r -T "\$TABLE" -- /bind-key -r -T "$TABLE" /' $M/scripts/bind-repeat.sh; echo "(a) no -- before KEY:"; run
#   expected: FAIL test_accepted…, test_command_is_one…, test_key_arg_forms…, test_literal_keys… (the '-' key) … FAILED
restore; sed -i 's/bind-key -r -T/bind-key -T/' $M/scripts/bind-repeat.sh; echo "(b) -r dropped:"; run
#   expected: FAIL test_accepted…, test_command_is_one…, test_key_arg_forms…, test_commands_reach…, test_rerun…, test_literal_keys… (failures=6)
restore; sed -i 's/"\$KEY_ARG" "\$COMMAND"/"$KEY_ARG" $COMMAND/' $M/scripts/bind-repeat.sh; echo "(c) COMMAND split:"; run
#   expected: FAIL test_command_is_one… (len 10 / element check), test_accepted… … FAILED
restore; python3 - "$M/scripts/bind-repeat.sh" <<'EOF'
import sys; p = sys.argv[1]; s = open(p).read()
old = '    TMUX_LINE=$(tmux -N -S "$SOCKET" list-keys -1 -T "$TABLE" -- "$KEY_ARG" 2>&1) || \\\n        die "cannot confirm KEY \'$KEY\' in TABLE \'$TABLE\' after bind-key (tmux exit $?): ${TMUX_LINE:-tmux printed no message}" \\\n            "check that \'tmux list-keys -1 -T $TABLE\' works on this server; see the README troubleshooting table"\n'
assert old in s; open(p, "w").write(s.replace(old, ''))
EOF
echo "(d) proof removed:"; run     # expected: FAIL test_unconfirmed_binding_fails_closed … FAILED
restore; sed -i "s/        ';') die/        NEVER) die/" $M/scripts/bind-repeat.sh; echo "(e) lone-';' guard removed:"; run
#   expected: FAIL test_lone_separator…, test_rerun_replaces… … FAILED
restore; sed -i 's/list-keys -1 -T "\$TABLE" -- /list-keys -1 -T "$TABLE" /' $M/scripts/bind-repeat.sh; echo "(f) no -- in list-keys:"; run
#   expected: FAIL test_key_arg_forms…, test_accepted…, test_literal_keys… (the '-' key) … FAILED
restore; sed -i 's/"\$COMMAND" 2>&1) || \\/"$COMMAND" 2>\\&1) || true \\/' $M/scripts/bind-repeat.sh; echo "(g) bind failure swallowed:"; run
#   expected: FAIL test_bind_failure… (exit 0 instead of 1; proof call made) … FAILED
restore; run; rm -rf $M                   # expected: OK
# 4c. Sibling suites keep their strict rejection assertions:
grep -c 'assert_rejected' tests/test_adapter.py tests/test_key.py tests/test_table.py | tr '\n' ' '; echo   # unchanged counts
grep -n 'other_calls() == \[\]' tests/test_member.py | wc -l   # 0 (this item's failures use assert_died)
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n` + `shellcheck scripts/bind-repeat.sh` clean; bashism grep 0; `ruff check` clean on the four test files
- [ ] `test_member.py` → `Ran 9 tests`, `OK`, zero skips, ×3; `test_adapter.py` 9 OK; `test_key.py` 6 OK; `test_table.py` 8 OK
- [ ] Full suite green from the repo root (or a non-reproducing timing flake in `test_control.py` — rerun once, report, never touch)
- [ ] `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748`; no `tests/__init__.py`; no root `*.tmux`
- [ ] Mutations (a)–(g) fail at least the named tests on the scratch copy

### Feature Validation

- [ ] Accepted declaration: exit 0, silent, exactly probe → `bind-key -r -T "$TABLE" -- "$KEY_ARG" "$COMMAND"` → `list-keys -1 -T "$TABLE" -- "$KEY_ARG"`, all on the alias socket; COMMAND ONE element
- [ ] The three failure rows byte-exact: one stderr line (S1 SHAPE), exit 1, empty stdout, COMMAND never echoed; no proof call after a failed bind
- [ ] Private server: `\;` rendering, `--` for a trailing separator, `;;` collapse, replacement on re-run, unrelated entry untouched, `\;` and `-` keys bound, real `unknown key:` quoted, lone `;` refused with the entry preserved
- [ ] Check order: S1 → S2 → S3 rejections still make zero calls other than the probe; this item's failures make exactly the calls listed

### Code Quality Validation

- [ ] Block is POSIX sh: `case`, `$(…) || die`, parameter expansion only; no `local`/arrays/`[[`/`eval`/`${var//}`; nothing above the S3 marker changed; no output/exit on success
- [ ] Test module follows `tests/test_adapter.py` style (docstring naming the PRP, stdlib, %-formatting, ≤100 cols); imports the S1 contract instead of copying it; sibling tests changed only by the listed assertion edits
- [ ] No README/config/PRD/SPEC change; no server option is set anywhere (BR4)

### Documentation & Deployment

- [ ] Trailing comment pins the S2 insertion point (dispatcher after `bind_member`, `"$KEY_ARG"` with `--`, `"$TABLE"`)
- [ ] Result reports the three new diagnostics for P1.M5.T3.S1 and the `install_calls()` vocabulary for P1.M4

---

## Anti-Patterns to Avoid

- ❌ Don't pass COMMAND as `$COMMAND` (unquoted) or `eval` it — one argv element, verbatim; a bare `;` element is a CLI separator that binds the first command and executes the rest
- ❌ Don't omit `--` before the key in either call (`-` is a real key; list-keys reads a dash as a flag)
- ❌ Don't hand tmux a lone `;` COMMAND or any empty command list — bind-key UNBINDS silently with exit 0
- ❌ Don't compare `list-keys` output to the user's bytes — tmux renders `\;` and `--`; test tmux's rendering
- ❌ Don't echo COMMAND in any diagnostic (S1); quote tmux's stderr and name KEY/TABLE instead
- ❌ Don't add an output-prefix check to the proof (exit status is the contract; it would force every sibling shim to answer list-keys)
- ❌ Don't loosen `assert_rejected`/`other_calls()` — rejections must still make zero non-probe calls; only the listed success-path assertions change
- ❌ Don't edit `tests/brharness.py`, `tests/test_control.py`, README.md, PRD.md or SPEC.md; don't bind anything in `prefix` (P1.M2.T2.S2)
- ❌ Don't run the full suite from a scratch copy; don't skip the failing-first run (Task 1) or the mutations (Level 4)

---

**Confidence Score**: 9/10 — every argv → exit/stderr/`list-keys` shape was reproduced on a private tmux 3.8a server
(notes §1), including the silent-unbind hazard and the `--`/`\;` requirements; the test file and sibling edits are
written against S3's byte-exact end state and each mutation's kill set is reasoned from the assertions. Residual
risk: S3 is "Implementing" in parallel — if its trailing marker or `probe_test_table.py` drift, Task 0's diffs
stop the agent before any edit; `list-keys` line ORDER inside a table is not relied on (server tests sort);
`/bin/dash` is not installed, so dash-cleanliness is by inspection.
