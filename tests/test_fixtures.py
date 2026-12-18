"""Fixture, snapshot and loader tests for tests/brharness.py (PRP P1.M1.T1.S4).

Pins the test-infrastructure contracts the later suites build on:
  * Workspace.write_declarations writes the declarations file exactly (UTF-8,
    one line each, trailing newline) and refuses anything that is not a
    single-line str, writing nothing on refusal.
  * Fixture.alpha_beta is the SPEC "Deterministic acceptance fixture" (alpha
    {a, b}, beta {d}, @trace markers A/B/D, prefix C-b, generous pinned
    intervals); Fixture.second_keymap is a deliberately unrelated keymap
    (prefix C-a, gamma {f, g}, delta {h}, root shortcut r -> R). Neither
    contains any PRD example name, so fixture data can never be confused with
    documented examples.
  * Server.snapshot is deterministic across fresh servers, isolated per
    section (keys / aliases / options) and sensitive to prefix, root-bind and
    command-alias changes; unknown sections are refused before any spawn.
  * Workspace.checkout copies the repository into "<workspace>/check out dir"
    (spaces on purpose, SPEC checklist 1) with modes preserved and
    .git/.pi/plan/__pycache__/*.bin excluded.
  * Server.load_entrypoint implements both README recipes against a checkout:
    "tpm" runs the entry through a workspace TPM mimic (output discarded,
    failures swallowed, @plugin/@bind-repeat-file set before the runner) and
    "explicit" runs it synchronously (stdout captured, exit status
    propagated) and sources the declarations as a SEPARATE parse — the PRD
    §2 property, with the inline negative control (fresh server fails with
    "unknown command", reload passes) encoded in ParseOrderTests.

Stub entry points live only inside a workspace checkout, never at the
repository root: TPM would execute every root-level *.tmux.
"""

import glob
import os
import shlex
import stat
import unittest
from unittest import mock

import brharness

STUB_TMUX = brharness.TMUX_BIN  # absolute: the workspace PATH is /usr/bin:/bin and BRHARNESS_TMUX may differ
STUB_SLOT, ARITY_SLOT = 81, 95  # default aliases end well below 80


def write_stub(checkout, body=""):
    """Stand-in entry point at <checkout>/bind_repeat.tmux (0755). Concatenation
    only — never %-formatting ('%%' would collapse ${TMUX%%,*})."""
    path = os.path.join(checkout, brharness.ENTRY_POINT)
    head = ('#!/bin/sh\n'
            '# brharness stand-in for the product entry point (valid until P1.M3 lands)\n'
            '[ -n "${TMUX:-}" ] || { echo "tmux-bind-repeat: no socket context" >&2; exit 1; }\n'
            'socket="${TMUX%%,*}"\n')
    with open(path, "w", encoding="utf-8") as stub:
        stub.write(head + body)
    os.chmod(path, 0o755)
    return path


def context_body():
    """Stub body recording the job context in server options; prints nothing; exits 0."""
    return "".join([
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_socket "$TMUX"\n',
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_cwd "$PWD"\n',
        'file=$(', STUB_TMUX, ' -N -S "$socket" show-options -gv @bind-repeat-file 2>/dev/null)\n',
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_file "$file"\n',
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_done 1\n',
    ])


def alias_body():
    """Stub body registering a fake alias usable by a SEPARATE source-file."""
    return STUB_TMUX + ' -N -S "$socket" set-option -s command-alias[%d] "stub-repeat=set-option -ag @trace S"\n' % STUB_SLOT


def option(srv, name):
    """Server option value; '' when unset (rc 1 'invalid option')."""
    return srv.run("show-options", "-gv", name, check=False).stdout.strip()


class DeclarationWriterTests(unittest.TestCase):
    """Workspace.write_declarations: exact bytes, or a refusal that writes nothing."""

    def test_write_declarations_creates_repeat_keys_conf_with_a_trailing_newline(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        lines = brharness.Fixture.alpha_beta().declarations
        path = ws.write_declarations(lines)
        self.assertEqual(path, ws.path(brharness.DECLARATIONS_FILE))
        self.assertTrue(os.path.isabs(path))
        with open(path, "rb") as written:
            self.assertEqual(written.read(), ("\n".join(lines) + "\n").encode("utf-8"))
        other = ws.write_declarations(["stub-repeat"], name="other.conf")
        self.assertEqual(other, ws.path("other.conf"))
        with open(other, "rb") as written:
            self.assertEqual(written.read(), b"stub-repeat\n")

    def test_write_declarations_refuses_non_string_and_multiline_lines_writing_nothing(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        for bad in ([b"x"], ["a\nb"], [None]):
            with self.assertRaises(brharness.HarnessError):
                ws.write_declarations(bad)
        self.assertNotIn(brharness.DECLARATIONS_FILE, os.listdir(ws.root))


class FixtureTests(unittest.TestCase):
    """Fixture data: the SPEC fixture verbatim, an unrelated second keymap,
    no PRD example names, pinned-yet-optional intervals, real-server validity."""

    def test_alpha_beta_is_the_spec_fixture(self):
        km = brharness.Fixture.alpha_beta()
        self.assertEqual(km.name, "alpha_beta")
        self.assertEqual(
            km.declarations,
            (
                "bind-repeat a alpha 'set-option -ag @trace A'",
                "bind-repeat b alpha 'set-option -ag @trace B'",
                "bind-repeat d beta 'set-option -ag @trace D'",
            ),
        )
        self.assertEqual(km.groups, {"alpha": "ab", "beta": "d"})
        self.assertEqual(km.prefix, b"\x02")
        self.assertEqual(
            km.conf_lines,
            ("set -g prefix C-b", "set -g initial-repeat-time 600", "set -g repeat-time 600"),
        )
        self.assertEqual(km.root, {})
        self.assertEqual(km.markers(), {"a": "A", "b": "B", "d": "D"})

    def test_second_keymap_is_unrelated_to_alpha_beta(self):
        km = brharness.Fixture.second_keymap()
        self.assertEqual(km.name, "second")
        self.assertEqual(km.groups, {"gamma": "fg", "delta": "h"})
        self.assertEqual(km.prefix, b"\x01")
        self.assertEqual(km.conf_lines[0], "set -g prefix C-a")
        self.assertEqual(km.conf_lines[-1], "bind-key -T root r set-option -ag @trace R")
        self.assertEqual(km.root, {"r": "R"})
        self.assertEqual(km.markers(), {"f": "F", "g": "G", "h": "H", "r": "R"})
        self.assertEqual(
            km.declarations,
            (
                "bind-repeat f gamma 'set-option -ag @trace F'",
                "bind-repeat g gamma 'set-option -ag @trace G'",
                "bind-repeat h delta 'set-option -ag @trace H'",
            ),
        )
        self.assertEqual(km.table_of("f"), "gamma")
        self.assertEqual(km.table_of("h"), "delta")
        self.assertEqual(km.table_of("r"), "root")
        self.assertEqual(km.table_of("z"), "")

    def test_fixtures_use_no_prd_example_names(self):
        forbidden = ("Left", "Right", "resize", "swap", "layout", "M-n", "M-p", ",", ".")
        alpha, second = brharness.Fixture.alpha_beta(), brharness.Fixture.second_keymap()
        for km in (alpha, second):
            for line in km.declarations + km.conf_lines:
                for token in forbidden:
                    self.assertNotIn(token, line, (km.name, line, token))
            for line in km.declarations:
                self.assertEqual(line.count("bind-repeat"), 1, line)
        self.assertEqual(set(alpha.groups) & set(second.groups), set())
        alpha_keys = set("".join(alpha.groups.values()))
        second_keys = set("".join(second.groups.values()))
        self.assertFalse(alpha_keys & second_keys)
        self.assertFalse(set(alpha.markers().values()) & set(second.markers().values()))

    def test_fixture_intervals_are_pinned_and_optional(self):
        pinned = brharness.Fixture.alpha_beta(repeat_ms=0)
        self.assertEqual(
            pinned.conf_lines,
            ("set -g prefix C-b", "set -g initial-repeat-time 0", "set -g repeat-time 0"),
        )
        initial_only = brharness.Fixture.alpha_beta(repeat_ms=None, initial_ms=250)
        self.assertEqual(
            initial_only.conf_lines,
            ("set -g prefix C-b", "set -g initial-repeat-time 250"),
        )
        defaults = brharness.Fixture.second_keymap()
        self.assertEqual(defaults.repeat_ms, 600)
        self.assertEqual(defaults.initial_ms, 600)
        tmux_defaults = brharness.Fixture.second_keymap(repeat_ms=None)
        self.assertEqual(
            tmux_defaults.conf_lines,
            ("set -g prefix C-a", "bind-key -T root r set-option -ag @trace R"),
        )

    def test_fixture_conf_lines_are_accepted_by_a_real_server(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start(brharness.Fixture.second_keymap().conf_lines, "sleep 60")
        self.assertEqual(option(srv, "prefix"), "C-a")
        self.assertEqual(option(srv, "repeat-time"), "600")
        # list-keys prints every table (the root table alone has ~30 default mouse
        # binds); pin the one root line whose KEY is r, column-aligned but splittable.
        rows = [ln.split() for ln in srv.run("list-keys").stdout.splitlines()]
        self.assertEqual(
            [parts for parts in rows if parts[:4] == ["bind-key", "-T", "root", "r"]],
            [["bind-key", "-T", "root", "r", "set-option", "-ag", "@trace", "R"]],
        )
        other = brharness.Server(ws.path("a.sock"), env=ws.env, root=ws.root)
        self.addCleanup(other.stop)
        other.start(brharness.Fixture.alpha_beta().conf_lines, "sleep 60")
        self.assertEqual(option(other, "prefix"), "C-b")
        self.assertEqual(option(other, "repeat-time"), "600")

    def test_fixture_declarations_are_valid_tmux_syntax_with_three_arguments(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        log = ws.path("decl.log")
        srv.run(
            "set-option", "-s", "command-alias[%d]" % ARITY_SLOT,
            # Synchronous run-shell (no -b): source-file waits per line, so the
            # appended log is ordered; -b jobs race and arrive in any order.
            "bind-repeat=run-shell " + shlex.quote('echo "#{1}|#{2}|#{3}|#{q:3}" >> ' + log),
        )
        srv.run("source-file", ws.write_declarations(brharness.Fixture.alpha_beta().declarations))
        expected = (
            "a|alpha|set-option -ag @trace A|set-option\\ -ag\\ @trace\\ A\n"
            "b|alpha|set-option -ag @trace B|set-option\\ -ag\\ @trace\\ B\n"
            "d|beta|set-option -ag @trace D|set-option\\ -ag\\ @trace\\ D\n"
        )
        with open(log, encoding="utf-8") as recorded:
            self.assertEqual(recorded.read(), expected)


class SnapshotTests(unittest.TestCase):
    """Server.snapshot: deterministic, section-isolated, sensitive, fail-closed."""

    def test_snapshot_is_deterministic_across_fresh_servers(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        srv2 = brharness.Server(ws.path("t.sock"), env=ws.env, root=ws.root)
        self.addCleanup(srv2.stop)
        srv2.start([], "sleep 60")
        snap = srv.snapshot()
        self.assertEqual(snap, srv2.snapshot())
        self.assertTrue(snap.startswith(b"# list-keys\n"))
        self.assertIn(b"# show-options -s command-alias\n", snap)
        self.assertIn(b"# show-options -g\n", snap)

    def test_snapshot_sections_are_isolated_bytes(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        keys = srv.snapshot("keys")
        self.assertEqual(keys, b"# list-keys\n" + srv.run("list-keys").stdout.encode("utf-8"))
        self.assertEqual(srv.snapshot("keys", "options"), keys + srv.snapshot("options"))
        keys0, opts0, alias0 = srv.snapshot("keys"), srv.snapshot("options"), srv.snapshot("aliases")
        srv.run("set-option", "-g", "prefix", "C-a")
        self.assertEqual(srv.snapshot("keys"), keys0)
        self.assertNotEqual(srv.snapshot("options"), opts0)
        opts1, keys1 = srv.snapshot("options"), srv.snapshot("keys")
        srv.run("bind-key", "-T", "root", "r", "set-option", "-ag", "@trace", "R")
        self.assertEqual(srv.snapshot("options"), opts1)
        self.assertNotEqual(srv.snapshot("keys"), keys1)
        keys2, opts2, alias1 = srv.snapshot("keys"), srv.snapshot("options"), srv.snapshot("aliases")
        srv.run("set-option", "-s", "command-alias[90]", "x=y")
        self.assertEqual(srv.snapshot("keys"), keys2)
        self.assertEqual(srv.snapshot("options"), opts2)
        self.assertNotEqual(srv.snapshot("aliases"), alias1)

    def test_snapshot_refuses_unknown_sections_without_spawning(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        with mock.patch("brharness.subprocess.run") as spawn:
            with self.assertRaises(brharness.HarnessError):
                srv.snapshot("bogus")
            spawn.assert_not_called()

    def test_fresh_server_snapshot_has_no_fixture_or_product_names(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        snap = srv.snapshot()
        for token in ("alpha", "beta", "gamma", "delta", "bind-repeat", "@trace", "stub",
                      "bind-repeat-file"):
            self.assertNotIn(token.encode("utf-8"), snap, token)


class CheckoutTests(unittest.TestCase):
    """Workspace.checkout: spaced-path copy with modes, exclusions and refusal."""

    def test_checkout_copies_the_repo_into_a_path_with_spaces_and_preserves_modes(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        ck = ws.checkout()
        self.assertEqual(ck, ws.path(brharness.CHECKOUT_DIR))
        self.assertTrue(os.path.isdir(os.path.join(ck, "tests")))
        origin = os.path.join(str(brharness.REPO_ROOT), "tests", "brharness.py")
        copied = os.path.join(ck, "tests", "brharness.py")
        self.assertEqual(
            stat.S_IMODE(os.stat(origin).st_mode), stat.S_IMODE(os.stat(copied).st_mode)
        )
        for excluded in (".git", "plan", ".pi"):
            self.assertFalse(os.path.exists(os.path.join(ck, excluded)), excluded)
        binaries = []
        for dirpath, dirnames, filenames in os.walk(ck):
            self.assertNotIn(os.path.basename(dirpath), (".git", ".pi", "plan", "__pycache__"))
            binaries.extend(name for name in filenames if name.endswith(".bin"))
        self.assertEqual(binaries, [])
        self.assertEqual(
            os.path.exists(os.path.join(ck, brharness.ENTRY_POINT)),
            os.path.exists(os.path.join(str(brharness.REPO_ROOT), brharness.ENTRY_POINT)),
        )

    def test_checkout_refuses_an_existing_destination(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        ws.checkout()
        with self.assertRaises(brharness.HarnessError) as cm:
            ws.checkout()
        self.assertIn("already exists", str(cm.exception))


class LoaderTests(unittest.TestCase):
    """Server.load_entrypoint: both README recipes against workspace stubs."""

    def test_load_entrypoint_refuses_bad_input_before_any_spawn(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        with mock.patch("brharness.subprocess.run") as spawn:
            with self.assertRaises(brharness.HarnessError) as cm:
                srv.load_entrypoint("bogus", ck)
            self.assertIn("recipe", str(cm.exception))
            with self.assertRaises(brharness.HarnessError):
                srv.load_entrypoint("explicit", ws.path("no such dir"))
            with self.assertRaises(brharness.HarnessError) as cm:
                srv.load_entrypoint("explicit", ws.root)  # a directory without an entry point
            self.assertIn(os.path.join(ws.root, brharness.ENTRY_POINT), str(cm.exception))
            write_stub(ck)
            with self.assertRaises(brharness.HarnessError):
                srv.load_entrypoint("explicit", ck, declarations=ws.path("missing.conf"))
            spawn.assert_not_called()

    def test_tpm_recipe_executes_the_entry_point_through_the_mimic_with_output_discarded(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        write_stub(ck, context_body() + "echo STUB-STDOUT\n")
        r = srv.load_entrypoint("tpm", ck)
        self.assertEqual(r["recipe"], "tpm")
        self.assertEqual(r["runner"], ws.path(brharness.TPM_FIXTURE))
        self.assertTrue(os.access(r["runner"], os.X_OK))
        with open(r["runner"], encoding="utf-8") as mimic:
            self.assertIn(">/dev/null 2>&1", mimic.read())
        self.assertEqual(r["stdout"], "")
        self.assertEqual(option(srv, "@plugin"), brharness.PLUGIN_NAME)
        self.assertTrue(option(srv, "@stub_socket").startswith(ws.socket_path + ","))
        self.assertEqual(option(srv, "@stub_cwd"), ws.root)
        self.assertEqual(option(srv, "@stub_done"), "1")

    def test_explicit_recipe_runs_the_entry_point_synchronously_and_surfaces_stdout(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        write_stub(ck, context_body() + "echo STUB-STDOUT\n")
        r = srv.load_entrypoint("explicit", ck)
        self.assertIn("STUB-STDOUT", r["stdout"])
        self.assertIsNone(r["runner"])
        self.assertEqual(option(srv, "@stub_done"), "1")  # synchronous: set when the call returned
        self.assertEqual(option(srv, "@plugin"), "")  # the explicit recipe sets no @plugin

    def test_explicit_recipe_propagates_a_failing_entry_point_tpm_swallows_it(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        write_stub(ck, "exit 3\n")
        with self.assertRaises(brharness.HarnessError) as cm:
            srv.load_entrypoint("explicit", ck)
        self.assertIn("exited 3", str(cm.exception))
        fresh = brharness.Server(ws.path("t2.sock"), env=ws.env, root=ws.root)
        self.addCleanup(fresh.stop)
        fresh.start([], "sleep 60")
        fresh.load_entrypoint("tpm", ck)  # swallowed: no exception
        self.assertEqual(option(fresh, "@stub_done"), "")

    def test_non_executable_entry_point_is_a_refusal_under_explicit_and_a_silent_no_op_under_tpm(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        entry = write_stub(ck, context_body())
        os.chmod(entry, 0o644)
        with self.assertRaises(brharness.HarnessError) as cm:
            srv.load_entrypoint("explicit", ck)
        self.assertIn("exited 126", str(cm.exception))
        srv.load_entrypoint("tpm", ck)  # silent no-op: the mimic swallows the 126
        self.assertEqual(option(srv, "@stub_done"), "")
        os.chmod(entry, 0o755)
        srv.load_entrypoint("explicit", ck)
        self.assertEqual(option(srv, "@stub_done"), "1")

    def test_tpm_recipe_sets_the_file_option_before_running_the_mimic(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        write_stub(ck, context_body())
        declarations = ws.write_declarations(["# none"])
        srv.load_entrypoint("tpm", ck, declarations=declarations)
        self.assertEqual(option(srv, "@bind-repeat-file"), declarations)
        self.assertEqual(option(srv, "@stub_file"), declarations)  # read DURING the run

    def test_explicit_recipe_with_declarations_sources_after_the_entry_point(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        write_stub(ck, alias_body())
        declarations = ws.write_declarations(["stub-repeat"])
        r = srv.load_entrypoint("explicit", ck, declarations=declarations)
        self.assertEqual(r["declarations"], declarations)
        self.assertEqual(option(srv, "@trace"), "S")


class ParseOrderTests(unittest.TestCase):
    """PRD §2 "Why not inline?": aliases expand at parse time, so the explicit
    recipe sources the declarations as a separate parse."""

    def test_separate_source_file_sees_an_alias_registered_by_the_entry_point(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        write_stub(ck, alias_body())
        declarations = ws.write_declarations(["stub-repeat"])
        srv.load_entrypoint("explicit", ck, declarations=declarations)
        self.assertEqual(option(srv, "@trace"), "S")

    def test_inline_declarations_fail_on_a_fresh_server_and_pass_on_reload(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        entry = write_stub(ck, alias_body())
        conf = ws.path("inline.conf")
        with open(conf, "w", encoding="utf-8") as inline:
            # tmux's conf parser strips ONE quoting level, so the checkout path with
            # spaces must be double-quoted for tmux and single-quoted for sh — the job
            # then receives the path as one word, exactly like the argv recipe does.
            inline.write("run-shell \"'" + entry + "'\"\nstub-repeat\n")
        cp = srv.run("source-file", conf, check=False)
        self.assertEqual(cp.returncode, 1)
        self.assertIn("unknown command: stub-repeat", cp.stdout)
        srv.load_entrypoint("explicit", ck)  # the alias exists for sure now
        cp = srv.run("source-file", conf, check=False)
        self.assertEqual(cp.returncode, 0)
        self.assertEqual(option(srv, "@trace"), "S")

    def test_stub_outside_the_workspace_is_never_written(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        ck = ws.checkout()
        stub = write_stub(ck, context_body())
        self.assertTrue(stub.startswith(ws.root))
        srv.load_entrypoint("explicit", ck)
        self.assertEqual(option(srv, "@stub_done"), "1")
        leaked = sorted(
            os.path.basename(p)
            for p in glob.glob(os.path.join(str(brharness.REPO_ROOT), "*.tmux"))
        )
        self.assertTrue(
            all(name == brharness.ENTRY_POINT for name in leaked),
            "a stub leaked into the repository root: %r" % (leaked,),
        )


if __name__ == "__main__":
    unittest.main()
