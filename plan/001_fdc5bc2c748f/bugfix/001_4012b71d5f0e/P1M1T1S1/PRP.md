---
name: "PRP bugfix P1.M1.T1.S1 — refuse tmux's '#(' process substitution in the plugin path (BUG-001)"
description: |
  Widens the existing plugin-path gate in bind_repeat.tmux by one pattern (`#(`), test-first: a scripted refusal case
  in WriteTests, one real-server ProductCase regression proving no command runs, and the README troubleshooting row.
---

## Goal

**Feature Goal**: A checkout whose physical path contains `#(` is refused by `bind_repeat.tmux` exactly like `#{` — before any write (no alias, no readiness, no table) — because tmux format-expands the alias's `run-shell` argument at *invocation* time and `#(cmd)` is process substitution (verified: PRD h3.0). Plain hashes keep installing byte for byte.

**Deliverable**: `bind_repeat.tmux` (gate at ~173-175 + comment above it), `tests/test_registration.py` (one tuple entry, one new `ProductCase` class, one README assertion), `README.md` (one troubleshooting cell). Nothing else changes in the load flow.

**Success Definition**: Orchestrator gates green — `sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh`, `shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh`, `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` (tmux 3.8a on PATH; shellcheck 0.12 required). New tests fail before the gate change and pass after it; `tag #1;x` / `back\slash` / `pay$.load` tests still pass.

## User Persona

**Target User**: Plugin users whose clone lives under an odd path (e.g. `/x#(…)y/`), and the maintainers proving BR8/BR9 (no unexpected execution at load).

**Pain Points Addressed**: Today such a checkout registers (rc 0, `@bind-repeat-ready=1`) and every `bind-repeat` declaration executes the embedded command, then fails to find the helper.

## Why

- PRD h3.0 (BUG-001): same hazard class the gate already guards (`$NAME`, `${NAME}`, `#{`); one more case pattern closes it.
- SPEC registration step 4/5 intent ("safely encode the absolute helper path through the alias parser", refuse what tmux would expand). SPEC/PRD are human-owned — do not edit (gap recorded in `architecture/spec_gaps.md` item 2).

## What

1. **Tests first (red)**:
   - `WriteTests.test_a_dollar_tmux_would_expand_is_refused_before_any_write_and_other_dollars_stay_literal` (~755): add `"pay#(x)"` to the names tuple. The loop already asserts rc 1, `"plugin path '<realpath>'"` on stderr, `calls == gate_calls + scan_calls + [display-message -l <stderr line>]`, listing unchanged.
   - New `class PathSubstitutionTests(ProductCase)` near the other `ProductCase` suites: checkout under `px#(touch <ws>/MARKER)y`, loaded through `'explicit'` and `'tpm'` with a one-declaration file; assert refusal, no readiness, no alias, no table, and **MARKER never exists** (the no-execution proof).
   - `TroubleshootingTests` (~1372): add `self.assertIn("(or a line break, or `$NAME`, `${NAME}`, `#{` or `#(`)", table)`.
2. **Gate (green)** in `bind_repeat.tmux` ~173-175: add `-e '#('` to the `grep`; new message text names the realpath and all four patterns; comment (~159-163) states the invocation-time `#()` hazard. Keep `LC_ALL=C`.
3. **README row** (line 149): replace `` `${NAME}` or `#{`) `` with `` `${NAME}`, `#{` or `#(`) ``; fix column unchanged.

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -k WriteTests -k PathSubstitutionTests -k TroubleshootingTests -v` → OK, 0 skipped
- [ ] Before the gate edit, the two new/extended tests fail (`pay#(x)` registers rc 0; MARKER exists); after it they pass
- [ ] Refusal call sequence identical to the other path refusals: `gate_calls + scan_calls + display-message -l` mirror; alias listing byte-identical before/after
- [ ] `sh -n bind_repeat.tmux` and `shellcheck -x bind_repeat.tmux` clean
- [ ] Full suite green; `git status --porcelain` shows only `bind_repeat.tmux`, `tests/test_registration.py`, `README.md`

## All Needed Context

### Context Completeness Check

A reader who knows nothing about this repo needs: the exact current gate code, the two test scaffolds (`WriteTests`/`ScanCase` with the PATH shim; `ProductCase` on a real disposable server), the harness's `checkout()`/`load_entrypoint()` semantics, the README row, and the tmux facts below. All are given verbatim here.

### Documentation & References

```yaml
- url: https://man7.org/linux/man-pages/man1/tmux.1.html#FORMATS
  why: "#(command) is tmux's process-substitution FORMAT: the command runs and its output replaces the expression whenever the string is format-expanded"
  critical: the alias value is expanded when the alias is INVOKED (the run-shell argument), not only at parse time — so registration succeeds and the command runs at the first declaration
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/grep.html
  why: BRE: "(" is literal; -e PATTERN may be repeated (OR); LC_ALL=C keeps bracket ranges ASCII
  critical: "-e '#('" matches exactly the two characters; do NOT use '#[({]' (equivalent but less readable) and never a bare '#' (tag #1;x must install)

- file: bind_repeat.tmux
  why: lines 49-54 (gate_fail), 159-175 (path gate + comment), 178 (ALIAS_VALUE)
  pattern: "case $HELPER in *\"'\"*) gate_fail … ;; esac ; if LC_ALL=C printf '%s\\n' \"$HELPER\" | LC_ALL=C grep -q -e '[$][A-Za-z_0-9{]' -e '#{'; then gate_fail \"plugin path '$PLUGIN_DIR' contains '\\$NAME', '\\${NAME}' or '#{'; tmux would expand it in the command alias; move the checkout\"; fi"
  gotcha: gate_fail prints to stderr AND mirrors with `display-message -l` (-l keeps '#' literal); PLUGIN_DIR is physical (`pwd -P`) → tests compare with os.path.realpath
- file: tests/test_registration.py
  why: helpers gate_calls(74) array_indices(93) scan_calls(98) alias_value(138); WriteTests(670) with load()/run_alias(); names tuple ~755; ProductCase(1193) with by_hand(), load_entrypoint via brharness, message_line(), fresh_client(); TroubleshootingTests(1368)
  pattern: the dollar test loop is the template for the new tuple entry — do not restructure it
  gotcha: `brharness.load_entrypoint('explicit', …)` RAISES HarnessError on a non-zero exit (job stderr is not captured there) → assert the stderr text via `by_hand()` with `self.checkout` switched to the odd checkout
- file: tests/brharness.py
  why: checkout(name) (177): dst = os.path.join(root, name) + shutil.copytree → intermediate dirs are created, so a name containing '/' works; refuses an existing dst. load_entrypoint (550): 'tpm' = mimic, output discarded, exit swallowed; 'explicit' = synchronous run-shell
- file: README.md
  why: line 149 troubleshooting row — exact current text: "| `tmux-bind-repeat: plugin path '…' contains a single quote` (or a line break, or `$NAME`, `${NAME}` or `#{`) | The clone lives at a path tmux would break or expand inside the command alias. | Move the checkout to a path without that character and load again. |"
- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/bug_analysis.md
  why: §BUG-001 contract (same as this PRP); §BUG-002/003 are sibling items — do not touch version parsing or removal docs
- file: plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/P1M1T1S1/research/bug001-path-gate-findings.md
  why: verified anchors and tooling (shellcheck 0.12.0 present; validate.sh absent from the repo)
```

### Current Codebase tree (relevant)

```bash
bind_repeat.tmux            # gate_fail 49-54; path gate 159-175; ALIAS_VALUE 178
README.md                   # troubleshooting table; path row at 149
tests/brharness.py          # Workspace.checkout, Server, load_entrypoint, PtyClient
tests/test_registration.py  # 2088 lines: WriteTests 670, ProductCase 1193, TroubleshootingTests 1368
```

### Desired Codebase tree

```bash
bind_repeat.tmux            # MODIFIED: comment 159-163, grep -e '#(' at 173, message at 174
README.md                   # MODIFIED: one cell on line 149
tests/test_registration.py  # MODIFIED: +1 tuple entry (~755), +PathSubstitutionTests (after FileFailureTests, before TroubleshootingTests), +1 assertion (~1372)
```

### Known Gotchas of our codebase & Library Quirks

```bash
# CRITICAL: never refuse a bare '#': 'tag #1;x' installs byte for byte and runs (WriteTests ~748); 'pay$.load' stays literal (~771).
# CRITICAL: the marker path contains '/', so the odd checkout NAME contains '/': checkout() copytree creates the nested dirs → physical path '<ws>/px#(touch <ws>/MARKER)y'. The embedded command tmux would run is 'touch <ws>/MARKER'.
# GOTCHA: 'pay#(x)' (scripted case) needs no slash; keep it in the existing tuple so the call-sequence oracle covers it.
# GOTCHA: TPM mimic discards stdout/stderr and swallows the exit → for 'tpm' assert effects only (message line via PTY, options); for 'explicit' the refusal is on stderr via by_hand().
# GOTCHA: message_line() consumes bytes in STREAM order and the message line repaints for ~750 ms → fresh_client() before each recipe's read.
# GOTCHA: load_entrypoint(..., declarations=file) is what makes the alias INVOKE (pre-fix: that is when touch runs). Always pass a declarations file in the regression.
# GOTCHA: display-message -l keeps '#' literal; grep BRE '(' is literal; keep LC_ALL=C on both printf and grep.
# GOTCHA: the declared shell-syntax/shellcheck gates name validate.sh, which does not exist in the repo at research time — do not create it; report it.
```

## Implementation Blueprint

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: MODIFY tests/test_registration.py — extend the scripted refusal (red)
  - EDIT ~755: for name in ("pay$name", "pay${name}", "pay#{x}", "pay#(x)", "it's"):
  - NOTHING else in the loop changes (rc 1, realpath in stderr, gate_calls+scan_calls+mirror, listing unchanged)
  - RUN: python3 -B -m unittest discover -s tests -p 'test_registration.py' -k test_a_dollar -v → the pay#(x) subTest FAILS (rc 0 observed). Record it.

Task 2: ADD tests/test_registration.py — real-server regression (red)
  - PLACEMENT: new class PathSubstitutionTests(ProductCase) between FileFailureTests and TroubleshootingTests
  - IMPLEMENT: see pattern below (both recipes, no-execution proof)

Task 3: MODIFY tests/test_registration.py — TroubleshootingTests (+1 assertion, red)
  - ADD: self.assertIn("(or a line break, or `$NAME`, `${NAME}`, `#{` or `#(`)", table)

Task 4: MODIFY bind_repeat.tmux (green)
  - EDIT 173: -e '#{' → -e '#{' -e '#('   (same LC_ALL=C pipeline)
  - EDIT 174: gate_fail "plugin path '$PLUGIN_DIR' contains '\$NAME', '\${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout"
  - EDIT 159-163 comment: add that tmux ALSO format-expands the run-shell argument when the alias is INVOKED, where '#(cmd)' is process substitution — the command runs at every declaration; refuse it like '#{'.
  - RUN: sh -n bind_repeat.tmux && shellcheck -x bind_repeat.tmux; then the Task 1-3 tests → green

Task 5: MODIFY README.md line 149 (green)
  - REPLACE "`${NAME}` or `#{`)" WITH "`${NAME}`, `#{` or `#(`)"   (fix column unchanged)
  - RUN: TroubleshootingTests → green

Task 6: FULL SUITE + hygiene
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' -v → OK (no skips); git status --porcelain → the three files only
  - DO NOT: touch CHANGELOG.md (P1.M1.T4.S1), README suite count (P1.M1.T4.S2), SPEC.md, PRD.md, scripts/bind-repeat.sh
```

### Implementation Patterns & Key Details

```sh
# bind_repeat.tmux — the gate after the change (POSIX sh; comment abridged)
# … tmux expands $NAME, ${NAME} and #{…} in the value when the alias is parsed, AND format-expands the run-shell
# argument when the alias is invoked: there '#(cmd)' is process substitution — the command would run at every
# declaration. Refused here, before anything is written.
if LC_ALL=C printf '%s\n' "$HELPER" | LC_ALL=C grep -q -e '[$][A-Za-z_0-9{]' -e '#{' -e '#(' ; then
    gate_fail "plugin path '$PLUGIN_DIR' contains '\$NAME', '\${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout"
fi
```

```python
class PathSubstitutionTests(ProductCase):
    """BUG-001: '#(cmd)' in the checkout path is tmux process substitution at alias INVOCATION time. The gate must
    refuse the path before any write, so the embedded command never runs — proven here on the real server."""

    def test_a_checkout_under_a_hash_paren_path_is_refused_and_never_runs_the_command(self):
        marker = self.ws.path("MARKER")                       # inside the private workspace; never created
        checkout = self.ws.checkout("px#(touch %s)y" % marker)   # copytree creates the nested dirs
        real = os.path.realpath(checkout)
        decl = self.fixture("bind-repeat a alpha 'display-message ok'\n", name="substituted.conf")
        for recipe in brharness.RECIPES:                      # ('tpm', 'explicit')
            with self.subTest(recipe=recipe):
                self.fresh_client()
                if recipe == "explicit":
                    self.checkout = checkout                  # by_hand()/entry() follow it
                    proc = self.by_hand()                    # entry as a program: the full line is on stderr
                    self.assertEqual(proc.returncode, 1)
                    self.assertIn("tmux-bind-repeat: plugin path '%s' contains" % real, proc.stderr)
                    self.assertIn("'#('", proc.stderr)
                    with self.assertRaises(brharness.HarnessError):
                        self.srv.load_entrypoint(recipe, checkout, declarations=decl)   # run-shell: non-zero exit
                else:
                    out = self.srv.load_entrypoint(recipe, checkout, declarations=decl) # TPM mimic: output discarded
                    self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
                line = self.message_line("plugin path '%s'" % real)
                self.assertIn("'#('", line)                   # the message-line mirror (TPM users see this)
                self.assertEqual(self.ready(), "")            # @bind-repeat-ready unset
                self.assertEqual(self.slot(), "")             # no ownership record
                self.assertNotIn("bind-repeat=", self.srv.run("show-options", "-s", "command-alias").stdout)
                self.assertEqual(self.table("alpha"), "")     # the declaration never bound anything
                self.assertFalse(os.path.exists(marker), "tmux ran '#(touch …)'")   # the no-execution proof
```

### Integration Points

```yaml
GATE:      bind_repeat.tmux ~173-175 — one more -e pattern, same grep pipeline, same gate_fail path
MIRROR:    display-message -l carries the same text to the message line (TPM path) — unchanged mechanism
DOCS:      README.md troubleshooting row (line 149) only; CHANGELOG/suite count belong to P1.M1.T4.S1/S2
ORCHESTRATOR GATES (declared; run by the orchestrator after the implementing agent exits — never promise they are skipped):
  shell-syntax (subtask): sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && sh -n validate.sh
  shellcheck (subtask):    shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh
  test-suite (final):      python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

## Validation Loop

### Level 1: Syntax & Style (fast, foreground)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh                 # validate.sh does not exist — report, don't create
shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh                   # Expected: no output
python3 -B -c "import ast; ast.parse(open('tests/test_registration.py').read(), 'tests/test_registration.py')"
```

### Level 2: Focused tests (red → green, foreground)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k test_a_dollar -v            # Task 1: red until Task 4
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k PathSubstitutionTests -v    # Task 2: red until Task 4 (MARKER exists / rc 0)
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k TroubleshootingTests -v     # Task 3: red until Task 5
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k WriteTests -k FileFailureTests -v   # no regression in the neighbours
# Expected after Tasks 4-5: all OK, 0 skipped
```

### Level 3: Full suite (the orchestrator's final gate)

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tail -n 4     # Expected: "OK", no "skipped"; tmux 3.8a on PATH
git status --porcelain                                                          # Expected: M bind_repeat.tmux, M README.md, M tests/test_registration.py
git diff --stat                                                                 # Expect a handful of lines per file; scripts/ and CHANGELOG.md untouched
```

### Level 4: Behavioural spot-check (optional, disposable server only)

```bash
# Only if re-verification is asked (PRD h3.0 is a verified fact; do NOT use a live checkout):
# before/after the fix, the PathSubstitutionTests run IS the proof; additionally assert the marker stays absent:
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k never_runs_the_command -v
```

## Final Validation Checklist

### Technical Validation
- [ ] `sh -n bind_repeat.tmux`, `shellcheck -x bind_repeat.tmux` clean
- [ ] Focused suites (Level 2) green; full suite (Level 3) `OK` with no skips
- [ ] `validate.sh` absence reported (not created)

### Feature Validation
- [ ] `pay#(x)` refused: rc 1, realpath in stderr, `calls == gate_calls + scan_calls + mirror`, listing unchanged
- [ ] Real server, both recipes: refusal on stderr / message line; `@bind-repeat-ready` unset; no `bind-repeat=` alias; no `alpha` table; MARKER absent
- [ ] `tag #1;x`, `back\slash` still install byte for byte; `pay$.load` still literal; `$NAME`/`${NAME}`/`#{`/`'` refusals unchanged

### Code Quality Validation
- [ ] Only one `-e` added; `LC_ALL=C` kept; comment states the invocation-time hazard
- [ ] New test class placed with the other `ProductCase` suites; no harness changes; no new mocks
- [ ] No changes to `scripts/bind-repeat.sh`, CHANGELOG.md, SPEC.md, PRD.md

### Documentation & Deployment
- [ ] README row 149 names `#(`; TroubleshootingTests pins the new text
- [ ] Gate message text exactly: `contains '$NAME', '${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout`

---

## Anti-Patterns to Avoid

- ❌ Refusing any `#` (breaks `tag #1;x`) or `#` followed by anything but `(` / `{`
- ❌ Changing the refusal path (e.g. a new helper function) — the call-sequence oracle pins `gate_calls + scan_calls + mirror`
- ❌ Asserting TPM output/exit status (the mimic discards both) or `check=True` on `list-keys -T alpha`
- ❌ Using a marker path outside the private workspace or `/tmp/PWN`-style fixed paths
- ❌ Dropping `LC_ALL=C`, or using `#[({]` when the PRD asks for a third `-e`
- ❌ Editing SPEC.md/PRD.md, CHANGELOG.md, README suite counts, or the version/removal code (BUG-002/003 are sibling items)

**Confidence Score**: 9/10 — all anchors read; exact current code and test scaffolds quoted; the only unknown is whether `validate.sh` will exist by implementation time (reported, not created).
