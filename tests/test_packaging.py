"""Packaging tests for the shippable entry point (PRP P1.M3.T4.S1): hygiene, output discipline, double load, README recipes."""
import os
import re
import shlex
import shutil
import stat
import subprocess
import unittest

import brharness

SH = "/bin/sh"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repository root
ENTRY = os.path.join(ROOT, brharness.ENTRY_POINT)
HELPER = os.path.join(ROOT, "scripts", "bind-repeat.sh")
READY = "@bind-repeat-ready"
SLOT = "@_bind_repeat_slot"
BASHISMS = re.compile(r"\[\[(?!:)|\bfunction\b|\blocal\b|\bdeclare\b|&>|==\s|\$\{[A-Za-z_]+//|\$'|echo -e|\bread -a\b|\bselect\b")
COMMAND_TMUX = re.compile(r"(?m)(?:^|[\s;&|(])tmux\b")       # a command-position "tmux" in code with strings removed


def script(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def code_outside_strings(text):
    """The script with every quoted string's CONTENT removed and # comments dropped: only what the shell could run as a
    command is left. '…' has no escapes; inside "…" a backslash escapes the next character; '#' starts a comment at line
    start or after whitespace and ; & | ( (POSIX: unquoted, preceded by blank/newline; the broader class is safe here)."""
    out, quote, i = [], "", 0
    while i < len(text):
        c = text[i]
        if quote == "'":
            if c == "'":
                quote = ""
        elif quote == '"':
            if c == "\\":
                i += 1
            elif c == '"':
                quote = ""
        elif c in "'\"":
            quote = c
            out.append(c)                            # keep the delimiter: a real $'…' still shows as $''
        elif c == "\\":
            i += 1                                   # an escaped character is neither a quote nor a comment
        elif c == "#" and (i == 0 or text[i - 1] in " \t\n;&|("):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue                                 # the newline is handled by the next iteration
        if quote == "" or c == "\n":
            out.append(c)
        i += 1
    return "".join(out)


class ScriptHygieneTests(unittest.TestCase):
    """Static hygiene of the two shipped scripts: what TPM and /bin/sh need before anything runs."""

    def test_entry_is_the_only_root_tmux_file_with_shebang_and_exec_bit(self):
        """TPM executes every root-level *.tmux (external_deps.md): exactly one may exist, with #!/bin/sh and the
        exec bit, in the repository AND in a checkout (copy2 keeps the bits)."""
        for base in (ROOT, self.checkout):
            self.assertEqual([os.path.basename(p) for p in __import__("glob").glob(os.path.join(base, "*.tmux"))],
                             [brharness.ENTRY_POINT])
            entry = os.path.join(base, brharness.ENTRY_POINT)
            with open(entry, "rb") as handle:
                self.assertEqual(handle.readline(), b"#!/bin/sh\n")
            self.assertEqual(stat.S_IMODE(os.stat(entry).st_mode) & 0o111, 0o111, oct(os.stat(entry).st_mode))

    def test_the_git_index_records_the_entry_executable(self):
        """A fresh clone must get the bit too: index mode 100755 (T9). Checked when the tree is a git checkout."""
        if not os.path.isdir(os.path.join(ROOT, ".git")):
            return                                    # a release tarball: the on-disk bit above is the proof
        out = subprocess.run(["git", "ls-files", "-s", brharness.ENTRY_POINT, "scripts/bind-repeat.sh"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.split()[0], "100755")

    def test_both_scripts_pass_sh_n_and_shellcheck_as_posix_sh(self):
        """SPEC checklist step 2. /bin/sh is bash on the matrix host (T10), so shellcheck -s sh is the POSIX proof;
        a missing shellcheck is a failure, not a skip (SPEC line 13)."""
        for path in (ENTRY, HELPER):
            cp = subprocess.run([SH, "-n", path], capture_output=True, text=True)
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""), path)
        if shutil.which("shellcheck") is None:
            self.fail("shellcheck is required for the release suite (apt install shellcheck); it is not optional")
        cp = subprocess.run(["shellcheck", "-s", "sh", ENTRY, HELPER], capture_output=True, text=True)
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))

    def test_the_helper_uses_no_bash_extensions(self):
        # code_outside_strings keeps delimiters and drops contents, so $' inside 'grep …$' cannot false-positive
        self.assertIsNone(BASHISMS.search(code_outside_strings(script(HELPER))), BASHISMS.search(script(HELPER)))
        self.assertTrue(script(HELPER).startswith("#!/bin/sh\n"))

    def test_the_entry_calls_tmux_only_through_t_with_the_invoking_socket(self):
        """Every server call goes through t(): no command-position "tmux" anywhere else (strings and comments
        removed), and t() is the one invocation with -N -S "$SOCKET" (the socket resolved from $TMUX)."""
        code = code_outside_strings(script(ENTRY))
        self.assertEqual(COMMAND_TMUX.findall(code), [])
        self.assertEqual(script(ENTRY).count('"$TMUX_BIN" -N -S "$SOCKET" "$@"'), 1)   # code_outside_strings strips the quoted contents

    def test_the_helper_names_the_socket_on_every_tmux_call(self):
        """The adapter has no t(): each of its five calls must be tmux -N -S "$SOCKET" … (never a default server)."""
        code = code_outside_strings(script(HELPER))
        self.assertEqual(re.findall(r"tmux(?! -N -S )", code), [])
        self.assertEqual(len(COMMAND_TMUX.findall(code)), 5)

    @classmethod
    def setUpClass(cls):
        ws = brharness.Workspace()
        cls.addClassCleanup(ws.close)
        cls.checkout = ws.checkout()


class RealServerCase(unittest.TestCase):
    """The real entry as a program against a real, owned server (no PATH shim, no client)."""

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        self.srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()                 # a path with spaces under a private root
        self.entry = os.path.join(self.checkout, brharness.ENTRY_POINT)

    def tmux_env(self, **changes):
        pid = self.srv.run("display-message", "-p", "#{pid}").stdout.strip()
        env = dict(self.ws.env, TMUX="%s,%s,0" % (self.ws.socket_path, pid))
        for key, value in changes.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return env

    def install_logger(self):
        """A tmux FIRST on the entry's PATH: logs its argv (one line per call) and execs the real binary."""
        bindir = self.ws.path("bin")
        os.makedirs(bindir)
        self.log = self.ws.path("tmux.log")
        with open(os.path.join(bindir, "tmux"), "w", encoding="utf-8") as handle:
            handle.write('#!/bin/sh\nprintf \'%%s\\n\' "$*" >> "%s"\nexec "%s" "$@"\n' % (self.log, shutil.which("tmux")))
        os.chmod(os.path.join(bindir, "tmux"), 0o755)
        return bindir

    def by_hand(self, env, logged=False):
        """The entry as a program with TMUX set, as from a tmux pane: rc, stdout, stderr are all observable here."""
        if logged:
            env = dict(env, PATH="%s:/usr/bin:/bin" % self.install_logger())
        return subprocess.run([SH, self.entry], env=env, capture_output=True, text=True, timeout=30)

    def calls(self):
        with open(self.log, encoding="utf-8") as handle:
            return handle.read().splitlines()

    def explicit(self, env=None):
        """The README's run-shell '<entry>' from the CLI: rc becomes the client's, its report goes to stdout."""
        if env is None:
            return self.srv.run("run-shell", shlex.quote(self.entry), check=False)
        argv = [shutil.which("tmux"), "-N", "-S", self.ws.socket_path, "run-shell", shlex.quote(self.entry)]
        return subprocess.run(argv, env=env, capture_output=True, text=True, timeout=30)

    def read(self, name, flag="-sv"):
        return self.srv.run("show-options", flag, name, check=False).stdout.rstrip("\n")

    def ours(self):
        """Every array index whose alias is exactly bind-repeat (count them for the double-load proof)."""
        listing = self.srv.run("show-options", "-s", "command-alias").stdout
        indices = [int(n) for n in re.findall(r"^command-alias\[(\d+)\]", listing, re.M)]
        return [n for n in indices
                if self.srv.run("show-options", "-sv", "command-alias[%d]" % n, check=False).stdout.startswith("bind-repeat=")]

    def alias_at(self, slot):
        return self.srv.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n")

    def members(self, table):
        return self.srv.run("list-keys", "-1", "-r", "-T", table, check=False).stdout


class OutputDisciplineTests(RealServerCase):
    """Zero stdout on success; stderr only when SOCKET is unknown; stderr AND display-message when it is known."""

    def test_a_successful_load_prints_nothing_and_calls_only_the_invoking_server(self):
        cp = self.by_hand(self.tmux_env(), logged=True)             # T2
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))
        calls = self.calls()
        self.assertGreater(len(calls), 5)
        prefix = "-N -S %s " % self.ws.socket_path
        self.assertTrue(all(c.startswith(prefix) for c in calls), calls)
        # No display-message -l (the mirror) on a successful load. The flag is matched as a whole
        # space-separated word: a bare "-l" substring also matches ordinary socket paths (brharness-l…),
        # which flagged the harmless gate probe `display-message -p '#{q:pid}'` whenever the workspace's
        # mkdtemp suffix happened to start with 'l' (probed: flaky once per ~37 runs).
        self.assertFalse(
            [c for c in calls
             if "display-message" in c.split(" ") and "-l" in c.split(" ")],
            calls,
        )   # no message line
        self.assertEqual((len(self.ours()), self.read(READY), self.read(SLOT)), (1, "1", self.read(SLOT)))
        self.assertEqual(self.alias_at(self.read(SLOT)).count("bind-repeat="), 1)

    def test_without_a_server_context_it_fails_on_stderr_before_any_tmux_call(self):
        env = self.tmux_env(TMUX=None)
        cp = self.by_hand(env, logged=True)                         # T4
        self.assertEqual((cp.returncode, cp.stdout), (1, ""))
        self.assertEqual(cp.stderr, "tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-shell\n")
        self.assertFalse(os.path.exists(self.log))                  # not one tmux call, no display-message attempt

    def test_a_refusal_with_a_known_socket_goes_to_stderr_and_the_message_line(self):
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        cp = self.by_hand(self.tmux_env(), logged=True)
        self.assertEqual(cp.returncode, 1)
        self.assertEqual(cp.stdout, "")
        line = "tmux-bind-repeat: @bind-repeat-file is not a readable file: %s; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only" % missing
        self.assertEqual(cp.stderr, line + "\n")
        self.assertIn("display-message -l %s" % line, "\n".join(self.calls()))   # the mirror, through t() (the log carries the -N -S prefix)
        self.assertEqual((self.read(READY), len(self.ours())), ("1", 1))   # G1: the alias stays usable

    def test_the_explicit_recipe_exit_status_is_the_only_visible_output(self):
        cp = self.explicit()                                        # T6: rc 0, nothing on either stream
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))
        missing = self.ws.path("no-such-file.conf")
        self.srv.run("set-option", "-g", "@bind-repeat-file", missing)
        cp = self.explicit()                                        # rc 1; "'…' returned 1" on stdout, stderr dropped
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (1, "'%s' returned 1\n" % shlex.quote(self.entry), ""))


class LoadTests(RealServerCase):
    """BR1, BR7, BR9 against the real entry: TPM-like load, spaces, HOME, double load -> one alias."""

    def test_a_tpm_like_load_from_a_checkout_with_spaces_registers_one_alias_and_no_key(self):
        result = self.srv.load_entrypoint("tpm", self.checkout)     # executed by the mimic: output discarded
        self.assertEqual((result["recipe"], result["stdout"], result["stderr"]), ("tpm", "", ""))
        self.assertEqual(len(self.ours()), 1)
        self.assertEqual((self.read(READY), self.read("@_bind_repeat_alias")),
                         ("1", self.alias_at(self.read(SLOT))))
        self.assertIn("sh '%s'" % os.path.realpath(os.path.join(self.checkout, "scripts", "bind-repeat.sh")),
                      self.alias_at(self.read(SLOT)))              # the spaced path, single-quoted, intact
        for table in ("alpha", "beta"):
            self.assertEqual(self.srv.run("list-keys", "-T", table, check=False).stdout, "")   # BR1: binds nothing

    def test_double_and_triple_loads_leave_one_alias_and_identical_declarations(self):
        decl = self.ws.write_declarations(["bind-repeat Left alpha 'resize-pane -L 2'", "bind-repeat Right alpha 'resize-pane -R 2'"])
        self.srv.run("set-option", "-g", "@bind-repeat-file", decl)
        self.assertEqual(self.srv.load_entrypoint("tpm", self.checkout)["stdout"], "")    # TPM: first load
        first = (self.ours(), self.read(SLOT), self.read("@_bind_repeat_alias"), self.members("alpha"))
        self.assertEqual((len(first[0]), self.read(READY)), (1, "1"))
        self.assertEqual(self.explicit().returncode, 0)                                # run-shell too: second load
        self.assertEqual(self.by_hand(self.tmux_env()).returncode, 0)                  # by hand: third load
        self.assertEqual((self.ours(), self.read(SLOT), self.read("@_bind_repeat_alias"), self.members("alpha")), first)
        self.assertEqual(self.read(READY), "1")
        self.assertNotIn("bind-repeat=", self.srv.run("show-options", "-s", "command-alias").stdout.split("bind-repeat=")[0])
        self.assertEqual(self.srv.run("show-options", "-s", "command-alias").stdout.count("bind-repeat="), 1)

    def test_an_empty_or_unset_home_changes_nothing(self):
        for home in (None, ""):                                     # T3/T3b
            cp = self.by_hand(self.tmux_env(HOME=home))
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))
            cp = self.explicit(self.tmux_env(HOME=home))
            self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))
        self.assertEqual((len(self.ours()), self.read(READY)), (1, "1"))

    def test_the_readme_recipes_run_literally_from_their_documented_paths(self):
        for layout in (".config/tmux/plugins/tmux-bind-repeat", ".tmux/plugins/tmux-bind-repeat"):
            dst = os.path.join(self.ws.home, layout)
            os.makedirs(os.path.dirname(dst))
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", ".pi", "plan", "__pycache__", "*.bin"))
            if layout.startswith(".config"):
                # the README line, parsed exactly as tmux parses it from a conf: its lexer strips the quotes,
                # then /bin/sh expands the bare ~ (to ws.home, the server's HOME) — CLI-quoted '~' would not expand
                recipe = self.ws.path("recipe.conf")
                with open(recipe, "w", encoding="utf-8") as handle:
                    handle.write("run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'\n")
                cp = self.srv.run("source-file", recipe, check=False)   # T7
                self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))
                decl = self.ws.write_declarations(["bind-repeat Up alpha 'resize-pane -U 2'"])
                self.srv.run("source-file", decl)                  # the README's second line, as written
                self.assertIn("bind-key -r -T alpha Up", self.members("alpha"))
            else:
                self.srv.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
                runner = self.ws.path(brharness.TPM_FIXTURE)
                with open(runner, "w", encoding="utf-8") as mimic:
                    mimic.write(brharness.TPM_MIMIC)
                os.chmod(runner, 0o755)
                self.srv.run("run-shell", " ".join(shlex.quote(p) for p in (runner, os.path.join(dst, brharness.ENTRY_POINT))))   # T8
            self.assertEqual(len(self.ours()), 1)                  # one alias after each recipe, same server
            self.assertEqual(self.read("@_bind_repeat_alias"), self.alias_at(self.read(SLOT)))
            self.assertEqual(self.read(READY), "1")


class ReadmeRecipeTests(unittest.TestCase):
    """PRD §2 "as it should appear in the release README": the two recipes are in README.md, same as PRD.md."""

    LINES = ("set -g @plugin 'dabstractor/tmux-bind-repeat'",
             "set -g @bind-repeat-file \"$HOME/.config/tmux/repeat-keys.conf\"",
             "run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'",
             "source-file ~/.config/tmux/repeat-keys.conf")

    def test_the_readme_shows_both_recipes_as_in_the_prd(self):
        readme, prd = script(os.path.join(ROOT, "README.md")), script(os.path.join(ROOT, "PRD.md"))
        for line in self.LINES:
            self.assertIn(line, readme, line)
            self.assertIn(line, prd, line)
        self.assertIn("## Installation", readme)
        self.assertIn("Choose **one** file-loading method, not both", readme)
        self.assertIn("tmux 3.8", readme)


if __name__ == "__main__":
    unittest.main()
