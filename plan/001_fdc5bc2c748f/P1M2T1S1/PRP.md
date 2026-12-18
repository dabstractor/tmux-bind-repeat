---
name: "PRP P1.M2.T1.S1 — Parse and validate the five tagged alias fields (scripts/bind-repeat.sh + tests/test_adapter.py)"
description: |
Test-infrastructure-first item that creates the FIRST product file, `scripts/bind-repeat.sh` (POSIX sh, `set -u`),
and its suite `tests/test_adapter.py` (unittest, stdlib only). The adapter receives exactly five tagged argv
elements from the tmux command alias — `s<socket> k<key> t<table> c<command> x<extra>` — and this item pins the
argument protocol ONLY: argc == 5, fixed one-letter tag prefixes, one-character strip, empty socket/KEY/TABLE
refused, empty or blank-only COMMAND refused, any nonempty EXTRA refused. Every rejection prints
`tmux-bind-repeat: <problem>; expected bind-repeat KEY TABLE ...COMMAND...; <remedy>` on stderr, exits 1 and
never calls tmux; COMMAND text is never echoed (KEY/TABLE and lengths only) and never executed. On success:
exit 0, no output, no tmux call, and the validated values sit verbatim in SOCKET KEY TABLE COMMAND EXTRA for
P1.M2.T1.S2/S3 and P1.M2.T2. KEY/TABLE/COMMAND *content* rules and the two bind-key calls are out of scope.
---

## Goal

**Feature Goal**: Give tmux-bind-repeat its config-time adapter's input boundary: `scripts/bind-repeat.sh` parses the five tagged fields the alias hands it (SPEC step 4: "Require exactly five adapter arguments, validate each tag, strip one character and reject a nonempty extra field"), refuses every malformed input locally with the BR8 diagnostic shape, never touches tmux or the command text on rejection, and exposes the validated fields as global variables for the next items.

**Deliverable**: two NEW files — `scripts/bind-repeat.sh` (≈40 lines, POSIX sh, `#!/bin/sh`, `set -u`, functions `die`, `untag`, `parse_fields`, final line `parse_fields "$@"`) and `tests/test_adapter.py` (unittest, 9 tests in `FieldProtocolTests(AdapterCase)`, a PATH-shim `tmux` that logs its argv, `/bin/sh` invocation with argv lists, variable read-back by sourcing). No other file changes; no docs.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_adapter.py' -v` → `Ran 9 tests … OK` three times in a row; `shellcheck scripts/bind-repeat.sh` clean; `ruff check tests/test_adapter.py` clean; `sh scripts/bind-repeat.sh s/tmp/x.sock ka talpha 'cset-option -ag @trace A' x; echo $?` prints `0` and nothing else; every rejection case in the table under "What" produces exactly the three-segment message, exit 1, empty stdout and zero shim log lines; mutations (Level 4) fail the named tests; `git status --porcelain | grep -v '^.. plan/'` shows only the two new paths.

## User Persona

**Target User**: the implementing agent of this item; then P1.M2.T1.S2 (KEY validation — adds rules after `parse_fields "$@"`), P1.M2.T1.S3 (TABLE/COMMAND validation + diagnostic refinements), P1.M2.T2 (the two `bind-key` calls through the same `SOCKET`), and P1.M4.T2.S2 (sentinel/adversarial fixtures reuse `AdapterCase` and the shim).

**Use Case**: `sh /abs/scripts/bind-repeat.sh s/tmp/tmux-1000/default,123,0 ka talpha 'cset-option -ag @trace A' x` executed by `run-shell -E` when the server expands `bind-repeat a alpha 'set-option -ag @trace A'` at parse time (system_context.md §4). Runs once per declaration at config-load time only.

**User Journey**: (1) user writes `bind-repeat KEY TABLE 'COMMAND'`; (2) tmux's alias expands `#{q:1..4}` into the five tagged fields; (3) the adapter checks shape, prints one diagnostic line and exits 1 — or sets the variables silently for S2/S3/M2.T2 to install the bindings.

**Pain Points Addressed**: without the prefix protocol an empty expansion shifts every following field; without the argc-first rule `set -u` aborts with bash's "unbound variable" instead of a BR8 diagnostic; without the "lengths only" rule a wrong-tag COMMAND field would be echoed to the user's status line (run-shell shows helper output in view mode).

## Why

- **Business value**: BR8 ("Bad input is local to the offending declaration. Give the offending key/table or file and a remedy. Do not run malformed command text") starts here — every later item inherits this gate. BR1's "one nonempty tmux command string" is the empty/blank check.
- **Integration**: first product file; consumes nothing from the harness except `brharness.Workspace` for a private temp dir and a whitelisted env. Produces the variable and function contract listed under Integration Points; the parallel item P1.M1.T2.S2 touches only `tests/test_control.py` (no overlap).
- **Problems solved**: deterministic, testable rejection of absent COMMAND (`c` alone — proven to reach the helper that way), nonempty extra (`xextra`), and malformed aliases; and the documented limit that an absent and an explicitly empty 4th argument are indistinguishable (`x` alone in both cases) — only visible nonempty extras are refused (SPEC step 4; README wording is P1.M5.T3.S1's).

## What

1. **Input**: argv exactly as the alias produces it: five elements, position 1 `s<socket>`, 2 `k<key>`, 3 `t<table>`, 4 `c<command>`, 5 `x<extra>` (extra = the 4th alias argument; `x` alone means "absent or empty").
2. **Check order (pinned)**: argc ≠ 5 → tag prefix of field 1 … 5 (each must start with its letter; only the FIRST CHARACTER of a bad field is ever printed) → empty SOCKET → empty KEY → empty TABLE → empty COMMAND → blank-only COMMAND (space/tab/newline only) → nonempty EXTRA. The first failing check wins; each calls `die`.
3. **Diagnostic shape**: `die PROBLEM REMEDY` → one stderr line `tmux-bind-repeat: PROBLEM; expected bind-repeat KEY TABLE ...COMMAND...; REMEDY`, exit 1, empty stdout, no tmux call. Exact texts:

| Trigger | PROBLEM | REMEDY |
| --- | --- | --- |
| `$#` ≠ 5 | `expected 5 tagged fields, got N` | `check the bind-repeat command alias: it must run the adapter as s<socket> k<key> t<table> c<command> x<extra>` |
| field P does not start with its letter | `field P has tag 'T' (expected 'L')` — T = first char (`''` if the field is empty) | same alias remedy |
| `s` alone | `empty socket path` | `the alias must pass s#{q:socket_path}; check the bind-repeat command alias` |
| `k` alone | `empty KEY` | `write bind-repeat KEY TABLE 'COMMAND', e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'` |
| `t` alone | `empty TABLE for KEY 'K'` | `write bind-repeat KEY TABLE 'COMMAND', e.g. bind-repeat K resize-repeat 'resize-pane -L 2'` |
| `c` alone | `empty COMMAND for KEY 'K' TABLE 'T'` | `bind-repeat needs one tmux command string, e.g. bind-repeat K T 'resize-pane -L 2'` |
| COMMAND has no non-blank char | `blank COMMAND (length N) for KEY 'K' TABLE 'T'` | `bind-repeat needs a nonblank tmux command string, e.g. bind-repeat K T 'resize-pane -L 2'` |
| EXTRA nonempty (even whitespace) | `unexpected extra argument after COMMAND (length N) for KEY 'K' TABLE 'T'` | `bind-repeat takes exactly KEY TABLE COMMAND; remove the extra argument` |

   COMMAND text is never printed anywhere; KEY/TABLE may be (they are the identifiers BR8 asks for).
4. **Success**: `SOCKET`, `KEY`, `TABLE`, `COMMAND`, `EXTRA` (== "") hold the stripped values verbatim (no trimming, no unquoting, no `eval`); exit 0; nothing on stdout/stderr; **no tmux invocation** (S1 installs nothing — M2.T2 adds `bind-key`).
5. **Out of scope**: KEY/TABLE/COMMAND content rules and tmux-boundary escaping (S2/S3), any `tmux` call (M2.T2), the alias itself and `bind_repeat.tmux` (M3), docs. Nothing is created under the repo root except `scripts/` (never a root-level `*.tmux` — TPM would execute it).

### Success Criteria

- [ ] `tests/test_adapter.py` has exactly the 9 tests below and passes 3×: `Ran 9 tests … OK`, zero skips
- [ ] Every table row reproduces byte-exact (regex-pinned three segments, exact PROBLEM fragment, exit 1, empty stdout, zero shim lines)
- [ ] Tag-mismatch and argc messages never contain the command text (`secret`/`resize-pane` assertions); a COMMAND of `touch <marker>` never creates the file, valid or rejected
- [ ] Verbatim read-back: socket with a space, key `M-Up`, command with `"`, `#`, `$HOME`, `\;`, newline, tab arrives unchanged; `EXTRA` == ""
- [ ] `shellcheck scripts/bind-repeat.sh` clean; `ruff check tests/test_adapter.py` clean; `grep -cE '\blocal\b|\[\[|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh` → 0
- [ ] `md5sum tests/brharness.py` unchanged; `git status --porcelain | grep -v '^.. plan/'` → only `scripts/` and `tests/test_adapter.py`
- [ ] Level 4 mutations a–d each make the named test(s) FAIL on a scratch copy

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes: the complete, shellcheck-clean reference script is included verbatim (it ran on this host during research — `research/probe_bind_repeat.sh`), the complete test file is included verbatim (`research/probe_test_adapter.py` is its green, lint-clean predecessor: 7 tests OK), every diagnostic string was captured from real runs (`research/notes.md` §2), the harness API used (`brharness.Workspace`) is quoted, and the one non-obvious shell behaviour the dump test depends on (`printf '%s\0'` emits a trailing NUL) is called out. No external dependency on any other work item.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/P1M2T1S1/research/probe_bind_repeat.sh
  why: THE reference implementation — copy verbatim to scripts/bind-repeat.sh (shellcheck 0.12.0 clean, verified).
  pattern: die PROBLEM REMEDY (printf to >&2, exit 1); untag LETTER ARG POSITION (case "$1"* → REPLY=${2#"$1"});
           parse_fields "$@" (argc first, tags, emptiness, blank check, EXTRA); functions set globals.
  gotcha: keep the argc check as the FIRST line of parse_fields — under set -u a missing $5 aborts with bash's
          own "5: unbound variable" otherwise. Do not add `set -e` (M2.T2 handles tmux status explicitly).
- file: plan/001_fdc5bc2c748f/P1M2T1S1/research/probe_test_adapter.py
  why: green predecessor of tests/test_adapter.py (7 tests OK). The PRP's version below adds 2 tests and fixes the
       one probe mistake: expected dump bytes must end with a trailing NUL.
  gotcha: ruff default rules flag E702 (`a; b` on one line) and F841 (unused variable) — keep one statement per line.
- file: plan/001_fdc5bc2c748f/P1M2T1S1/research/notes.md
  why: §1 protocol facts, §2 the verified-behaviour table (set -u with "$@", first-char extraction, [![:space:]],
       captured stderr samples), §3 the gotchas this PRP encodes.
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§4 "Alias → helper argument protocol")
  why: proven on tmux 3.8a: the helper receives separate argv elements s… k… t… c… x…; absent and empty 4th
       argument are indistinguishable (sentinel `x` alone); missing COMMAND arrives as `c`; run-shell shows helper
       stdout in view mode → print nothing on success.
  critical: `#{q:N}` already shell-quoted each field — never eval/unquote again; values arrive verbatim.
- file: SPEC.md   (lines 61–65, step 4)
  why: normative text: "Require exactly five adapter arguments, validate each tag, strip one character and reject a
       nonempty extra field … Never use shell eval … Pass each field as its own argument … Do not invent a shell
       parser." Line 126 lists the adversarial inputs later suites use (quotes, `$()`, `#{...}`, `;`, `-`).
- file: tests/brharness.py   (lines 86–141: class Workspace)
  why: Workspace() → private /tmp/brharness-* root, .path(*parts), .env (fresh whitelist copy: PATH=/usr/bin:/bin,
       LANG=C, private HOME/XDG, NO TMUX), .close(); used as the temp root for the shim and the log.
  pattern: self.addCleanup(ws.close); env = ws.env; env["PATH"] = shim_dir + os.pathsep + env["PATH"]
  gotcha: DO NOT MODIFY brharness.py (md5 before/after). Do not spawn tmux yourself; no server is needed here.
- file: tests/test_fixtures.py   (module docstring + imports, first 40 lines)
  why: house style for test modules: module docstring naming the PRP item, stdlib only, %-formatting, ≤100 cols,
       unittest.TestCase subclasses, no tests/__init__.py, run via unittest discover -s tests.
- file: plan/001_fdc5bc2c748f/P1M1T2S2/PRP.md   (Goal + "What §7 Out of scope")
  why: the item being implemented IN PARALLEL: it modifies ONLY tests/test_control.py. Never touch that file;
       if the full suite fails there, report it in your result instead of fixing it.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_06_02
  why: POSIX Parameter Expansion: ${var#pattern} removes the shortest matching prefix — `${2#"$1"}` strips the
       one tag letter literally; `${2#"${2#?}"}` leaves only the first character; ${#var} is the length.
  critical: the pattern is quoted so `s` is literal, not a glob; `${var#?}` uses `?` as a one-char pattern.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_13
  why: Pattern Matching Notation used by case: `case $COMMAND in *[![:space:]]*)` = "contains a non-whitespace
       character"; the negated bracket with a POSIX class is standard and works in /bin/sh (bash) — verified.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap09.html#tag_09_03_05
  why: RE Bracket Expressions / character classes ([:space:] = space, tab, newline, CR, VT, FF) — the blank set.
- url: https://www.gnu.org/software/bash/manual/bash.html#Conditional-Constructs
  why: case syntax; note bash in POSIX mode (invoked as `sh`) — no arrays, no [[ ]], no `local` used on purpose.
- url: https://www.shellcheck.net/wiki/SC2148
  why: shebang missing → shellcheck cannot pick a dialect; `#!/bin/sh` makes `shellcheck scripts/bind-repeat.sh`
       default to `sh` (use `-s sh` if you ever check a fragment).
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, unittest, stdlib only)
PRD.md  README.md  SPEC.md  .gitignore            # design-stage docs (read-only)
tests/
  brharness.py        # M1 harness: Workspace (86–141), Server, PtyClient, Keymap, Fixture — read-only here
  test_isolation.py  test_server.py  test_client.py  test_fixtures.py   # green
  test_control.py     # being extended by P1.M1.T2.S2 RIGHT NOW — never touch
# no scripts/ directory, no product code yet (this item creates the first product file)
plan/001_fdc5bc2c748f/P1M2T1S1/research/   # probe_bind_repeat.sh, probe_test_adapter.py, notes.md
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
scripts/
  bind-repeat.sh      # NEW (this item): POSIX sh adapter — die/untag/parse_fields, final line `parse_fields "$@"`
                      #   S2/S3 insert content validation after that line; M2.T2 appends the two bind-key calls
tests/
  test_adapter.py     # NEW (this item): AdapterCase (Workspace + shim) + FieldProtocolTests (9 tests)
  brharness.py        # UNCHANGED (md5 identical)
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: argc check FIRST. `set -u` + `$5` with four args → bash prints "5: unbound variable", exit 1 — a
#   rejection without the BR8 shape. parse_fields opens with [ "$#" -eq 5 ] || die …
# CRITICAL: tag check is `case $2 in "$1"*)` (quoted letter = literal). `s?*` would conflate "wrong tag" with
#   "empty value" and misreport `c` alone as a bad tag instead of "empty COMMAND".
# CRITICAL: never print a whole field on a tag mismatch — a wrong-tag field 4 IS command text. Print only
#   `${2%"${2#?}"}` (first char; '' for an empty field). COMMAND is echoed nowhere; lengths only (${#COMMAND}).
# CRITICAL (tests): `printf '%s\0' a b c` emits a NUL after EVERY element including the last — the read-back
#   expectation is b"\0".join(values) + b"\0" (the probe's only failure).
# GOTCHA: `. FILE ARGS` under `sh -c '… "$0" …' SCRIPT args…` sets "$@" for the sourced file (bash POSIX mode),
#   so the script's `parse_fields "$@"` sees the fields and its globals stay set — that is how tests read the
#   variables without a test hook in the product. The script must NOT call `exit` on the success path.
# GOTCHA: brharness.Workspace.env is a whitelist with NO TMUX and PATH=/usr/bin:/bin; prepend the shim dir and
#   add TMUX_SHIM_LOG; the shim needs mode 0o755; /bin is a symlink to /usr/bin on Arch so `sh` resolves.
# GOTCHA: ruff 0.14.13 default rules only (E4/E7/E9/F): E702 and F841 are real failures here. No pyflakes.
# GOTCHA: unittest discover -s tests adds tests/ to sys.path → `import brharness` works; there is no
#   tests/__init__.py and none may be created. Never create a root-level *.tmux (TPM executes it).
# GOTCHA: /bin/sh is bash here (no dash/busybox on this host); the script must still be dash-clean POSIX:
#   no local, arrays, [[ ]], eval, ${var//}, read -a, $(...) on untrusted text. P1.M5.T1.S1 runs the POSIX gate.
# GOTCHA: no exec bit required (the alias runs `sh HELPER_PATH`); tests invoke /bin/sh SCRIPT, never by path.
# GOTCHA: the script must not depend on $PWD/$HOME: run it from / with absolute paths in Level 3.
```

## Implementation Blueprint

### Data models and structure

```sh
# scripts/bind-repeat.sh — the whole contract of this item
set -u
die PROBLEM REMEDY            # printf 'tmux-bind-repeat: %s; expected bind-repeat KEY TABLE ...COMMAND...; %s\n' >&2; exit 1
untag LETTER ARG POSITION     # case $2 in "$1"*) REPLY=${2#"$1"} ;; *) die "field $3 has tag '<first char>' (expected '$1')" <alias remedy>
parse_fields "$@"             # argc → tags 1..5 → SOCKET KEY TABLE COMMAND EXTRA → emptiness → blank → EXTRA
# globals after parse_fields: SOCKET KEY TABLE COMMAND EXTRA (EXTRA == ""); REPLY is scratch
# success path: no output, no tmux call, exit status of the last command (0) — no explicit `exit`
```

```python
# tests/test_adapter.py
SCRIPT   # <repo>/scripts/bind-repeat.sh derived from __file__ (works on a scratch copy too)
SHIM     # '#!/bin/sh\n{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\nexit 0\n'  (one line per call)
DUMP     # '. "$0" "$@"; printf \'%s\\0\' "$SOCKET" "$KEY" "$TABLE" "$COMMAND" "$EXTRA"'
SHAPE    # re: ^tmux-bind-repeat: (?P<problem>[^\n]+); expected bind-repeat KEY TABLE \.\.\.COMMAND\.\.\.; (?P<remedy>[^\n]+)\n$
fields(key="Left", table="resize-repeat", command="resize-pane -L 2", extra="", socket="/tmp/br.sock") -> list[str]
class AdapterCase(unittest.TestCase): setUp / run_adapter(args, dump=False) / tmux_calls() / assert_rejected(args, fragment, secret=None)
class FieldProtocolTests(AdapterCase): 9 tests
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
  - RUN: ls scripts tests/test_adapter.py 2>&1        # both must be absent; if present, inspect — do not overwrite blindly
  - RUN: md5sum tests/brharness.py; grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l    # record both
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3     # baseline (test_control may be mid-change: note, don't fix)
  - RUN: PYTHONPATH=tests python3 -c "import brharness; w=brharness.Workspace(); print(w.path('x')); print('TMUX' in w.env); w.close()"
    EXPECT a /tmp/brharness-*/x path and False

Task 1: CREATE tests/test_adapter.py — paste the FULL file from "Implementation Patterns"; tests must FAIL first
  - RUN: ruff check tests/test_adapter.py && python3 -B -m unittest discover -s tests -p 'test_adapter.py' 2>&1 | tail -1
    EXPECT FAILED (returncode 127 "cannot open … bind-repeat.sh" instead of 1/0) — this proves the tests can fail

Task 2: CREATE scripts/bind-repeat.sh — paste the FULL reference script; keep the final line `parse_fields "$@"`
  - RUN: sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh       # no output = clean
  - RUN: python3 -B -m unittest discover -s tests -p 'test_adapter.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR'
    EXPECT 9 lines … ok, Ran 9 tests, OK

Task 3: VALIDATE — Levels 1–4 under "Validation Loop" (lint, bashism grep, full suite, manual alias-shape run
        from /, three reruns, mutations a–d, md5 + git status + leak count). Nothing else is written.
```

### Implementation Patterns & Key Details

```sh
#!/bin/sh
# tmux-bind-repeat config-time adapter: parse and validate the five tagged alias fields (P1.M2.T1.S1).
# Invoked by the server alias as: sh HELPER_PATH s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}
set -u

die() {
    # die PROBLEM REMEDY
    printf 'tmux-bind-repeat: %s; expected bind-repeat KEY TABLE ...COMMAND...; %s\n' "$1" "$2" >&2
    exit 1
}

untag() {
    # untag LETTER ARG POSITION -> REPLY = ARG minus its tag; dies unless ARG starts with LETTER
    case $2 in
        "$1"*) REPLY=${2#"$1"} ;;
        *) die "field $3 has tag '${2%"${2#?}"}' (expected '$1')" \
             "check the bind-repeat command alias: it must run the adapter as s<socket> k<key> t<table> c<command> x<extra>" ;;
    esac
}

parse_fields() {
    [ "$#" -eq 5 ] || die "expected 5 tagged fields, got $#" \
        "check the bind-repeat command alias: it must run the adapter as s<socket> k<key> t<table> c<command> x<extra>"
    untag s "$1" 1; SOCKET=$REPLY
    untag k "$2" 2; KEY=$REPLY
    untag t "$3" 3; TABLE=$REPLY
    untag c "$4" 4; COMMAND=$REPLY
    untag x "$5" 5; EXTRA=$REPLY
    [ -n "$SOCKET" ] || die "empty socket path" "the alias must pass s#{q:socket_path}; check the bind-repeat command alias"
    [ -n "$KEY" ] || die "empty KEY" "write bind-repeat KEY TABLE 'COMMAND', e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'"
    [ -n "$TABLE" ] || die "empty TABLE for KEY '$KEY'" "write bind-repeat KEY TABLE 'COMMAND', e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'"
    [ -n "$COMMAND" ] || die "empty COMMAND for KEY '$KEY' TABLE '$TABLE'" \
        "bind-repeat needs one tmux command string, e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2'"
    case $COMMAND in
        *[![:space:]]*) ;;
        *) die "blank COMMAND (length ${#COMMAND}) for KEY '$KEY' TABLE '$TABLE'" \
             "bind-repeat needs a nonblank tmux command string, e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2'" ;;
    esac
    [ -z "$EXTRA" ] || die "unexpected extra argument after COMMAND (length ${#EXTRA}) for KEY '$KEY' TABLE '$TABLE'" \
        "bind-repeat takes exactly KEY TABLE COMMAND; remove the extra argument"
}

parse_fields "$@"
# P1.M2.T1.S2/S3: KEY/TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here.
```

```python
"""Adapter argument-protocol tests for scripts/bind-repeat.sh (PRP P1.M2.T1.S1).

Runs the config-time adapter directly with the five tagged alias fields
(s<socket> k<key> t<table> c<command> x<extra>) and a PATH-shim tmux that only
records its argv. Pins: exactly five fields, fixed tag prefixes, one-character
strip, empty socket/KEY/TABLE refused, empty or blank-only COMMAND refused, any
nonempty EXTRA refused; every rejection is
"tmux-bind-repeat: <problem>; expected bind-repeat KEY TABLE ...COMMAND...; <remedy>"
on stderr with exit 1 and ZERO tmux calls; COMMAND text is never echoed or
executed; valid fields arrive verbatim in SOCKET/KEY/TABLE/COMMAND/EXTRA.
"""

import os
import re
import subprocess
import unittest

import brharness

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "bind-repeat.sh")
SH = "/bin/sh"
# Records every invocation (one line per call, argv NUL-separated) and does nothing else.
SHIM = '#!/bin/sh\n{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "$TMUX_SHIM_LOG"\nexit 0\n'
# ". FILE ARGS" runs the script with the fields as "$@"; its variables stay set in this shell.
DUMP = '. "$0" "$@"; printf \'%s\\0\' "$SOCKET" "$KEY" "$TABLE" "$COMMAND" "$EXTRA"'
SHAPE = re.compile(
    r"^tmux-bind-repeat: (?P<problem>[^\n]+); "
    r"expected bind-repeat KEY TABLE \.\.\.COMMAND\.\.\.; (?P<remedy>[^\n]+)\n$"
)
ALIAS_REMEDY = ("check the bind-repeat command alias: it must run the adapter as "
                "s<socket> k<key> t<table> c<command> x<extra>")


def fields(key="Left", table="resize-repeat", command="resize-pane -L 2", extra="", socket="/tmp/br.sock"):
    """The five tagged fields in alias order: what #{q:...} hands the adapter for bind-repeat KEY TABLE COMMAND."""
    return ["s" + socket, "k" + key, "t" + table, "c" + command, "x" + extra]


class AdapterCase(unittest.TestCase):
    """Private workspace + tmux shim first on PATH; nothing here can reach a real tmux server."""

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        shim_dir = ws.path("shim")
        os.mkdir(shim_dir)
        shim = os.path.join(shim_dir, "tmux")
        with open(shim, "w") as handle:
            handle.write(SHIM)
        os.chmod(shim, 0o755)
        self.log = ws.path("tmux.argv")
        self.env = ws.env  # whitelist copy: no TMUX, PATH=/usr/bin:/bin, private HOME
        self.env["PATH"] = shim_dir + os.pathsep + self.env["PATH"]
        self.env["TMUX_SHIM_LOG"] = self.log

    def run_adapter(self, args, dump=False):
        if dump:
            argv = [SH, "-c", DUMP, SCRIPT] + list(args)
        else:
            argv = [SH, SCRIPT] + list(args)
        return subprocess.run(argv, env=self.env, capture_output=True, timeout=10)

    def tmux_calls(self):
        if not os.path.exists(self.log):
            return 0
        with open(self.log, "rb") as handle:
            return handle.read().count(b"\n")

    def assert_rejected(self, args, problem_fragment, secret=None):
        """Exit 1, empty stdout, the three-segment diagnostic with `problem_fragment`, zero tmux calls, and
        (when `secret` is given) the command text nowhere in the message."""
        proc = self.run_adapter(args)
        self.assertEqual((proc.returncode, proc.stdout), (1, b""), proc.stderr)
        match = SHAPE.match(proc.stderr.decode())
        self.assertIsNotNone(match, proc.stderr)
        self.assertIn(problem_fragment, match.group("problem"))
        self.assertEqual(self.tmux_calls(), 0, "rejected input reached tmux")
        if secret is not None:
            self.assertNotIn(secret, proc.stderr.decode())
        return match


class FieldProtocolTests(AdapterCase):
    def test_valid_fields_exit_zero_silently(self):
        for args in (fields(),
                     fields(key="M-Up", table="beta", command="set-option -ag @trace B"),
                     fields(command="resize-pane -L 2; display-message ok", socket="/tmp/br s.sock")):
            proc = self.run_adapter(args)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), args)
        self.assertEqual(self.tmux_calls(), 0)  # S1 installs nothing; P1.M2.T2 adds the bind-key calls

    def test_valid_fields_are_set_verbatim(self):
        never = self.ws.path("never-created")
        command = 'set-option -ag @trace "a b" # $HOME \\; \n\t$(touch ' + never + ")"
        proc = self.run_adapter(fields(command=command, key="M-Up", socket="/tmp/br s.sock"), dump=True)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
        expected = ["/tmp/br s.sock", "M-Up", "resize-repeat", command, ""]
        self.assertEqual(proc.stdout, b"\0".join(value.encode() for value in expected) + b"\0")
        self.assertFalse(os.path.exists(never))

    def test_argument_count_must_be_five(self):
        five = fields()
        for count, args in ((0, []), (1, five[:1]), (4, five[:4]), (6, five + ["y"]),
                            (7, five[:4] + ["c", "c", "x"])):
            match = self.assert_rejected(args, "expected 5 tagged fields, got %d" % count, secret="resize-pane")
            self.assertEqual(match.group("remedy"), ALIAS_REMEDY)

    def test_unknown_or_missing_tag(self):
        for position, letter, replacement in ((1, "s", "/tmp/br.sock"), (2, "k", "zLeft"), (3, "t", ""),
                                              (4, "c", "zresize-pane -g @secret"), (5, "x", "")):
            args = fields()
            args[position - 1] = replacement
            fragment = "field %d has tag '%s' (expected '%s')" % (position, replacement[:1], letter)
            match = self.assert_rejected(args, fragment, secret="secret")
            self.assertEqual(match.group("remedy"), ALIAS_REMEDY)
        self.assert_rejected(fields()[:4] + ["X"], "field 5 has tag 'X' (expected 'x')")

    def test_empty_socket_key_table(self):
        self.assert_rejected(["s", "kLeft", "tresize-repeat", "cresize-pane -L 2", "x"], "empty socket path")
        self.assert_rejected(["s/tmp/br.sock", "k", "tresize-repeat", "cresize-pane -L 2", "x"], "empty KEY")
        match = self.assert_rejected(["s/tmp/br.sock", "kLeft", "t", "cresize-pane -L 2", "x"],
                                     "empty TABLE for KEY 'Left'")
        self.assertNotIn("resize-pane", match.group(0))

    def test_empty_command(self):
        match = self.assert_rejected(["s/tmp/br.sock", "kLeft", "tresize-repeat", "c", "x"],
                                     "empty COMMAND for KEY 'Left' TABLE 'resize-repeat'")
        self.assertEqual(match.group("remedy"), "bind-repeat needs one tmux command string, "
                                                "e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'")

    def test_blank_command(self):
        for blank in (" ", "\t", "\n", " \t\n"):
            self.assert_rejected(fields(command=blank), "blank COMMAND (length %d) for KEY 'Left'" % len(blank))
        self.assert_rejected(fields(command=" \t", key=";", table="a b"),
                             "blank COMMAND (length 2) for KEY ';' TABLE 'a b'")

    def test_nonempty_extra(self):
        for extra in ("extra", " ", "\t\n"):
            self.assert_rejected(fields(extra=extra), "unexpected extra argument after COMMAND (length %d) "
                                 "for KEY 'Left' TABLE 'resize-repeat'" % len(extra), secret="resize-pane")

    def test_command_text_is_never_executed(self):
        marker = self.ws.path("never-created")
        self.assertEqual(self.run_adapter(fields(command="touch " + marker)).returncode, 0)  # installed later, not run
        self.assert_rejected(fields(command="touch " + marker, extra="oops"), "unexpected extra argument")
        self.assert_rejected(["/tmp/br.sock", "kLeft", "tresize-repeat", "ctouch " + marker, "x"],
                             "field 1 has tag '/' (expected 's')")
        self.assertFalse(os.path.exists(marker))
        self.assertEqual(self.tmux_calls(), 0)


if __name__ == "__main__":
    unittest.main()
```

**Why these shapes**: `case "$1"*` separates "wrong tag" from "empty value" so `c` alone reports the actionable "empty COMMAND" rather than a confusing tag error; `*[![:space:]]*` catches a COMMAND of only spaces/tabs/newlines without spawning `tr`; `die` is the single exit path so later items cannot accidentally print on success (run-shell would show it in view mode); the shim-first PATH proves "never acted on" by observation, not by reading the script; the sourcing dump reads the contract variables without adding a debug flag to the product.

### Integration Points

```yaml
CONFIG: none
DATABASE: none
DOCS: none (no user-facing/config/API surface change). Report for P1.M5.T3.S1: the README must state that an absent
  and an explicit empty 4th argument are indistinguishable to the adapter (only visible nonempty extras are refused).
HARNESS: none — tests/brharness.py byte-identical (md5 before/after); only brharness.Workspace is imported.
CONTRACT (consumed by P1.M2.T1.S2/S3 and P1.M2.T2 — keep names, order and the success path):
  - globals after `parse_fields "$@"`: SOCKET, KEY, TABLE, COMMAND, EXTRA (== "" on success); scratch REPLY
  - die PROBLEM REMEDY  -> "tmux-bind-repeat: PROBLEM; expected bind-repeat KEY TABLE ...COMMAND...; REMEDY", exit 1
  - untag LETTER ARG POSITION -> REPLY (dies on a wrong tag; prints only the first character of the field)
  - check order: argc, tags 1..5, SOCKET, KEY, TABLE, COMMAND empty, COMMAND blank, EXTRA
  - the last line of the file is `parse_fields "$@"`; S2/S3 add content rules AFTER it (each a `[ … ] || die`),
    M2.T2 appends the two `tmux -N -S "$SOCKET" bind-key …` calls; the success path must stay output-free
  - tests: AdapterCase (setUp/run_adapter/tmux_calls/assert_rejected), fields(), SHIM, DUMP, SHAPE are importable
    by sibling test modules under `unittest discover -s tests`
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n scripts/bind-repeat.sh                                   # no output = parses
shellcheck scripts/bind-repeat.sh                              # expected: no output (0.12.0)
ruff check tests/test_adapter.py                               # expected: All checks passed!  (not pyflakes)
grep -cE '\blocal\b|\[\[|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # expected: 0
ls *.tmux 2>/dev/null | wc -l                                  # expected: 0
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_adapter.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR'
# expected: 9 "test_… ok" lines (FieldProtocolTests), "Ran 9 tests", "OK", no "skipped"
PYTHONPATH=tests python3 -c "from test_adapter import AdapterCase, FieldProtocolTests, fields, SHAPE, DUMP; assert len(fields()) == 5 and fields()[0].startswith('s'); print('contract ok')"
# expected: contract ok
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3     # full suite; test_control.py is owned by the
#   parallel item P1.M1.T2.S2 — if ONLY that file fails, report it, do not touch it
```

### Level 3: Integration Testing (the alias shape, by hand; isolation)

```bash
# 3a. Exactly what run-shell -E executes for `bind-repeat a alpha 'set-option -ag @trace A'` (from /, no $PWD/$HOME use):
cd / && sh /home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh \
  "s/tmp/tmux-1000/default,603788,0" ka talpha 'cset-option -ag @trace A' x; echo "exit=$?"
# expected: exit=0 and nothing else on stdout/stderr
# 3b. Missing COMMAND (arrives as bare c) and a nonempty extra:
sh /home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh s/tmp/x.sock ka talpha c x; echo "exit=$?"
# expected: tmux-bind-repeat: empty COMMAND for KEY 'a' TABLE 'alpha'; expected bind-repeat KEY TABLE ...COMMAND...; bind-repeat needs one tmux command string, e.g. bind-repeat a alpha 'resize-pane -L 2'   / exit=1
sh /home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh s/tmp/x.sock ka talpha 'cx' 'xextra'; echo "exit=$?"
# expected: tmux-bind-repeat: unexpected extra argument after COMMAND (length 5) for KEY 'a' TABLE 'alpha'; … ; bind-repeat takes exactly KEY TABLE COMMAND; remove the extra argument   / exit=1
# 3c. Isolation, before AND after Level 2:
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l     # identical (0 when idle)
md5sum tests/brharness.py                                             # identical to Task 0
git status --porcelain | grep -v '^.. plan/'                          # only "?? scripts/" and "?? tests/test_adapter.py"
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs (no server involved; must be deterministic and fast, ~0.05 s):
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_adapter.py' 2>&1 | tail -1; done   # OK / OK / OK
# 4b. Mutations on a SCRATCH COPY (never the real files). SCRIPT is derived from __file__, so the copy is self-contained:
rm -rf /tmp/brmut3 && mkdir -p /tmp/brmut3 && cp -r scripts tests /tmp/brmut3/
#   (a) argc gate off  -> test_argument_count_must_be_five FAILS (bash "unbound variable" / exit 0 for 6–7 args)
sed -i 's/\[ "\$#" -eq 5 \]/[ "$#" -ge 0 ]/' /tmp/brmut3/scripts/bind-repeat.sh
python3 -B -m unittest discover -s /tmp/brmut3/tests -p 'test_adapter.py' 2>&1 | grep -E '^(FAIL|ERROR):|^Ran|^OK|^FAILED'
#   (b) blank gate off -> test_blank_command FAILS (a whitespace COMMAND is accepted)
cp scripts/bind-repeat.sh /tmp/brmut3/scripts/ && sed -i 's/\*\[!\[:space:\]\]\*)/UNREACHABLE)/' /tmp/brmut3/scripts/bind-repeat.sh
python3 -B -m unittest discover -s /tmp/brmut3/tests -p 'test_adapter.py' 2>&1 | grep -E '^(FAIL|ERROR):|^Ran|^OK|^FAILED'
#   (c) extra gate off -> test_nonempty_extra and test_command_text_is_never_executed FAIL
cp scripts/bind-repeat.sh /tmp/brmut3/scripts/ && sed -i '/unexpected extra argument/,+1d' /tmp/brmut3/scripts/bind-repeat.sh
python3 -B -m unittest discover -s /tmp/brmut3/tests -p 'test_adapter.py' 2>&1 | grep -E '^(FAIL|ERROR):|^Ran|^OK|^FAILED'
#   (d) leak: print the whole field on a tag mismatch -> test_unknown_or_missing_tag FAILS on the "secret" assertion
cp scripts/bind-repeat.sh /tmp/brmut3/scripts/ && python3 - <<'EOF'
p = "/tmp/brmut3/scripts/bind-repeat.sh"; s = open(p).read()
assert """'${2%"${2#?}"}'""" in s; open(p, "w").write(s.replace("""'${2%"${2#?}"}'""", "'$2'"))
EOF
python3 -B -m unittest discover -s /tmp/brmut3/tests -p 'test_adapter.py' 2>&1 | grep -E '^(FAIL|ERROR):|^Ran|^OK|^FAILED'
rm -rf /tmp/brmut3
# expected for each of (a)–(d): "FAILED (failures=…)" naming exactly the tests above — never "OK"
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n` and `shellcheck scripts/bind-repeat.sh` clean; bashism grep → 0; `ruff check tests/test_adapter.py` clean
- [ ] `python3 -B -m unittest discover -s tests -p 'test_adapter.py' -v` → `Ran 9 tests`, `OK`, zero skips, three times
- [ ] Full suite green (or only `tests/test_control.py` failing for the parallel item's reasons — reported, not touched)
- [ ] `tests/brharness.py` and every other file byte-identical (md5 / git status); no `tests/__init__.py`; no root `*.tmux`
- [ ] Mutations (a)–(d) fail exactly the named tests on the scratch copy

### Feature Validation

- [ ] All eight diagnostic rows reproduced byte-exact; every rejection: exit 1, empty stdout, zero shim log lines
- [ ] Tag/argc messages carry no command text; `touch <marker>` COMMAND never creates the file (valid or rejected)
- [ ] Valid fields (space in socket, `M-Up`, quotes/`#`/`$HOME`/`\;`/newline/tab in COMMAND) read back verbatim; EXTRA == ""
- [ ] Absent 4th argument (`x` alone) accepted; any nonempty extra — including whitespace — refused
- [ ] Check order as pinned (first failing check wins)

### Code Quality Validation

- [ ] Script is dash-clean POSIX: `set -u` only, functions, `case`, parameter expansion; no `local`/arrays/`[[`/`eval`
- [ ] Only `die` writes to stderr; success path has no output and no `exit`
- [ ] Test module follows `tests/test_fixtures.py` style (docstring naming the PRP, stdlib, %-formatting, ≤100 cols)

### Documentation & Deployment

- [ ] Header comment names the item and the alias invocation; the trailing comment marks the S2/S3/M2.T2 insertion point
- [ ] No docs/config/env added; result reports the README limit (absent vs empty 4th argument) for P1.M5.T3.S1

## Anti-Patterns to Avoid

- ❌ Don't reference `$1`…`$5` before the argc check (set -u aborts with bash's own message — not BR8)
- ❌ Don't use `s?*` for the tag test (an empty value would be reported as a wrong tag) or an unquoted letter in `case`
- ❌ Don't print a whole field on a tag mismatch, and never the COMMAND text anywhere — first char / KEY / TABLE / lengths only
- ❌ Don't `eval`, `sh -c`, unquote, trim or "fix" any field — `#{q:N}` already delivered it verbatim
- ❌ Don't call tmux in this item, don't add `set -e`, `local`, arrays, `[[ ]]`, `${var//}` (bashisms)
- ❌ Don't modify `tests/brharness.py`, `tests/test_control.py` (parallel item), PRD.md/SPEC.md, or create `tests/__init__.py` / a root `*.tmux`
- ❌ Don't invoke the script by path in tests (exec bit is not part of the contract) — always `/bin/sh SCRIPT`
- ❌ Don't forget the trailing NUL in the read-back expectation (`printf '%s\0'` emits one after every element)
- ❌ Don't skip the failing-first run of the tests (Task 1) or the mutation checks (Level 4)

---

**Confidence Score**: 9/10 — the complete script and the test file were executed on this host during research (`research/probe_bind_repeat.sh`, `research/probe_test_adapter.py`: 7 tests OK, shellcheck and ruff clean), every diagnostic string was captured from real runs, and the two additions over the probe (argument count 7, the socket-tag variant of the never-executed test) reuse verified mechanics; the only unverified-by-run delta is the exact final 9-test file as pasted, which Task 2 executes immediately.
