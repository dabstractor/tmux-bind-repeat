"""Release hygiene gate (PRP P1.M5.T1.S1): the single command must come out green on a fresh clone at a path
containing a space, with the bare final line OK, and the shipped tree must prove it stays POSIX-clean,
interpreter-free, offline and single-*.tmux. Missing tooling FAILS the gate; it is never optional."""
import fnmatch
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import brharness

ROOT = str(brharness.REPO_ROOT)                           # pathlib.Path → str (brharness.py:83)
ENTRY = os.path.join(ROOT, brharness.ENTRY_POINT)         # bind_repeat.tmux (brharness.py:874)
HELPER = os.path.join(ROOT, "scripts", "bind-repeat.sh")
RUNTIME_SCRIPTS = (ENTRY, HELPER)
SH = "/bin/sh"                                            # the binary the product is run by; NOT $SHELL
SINGLE_COMMAND = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
INNER_GUARD = "BIND_REPEAT_RELEASE_INNER"                 # recursion guard for the clone-suite test
SUITE_TIMEOUT = 1800                                      # upper bound only; the measured wall time lands in the PRP notes
MIN_TESTS = 50                                            # sanity floor against an empty discovery (a false green)
# Optional interpreters the runtime must never name — word-boundary, comments included (zero matches today).
INTERPRETER = re.compile(r"\b(?:bc|jq|python[0-9.]*)\b")
# Network needles for a recursive walk of tests/ (this file included). Built by CONCATENATION so this module never
# contains a forbidden literal of its own (test_isolation.py:336-353 precedent).
NET_LITERALS = ("url" + "lib", "socket." + "AF_INET", "socket." + "create_connection")
NET_IMPORT = re.compile(r"(?m)^\s*(?:import|from)\s+ht" r"tp\b|\bht" r"tp\.(?:client|server)\b")


class ReleaseHygieneTests(unittest.TestCase):
    """Five fast, static checks on the working tree: no tmux server, well under five seconds in total."""

    def test_both_scripts_parse_under_posix_sh_n(self):
        for path in RUNTIME_SCRIPTS:
            cp = subprocess.run([SH, "-n", path], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), path)

    def test_shellcheck_is_present_and_reports_nothing_under_s_sh(self):
        # /bin/sh is bash on the matrix host, and .tmux is not an extension shellcheck knows: -s sh forces the
        # POSIX dialect regardless of shebang or extension. Any finding (info included) fails; no directives.
        if shutil.which("shellcheck") is None:
            self.fail("shellcheck is required for the release suite (apt install shellcheck); it is not optional")
        for path in RUNTIME_SCRIPTS:
            cp = subprocess.run(["shellcheck", "-s", "sh", path], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""),
                             "%s\n%s%s" % (path, cp.stdout, cp.stderr))

    def test_runtime_scripts_name_no_optional_interpreter(self):
        # Raw text, comments included — stricter than test_packaging's code_outside_strings, and intended.
        for path in RUNTIME_SCRIPTS:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            self.assertIsNone(INTERPRETER.search(text), "%s names %r" % (path, INTERPRETER.search(text)))

    def test_the_test_suite_imports_no_network_module(self):
        # import socket stays allowed (AF_UNIX is how the harness talks to tmux); the walk covers this file too.
        scanned = 0
        for dirpath, _, names in os.walk(os.path.join(ROOT, "tests")):
            for name in sorted(names):
                if not name.endswith(".py"):
                    continue
                path = os.path.join(dirpath, name)
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
                where = os.path.relpath(path, ROOT)
                for literal in NET_LITERALS:
                    self.assertNotIn(literal, text, where)
                self.assertIsNone(NET_IMPORT.search(text), where)
                scanned += 1
        self.assertGreaterEqual(scanned, 14, "an empty walk must not pass silently")

    def test_the_repository_root_holds_exactly_one_tmux_file(self):
        # A stray root-level *.tmux would be sourced by TPM.
        found = sorted(n for n in os.listdir(ROOT) if fnmatch.fnmatchcase(n, "*.tmux"))
        self.assertEqual(found, [brharness.ENTRY_POINT])
        self.assertEqual(found[0], brharness.ENTRY_POINT)


class FreshCloneSuiteTests(unittest.TestCase):
    """The one expensive test: a fresh clone at a path containing a space must run the single command green,
    discovering every test module, with the bare OK final line."""

    def test_the_single_command_on_a_fresh_clone_is_green_and_skips_nothing(self):
        # Recursion terminus: the inner run (guard set) IS the suite under test; it must merely prove it executes
        # inside the clone root, then return. Reported "ok", never skipped — the OUTER instance parses the summary.
        if os.environ.get(INNER_GUARD) == "1":
            self.assertTrue(os.path.isfile(os.path.join(os.getcwd(), "tests", "test_release.py")),
                            "inner run must execute inside the clone root")
            return
        base = tempfile.mkdtemp(prefix="bind-repeat release ")   # trailing space → the clone path contains a space
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        clone = os.path.join(base, "fresh clone")
        tarball = not os.path.isdir(os.path.join(ROOT, ".git"))
        if tarball:  # a tree without .git cannot be cloned; copy it instead (still a fresh independent tree)
            shutil.copytree(ROOT, clone, ignore=shutil.ignore_patterns(".git", "__pycache__", ".ruff_cache"))
        else:
            cp = subprocess.run(["git", "clone", "--quiet", ROOT, clone],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), cp.stderr)
        self.assertTrue(tarball or os.path.isdir(os.path.join(clone, ".git")), "expected a real git clone")
        self.assertTrue(os.access(os.path.join(clone, brharness.ENTRY_POINT), os.X_OK),
                        "git must preserve mode 100755 on the entry script")
        modules = {n[:-3] for n in os.listdir(os.path.join(clone, "tests")) if fnmatch.fnmatchcase(n, "test_*.py")}
        # Inherit os.environ verbatim (+ the guard): BRHARNESS_TMUX (P1.M5.T2 matrix) must reach the inner run.
        env = dict(os.environ, **{INNER_GUARD: "1"})
        cp = subprocess.run(SINGLE_COMMAND, cwd=clone, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=SUITE_TIMEOUT)
        # unittest writes every summary line to STDERR, never stdout.
        lines = cp.stderr.strip().splitlines()
        self.assertEqual(cp.returncode, 0, cp.stderr[-4000:])
        self.assertEqual(lines[-1], "OK", lines[-1])             # "OK (skipped=n)" and "FAILED (…)" both fail here
        # A real skip shows up as the per-test result token "... skipped 'reason'" (test NAMES may contain the
        # substring, so the bare word cannot be asserted absent).
        skipped_lines = [ln for ln in lines if re.search(r"\.\.\. skipped\b", ln)]
        self.assertEqual(skipped_lines, [], skipped_lines)
        ran = re.search(r"^Ran (\d+) tests? in [0-9.]+s$", cp.stderr, re.M)
        self.assertIsNotNone(ran, cp.stderr[-4000:])
        self.assertGreaterEqual(int(ran.group(1)), MIN_TESTS, cp.stderr[-4000:])
        seen = set(re.findall(r"\b(test_[a-z0-9_]+)\.", cp.stderr))
        self.assertTrue(modules <= seen, "not discovered: %s" % sorted(modules - seen))
        print(ran.group(0))                                      # measured count/time for the PRP notes file
