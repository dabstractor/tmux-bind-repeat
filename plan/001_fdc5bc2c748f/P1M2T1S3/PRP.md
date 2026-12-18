---
name: "PRP P1.M2.T1.S3 — TABLE and COMMAND validation; diagnostic format (scripts/bind-repeat.sh, tests/test_table.py, README.md)"
description: |
Adds the TABLE gate to the config-time adapter `scripts/bind-repeat.sh` (POSIX sh, `set -u`) right after
P1.M2.T1.S2's `validate_key`, plus its suite `tests/test_table.py` (unittest, stdlib only, imports the S1 test
contract) and the README rules/troubleshooting text. TABLE is refused — through S1's `die PROBLEM REMEDY`
(`tmux-bind-repeat: …; expected bind-repeat KEY TABLE ...COMMAND...; …`, exit 1, nothing on stdout) — when it
contains a control character, newline or non-ASCII byte (reported by LENGTH only, never echoed), when it fails
`LC_ALL=C grep -E '^[A-Za-z0-9_][A-Za-z0-9_-]*$'`, when it is `root`, `prefix`, `copy-mode`, `copy-mode-vi` or
`view-mode`, or when it equals the server's effective default key table, read live with
`tmux -N -S "$SOCKET" show-options -gv key-table` — the ONLY tmux call validation makes; an unreadable option fails
closed. `validate_command` restates S1's nonblank/no-extra rules. Because that live read happens on the success
path, two sibling-test assertions are relaxed to "no tmux call other than the key-table probe"
(`AdapterCase.tmux_argv`/`other_calls` in tests/test_adapter.py; one assertion and one fixture value in
tests/test_key.py). No bind-key call (P1.M2.T2), no alias/entry point (P1.M3).
---

## Goal

**Feature Goal**: make `bind-repeat KEY TABLE 'COMMAND'` refuse any TABLE that is not "a safe user-owned table
name" (SPEC.md line 50: ASCII `[A-Za-z0-9_][A-Za-z0-9_-]*`, case-sensitive; not `root`, `prefix`, `copy-mode`,
`copy-mode-vi`, `view-mode`; not the effective default key table) — locally, with the BR8 diagnostic shape, before
anything is bound — and hand P1.M2.T2 a validated, verbatim TABLE and COMMAND plus the server's default table
(`DEFAULT_TABLE`) for the nonmember reset.

**Deliverable**: MODIFY `scripts/bind-repeat.sh` (replace S2's trailing marker comment with `validate_table`,
`validate_command`, their calls and a new trailing marker — byte-exact in `research/s3_block.sh` / end state in
`research/probe_bind_repeat.sh`); CREATE `tests/test_table.py` (8 tests in `TableValidationTests(AdapterCase)`,
byte-exact in `research/probe_test_table.py`); MODIFY `tests/test_adapter.py` (one constant, two methods, three
assertions — `research/test_adapter.diff`) and `tests/test_key.py` (one assertion, one fixture value —
`research/test_key.diff`); MODIFY `README.md` (declaration-rules paragraph + one-row troubleshooting table).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_table.py' -v` → `Ran 8 tests … OK` three
times in a row; `test_adapter.py` → `Ran 9 tests OK`, `test_key.py` → `Ran 6 tests OK`; full suite green from the
repo root; `shellcheck scripts/bind-repeat.sh` clean; `ruff check tests/test_table.py tests/test_adapter.py
tests/test_key.py` clean; `sh scripts/bind-repeat.sh s/tmp/x.sock kLeft troot 'cresize-pane -L 2' x; echo $?` (with a
PATH shim that answers `show-options` with `root`) prints exactly
`tmux-bind-repeat: reserved TABLE 'root' for KEY 'Left': built-in tmux key tables are not owned by bind-repeat; expected bind-repeat KEY TABLE ...COMMAND...; choose a table name of your own, e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'`
then `1`; every rejection: exit 1, empty stdout, ONE stderr line, no `bind-key` call; mutations (a)–(f) each fail
exactly the named tests on a scratch copy; `git status --porcelain | grep -v '^.. plan/'` shows exactly
` M README.md`, ` M scripts/bind-repeat.sh`, ` M tests/test_adapter.py`, ` M tests/test_key.py`, `?? tests/test_table.py`.

## User Persona

**Target User**: the implementing agent; then P1.M2.T2.S1/S2 (consume `TABLE`, `COMMAND`, `DEFAULT_TABLE` in the
two `bind-key` calls and the dispatcher), P1.M4.T2.S2 (adversarial fixtures: reserved names, injection text in
TABLE, a session whose `key-table` collides), P1.M5.T3.S1 (README consolidation).

**Use Case**: config-load time, once per `bind-repeat` declaration, inside the running server (the alias passes
`s#{q:socket_path}`). The user may have written anything as TABLE — a fresh name (`resize-repeat`), a built-in
(`root`, `prefix`), a name with a space/semicolon/`#{…}`/newline, a dash-leading name, their own `key-table`.

**User Journey**: (1) user writes `bind-repeat Left root 'resize-pane -L 2'` → (2) S1 strips the tags, S2 accepts
the key → (3) `validate_table` refuses `root` by name with a remedy; nothing is bound, nothing is called → only
that declaration fails and the next line loads normally. For `bind-repeat Left resize-repeat …` the adapter asks
the server once for `key-table` (`root`), accepts, and P1.M2.T2 binds.

**Pain Points Addressed**: TABLE is the only user field interpolated into the dispatcher (`switch-client -T
<TABLE>` in P1.M2.T2.S2) — a newline or `;` there would inject tmux syntax at bind time; a built-in or the
server's default `key-table` would make every member globally reachable (BR3) or hijack another table; tmux
creates any table name on first bind, so it would never complain. All are now caught before tmux with one
actionable line.

## Why

- **Business value**: BR1 ("a safe user-owned table name"), BR3 (no bare-key reachability of other groups),
  BR8 ("Bad input is local to the offending declaration. Give the offending key/table … and a remedy. Do not run
  malformed command text").
- **Integration**: consumes `KEY`, `KEY_ARG`, `TABLE`, `COMMAND`, `EXTRA`, `SOCKET`, `die` and the exported
  `LC_ALL=C` left by S1 + S2; produces validated `TABLE`/`COMMAND`, `KEY_ARG` and the new global `DEFAULT_TABLE`
  for M2.T2. Runs after ALL S1 checks and both KEY rules — their messages win when several fields are bad.
- **Problems solved**: the grep-is-line-oriented hole (`a\nb` passes `grep -E` as two valid lines — proven below),
  reserved names that do not exist yet on a fresh server (`view-mode`), the live `key-table` collision, and the
  fail-closed behaviour when the option cannot be read.

## What

1. **Input**: globals exactly as left by S2's `validate_key` (S1 has already refused an empty TABLE, a blank
   COMMAND and any nonempty EXTRA; S2 the bad KEYs). `LC_ALL=C` is already exported; `validate_table` sets it again.
2. **Checks (pinned order, first failure wins, each via S1's `die`, exit 1, nothing on stdout, no `bind-key`)**:

| # | Trigger | PROBLEM | REMEDY | tmux calls made |
| --- | --- | --- | --- | --- |
| 1 | TABLE contains a byte outside `[:print:]` under `LC_ALL=C` (control chars, newline, tab, DEL, every byte ≥ 0x80) | `invalid TABLE (length N) for KEY 'K': control characters, newlines and non-ASCII bytes are not a table name` — N = `${#TABLE}` in bytes; TABLE never echoed | `write a table name of ASCII letters, digits, '_' and '-', e.g. bind-repeat K resize-repeat 'resize-pane -L 2'` | 0 |
| 2 | TABLE fails `^[A-Za-z0-9_][A-Za-z0-9_-]*$` (leading `-`, space, `;` `.` `/` `'` `$` `#{}` `,` `=` `+` `\` …) | `invalid TABLE 'T' for KEY 'K': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'` | same as 1 | 0 |
| 3 | TABLE is exactly `root`, `prefix`, `copy-mode`, `copy-mode-vi` or `view-mode` (case-sensitive: `Root`, `PREFIX` pass) | `reserved TABLE 'T' for KEY 'K': built-in tmux key tables are not owned by bind-repeat` | `choose a table name of your own, e.g. bind-repeat K resize-repeat 'resize-pane -L 2'` | 0 |
| 4 | `tmux -N -S "$SOCKET" show-options -gv key-table` exits nonzero | `cannot read the key-table option for KEY 'K' TABLE 'T' (tmux exit N)` | `check that 'tmux show-options -gv key-table' works on this server; see the README troubleshooting table` | 1 (the read) |
| 5 | TABLE equals the value read in #4 (`$(…)` strips the trailing newline) | `reserved TABLE 'T' for KEY 'K': it is this server's default key table (key-table)` | same as 3 | 1 (the read) |

3. **Success**: `TABLE` and `COMMAND` unchanged (byte for byte), `DEFAULT_TABLE` = the option value (kept as a
   global: G16 — nonmember resets go to that table, not necessarily `root`), exit 0, no output, exactly one tmux
   call — the read. `validate_command` then restates S1's two COMMAND rules with S1's exact texts (blank COMMAND
   by `*[![:space:]]*`, nonempty EXTRA); both are unreachable after `parse_fields` by construction and exist so the
   gate holds for any caller that reaches the validators by another path (precedence is pinned by tests instead).
4. **Accepted TABLEs (verified)**: `resize-repeat`, `alpha`, `a`, `_`, `_x`, `A1-b_C`, `Root`, `PREFIX`, `root2`,
   `prefix-x`, `copy-mode2`, `view-mode-x`. **Left to tmux**: nothing — TABLE has no second grammar.
5. **Out of scope**: any `bind-key`/`switch-client` call and the `--` separator (P1.M2.T2); the alias/entry point
   (P1.M3); a per-session `key-table` override (the read is the GLOBAL value — `show-options -g`; report as a
   limit); `prefix1` (not in the SPEC list — report for P1.M5.T4.S2); a COMMAND that is a bare `;` argv element
   (a tmux CLI separator, like KEY's `;` — M2.T2's boundary, noted there).

### Success Criteria

- [ ] `tests/test_table.py` has exactly the 8 tests below and passes 3× (`Ran 8 tests`, `OK`, zero skips); `test_adapter.py` `Ran 9 OK`; `test_key.py` `Ran 6 OK`
- [ ] All five PROBLEM rows reproduce byte-exact (one stderr line matching S1's `SHAPE`, exit 1, empty stdout); TABLE bytes of a rule-1 rejection appear nowhere in stderr; COMMAND text is never echoed
- [ ] Valid declarations make exactly one tmux call, `["-N","-S",<alias socket>,"show-options","-gv","key-table"]`, and nothing else; rules 1–3 make zero calls
- [ ] Check order pinned: S1's `empty KEY`/`blank COMMAND`/`unexpected extra argument`, then S2's KEY rules, win over every TABLE rule
- [ ] `shellcheck scripts/bind-repeat.sh` clean; refined bashism grep → 0; `ruff check` clean on the three test files
- [ ] `tests/brharness.py` md5 unchanged (`acbb3dbe685c8906cfe919110b13e748`); `tests/test_adapter.py` differs from S1's version ONLY by `research/test_adapter.diff`; `tests/test_key.py` from S2's ONLY by `research/test_key.diff`
- [ ] README.md contains the "Declaration rules." paragraph and the "Bad declaration" troubleshooting row (and nothing else changed)
- [ ] Level 4 mutations (a)–(f) each make exactly the named tests FAIL on a scratch copy

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the exact block to insert (ran as part of the merged script on this host: `sh -n` + shellcheck clean, 0
bashisms), its exact end state to diff against, the complete test file (ran green 3×, ruff clean), the exact
sibling-test edits (both suites green after them), the verified messages, the reasons behind each rule, the
README text, and the mutation proofs are all included. The only dependency is the S2 file, whose marker line
preflight checks byte-exactly.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/P1M2T1S3/research/s3_block.sh
  why: THE text to insert — replaces S2's trailing marker comment (the last line of scripts/bind-repeat.sh). Byte-exact.
  pattern: validate_table: LC_ALL=C → case *[![:print:]]* → die (length only) → printf | LC_ALL=C grep -E -q regex
           || die (name echoed) → case built-in list → die → DEFAULT_TABLE=$(tmux -N -S "$SOCKET" show-options -gv
           key-table) || die (tmux exit $?) → [ "$TABLE" != "$DEFAULT_TABLE" ] || die; validate_command (S1's two
           texts); `validate_table` / `validate_command` calls; new trailing marker for P1.M2.T2.
  gotcha: keep the `|| \` continuations exactly; keep the new trailing comment (M2.T2 inserts after it).
- file: plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_bind_repeat.sh
  why: S2's expected end state + the block — the expected END STATE of scripts/bind-repeat.sh
       (`diff scripts/bind-repeat.sh research/probe_bind_repeat.sh` → identical).
  gotcha: verified sh -n + shellcheck clean; do not "improve" it (no set -e, no local, no [[ ]], no ${var//}).
- file: plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_test_table.py
  why: the complete tests/test_table.py — copy verbatim (8 tests OK ×3, ruff clean). Imports SHAPE, AdapterCase,
       SH, SCRIPT, fields from test_adapter; defines DUMP_TABLE, SHIM_TABLE (answers the probe), INVALID, OWN,
       PROBE_ARGV, PROBE_READ; class TableValidationTests(AdapterCase) with read_back / assert_probe_rejected.
  gotcha: the shim log ACCUMULATES within a test — assert `tmux_argv()[before:]` after each adapter run; the
           key-table value is shim-provided via env TMUX_SHIM_KEYTABLE (default root) and failure via
           TMUX_SHIM_KEYTABLE_FAIL.
- file: plan/001_fdc5bc2c748f/P1M2T1S3/research/test_adapter.diff
  why: unified diff of tests/test_adapter.py (S1 version → S3 version): PROBE constant, tmux_argv(), other_calls(),
       assert_rejected/success assertions ignore the probe. Apply with `patch` or by the four edits in Task 2.
  gotcha: S1's test_adapter.py md5 before = 0e6f39d813c6d71b3de25f74d6996c22 (S2 does not touch it). If the diff
           does not apply, STOP and report — do not improvise.
- file: plan/001_fdc5bc2c748f/P1M2T1S3/research/test_key.diff
  why: unified diff of tests/test_key.py vs S2's research/probe_test_key.py: read_back's `tmux_calls() == 0` →
       `other_calls() == []`; fixture `table="a;b"` (now invalid) → `table="alpha"`.
  gotcha: apply AFTER S2 committed its tests/test_key.py; if S2's file differs from its probe, apply the two
           edits by hand at the shown lines.
- file: plan/001_fdc5bc2c748f/P1M2T1S3/research/notes.md
  why: §1 verified facts (grep false-accepts a\nb; $?) in || die; key-table prints root\n; prefix1/view-mode absent
       on a fresh server), §2 the integration hazard, §3 messages, §4 mutations, §5 full-suite note.
- file: scripts/bind-repeat.sh   (after P1.M2.T1.S2)
  why: the file you modify. Its last line is EXACTLY
       `# P1.M2.T1.S3: TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here (use -- "$KEY_ARG").`
       and the line above is `validate_key`. `die PROBLEM REMEDY` prints one line to >&2 and exits 1.
  pattern: S1/S2 style — functions with `case`, `[ … ] || die "…" "…"`, no output on the success path, no exit on success.
  gotcha: do not change anything above the marker.
- file: tests/test_adapter.py   (SH, SCRIPT, SHIM, DUMP, SHAPE, fields(), class AdapterCase)
  why: the importable contract this item extends: run_adapter(args) → CompletedProcess; tmux_calls() → int;
       assert_rejected(args, problem_fragment, secret=None) → SHAPE match; self.env is the whitelisted env dict.
  gotcha: only the diff changes it; never invoke the script by path — always /bin/sh SCRIPT; brharness.py untouched.
- file: plan/001_fdc5bc2c748f/P1M2T1S2/PRP.md   ("Contract" under Integration Points)
  why: what S2 leaves behind: KEY_ARG ('\;' iff KEY == ';'), LC_ALL=C exported, check order S1 → KEY whitespace/control
       → KEY pseudo-key → (this item) → (M2.T2) tmux; M2.T2 always binds as `-- "$KEY_ARG"`.
- file: SPEC.md   (lines 50 and 111)
  why: normative TABLE rule (regex, reserved names, "only user field interpolated into the generated dispatcher;
       validate it first under a deterministic locale") and the diagnostics contract (prefix, offending argument,
       expected syntax, remedy, never echo command text, no output on success).
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md   (G16)
  why: reserved set = the five names + `show-options -gv key-table` read at validation time; nonmember resets go
       to that table — hence DEFAULT_TABLE is kept for M2.T2.S2.
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§4)
  why: the alias protocol (`#{q:N}` quoting; a nonempty 4th argument is detectable, an empty one is not;
       run-shell shows helper output, so success must print nothing).
- file: README.md
  why: the file to document (Task 4): insert the rules paragraph after "Pick your own keys."; append the
       troubleshooting section. P1.M5.T3.S1 consolidates the release rewrite.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap09.html#tag_09_03_05
  why: [:print:] = printable bytes (0x20–0x7E under LC_ALL=C); bracket classes and `!` negation in `case` patterns.
  critical: [:print:] INCLUDES space — space reaches grep and is refused by name (rule 2), not by length.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/grep.html#tag_20_71
  why: grep matches LINE by line and `-q` only sets the exit status; `-E` ERE anchors; LC_ALL=C gives byte ranges.
  critical: `a\nb` is two lines that each match — grep alone cannot refuse it (the case guard does).
- url: https://man.openbsd.org/tmux.1#show-options   (tmux 3.8a)
  why: `-g` reads the global value; `-v` value only; `-gv key-table` prints `root\n` on a fresh server.
- url: https://man.openbsd.org/tmux.1#bind-key   (KEY BINDING / key-table option)
  why: key tables are created on first bind (prefix1/view-mode do not exist on a fresh server); `key-table` is a
       session option whose global value is the effective default at config time.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, unittest, stdlib only)
scripts/
  bind-repeat.sh      # S1 + S2: set -u; die, untag, parse_fields, validate_key; ends with `validate_key` + the S3 marker comment
tests/
  test_adapter.py     # S1: AdapterCase, fields(), SHIM, DUMP, SHAPE; 9 tests — this item changes it ONLY by research/test_adapter.diff
  test_key.py         # S2: KeyValidationTests, read_back, DUMP_KEY; 6 tests — changes ONLY by research/test_key.diff
  test_table.py       # does not exist yet (this item creates it)
  brharness.py test_isolation.py test_server.py test_client.py test_fixtures.py test_control.py   # untouched
README.md             # design-stage README: title, examples, three links, Tubular note — no rules, no troubleshooting yet
plan/001_fdc5bc2c748f/P1M2T1S3/research/   # s3_block.sh, probe_bind_repeat.sh, probe_test_table.py, test_adapter.diff, test_key.diff, notes.md
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
scripts/
  bind-repeat.sh      # MODIFIED: + validate_table(), validate_command() and their calls after `validate_key`; new trailing marker
tests/
  test_table.py       # NEW: TableValidationTests(AdapterCase) — 8 tests (valid tables + one probe, invalid by name,
                      #      control/non-ASCII by length, built-in names, live default table, unreadable option,
                      #      check order, diagnostic shape)
  test_adapter.py     # MODIFIED (diff only): PROBE, tmux_argv(), other_calls(); assertions ignore the probe
  test_key.py         # MODIFIED (diff only): read_back ignores the probe; fixture table "a;b" → "alpha"
  brharness.py …      # UNCHANGED (md5 identical)
README.md             # MODIFIED: "Declaration rules." paragraph + "## Troubleshooting" table with the "Bad declaration" row
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: grep is LINE-oriented. `printf '%s\n' "$(printf 'a\nb')" | LC_ALL=C grep -E -q '^[A-Za-z0-9_][A-Za-z0-9_-]*$'`
#   exits 0 (false accept). The `case $TABLE in *[![:print:]]*)` guard runs FIRST and refuses newline/control/non-ASCII
#   bytes by length — never echoed, so the diagnostic stays one line (S1's SHAPE; run-shell shows it in view mode).
# CRITICAL: the key-table read happens on the SUCCESS path — it is the only tmux call this item makes, but it IS a
#   call. S1's and S2's "zero tmux calls" assertions therefore move to `other_calls() == []` (exactly the probe is
#   ignored: `-N -S <any socket> show-options -gv key-table`). S1's own rejections still make zero calls.
# CRITICAL: S2's test_literal_semicolon_is_escaped uses table="a;b" — a table S3 now refuses. Change the fixture to
#   "alpha" (that test is about KEY, not TABLE).
# CRITICAL: the shim log accumulates within one test (setUp gives each test a fresh workspace). Assert
#   `tmux_argv()[before:]` after a run, not the whole log.
# CRITICAL: `-N` (do not start a server) + `-S "$SOCKET"` mirror the house call shape pinned for M2.T2; a nonzero
#   exit of the read FAILS CLOSED with "(tmux exit N)" — `$?` inside the `|| die` operand is the read's status.
# GOTCHA: key-table is a SESSION option; `show-options -gv` reads the GLOBAL value. A per-session `set key-table
#   foo` override is not seen (config-time, server-wide validation). Report as a limit for P1.M5.T3.S1.
# GOTCHA: root/prefix/copy-mode/copy-mode-vi/view-mode are refused BY NAME (case-sensitive) before any tmux call;
#   view-mode does not exist on a fresh 3.8a server and prefix1 is NOT in the SPEC list — report, do not add.
# GOTCHA: TABLE in the rule-2/3/5 messages is echoed in single quotes (may contain ' $ # { } — printf '%s' prints
#   them literally); rule 1 never echoes. COMMAND is never echoed anywhere (S1) — the remedy's example mentions
#   'resize-pane -L 2', which is why tests use secret= words not present in the remedy.
# GOTCHA: shellcheck flags nothing here; the refined bashism grep `\[\[[^:]` false-positives on POSIX classes —
#   use the S2 form (expected: 0). /bin/dash is not installed: dash-cleanliness is by inspection (no local, arrays,
#   [[ ]], eval, ${var//}, $(...) only on the fixed read).
# GOTCHA: running the full suite from a SCRATCH COPY fails test_repo_root_points_at_the_checkout (it asserts the
#   checkout root) — run the full suite from the repo root; scratch copies are for mutations only.
# GOTCHA: never create a root-level *.tmux or tests/__init__.py; never invoke the script by path; no exec bit needed.
```

## Implementation Blueprint

### Data models and structure

```sh
# scripts/bind-repeat.sh after this item (tail of the file)
parse_fields "$@"     # S1: sets SOCKET KEY TABLE COMMAND EXTRA; dies on shape errors
validate_key          # S2: KEY content gate → KEY_ARG; dies on the two KEY rules; exports LC_ALL=C
validate_table        # S3 (this item): TABLE gate; sets DEFAULT_TABLE; dies on the five TABLE rules (one tmux read)
validate_command      # S3: restates S1's blank-COMMAND / no-EXTRA rules
# P1.M2.T2: the two bind-key calls go here (always -- "$KEY_ARG"; pass "$TABLE" and "$COMMAND" verbatim).
# globals after this item: KEY_ARG (S2), TABLE, COMMAND (verbatim), DEFAULT_TABLE (the server's key-table value)
```

```python
# tests/test_table.py
DUMP_TABLE        # '. "$0" "$@"; printf \'%s\\0\' "$TABLE" "$KEY_ARG" "$COMMAND"'  (read-back contract of this item)
SHIM_TABLE        # S1's recording shim + answers `show-options` with ${TMUX_SHIM_KEYTABLE-root}, or exits
                  # $TMUX_SHIM_KEYTABLE_FAIL when set (fail-closed test)
PROBE_ARGV        # ["-N", "-S", "/tmp/br.sock", "show-options", "-gv", "key-table"]  — the only call on success
INVALID, OWN, PROBE_READ   # the three REMEDY texts
class TableValidationTests(AdapterCase): setUp (rewrite shim) / read_back / assert_probe_rejected / 8 tests
# tests/test_adapter.py (diff): PROBE = ["-N", "-S", None, "show-options", "-gv", "key-table"];
#   tmux_argv() -> list of argv lists (str); other_calls() -> those not matching PROBE
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes) — proves S2 landed exactly as its PRP says
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
  - RUN: git status --porcelain | grep -v '^.. plan/'        # expected: empty (S1+S2 committed); else inspect, don't overwrite
  - RUN: tail -1 scripts/bind-repeat.sh                      # must be EXACTLY the S2 marker (YAML refs); line above = `validate_key`
  - RUN: grep -c 'def test_' tests/test_key.py; md5sum tests/brharness.py tests/test_adapter.py
        # expected: 6; acbb3dbe685c8906cfe919110b13e748 brharness.py; 0e6f39d813c6d71b3de25f74d6996c22 test_adapter.py
  - RUN: diff tests/test_key.py plan/001_fdc5bc2c748f/P1M2T1S2/research/probe_test_key.py && echo same   # expected: same (or note drift)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[ak]*.py' 2>&1 | tail -1      # OK (Ran 15 tests)
  - RUN: patch --dry-run -p0 tests/test_adapter.py < research/test_adapter.diff (from the item dir)   # "succeeded"

Task 1: CREATE tests/test_table.py — copy research/probe_test_table.py verbatim (also reproduced below); must FAIL first
  - RUN: ruff check tests/test_table.py && python3 -B -m unittest discover -s tests -p 'test_table.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'
    EXPECT FAILED (no validate_table yet: root accepted → exit 0 instead of 1; 6 tests fail)

Task 2: RELAX the sibling assertions (both suites must still be GREEN after this, before the script changes)
  - RUN: cd plan/001_fdc5bc2c748f/P1M2T1S3/research && patch -p0 ../../../../tests/test_adapter.py < test_adapter.diff
        && patch -p0 ../../../../tests/test_key.py < test_key.diff && cd -     # or apply the four + two edits below by hand
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[ak]*.py' 2>&1 | tail -1      # expected: OK (Ran 15 tests)
        # the pre-S3 script makes no tmux call, so "no call other than the probe" is still true

Task 3: MODIFY scripts/bind-repeat.sh — replace the LAST LINE (the S2 marker comment) with research/s3_block.sh
  - RUN: diff scripts/bind-repeat.sh plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_bind_repeat.sh   # expected: no output
  - RUN: sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh                          # no output = clean
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[atk]*.py' -v 2>&1 | grep -E '^test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_[a-z]+\.[A-Za-z]+\.[a-z_]+\)//'
    EXPECT 8 "test_… ok" lines from test_table, "Ran 23 tests", "OK"

Task 4: MODIFY README.md (text below): insert the "Declaration rules." paragraph after the paragraph that ends
        "Pick your own keys."; append the "## Troubleshooting" section at the end of the file.
  - RUN: grep -c 'Declaration rules' README.md; grep -c 'Bad declaration' README.md     # 1 and 1

Task 5: VALIDATE — Levels 1–4 below (lint, bashism grep, three suites ×3, full suite from the repo root, manual runs
        from / with a PATH shim, mutations a–f, md5 + git status). Nothing else is written.
```

### Implementation Patterns & Key Details

```sh
# ---- research/s3_block.sh: replaces the S2 marker comment (last line of scripts/bind-repeat.sh) ----
# P1.M2.T1.S3: TABLE and COMMAND validation.
validate_table() {
    # validate_table -> refuses TABLE unless it is a safe, user-owned table name (SPEC: TABLE rule)
    LC_ALL=C; export LC_ALL   # byte semantics for the character class, for ${#TABLE} and for grep
    case $TABLE in
        *[![:print:]]*)
            die "invalid TABLE (length ${#TABLE}) for KEY '$KEY': control characters, newlines and non-ASCII bytes are not a table name" \
                "write a table name of ASCII letters, digits, '_' and '-', e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'" ;;
    esac
    printf '%s\n' "$TABLE" | LC_ALL=C grep -E -q '^[A-Za-z0-9_][A-Za-z0-9_-]*$' || \
        die "invalid TABLE '$TABLE' for KEY '$KEY': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'" \
            "write a table name of ASCII letters, digits, '_' and '-', e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'"
    case $TABLE in
        root|prefix|copy-mode|copy-mode-vi|view-mode)
            die "reserved TABLE '$TABLE' for KEY '$KEY': built-in tmux key tables are not owned by bind-repeat" \
                "choose a table name of your own, e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'" ;;
    esac
    DEFAULT_TABLE=$(tmux -N -S "$SOCKET" show-options -gv key-table) || \
        die "cannot read the key-table option for KEY '$KEY' TABLE '$TABLE' (tmux exit $?)" \
            "check that 'tmux show-options -gv key-table' works on this server; see the README troubleshooting table"
    [ "$TABLE" != "$DEFAULT_TABLE" ] || \
        die "reserved TABLE '$TABLE' for KEY '$KEY': it is this server's default key table (key-table)" \
            "choose a table name of your own, e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'"
}

validate_command() {
    # validate_command -> COMMAND is one nonblank tmux command string. parse_fields enforces both and runs
    # first, so these restate the gate for any caller that reaches the validators by another path.
    case $COMMAND in
        *[![:space:]]*) ;;
        *) die "blank COMMAND (length ${#COMMAND}) for KEY '$KEY' TABLE '$TABLE'" \
             "bind-repeat needs a nonblank tmux command string, e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2'" ;;
    esac
    [ -z "$EXTRA" ] || die "unexpected extra argument after COMMAND (length ${#EXTRA}) for KEY '$KEY' TABLE '$TABLE'" \
        "bind-repeat takes exactly KEY TABLE COMMAND; remove the extra argument"
}

validate_table
validate_command
# P1.M2.T2: the two bind-key calls go here (always -- "$KEY_ARG"; pass "$TABLE" and "$COMMAND" verbatim).
```

```python
# ---- tests/test_adapter.py: the four edits (== research/test_adapter.diff) ----
# (1) after the DUMP line:
# The only tmux call the P1.M2.T1.S3 validators may make: reading the server's default key table.
PROBE = ["-N", "-S", None, "show-options", "-gv", "key-table"]
# (2) after tmux_calls() (before assert_rejected):
    def tmux_argv(self):
        """Every tmux invocation as a list of argv lists (NUL-separated in the shim log)."""
        if not os.path.exists(self.log):
            return []
        with open(self.log, "rb") as handle:
            return [line.rstrip(b"\0").decode("utf-8", "surrogateescape").split("\0")
                    for line in handle.read().split(b"\n") if line]

    def other_calls(self):
        """tmux invocations other than PROBE (P1.M2.T1.S3 reads the server's default key table)."""
        return [argv for argv in self.tmux_argv()
                if not (len(argv) == 6 and argv[:2] == PROBE[:2] and argv[3:] == PROBE[3:])]

# (3) in assert_rejected:  self.assertEqual(self.tmux_calls(), 0, "rejected input reached tmux")
#                         → self.assertEqual(self.other_calls(), [], "rejected input reached tmux")
# (4) in test_valid_fields_exit_zero_silently:  self.assertEqual(self.tmux_calls(), 0)  # S1 installs nothing; …
#                         → self.assertEqual(self.other_calls(), [])  # P1.M2.T1.S2/S3 install nothing; P1.M2.T2 adds the bind-key calls
#     in test_command_text_is_never_executed:  self.assertEqual(self.tmux_calls(), 0)
#                         → self.assertEqual(self.other_calls(), [])  # the key-table probe only
# ---- tests/test_key.py: the two edits (== research/test_key.diff) ----
# read_back:        self.assertEqual(self.tmux_calls(), 0)
#              →    self.assertEqual(self.other_calls(), [])  # P1.M2.T1.S3 reads the default key table once
# fixture:          fields(key=";", table="a;b", command="display-message ;")  →  fields(key=";", table="alpha", command="display-message ;")
```

```python
# ---- tests/test_table.py (== research/probe_test_table.py) ----
"""TABLE and COMMAND validation and diagnostic-format tests for scripts/bind-repeat.sh (PRP P1.M2.T1.S3).

After the KEY gate (P1.M2.T1.S2), TABLE must be a safe, user-owned table name: printable
ASCII matching ^[A-Za-z0-9_][A-Za-z0-9_-]*$ (control characters, newlines and non-ASCII
bytes are refused by length, never echoed), not one of tmux's built-in tables (root,
prefix, copy-mode, copy-mode-vi, view-mode) and not the server's effective default key
table, which is read live with `tmux -N -S SOCKET show-options -gv key-table` — the only
tmux call validation makes; an unreadable option fails closed. COMMAND is one nonblank
string (P1.M2.T1.S1 enforces it; validate_command restates it). Every rejection is the
P1.M2.T1.S1 one-line diagnostic with exit 1 and empty stdout.
"""

import os
import subprocess
import unittest

from test_adapter import SHAPE, AdapterCase, SH, SCRIPT, fields

# Like test_adapter.DUMP, but reads back the TABLE contract of this item.
DUMP_TABLE = '. "$0" "$@"; printf \'%s\\0\' "$TABLE" "$KEY_ARG" "$COMMAND"'
# Like test_adapter.SHIM, but answers the key-table probe: the shim-provided server default (exit FAIL if set).
SHIM_TABLE = ('#!/bin/sh\n'
              '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\n'
              'case "$*" in *show-options*)\n'
              '    [ -z "${TMUX_SHIM_KEYTABLE_FAIL:-}" ] || exit "$TMUX_SHIM_KEYTABLE_FAIL"\n'
              '    printf \'%s\\n\' "${TMUX_SHIM_KEYTABLE-root}" ;;\n'
              'esac\n'
              'exit 0\n')
INVALID = ("write a table name of ASCII letters, digits, '_' and '-', "
           "e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'")
OWN = "choose a table name of your own, e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'"
PROBE_ARGV = ["-N", "-S", "/tmp/br.sock", "show-options", "-gv", "key-table"]  # the key-table read on fields()' socket
PROBE_READ = "check that 'tmux show-options -gv key-table' works on this server; see the README troubleshooting table"


class TableValidationTests(AdapterCase):
    def setUp(self):
        super().setUp()
        with open(os.path.join(self.ws.path("shim"), "tmux"), "w") as handle:  # same path, still executable
            handle.write(SHIM_TABLE)

    def read_back(self, table):
        """Run the script with `table` and return TABLE, KEY_ARG, COMMAND read back NUL-terminated."""
        argv = [SH, "-c", DUMP_TABLE, SCRIPT] + fields(table=table)
        proc = subprocess.run(argv, env=self.env, capture_output=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
        return proc.stdout.decode().split("\0")

    def assert_probe_rejected(self, args, problem):
        """Like assert_rejected, but exactly one tmux call is allowed: the key-table probe on the given socket."""
        proc = self.run_adapter(args)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(proc.stderr.decode())
        self.assertIsNotNone(match, proc.stderr)
        self.assertEqual(match.group("problem"), problem)
        self.assertEqual(self.tmux_argv(), [["-N", "-S", args[0][1:], "show-options", "-gv", "key-table"]])
        return match

    def test_valid_tables_pass_through_with_one_probe(self):
        for table in ("resize-repeat", "alpha", "a", "_", "_x", "A1-b_C", "Root", "PREFIX", "root2",
                      "prefix-x", "copy-mode2", "view-mode-x"):
            before = len(self.tmux_argv())   # the shim log accumulates within a test
            proc = self.run_adapter(fields(table=table))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), table)
            self.assertEqual(self.tmux_argv()[before:], [PROBE_ARGV], table)   # exactly one call: the key-table read
            self.assertEqual(self.read_back(table), [table, "Left", "resize-pane -L 2", ""], table)
        self.assertEqual(self.run_adapter(fields(table="alpha", socket="/tmp/br s.sock")).returncode, 0)
        self.assertEqual(self.tmux_argv()[-1][:4], ["-N", "-S", "/tmp/br s.sock", "show-options"])

    def test_invalid_tables_are_rejected_by_name_before_tmux(self):
        for table in ("-x", "-", "--", "a b", "a;b", "a.b", "a/b", "a'b", "a$b", "#{x}", "a,b", "ab=", "a+b", "a\\b"):
            match = self.assert_rejected(fields(table=table, command="resize-pane -L 2; display-message secret"),
                                         "invalid TABLE '%s' for KEY 'Left': use ASCII letters, digits, '_' and '-', "
                                         "starting with a letter, digit or '_'" % table, secret="secret")
            self.assertEqual(match.group("remedy"), INVALID, table)

    def test_control_and_non_ascii_tables_are_rejected_without_echo(self):
        for table in ("\n", "a\n", "a\nb", "a\tb", "\x01", "\x7f", "é", "répéter"):
            match = self.assert_rejected(fields(table=table),
                                         "invalid TABLE (length %d) for KEY 'Left': control characters, newlines "
                                         "and non-ASCII bytes are not a table name" % len(table.encode()))
            self.assertEqual(match.group("remedy"), INVALID)
            self.assertNotIn(table, match.group("problem"), repr(table))  # never echoed; SHAPE keeps it one line
        # grep is line-oriented: each line of "a\nb" matches on its own — the case guard above is what refuses it.

    def test_builtin_tables_are_reserved_before_tmux(self):
        for table in ("root", "prefix", "copy-mode", "copy-mode-vi", "view-mode"):
            match = self.assert_rejected(fields(table=table, key="M-Up"), "reserved TABLE '%s' for KEY 'M-Up': "
                                         "built-in tmux key tables are not owned by bind-repeat" % table)
            self.assertEqual(match.group("remedy"), "choose a table name of your own, e.g. "
                                                    "bind-repeat M-Up resize-repeat 'resize-pane -L 2'")

    def test_default_key_table_is_reserved_by_a_live_read(self):
        self.env["TMUX_SHIM_KEYTABLE"] = "alpha"
        match = self.assert_probe_rejected(fields(table="alpha", socket="/tmp/br s.sock"),
                                           "reserved TABLE 'alpha' for KEY 'Left': it is this server's default key table (key-table)")
        self.assertEqual(match.group("remedy"), OWN)
        self.assertEqual(self.run_adapter(fields(table="Alpha")).returncode, 0)   # case-sensitive, verbatim
        self.env["TMUX_SHIM_KEYTABLE"] = "root"
        self.assertEqual(self.run_adapter(fields(table="alpha")).returncode, 0)   # the shim's value decides

    def test_unreadable_key_table_fails_closed(self):
        self.env["TMUX_SHIM_KEYTABLE_FAIL"] = "1"
        match = self.assert_probe_rejected(fields(table="alpha"),
                                           "cannot read the key-table option for KEY 'Left' TABLE 'alpha' (tmux exit 1)")
        self.assertEqual(match.group("remedy"), PROBE_READ)

    def test_field_protocol_and_key_rules_run_first(self):
        self.assert_rejected(fields(table="-x", command=" \t"), "blank COMMAND (length 2) for KEY 'Left'")
        self.assert_rejected(fields(table="root", extra="oops"), "unexpected extra argument after COMMAND (length 4) "
                                                                "for KEY 'Left' TABLE 'root'")
        self.assert_rejected(["s/tmp/br.sock", "k", "t-x", "cresize-pane -L 2", "x"], "empty KEY")
        self.assert_rejected(fields(key="Any", table="-x"), "unsupported KEY 'Any' for TABLE '-x'")
        self.assert_rejected(fields(key="a b", table="root"), "invalid KEY (length 3) for TABLE 'root'")

    def test_diagnostic_shape_is_final(self):
        """die(): one line on stderr, exit 1, nothing on stdout; success is silent."""
        cases = ((fields(table="root"), "reserved TABLE 'root'"), (fields(table="-x"), "invalid TABLE '-x'"),
                 (fields(table="é"), "invalid TABLE (length 2)"), (fields(command=" \t"), "blank COMMAND (length 2)"))
        for args, fragment in cases:
            proc = self.run_adapter(args)
            self.assertEqual((proc.returncode, proc.stdout), (1, b""), args)
            text = proc.stderr.decode()
            self.assertEqual(text.count("\n"), 1, args)
            match = SHAPE.match(text)
            self.assertIsNotNone(match, args)
            self.assertIn(fragment, match.group("problem"))
            self.assertNotIn("resize-pane -L 2; display-message", text)  # COMMAND text is never echoed
        proc = self.run_adapter(fields(table="beta", command="set-option -ag @secret X"))
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
        self.assertNotIn(b"secret", open(self.log, "rb").read() if os.path.exists(self.log) else b"")


if __name__ == "__main__":
    unittest.main()
```

```markdown
<!-- README.md: insert after the paragraph ending "Pick your own keys." -->
**Declaration rules.** Every `bind-repeat` line takes exactly three arguments. **KEY** is one tmux key such as `Left`, `M-Up`, `C-x`, `,` or a quoted `;`; whitespace, control characters and the `Any`, `None` and mouse/wheel pseudo-keys are refused, and tmux validates anything else. **TABLE** is a name of your own matching `[A-Za-z0-9_][A-Za-z0-9_-]*` (ASCII letters, digits, `_` and `-`, not starting with `-`). `root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode` and the server's current `key-table` are refused because a group must own its table; also avoid tables other plugins use. **COMMAND** is one nonblank tmux command string. It is installed, never executed when the file loads, and never echoed in diagnostics. A rejected declaration prints one `tmux-bind-repeat: …` line naming the key or table and skips only that declaration.

<!-- README.md: append at the end of the file -->
## Troubleshooting

| Symptom | First check |
| --- | --- |
| Bad declaration: a `tmux-bind-repeat: …` line names a key or table while the file loads | Check the declaration rules above: KEY is one tmux key; TABLE is a fresh name matching `[A-Za-z0-9_][A-Za-z0-9_-]*` and not `root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode` or the server's `key-table`; COMMAND is one nonblank string. Only that declaration is skipped; fix it and source the file again. |
```

**Why these shapes**: the `[:print:]` guard comes first because grep cannot see a newline — under `LC_ALL=C` it refuses control bytes, newlines and every non-ASCII byte, and reports length only so a raw `0x80+` byte never reaches the terminal (S2's KEY rule does the same); the regex is then the SPEC text verbatim in `grep -E` so the audit is one line; the five built-in names are refused *before* the live read so a bad name costs no tmux call; the read uses the house `-N -S "$SOCKET"` shape and fails closed because a `key-table` that cannot be read is an environment failure, not a guess to make; `$(…)` strips the trailing newline `show-options` prints; the comparison is case-sensitive string equality (no pattern), so `Alpha` ≠ `alpha`; `validate_command` reuses S1's texts verbatim so each condition has one diagnostic; `PASSTHROUGH`-style valid names deliberately include `Root`, `PREFIX`, `root2`, `view-mode-x` to pin "reserved means exactly these five, case-sensitively"; `assert_probe_rejected` checks the *whole* argv (socket included) because the read must target the alias's server — mutation (f) proves the socket is pinned.

### Integration Points

```yaml
CONFIG: none
DATABASE: none
DOCS: README.md (Task 4 text, exactly). Report for P1.M5.T3.S1: (1) the KEY/TABLE/COMMAND rules and the five TABLE
  diagnostics; (2) limit: the key-table read is the GLOBAL value (`show-options -g`); a per-session
  `set key-table NAME` override is not seen; (3) `prefix1` is not reserved (SPEC names five + the default) —
  candidate for the spec-drift report of P1.M5.T4.S2; (4) S2's note stands: S1's messages echo KEY verbatim.
HARNESS: tests/brharness.py byte-identical (md5 acbb3dbe685c8906cfe919110b13e748). tests/test_adapter.py gains
  PROBE, tmux_argv(), other_calls() and three relaxed assertions ONLY (research/test_adapter.diff); P1.M4 reuses
  AdapterCase, so `other_calls()`/`tmux_argv()` are its vocabulary for "validation made no bind call".
CONTRACT (consumed by P1.M2.T2 — keep names, order, the output-free success path and the single read):
  - validate_table: reads KEY, TABLE, SOCKET; sets DEFAULT_TABLE (= `show-options -gv key-table`, trailing newline
    stripped); dies via S1's `die` on the five rules; TABLE is never modified
  - validate_command: reads COMMAND, EXTRA, KEY, TABLE; dies with S1's two texts (unreachable after parse_fields)
  - file tail: `parse_fields "$@"` → `validate_key` → `validate_table` → `validate_command` → M2.T2 appends the
    bind-key calls, ALWAYS as `tmux -N -S "$SOCKET" bind-key -r -T "$TABLE" -- "$KEY_ARG" "$COMMAND"` and the
    dispatcher built from "$TABLE" (the only interpolated field, now validated)
  - check order: all S1 checks → KEY whitespace/control → KEY pseudo-key → TABLE guard → TABLE regex → built-in
    names → key-table read (+ fail-closed) → default-table equality → (M2.T2) tmux
  - boundary note for M2.T2: a COMMAND that is a bare `;` argv element is a tmux CLI separator (like KEY's `;`);
    COMMAND with `;` inside one element is fine (bind-key keeps it verbatim: `resize-pane -Z \; display-message ok`)
  - tests: TableValidationTests, DUMP_TABLE, SHIM_TABLE, PROBE_ARGV are importable by sibling modules under
    `unittest discover -s tests`; tests/test_table.py owns the name `test_table.py`
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh      # no output = clean
ruff check tests/test_table.py tests/test_adapter.py tests/test_key.py   # expected: All checks passed!
grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # expected: 0
diff scripts/bind-repeat.sh plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_bind_repeat.sh           # expected: no output
diff tests/test_table.py plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_test_table.py                 # expected: no output
ls *.tmux tests/__init__.py 2>/dev/null | wc -l                       # expected: 0
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_table.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_table[^)]*\)//'
# expected: 8 "test_… ok" lines (TableValidationTests), "Ran 8 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_adapter.py' 2>&1 | tail -1     # expected: OK (Ran 9 tests)
python3 -B -m unittest discover -s tests -p 'test_key.py'    2>&1 | tail -1     # expected: OK (Ran 6 tests)
PYTHONPATH=tests python3 -c "from test_table import TableValidationTests, DUMP_TABLE, SHIM_TABLE, PROBE_ARGV; from test_adapter import AdapterCase, PROBE; assert sum(n.startswith('test_') for n in dir(TableValidationTests)) == 8; assert '\$TABLE' in DUMP_TABLE and 'show-options' in SHIM_TABLE and hasattr(AdapterCase, 'other_calls'); print('contract ok')"
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'   # full suite FROM THE REPO ROOT (~20 s)
#   timing-sensitive control tests can flake — rerun once; never touch tests/test_control.py or any file other than the five above
```

### Level 3: Integration Testing (the alias shape, by hand; isolation)

```bash
# 3a. From / with absolute paths and a PATH shim that answers the read (what run-shell -E executes for bind-repeat Left T …)
cd /; mkdir -p /tmp/brs3shim; printf '%s\n' '#!/bin/sh' 'case "$*" in *show-options*) printf "root\n";; esac' > /tmp/brs3shim/tmux; chmod +x /tmp/brs3shim/tmux
B=/home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh
for t in troot t-x 'tab;c' tresize-repeat; do env -i PATH=/tmp/brs3shim:/usr/bin:/bin sh $B s/tmp/x.sock kLeft "$t" 'cresize-pane -L 2' x; echo "exit=$?"; done
# expected: root → "tmux-bind-repeat: reserved TABLE 'root' for KEY 'Left': built-in tmux key tables are not owned by bind-repeat; expected bind-repeat KEY TABLE ...COMMAND...; choose a table name of your own, e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'" / exit=1
#           -x  → "…invalid TABLE '-x' for KEY 'Left': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'; …" / exit=1
#           ab;c → "…invalid TABLE 'ab;c' for KEY 'Left': …" / exit=1      resize-repeat → nothing / exit=0
env -i PATH=/tmp/brs3shim:/usr/bin:/bin sh -c '. "$0" "$@"; printf "[%s]\n" "$TABLE" "$KEY_ARG" "$DEFAULT_TABLE"' $B s/tmp/x.sock k';' tresize-repeat 'cresize-pane -L 2' x
# expected: [resize-repeat] [\;] [root]      (TABLE verbatim, KEY_ARG from S2, the live default for M2.T2.S2)
printf '#!/bin/sh\ncase "$*" in *show-options*) exit 1;; esac\n' > /tmp/brs3shim/tmux
env -i PATH=/tmp/brs3shim:/usr/bin:/bin sh $B s/tmp/x.sock kLeft talpha 'cresize-pane -L 2' x; echo "exit=$?"
# expected: "tmux-bind-repeat: cannot read the key-table option for KEY 'Left' TABLE 'alpha' (tmux exit 1); expected …; check that 'tmux show-options -gv key-table' works on this server; see the README troubleshooting table" / exit=1
# 3b. A real server (optional, proves the read shape): tmux -L brs3 -f /dev/null start-server \; show-options -gv key-table   → root
# 3c. Isolation, before AND after Level 2:
md5sum tests/brharness.py                                            # acbb3dbe685c8906cfe919110b13e748, identical to Task 0
git status --porcelain | grep -v '^.. plan/'                         # exactly:  M README.md  M scripts/bind-repeat.sh  M tests/test_adapter.py  M tests/test_key.py  ?? tests/test_table.py
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l    # 0 when idle (this item starts no server)
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs (deterministic, ~1.3 s):
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_[atk]*.py' 2>&1 | tail -1; done   # OK / OK / OK
# 4b. Mutations on a SCRATCH COPY (never the real files; SCRIPT is derived from __file__, so the copy is self-contained):
M=/tmp/brmut5; rm -rf $M && mkdir -p $M && cp -r scripts tests $M/
run() { python3 -B -m unittest discover -s $M/tests -p 'test_[atk]*.py' 2>&1 | grep -E '^(FAIL|ERROR):|^OK|^FAILED' | sed -E 's/ \(test_[a-z]+\.[A-Za-z]+\.[a-z_]+\)//' | tr '\n' ' '; echo; }
restore() { cp plan/001_fdc5bc2c748f/P1M2T1S3/research/probe_bind_repeat.sh $M/scripts/bind-repeat.sh; }
restore; sed -i 's/\*\[!\[:print:\]\]\*)/NEVER*)/' $M/scripts/bind-repeat.sh; echo "(a) guard removed:"; run
#   expected: FAIL test_control_and_non_ascii_tables_are_rejected_without_echo, test_diagnostic_shape_is_final,
#             test_valid_tables_pass_through_with_one_probe … FAILED (failures=3)
restore; python3 - "$M/scripts/bind-repeat.sh" <<'EOF'
import sys; p = sys.argv[1]; s = open(p).read()
old = 'show-options -gv key-table) || \\\n        die "cannot read the key-table option for KEY \'$KEY\' TABLE \'$TABLE\' (tmux exit $?)" \\\n            "check that \'tmux show-options -gv key-table\' works on this server; see the README troubleshooting table"\n'
assert old in s; open(p, "w").write(s.replace(old, 'show-options -gv key-table)\n'))
EOF
echo "(b) fail-closed removed:"; run        # expected: FAIL test_unreadable_key_table_fails_closed, test_valid_tables_pass_through_with_one_probe … FAILED (failures=2)
restore; sed -i 's/root|prefix|copy-mode|copy-mode-vi|view-mode)/NEVER)/' $M/scripts/bind-repeat.sh; echo "(c) reserved list emptied:"; run
#   expected: FAIL test_builtin_tables_are_reserved_before_tmux, test_valid_tables_pass_through_with_one_probe … FAILED (failures=2)
restore; python3 - "$M/scripts/bind-repeat.sh" <<'EOF'
import sys; p = sys.argv[1]; s = open(p).read()
old = '    [ "$TABLE" != "$DEFAULT_TABLE" ] || \\\n        die "reserved TABLE \'$TABLE\' for KEY \'$KEY\': it is this server\'s default key table (key-table)" \\\n            "choose a table name of your own, e.g. bind-repeat $KEY resize-repeat \'resize-pane -L 2\'"\n'
assert old in s; open(p, "w").write(s.replace(old, ''))
EOF
echo "(d) default-table rule removed:"; run # expected: FAIL test_default_key_table_is_reserved_by_a_live_read, test_valid_tables_pass_through_with_one_probe … FAILED (failures=2)
restore; sed -i "s/-q '\^\[A-Za-z0-9_\]/-q '[A-Za-z0-9_]/" $M/scripts/bind-repeat.sh; echo "(e) ^ anchor dropped:"; run
#   expected: FAIL test_diagnostic_shape_is_final, test_invalid_tables_are_rejected_by_name_before_tmux, test_valid_tables_pass_through_with_one_probe … FAILED (failures=3)
restore; sed -i 's/-S "\$SOCKET" show-options/-S "\/tmp\/other" show-options/' $M/scripts/bind-repeat.sh; echo "(f) read on another socket:"; run
#   expected: FAIL test_default_key_table_is_reserved_by_a_live_read, test_unreadable_key_table_fails_closed, test_valid_tables_pass_through_with_one_probe … FAILED (failures=3)
restore; run; rm -rf $M                   # expected: OK
# 4c. Locale independence: with a UTF-8 locale requested by the caller, the byte rules still hold
LC_ALL=C.utf8 env -i PATH=/tmp/brs3shim:/usr/bin:/bin LC_ALL=C.utf8 sh $B s/tmp/x.sock kLeft "$(printf 'té')" 'cresize-pane -L 2' x; echo "exit=$?"   # "invalid TABLE (length 3) …" / exit=1
# 4d. README: grep -c 'Declaration rules' README.md; grep -c 'Bad declaration' README.md; grep -c '^## Troubleshooting' README.md   # 1 / 1 / 1
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n` and `shellcheck scripts/bind-repeat.sh` clean; refined bashism grep → 0; `ruff check` clean on the three test files
- [ ] `test_table.py` → `Ran 8 tests`, `OK`, zero skips, three times; `test_adapter.py` → `Ran 9 tests OK`; `test_key.py` → `Ran 6 tests OK`
- [ ] Full suite green from the repo root (or a non-reproducing timing flake in `test_control.py` — rerun once, report, never touch)
- [ ] `tests/brharness.py` byte-identical (md5); `tests/test_adapter.py` and `tests/test_key.py` differ from S1's/S2's only by the two diffs; no `tests/__init__.py`; no root `*.tmux`
- [ ] Mutations (a)–(f) fail exactly the named tests on the scratch copy

### Feature Validation

- [ ] All five diagnostic rows reproduced byte-exact; every rejection: exit 1, empty stdout, ONE stderr line, no `bind-key` call
- [ ] TABLE bytes of a rule-1 rejection appear nowhere in stderr; COMMAND text is never echoed
- [ ] Valid declarations make exactly one tmux call — `-N -S <alias socket> show-options -gv key-table` — and set `DEFAULT_TABLE`; rules 1–3 make zero calls
- [ ] `root`, `prefix`, `copy-mode`, `copy-mode-vi`, `view-mode` and the live `key-table` value refused; `Root`, `PREFIX`, `root2`, `view-mode-x` accepted (case-sensitive, exact names)
- [ ] Check order: S1 checks, then S2's KEY rules, win over every TABLE rule; a failed read fails closed
- [ ] Runs from `/` with absolute paths; README has the rules paragraph and the "Bad declaration" row

### Code Quality Validation

- [ ] Block is POSIX sh: `case` pattern lists, POSIX classes, one fixed `$(…)` read, parameter expansion only; no `local`/arrays/`[[`/`eval`/`${var//}`
- [ ] Only `die` writes to stderr; success path has no output and no `exit`; nothing above the S2 marker changed
- [ ] Test module follows `tests/test_adapter.py` style (docstring naming the PRP, stdlib, %-formatting, ≤100 cols); imports the S1 contract instead of copying it; sibling tests changed only as far as the probe requires

### Documentation & Deployment

- [ ] Trailing comment pins the P1.M2.T2 insertion point (`-- "$KEY_ARG"`, `"$TABLE"`/`"$COMMAND"` verbatim)
- [ ] README rules paragraph and troubleshooting row added; result reports the four DOCS items for P1.M5.T3.S1 / P1.M5.T4.S2

---

## Anti-Patterns to Avoid

- ❌ Don't rely on grep alone for the regex — it matches line by line and accepts `a\nb`; the `case *[![:print:]]*` guard runs first
- ❌ Don't echo a TABLE that failed the guard (raw bytes back to the terminal, multi-line message) — length only
- ❌ Don't lowercase, trim, slugify or "fix" TABLE — accept it verbatim or refuse it (BR6: the table name is used verbatim)
- ❌ Don't skip or swallow the key-table read, don't read it with `-s`/without `-g`, don't use a hardcoded `root` as "the default" — read the live value and fail closed when it cannot be read
- ❌ Don't add `prefix1`/`view-mode`-style extras beyond the SPEC list, don't drop the `-N`/`-S "$SOCKET"` shape, don't bind anything or call `bind-key` (P1.M2.T2)
- ❌ Don't edit `tests/brharness.py`, `tests/test_control.py`, PRD.md or SPEC.md; don't revert the sibling-test relaxations — they are required because the read runs on the success path
- ❌ Don't assert the whole shim log after several runs within one test (it accumulates) — assert `tmux_argv()[before:]`
- ❌ Don't run the full suite from a scratch copy (`test_repo_root_points_at_the_checkout` fails there by design)
- ❌ Don't skip the failing-first run (Task 1) or the mutation checks (Level 4)

---

**Confidence Score**: 9/10 — the exact insertion block ran as part of the merged script on this host (shellcheck clean, 0 bashisms), the exact test file ran green 3× (ruff clean) with both sibling suites relaxed and green, every message was reproduced byte-exact from `/` with a PATH shim, each of the six mutations was verified to kill precisely its tests, and the live-read shape (`root\n`, trailing newline stripped) and the grep newline hole were checked on the real 3.8a CLI / GNU grep 3.12. Residual risk: S2 is still "Implementing" — if its trailing marker text drifts, Task 0's `tail -1` check and the `diff` against `probe_bind_repeat.sh` catch it before any edit; `/bin/dash` is not installed here, so dash-cleanliness is by inspection only.
