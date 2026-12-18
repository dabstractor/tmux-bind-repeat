---
name: "P1.M3.T3.S3 — File-failure semantics and TPM-visible diagnostics"
description: "BR8/G1/G12 evidence against the real product through a TPM-like load and a real client, plus the README troubleshooting rows the PRD names. Tests + docs only: the product behaviour landed with P1.M3.T3.S2."
---

## Goal

**Feature Goal**: Prove, against the real product on a real tmux server with a real PTY client, what a user gets when
`@bind-repeat-file` fails: a TPM-like load (the harness mimic: the entry runs as a program, output discarded, exit
swallowed) still registers a usable alias (`@bind-repeat-ready` = `1`), binds nothing for a missing file, and paints
`tmux-bind-repeat: …` — naming the path — in the message line (G12); a file with one malformed declaration installs
the good declarations around it, gives the bad one **no group binding and no prefix dispatcher** (BR8), and the client
sees `tmux-bind-repeat: failed to source <path>: tmux-bind-repeat: unsupported KEY 'Any' …` within a bounded wait; the
explicit recipe exits **non-zero** when the file failed with alias and readiness intact; a valid load is silent
everywhere. Then answer the two startup symptoms the PRD names in the README troubleshooting table.

**Deliverable**: MODIFY `tests/test_registration.py` (new `ProductCase` base + `FileFailureTests` ×4 +
`TroubleshootingTests` ×1, appended after S2's `SourceTests`); MODIFY `README.md` (three troubleshooting rows). Nothing
else — no change to `bind_repeat.tmux`, `scripts/bind-repeat.sh`, `tests/brharness.py`, SPEC or PRD.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 54 tests … OK`
×3 (49 after S2 + 5), zero skips, deterministic; the full suite green; `ruff check tests/test_registration.py` →
`All checks passed!`; `md5sum tests/brharness.py` = `acbb3dbe685c8906cfe919110b13e748`; every Level 4 mutation fails
a named test; `git status --porcelain | grep -v '^.. plan/'` shows ` M README.md`, ` M tests/test_registration.py`
plus whatever S2 left uncommitted (` M bind_repeat.tmux`).

## User Persona

**Target User**: the implementing agent; then P1.M5.T3.S1 (finalizes the README rows), P1.M4.T2.S1–S3 (reuse
`ProductCase` for the real-product registration suites), and TPM users who see nothing on stderr when a declaration
file is wrong.

**Use Case**: (1) A user sets `@bind-repeat-file` to a path that does not exist and reloads with TPM: nothing prints,
the alias works, and for three quarters of a second the message line says `tmux-bind-repeat: @bind-repeat-file is not
a readable file: <path> …`. (2) One line of the file has `Any` as KEY: the other lines bind, that one does not exist in
any table, the message line names the file and the key. (3) The user fixes the line and reloads: silent, the new
member appears. (4) The user reads the README to learn why `unknown command: bind-repeat` appeared once at startup
and why an edited-away group is still bound.

**User Journey**: tmux.conf sets `@bind-repeat-file` → TPM runs `bind_repeat.tmux` → alias registered, readiness 1 →
`load_file` refuses or `source-file` fails → `gate_fail` paints the mirror (`display-message -l`) and writes stderr
(TPM drops it) → exit 1 (TPM swallows it) → the user looks at the status line, or runs the entry by hand from a pane
to read the whole line → README troubleshooting.

**Pain Points Addressed**: TPM discards stdout/stderr so failures are invisible (G12); a file error could look like a
dead plugin although the alias is fine (G1); no evidence that an invalid declaration leaves no half-installed
dispatcher (BR8); README rows promised by PRD §5 missing.

## Why

- **Business value**: PRD BR8 ("Bad input is local to the offending declaration. Give the offending key/table or file
  and a remedy … negative fixtures"), BR7's reload story (fix and reload), PRD §5 troubleshooting table (two rows
  adopted verbatim in spirit), PRD §6.2 ("Package the alias, diagnostic path and optional file loading"), SPEC
  Diagnostics ("TPM may discard stdout/stderr; also surface a concise tmux message for setup failures. Missing file:
  name the path, leave alias usable. Bad declaration: no prefix dispatcher for an invalid entry; unrelated entries
  already installed remain valid"), spec gaps G1 (readiness = alias usability only; "Documented in README") and G12
  ("PTY test asserts `tmux-bind-repeat:` appears in client output within a bounded wait after a failing TPM-like
  load").
- **Integration**: consumes P1.M3.T3.S2's `load_file` block and `gate_fail` mirror (landed), P1.M3.T3.S1's
  `NOT_READABLE` refusal, P1.M1.T1.S3's `PtyClient.read_until`, the harness's TPM mimic (`load_entrypoint("tpm")`),
  `TPM_MIMIC`, and S2's module constants. Produces `ProductCase` (a shim-free real-product base the P1.M4.T2 suites
  can reuse) and the README rows P1.M5.T3.S1 finalizes.
- **Problems solved**: nothing observes the client side of a failed load; nothing proves absence of a dispatcher for a
  bad key on a real server; no exit-status proof through the README's explicit recipe; two PRD troubleshooting rows
  absent.

## What

1. **Input**: the tree after S2 (49 tests; `bind_repeat.tmux` with the recursion guard and the `source-file` block;
   `tests/test_registration.py` with `SourceTests`, module constants `SH`, `ROOT`, `READY`, `HELPER`, `SOURCING`,
   `SOURCE_FAILED`, `NOT_READABLE`, helpers `alias_value()`, `array_indices()`).
2. **Logic**:
   | Step | Behavior proved |
   | --- | --- |
   | TPM-like load, missing file | mimic rc 0, no output; alias at the recorded slot equals `ALIAS_VALUE`; ready `1`; `list-keys -T alpha` empty; the client stream has `tmux-bind-repeat:` then `is not a readable file` then the path; by hand: rc 1, stderr = `NOT_READABLE % missing` |
   | explicit recipe, missing file | `run-shell "'<entry>'"` rc 1, stdout `'<entry>' returned 1\n`, stderr `''`; mirror visible; ready and alias intact; a second load identical |
   | TPM-like load, one bad declaration | good members `["Down", "Up"]` in `alpha`; no `-T alpha Any`; `-T prefix Up`/`-T prefix Down` present, no `-T prefix Any`; client text contains `tmux-bind-repeat: failed to source <path>: tmux-bind-repeat: unsupported KEY 'Any'`; ready `1`, alias intact, flag unset; explicit load rc 1; after fixing the line and reloading on a fresh client: silent, members `["Down", "Left", "Up"]` |
   | valid file | no `tmux-bind-repeat:` within 1 s; member `Left`; explicit rc 0 silent |
   | README | three rows in the `## Troubleshooting` table; a test asserts the symptom cells and the remedy keywords |
3. **Output**: BR8/G1/G12 evidence in `tests/test_registration.py`; README rows (finalized by P1.M5.T3.S1).
4. **Docs**: Mode A — `README.md` troubleshooting table gains exactly the three rows below.
5. **Out of scope**: any product change (the mirror exists since P1.M3.T1.S2; the sourcing since S2); output discipline
   and double-load guard (P1.M3.T4.S1); the non-TPM cold-start and keymap suites (P1.M4.T2); the README rewrite,
   matrix, CHANGELOG (P1.M5); the `@bind-repeat-file` paragraph's "failed to source" sentence (S2 reported it for
   P1.M5.T3.S1).

### Success Criteria

- [ ] Missing file, TPM-like load: alias present at the recorded slot, ready `1`, nothing bound, the client reads the
      path in the message line; by hand the stderr line names the path (rc 1)
- [ ] Missing file, explicit recipe: rc 1 and `'…' returned 1` on stdout; alias and readiness intact, twice
- [ ] Malformed declaration: valid entries installed in table and prefix; the invalid entry has NO group binding and NO
      dispatcher; the client output contains `tmux-bind-repeat:` with the file path within the bounded wait; ready `1`;
      explicit rc 1; fix-and-reload is silent and complete
- [ ] Valid file: silent for the client too; explicit rc 0
- [ ] README troubleshooting table has rows `unknown command: bind-repeat` (separate the file; check
      `show-options -s command-alias`; synchronous loading) and `Group remains after editing` (unbind both entries;
      never clear a shared table), plus the file-failure row; a test fails if a row is removed
- [ ] 54 tests, 0 skips, ×3 deterministic; ruff clean; harness untouched; no product file changed

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" —
Yes: the suite text below is complete and was run 3/3 green against the landed product (`research/probe_final_suite.py`,
`.log`); every tmux behaviour it relies on is a probed fact (T1–T14 in `research/notes.md`); the README rows are given
verbatim. The implementer needs no other PRP.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- url: https://man.openbsd.org/tmux.1#run-shell
  why: why a job's stderr is dropped and its exit status reported as "'CMD' returned N" (the entry's comment
       "ALIAS_VALUE: -E merges the helper's stderr into what run-shell shows" and facts T4/T5)
  critical: without -b run-shell is synchronous; the report goes to the issuing client's stdout, never to an
            attached client; do not try to observe rc through the TPM mimic
- url: https://man.openbsd.org/tmux.1#display-message
  why: -l keeps '#' literal; without -p the text goes to the message line of the attached client; display-time
       (750 ms on the matrix host) bounds how long it is painted (T2, T13)
  critical: an unset/absent client makes it silent and rc 0 (S2's P13) — attach the PtyClient BEFORE the load
- url: https://man.openbsd.org/tmux.1#unbind-key
  why: the README "Group remains after editing" row prescribes unbind-key -q -T TABLE KEY and -T prefix KEY
  critical: never unbind-key -a on a shared table (SPEC "Reload and removal", PRD §5)
- url: https://github.com/tmux-plugins/tpm
  why: TPM runs a plugin's *.tmux entry as a program via run-shell — the harness's TPM_MIMIC (brharness.py 884–897)
       is the stand-in and is authoritative for this item; no network is needed
  critical: TPM's contract is "assert effects, never rc or output" (load_entrypoint docstring)

- file: tests/brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT
  why: PtyClient (588–870: attach 610, send 679, read_until 698, detach 756, close 776 "Idempotent teardown"),
       Server.load_entrypoint (533–586: the "tpm" recipe writes TPM_MIMIC and runs "<mimic> <entry>"; refuses a
       non-file declarations argument), TPM_MIMIC (884–897), Workspace (86–176: env, socket_path, path(), checkout()),
       constants OBSERVE_TIMEOUT=5.0, PANE_WIDTH=80, ENTRY_POINT, TPM_FIXTURE, PLUGIN_NAME
  pattern: read_until(pattern, timeout) consumes the bytes up to the FIRST match and never goes back; a timeout
           raises HarnessError and discards nothing
  gotcha: list-keys -T NAME of a missing table exits 1 -> Server.run(check=True) raises (T11); the shim suites'
          PATH shim does not delegate attach-session (T12)

- file: bind_repeat.tmux               # landed with S2 — read, do not change
  why: gate_fail (≈ line 47: one display-message -l, then fail -> stderr + exit 1); load_file (≈ 286–327: S1's
       NOT_READABLE refusal, then S2's set flag -> source-file -> unset -> "failed to source $FILE: <first line>")
  pattern: the mirror text is exactly the stderr line; the path is echoed, command text never
  gotcha: the message line truncates at the client width (T3) — a product fact to document, not to fix here

- file: tests/test_registration.py     # 49 tests after S2 — append only
  why: module constants SH(40) ROOT(38) READY(135) HELPER(114) SOURCING(116) NOT_READABLE(113) SOURCE_FAILED(121);
       alias_value(≈129) array_indices(≈91); FileTests.fixture(996); SourceTests(1089: adapter_line 1096, table
       1113, members 1117); `if __name__ == "__main__":` (1191)
  pattern: unittest.TestCase subclasses, helpers as small methods, docstrings that cite the fact; ruff-clean
  gotcha: never %-format Python strings containing '${…}' or '#{'; never create tests/__init__.py; the suite
          file is discovered with -s tests (tests/ is not a package: `import brharness`, `from test_registration …`)

- file: README.md                     # "## Troubleshooting" at line 39: a two-row table (Bad declaration, Prefix does the old thing)
  why: the three rows go at the end of that table; the "Declarations file (optional)" paragraph already documents
       the two refusal messages and that readiness stays 1 for a REFUSED file
  pattern: `| Symptom | First check |` cells, one row per line, backticks for commands
  gotcha: keep the "Design stage" banner and every other paragraph as they are (P1.M5.T3.S1 rewrites the README)

- docfile: plan/001_fdc5bc2c748f/architecture/spec_gaps.md
  why: G1 (readiness = alias usability only; file errors never clear it; "Documented in README") and G12 (PTY test
       asserts tmux-bind-repeat: in client output within a bounded wait after a failing TPM-like load)
  section: the gaps table, rows G1 and G12

- docfile: plan/001_fdc5bc2c748f/P1M3T3S2/research/notes.md
  why: P5a/b (run-shell drops the job's stderr without -E), P13 (display-message with no client is silent), P10/P11
       (the adapter's BR8 line for 'Any')
  section: "Facts"

- docfile: plan/001_fdc5bc2c748f/P1M3T3S3/research/notes.md
  why: T1–T14, the probes and the decisions; probe_final_suite.py is the suite text of this PRP verbatim
  section: "Facts" and "Decisions taken for the PRP"
```

### Current Codebase tree (repository root; tests run as uid 1000, PATH=/usr/bin:/bin)

```bash
.
├── bind_repeat.tmux            # M (S2, uncommitted at research time): guard + load_file with source-file
├── README.md                   # "## Troubleshooting" table with 2 rows
├── PRD.md  SPEC.md             # read-only
├── scripts/bind-repeat.sh      # the adapter (unchanged by this item)
└── tests/
    ├── brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — frozen
    ├── test_registration.py    # 49 tests: ContextTests, GateTests, LoadTests, ScanTests, WriteTests, ReadyTests,
    │                           #          ReloadTests, FileTests, SourceTests … `if __name__ == "__main__":`
    └── test_*.py               # adapter, client, control, dispatcher, fixtures, isolation, key, member, reload,
                                # server, table (untouched)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
.
├── README.md                   # M: +3 troubleshooting rows (unknown command / failed-to-source / group remains)
└── tests/
    └── test_registration.py    # M: +ProductCase (shim-free real-product base), +FileFailureTests ×4,
                                #   +TroubleshootingTests ×1 — appended after SourceTests
```

### Known Gotchas of our Codebase & Library Quirks

```python
# CRITICAL: TPM discards the entry's stdout AND stderr and swallows its exit (T1). A run-shell job's stderr is
#   dropped by tmux even in the explicit recipe (T5); the only client-visible channel is gate_fail's mirror,
#   display-message -l (T2). Assert effects on the server plus the client's byte stream — never rc or output of the mimic.
# CRITICAL: read_until consumes FORWARD only (T10) and a message is REPAINTED ~4 times within its 750 ms display
#   window (T13): one mirror leaves several 'tmux-bind-repeat:' occurrences in the stream. To prove a LATER load was
#   silent, attach a fresh client first (fresh_client(): close() is idempotent, detach() keeps the pid).
# CRITICAL: the message line truncates at the client width, never wraps (T3): attach with cols=160 (80 cuts the
#   path after ~23 characters). Assert the path and the adapter's prefix, not the whole line.
# CRITICAL: the explicit recipe: rc 1, stdout "'<entry>' returned 1\n" (tmux quotes the already-shlex-quoted argument),
#   stderr '' (T4). Expected text = "'%s' returned 1\n" % shlex.quote(entry). Server.run(check=True) would raise.
# CRITICAL: list-keys -T NAME of a nonexistent table exits 1 (T11): table() uses check=False.
# CRITICAL: a default 3.8a server has tmux's built-in aliases at command-alias[1..5]; ours lands at the recorded
#   slot (6 here) — read @_bind_repeat_slot, never assume an index (T6).
# CRITICAL: do not build on RegistrationCase/ScanCase: their PATH shim does not delegate attach-session (a PtyClient
#   through it exits 0 before attaching) and with the entry and adapter behind the shim the evidence was unreliable
#   in research (T12). ProductCase uses the real tmux for everything. The shim suites stay exactly as they are.
# CRITICAL: load_entrypoint refuses a declarations argument that is not a file (T9): the missing-file TPM-like load
#   sets @plugin and @bind-repeat-file by hand, then runs the mimic exactly as its "tpm" branch does.
# CRITICAL: never %-format Python strings containing '${…}' or '#{'; never create tests/__init__.py; subprocess
#   needs text=True to compare stderr with str (ruff/pytest style of this file).
# GOTCHA: S2's SourceTests.table() calls Server.run("list-keys", …) with check=True; if its parse-error test errors
#   with "table beta doesn't exist" in your tree, change that one call to check=False (cohesion fix; report it).
# GOTCHA: Level 4 mutations are reverted by an inverse edit, never `git checkout`/`git stash`: S2's work may be
#   uncommitted in the tree.
# GOTCHA: display-time is 750 ms on this host (T2); the suite never depends on its value (the bytes outlive the paint).
```

## Implementation Blueprint

### Data models and structure

No data model. The artifact is one test module addition with this shape:

```text
tests/test_registration.py (after S2's SourceTests, before `if __name__ == "__main__":`)
  ProductCase(unittest.TestCase)            shim-free: Workspace → Server(real tmux) → checkout → PtyClient(cols=160)
    entry() value() read() slot() alias() table() members() fixture() tpm_load() explicit_load() by_hand()
    message_line() assert_silent() fresh_client()
  FileFailureTests(ProductCase)             ×4  — G12, G1, BR8 evidence, the explicit exit status, the silence control
  TroubleshootingTests(unittest.TestCase)   ×1  — the README rows exist
README.md
  ## Troubleshooting                       +3 rows
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: MODIFY tests/test_registration.py — ADD ProductCase and FileFailureTests
  - IMPLEMENT: the code under "Implementation Patterns" below, verbatim, inserted after the last line of SourceTests
               and before `if __name__ == "__main__":`
  - FOLLOW pattern: FileTests.fixture (workspace-owned file, self.ws.path), SourceTests.members (regex on list-keys)
  - NAMING: test_<condition>_<expected>: four names as given; ProductCase helpers in snake_case
  - DEPENDENCIES: S1/S2 module constants (SH, HELPER, READY, SOURCING, NOT_READABLE, alias_value, array_indices)
  - PLACEMENT: tests/test_registration.py, after SourceTests

Task 2: RUN the new suite three times
  - `python3 -B -m unittest discover -s tests -p 'test_registration.py' -k FileFailureTests -v` → Ran 4 tests OK ×3
  - then the whole file: Ran 54 tests OK (apply the conditional SourceTests.table fix only if it errors, Task 1 gotcha)

Task 3: MODIFY README.md — ADD three rows at the end of the "## Troubleshooting" table (exact text below)

Task 4: MODIFY tests/test_registration.py — ADD TroubleshootingTests (exact text below); run it

Task 5: VALIDATE — full suite, ruff, md5, mutations (Level 4), git status; report the three rows and the 80-column
        truncation observation to P1.M5.T3.S1 in your result
```

### Implementation Patterns & Key Details

```python
# ---- tests/test_registration.py: INSERT after S2's SourceTests, before `if __name__ == "__main__":` ----
class ProductCase(unittest.TestCase):
    """The REAL product end to end on the owned server, without the PATH shim: the test, the entry, the adapter and
    an attached PTY client all talk to the real tmux (P1.M3.T3.S3). The shim suites above prove call sequences; this
    one proves what a TPM user gets — effects on the server and the message line (G12). Reused by the P1.M4.T2 suites."""

    COLS = 160   # the message line never wraps: 160 shows the whole NOT_READABLE path and the first words of a
                 # failed-source line; at 80 (PANE_WIDTH) the path is cut after ~23 characters (research T3)

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        self.srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)   # the real tmux: nothing precedes it on PATH
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()
        self.client = brharness.PtyClient(self.srv, cols=self.COLS).attach()     # registered last, so closed first
        self.addCleanup(self.client.close)

    def entry(self):
        return os.path.join(self.checkout, brharness.ENTRY_POINT)

    def value(self):
        """ALIAS_VALUE as the entry computes it for this suite's checkout (a physical path)."""
        return alias_value(os.path.realpath(os.path.join(self.checkout, HELPER)))

    def read(self, name, flag="-sv"):
        """An option's value ('' when unset), read from the real server."""
        return self.srv.run("show-options", flag, name, check=False).stdout.rstrip("\n")

    def ready(self):
        return self.read(READY)

    def slot(self):
        return self.read("@_bind_repeat_slot")

    def alias(self):
        """Our alias as tmux stores it, at the recorded slot."""
        return self.srv.run("show-options", "-sv", "command-alias[%s]" % self.slot()).stdout.rstrip("\n")

    def table(self, name):
        """`list-keys -T NAME`; '' when the table does not exist (tmux exits 1 for it, so never check=True)."""
        return self.srv.run("list-keys", "-T", name, check=False).stdout

    def members(self, name):
        """Keys bound with -r in table NAME (the group's members), sorted."""
        return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name), self.table(name)))

    def fixture(self, text, name="repeat-keys.conf"):
        """A declarations file inside the workspace; the same name overwrites (the fix-and-reload remedy)."""
        path = self.ws.path(name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def tpm_load(self, file=None):
        """The README's TPM order: @plugin, @bind-repeat-file (with file), then the runner — the harness mimic, which
        runs the entry as a program with its output discarded and its exit swallowed. Returns (stdout, stderr), both
        '' always: that is TPM's contract (assert effects, never rc or output). A missing file is set by hand first:
        load_entrypoint refuses a `declarations` argument that is not a file."""
        if file is None:
            self.srv.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
            runner = self.ws.path(brharness.TPM_FIXTURE)
            with open(runner, "w", encoding="utf-8") as mimic:
                mimic.write(brharness.TPM_MIMIC)
            os.chmod(runner, 0o755)
            cp = self.srv.run("run-shell", " ".join(shlex.quote(part) for part in (runner, self.entry())))
            return cp.stdout, cp.stderr
        out = self.srv.load_entrypoint("tpm", self.checkout, declarations=file)
        return out["stdout"], out["stderr"]

    def explicit_load(self):
        """The README's other recipe: run-shell '<entry>' from the CLI, synchronous — the job's exit status becomes
        the client's and its `'…' returned N` report goes to STDOUT (its stderr is dropped). Never check=True."""
        return self.srv.run("run-shell", shlex.quote(self.entry()), check=False)

    def by_hand(self):
        """The entry as a program with TMUX set, as from a tmux pane: its one full diagnostic line is on stderr."""
        pid = self.srv.run("display-message", "-p", "#{pid}").stdout.strip()
        env = dict(self.ws.env, TMUX="%s,%s,0" % (self.ws.socket_path, pid))
        return subprocess.run([SH, self.entry()], env=env, capture_output=True, text=True, timeout=30)

    def message_line(self, *patterns, timeout=brharness.OBSERVE_TIMEOUT):
        """Consume the client's bytes up to each pattern, in STREAM order (read_until never goes back): the text a
        user read in the message line. The bytes stay in the pty after the display-time clears the line."""
        out = b""
        for pattern in patterns:
            out += self.client.read_until(pattern, timeout)
        return out.decode("utf-8", "replace")

    def assert_silent(self):
        """No message line within a bounded wait (a successful load prints nothing, anywhere)."""
        with self.assertRaises(brharness.HarnessError) as caught:
            self.client.read_until("tmux-bind-repeat:", 1.0)
        self.assertIn("not seen within", str(caught.exception))

    def fresh_client(self):
        """A new attached client with an EMPTY byte buffer. The message line repaints a message several times within
        its display window (display-time, 750 ms here), so after any earlier diagnostic only a fresh client can prove
        that a later load printed nothing (read_until never goes back and nothing else discards bytes)."""
        self.client.close()
        self.client = brharness.PtyClient(self.srv, cols=self.COLS).attach()
        self.addCleanup(self.client.close)   # close() is idempotent: the first client's own cleanup is a no-op


class FileFailureTests(ProductCase):
    """P1.M3.T3.S3: file-failure semantics and TPM-visible diagnostics (BR8, G1, G12)."""

    def test_a_missing_file_under_a_tpm_like_load_leaves_the_alias_usable_and_names_the_path(self):
        """TPM swallows the exit and every byte of output: the channels a user has are the message line (the mirror)
        and running the entry by hand. The alias is registered and usable, readiness is 1, nothing is bound (G1)."""
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        self.assertEqual(self.tpm_load(), ("", ""))
        text = self.message_line("tmux-bind-repeat:", "is not a readable file", missing)   # stream order (T10)
        self.assertIn(missing, text)
        self.assertEqual((self.ready(), self.alias(), self.table("alpha")), ("1", self.value(), ""))
        listing = self.srv.run("show-options", "-s", "command-alias").stdout
        self.assertEqual([n for n in array_indices(listing) if "bind-repeat=" in
                          self.srv.run("show-options", "-sv", "command-alias[%d]" % n).stdout], [int(self.slot())])
        cp = self.by_hand()                                   # what a user sees running it from a pane
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "", NOT_READABLE % missing + "\n"))

    def test_the_explicit_recipe_fails_nonzero_and_keeps_alias_and_readiness(self):
        """run-shell '<entry>' from the CLI: the job's stderr is dropped, its status becomes the client's — rc 1 and
        `'…' returned 1` on stdout. The alias and readiness are untouched; a second load is refused the same way."""
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr),
                         (1, "'%s' returned 1\n" % shlex.quote(self.entry()), ""))
        self.assertIn("is not a readable file", self.message_line("tmux-bind-repeat:", missing))
        self.assertEqual((self.ready(), self.alias()), ("1", self.value()))
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, self.ready(), self.alias()), (1, "1", self.value()))

    def test_a_bad_declaration_gets_no_binding_and_no_dispatcher_and_the_client_sees_the_file(self):
        """BR8 through TPM: the good lines around the bad one are installed, the bad one has neither member nor
        dispatcher, the message line names the file and the key, and alias, record and readiness are intact (G1).
        Fixing the line and reloading is silent and installs the new member (the README remedy)."""
        path = self.fixture("bind-repeat Up alpha 'display-message -p up'\n"
                            "bind-repeat Any alpha 'display-message -p any'\n"
                            "bind-repeat Down alpha 'display-panes'\n")
        self.assertEqual(self.tpm_load(path), ("", ""))
        text = self.message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", "'Any'")
        self.assertIn("tmux-bind-repeat: failed to source %s: tmux-bind-repeat: unsupported KEY 'Any'" % path, text)
        self.assertEqual(self.members("alpha"), ["Down", "Up"])
        self.assertNotIn("-T alpha Any", self.table("alpha"))
        prefix = self.table("prefix")
        self.assertIn("-T prefix Up", prefix)
        self.assertIn("-T prefix Down", prefix)
        self.assertNotIn("-T prefix Any", prefix)
        self.assertEqual((self.ready(), self.alias(), self.read(SOURCING, "-gv")), ("1", self.value(), ""))
        cp = self.explicit_load()          # non-zero for this file too; its stderr is dropped, its mirror painted again
        self.assertEqual((cp.returncode, self.ready()), (1, "1"))
        self.fixture("bind-repeat Up alpha 'display-message -p up'\n"       # the README remedy: fix the line, reload
                     "bind-repeat Left alpha 'display-panes'\n"
                     "bind-repeat Down alpha 'display-panes'\n")
        self.fresh_client()                # every earlier painting of the message line is gone from the stream
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        self.assertEqual(self.members("alpha"), ["Down", "Left", "Up"])
        self.assertEqual((self.ready(), self.alias(), self.read(SOURCING, "-gv")), ("1", self.value(), ""))

    def test_a_valid_file_is_silent_for_the_client_too(self):
        """The control: a valid file through TPM binds its member and draws no message (SPEC: no output on a
        successful load); the explicit recipe exits 0, silent."""
        path = self.fixture("bind-repeat Left alpha 'resize-pane -L 2'\n")
        self.assertEqual(self.tpm_load(path), ("", ""))
        self.assert_silent()
        self.assertEqual((self.members("alpha"), self.ready()), (["Left"], "1"))
        cp = self.explicit_load()
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))


class TroubleshootingTests(unittest.TestCase):
    """P1.M3.T3.S3: the README's troubleshooting table answers the two startup symptoms the PRD names (PRD §5) and
    says where a TPM user finds a file failure (G1, G12: readiness is alias usability only)."""

    def test_the_troubleshooting_table_has_the_startup_stale_group_and_file_failure_rows(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as handle:
            table = "\n".join(line for line in handle.read().splitlines() if line.startswith("|"))
        self.assertIn("| `unknown command: bind-repeat` on startup only |", table)
        self.assertIn("`show-options -s command-alias`", table)
        self.assertIn("synchronously", table)
        self.assertIn("| `tmux-bind-repeat: failed to source PATH: …` in the message line at startup (TPM) or on stderr |", table)
        self.assertIn("`@bind-repeat-ready` is `1`", table)
        self.assertIn("| Group remains after editing |", table)
        self.assertIn("`tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>`", table)
        self.assertIn("never clear a shared table", table)
```

```markdown
<!-- README.md: APPEND to the "## Troubleshooting" table, after the "Prefix does the old thing" row -->

| `unknown command: bind-repeat` on startup only | The declarations were parsed before the alias existed: tmux expands an alias while parsing, so a file sourced earlier (or lines inline in `tmux.conf`) cannot see it. Keep the declarations in their own file, point `@bind-repeat-file` at it **before** the TPM runner (or source the file after the plugin), check `tmux show-options -s command-alias` lists `bind-repeat`, and load the plugin synchronously — never `run-shell -b`. |
| `tmux-bind-repeat: failed to source PATH: …` in the message line at startup (TPM) or on stderr | The alias is registered and `@bind-repeat-ready` is `1` whatever the file did. For a bad declaration the other declarations are installed and only the named line was skipped; after a parse error (`PATH:LINE:`) nothing in the file ran. Fix the file and load the plugin again. The message line shows the first line only (and tmux cuts it at the terminal width): run `sh ~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux` inside a tmux pane to read the whole diagnostic. |
| Group remains after editing | A reload only adds and replaces: deleting or renaming a declaration leaves the old entries bound. Unbind both explicitly — `tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>` — then restore your previous prefix binding, if any. Never clear a shared table (`unbind-key -a`). |
```

**Why this shape**: `ProductCase` is shim-free because the evidence must travel the real path a TPM user's does (entry
→ `tmux` on PATH → adapter → `tmux`) and the PATH shim does not let a client attach (T12). The client is attached in
`setUp`, before any load, because `display-message` is silent without one. `COLS = 160` because the status line never
wraps (T3). `message_line` takes patterns in stream order because `read_until` never goes back (T10). `fresh_client`
exists because repaintings of an earlier mirror would otherwise satisfy a later silence check (T13). `by_hand` exists
because stderr is unobservable through tmux (T5) and documents the README remedy. `explicit_load` is the only way to
observe the exit status (T4). The one `array_indices` check is BR7's "exactly one alias" on a real server, located by
the recorded slot rather than a fixed index (T6).

### Integration Points

```yaml
DATABASE: none
CONFIG: none (no option, no environment variable; the suite reads @bind-repeat-ready, @_bind_repeat_slot, @_bind_repeat_sourcing)
ROUTES: none
DOCS:
  - add to: README.md "## Troubleshooting"
  - pattern: "| Symptom | First check |" rows, verbatim above
  - downstream: P1.M5.T3.S1 finalizes wording; report the 80-column truncation of the message line (T3) there
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
ruff check tests/test_registration.py          # Expected: All checks passed! (the file is clean today; keep it so)
python3 -B -c "import ast,sys; ast.parse(open('tests/test_registration.py').read())"
# Expected: no output, exit 0.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k FileFailureTests -v      # Ran 4 tests … OK
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k TroubleshootingTests -v   # Ran 1 test … OK
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_registration.py' 2>&1 | tail -3; done
# Expected: "Ran 54 tests in 15–25s" / "OK" three times (49 + 5), no "skipped", no "FAILED"
# Expected on failure: debug root cause — never loosen an assertion, never skip
```

### Level 3: Integration Testing (System Validation)

```bash
python3 -B -m unittest discover -s tests -v 2>&1 | tail -4        # the whole suite: adapter, client, control, …
# Expected: OK, zero failures/errors; the real client suites take a minute or two
md5sum tests/brharness.py                                         # acbb3dbe685c8906cfe919110b13e748 … tests/brharness.py
git status --porcelain | grep -v '^.. plan/'                       # M README.md, M tests/test_registration.py (+ S2's M bind_repeat.tmux)
git diff --stat -- bind_repeat.tmux scripts tests/brharness.py    # no change from THIS item (S2's may be uncommitted: leave it)
```

### Level 4: Creative & Domain-Specific Validation (mutations — each MUST fail a named test; revert by an inverse edit)

```bash
# M1  bind_repeat.tmux gate_fail: comment out the `t display-message -l … || :` line
#     -> FileFailureTests ×3 fail with "b'tmux-bind-repeat:' not seen within" (G12 is covered)   [revert the line]
# M2  bind_repeat.tmux load_file: insert `clear_ready` before the failed-source gate_fail
#     -> the bad-declaration and reload assertions fail on ready '' (G1 is covered)                 [revert]
# M3  scripts/bind-repeat.sh: move the dispatcher bind-key ahead of the KEY validation (one-line move)
#     -> "-T prefix Any" is found: test_a_bad_declaration… fails (BR8 is covered)                   [revert]
# M4  README.md: delete the "Group remains after editing" row
#     -> TroubleshootingTests fails                                                                [revert]
python3 -B -m unittest discover -s tests -p 'test_registration.py' -k FileFailureTests -k TroubleshootingTests
# Expected under each mutation: FAILED (failures=…) naming the test above; after the inverse edit: OK
```

## Final Validation Checklist

### Technical Validation

- [ ] All 4 validation levels completed; every mutation failed a named test and was reverted by hand
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 54 tests … OK` ×3, zero skips
- [ ] Full suite green: `python3 -B -m unittest discover -s tests`
- [ ] `ruff check tests/test_registration.py` → `All checks passed!`
- [ ] `md5sum tests/brharness.py` unchanged; `bind_repeat.tmux`, `scripts/`, SPEC, PRD untouched by this item

### Feature Validation

- [ ] All success criteria under "What" met, each by a named test
- [ ] TPM-like load with a missing file: alias present, ready 1, path named in the message line and on stderr by hand
- [ ] Malformed declaration: valid entries installed, invalid entry has no group binding and no dispatcher, client sees
      `tmux-bind-repeat:` with the path within the bounded wait; exit status non-zero through the explicit recipe
- [ ] README troubleshooting rows present and tested

### Code Quality Validation

- [ ] Follows the file's conventions (TestCase subclasses, helper methods, fact-citing docstrings); ruff-clean
- [ ] No new pattern where an existing one works (`FileTests.fixture`-style files, `SourceTests.members` regex)
- [ ] No product change, no harness change, no new dependency, no `tests/__init__.py`

### Documentation & Deployment

- [ ] README rows verbatim as specified; nothing else in README changed
- [ ] Result reports: the three rows (for P1.M5.T3.S1), the 80-column truncation of the message line (T3), the
      `SourceTests.table()` cohesion fix if it was needed, and that `ProductCase` is ready for P1.M4.T2

## Anti-Patterns to Avoid

- ❌ Don't assert rc or output of the TPM mimic — TPM's contract is to swallow both (T1)
- ❌ Don't build on `RegistrationCase`/`ScanCase` for client evidence — the shim blocks `attach-session` (T12)
- ❌ Don't read the client after an earlier mirror without a fresh client — repaintings satisfy `read_until` (T13)
- ❌ Don't pass patterns to `message_line` out of stream order (T10)
- ❌ Don't call `Server.run("list-keys", …)` with `check=True` on a table that may not exist (T11)
- ❌ Don't assume the alias sits at `command-alias[1]` on a real server (T6)
- ❌ Don't change `gate_fail`'s text to "make it fit" the status line — the truncation is a documented limit, not a bug
- ❌ Don't revert mutations with `git checkout`/`git stash` — S2's work may be uncommitted

---

**Confidence Score**: 9/10 — the suite text is the one that ran 3/3 green against the landed product
(`research/probe_final_suite.py`; the only delta is the restored `assertIn(missing, text)` in the first test, which
ruff flagged as the unused `text`), every tmux behaviour it relies on is a logged probe fact, and the README rows and
doc test are verbatim. The remaining point is environmental: a `TMPDIR` much longer than `/tmp` would need `COLS`
raised so the path still fits the message line.
