---
name: "P1.M4.T2.S2 — Invalid and adversarial input including foreign alias and sentinel guard"
description: |
  Appends the BR8 evidence to tests/test_registration.py as one suite, InvalidInputTests(ProductCase), on the REAL
  product: every refused declaration in the SPEC matrix (empty key/table, reserved tables, Any, empty/blank/missing
  COMMAND, nonempty 4th argument, injection text in KEY/TABLE/COMMAND) is LOCAL — nothing bound for the key, the
  valid line beside it installed, keys/options/hooks byte-identical, no sentinel, and the client's message line names
  the file and the key/table with a remedy; the documented parser limits (explicit empty 4th, invisible 5th, trailing
  separator, leading '-', literal ';' key) bind exactly as measured; a pre-existing foreign bind-repeat alias is a
  trap that is preserved byte for byte while the file is skipped; the explicit recipe reports the failed file and
  keeps the alias usable. Test infrastructure only — no product change.
---

## Goal

**Feature Goal**: Turn BR8 ("Bad input is local to the offending declaration. Give the offending key/table or file and a
remedy. Do not run malformed command text or silently hijack another alias." — "Negative fixtures including invalid keys
and a pre-existing `bind-repeat`") and the SPEC row "Invalid and adversarial arguments … A sentinel file must not be
created at registration" into executable evidence on the real tmux 3.8a server through the real `bind-repeat` alias.

**Deliverable**: `tests/test_registration.py` — one class `InvalidInputTests(ProductCase)` with module-level constants,
three small helpers and six tests, appended as the last block before `if __name__ == "__main__":` (after `ColdStartTests`
when P1.M4.T2.S1 has landed, otherwise as the last class). Plus this item's `research/` (already written).

**Success Definition**: `PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_registration.InvalidInputTests -v` (from
`tests/`) reports 6 tests OK, zero skips, three runs in a row; the whole module stays OK; each mutation in Level 4
fails a named test; `ruff check tests/test_registration.py` clean; `git status` shows only `tests/test_registration.py`.

## User Persona

**Target User**: the release reviewer signing off BR8, and the tmux user whose declarations file has one typo or whose
configuration already has its own `bind-repeat` alias.

**Use Case**: A file with a bad line next to a good one is loaded at startup (TPM) or by `run-shell`; the user reads the
message line, sees which file and key/table failed, fixes the line, reloads.

**User Journey**: load → the good groups work → one `tmux-bind-repeat: failed to source PATH: tmux-bind-repeat: <PROBLEM>;
expected …; <REMEDY>` line in the message line (TPM) / rc 1 + the same line (explicit) → nothing else moved, nothing was
executed → the user fixes the line → reload is silent.

**Pain Points Addressed**: plugins that run the command text while registering (`$(…)` executed), bind half a group
(member without dispatcher or vice versa), refuse the whole file for one bad line, or overwrite/steal a user's own
`bind-repeat` alias.

## Why

- BR8 is a release-blocking row whose evidence column names exactly these negative fixtures; S2 is the BR8 slice of
  P1.M4.T2 (S1: cold start; S3: ownership/error paths, two servers, concurrency, trace).
- Shim tests (P1.M2) prove the adapter's argv discipline against a fake tmux; only the real server proves the message
  the user reads, tmux's own refusals (`unknown key`, `unknown command`) and that nothing executes at registration.
- The foreign-alias case is the PRD's own example of "silently hijack another alias": the trap alias must never run.

## What

- Refused matrix (bad line FIRST, then one valid line, sourced through the real alias via the TPM-like load): for each
  case — no member and no prefix dispatcher for the bad key (the default prefix binding for that key, if any, is
  byte-identical to before), the valid pair installed, `list-keys` / `show-options -g` / `show-hooks -g` /
  `show-options -s` byte-identical to the baseline, no sentinel, `tpm_load` → `("","")`, and the message line reads
  `tmux-bind-repeat: failed to source <PATH>: tmux-bind-repeat: <PROBLEM fragment>`.
- Sentinel guard: `$(touch S)` in COMMAND (tmux refuses it), `run-shell "touch S"` in COMMAND (accepted, bound
  literally, never run), `x;touch S` as TABLE, `$(touch S)` and `#{pid}` as KEY — S never exists after the load.
- Documented limits: explicit empty 4th argument and empty-4th-plus-5th install exactly the 3-field pair (keymap
  byte-identical); a trailing `;` in COMMAND is accepted and stored without it; a leading `-` key and a literal `;` key
  are accepted and listed as measured. All silent.
- Foreign alias: a pre-existing `command-alias[N] "bind-repeat=…"` is preserved byte for byte, no ownership record or
  readiness is written, the file is never sourced (a `touch` trap in the alias never fires), keys/options/hooks
  byte-identical, message names `command-alias[N]` and the remedy.
- Explicit recipe with a bad file: rc 1, stdout `''<entry>'' returned 1`, the message line painted, alias/record/
  readiness intact (G1), `@_bind_repeat_sourcing` unset.

### Success Criteria

- [ ] `test_each_refused_declaration_is_local_names_the_file_and_key_and_leaves_the_rest` passes for every matrix row
      (subTest): exact message fragment, nothing for the bad key, valid pair installed, four-way byte identity.
- [ ] `test_injection_text_is_never_run_at_registration` passes: no sentinel for any of the five lines; the accepted
      `run-shell "touch S"` is bound and not executed; the four refused lines name key/table.
- [ ] `test_an_empty_fourth_argument_installs_the_three_field_pair` and
      `test_trailing_separator_dash_and_semicolon_keys_bind_the_documented_way` pass with the exact `list-keys` text.
- [ ] `test_a_foreign_bind_repeat_alias_is_preserved_and_the_file_is_skipped` passes: trap absent, alias and an
      unrelated alias preserved, record/readiness empty, state byte-identical, message names the slot.
- [ ] `test_the_explicit_recipe_reports_the_failed_file_and_keeps_the_alias_usable` passes.
- [ ] No product, harness or other test file changes; no new dependency; no `tests/__init__.py`.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes:
the `ProductCase` helpers (every method and its exact behaviour), the message-line reading protocol, every measured
`list-keys` text and message fragment, the `list-keys` quirks, the insertion point and the complete test code are
below. Nothing from `test_input.py` (P1.M4.T1) is needed. P1.M4.T2.S1's `ColdStartTests` is NOT a dependency: this
suite defines its own helpers and only reuses `ProductCase` and existing module constants, so it lands whether or
not S1 is merged yet.

### Documentation & References

```yaml
- file: tests/test_registration.py
  why: the module to append to. ProductCase 1192–1296 (setUp: real server 'sleep 60', default spaced checkout
       self.checkout, PTY client at 160 cols; helpers entry(), value() = ALIAS_VALUE for this checkout, read(name,
       flag='-sv') -> '' when unset, ready(), slot(), alias(), table(name) -> list-keys text or '' (check=False),
       members(name) -> sorted keys bound with -r, fixture(text, name='repeat-keys.conf') -> path (same name
       overwrites), tpm_load(file) -> ('','') ALWAYS (TPM contract), explicit_load() -> CompletedProcess of
       run-shell '<entry>' (never check=True), message_line(*patterns) -> bytes up to each pattern in STREAM order,
       assert_silent() (no 'tmux-bind-repeat:' within 1 s), fresh_client() (EMPTY byte buffer; attach BEFORE the load —
       display-message does not repaint for a client attached later); COLS=160). Module constants HELPER (122), READY
       (143), SOURCING (@_bind_repeat_sourcing), ROOT, SH; `if __name__ == "__main__": unittest.main()` is the last
       two lines. The module imports `from test_adapter import AdapterCase`, so run it as `-m unittest …` from tests/.
  pattern: test_a_bad_declaration_gets_no_binding_and_no_dispatcher_and_the_client_sees_the_file (1328–1345) —
    fixture → tpm_load → message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", "'Any'") → assertIn the full
    line → members/table checks → (ready, alias, read(SOURCING,'-gv')) == ('1', value, '')
  gotcha: a DIFFERENT ProductCase lives in tests/test_input.py — never import that one; never create tests/__init__.py

- file: scripts/bind-repeat.sh
  why: every PROBLEM text asserted below comes from die() here: 'empty KEY', "empty TABLE for KEY 'K'",
       "reserved TABLE 'T' for KEY 'K': built-in tmux key tables are not owned by bind-repeat",
       "unsupported KEY 'Any' for TABLE 'T': wildcard, mouse and wheel keys are not supported",
       "empty COMMAND for KEY 'K' TABLE 'T'", "blank COMMAND (length N) for KEY 'K' TABLE 'T'",
       "unexpected extra argument after COMMAND (length N) for KEY 'K' TABLE 'T'",
       "invalid TABLE 'T' for KEY 'K': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'",
       "invalid KEY (length N) for TABLE 'T': whitespace and control characters are not a key",
       "unsupported COMMAND (length 1) for KEY 'K' TABLE 'T': a lone ';' is a tmux command separator",
       "cannot bind KEY 'K' in TABLE 'T' (tmux exit 1): <tmux's own message>"
  pattern: read-only — the test asserts these strings reach the client through the real alias
  gotcha: the adapter passes COMMAND as ONE argv element; tmux itself then refuses '$(…)' ('unknown command: $(touch')
    and '#{{pid}}' as a key ('unknown key: #{{pid}}') — those refusals are tmux's, reported locally by the adapter

- file: bind_repeat.tmux
  why: load_file(): source-file runs synchronously; on failure gate_fail "failed to source $FILE: <first reported
       line>" -> display-message -l (the client's message line) + stderr. scan_alias / state 'foreign': clear_ready;
       gate_fail "command alias bind-repeat at command-alias[N] was not installed by this checkout (it does not match
       the ownership record); remove it or rename yours" — the file is never reached; nothing else written
  pattern: read-only; assert effects only

- file: plan/001_fdc5bc2c748f/P1M4T2S2/research/notes.md  (+ probe_adversarial.py/.log, probe_isolated.py/.log)
  why: every measured fact R1–R8 below (message text per case, list-keys text, list-keys quirks, foreign alias)
  pattern: the probes ARE the tests' sequence; re-run (python3 -B from the root) if anything below seems off

- docfile: SPEC.md
  why: "Registration and parse order" step 4 (line 65): "An explicit empty fourth argument is indistinguishable from
       omission … Even a nonempty fifth argument after that empty fourth is invisible … never evaluate the extra
       text"; "The two bindings" (line 78): "Preserve inner command separators; test final separators separately";
       "Test and release plan" row "Invalid and adversarial arguments" (line 126)
  section: those three lines only — PRD/SPEC substance is read-only
```

### Current Codebase tree

```bash
.
├── bind_repeat.tmux            # product entry point — read-only
├── scripts/bind-repeat.sh      # config-time adapter — read-only
├── README.md, PRD.md, SPEC.md  # read-only
└── tests/
    ├── brharness.py            # FROZEN harness — do not touch
    ├── test_registration.py    # shim suites 174–1191 | ProductCase 1192–1296 | FileFailureTests 1297–1366 |
    │                          #   TroubleshootingTests 1367–1383 | [ColdStartTests — S1, in progress] | main guard
    ├── test_input.py           # P1.M4.T1 — do not touch
    └── (no tests/__init__.py — never create one)
```

### Desired Codebase tree

```bash
tests/test_registration.py   # MODIFIED: + constants VALID_DECLARATION, OK_MEMBER, OK_DISPATCHER, REFUSED;
                              #   + helpers state(), assert_untouched(), bindings(); + class InvalidInputTests(ProductCase)
                              #   with 6 tests — appended as the LAST block before `if __name__ == "__main__":`
plan/001_fdc5bc2c748f/P1M4T2S2/research/   # notes.md + probes (done)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL (R1): the message line is 'tmux-bind-repeat: failed to source PATH: tmux-bind-repeat: <PROBLEM>; expected …'.
#   Read it as message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", fragment) and assertIn the composed
#   string. The line repaints several times within display-time (750 ms): call fresh_client() BEFORE every load whose
#   output you read (attach first; display-message does not repaint for a client attached later).
# CRITICAL (R5): list-keys pads every key to (longest key in the table + 1): a single-key table prints
#   'bind-key -r -T alpha C-1 display-message -p four\n'. A bare ';' argv is a command separator: the SPEC's
#   "list-keys -1 -T semi ';'" prints NOTHING (exit 0) and 'list-keys -T prefix ;' prints the whole prefix table.
#   '-1 -T semi "\;"' and '-T alpha -- -' also print nothing. Never look up '-' or ';' by key: assert on the whole
#   table text, or on "list-keys -T prefix '\;'" (measured to work).
# CRITICAL (R2): the baseline is taken AFTER a load of the valid line alone, so each [bad + valid] load must leave
#   snapshot("keys","options"), show-hooks -g and show-options -s byte-identical (owned reload writes nothing).
# CRITICAL (R10/S1): tpm_load(file) sets @plugin and @bind-repeat-file (global options) before the runner: seed them
#   by hand before any baseline that includes show-options -g.
# CRITICAL (R8 — do not assert): on 3.8a '$HOME' and '#{pane_id}' inside COMMAND do not survive the tmux CLI boundary
#   (expanded/gone) even for a plain bind-key — tmux's behaviour, not the plugin's. Format preservation is proven at the
#   adapter boundary by the P1.M2 shim tests only; mention it in the result, never test it here.
# GOTCHA: the one prescribed-but-unmeasured expectation is the stored text of 'run-shell "touch S"' (accepted, bound
#   literally). Confirm it once (Task 0, 10 s); if tmux refuses it instead, move that line into REFUSED with its
#   measured fragment.
# GOTCHA: ruff default rules (E4, E7, E9, F): unused names fail, long lines are fine; run python3 -B.
# GOTCHA: mutations are temporary lines INSIDE the named test, removed by the inverse edit; never git checkout/stash.
# GOTCHA: do not duplicate FileFailureTests (missing/unreadable file, recursion guard) or S3 (changed/ambiguous alias).
```

## Implementation Blueprint

### Data models and structure

Module constants and plain helpers; `snapshot()` is `bytes`, `Server.run` stdout is `str`.

```python
VALID_DECLARATION = "bind-repeat M-Right alpha 'display-message -p ok'"     # the one valid line every file carries
OK_MEMBER = "bind-key -r -T alpha M-Right display-message -p ok\n"         # single-key table: one space (R5)
OK_DISPATCHER = "bind-key  -T prefix M-Right switch-client -T alpha \\; send-keys -K \\; refresh-client\n"   # TWO spaces

REFUSED = (   # (label, bad line, bad table, bad key or None, fragment after "failed to source PATH: tmux-bind-repeat: ")
    ("empty key", "bind-repeat '' alpha 'display-message -p x'", "alpha", None, "empty KEY; expected"),
    ("empty table", "bind-repeat M-Left '' 'display-message -p x'", "", "M-Left", "empty TABLE for KEY 'M-Left'"),
    ("table root", "bind-repeat M-Left root 'display-message -p x'", "root", "M-Left",
     "reserved TABLE 'root' for KEY 'M-Left': built-in tmux key tables are not owned by bind-repeat"),
    ("table prefix", "bind-repeat M-Left prefix 'display-message -p x'", "prefix", "M-Left",
     "reserved TABLE 'prefix' for KEY 'M-Left': built-in tmux key tables are not owned by bind-repeat"),
    ("table copy-mode-vi", "bind-repeat M-Left copy-mode-vi 'display-message -p x'", "copy-mode-vi", "M-Left",
     "reserved TABLE 'copy-mode-vi' for KEY 'M-Left': built-in tmux key tables are not owned by bind-repeat"),
    ("key Any", "bind-repeat Any beta 'display-message -p x'", "beta", "Any",
     "unsupported KEY 'Any' for TABLE 'beta': wildcard, mouse and wheel keys are not supported"),
    ("missing command", "bind-repeat M-Left alpha", "alpha", "M-Left", "empty COMMAND for KEY 'M-Left' TABLE 'alpha'"),
    ("empty command", "bind-repeat M-Left alpha ''", "alpha", "M-Left", "empty COMMAND for KEY 'M-Left' TABLE 'alpha'"),
    ("blank command", "bind-repeat M-Left alpha '   '", "alpha", "M-Left",
     "blank COMMAND (length 3) for KEY 'M-Left' TABLE 'alpha'"),
    ("fourth argument", "bind-repeat M-Left alpha 'display-message -p x' extra", "alpha", "M-Left",
     "unexpected extra argument after COMMAND (length 5) for KEY 'M-Left' TABLE 'alpha'"),
    ("table with separator", "bind-repeat M-Left 'a;b' 'display-message -p x'", "", "M-Left",
     "invalid TABLE 'a;b' for KEY 'M-Left': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'"),
)
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: MEASURE once — from the repo root, start a private server via brharness as in research/probe_isolated.py and
  load "bind-repeat C-3 alpha 'run-shell \"<ws>/sentinel\"'" through tpm_load: expect silence, one line containing
  ' run-shell ' in list-keys -T alpha, no sentinel. (If tmux refuses it, use its message as a REFUSED fragment.)
Task 1: MODIFY tests/test_registration.py — append the constants and helpers (state, assert_untouched, bindings)
  - PLACEMENT: last block before `if __name__ == "__main__":` (after ColdStartTests if present); nothing above edited
  - NAMING: UPPER_CASE constants, snake_case helpers, like the rest of the module
Task 2: CREATE class InvalidInputTests(ProductCase) with the six tests (code below)
  - FOLLOW pattern: FileFailureTests (ProductCase subclass; docstring per test citing BR8 and R-facts; one observable
    per assertion; subTest per matrix row with the label)
  - DEPENDENCIES: ProductCase.fixture/tpm_load/explicit_load/table/members/read/ready/alias/value/message_line/
    assert_silent/fresh_client; brharness.PLUGIN_NAME
Task 3: VALIDATE — Levels 1–4; three consecutive green runs; whole module once
```

### Implementation Patterns & Key Details

```python
def state(server):
    """Everything unrelated that a refused or refused-again load must leave byte for byte (R2)."""
    return {"keys_options": server.snapshot("keys", "options"), "hooks": server.run("show-hooks", "-g").stdout,
            "server": server.run("show-options", "-s").stdout}


def bindings(server, table, key):
    """list-keys -T TABLE KEY ('' when unbound or the table is absent) — for ordinary key names only (R5)."""
    return server.run("list-keys", "-T", table, key, check=False).stdout


class InvalidInputTests(ProductCase):
    """P1.M4.T2.S2: BR8 on the real product — a bad declaration is local, names the file and the key/table with a
    remedy, never runs command text, and a pre-existing bind-repeat alias is never hijacked (research R1–R7)."""

    def assert_untouched(self, before):
        self.assertEqual(state(self.srv), before)

    def refused_file(self, line):
        """The bad line FIRST, then the valid line; TPM-like load; the client (fresh, attached before) sees the
        message line. Returns (path, text) and asserts tpm_load's contract and the exact line (R1)."""
        path = self.fixture(line + "\n" + VALID_DECLARATION + "\n")
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        return path

    # ---- test 1
    def test_each_refused_declaration_is_local_names_the_file_and_key_and_leaves_the_rest(self):
        """BR8: for every matrix row the bad key gets neither member nor dispatcher, the valid line beside it is
        installed, keys/options/hooks/server options are byte-identical and the message line names file, key/table
        and remedy (R1, R2, R3)."""
        path = self.fixture(VALID_DECLARATION + "\n")
        self.tpm_load(path)                                   # alias registered; baseline = the valid pair installed
        self.assertEqual(self.table("alpha"), OK_MEMBER)
        before = state(self.srv)
        prefix_before = {key: bindings(self.srv, "prefix", key) for _, _, _, key, _ in REFUSED if key}
        for label, line, table, key, fragment in REFUSED:
            with self.subTest(case=label):
                path = self.refused_file(line)
                text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", fragment)
                self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: %s" % (path, fragment), text)
                self.assertEqual(self.table(table), OK_MEMBER if table == "alpha" else "")
                if key:
                    self.assertEqual(bindings(self.srv, "prefix", key), prefix_before[key])   # default binding intact
                self.assertEqual(self.members("alpha"), ["M-Right"])
                self.assert_untouched(before)
                self.assertFalse(os.path.exists(self.ws.path("sentinel")))

    # ---- test 2
    def test_injection_text_is_never_run_at_registration(self):
        """BR8 / SPEC row: '$(touch S)', '#{{…}}' and 'x;touch S' in KEY, TABLE or COMMAND are refused or bound
        literally, never evaluated — S never exists (R3)."""
        sentinel = self.ws.path("sentinel")
        path = self.fixture(VALID_DECLARATION + "\n")
        self.tpm_load(path)
        before = state(self.srv)
        lines = (   # (line, fragment)
            ("bind-repeat M-Left alpha '$(touch %s)'" % sentinel,
             "cannot bind KEY 'M-Left' in TABLE 'alpha' (tmux exit 1): unknown command: $(touch"),
            ("bind-repeat M-Left 'x;touch %s' 'display-message -p x'" % sentinel,
             "invalid TABLE 'x;touch %s' for KEY 'M-Left': use ASCII letters, digits, '_' and '-', starting with a "
             "letter, digit or '_'" % sentinel),
            ("bind-repeat '$(touch %s)' alpha 'display-message -p x'" % sentinel,
             "invalid KEY (length %d) for TABLE 'alpha': whitespace and control characters are not a key"
             % len("$(touch %s)" % sentinel)),
            ("bind-repeat '#{pid}' alpha 'display-message -p x'",
             "cannot bind KEY '#{pid}' in TABLE 'alpha' (tmux exit 1): unknown key: #{pid}"),
        )
        for line, fragment in lines:
            with self.subTest(line=line):
                path = self.refused_file(line)
                text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", fragment)
                self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: %s" % (path, fragment), text)
                self.assert_untouched(before)
                self.assertFalse(os.path.exists(sentinel))
        # Accepted tmux syntax that would create S if it ran: bound as text, never executed at registration (Task 0).
        path = self.fixture("bind-repeat C-3 alpha 'run-shell \"touch %s\"'\n" % sentinel)
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        bound = [row for row in self.table("alpha").splitlines() if " run-shell " in row]
        self.assertEqual(len(bound), 1)
        self.assertIn(sentinel, bound[0])
        self.assertEqual(self.members("alpha"), ["C-3"])
        self.assertFalse(os.path.exists(sentinel))

    # ---- test 3
    def test_an_empty_fourth_argument_installs_the_three_field_pair(self):
        """SPEC step 4 limit: an explicit '' fourth argument — and even a fifth after it — is invisible: the
        keymap is byte-identical to the three-field load and the load is silent (R4)."""
        path = self.fixture("bind-repeat C-1 alpha 'display-message -p four'\n")
        self.fresh_client()
        self.tpm_load(path)
        self.assert_silent()
        three_field = self.srv.snapshot("keys")
        for line in ("bind-repeat C-1 alpha 'display-message -p four' ''",
                     "bind-repeat C-1 alpha 'display-message -p four' '' hidden"):
            with self.subTest(line=line):
                self.fixture(line + "\n")
                self.fresh_client()
                self.tpm_load(path)
                self.assert_silent()
                self.assertEqual(self.srv.snapshot("keys"), three_field)
                self.assertEqual(self.table("alpha"), "bind-key -r -T alpha C-1 display-message -p four\n")
                self.assertEqual(bindings(self.srv, "prefix", "C-1"),
                                 "bind-key  -T prefix C-1 switch-client -T alpha \\; send-keys -K \\; refresh-client\n")

    # ---- test 4
    def test_trailing_separator_dash_and_semicolon_keys_bind_the_documented_way(self):
        """BR1/BR8: a final ';' in COMMAND is dropped by tmux, a leading '-' key and a literal ';' key are accepted;
        all three are silent and listed exactly as measured — never looked up by key for '-' and ';' (R4, R5)."""
        path = self.fixture("bind-repeat C-2 alpha 'display-message -p trailing;'\n"
                            "bind-repeat - dash 'display-message -p dash'\n"
                            "bind-repeat ';' semi 'display-message -p semi'\n")
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        self.assertEqual(self.table("alpha"), "bind-key -r -T alpha C-2 display-message -p trailing\n")
        self.assertEqual(bindings(self.srv, "prefix", "C-2"),
                         "bind-key  -T prefix C-2 switch-client -T alpha \\; send-keys -K \\; refresh-client\n")
        self.assertEqual(self.table("dash"), "bind-key -r -T dash - display-message -p dash\n")
        self.assertEqual(self.members("dash"), ["-"])
        self.assertRegex(self.table("prefix"),
                         r"bind-key  -T prefix -\s+switch-client -T dash \\\\; send-keys -K \\\\; refresh-client\n")
        self.assertEqual(self.table("semi"), "bind-key -r -T semi \\; display-message -p semi\n")
        self.assertEqual(self.members("semi"), ["\\;"])
        self.assertEqual(self.srv.run("list-keys", "-T", "prefix", "\\;", check=False).stdout,
                         "bind-key  -T prefix \\; switch-client -T semi \\; send-keys -K \\; refresh-client\n")

    # ---- test 5
    def test_a_foreign_bind_repeat_alias_is_preserved_and_the_file_is_skipped(self):
        """BR8 'a pre-existing bind-repeat': a bind-repeat alias this checkout did not install is preserved byte for
        byte, nothing of ours is written, the declarations file is never sourced (the alias is a touch trap that must
        not fire) and the message names the slot and the remedy (R7)."""
        path = self.fixture(VALID_DECLARATION + "\n")
        self.srv.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
        self.srv.run("set-option", "-g", "@bind-repeat-file", path)       # what tpm_load(file) would set (R10)
        trap = self.ws.path("sentinel-foreign")
        foreign = 'bind-repeat=run-shell "touch %s"' % trap
        self.srv.run("set-option", "-s", "command-alias[9]", foreign)    # builtins hold 0..5 on 3.8a
        self.srv.run("set-option", "-s", "command-alias[10]", "nav=select-window -t")
        before = state(self.srv)
        self.fresh_client()
        self.assertEqual(self.tpm_load(path), ("", ""))
        text = self.message_line("tmux-bind-repeat:", "command-alias[9]", "remove it or rename yours")
        self.assertIn("tmux-bind-repeat: command alias bind-repeat at command-alias[9] was not installed by this "
                      "checkout (it does not match the ownership record); remove it or rename yours", text)
        self.assertFalse(os.path.exists(trap))
        self.assertEqual(self.read("command-alias[9]"), foreign)
        self.assertEqual(self.read("command-alias[10]"), "nav=select-window -t")
        self.assertEqual((self.read("@_bind_repeat_alias"), self.read("@_bind_repeat_slot"), self.ready()),
                         ("", "", ""))
        self.assertNotEqual(self.srv.run("list-keys", "-T", "alpha", check=False).returncode, 0)
        self.assert_untouched(before)

    # ---- test 6
    def test_the_explicit_recipe_reports_the_failed_file_and_keeps_the_alias_usable(self):
        """BR8 via run-shell '<entry>': rc 1 and the ''entry'' returned 1 report on stdout, the message line painted,
        alias, record and readiness intact, the guard option unset, the valid pair installed (R6, G1)."""
        path = self.fixture("bind-repeat M-Left alpha 'display-message -p x' extra\n" + VALID_DECLARATION + "\n")
        self.srv.run("set-option", "-g", "@bind-repeat-file", path)
        default_m_left = bindings(self.srv, "prefix", "M-Left")
        self.fresh_client()
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "''%s'' returned 1\n" % self.entry(), ""))
        fragment = "unexpected extra argument after COMMAND (length 5) for KEY 'M-Left' TABLE 'alpha'"
        text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", fragment)
        self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: %s" % (path, fragment), text)
        self.assertEqual((self.ready(), self.alias(), self.read(SOURCING, "-gv")), ("1", self.value(), ""))
        self.assertEqual((self.table("alpha"), self.members("alpha")), (OK_MEMBER, ["M-Right"]))
        self.assertEqual(bindings(self.srv, "prefix", "M-Left"), default_m_left)
```

Sequence per test: fresh server + client from `setUp` → fixtures/seed → optional baseline load → per case
`fresh_client()` → load → read the message line / `assert_silent()` → effect assertions → cleanup by `addCleanup`.
No sleeps, no product edits.

### Integration Points

```yaml
SERVER (test fixtures only):
  - files: "<bad line>\n<VALID_DECLARATION>\n" written through ProductCase.fixture (same name overwrites)
  - foreign alias: set-option -s command-alias[9] "bind-repeat=run-shell \"touch <ws>/sentinel-foreign\""
  - unrelated alias: set-option -s command-alias[10] "nav=select-window -t"
NO product, harness, option or documentation change. No new file outside research/.
```

## Validation Loop

### Level 1: Syntax & Style

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_registration.py && python3 -B -m py_compile tests/test_registration.py && echo compiled
# Expected: clean / compiled
```

### Level 2: Unit Tests

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat/tests
PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_registration.InvalidInputTests -v
# Expected: 6 tests, "OK", zero skips — each subTest row counted as part of its test. ≈ 60–90 s (a client attach
# per case). Run THREE times in a row; a non-repeatable pass is a bug (most likely a stale byte buffer: did you call
# fresh_client() BEFORE the load?).
```

### Level 3: Integration

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
PATH=/usr/bin:/bin LANG=C python3 -B tests/test_registration.py 2>&1 | tail -n 3      # whole module: OK
for f in tests/test_*.py; do PATH=/usr/bin:/bin LANG=C python3 -B "$f" 2>&1 | tail -n 3 | head -n 1; done   # all OK
PATH=/usr/bin:/bin LANG=C python3 -B plan/001_fdc5bc2c748f/P1M4T2S2/research/probe_isolated.py | grep -c 'msg='  # 4: facts still hold
git status --short tests/brharness.py scripts/ bind_repeat.tmux                          # no output
# test_input.py belongs to P1.M4.T1 — a failure there mid-edit is not this item's; report it.
```

### Level 4: Mutations (each MUST fail a named test; temporary lines inside the test, removed by the inverse edit)

```bash
# M1 — a plugin that runs command text: in test_injection_text_…, right after the C-3 load, add
#      open(sentinel, "w").close()            -> FAILS at assertFalse(os.path.exists(sentinel))
# M2 — hijacking: in test_a_foreign_…, comment out the command-alias[9] seed line
#                                             -> FAILS: message_line raises HarnessError (load succeeded)
# M3 — not local: in refused_file(), load VALID_DECLARATION alone instead of line + valid
#                                             -> FAILS every row at message_line
# M4 — must still PASS: run test_each_refused_… twice in one process
#      (-m unittest test_registration.InvalidInputTests.test_each_refused_declaration_is_local_names_the_file_and_key_and_leaves_the_rest)
```

## Final Validation Checklist

### Technical Validation
- [ ] `ruff check` clean; `py_compile` OK; `InvalidInputTests` → 6 tests OK ×3; whole module OK; all other modules OK
- [ ] `git status --short` shows only `tests/test_registration.py` (and this item's `research/`)

### Feature Validation
- [ ] Every REFUSED row: exact message with file + key/table, nothing for the bad key, default prefix binding intact,
      valid pair installed, four-way byte identity, no sentinel
- [ ] Injection lines never execute; `run-shell "touch S"` bound but not run
- [ ] Empty 4th / 5th invisible (keymap byte-identical, silent); trailing `;`, `-` and `;` keys as measured
- [ ] Foreign alias: preserved, trap never fires, record/readiness empty, state identical, slot named
- [ ] Explicit recipe: rc 1, `''entry'' returned 1`, message line, alias usable, guard unset
- [ ] M1–M3 fail; M4 passes

### Code Quality Validation
- [ ] Follows FileFailureTests style; block is the last before the main guard; nothing above edited
- [ ] No sleeps, no new dependency, no harness/product change, `python3 -B`, no `tests/__init__.py`

### Documentation & Deployment
- [ ] Nothing to document: no user-facing, config or API surface change (test infrastructure only)
- [ ] Report R8 (format/`$VAR` text does not survive the tmux 3.8a CLI boundary inside COMMAND) as a human-owned
      spec observation in the result; do not change PRD/SPEC

---

## Anti-Patterns to Avoid

- ❌ Don't judge a TPM-like load by rc or stdout — assert effects and the message line
- ❌ Don't read the message line from a client attached AFTER the load, or reuse a client across cases (repaints)
- ❌ Don't look up `-` or `;` keys with `list-keys … KEY`, and never pass a bare `;` argv — assert on table text
- ❌ Don't hardcode slot 6/9/10 as "ours"; read `-sv`; compare `-s` lines as text
- ❌ Don't assert `#{…}`/`$VAR` preservation in COMMAND (R8) or duplicate FileFailureTests / S3 cases
- ❌ Don't touch `tests/test_input.py`, the harness, product files; don't `git checkout`/`stash`; don't add `tests/__init__.py`
