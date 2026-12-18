---
name: "PRP P1.M3.T1.S2 — Version floor and capability gate (bind_repeat.tmux, tests/test_registration.py)"
description: |
Adds `MIN_SUPPORTED='3.8'` and `check_capabilities` to the S1 entry point: `t -V` ("tmux 3.8a") is parsed with two
`LC_ALL=C sed -E` passes into an integer tuple and compared with `-gt`/`-eq`+`-ge` (never float or string: 3.10 > 3.8);
then five context-free read-only checks (`-V`, `show-options -s command-alias`, `display-message -p '#{q:pid}'` nonempty,
`run-shell 'test "#{1}" = x' x` rc 0, `run-shell -E 'printf %s "#{q:1}"' 'a b'` == `a\ b`). Any refusal prints ONE
`tmux-bind-repeat: …` stderr line, mirrors it with `display-message -l`, exits 1, and happens BEFORE any set-option or
bind-key (nothing else exists in the script yet; the T2 marker follows the gate). Tests: S1's two shims become gate-aware
(scripted answers from files; server-side shim delegates only the four read-only commands on the owned socket to the real
tmux); NEW GateTests ×4 + GateLoadTests ×2 pin `3.4`/`3.7c` refused with zero mutating calls, `3.8`/`3.8a`/`3.9`/`3.10`/
`4.0`/`next-3.9` accepted, unparseable `-V` output refused, each failed check's exact message + abort, and the real 3.8a
server passing both README recipes. README gains one "Supported tmux" paragraph seeded with the floor.
---

## Goal

**Feature Goal**: SPEC registration step 2 ("Target tmux 3.8+ … Gate on required behavior … Check capabilities without
injecting live keys … Report unsupported builds before editing bindings. No version sorting by decimal floats") becomes
executable code at the exact spot S1 left (`# P1.M3.T1.S2: … go here`), so P1.M3.T2 can register the alias only on a
server that is proven able to run it.

**Deliverable**: MODIFY `bind_repeat.tmux` (replace the S2 marker with the gate block under "Implementation Patterns");
MODIFY `tests/test_registration.py` (gate-aware shims, two S1 assertions updated as S1 intended, 6 new tests → 16);
MODIFY `README.md` (insert one "Supported tmux" paragraph after S1's "**Loading.**" paragraph).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 16 tests … OK`
(zero skips); full suite green; `sh -n` + `shellcheck` clean, bashism grep 0; `ruff check tests/test_registration.py`
clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged; every Level 4 mutation fails a named test;
`git status --porcelain | grep -v '^.. plan/'` shows only ` M bind_repeat.tmux`, ` M tests/test_registration.py`,
` M README.md`.

## User Persona

**Target User**: the implementing agent; then P1.M3.T2 (consumes `check_capabilities`, `MIN_SUPPORTED`, `gate_fail`,
and inserts its code after the T2 marker), P1.M5.T2.S1 (fills the README matrix), and any end user on an old tmux.

**Use Case**: a user on tmux 3.4 loads the plugin via TPM. TPM discards stderr, so without the message-line mirror they
would see nothing and get a silently broken plugin. With the gate they see `tmux-bind-repeat: tmux 3.4 is not supported
(need >= 3.8)` in the message line and nothing on their server changes.

**User Journey**: (1) tmux runs `bind_repeat.tmux` (TPM or run-shell) → (2) S1 resolves dir/socket → (3) the gate asks
the server five read-only questions → (4) all pass: silent, exit 0, T2 continues; any fail: one line on stderr + the
message line, exit 1, zero `set`/`bind` calls.

**Pain Points Addressed**: "support for earlier releases must be demonstrated, not inferred" (PRD §2); float version
sorts (`3.10 < 3.8`); probes that inject keys or need a client; TPM's discarded output.

## Why

- **Business value**: BR8 precision for the one error every user on an unsupported build will hit; G3/G4 resolution.
- **Integration**: consumes S1's `t()`, `fail()`, `SOCKET`; precedes T2 (alias), T3 (file). The matrix (P1.M5.T2.S1)
  supplies the evidence; this item supplies the refusal.
- **Problems solved**: one auditable gate; the exact capability checks the alias template depends on; no client, no key.

## What

1. **Input**: `t`, `SOCKET`, `fail` from S1 (contract: `t COMMAND…` = `"$TMUX_BIN" -N -S "$SOCKET" …`).
2. **Logic**: `check_capabilities` as written below, called once, before the T2 marker.
   | Condition | Result |
   | --- | --- |
   | `t -V` prints `tmux 3.8a` / `3.8` / `3.9` / `3.10` / `4.0` / `next-3.9` | tuple ≥ (3,8) → continue |
   | `t -V` prints `tmux 3.4` / `3.7c` | exit 1: `tmux-bind-repeat: tmux 3.4 is not supported (need >= 3.8)` + mirror; only `-V` and the mirror were called |
   | `-V` unparseable (`tmux garbage`, empty, rc≠0) | exit 1: `tmux-bind-repeat: cannot determine the tmux version (tmux -V printed '<what, or nothing>'); tmux >= 3.8 is required` |
   | `show-options -s command-alias` rc≠0 | exit 1: `… tmux 3.8a has no 'command-alias' array option; tmux >= 3.8 is required` |
   | `display-message -p '#{q:pid}'` empty | exit 1: `… does not know the #{q:} shell escape; …` |
   | `run-shell 'test "#{1}" = x' x` rc≠0 | exit 1: `… does not pass arguments to run-shell; …` |
   | `run-shell -E 'printf %s "#{q:1}"' 'a b'` ≠ `a\ b` | exit 1: `… does not accept run-shell -E with escaped arguments; …` |
   | all pass | exit 0, silent, exactly five server calls, nothing bound or set |
   Each failure aborts at the failing check: later checks are not run.
3. **Output**: `MIN_SUPPORTED`, `gate_fail`, `check_capabilities` in `bind_repeat.tmux`; marker
   `# P1.M3.T2: alias ownership and slot management go here` after the call. Consumed by P1.M3.T2.
4. **Docs**: README.md "Supported tmux" paragraph (Mode A), floor seeded; the matrix table is P1.M5.T2.S1's.
5. **Out of scope**: probing `-K`/`switch-client -T`/`bind-key -r`/`initial-repeat-time` (matrix proves them), alias
   registration (T2), file loading (T3), PTY assertion of the message line (P1.M4.T2.S3), README rewrite (P1.M5.T3.S1).

### Success Criteria

- [ ] `3.4` and `3.7c`: exit 1, exact stderr line, calls == `[-V]` + `display-message -l <same text>`; no mutating call
- [ ] `3.8`, `3.8a`, `3.9`, `3.10`, `4.0`, `next-3.9`: exit 0, silent, calls == the exact five-call sequence
- [ ] Unparseable `-V` (garbage / empty / rc 127): exact "cannot determine" line, only `-V` + mirror called
- [ ] Each of the four capability checks, when failing: its exact message, no later check run, no mutating call
- [ ] Real 3.8a server, both README recipes: silent, `list-keys` unchanged, every call `-N -S <owned socket>`, five calls
- [ ] Real server told `3.4`: explicit recipe fails (HarnessError), TPM recipe harmless, keys unchanged, two calls
- [ ] `sh -n`, shellcheck, bashism grep 0, mode 0755; README paragraph present; brharness untouched; 16 tests, 0 skips

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete gate block, every new/changed test code, the exact README paragraph, every tmux fact the assertions
rest on (notes §1, with two corrections to the architecture note), the S1 contracts (shims, classes, harness), the
preflight that proves S1 landed, and mutations that prove the tests bite.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: bind_repeat.tmux   (exists, 0755, from S1; last line is "# P1.M3.T1.S2: version floor and capability gate go here (use t for every server call).")
  why: REPLACE that marker line with the gate block under "Implementation Patterns" verbatim.
  gotcha: `fail()` exits 1; `t()` is the only allowed tmux call; no `local`/`[[`/`eval` (S1's BASHISMS regex scans the file).
- file: tests/test_registration.py   (exists, 10 tests; S1 contract)
  why: MODIFY per the exact code below: add constants + GATE_SHIM + GateCase; move run_entry/assert_fails_closed into
       GateCase; ContextTests(GateCase); update two assertions; RegistrationCase.install_shim; append GateTests,
       GateLoadTests. Reuse: read_log, UNSET, MALFORMED, DUMP, RegistrationCase, LoadTests (unchanged).
  gotcha: `AdapterCase.setUp` writes `ws.path("shim","tmux")` from test_adapter.SHIM and prepends that dir to
       `ws.env["PATH"]` IN PLACE — rewrite the file (same path) in GateCase.setUp; compute the real tmux path first.
- file: plan/001_fdc5bc2c748f/P1M3T1S1/PRP.md   ("Integration Points", "Implementation Patterns")
  why: the contract this item builds on: PLUGIN_DIR/SOCKET/t()/fail(); "S2 makes the prefix check non-vacuous".
- file: plan/001_fdc5bc2c748f/P1M3T1S2/research/notes.md   (verified facts §1, corrections §3, hazards §4)
  why: every assertion traces to a row; probe_gate.py / probe_gate2.py reproduce them on a private server.
- file: plan/001_fdc5bc2c748f/architecture/spec_gaps.md   (G3, G4, G21)  and  architecture/external_deps.md ("Capability floor")
  why: decisions assumed by the backlog: MIN_SUPPORTED=(3,8); safe context-free checks only; `-K` proven by the matrix.
  critical: G4's "`display-message -p '#{q:x}'` yields quoted output" is WRONG (x is a variable → empty; q: escapes,
       never quotes). Use the checks in this PRP, not that sentence.
- file: README.md
  why: Mode A edit — insert the paragraph after S1's paragraph that begins "**Loading.** `bind_repeat.tmux` is a `/bin/sh` program".
  gotcha: keep the "Design stage" banner and everything else (P1.M5.T3.S1 owns the rewrite).
- url: https://man.openbsd.org/tmux.1#run-shell
  why: "-E"; "argument … available as #{1}, #{2}"; exit status; `-b` forbidden on this path.
  critical: synchronous run-shell's job exit status becomes the client's rc (verified 3.8a) — the only observable used.
- url: https://man.openbsd.org/tmux.1#FORMATS
  why: `q:` "will escape sh(1) special characters" (backslash-escape, not quote); unknown modifiers expand to nothing.
- url: https://man.openbsd.org/tmux.1#display-message
  why: `-l` prints the message literally (the mirror shows `#{q:}` unexpanded); `-p` prints to stdout.
- url: https://man.openbsd.org/tmux.1#show-options
  why: `-s` server options; an unknown option → rc 1 "invalid option".
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sed.html#tag_20_116_13_03  and  …/test.html
  why: `-E` ERE, `\<n>` back-references; `[ int -ge int ]` integer tests (locale-free validation).
- url: https://www.shellcheck.net/wiki/SC2046
  why: why the tuple is parsed with two single-value `$(sed …)` calls, not `set -- $(… word splitting)`.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh -> bash, Python 3.14, shellcheck 0.12.0, unittest)
bind_repeat.tmux       # S1: resolve dir + socket, fail(), t(); LAST LINE = "# P1.M3.T1.S2: version floor and capability gate go here (use t for every server call)."
tests/
  brharness.py         # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT
  test_adapter.py      # SHIM (logs, exit 0, answers nothing), AdapterCase (shim first on PATH, self.env, self.log, tmux_argv())
  test_registration.py # S1: EntryFileTests, ContextTests(AdapterCase), RegistrationCase (baked-log shim, exit 0), LoadTests — 10 tests
  … other suites untouched
README.md              # "Design stage"; S1 added the "**Loading.**" paragraph after "The file is separate on purpose: …"
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # MODIFIED: MIN_SUPPORTED, gate_fail, check_capabilities + call; T2 marker after it
tests/test_registration.py   # MODIFIED: GATE_SHIM/answers, GateCase, GateTests ×4, RegistrationCase.install_shim, GateLoadTests ×2 (16 tests)
README.md                 # MODIFIED: one "Supported tmux" paragraph (Mode A)
everything else           # UNCHANGED
```

### Known Gotchas of our codebase & Library Quirks

```sh
# CRITICAL: never run the entry with your own environment (the agent's TMUX names the live server): direct runs use
#   GateCase/AdapterCase env (no TMUX); server runs use a private brharness server with the shim first on PATH.
# CRITICAL: `#{q:x}` is EMPTY (x = variable name) and `q:` ESCAPES (`a b` -> `a\ b`), it does not quote. The checks
#   below are the verified ones; do not "fix" them toward the architecture note's wording.
# CRITICAL: S1's shims answer nothing, so with the gate present every S1 valid-triple test would fail closed — the
#   shim changes in Task 2 are REQUIRED, not optional. S1 wrote its assertions expecting S2 ("none yet (P1.M3.T1.S2 adds the gate)").
# CRITICAL: `ws.env` is one dict mutated in place by S1's setUp (PATH prepended). Compute `shutil.which("tmux", path=…)`
#   BEFORE the prepend, or the "real" binary resolves to the shim itself.
# GOTCHA: `$(t -V)` captures stdout even when the client exits nonzero → the "cannot determine" message shows what was printed.
# GOTCHA: a failing sync run-shell prints `'…' returned N` on the client's STDOUT → redirect `>/dev/null` in the gate;
#   the `-E` printf check compares stdout exactly, so that message makes it fail (desired).
# GOTCHA: the shim log accumulates within a test; slice by `n = len(self.calls())` or remove `self.log` between subTests.
# GOTCHA: `display-message` without `-p` and with no attached client: rc 0, silent (the mirror is safe to assert on).
# GOTCHA: the harness explicit recipe raises HarnessError on a nonzero exit; TPM swallows everything (keys + log only).
# GOTCHA: never %-format Python strings containing `%s\0` or `%%` — GATE_SHIM uses str.format with doubled braces.
# GOTCHA: dash is not installed: POSIX by inspection (sh -n, shellcheck, BASHISMS). Never create tests/__init__.py.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — what this item adds (the contract T2 consumes)
MIN_SUPPORTED='3.8'        # single source of the floor; compared as the integer tuple (3, 8)
gate_fail PROBLEM          # stderr line + display-message -l mirror + exit 1 (fail) ; nothing bound or set
check_capabilities         # five read-only t calls; every failure -> gate_fail; returns only when all pass
```

```python
# tests/test_registration.py
MIN = "3.8"; VERSION, UNDETERMINED, NO_ALIAS_OPTION, NO_Q, NO_ARGS, NO_ESCAPE   # exact stderr lines (… %s …)
READ_ONLY = {"-V", "show-options", "display-message", "run-shell"}                 # the only command words the gate may issue
GATE_CALLS(socket) -> the exact five argv lists
GateCase(AdapterCase)     # shim rewritten to GATE_SHIM (answers from <answers>/<cmd>.out|.rc); answer(), run_entry(), assert_fails_closed()
GateTests(GateCase) ×4    # direct execution: refused / accepted / unparseable / each failed check
RegistrationCase.install_shim(version=None)   # server-side shim: delegate read-only calls on the owned socket (None) or answer -V with `tmux <version>`
GateLoadTests(RegistrationCase) ×2            # real 3.8a passes both recipes; told 3.4 it refuses and binds nothing
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/'
        # EXPECTED: clean (S1 landed). If bind_repeat.tmux or tests/test_registration.py is missing → STOP: S1 is not in place.
  - RUN: tail -1 bind_repeat.tmux; grep -c 'def test_' tests/test_registration.py; md5sum tests/brharness.py
        # the S2 marker line ; 10 ; acbb3dbe685c8906cfe919110b13e748
  - RUN: grep -c '^\*\*Loading\.\*\*' README.md        # 1 (insertion anchor for Task 3)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3      # OK before you start (baseline)

Task 1: MODIFY bind_repeat.tmux — replace the S2 marker line with the gate block (verbatim, below)
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # "clean" only; no findings, no directives
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: env -u TMUX ./bind_repeat.tmux; echo "rc=$?"   # still the S1 UNSET line, rc=1 (the gate is after context validation)

Task 2: MODIFY tests/test_registration.py — apply the exact code under "Implementation Patterns"
  (a) docstring: append the S2 paragraph; (b) constants + GATE_SHIM + GateCase after MALFORMED_TRIPLES;
  (c) ContextTests(GateCase): move run_entry/assert_fails_closed up; update the two assertions;
  (d) RegistrationCase.setUp → install_shim(None); (e) append GateTests, GateLoadTests before `if __name__`.
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 16 "test_… ok", "Ran 16 tests", "OK", no "skipped"
        # a failure here is a bug in the TEST or the copy — never "fix" brharness.py, the adapter or S1's unrelated tests

Task 3: MODIFY README.md — insert the paragraph below after the "**Loading.**" paragraph
  - RUN: grep -c 'not supported (need >= 3.8)' README.md     # 1 ; grep -c 'Design stage' README.md  → 1 (banner kept)

Task 4: VALIDATE — Levels 1–4 below, then the Final Validation Checklist; report the exact stderr lines in the result.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux: REPLACES the line "# P1.M3.T1.S2: version floor and capability gate go here (use t for every server call)." ----
# P1.M3.T1.S2: version floor and capability gate. Nothing is bound or set until every check has passed.
MIN_SUPPORTED='3.8'   # compared as the integer tuple (3, 8), never as a float or a string: 3.10 > 3.8

gate_fail() {
    # gate_fail PROBLEM -> the "tmux-bind-repeat: PROBLEM" line on stderr (run-shell shows it) and the same text in
    # the tmux message line (TPM discards stderr). Nothing has been bound or set. -l keeps '#' literal.
    t display-message -l "tmux-bind-repeat: $1" || :
    fail "$1"
}

check_capabilities() {
    # Context-free and read-only: a server that cannot answer is refused here, before any set-option or bind-key.
    gate_version=$(t -V) || gate_version=''   # "tmux 3.8a"; -V never contacts the server, -N -S are harmless
    gate_reported=${gate_version#tmux }        # what the user saw from tmux -V, e.g. 3.8a or next-3.9
    gate_major=$(printf '%s\n' "$gate_version" | LC_ALL=C sed -E 's/^[^0-9]*([0-9]+)\..*$/\1/')
    gate_minor=$(printf '%s\n' "$gate_version" | LC_ALL=C sed -E 's/^[^0-9]*[0-9]+\.([0-9]+).*$/\1/')
    if ! { [ "${gate_major:-x}" -ge 0 ] 2>/dev/null && [ "${gate_minor:-x}" -ge 0 ] 2>/dev/null; }; then
        gate_fail "cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required"
    fi
    min_major=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^([0-9]+)\..*$/\1/')
    min_minor=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+)$/\1/')
    if ! { [ "$gate_major" -gt "$min_major" ] || { [ "$gate_major" -eq "$min_major" ] && [ "$gate_minor" -ge "$min_minor" ]; }; }; then
        gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
    fi

    # The alias is a command-alias[] array entry whose value runs a shell job with #{q:}-escaped placeholders.
    t show-options -s command-alias >/dev/null || \
        gate_fail "tmux $gate_reported has no 'command-alias' array option; tmux >= $MIN_SUPPORTED is required"
    gate_q=$(t display-message -p '#{q:pid}') || gate_q=''   # an unknown modifier expands to nothing
    [ -n "$gate_q" ] || \
        gate_fail "tmux $gate_reported does not know the #{q:} shell escape; tmux >= $MIN_SUPPORTED is required"
    # run-shell ARGUMENT ... expands #{1} and its exit status becomes the client's; #{q:N} is the sh-escaped argument.
    t run-shell 'test "#{1}" = x' x >/dev/null || \
        gate_fail "tmux $gate_reported does not pass arguments to run-shell; tmux >= $MIN_SUPPORTED is required"
    [ "$(t run-shell -E 'printf %s "#{q:1}"' 'a b')" = 'a\ b' ] || \
        gate_fail "tmux $gate_reported does not accept run-shell -E with escaped arguments; tmux >= $MIN_SUPPORTED is required"
}

check_capabilities

# P1.M3.T2: alias ownership and slot management go here (after the gate; use t for every server call).
```

**Why this shape**: every server call is a `t` call (S1's oracle stays complete); the two sed calls avoid shellcheck
SC2046 and parse both the reported version and `MIN_SUPPORTED` with the same regex; `[ … -ge 0 ]` is a locale-free
integer test; `-K`/`switch-client -T`/`-r` are deliberately absent (they need a client; the matrix proves them).

```python
# ---- tests/test_registration.py: exact changes ----
# (a) docstring: append
P1.M3.T1.S2 adds the gate: MIN_SUPPORTED='3.8' compared as an integer tuple, then five context-free read-only
checks (command-alias array, #{q:}, run-shell arguments, #{q:N} escaping with -E). Any refusal is one stderr line
mirrored into the message line, exit 1, and happens before any set-option or bind-key. The shims are gate-aware:
direct execution answers from scripted files; the server-side shim delegates only read-only calls on the owned socket.

# (b) after MALFORMED_TRIPLES = (...)
MIN = "3.8"
VERSION = "tmux-bind-repeat: tmux %s is not supported (need >= 3.8)\n"
UNDETERMINED = "tmux-bind-repeat: cannot determine the tmux version (tmux -V printed '%s'); tmux >= 3.8 is required\n"
NO_ALIAS_OPTION = "tmux-bind-repeat: tmux 3.8a has no 'command-alias' array option; tmux >= 3.8 is required\n"
NO_Q = "tmux-bind-repeat: tmux 3.8a does not know the #{q:} shell escape; tmux >= 3.8 is required\n"
NO_ARGS = "tmux-bind-repeat: tmux 3.8a does not pass arguments to run-shell; tmux >= 3.8 is required\n"
NO_ESCAPE = "tmux-bind-repeat: tmux 3.8a does not accept run-shell -E with escaped arguments; tmux >= 3.8 is required\n"
READ_ONLY = {"-V", "show-options", "display-message", "run-shell"}   # the only command words the gate may issue
PROBE = ["display-message", "-p", "probe"]
# Logs every call, then answers command word $4 from <answers>/$4.out (printed) and $4.rc (exit status); else exit 0.
GATE_SHIM = ('#!/bin/sh\n'
             '{{ printf \'%s\\0\' "$@"; printf \'\\n\'; }} >> "{log}"\n'
             'cmd=${{4-}}\n'
             '[ ! -f "{answers}/$cmd.out" ] || printf \'%s\\n\' "$(cat "{answers}/$cmd.out")"\n'
             '[ ! -f "{answers}/$cmd.rc" ] || exit "$(cat "{answers}/$cmd.rc")"\n'
             'exit 0\n')


def gate_calls(socket):
    """The gate's exact five server calls, in order: the complete read-only sequence (no set/bind anywhere)."""
    head = ["-N", "-S", socket]
    return [head + ["-V"],
            head + ["show-options", "-s", "command-alias"],
            head + ["display-message", "-p", "#{q:pid}"],
            head + ["run-shell", 'test "#{1}" = x', "x"],
            head + ["run-shell", "-E", 'printf %s "#{q:1}"', "a b"]]


class GateCase(AdapterCase):
    """AdapterCase with the shim replaced by GATE_SHIM: a test scripts what the server answers."""

    def setUp(self):
        super().setUp()
        self.answers = self.ws.path("answers")
        os.mkdir(self.answers)
        with open(self.ws.path("shim", "tmux"), "w", encoding="utf-8") as handle:
            handle.write(GATE_SHIM.format(log=self.log, answers=self.answers))
        self.answer("-V", out="3.8a")        # a passing server by default
        self.answer("run-shell", out="a\\ b")

    def answer(self, cmd, out=None, rc=None):
        for ext, value in (("out", out), ("rc", rc)):
            if value is not None:
                with open(os.path.join(self.answers, cmd + "." + ext), "w", encoding="utf-8") as handle:
                    handle.write(str(value) + "\n")

    def reset_log(self):
        if os.path.exists(self.log):
            os.remove(self.log)

    def run_entry(self, tmux="<unset>", argv0=None):        # moved here from ContextTests, unchanged body
    def assert_fails_closed(self, proc, message):            # moved here from ContextTests, unchanged body

    def assert_calls(self, expected):
        self.assertEqual(self.tmux_argv(), expected)       # argv lists include the -N -S socket prefix

# (c) class ContextTests(GateCase): delete run_entry/assert_fails_closed from it; then
def test_a_valid_triple_is_accepted_silently_and_names_only_that_socket(self):   # body replaced
    for socket in ("abc", self.ws.path("s ocket.sock")):
        with self.subTest(socket=socket):
            self.reset_log()
            proc = self.run_entry(tmux=socket + ",603788,0")
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
            self.assert_calls(gate_calls(socket))   # the gate ran, read-only, and nothing else
# … and in test_resolution_uses_the_executable_not_cwd_and_the_socket_before_the_first_comma:
            self.assertEqual(self.tmux_argv(), gate_calls(socket) + [["-N", "-S", socket] + PROBE])   # gate, then the trap's probe

# (d) RegistrationCase: setUp becomes
    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        self.real_tmux = shutil.which("tmux", path=ws.env["PATH"])   # before the shim dir is prepended below
        shim_dir = ws.path("shim")
        os.mkdir(shim_dir)
        self.shim = os.path.join(shim_dir, "tmux")
        self.log = ws.path("tmux.argv")
        self.install_shim(None)
        env = ws.env
        env["PATH"] = shim_dir + os.pathsep + env["PATH"]
        self.srv = brharness.Server(ws.socket_path, env=env, root=ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()

    def install_shim(self, version=None):
        """Server-side shim. version=None: delegate ONLY the gate's read-only commands issued with -N -S <owned socket>
        to the real tmux (so a real server answers the gate); a version string: answer -V with `tmux <version>`, nothing
        else. Everything is logged; nothing else ever reaches a binary."""
        prefix = ['#!/bin/sh\n', '{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "' + self.log + '"\n']
        if version is None:
            owned = '"-N -S ' + self.ws.socket_path + ' %s"'
            pattern = "|".join(owned % word for word in ("show-options", "display-message", "run-shell"))
            lines = prefix + ['case "$1 $2 $3 $4" in "-N -S ' + self.ws.socket_path + ' -V"|' + pattern
                              + ') exec ' + self.real_tmux + ' "$@" ;; esac\n', 'exit 0\n']
        else:
            lines = prefix + ['case " $* " in *" -V "*) printf \'tmux %s\\n\' ' + shlex.quote(version) + ' ;; esac\n', 'exit 0\n']
        with open(self.shim, "w", encoding="utf-8") as handle:
            handle.write("".join(lines))
        os.chmod(self.shim, 0o755)

# (e) new suites, appended before `if __name__ == "__main__":`  (add `import shlex` to the imports)
class GateTests(GateCase):
    """Direct execution with scripted answers: no server, no socket, nothing to reach."""

    def mirror(self, text):
        return ["display-message", "-l", text.rstrip("\n")]

    def test_older_tmux_is_refused_before_any_binding(self):
        for reported in ("3.4", "3.7c"):
            with self.subTest(reported=reported):
                self.reset_log()
                self.answer("-V", out=reported)
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, (VERSION % reported).encode("utf-8"))
                self.assert_calls([["-N", "-S", "abc", "-V"]] + [["-N", "-S", "abc"] + self.mirror(VERSION % reported)])

    def test_the_floor_and_newer_pass_by_integer_tuple(self):
        for reported in ("3.8", "3.8a", "3.9", "3.10", "4.0", "next-3.9"):   # 3.10 > 3.8 only as a tuple
            with self.subTest(reported=reported):
                self.reset_log()
                self.answer("-V", out=reported)
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                self.assert_calls(gate_calls("abc"))

    def test_unparseable_version_output_fails_closed(self):
        for out, rc, printed in (("garbage", None, "tmux garbage"), ("", None, "nothing"), (None, 127, "nothing")):
            with self.subTest(out=out, rc=rc):
                self.reset_log()
                self.answer("-V", out=out, rc=rc)
                proc = self.run_entry(tmux="abc,1,0")
                message = UNDETERMINED % printed
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, message.encode("utf-8"))
                self.assert_calls([["-N", "-S", "abc", "-V"], ["-N", "-S", "abc"] + self.mirror(message)])

    def test_each_failed_check_aborts_with_its_message_and_no_binding(self):
        head = ["-N", "-S", "abc"]
        cases = ((("show-options", "rc", 1), NO_ALIAS_OPTION, 1),
                 (("display-message", "out", ""), NO_Q, 2),
                 (("run-shell", "rc", 1), NO_ARGS, 3),
                 (("run-shell", "out", ""), NO_ESCAPE, 4))
        for (cmd, kind, value), message, passed in cases:
            with self.subTest(cmd=cmd, kind=kind):
                self.reset_log()
                self.answer(cmd, **{kind: value})
                proc = self.run_entry(tmux="abc,1,0")
                self.assertEqual((proc.returncode, proc.stdout), (1, b""))
                self.assertEqual(proc.stderr, message.encode("utf-8"))
                self.assert_calls(gate_calls("abc")[:passed] + [head + self.mirror(message)])   # no later check, nothing mutating
                if kind == "out":
                    os.remove(os.path.join(self.answers, cmd + ".out"))   # the default answers back for the next subTest
                else:
                    os.remove(os.path.join(self.answers, cmd + ".rc"))
                if cmd == "run-shell" and kind == "out":
                    self.answer("run-shell", out="a\\ b")


class GateLoadTests(RegistrationCase):
    def assert_gate_only(self, calls):
        self.assertEqual([argv[3] for argv in calls], ["-V", "show-options", "display-message", "run-shell", "run-shell"])
        for argv in calls:
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)   # never a default server
            self.assertIn(argv[3], READ_ONLY, argv)

    def test_the_real_server_at_the_floor_passes_the_gate_through_both_recipes(self):
        before = self.keys()
        for recipe in ("tpm", "explicit"):
            with self.subTest(recipe=recipe):
                n = len(self.calls())
                result = self.srv.load_entrypoint(recipe, self.checkout)
                self.assertEqual((result["stdout"], result["stderr"]), ("", ""))
                self.assertEqual(self.keys(), before)
                self.assert_gate_only(self.calls()[n:])

    def test_an_older_tmux_answer_refuses_on_a_real_server_and_binds_nothing(self):
        before = self.keys()
        self.install_shim("3.4")
        n = len(self.calls())
        entry = os.path.join(self.checkout, brharness.ENTRY_POINT)
        with self.assertRaises(brharness.HarnessError):     # explicit recipe: the job's exit 1 propagates
            self.srv.load_entrypoint("explicit", self.checkout)
        self.srv.load_entrypoint("tpm", self.checkout)       # the mimic swallows it: still no harm
        self.assertEqual(self.keys(), before)
        self.assertEqual([argv[3:] for argv in self.calls()[n:]],
                         [["-V"], ["display-message", "-l", "tmux-bind-repeat: tmux 3.4 is not supported (need >= 3.8)"]])
        for argv in self.calls()[n:]:
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)
```

```markdown
---- README.md: insert this paragraph (Mode A) after the paragraph that begins "**Loading.** `bind_repeat.tmux` is a `/bin/sh` program" ----

**Supported tmux.** tmux 3.8 or newer on Unix with `/bin/sh` — the first release whose `send-keys -K` dispatch the two-binding expansion relies on. The entry point refuses anything older before touching a binding, on stderr and in the message line: `tmux-bind-repeat: tmux 3.4 is not supported (need >= 3.8)`. It then asks the server — without a client, a key or any change — for what the alias needs: `command-alias` as an array option, the `#{q:}` shell escape and `run-shell` arguments with `-E`. Which versions passed the release matrix is listed in the matrix table, completed at release; the test suite itself develops against tmux 3.8a.
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # gate block replaces the S2 marker; the T2 marker follows the `check_capabilities` call
  - contract: "MIN_SUPPORTED='3.8'; check_capabilities (five read-only t calls, gate_fail on any miss); gate_fail PROBLEM -> display-message -l mirror + fail (stderr line, exit 1)"
  - contract: "P1.M3.T2 inserts its code at '# P1.M3.T2: alias ownership and slot management go here' — AFTER the gate; nothing before it may set or bind"
TESTS (consumed by P1.M4.T2.S1/S3, P1.M5.T2.S1):
  - importable: "GateCase (scripted answers), gate_calls(socket), READ_ONLY, VERSION/UNDETERMINED/… exact lines, RegistrationCase.install_shim(version=None|str)"
  - note: "Server-side invariants stay permanent: keys unchanged, silence on success, every call -N -S <owned socket>, only READ_ONLY command words before T2 lands (T2 adds set/bind — extend READ_ONLY then, not the assertion style)"
DOCS:
  - README.md: "'Supported tmux' paragraph; P1.M5.T2.S1 fills the matrix, P1.M5.T3.S1 folds it into the release install section"
NO CHANGE: scripts/bind-repeat.sh, tests/brharness.py, tests/test_adapter.py (only imported), PRD.md, SPEC.md
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean        # "clean" only; no findings, no directives
grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
ls -l bind_repeat.tmux | cut -c1-10                                            # -rwxr-xr-x
ruff check tests/test_registration.py                                          # All checks passed!
grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'             # only TMUX_BIN=tmux and t(): the gate uses t exclusively
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# Expected: 16 "test_… ok", "Ran 16 tests", "OK", no "skipped". Run it three times (server-side tests have generous timeouts; no flake expected).
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3
# Expected: OK, zero skips; sibling counts unchanged + registration 16.
```

### Level 3: Integration Testing (System Validation)

```bash
# The GateLoadTests ARE the integration run (real 3.8a, both recipes, spaced checkout). Manual echo, direct execution only:
env -u TMUX ./bind_repeat.tmux; echo "rc=$?"                                     # the S1 UNSET line, rc=1 (gate never reached)
# NEVER run it with your own environment's TMUX: it names the live server. Direct runs with a valid triple need the
# scripted shim on PATH — that is exactly what GateTests do; the real-server proof is GateLoadTests.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail the named tests)

```bash
S=$(mktemp -d) && git ls-files -z | xargs -0 -I{} cp --parents {} "$S"/ 2>/dev/null; cp bind_repeat.tmux tests/test_registration.py "$S"/ 2>/dev/null; cp bind_repeat.tmux "$S"/; cp tests/test_registration.py "$S"/tests/
# (a) floor raised:              sed -i "s/^MIN_SUPPORTED='3.8'/MIN_SUPPORTED='3.9'/" "$S"/bind_repeat.tmux  -> floor/real-server tests
# (b) float compare:             replace the second `if ! { … }; then … fi` with
#                                 if ! awk -v a="$gate_major.$gate_minor" -v b="$MIN_SUPPORTED" 'BEGIN { exit !(a + 0 >= b + 0) }'; then
#                                     gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"; fi
#                                 -> test_the_floor_and_newer_pass_by_integer_tuple (3.10 refused)
# (c) -E dropped:                sed -i 's/run-shell -E /run-shell /' "$S"/bind_repeat.tmux   -> GateTests exact calls + real-server test
# (d) mirror dropped:            sed -i '/display-message -l/d' "$S"/bind_repeat.tmux   -> every refusal test (calls)
# (e) mutating call in the gate: sed -i 's/^    t show-options -s command-alias/    t set -g probe 1; t show-options -s command-alias/' "$S"/bind_repeat.tmux  -> READ_ONLY / exact calls
# (f) #{q:pid} -> #{pid}:        sed -i "s/'#{q:pid}'/'#{pid}'/" "$S"/bind_repeat.tmux   -> exact-calls assertions (argv pinned)
# Expected: every mutation fails at least its named test; the unmodified tree passes all 16.
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean, bashism grep 0, mode 0755, still the only root-level `*.tmux`, `#!/bin/sh` first line
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 16 tests … OK` ×3, zero skips
- [ ] Full suite OK, zero skips; `ruff check tests/test_registration.py` clean; `md5sum tests/brharness.py` unchanged
- [ ] `git status --porcelain | grep -v '^.. plan/'` shows exactly ` M bind_repeat.tmux`, ` M tests/test_registration.py`, ` M README.md`

### Feature Validation

- [ ] All "What" table rows hold (versions, unparseable output, four failed checks, all-pass sequence)
- [ ] Real 3.8a: both recipes silent, keys unchanged, five read-only calls on the owned socket; told 3.4: refused, harmless
- [ ] README "Supported tmux" paragraph present; "Design stage" banner kept; S1 "Loading" paragraph intact

### Code Quality Validation

- [ ] No edit to brharness.py, the adapter or sibling tests; S1's helpers reused, not copied
- [ ] No `local`/`[[`/`eval`/`set -e`; every server call through `t`; no probe touches a key or a client
- [ ] The T2 marker is the last line of the script

### Documentation & Deployment

- [ ] Report the exact stderr lines (VERSION, UNDETERMINED, NO_*) and the READ_ONLY note for P1.M3.T2 in the result
- [ ] No PRD/SPEC change needed; G4's "`#{q:x}` yields quoted output" wording is corrected here (report, do not edit architecture notes)

---

## Anti-Patterns to Avoid

- ❌ Don't sort versions as floats or strings (`3.10`, `next-3.9`); don't `bc`/`sort -V`
- ❌ Don't probe `-K`, `switch-client -T`, `bind-key -r` or `initial-repeat-time` with a live client or key
- ❌ Don't call `tmux` anywhere but `t()`; don't drop `-N`/`-S`; don't run the entry with your own `TMUX`
- ❌ Don't `set-option`/`bind-key` before the gate, or inside it "to test something"
- ❌ Don't print diagnostics to stdout or skip the `display-message -l` mirror (TPM discards stderr)
- ❌ Don't edit brharness.py, the adapter or sibling tests to make this pass; don't weaken S1's "never a default server" oracle
