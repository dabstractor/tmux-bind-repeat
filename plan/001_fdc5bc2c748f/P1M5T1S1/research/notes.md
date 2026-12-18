# Research notes — P1.M5.T1.S1 (release hygiene gate)

Verified on this host (2026-12-18): tmux 3.8a, Python 3.14.10, shellcheck 0.12.0 at /usr/bin/shellcheck,
/bin/sh present. Research was done by direct inspection (no subagents) to stay inside the call budget.

## Verified facts (do not re-verify)

- `tests/brharness.py`: `REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent` (line 83, a **Path**),
  `ENTRY_POINT = "bind_repeat.tmux"` (line 874), `TMUX_BIN = _find_tmux()` (line 81, RuntimeError at import if
  tmux is missing → module import of any test fails, never skips). `Workspace.checkout()` returns a copy of the repo
  under a private root at a path containing spaces (used by test_packaging.py and test_registration.py).
- No `tests/__init__.py`; `unittest discover -s tests` puts `tests/` on sys.path, which is why tests do `import brharness`.
- Existing overlap (intentional, keep both): `tests/test_packaging.py::test_both_scripts_pass_sh_n_and_shellcheck_as_posix_sh`
  (lines ~80-89) already does `sh -n` + `shellcheck -s sh` on both scripts and `self.fail`s when shellcheck is missing.
  Pattern to copy: `SH = "/bin/sh"`, `shutil.which("shellcheck") is None → self.fail(...)`,
  `assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))`.
- Existing fail-not-skip source scan: `tests/test_isolation.py` lines 336-353 — builds needles by string
  concatenation so the scanning file never contains its own forbidden literal. **Precedent to follow** in test_release.py.
- Network usage in tests/: only `import socket` (test_client.py:15, test_isolation.py:25) — legitimate AF_UNIX/PTY use.
  The strings `urllib`, `AF_INET`, `create_connection`, `http` do **not** occur anywhere in tests/ today (verified by grep).
  → forbid AF_INET/create_connection/http-module imports only; never forbid `import socket` wholesale.
- `grep -n "bc\|jq\|python"` over bind_repeat.tmux and scripts/bind-repeat.sh: zero matches (even in comments).
  Entry shebang is `#!/bin/sh`; helper starts with `#!/bin/sh\n` (asserted by test_packaging).
- Root-level `*.tmux` today: exactly `bind_repeat.tmux`.
- Tracked files: 21 product/test files + 281 `plan/` files; `.pi/` is untracked. A `git clone` therefore includes plan/.
- `.gitignore` does not list `__pycache__` → `python3 -m py_compile` pollutes the tree (a research dir already has one).
  Use `python3 -B -c "import ast; ast.parse(...)"` instead.
- P1.M4.T3.S1 (in parallel) delivers a NEW module `tests/test_timing.py` — never hardcode module names; derive from the
  directory listing. P1.M5.T2.S1 (matrix) will run the single command with `BRHARNESS_TMUX` set → the inner subprocess
  must inherit the environment verbatim (no whitelist) so the matrix version is the one exercised.

## Design decision: recursion in the "full discovery as a subprocess" test

Running the single command from inside the single command re-discovers `tests/test_release.py` → infinite recursion.
unittest discover has no exclude option (`-p` is include-only; `[!r]` would also exclude test_reload.py).
Chosen: env guard `BIND_REPEAT_RELEASE_INNER=1` added to the inner subprocess env; the inner-context instance of the
test becomes the recursion terminus (asserts it runs inside the clone root, reports `ok`, never `skipped`).
Rejected: deleting the module from the clone (not a fresh clone), explicit module lists (not discovery), `-p` tricks.

## Unknowns the implementer must measure and record here

- Full-suite wall time (so `SUITE_TIMEOUT` can be sized; set 1800 s initially).
- Exact `-v` per-test line format on Python 3.14 (use a tolerant `\b(test_[a-z0-9_]+)\.` token scan).

## External references

- unittest CLI / discover / exit status: https://docs.python.org/3/library/unittest.html#command-line-interface
- TestLoader.discover (top-level dir semantics): https://docs.python.org/3/library/unittest.html#unittest.TestLoader.discover
- TextTestRunner writes to stderr: https://docs.python.org/3/library/unittest.html#unittest.TextTestRunner
- shellcheck README (`-s`/`--shell` dialect, exit codes): https://github.com/koalaman/shellcheck/blob/main/README.md#user-guide
- shellcheck directives (disable): https://www.shellcheck.net/wiki/Ignore
- POSIX sh `-n` (noexec): https://pubs.opengroup.org/onlinepubs/9699919799/utilities/sh.html

## Measured (implementer, P1.M5.T1.S1)

- Inner-suite summary line (fresh `git clone` at `/tmp/bind-repeat release XXXXXX/fresh clone`, host tmux 3.8a,
  Python 3.14.10): `Ran 254 tests in 176.303s` (module-run measurement; manual clone runs: 165.343s / 172.427s).
- Outer `python3 -m unittest test_release` module run: `Ran 6 tests in 176.802s` (clone-suite test dominates).
- Full outer discovery from the root: `Ran 260 tests in 353.804s` (roughly 2× the plain suite, as predicted).
- `SUITE_TIMEOUT` kept at 1800 s (≈10× the measured 176 s inner wall time; a sane upper bound, not tight).
- The tolerant `\b(test_[a-z0-9_]+)\.` token scan works on the Python 3.14 verbose format (`test_x (test_mod.Class.test_x)`).

### Deviation note (sanctioned by measurement)

- The planned bare `assertNotIn("skipped", cp.stderr)` is impossible on this tree: legitimate test NAMES contain the
  substring (e.g. `test_an_occupied_candidate_slot_is_skipped_and_the_occupant_left_byte_for_byte`). Implemented as the
  result-token check `re.search(r"\.\.\. skipped\b", line)` per verbose line plus the exact-final-line `OK` clause.
  Verified red on a deliberate `@unittest.skip("probe")` injected into a manual clone's `test_key.py`
  (`FAILED (failures=1, skipped=6)` ≠ `OK`, six `... skipped` lines).

### Environment limits found while validating

- `unshare -n` (Level 4 offline proof) is not permitted on this host (container lacks the namespace privilege).
  The static no-network scan of `tests/` plus the green suite remain the offline evidence here.
- Pre-existing flake OUTSIDE this task's scope (not fixed, not touched): `test_input.StatusLineTableTests.
  test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit` asserts
  `elapsed >= REPEAT_MS/1000` and failed once with `0.59996… >= 0.6` (≈33 µs shave) during a full-suite run;
  it passed on all subsequent runs. The matrix item P1.M5.T2.S1 will hit this under load.
