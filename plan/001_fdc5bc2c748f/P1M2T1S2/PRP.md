---
name: "PRP P1.M2.T1.S2 — KEY validation and tmux-boundary escaping (scripts/bind-repeat.sh + tests/test_key.py)"
description: |
Adds the KEY content gate to the config-time adapter `scripts/bind-repeat.sh` (POSIX sh, `set -u`) created by
P1.M2.T1.S1, and its suite `tests/test_key.py` (unittest, stdlib only, imports the S1 test contract). After S1's
`parse_fields "$@"` has accepted the five tagged fields, `validate_key` refuses a KEY that contains whitespace or
control characters (reported by LENGTH only — never echoed, always one line) or is a wildcard/mouse/wheel pseudo-key
(`Any None Mouse* BMouse* Wheel* *Mouse DoubleClick* TripleClick*`), each through S1's `die PROBLEM REMEDY`
(`tmux-bind-repeat: …; expected bind-repeat KEY TABLE ...COMMAND...; …`, exit 1, no tmux call). On success it sets
the global `KEY_ARG`: `\;` for a lone `;` (a bare `;` argv element is a command separator at the tmux CLI boundary —
proven on 3.8a) and KEY unchanged otherwise (SPEC: "Let tmux perform final key validation and canonicalization").
Checks run under `LC_ALL=C` so the character classes and `${#KEY}` are byte-based. No tmux call, no `--` handling
(that is P1.M2.T2's: `bind-key … -- "$KEY_ARG"`), no TABLE/COMMAND rules (P1.M2.T1.S3), no docs.
---

## Goal

**Feature Goal**: make `bind-repeat KEY TABLE 'COMMAND'` refuse any KEY that is not "a single concrete tmux keyboard key name or character" (SPEC.md line 48) — locally, with the BR8 diagnostic shape, before tmux is ever invoked — and hand P1.M2.T2 the exact argv element `bind-key` needs (`KEY_ARG`), including the one escaping the tmux CLI boundary requires for a literal `;`.

**Deliverable**: MODIFY `scripts/bind-repeat.sh` (replace the trailing S1 marker comment with the `validate_key` function + its call, ≈24 lines, verified byte-exact in `research/s2_block.sh` / `research/probe_bind_repeat.sh`) and CREATE `tests/test_key.py` (6 tests in `KeyValidationTests(AdapterCase)`, verified byte-exact in `research/probe_test_key.py`). Nothing else changes; no docs.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_key.py' -v` → `Ran 6 tests … OK` three times in a row; `test_adapter.py` still `Ran 9 tests … OK` (S1 untouched in behavior); `shellcheck scripts/bind-repeat.sh` clean; `ruff check tests/test_key.py` clean; `sh scripts/bind-repeat.sh s/tmp/x.sock kAny talpha 'cresize-pane -L 2' x; echo $?` prints `tmux-bind-repeat: unsupported KEY 'Any' for TABLE 'alpha': wildcard, mouse and wheel keys are not supported; expected bind-repeat KEY TABLE ...COMMAND...; write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left alpha 'resize-pane -L 2'` then `1`; a KEY of `;` yields `KEY_ARG` = `\;`; every rejection: exit 1, empty stdout, ONE stderr line, zero shim log lines; mutations (a)–(e) each fail the named tests on a scratch copy; `git status --porcelain | grep -v '^.. plan/'` shows exactly ` M scripts/bind-repeat.sh` and `?? tests/test_key.py`.

## User Persona

**Target User**: the implementing agent; then P1.M2.T1.S3 (inserts TABLE/COMMAND rules after `validate_key`), P1.M2.T2.S1/S2 (consume `KEY_ARG` in the two `bind-key` calls, always as `-- "$KEY_ARG"`), P1.M4.T2.S2 (adversarial fixtures: `Any`, mouse names, newline keys).

**Use Case**: config-load time, once per `bind-repeat` declaration. The alias hands the adapter `k<KEY>`; the user may have written anything there — a real key (`Left`, `M-Up`, `C-x`, `,`), a literal `;`, a dash key, a mouse pseudo-key, or junk with a space/newline.

**User Journey**: (1) user writes `bind-repeat ';' alpha 'resize-pane -L 2'` → (2) S1 strips the tag → (3) `validate_key` accepts and sets `KEY_ARG='\;'` → (4) M2.T2 runs `tmux … bind-key -r -T alpha -- '\;' …` and `list-keys` shows `bind-key -r -T alpha \; …`. For `bind-repeat 'Any' alpha …` the user instead sees one line naming the key and the table with a remedy, nothing is bound, and only that declaration fails.

**Pain Points Addressed**: tmux silently ACCEPTS `Any` (binds every key — violates BR3 "No global Any") and mouse pseudo-keys such as `MouseDragEnd1Pane`; a bare `;` is eaten as a command separator ("too few arguments") and the rest of the bind line is executed as a command; a KEY with an embedded newline would otherwise produce confusing multi-line or misparsed input. All are now caught before tmux with an actionable message.

## Why

- **Business value**: BR1 ("a normal keyboard key") and BR8 ("Bad input is local to the offending declaration. Give the offending key/table … and a remedy. Do not run malformed command text") for the KEY field; BR3 (no `Any`).
- **Integration**: consumes `KEY`, `TABLE`, `die` and the check order from S1 (contract below); produces `KEY_ARG` for M2.T2. Runs after ALL S1 checks (including the EXTRA check) — S1's messages win when both fields are bad.
- **Problems solved**: the three dangerous/hard tmux-boundary cases found in the probe (`research/notes.md` §1): `Any` and `Mouse*` are accepted by tmux; a lone `;` must be `\;`; `--` is mandatory for `-` (M2.T2's call shape, pinned in the contract comment).

## What

1. **Input**: globals `KEY`, `TABLE` and function `die` exactly as left by S1's `parse_fields "$@"` (S1 has already refused an empty KEY, a blank COMMAND and any nonempty EXTRA).
2. **Checks (pinned order, first failure wins, each via `die`, exit 1, nothing on stdout, no tmux call)**:

| # | Trigger | PROBLEM | REMEDY |
| --- | --- | --- | --- |
| 1 | KEY contains any `[[:space:]]` or `[[:cntrl:]]` byte (space, tab, newline, CR, `0x01`–`0x1F`, `0x7F`) | `invalid KEY (length N) for TABLE 'T': whitespace and control characters are not a key` — N = `${#KEY}` in BYTES; the KEY is never echoed | `write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left T 'resize-pane -L 2'` |
| 2 | KEY is exactly `Any` or `None`, starts with `Mouse`, `BMouse`, `Wheel`, `DoubleClick` or `TripleClick`, or ends with `Mouse` | `unsupported KEY 'K' for TABLE 'T': wildcard, mouse and wheel keys are not supported` | same remedy |

3. **Success**: `KEY_ARG` = `\;` (backslash + semicolon) when KEY is a lone `;`; otherwise `KEY_ARG` = KEY, byte for byte — no trimming, no case folding, no modifier parsing (SPEC: "do not invent a second modifier grammar"). Exit 0, no output, no tmux call.
4. **Accepted classes (verified on tmux 3.8a, `research/notes.md` §1)**: arrows (`Left` `Up` …), modifiers (`M-Up`, `C-x`, `S-Left`, `C-M-Left`), function keys, `,` `.` `=` `[` `]` `~` `#`, a leading `-`, quoted literal `;`, single punctuation/UTF-8 characters, named keys like `Space`/`Enter`/`Tab`. **Left to tmux** (pass through unchanged; tmux answers `unknown key: …` at bind time and M2.T2 reports it): `a;b`, `;foo`, `C-;`, `-x`, lowercase names, a lone NBSP (not ASCII whitespace under `LC_ALL=C`).
5. **Locale**: `validate_key` runs `LC_ALL=C; export LC_ALL` first (persists for S3/M2.T2 — deterministic byte semantics). Removing it is detected by a test (NBSP length 2 vs 1).
6. **Out of scope**: TABLE/COMMAND content rules (P1.M2.T1.S3); any `tmux` call and the `--` separator (P1.M2.T2 — contract comment says `-- "$KEY_ARG"`); the alias/entry point (P1.M3); docs. Generalizing the `;` escape to trailing `;` (`C-;` → `C-\;`, which binds on 3.8a) is NOT done — the item spec says a lone `;` only; noted for a follow-up.

### Success Criteria

- [ ] `tests/test_key.py` has exactly the 6 tests below and passes 3× (`Ran 6 tests`, `OK`, zero skips); `test_adapter.py` still `Ran 9 tests OK`
- [ ] Both PROBLEM rows reproduce byte-exact (one stderr line matching S1's `SHAPE`, exit 1, empty stdout, zero shim lines); control bytes of a rejected KEY appear nowhere in stderr
- [ ] Accepted keys read back with `KEY` unchanged and `KEY_ARG` == KEY; `;` → `KEY_ARG` == `\;`; `\;` (already escaped) → unchanged
- [ ] Check order pinned: S1's `empty KEY`, `blank COMMAND`, `unexpected extra argument` win over the KEY rules
- [ ] `shellcheck scripts/bind-repeat.sh` clean; `ruff check tests/test_key.py` clean; `grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh` → 0
- [ ] `md5sum tests/brharness.py tests/test_adapter.py` unchanged; `git status --porcelain | grep -v '^.. plan/'` → only ` M scripts/bind-repeat.sh`, `?? tests/test_key.py`
- [ ] Level 4 mutations (a)–(e) each make the named test(s) FAIL on a scratch copy

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes: the exact block to insert (ran on this host as part of the merged script — shellcheck clean), the exact test file (ran green 3×, ruff clean), the exact marker line it replaces, S1's exported test names and `die` shape, the verified tmux 3.8a behaviour table for every key class, and the reasons behind each rule are all included. The only dependency is the S1 file, which is committed.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: plan/001_fdc5bc2c748f/P1M2T1S2/research/s2_block.sh
  why: THE text to insert — replaces the S1 marker comment (the last line of scripts/bind-repeat.sh). Byte-exact.
  pattern: validate_key: LC_ALL=C → case *[[:space:][:cntrl:]]* → die (length only) → case pseudo-key list → die
           (name echoed) → # shellcheck disable=SC2034 → case ';' → KEY_ARG='\;' | *) KEY_ARG=$KEY; then `validate_key`
  gotcha: keep the SC2034 directive directly above the KEY_ARG `case` (KEY_ARG is only read by P1.M2.T2); keep
          the new trailing marker comment — S3 and M2.T2 insert after it.
- file: plan/001_fdc5bc2c748f/P1M2T1S2/research/probe_bind_repeat.sh
  why: S1's committed script with the block applied — the expected END STATE of scripts/bind-repeat.sh (diff against
       it after editing: `diff scripts/bind-repeat.sh research/probe_bind_repeat.sh` → identical).
  gotcha: verified `sh -n` + shellcheck clean; do not "improve" it (no set -e, no local, no [[ ]], no ${var//}).
- file: plan/001_fdc5bc2c748f/P1M2T1S2/research/probe_test_key.py
  why: the complete tests/test_key.py — copy verbatim (6 tests OK ×3, ruff clean). Imports SHAPE, AdapterCase, SH,
       SCRIPT, fields from test_adapter (S1 contract). Defines its own DUMP_KEY (reads KEY, KEY_ARG, TABLE).
  gotcha: the remedy strings embed $TABLE, hence key_remedy(table); "never echoed" checks stderr.split("\n")[0]
          because die's own line ends with a newline.
- file: plan/001_fdc5bc2c748f/P1M2T1S2/research/notes.md
  why: §1 the tmux 3.8a probe table (what tmux accepts: Any and MouseDragEnd1Pane are accepted; bare ';' splits;
       '--' needed for '-'; C-; fails but C-\; binds), §2 the LC_ALL/C facts, §3 the verified artefacts and mutations.
- file: scripts/bind-repeat.sh   (current, committed by P1.M2.T1.S1)
  why: the file you modify. Its last line is EXACTLY
       `# P1.M2.T1.S2/S3: KEY/TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here.`
       and the line above is `parse_fields "$@"`. `die PROBLEM REMEDY` prints one line to >&2 and exits 1.
  pattern: S1 style — functions with `case`, `[ … ] || die "…" "…"`, no output on the success path, no `exit` on success.
  gotcha: do not change anything above the marker; S1's 9 tests must stay green byte-for-byte in behaviour.
- file: tests/test_adapter.py   (lines 20–83: SH, SCRIPT, DUMP, SHAPE, fields(), class AdapterCase)
  why: importable contract: run_adapter(args) → CompletedProcess; tmux_calls() → int; assert_rejected(args, problem_fragment,
       secret=None) → SHAPE match (asserts exit 1, empty stdout, zero tmux calls); self.env is the whitelisted env dict
       (LANG=C, no LC_ALL, PATH with the shim first). `fields(key=…, table=…, command=…, extra=…, socket=…)`.
  gotcha: DO NOT EDIT this file (md5 before/after); never invoke the script by path — always /bin/sh SCRIPT.
- file: SPEC.md   (line 48)
  why: normative KEY rule quoted in "Goal": support arrows, modifiers, comma, dot, equals, leading '-', '['/']',
       quoted literal ';'; "Do not split on spaces or '+'"; reject empty, newline/control injection, Any, None and
       wildcard/mouse pseudo-keys; let tmux canonicalize; no second modifier grammar.
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§3 "Semicolons at the tmux CLI boundary")
  why: proof that a bare ';' argv element is a separator and that '\;' reaches bind-key as the ';' key; list-keys shows it.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap09.html#tag_09_03_05
  why: RE bracket expressions / character classes: [:space:] = space tab newline CR VT FF; [:cntrl:] = 0x00–0x1F, 0x7F.
  critical: a bracket expression may contain several classes: `[[:space:][:cntrl:]]`; under LC_ALL=C these are ASCII-only.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_13
  why: Pattern Matching Notation in `case` — `*[!…]]*` negation (S1 uses it) and `*` prefix/suffix patterns
       (`Mouse*`, `*Mouse`), `|` alternatives in one pattern list.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_06_02
  why: `${#var}` is the length in characters of the current locale — hence LC_ALL=C makes it bytes (verified 2 vs 1).
- url: https://www.shellcheck.net/wiki/SC2034
  why: "appears unused" for KEY_ARG; fixed by a `# shellcheck disable=SC2034` directive on the line before its `case`.
- url: https://man.openbsd.org/tmux.1#bind-key   (tmux 3.8a man page, bind-key / KEY NAMES / list-keys)
  why: key names and modifiers (C- M- S-), mouse/wheel names (MouseDown1, WheelUp, …), 'Any' wildcard; `--` ends options.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, unittest, stdlib only)
scripts/
  bind-repeat.sh      # S1 adapter, committed: set -u; die, untag, parse_fields; ends with `parse_fields "$@"` + marker comment
tests/
  test_adapter.py     # S1: AdapterCase, fields(), SHIM, DUMP, SHAPE; 9 tests green — DO NOT EDIT
  test_key.py         # does not exist yet (this item creates it)
  brharness.py test_isolation.py test_server.py test_client.py test_fixtures.py test_control.py   # green, untouched
plan/001_fdc5bc2c748f/P1M2T1S2/research/   # s2_block.sh, probe_bind_repeat.sh, probe_test_key.py, notes.md
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
scripts/
  bind-repeat.sh      # MODIFIED: + validate_key() and its call after `parse_fields "$@"`; new trailing marker for S3/M2.T2
tests/
  test_key.py         # NEW: KeyValidationTests(AdapterCase) — 6 tests (pass-through, ';' escape, whitespace/control,
                      #      pseudo-keys, check order, byte lengths under LC_ALL=C)
  test_adapter.py brharness.py …   # UNCHANGED (md5 identical)
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: tmux 3.8a ACCEPTS `Any` (binds every key) and `MouseDragEnd1Pane` — only the adapter stands between the
#   user's KEY and a global/pseudo binding. The pseudo-key list is a `case` pattern list, matched BEFORE anything is bound.
# CRITICAL: a bare `;` argv element is a command separator at the tmux CLI boundary (probe: "command bind-key: too few
#   arguments", the remainder ran as a command). KEY_ARG='\;' is the only escaping this item does; '\;' already present
#   in KEY is left verbatim (tmux reads it as the ';' key).
# CRITICAL: `--` before the key is M2.T2's job (probe: `bind-key -T t - Left …` → "unknown command: Left"). KEY '-'
#   passes through as KEY_ARG='-' here; the trailing comment in the script pins `-- "$KEY_ARG"` for M2.T2.
# CRITICAL: never echo a KEY that failed the whitespace/control check — print ${#KEY} only; keep the message ONE line
#   (S1's SHAPE regex and run-shell's view-mode output assume one line).
# GOTCHA: S1's parse_fields runs to completion first — a bad KEY plus a nonempty EXTRA reports S1's "unexpected extra
#   argument"; a bad KEY plus a blank COMMAND reports S1's "blank COMMAND". Pinned by test_field_protocol_runs_first.
# GOTCHA: S1's messages print KEY verbatim, so a newline KEY combined with an S1 failure gives a two-line diagnostic.
#   Not yours to fix (S1 owns parse_fields) — report it as a limit for the docs item P1.M5.T3.S1.
# GOTCHA: shellcheck flags KEY_ARG as unused (SC2034) because only P1.M2.T2 reads it — the directive is required.
# GOTCHA: S1's bashism grep `\[\[` false-positives on the POSIX class `[[:space:]]`; use `\[\[[^:]` (expected: 0).
# GOTCHA: the test for LC_ALL=C needs a UTF-8 locale name; C.utf8 exists on this host. Without it the test still passes
#   (fallback to C) — it just stops detecting the mutation.
# GOTCHA: /bin/sh is bash here; the block is dash-clean POSIX: no local, arrays, [[ ]], eval, ${var//}, $(...) on KEY.
# GOTCHA: never create a root-level *.tmux or tests/__init__.py; never invoke the script by path; no exec bit needed.
```

## Implementation Blueprint

### Data models and structure

```sh
# scripts/bind-repeat.sh after this item (tail of the file)
parse_fields "$@"          # S1: sets SOCKET KEY TABLE COMMAND EXTRA; dies on shape errors
validate_key               # S2 (this item): KEY content gate → KEY_ARG; dies on the two KEY rules
# P1.M2.T1.S3: TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here (use -- "$KEY_ARG").
# globals after validate_key: KEY_ARG (=='\;' iff KEY==';', else == KEY); LC_ALL=C exported; KEY/TABLE unchanged
```

```python
# tests/test_key.py
DUMP_KEY        # '. "$0" "$@"; printf \'%s\\0\' "$KEY" "$KEY_ARG" "$TABLE"'  (read-back contract of this item)
key_remedy(table) -> str     # the REMEDY text, which embeds the table name
PASSTHROUGH     # 24 keys that must pass unchanged (named, modifier, punctuation, '-', '[', ']', UTF-8, tmux-rejected junk)
CTRL            # "\t\n\r\x01\x1b\x7f" — bytes that must never appear in a diagnostic line
class KeyValidationTests(AdapterCase): read_back(key) / 6 tests
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
  - RUN: git status --porcelain | grep -v '^.. plan/'          # expected: empty (S1 committed); else inspect, don't overwrite
  - RUN: tail -1 scripts/bind-repeat.sh                        # must be the exact S1 marker comment (see YAML refs)
  - RUN: grep -c 'def test_' tests/test_adapter.py; md5sum tests/brharness.py tests/test_adapter.py; ls tests/test_key.py
        # expected: 9; record md5s; "No such file" for test_key.py
  - RUN: python3 -B -m unittest discover -s tests -p 'test_adapter.py' 2>&1 | tail -1      # OK (Ran 9 tests)
  - RUN: PYTHONPATH=tests python3 -c "from test_adapter import SHAPE, AdapterCase, SH, SCRIPT, fields; print('S1 contract ok')"

Task 1: CREATE tests/test_key.py — copy research/probe_test_key.py verbatim (also reproduced below); tests must FAIL first
  - RUN: ruff check tests/test_key.py && python3 -B -m unittest discover -s tests -p 'test_key.py' 2>&1 | tail -1
    EXPECT FAILED (the current script has no validate_key: pseudo-keys/whitespace accepted → exit 0 instead of 1)

Task 2: MODIFY scripts/bind-repeat.sh — replace the LAST LINE (the S1 marker comment) with research/s2_block.sh
  - RUN: diff scripts/bind-repeat.sh research/probe_bind_repeat.sh    # expected: no output (byte-identical end state)
  - RUN: sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh    # no output = clean
  - RUN: python3 -B -m unittest discover -s tests -p 'test_key.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR'
    EXPECT 6 "test_… ok" lines, "Ran 6 tests", "OK"

Task 3: VALIDATE — Levels 1–4 below (lint, refined bashism grep, both suites ×3, full suite, manual runs from /,
        mutations a–e, md5 + git status). Nothing else is written.
```

### Implementation Patterns & Key Details

```sh
# ---- research/s2_block.sh: replaces the S1 marker comment (last line of scripts/bind-repeat.sh) ----
# P1.M2.T1.S2: KEY content validation and tmux-boundary escaping.
validate_key() {
    # validate_key -> KEY_ARG: the single argv element bind-key must receive for KEY
    LC_ALL=C; export LC_ALL   # byte semantics for the character classes and for ${#KEY}
    case $KEY in
        *[[:space:][:cntrl:]]*)
            die "invalid KEY (length ${#KEY}) for TABLE '$TABLE': whitespace and control characters are not a key" \
                "write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left $TABLE 'resize-pane -L 2'" ;;
    esac
    case $KEY in
        Any|None|Mouse*|BMouse*|Wheel*|*Mouse|DoubleClick*|TripleClick*)
            die "unsupported KEY '$KEY' for TABLE '$TABLE': wildcard, mouse and wheel keys are not supported" \
                "write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left $TABLE 'resize-pane -L 2'" ;;
    esac
    # shellcheck disable=SC2034  # KEY_ARG is consumed by the P1.M2.T2 bind-key calls
    case $KEY in
        ';') KEY_ARG='\;' ;;   # a bare ';' argv element is a command separator at the tmux CLI boundary
        *) KEY_ARG=$KEY ;;
    esac
}

validate_key
# P1.M2.T1.S3: TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here (use -- "$KEY_ARG").
```

```python
# ---- tests/test_key.py (== research/probe_test_key.py) ----
"""KEY validation and tmux-boundary escaping tests for scripts/bind-repeat.sh (PRP P1.M2.T1.S2).

After the P1.M2.T1.S1 field protocol, KEY is refused when it contains whitespace
or control characters (reported by length only, never echoed) or is a wildcard or
mouse/wheel pseudo-key (Any, None, Mouse*, BMouse*, Wheel*, *Mouse, DoubleClick*,
TripleClick*). KEY_ARG is '\\;' for a lone ';' — the argv element bind-key needs at
the tmux CLI boundary — and KEY unchanged otherwise. Nothing reaches tmux here
(P1.M2.T2 adds the bind-key calls).
"""

import subprocess
import unittest

from test_adapter import SHAPE, AdapterCase, SH, SCRIPT, fields

# Like test_adapter.DUMP, but reads back the KEY contract of this item.
DUMP_KEY = '. "$0" "$@"; printf \'%s\\0\' "$KEY" "$KEY_ARG" "$TABLE"'


def key_remedy(table):
    return "write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left %s 'resize-pane -L 2'" % table


PASSTHROUGH = ("Left", "M-Up", "C-x", ",", ".", "=", "-", "[", "]", "Up", "F1", "Space", "Enter", "Tab",
               "BSpace", "S-Left", "C-M-Left", "~", "#", "é", "a;b", ";foo", "C-;", "-x")
CTRL = "\t\n\r\x01\x1b\x7f"


class KeyValidationTests(AdapterCase):
    def read_back(self, key):
        """Run the script with `key` and return KEY, KEY_ARG, TABLE read back NUL-terminated."""
        argv = [SH, "-c", DUMP_KEY, SCRIPT] + fields(key=key)
        proc = subprocess.run(argv, env=self.env, capture_output=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
        self.assertEqual(self.tmux_calls(), 0)
        return proc.stdout.decode().split("\0")

    def test_keys_pass_through_unchanged(self):
        for key in PASSTHROUGH:
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)  # silent, no tmux
            self.assertEqual(self.read_back(key), [key, key, "resize-repeat", ""], key)

    def test_literal_semicolon_is_escaped(self):
        self.assertEqual(self.read_back(";"), [";", "\\;", "resize-repeat", ""])
        self.assertEqual(self.read_back("\\;"), ["\\;", "\\;", "resize-repeat", ""])  # already escaped: verbatim
        proc = self.run_adapter(fields(key=";", table="a;b", command="display-message ;"))
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))

    def test_whitespace_and_control_keys_are_rejected_without_echo(self):
        for key in (" ", "Left ", "a b", "a\tb", "a\nb", "\r", "\x01", "\x1b", "\x7f"):
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout), (1, b""), repr(key))
            match = SHAPE.match(proc.stderr.decode())
            self.assertIsNotNone(match, repr(key))  # one line: the key never breaks the diagnostic shape
            self.assertEqual(match.group("problem"),
                             "invalid KEY (length %d) for TABLE 'resize-repeat': "
                             "whitespace and control characters are not a key" % len(key.encode()), repr(key))
            self.assertEqual(match.group("remedy"), key_remedy("resize-repeat"))
            lines = proc.stderr.decode().split("\n")  # control bytes are never echoed: one line, one newline
            self.assertEqual(lines[1:], [""], repr(key))
            for byte in CTRL:
                self.assertNotIn(byte, lines[0], repr(key))
        self.assertEqual(self.tmux_calls(), 0)

    def test_pseudo_keys_are_rejected_by_name(self):
        for key in ("Any", "None", "Mouse", "MouseDown1", "MouseDragEnd1Pane", "BMouseDown1", "WheelUp",
                    "WheelDown", "DoubleClick1", "TripleClick1", "DragMouse"):
            match = self.assert_rejected(fields(key=key, table="beta"),
                                         "unsupported KEY '%s' for TABLE 'beta': "
                                         "wildcard, mouse and wheel keys are not supported" % key)
            self.assertEqual(match.group("remedy"), key_remedy("beta"))

    def test_field_protocol_runs_first(self):
        self.assert_rejected(["s/tmp/br.sock", "k", "tresize-repeat", "cresize-pane -L 2", "x"], "empty KEY")
        self.assert_rejected(fields(key="Any", extra="oops"), "unexpected extra argument after COMMAND")
        self.assert_rejected(fields(key=" ", command=" \t"), "blank COMMAND (length 2) for KEY ' '")
        self.assert_rejected(fields(key=" "), "invalid KEY (length 1)")

    def test_lengths_are_bytes_under_forced_c_locale(self):
        self.env["LC_ALL"] = "C.utf8"  # the script must still count bytes: NBSP is 2 bytes, 1 character
        self.assert_rejected(fields(key=" \u00a0"), "invalid KEY (length 3) for TABLE 'resize-repeat'")
        # NBSP alone is not ASCII whitespace: left to tmux (let tmux canonicalize)
        self.assertEqual(self.read_back("\u00a0"), ["\u00a0", "\u00a0", "resize-repeat", ""])


if __name__ == "__main__":
    unittest.main()
```

**Why these shapes**: the whitespace/control rule is checked first and reports only the byte length because the message must stay one line and must not reflect control bytes back to the terminal (run-shell shows it in view mode); the pseudo-key list is a single `case` pattern list copied from SPEC line 48 — prefix patterns catch every real mouse/wheel name (`MouseDragEnd1Pane` is accepted by tmux) while exact `Any`/`None` do not over-match names like `AnyKey` (left to tmux, which rejects them); the lone-`;` rule is a `case` branch instead of `${KEY//;}` (bashism); `PASSTHROUGH` deliberately includes keys tmux itself rejects (`a;b`, `;foo`, `C-;`, `-x`) to pin "the adapter does not invent a second key grammar"; the locale test is the only check that can detect a dropped `LC_ALL=C` (NBSP counts 2 bytes under C, 1 character under a UTF-8 locale).

### Integration Points

```yaml
CONFIG: none
DATABASE: none
DOCS: none (no user-facing/config/API surface change). Report for P1.M5.T3.S1: (1) KEY rules above — accepted
  classes and the two diagnostics; (2) limit: S1's diagnostics print KEY verbatim, so a newline KEY combined with
  an S1 failure (blank COMMAND / nonempty EXTRA) is a two-line message; (3) `C-;` is refused by tmux at bind time
  although `C-\;` would bind — a possible follow-up, not in v1.
HARNESS: none — tests/brharness.py and tests/test_adapter.py byte-identical (md5 before/after); only the S1 test
  contract is imported (SHAPE, AdapterCase, SH, SCRIPT, fields).
CONTRACT (consumed by P1.M2.T1.S3 and P1.M2.T2 — keep names, order and the output-free success path):
  - validate_key: reads globals KEY, TABLE; sets KEY_ARG; dies via S1's `die` on the two rules; exports LC_ALL=C
  - KEY_ARG: '\;' iff KEY == ';', else == KEY (never trimmed, folded or re-ordered)
  - file tail: `parse_fields "$@"` → `validate_key` → S3 inserts TABLE/COMMAND rules → M2.T2 appends the bind-key
    calls, ALWAYS as `tmux -N -S "$SOCKET" bind-key … -- "$KEY_ARG"` (the `--` protects '-', '[', ']' keys)
  - check order: all S1 checks (argc, tags, empties, blank COMMAND, EXTRA) → KEY whitespace/control → KEY pseudo-key
    → (S3) TABLE → COMMAND → (M2.T2) tmux
  - tests: KeyValidationTests, DUMP_KEY, key_remedy, PASSTHROUGH are importable by sibling modules under
    `unittest discover -s tests`; tests/test_key.py owns the name `test_key.py` (P1.M4 reuses AdapterCase, not this file)
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh      # no output = clean (the SC2034 directive is required)
ruff check tests/test_key.py                                          # expected: All checks passed!
grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # expected: 0
diff scripts/bind-repeat.sh plan/001_fdc5bc2c748f/P1M2T1S2/research/probe_bind_repeat.sh           # expected: no output
ls *.tmux tests/__init__.py 2>/dev/null | wc -l                       # expected: 0
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_key.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR'
# expected: 6 "test_… ok" lines (KeyValidationTests), "Ran 6 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_adapter.py' 2>&1 | tail -1     # expected: OK (Ran 9 tests) — S1 unchanged
PYTHONPATH=tests python3 -c "from test_key import KeyValidationTests, DUMP_KEY, key_remedy; assert sum(n.startswith('test_') for n in dir(KeyValidationTests)) == 6; assert '\$KEY_ARG' in DUMP_KEY; print('contract ok')"
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'   # full suite; timing-sensitive
#   control tests can flake — rerun once; never touch tests/test_control.py or any file other than the two above
```

### Level 3: Integration Testing (the alias shape, by hand; isolation)

```bash
# 3a. From / with absolute paths (no $PWD/$HOME dependence), exactly what run-shell -E executes for bind-repeat Any alpha …
cd /
B=/home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh
sh $B s/tmp/x.sock kAny talpha 'cresize-pane -L 2' x; echo "exit=$?"
# expected: tmux-bind-repeat: unsupported KEY 'Any' for TABLE 'alpha': wildcard, mouse and wheel keys are not supported; expected bind-repeat KEY TABLE ...COMMAND...; write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left alpha 'resize-pane -L 2'   / exit=1
sh $B s/tmp/x.sock "$(printf 'kLeft\t')" talpha 'cresize-pane -L 2' x; echo "exit=$?"
# expected: tmux-bind-repeat: invalid KEY (length 5) for TABLE 'alpha': whitespace and control characters are not a key; expected bind-repeat KEY TABLE ...COMMAND...; write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left alpha 'resize-pane -L 2'   / exit=1
sh -c '. "$0" "$@"; printf "[%s]\n" "$KEY_ARG"' $B s/tmp/x.sock 'k;' talpha 'cresize-pane -L 2' x
# expected: [\;]   (the argv element M2.T2 passes after --)
sh $B s/tmp/x.sock k- talpha 'cresize-pane -L 2' x; echo "exit=$?"      # expected: exit=0 and nothing else (dash key accepted)
# 3b. Isolation, before AND after Level 2:
md5sum tests/brharness.py tests/test_adapter.py                          # identical to Task 0
git status --porcelain | grep -v '^.. plan/'                              # exactly " M scripts/bind-repeat.sh" and "?? tests/test_key.py"
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l         # 0 when idle (this item starts no server)
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs (deterministic, ~0.15 s):
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_key.py' 2>&1 | tail -1; done   # OK / OK / OK
# 4b. Mutations on a SCRATCH COPY (never the real files; SCRIPT is derived from __file__, so the copy is self-contained):
R=plan/001_fdc5bc2c748f/P1M2T1S2/research; M=/tmp/brmut4; rm -rf $M && mkdir -p $M && cp -r scripts tests $M/
run() { python3 -B -m unittest discover -s $M/tests -p 'test_key.py' 2>&1 | grep -E '^(FAIL|ERROR):|^OK|^FAILED' | sed -E 's/ \(test_key[^)]*\)//' | tr '\n' ' '; echo; }
restore() { cp $R/probe_bind_repeat.sh $M/scripts/bind-repeat.sh; }
restore; sed -i 's/Any|None|Mouse\*|BMouse\*|Wheel\*|\*Mouse|DoubleClick\*|TripleClick\*)/NEVER*)/' $M/scripts/bind-repeat.sh; echo "(a) pseudo-key list removed:"; run
#   expected: FAIL: test_pseudo_keys_are_rejected_by_name … FAILED (failures=1)
restore; sed -i 's/LC_ALL=C; export LC_ALL/:/' $M/scripts/bind-repeat.sh; echo "(b) LC_ALL=C removed:"; run
#   expected: FAIL: test_lengths_are_bytes_under_forced_c_locale … FAILED (failures=1)
restore; python3 - "$M/scripts/bind-repeat.sh" <<'EOF'
import sys; p = sys.argv[1]; s = open(p).read(); old = "';') KEY_ARG='\\;'"; assert old in s; open(p, "w").write(s.replace(old, "';') KEY_ARG=';'", 1))
EOF
echo "(c) ';' not escaped:"; run            # expected: FAIL: test_literal_semicolon_is_escaped … FAILED (failures=1)
restore; sed -i 's/\*\[\[:space:\]\[:cntrl:\]\]\*)/NEVER*)/' $M/scripts/bind-repeat.sh; echo "(d) whitespace/control rule removed:"; run
#   expected: test_whitespace_and_control_keys_are_rejected_without_echo, test_field_protocol_runs_first, test_lengths_are_bytes_under_forced_c_locale FAIL … FAILED (failures=3)
restore; sed -i 's/^validate_key$/KEY=${KEY#"${KEY%%[![:space:]]*}"}; validate_key/' $M/scripts/bind-repeat.sh; echo "(e) KEY trimmed before validation:"; run
#   expected: test_keys_pass_through_unchanged (and others) FAIL — never OK
rm -rf $M
# 4c. Locale independence of the rejection itself: with a UTF-8 locale requested by the caller, ASCII rules still hold
LC_ALL=C.utf8 sh $B s/tmp/x.sock 'ka b' talpha 'cresize-pane -L 2' x; echo "exit=$?"     # expected: invalid KEY (length 3) … / exit=1
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n` and `shellcheck scripts/bind-repeat.sh` clean; refined bashism grep → 0; `ruff check tests/test_key.py` clean
- [ ] `test_key.py` → `Ran 6 tests`, `OK`, zero skips, three times; `test_adapter.py` → `Ran 9 tests`, `OK`
- [ ] Full suite green (or a non-reproducing timing flake in `test_control.py` — rerun once, report, never touch)
- [ ] `tests/brharness.py` and `tests/test_adapter.py` byte-identical (md5); no `tests/__init__.py`; no root `*.tmux`
- [ ] Mutations (a)–(e) fail exactly the named tests on the scratch copy

### Feature Validation

- [ ] Both diagnostic rows reproduced byte-exact; every rejection: exit 1, empty stdout, ONE stderr line, zero shim lines
- [ ] No control byte of a rejected KEY appears in stderr; pseudo-key message names the key and the table
- [ ] `;` → `KEY_ARG` == `\;`; `\;` → unchanged; the 24 PASSTHROUGH keys (incl. `-`, `[`, `]`, `,`, `.`, `=`, `M-Up`, `C-x`, `é`) → unchanged and silent
- [ ] `Any`, `None`, `Mouse*`, `BMouse*`, `Wheel*`, `*Mouse`, `DoubleClick*`, `TripleClick*` refused before tmux; check order: S1 checks first
- [ ] Runs from `/` with absolute paths; no tmux call anywhere in this item

### Code Quality Validation

- [ ] Block is dash-clean POSIX: `case` pattern lists, POSIX classes, parameter expansion only; no `local`/arrays/`[[`/`eval`/`${var//}`
- [ ] Only `die` writes to stderr; success path has no output and no `exit`; nothing above the S1 marker changed
- [ ] Test module follows `tests/test_adapter.py` style (docstring naming the PRP, stdlib, %-formatting, ≤100 cols), imports the S1 contract instead of copying it

### Documentation & Deployment

- [ ] Trailing comment names the S3 / M2.T2 insertion points and pins `-- "$KEY_ARG"`
- [ ] No docs/config/env added; result reports the three items under Integration Points DOCS for P1.M5.T3.S1

## Anti-Patterns to Avoid

- ❌ Don't echo a KEY that failed the whitespace/control check (control bytes back to the terminal, multi-line message) — length only
- ❌ Don't trim, fold, split on `+`/spaces, or "fix" KEY (SPEC: no second modifier grammar) — pass it through or refuse it
- ❌ Don't use `${KEY//;}`/`${KEY/…}` (bashism) or `echo | sed` (a process) — a `case` branch is enough
- ❌ Don't bind anything, don't call tmux, don't add `set -e`, don't drop the `# shellcheck disable=SC2034` directive
- ❌ Don't move the KEY checks into `parse_fields` or before it — S1's checks run first (pinned by a test); don't edit `tests/test_adapter.py`, `tests/brharness.py`, `tests/test_control.py`, PRD.md or SPEC.md
- ❌ Don't over-match: `Any*`/`None*` would refuse names tmux would simply reject itself — the SPEC list is exact for `Any`/`None`, prefix for the mouse/wheel families
- ❌ Don't generalize the `;` escape to `C-;` here (item scope: a lone `;`); don't forget the `--` note for M2.T2
- ❌ Don't skip the failing-first run (Task 1) or the mutation checks (Level 4)

---

**Confidence Score**: 9/10 — the exact insertion block ran as part of the merged script on this host (shellcheck clean), the exact test file ran green 3× (ruff clean), each tmux key class was probed on the real 3.8a CLI, every mutation was verified to kill precisely its test, and the S1 contract (marker line, `die`, exported test names) was read from the committed file. Residual risk: S1 is marked "Implementing" — if its trailing comment text changes, Task 0's `tail -1` check catches it before any edit.
