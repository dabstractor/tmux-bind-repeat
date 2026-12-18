---
name: "P1.M5.T1.S1 — Single-command suite, fail-not-skip, POSIX checks (release hygiene gate)"
description: |
  Adds tests/test_release.py: the release gate. Static hygiene (sh -n, shellcheck -s sh with fail-not-skip,
  forbidden-interpreter scan, no-network scan, exactly one root *.tmux) plus the single command run as a subprocess
  on a fresh git clone at a path with spaces, asserting a green run with zero skipped tests. Consumes the complete
  P1.M1–P1.M4 suite (incl. the parallel tests/test_timing.py). Feeds P1.M5.T2.S1 (version/OS matrix).
---

## Goal

**Feature Goal**: One command — `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` — run from the root of a
**fresh clone at a path containing spaces**, is green, reports **zero skipped tests**, and *proves* the release-hygiene
properties of the shipped tree instead of assuming them: both runtime scripts parse under POSIX `sh -n`, pass
`shellcheck -s sh` (a missing shellcheck **fails**), name no optional interpreters (`bc`/`jq`/`python`), the test suite
imports no network modules, the repository root holds exactly one `*.tmux` (`bind_repeat.tmux`), and the suite's own
full discovery run reports no skips and discovered every test module.

**Deliverable**: `tests/test_release.py` (one new file, stdlib + `brharness` only; nothing else changes).
Two test classes:
- `ReleaseHygieneTests` — five fast, static checks (no tmux server, < 5 s total).
- `FreshCloneSuiteTests.test_the_single_command_on_a_fresh_clone_is_green_and_skips_nothing` — clones the repo into
  `<tmp with space>/fresh clone`, runs the single command there as a subprocess, parses the summary.

**Success Definition**: All of the following, from the repository root, on this host (tmux 3.8a, Python 3.14.10, shellcheck 0.12.0):

```
cd tests && python3 -B -m unittest test_release.ReleaseHygieneTests -v   # 5 tests, OK
cd ..   && python3 -B -m unittest discover -s tests -p 'test_*.py' -v     # whole suite, final line exactly "OK"
```
and the measured inner-suite wall time + the `Ran N tests in Xs` line recorded in
`plan/001_fdc5bc2c748f/P1M5T1S1/research/notes.md` under "Unknowns". No new skips anywhere; no file under the repo
other than `tests/test_release.py` and that notes file is created or modified.

## Why

- PRD §6.2/§6.3: the design-stage banner may be removed "only with runnable code and passing isolated tests"; §0
  requires a clean checkout to work offline against stock tmux. This gate is the mechanical definition of "passing
  isolated": a fresh clone, offline, no skips, POSIX-clean scripts.
- It is the gate P1.M5.T2.S1 (version/OS matrix) reuses verbatim — one command per tmux version.
- It turns four silent regressions into red builds: a `skipTest`/`skipIf` smuggled into any module, a bashism or
  `python3`/`jq` dependency creeping into the runtime scripts, a test importing a network module, or a stray
  `*.tmux` at the repo root (TPM would source it).

## What

1. `sh -n` succeeds on `bind_repeat.tmux` and `scripts/bind-repeat.sh` (rc 0, empty stdout+stderr).
2. `shellcheck -s sh` runs on each; **fails** (never skips) if `shellcheck` is not on PATH; any finding (any severity,
   info included) fails with shellcheck's output in the assertion message.
3. Neither runtime script contains `bc`, `jq`, `python`/`python3`… as a word anywhere (comments included; verified zero
   matches today, so the strict form is free).
4. No file under `tests/` (recursive) references `urllib`, `socket.AF_INET`, `socket.create_connection`, or the `http`
   module (`import http` / `from http …` / `http.client` / `http.server`). `import socket` is **allowed** (AF_UNIX).
5. Root-level `*.tmux` list is exactly `["bind_repeat.tmux"]`, and it equals `brharness.ENTRY_POINT`.
6. The single command, run in a fresh `git clone` of the repo located at a path with a space, exits 0; its last
   stderr line is exactly `OK`; the word `skipped` occurs nowhere in its output; `Ran N tests` has N ≥ 50; every
   `tests/test_*.py` module present in the clone appears at least once in the verbose output; the entry script in the
   clone is executable.
7. No test in `test_release.py` can skip: no skip directives, no "return if missing" branches — missing tooling fails.

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_release.py' -v` → `Ran 6 tests … OK` (5 hygiene + 1 clone)
- [ ] Renaming `shellcheck` off PATH (e.g. `PATH=/nonexistent` shim via `mock.patch("shutil.which", return_value=None)`
      in a throwaway check) makes the shellcheck test **fail**, not skip
- [ ] Dropping a file `junk.tmux` at the repo root makes the root-glob test fail; removing it makes it pass
- [ ] A deliberate `unittest.skip("x")` in any other test module makes the clone-suite test fail on `"skipped"` and the
      final line (`OK (skipped=1)` ≠ `OK`) — then revert it
- [ ] Inner run happens in a directory whose path contains a space and has a `.git` directory
- [ ] `grep -c "skip" tests/test_release.py` finds only the recursion-guard comment and the zero-skip assertion text
      — no `skipTest`/`skipIf`/`skipUnless`/`expectedFailure`. The existing scan in test_isolation.py covers only
      `brharness.py` and `test_isolation.py`, so nothing else enforces this for test_release.py

## All Needed Context

### Context Completeness Check

Passes the "No Prior Knowledge" test: every path, constant, regex, command and parse rule is stated below; the only
facts taken from the environment are the three tool versions in Success Definition, which the tests discover themselves.

### Documentation & References

```yaml
- url: https://docs.python.org/3/library/unittest.html#command-line-interface
  why: discover options (-s, -p, -t, -v) and the exit status of `python -m unittest` (0 success, non-zero otherwise)
  critical: with `-s tests` and no `-t`, the start dir is also the top-level dir, so tests are imported as top-level
            modules (`test_release`, `brharness`) — that is why `import brharness` works without a package.

- url: https://docs.python.org/3/library/unittest.html#unittest.TestLoader.discover
  why: discover semantics; pattern is include-only fnmatch (no exclude option) — the reason for the env recursion guard
  critical: discovery of the wrong directory prints "Ran 0 tests" + "OK" and exits 0 — a false green; hence the
            module-set assertion in Task 6.

- url: https://docs.python.org/3/library/unittest.html#unittest.TextTestRunner
  why: verbose per-test lines ("test_x (test_mod.Class.test_x) ... ok") and the final status line go to STDERR
  critical: parse `cp.stderr`, not stdout; the final line is `OK`, or `OK (skipped=n)`, or `FAILED (…)`.

- url: https://github.com/koalaman/shellcheck/blob/main/README.md#user-guide
  why: `-s sh` forces the POSIX sh dialect regardless of shebang/extension; exit 0 = clean, 1 = findings
  critical: the matrix host's /bin/sh is bash, so `-s sh` is the only POSIX proof; `.tmux` is not a known extension,
            so without `-s` shellcheck falls back to the shebang — pass `-s sh` explicitly.

- url: https://www.shellcheck.net/wiki/Ignore
  why: directives are the only sanctioned way to silence a finding
  critical: do NOT add `# shellcheck disable=` lines to silence findings in this task; if shellcheck reports something
            on the current scripts, that is a product bug — report it in your result instead of editing the scripts
            (forbidden here) or filtering severities.

- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html
  why: `sh -n` = noexec, parse only
  critical: use `/bin/sh` (the exact binary the product is run by), not `$SHELL`.

- file: tests/test_packaging.py
  why: EXACT precedent for sh -n + shellcheck (lines ~80-89: SH constant, shutil.which → self.fail, assertEqual on
       (rc, stdout, stderr) tuple) and for ROOT/ENTRY/HELPER path construction (lines ~13-17)
  pattern: cp = subprocess.run([SH, "-n", path], capture_output=True, text=True); self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), path)
  gotcha: its `test_both_scripts_pass_sh_n_and_shellcheck_as_posix_sh` overlaps this gate ON PURPOSE — the release gate
          must be self-contained (someone must be able to run only `test_release` and get the whole gate). Keep both;
          do NOT import from test_packaging (test modules must not import each other); do NOT delete the packaging test.

- file: tests/test_isolation.py
  why: precedent for a source scan that must not contain its own forbidden literal (lines 336-353: needles built by
       string concatenation, `"skip" + "Test"`), and for `mock.patch("brharness.shutil.which", return_value=None)`
       followed by `importlib.reload(brharness)` in a try/finally (lines 323-332)
  pattern: needles = ("url" + "lib", "socket." + "AF_INET", "socket." + "create_connection", "im" + "port http", "fr" + "om http", "ht" + "tp.client", "ht" + "tp.server")
  gotcha: the network scan covers tests/ recursively INCLUDING test_release.py — a literal "urllib" in its docstring
          would fail its own scan. Build every needle by concatenation and keep docstrings free of the bare words.

- file: tests/brharness.py
  why: `REPO_ROOT` (line 83, a pathlib.Path — call str() before os.path.join), `ENTRY_POINT` (line 874),
       `TMUX_BIN` (line 81 — RuntimeError at import when tmux is missing, so `import brharness` already fails-closed)
  pattern: ROOT = str(brharness.REPO_ROOT); ENTRY = os.path.join(ROOT, brharness.ENTRY_POINT)
  gotcha: do not use Workspace/Server here — no tmux server is needed; the inner suite creates its own.

- file: bind_repeat.tmux  (shebang `#!/bin/sh`)
- file: scripts/bind-repeat.sh  (shebang `#!/bin/sh\n`)
  why: the two runtime scripts under test; zero occurrences of bc/jq/python today, shellcheck-clean today
  gotcha: READ-ONLY for this task. Any shellcheck finding or forbidden word found = report in result, do not edit.

- file: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: source of the single command and the "missing capability is a failure, never a skip" invariant;
       "Repo root must contain only bind_repeat.tmux as *.tmux" is the last encoded gotcha
  section: first paragraph + "Known gotchas encoded as tests"

- file: plan/001_fdc5bc2c748f/P1M4T3S1/PRP.md
  why: the parallel item's contract — it CREATEs `tests/test_timing.py` (module constants, a `Rig` class, one server
       per test). Treat it as present; never list module names by hand — enumerate `tests/test_*.py` in the clone.
  gotcha: test_timing will inherit the environment too; if it ever skips, this gate is what turns red.
```

### Current Codebase tree (repository root; `.pi/` untracked, `plan/` tracked)

```bash
├── bind_repeat.tmux            # entry point (executable, sole root-level *.tmux)
├── scripts/bind-repeat.sh      # config-time adapter (executable)
├── tests/
│   ├── brharness.py            # Workspace/Server/PtyClient/observers; REPO_ROOT, ENTRY_POINT, TMUX_BIN
│   ├── test_adapter.py test_client.py test_control.py test_dispatcher.py test_fixtures.py
│   ├── test_input.py test_isolation.py test_key.py test_member.py test_packaging.py
│   ├── test_registration.py test_reload.py test_server.py test_table.py
│   └── test_timing.py          # arriving from P1.M4.T3.S1 (parallel) — do not touch, do not list by name
├── PRD.md  README.md  SPEC.md  .gitignore      # .gitignore does NOT list __pycache__
└── plan/                       # tracked (281 files); a git clone includes it — harmless
```

### Desired Codebase tree with files to be added

```bash
└── tests/test_release.py       # NEW — the whole deliverable (two classes, six tests)
```
No other file is created, modified, or formatted.

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: recursion. The clone-suite test spawns the very command that is running it. unittest discover has no
# exclude. Guard: the inner subprocess gets BIND_REPEAT_RELEASE_INNER=1; when that variable is set, the test body
# asserts it runs inside the clone root (tests/test_release.py exists in cwd) and returns — reported "ok", not skipped.
# The OUTER run is the one that parses the summary. Never implement this with skipTest (the gate would count itself).

# CRITICAL: self-matching scans. Any literal "urllib"/"AF_INET"/"http.client" in test_release.py fails the no-network
# scan of tests/ that test_release.py performs. Build needles by concatenation (test_isolation.py:336-353 precedent).
# The word-boundary regex for bc/jq/python scans only the two runtime scripts, so it cannot self-match.

# CRITICAL: false green. `unittest discover` on the wrong dir → "Ran 0 tests" + "OK", exit 0. Assert the parsed N ≥ 50
# AND that every tests/test_*.py module in the clone appears in the verbose output.

# CRITICAL: unittest writes everything to stderr. Final line must be exactly "OK" — "OK (skipped=n)" is a FAIL.
# Also assert "skipped" not in cp.stderr (catches "... skipped 'reason'" per-test lines).

# CRITICAL: inherit os.environ verbatim (+ the guard) for the inner run. P1.M5.T2.S1 sets BRHARNESS_TMUX to select a
# tmux build; a whitelist would silently test the wrong tmux. The harness already strips TMUX per server.

# CRITICAL: subprocesses must never inherit stdin: shellcheck with no file argument READS STDIN and can hang.
# Always pass stdin=subprocess.DEVNULL, capture_output=True, text=True. Pass argv lists (never shell strings).

# CRITICAL: `python3 -m py_compile` writes tests/__pycache__ and .gitignore does not exclude it. Syntax-check with
#   python3 -B -c "import ast; ast.parse(open('tests/test_release.py').read(), 'tests/test_release.py')"   instead.

# GOTCHA: /bin/sh is bash on this host — that is why shellcheck -s sh (dialect forced) is the POSIX proof, not sh -n.
# GOTCHA: `.tmux` is not an extension shellcheck recognises; -s sh overrides shebang/extension inference.
# GOTCHA: `import socket` is legitimate (AF_UNIX for the tmux socket / PTY). Forbid AF_INET and create_connection only.
# GOTCHA: brharness.REPO_ROOT is a pathlib.Path → str() it before os.path.join.
# GOTCHA: quote the pattern: -p 'test_*.py' (zsh errors on an unmatched bare glob; a stray cwd file could match).
# GOTCHA: git clone of this repo clones HEAD, not the working tree. If test_release.py is uncommitted at run time the
# clone simply has one module fewer — still green, still a valid fresh-clone proof. Do not commit; not your job.
# GOTCHA: git clone prints "Cloning into …" on stderr → pass --quiet and assert (rc, "", "").
# GOTCHA: git clone preserves mode 100755 → assert the cloned entry is executable (a real fresh-clone property).
# GOTCHA: shellcheck exit codes: 0 clean, 1 findings, ≥2 usage/internal errors — treat any non-zero as failure.
# GOTCHA: the single command with the clone-suite test roughly DOUBLES suite wall time (outer + inner). Keep the five
# hygiene tests server-free so `test_release.ReleaseHygieneTests` is a <5 s inner loop. Record the measured time.
```

## Implementation Blueprint

### Data models and structure

No ORM/pydantic. Module-level constants only (one source of truth for paths, the command, and the guard):

```python
"""Release hygiene gate (PRP P1.M5.T1.S1): the single command must be green on a fresh clone with zero skips,
and the shipped tree must stay POSIX-clean, interpreter-free, offline and single-*.tmux. Fail, never skip."""
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import brharness

ROOT = str(brharness.REPO_ROOT)                           # Path → str (brharness.py:83)
ENTRY = os.path.join(ROOT, brharness.ENTRY_POINT)         # bind_repeat.tmux (brharness.py:874)
HELPER = os.path.join(ROOT, "scripts", "bind-repeat.sh")
RUNTIME_SCRIPTS = (ENTRY, HELPER)
SH = "/bin/sh"                                            # the binary the product is run by; NOT $SHELL
SINGLE_COMMAND = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
INNER_GUARD = "BIND_REPEAT_RELEASE_INNER"                 # recursion guard for the clone-suite test
SUITE_TIMEOUT = 1800                                      # upper bound only; record the measured wall time
MIN_TESTS = 50                                            # sanity floor against an empty discovery
# Optional interpreters the runtime must never name (word-boundary; comments included; verified zero today).
INTERPRETER = re.compile(r"\b(?:bc|jq|python[0-9.]*)\b")
# Network needles for tests/ (recursive). Built by CONCATENATION so this file never contains a forbidden literal.
NET_LITERALS = ("url" + "lib", "socket." + "AF_INET", "socket." + "create_connection")
NET_IMPORT = re.compile(r"(?m)^\s*(?:import|from)\s+ht" r"tp\b|\bht" r"tp\.(?:client|server)\b")
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: CREATE tests/test_release.py — constants block exactly as in "Data models"
  - IMPLEMENT: imports (stdlib only + brharness), the constants above; module docstring names the PRP item
  - FOLLOW pattern: tests/test_packaging.py lines 1-17 (ROOT/ENTRY/HELPER/SH construction; subprocess import style)
  - NAMING: UPPER_CASE module constants; test methods are long descriptive snake_case sentences (codebase convention,
    e.g. test_packaging.test_both_scripts_pass_sh_n_and_shellcheck_as_posix_sh)
  - PLACEMENT: tests/test_release.py, discoverable by -p 'test_*.py'
  - GOTCHA: do not write the bare words "urllib", "AF_INET", "create_connection" or "http.client" anywhere in the
    file (docstrings included) — they are the needles this module scans tests/ for

Task 2: CREATE class ReleaseHygieneTests(unittest.TestCase) — test_both_scripts_parse_under_posix_sh_n
  - IMPLEMENT: for path in RUNTIME_SCRIPTS: cp = subprocess.run([SH, "-n", path], stdin=DEVNULL, capture_output=True,
    text=True); self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), path)
  - FOLLOW pattern: test_packaging.py test_both_scripts_pass_sh_n_and_shellcheck_as_posix_sh (identical tuple form)
  - GOTCHA: pass `path` as the assertEqual msg so a failure names the script

Task 3: CREATE in ReleaseHygieneTests — test_shellcheck_is_present_and_reports_nothing_under_s_sh
  - IMPLEMENT: if shutil.which("shellcheck") is None: self.fail("shellcheck is required for the release suite
    (apt install shellcheck); it is not optional")  — then per file: cp = subprocess.run(["shellcheck", "-s", "sh",
    path], stdin=DEVNULL, capture_output=True, text=True); self.assertEqual((rc, out, err), (0, "", ""), path + "\n" + cp.stdout + cp.stderr)
  - FOLLOW pattern: test_packaging.py lines ~83-88 (self.fail wording), DO NOT use skipTest/skipIf
  - GOTCHA: one invocation per file (clearer attribution than the packaging test's two-file call); no --severity
    filter (info-level findings must fail too); no shellcheck disable directives; report findings, do not edit scripts

Task 4: CREATE in ReleaseHygieneTests — test_runtime_scripts_name_no_optional_interpreter
  - IMPLEMENT: for path in RUNTIME_SCRIPTS: text = open(path, encoding="utf-8").read();
    self.assertIsNone(INTERPRETER.search(text), (path, INTERPRETER.search(text)))
  - GOTCHA: raw text (comments included) is stricter than test_packaging's code_outside_strings and that is intended;
    verified zero matches today on both scripts. Do NOT import code_outside_strings from test_packaging.

Task 5: CREATE in ReleaseHygieneTests — test_the_test_suite_imports_no_network_module
             and test_the_repository_root_holds_exactly_one_tmux_file
  - IMPLEMENT (network): base = os.path.join(ROOT, "tests"); for dirpath, _, names in os.walk(base): for name in
    sorted(names) if name.endswith(".py"): text = read; for lit in NET_LITERALS: assertNotIn(lit, text, relpath);
    assertIsNone(NET_IMPORT.search(text), relpath). Count scanned files; assertGreaterEqual(count, 14) so an empty
    walk cannot pass silently.
  - IMPLEMENT (tmux): found = sorted(n for n in os.listdir(ROOT) if fnmatch.fnmatchcase(n, "*.tmux"));
    self.assertEqual(found, ["bind_repeat.tmux"]); self.assertEqual(found[0], brharness.ENTRY_POINT)
  - FOLLOW pattern: test_isolation.py:336-353 (concatenated needles; relpath in the message)
  - GOTCHA: the walk includes test_release.py itself — Task 1's docstring rule is what makes this pass

Task 6: CREATE class FreshCloneSuiteTests — test_the_single_command_on_a_fresh_clone_is_green_and_skips_nothing
  - RECURSION TERMINUS first: if os.environ.get(INNER_GUARD) == "1": self.assertTrue(os.path.isfile(os.path.join(
    os.getcwd(), "tests", "test_release.py")), "inner run must execute inside the clone root"); return
    # (comment: this is the guard's terminus; the outer instance parses the summary. Reported ok, never skipped.)
  - CLONE: base = tempfile.mkdtemp(prefix="bind-repeat release ")   # trailing space → path contains a space
    self.addCleanup(shutil.rmtree, base, ignore_errors=True); clone = os.path.join(base, "fresh clone")
    tarball = not os.path.isdir(os.path.join(ROOT, ".git"))
    if not tarball: cp = subprocess.run(["git", "clone", "--quiet", ROOT, clone], stdin=DEVNULL, capture_output=True,
      text=True); assertEqual((rc,out,err),(0,"",""),cp.stderr)
    else: shutil.copytree(ROOT, clone, ignore=shutil.ignore_patterns(".git","__pycache__",".ruff_cache"))  # tarball
    assertTrue(tarball or os.path.isdir(os.path.join(clone, ".git")))   # a real clone unless the tree is a tarball
    assertTrue(os.access(os.path.join(clone, brharness.ENTRY_POINT), os.X_OK))   # git preserves mode 100755
  - MODULES: modules = {n[:-3] for n in os.listdir(os.path.join(clone, "tests")) if fnmatch.fnmatchcase(n, "test_*.py")}
  - RUN: env = dict(os.environ, **{INNER_GUARD: "1"})  — inherit verbatim (BRHARNESS_TMUX must propagate); NEVER a
    whitelist; cp = subprocess.run(SINGLE_COMMAND, cwd=clone, env=env, stdin=DEVNULL, capture_output=True,
    text=True, timeout=SUITE_TIMEOUT)
  - PARSE stderr (unittest writes there): lines = cp.stderr.strip().splitlines()
      self.assertEqual(cp.returncode, 0, cp.stderr[-4000:])
      self.assertEqual(lines[-1], "OK", lines[-1])            # "OK (skipped=n)" / "FAILED (…)" both fail here
      self.assertNotIn("skipped", cp.stderr)
      m = re.search(r"^Ran (\d+) tests? in [0-9.]+s$", cp.stderr, re.M); assertIsNotNone(m, cp.stderr[-4000:])
      assertGreaterEqual(int(m.group(1)), MIN_TESTS)
      seen = set(re.findall(r"\b(test_[a-z0-9_]+)\.", cp.stderr)); assertTrue(modules <= seen, modules - seen)
    # Also record: print(m.group(0)) so the measured count/time reach the outer log for the notes file.
  - DEPENDENCIES: Tasks 1-5 (same module); the clone contains the committed P1.M1–P1.M4 suite including test_timing.py
  - GOTCHA: the inner run re-executes ReleaseHygieneTests against the CLONE (REPO_ROOT resolves to the clone there) —
    intended; it proves the committed tree, not only the working tree.

Task 7: SYNTAX/LINT the new file (Validation Loop Level 1), then run Level 2 (fast class), then Level 3 once.
  - Record measured inner wall time + "Ran N tests" line in plan/001_fdc5bc2c748f/P1M5T1S1/research/notes.md;
    adjust SUITE_TIMEOUT to ≥ 5× the measured time if 1800 is too tight or wildly loose (keep it an upper bound).
```

### Implementation Patterns & Key Details

```python
# Pattern A — every subprocess call in this module (stdin never inherited; argv list; tuple assertion):
cp = subprocess.run(["shellcheck", "-s", "sh", path], stdin=subprocess.DEVNULL, capture_output=True, text=True)
self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), "%s\n%s%s" % (path, cp.stdout, cp.stderr))

# Pattern B — fail-not-skip tooling gate (never skipTest):
if shutil.which("shellcheck") is None:
    self.fail("shellcheck is required for the release suite (apt install shellcheck); it is not optional")

# Pattern C — summary parsing (stderr; exact final line; module coverage):
lines = cp.stderr.strip().splitlines()
self.assertEqual(cp.returncode, 0, cp.stderr[-4000:])
self.assertEqual(lines[-1], "OK", lines[-1])          # NOT startswith("OK") — "OK (skipped=1)" must fail
self.assertNotIn("skipped", cp.stderr)
ran = re.search(r"^Ran (\d+) tests? in [0-9.]+s$", cp.stderr, re.M)
self.assertGreaterEqual(int(ran.group(1)), MIN_TESTS, cp.stderr[-4000:])
seen = set(re.findall(r"\b(test_[a-z0-9_]+)\.", cp.stderr))   # verbose lines contain "test_mod.Class.test_m"
self.assertTrue(modules <= seen, "not discovered: %s" % sorted(modules - seen))

# Pattern D — message hygiene: slice long outputs (cp.stderr[-4000:]) so a red run stays readable in the orchestrator log.
```

### Integration Points

```yaml
DISCOVERY:      # nothing to register; tests/test_release.py is picked up by -p 'test_*.py'
PIPELINE:       # no .prd/checks.json exists → the orchestrator's own validation loop is the gate; this module IS that gate.
MATRIX (P1.M5.T2.S1): run the single command with BRHARNESS_TMUX=/path/to/tmux-X.Y — the inner subprocess inherits it.
DOCS:           # none (test infrastructure only). Do not touch README/CHANGELOG/LICENSE (P1.M5.T3 owns them).
GIT:            # do not commit, do not stage; the orchestrator owns tasks.json and the plan tree.
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback) — run after writing the file

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_release.py
# expected: "All checks passed!" (ruff is installed; .ruff_cache/0.14.13 exists). Do NOT run `ruff format` on anything.
python3 -B -c "import ast; ast.parse(open('tests/test_release.py').read(), 'tests/test_release.py')" && echo SYNTAX_OK
# expected: SYNTAX_OK, and NO tests/__pycache__ created (py_compile would create one; .gitignore does not hide it)
grep -nE "skipTest|skipIf|skipUnless|expectedFailure" tests/test_release.py   # expected: no output
```

### Level 2: Unit Tests (the fast half of the gate, server-free, < 5 s)

```bash
cd tests && python3 -B -m unittest test_release.ReleaseHygieneTests -v; cd ..
# expected: test_both_scripts_parse_under_posix_sh_n ... ok
#           test_shellcheck_is_present_and_reports_nothing_under_s_sh ... ok
#           test_runtime_scripts_name_no_optional_interpreter ... ok
#           test_the_test_suite_imports_no_network_module ... ok
#           test_the_repository_root_holds_exactly_one_tmux_file ... ok
#           Ran 5 tests in ...s  /  OK

# Negative probes (each must FAIL, then revert) — proves every check can go red:
touch junk.tmux && (cd tests && python3 -B -m unittest test_release.ReleaseHygieneTests.test_the_repository_root_holds_exactly_one_tmux_file); rm junk.tmux
python3 -B - <<'EOF'
import unittest, unittest.mock, shutil, sys; sys.path.insert(0, "tests"); import test_release
with unittest.mock.patch.object(shutil, "which", return_value=None):
    r = unittest.TextTestRunner(verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName("test_release.ReleaseHygieneTests.test_shellcheck_is_present_and_reports_nothing_under_s_sh"))
    assert not r.wasSuccessful() and not r.skipped, "missing shellcheck must FAIL, not skip"
print("NEGATIVE_PROBE_OK")
EOF
```

### Level 3: Integration (the whole module, then the single command)

```bash
cd tests && python3 -B -m unittest test_release -v; cd ..
# expected: Ran 6 tests … OK; the clone-suite line prints "Ran N tests in Xs" (N ≥ 50, every module discovered)

python3 -B -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tail -n 3
# expected: last line exactly "OK" (no "(skipped=…)"). Expect roughly 2× the previous suite wall time.
# Record: the inner "Ran N tests in Xs" line and the outer wall time → plan/001_fdc5bc2c748f/P1M5T1S1/research/notes.md

# Manual fresh-clone proof of the OUTPUT clause (what a release consumer does):
tmp=$(mktemp -d "/tmp/bind repeat manual.XXXXXX") && git clone --quiet . "$tmp/fresh clone" \
  && (cd "$tmp/fresh clone" && python3 -B -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tail -n 2) \
  && ls -l "$tmp/fresh clone/bind_repeat.tmux" | grep -q 'rwx' && echo CLONE_EXEC_OK; rm -rf "$tmp"
# expected: "OK" and CLONE_EXEC_OK
```

### Level 4: Creative & Domain-Specific Validation

```bash
# Offline proof (manual, Linux only; never a test): run the single command with no network namespace
unshare -n python3 -B -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tail -n 1   # expected: OK
# Recursion guard behaviour (run from the repo root, never from tests/): with the guard set, the clone-suite test takes
# the terminus branch and passes WITHOUT spawning, because cwd/tests/test_release.py exists. Run from tests/ it must
# FAIL instead — both outcomes are correct. Expected here: OK
BIND_REPEAT_RELEASE_INNER=1 python3 -B -m unittest discover -s tests -p 'test_release.py' -v 2>&1 | tail -n 1
```

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check tests/test_release.py` clean; `ast.parse` OK; no `tests/__pycache__` left behind
- [ ] `cd tests && python3 -B -m unittest test_release -v` → `Ran 6 tests … OK`
- [ ] `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` → final line exactly `OK`; zero "skipped"
- [ ] Both negative probes fail (junk.tmux; shellcheck missing) and were reverted
- [ ] Measured inner wall time and `Ran N tests` recorded in `research/notes.md`; `SUITE_TIMEOUT` sized accordingly

### Feature Validation

- [ ] Inner run executed under a path containing a space with a `.git` directory (git clone path) — entry executable
- [ ] Every `tests/test_*.py` module in the clone (incl. `test_timing.py` once P1.M4.T3.S1 lands) was discovered
- [ ] Missing shellcheck fails; a `skip*` directive in any module would fail (verified by the deliberate-skip probe)
- [ ] No runtime script was edited; any shellcheck finding was reported, not suppressed

### Code Quality Validation

- [ ] Only `tests/test_release.py` and `research/notes.md` were written; no product, doc, config or other test touched
- [ ] No skip directives; no early `return` except the documented recursion terminus
- [ ] Needles built by concatenation; docstrings free of the forbidden bare words
- [ ] All subprocess calls: argv lists, `stdin=DEVNULL`, `capture_output=True`, `text=True`
- [ ] Environment inherited verbatim for the inner run (no whitelist) — `BRHARNESS_TMUX` reaches the matrix

---

## Anti-Patterns to Avoid

- ❌ `skipTest`/`skipIf`/`@unittest.expectedFailure` anywhere — the gate must count itself as never skipped
- ❌ Reimplementing the clone-suite check by deleting `test_release.py` from the clone, or by listing modules by hand
- ❌ `assert lines[-1].startswith("OK")` — accepts `OK (skipped=3)`
- ❌ Parsing stdout for the unittest summary (it is on stderr)
- ❌ Inheriting stdin into shellcheck/git (shellcheck reads stdin without a file argument and hangs)
- ❌ Importing `code_outside_strings` from `test_packaging` (test modules importing each other) or deleting the
      packaging test's overlapping shellcheck case (the gate is deliberately self-contained)
- ❌ Forbidding `import socket` wholesale — AF_UNIX is how the harness talks to tmux
- ❌ Running `ruff format`, `python3 -m py_compile`, or editing the two runtime scripts in this task
- ❌ Writing a bare `urllib`/`AF_INET`/`http.client` literal in test_release.py (self-matching scan)
- ❌ A sanitised environment for the inner run — it would silently test the wrong tmux in the matrix
