---
name: "P1.M3.T4.S1 — POSIX entry script orchestration, output discipline, double-load guard"
description: "Make bind_repeat.tmux and scripts/bind-repeat.sh shippable: POSIX/shellcheck hygiene, exec bit, exactly one root *.tmux, zero stdout on success, errors on stderr AND display-message only when SOCKET is known, every tmux call through t(); prove double load -> one alias, empty HOME, spaces and the README recipes against the real scripts; add the README Installation recipes [Mode A]."
---

## Goal

**Feature Goal**: Turn the assembled `bind_repeat.tmux` (P1.M3.T1–T3) into the release artifact every P1.M4 test loads:
a `#!/bin/sh` program, executable in the index and on disk, the only root-level `*.tmux` of the checkout (TPM runs
every `$plugin_path*.tmux`), clean under `sh -n` and `shellcheck -s sh` together with `scripts/bind-repeat.sh`, that
prints **nothing** on stdout on success, refuses **before any tmux call** on stderr when there is no server context,
mirrors every later refusal to the message line through `display-message -l` (SOCKET known), and names the invoking
socket on **every** tmux call. Loading it twice or three times (TPM mimic, explicit `run-shell`, by hand; with or
without a declarations file) leaves **exactly one** `bind-repeat` alias at one slot; an empty or unset `HOME` changes
nothing; the README's two recipes, run literally from their documented paths, work against the real scripts.

**Deliverable**: CREATE `tests/test_packaging.py` (15 tests, 5 classes); MODIFY `bind_repeat.tmux` (two tiny edits:
a flow-map comment and `fail` → `gate_fail` on the one post-socket internal-error line); MODIFY `README.md` (add
`## Installation` with the PRD §2 recipes). Nothing else — no change to `scripts/bind-repeat.sh`,
`tests/brharness.py` (md5 `acbb3dbe685c8906cfe919110b13e748`), `tests/test_registration.py` (S3 edits it in
parallel), SPEC or PRD.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_packaging.py' -v` → `Ran 15 tests … OK`
three times in a row, zero skips; `shellcheck -s sh bind_repeat.tmux scripts/bind-repeat.sh` silent;
`git ls-files -s bind_repeat.tmux` → `100755`; full suite green; `ruff check tests/test_packaging.py` clean; every
Level 4 mutation fails a named test; `git status --porcelain | grep -v '^.. plan/'` shows ` M README.md`,
` M bind_repeat.tmux`, `?? tests/test_packaging.py` plus whatever S3 left uncommitted.

## User Persona

**Target User**: the implementing agent; then P1.M4.T1–T3 and P1.M4.T2.S1 ("Cold start via both recipes, nondefault
path with spaces") which load this exact artifact; P1.M5.T1.S1 ("fail-not-skip POSIX checks") which reuses the
hygiene tests; P1.M5.T3.S1 (README rewrite) which keeps the Installation recipes; and TPM users, for whom the entry
must be executable and silent.

**Use Case**: (1) A user declares the plugin with TPM and ALSO pastes the `run-shell` line: nothing is printed, one
alias exists, every declaration binds once. (2) A user runs the entry from a pane to debug: on success nothing, on
failure one `tmux-bind-repeat: …` line on stderr and the same text in the message line. (3) A user with an unusual
environment (no `HOME`, checkout under a path with spaces, `/bin/sh` = bash or dash) gets the same result.

**User Journey**: tmux.conf → TPM runner (or `run-shell '<entry>'`) → `/bin/sh` executes the file → dir/socket →
recursion guard → gate → scan → alias → readiness → optional file → exit 0 silently; or refusal → stderr + message
line → exit 1. The user never sees stdout output, a second alias, or a default-server call.

**Pain Points Addressed**: an entry TPM cannot execute (no exec bit) or executes twice (two `*.tmux`); a stray
stdout line in a user's status/pane; failures invisible under TPM (no mirror); bash-isms that only fail where
`/bin/sh` is not bash; README recipes that were never run as written.

## Why

- **Business value**: PRD §2 ("No Python, Bash, TPM or statusline required"), BR7 (idempotent reloads),
  BR9 ("No install-location assumptions … no persistent process"), PRD §6.2 ("Package the alias, diagnostic path and
  optional file loading"), §6.3 ("working README recipes"); SPEC §"Standalone implementation checklist" step 2
  ("Then add executable `bind_repeat.tmux` … Both scripts must pass `sh -n` and use no Bash extensions") and the
  isolated-test row "Empty config; manual and TPM-like load, path with spaces … reload three times without duplicate
  aliases. BR1, BR7, BR9"; architecture `external_deps.md` TPM section (exactly one root `*.tmux`, executable,
  `#!/bin/sh`; errors duplicated via `display-message`; TPM discards all output).
- **Integration**: consumes the landed entry (P1.M3.T1.S1 dir/socket/`t()`, T1.S2 `gate_fail`, T2.S1–S4 scan/slot/
  ready, T3.S1–S2 `load_file` + recursion guard), the adapter (P1.M2), and the harness loaders (P1.M1.T1.S4:
  `Workspace.checkout()`, `Server.load_entrypoint`, `TPM_MIMIC`). Produces the artifact P1.M4 tests load and the
  POSIX checks P1.M5.T1.S1 wires into its single-command gate. S3 (parallel) adds `ProductCase`/`FileFailureTests` to
  `test_registration.py` and README troubleshooting rows — this item does not touch either.
- **Problems solved**: nothing asserts the exec bit in the index, `sh -n`/shellcheck on the helper, absence of stdout,
  the "stderr AND display-message only when SOCKET is known" rule, HOME independence, or the double-load outcome on a
  real server; the README never showed the TPM recipe; one post-socket `fail` violates the mirror rule.

## What

1. **Input**: the tree after S3 (54 tests in `test_registration.py`; README with S3's three troubleshooting rows).
2. **Logic** (assembled flow, in file order): resolve dir/socket (`fail`, stderr only) → `t()`/`gate_fail` → recursion
   guard → capability gate → scan → classify → encode → write alias + record + ready → confirm → optional file.
   Rules: `#!/bin/sh` first line, executable, zero stdout on success, errors on stderr AND `display-message -l`
   (only when SOCKET is known), every tmux call through `t()`.
   | Proof | Behavior |
   | --- | --- |
   | Hygiene (static) | one root `*.tmux` in ROOT and in a checkout; `#!/bin/sh\n`; X_OK + index `100755`; `sh -n` ×2; `shellcheck -s sh` ×2; no bashisms in the helper; entry has no command-position `tmux` and exactly one `"$TMUX_BIN" -N -S "$SOCKET" "$@"`; helper's every `tmux` is `tmux -N -S "$SOCKET"` |
   | Output discipline | by hand: success (0, '', '') and every logged call starts `-N -S <socket>`, no `display-message`; `TMUX` unset (1, '', one line) and **no tmux call at all**; refusal with socket (1, '', line) and the logged `display-message -l` mirror; explicit recipe rc 0 silent / rc 1 with `'…' returned 1` on stdout only |
   | Loads | TPM mimic from the spaced checkout → one alias, ready 1, record = alias, binds nothing; mimic + explicit + by-hand with a declarations file → one alias at one slot, identical members; `HOME` unset and `''` → silent success; README recipes literally from `$HOME/.config/tmux/plugins/tmux-bind-repeat` and `$HOME/.tmux/plugins/tmux-bind-repeat` → one alias; README and PRD show the same three recipe lines |
3. **Output**: shippable `bind_repeat.tmux` + `scripts/bind-repeat.sh` for every P1.M4 test; `tests/test_packaging.py`.
4. **Docs**: Mode A — `README.md` gains `## Installation` (TPM and non-TPM recipes verbatim from PRD §2, "Choose one
   file-loading method, not both"). The "Design stage" banner and every other paragraph stay (P1.M5.T3.S1 rewrites).
5. **Out of scope**: message-line visibility with a real client (S3 `ProductCase`); racing initializers (`ReadyTests`);
   the shim-recorded argv of each stage (ContextTests/ScanTests/WriteTests); README rewrite, matrix, CHANGELOG
   (P1.M5); helper exec bit (the alias runs `sh '$HELPER'`; index `100644` is correct); reordering the recursion
   guard (it needs `t()`).

### Success Criteria

- [ ] `shellcheck -s sh` clean and `sh -n` clean on both scripts; entry is the only root `*.tmux`, `#!/bin/sh`,
      executable on disk and `100755` in the index (named tests)
- [ ] A successful load prints nothing on stdout or stderr, and every tmux call it made names `-N -S <socket>`
- [ ] No server context → one stderr line, rc 1, zero tmux calls (no `display-message` attempt)
- [ ] A refusal with a known socket → one stderr line, rc 1, empty stdout, and a logged `display-message -l` mirror
- [ ] TPM-like load from a checkout with spaces; double and triple load → exactly one alias at one slot, ready 1,
      declarations bound identically; `HOME` unset/empty → identical result
- [ ] README recipes run literally from their documented paths; README and PRD carry the same recipe lines;
      README says "Choose **one** file-loading method, not both"
- [ ] 15 tests, 0 skips, ×3 deterministic; ruff clean; harness untouched; `scripts/` untouched

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" —
Yes: every behavior below was probed against the landed product on real tmux 3.8a (`research/notes.md` T1–T10,
`research/probe_packaging.py`), the test module's helpers and assertions are given verbatim, the two product edits
are one-line, and the README text is verbatim from PRD §2.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- url: https://man.openbsd.org/tmux.1#run-shell
  why: run-shell without -b is synchronous and reports a non-zero job status to the issuing client as "'CMD' returned N"
       on the client's stdout (T-fact: explicit recipe rc 1 → "'<entry>' returned 1\n", stderr '')
  critical: the job's own stderr is dropped by tmux (only -E merges it): stdout/stderr of the entry are observable
            ONLY by running it by hand with TMUX set, never through run-shell
- url: https://man.openbsd.org/tmux.1#display-message
  why: -l prints the text in the message line, nothing on stdout; with no attached client it is silent and rc 0
  critical: that is why a mirror is harmless for output discipline and why no client is needed here (S3 proves the
            client side)
- url: https://github.com/tmux-plugins/tpm/blob/master/scripts/source_plugins.sh
  why: silently_source_all_tmux_files() globs "$plugin_path"*.tmux and runs "$tmux_file" >/dev/null 2>&1 — the
       entry must be executable and the only root *.tmux; the harness TPM_MIMIC (brharness.py 884–897) is the
       authoritative stand-in (no network needed)
  critical: TPM's own word splitting on paths with spaces is out of scope; the mimic passes the exact path as one
            argument ("assert effects, never rc or output")
- url: https://www.shellcheck.net/wiki/.ignore  (and `shellcheck --help`: -s sh, exit 0 = clean, 1 = findings)
  why: `shellcheck -s sh FILE...` parses as POSIX sh regardless of the shebang or the host's /bin/sh
  critical: on this host /bin/sh is BASH (T10), so `sh -n` proves nothing about POSIX; shellcheck is the gate and
            it is REQUIRED (missing binary = test failure, never a skip — SPEC line 13)

- file: bind_repeat.tmux               # 328 lines, index mode 100755 — TWO tiny edits only
  why: fail() ≈10 (stderr only, pre-socket); PLUGIN_DIR ≈17; TMUX parse ≈23–36; t() ≈38–41 (the ONLY invocation:
       "$TMUX_BIN" -N -S "$SOCKET" "$@"); gate_fail ≈47 (display-message -l, then fail); recursion guard ≈60;
       check_capabilities ≈65; scan_alias ≈88; the `case $ALIAS_STATE in none|owned|foreign|changed|ambiguous) ;;
       *) fail "internal error…"` block (the one post-socket `fail` → make it `gate_fail`); owned → ensure_ready
       (a second load writes nothing); load_file ≈286–327
  pattern: every server call is `t …`; every refusal after the socket is known goes through gate_fail
  gotcha: do NOT reorder the recursion guard before dir/socket (it calls t()); do NOT touch S2's load_file block

- file: scripts/bind-repeat.sh        # 9067 bytes, index 100644, NO edit; `#!/bin/sh`, set -u, one SC2034 disable
  why: five calls `tmux -N -S "$SOCKET" …` (show-options, bind-key ×2, list-keys ×2) — the static test's subject
  pattern: the helper has no t(): each call carries -N -S itself
  gotcha: "tmux" also appears in prose inside message strings ("tmux printed no message", "check that 'tmux list-keys
          …'") — strip string contents before matching (helper below)

- file: tests/brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT
  why: Workspace (86–176: root = mkdtemp under TMPDIR, home = <root>/home, env 119 — a whitelist with HOME/XDG_*,
       path(*parts) 127, write_declarations(lines, name=None) ≈145, checkout(name=None) 160 — copytree of REPO_ROOT
       with .git/.pi/plan/__pycache__/*.bin ignored, copy2 keeps exec bits, default name CHECKOUT_DIR contains
       spaces); Server(socket_path, env=, root=) 240, run(*args, check=True) 273 (returns CompletedProcess with
       text stdout/stderr; raises HarnessError on rc≠0 when check=True), start(conf_lines, pane_command) 317,
       stop() 411; load_entrypoint(recipe, checkout, declarations=None) 533–586 ('tpm': writes TPM_MIMIC to
       ws.path(TPM_FIXTURE), sets @plugin (+@bind-repeat-file), runs `run-shell "<mimic> <entry>"`; 'explicit':
       `run-shell '<entry>'` then a SEPARATE `source-file` when declarations given; returns dict with
       recipe/stdout/stderr/declarations); constants ENTRY_POINT="bind_repeat.tmux", TPM_FIXTURE="tpm_fixture.sh",
       PLUGIN_NAME="dabstractor/tmux-bind-repeat" (874–876); TPM_MIMIC (884–897)
  pattern: tests/ is not a package: `import brharness` works because discovery uses `-s tests`
  gotcha: load_entrypoint("explicit") raises on rc≠0 — for rc assertions call srv.run("run-shell", shlex.quote(entry), check=False)

- file: tests/test_registration.py     # S3 is appending to it in parallel — DO NOT EDIT; read EntryFileTests 174–242
  why: the existing BASHISMS regex and the by-hand style (`subprocess.run([SH, ENTRY], env=…, capture_output=True)`);
       SH and ROOT constants at lines 38–40
  pattern: docstrings cite the probed fact; helpers are small methods; ruff-clean; `python3 -B`
  gotcha: never %-format strings containing '${…}' or '#{'; never create tests/__init__.py

- file: README.md                     # banner line 3; "**Loading.**" paragraph; "## Public interface"; "## Troubleshooting"
  why: `## Installation` goes immediately BEFORE `## Public interface`; S3 appends rows to the Troubleshooting table
  pattern: PRD §2 recipes verbatim, fenced ```tmux blocks, backticks for commands
  gotcha: keep the banner and all paragraphs; the final rewrite is P1.M5.T3.S1

- file: PRD.md                         # §2 "First run, as it should appear in the release README" — the recipe text
  why: the README test asserts README.md and PRD.md carry the same three recipe lines
  section: h2.2 code blocks code.0 and code.1

- docfile: plan/001_fdc5bc2c748f/architecture/external_deps.md
  why: TPM section (lines 32–40): entry files executed as programs with output discarded; exactly one root *.tmux,
       executable, #!/bin/sh; errors duplicated via display-message
  section: "## TPM"

- docfile: plan/001_fdc5bc2c748f/P1M3T4S1/research/notes.md
  why: T1–T10 probed facts the tests rely on; decisions (new file, Mode A, two product edits)
  section: "Facts" and "Decisions"
```

### Current Codebase tree (repository root; tests run as uid 1000, PATH=/usr/bin:/bin, python3 -B)

```bash
.
├── bind_repeat.tmux            # 100755; the assembled entry (T1–T3 landed; S2's guard/load_file may be uncommitted)
├── README.md                   # "Design stage" banner; Loading paragraph; no TPM recipe yet; Troubleshooting table (S3: +3 rows)
├── PRD.md  SPEC.md             # read-only
├── scripts/bind-repeat.sh      # 100644; the adapter — unchanged
└── tests/
    ├── brharness.py            # md5 acbb3dbe685c8906cfe919110b13e748 — frozen
    ├── test_registration.py    # 49 → 54 tests (S3) — untouched by this item
    └── test_*.py               # adapter, client, control, dispatcher, fixtures, isolation, key, member, reload, server, table
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
.
├── bind_repeat.tmux            # M: +flow-map comment (after the header, before `set -u`); `fail` → `gate_fail` on the
│                               #    post-socket internal-error line. Nothing else.
├── README.md                   # M: +## Installation (before ## Public interface) — the PRD §2 recipes
└── tests/
    └── test_packaging.py       # A: hygiene (static), output discipline, loads/spaces/HOME/double load, README recipes
```

### Known Gotchas of our Codebase & Library Quirks

```python
# CRITICAL: /bin/sh is BASH on this host (T10): `sh -n` passes for bashisms. shellcheck -s sh is the POSIX gate and
#   must be a real test (missing shellcheck = FAILED with a clear message, never skip). Do NOT use `shellcheck -o all`:
#   it only adds style info (SC2250/SC2249) and would fail on the landed files.
# CRITICAL: the entry's stdout/stderr are unobservable through tmux (run-shell drops the job's stderr; TPM drops both).
#   Observe by running it by hand: TMUX="<socket>,<pid>,0" (pid from `display-message -p '#{pid}'`) and `[SH, entry]`.
# CRITICAL: tmux resolves "tmux" on PATH at call time (TMUX_BIN=tmux): a logging wrapper first on PATH sees every call
#   the entry makes — the only way to prove "-N -S SOCKET on every call" and "display-message attempted" without the
#   PATH shim of test_registration.py (which does not let a client attach and is S3's's business).
# CRITICAL: a second load from a DIFFERENT checkout path rewrites the owned alias in place (owned → stale value):
#   still one alias, but its value then names the last checkout's helper. Assert count==1 and record==alias, never a
#   fixed helper path, after the README-recipe test (T7/T8).
# CRITICAL: `list-keys -T NAME` of a missing table exits 1 → check=False. `show-options -sv NAME` of an unset option
#   exits 1 → check=False (or read with the helper below).
# CRITICAL: a default 3.8a server has tmux's own aliases at command-alias[1..5]; ours lands at a recorded slot — read
#   @_bind_repeat_slot, never assume an index.
# CRITICAL: the TPM mimic returns ('', '') ALWAYS and swallows rc: assert effects only. The explicit recipe is the
#   only path whose rc you can assert, via srv.run(..., check=False).
# GOTCHA: Workspace.checkout() refuses an existing destination: use distinct names per test (default name is fine —
#   one Workspace per test).
# GOTCHA: Level 4 mutations are reverted by an inverse edit / chmod / rm — never `git checkout`/`git stash` (S2's and
#   S3's work may be uncommitted in the tree).
# GOTCHA: never %-format Python strings containing '${…}' or '#{'; never create tests/__init__.py.
```

## Implementation Blueprint

### Data models and structure

No data model. One test module with this shape:

```text
tests/test_packaging.py
  module constants: SH, ROOT, REPO (= brharness.REPO_ROOT), ENTRY, HELPER, READY="@bind-repeat-ready", SLOT="@_bind_repeat_slot"
  code_outside_strings(text)              strips quoted contents and comments → code only
  COMMAND_TMUX, HELPER_TMUX               regexes for command-position "tmux"
  script(name)                            reads a repo script (UTF-8)
  ScriptHygieneTests(unittest.TestCase)   ×6  static: shebang, exec bit, index mode, one *.tmux, sh -n, shellcheck,
                                           bashisms, t()-only calls (entry), -N -S on every call (helper)
  RealServerCase(unittest.TestCase)       base: Workspace → Server (real tmux) → checkout (spaces) → tmux_env(), by_hand(),
                                           install_logger(), calls(), ours(), alias_at(), read(), explicit()
  OutputDisciplineTests(RealServerCase)  ×4  stdout/stderr/rc, every call -N -S, mirror when socket known, none without
  LoadTests(RealServerCase)               ×4  TPM mimic from spaces; double/triple load → one alias; HOME; README paths
  ReadmeRecipeTests(unittest.TestCase)    ×1  README/PRD recipe lines, "Choose one"
README.md
  ## Installation                         two ```tmux blocks + the choose-one sentence
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: MODIFY bind_repeat.tmux — the two edits
  - EDIT A: replace the line `*) fail "internal error: unexpected alias state '$ALIAS_STATE'" ;;` with
            `*) gate_fail "internal error: unexpected alias state '$ALIAS_STATE'" ;;`   (SOCKET is known there)
  - EDIT B: after the three header `#` lines and before `set -u`, insert the flow map:
            #   Flow: resolve plugin dir and invoking socket (fail: stderr only) -> t() / gate_fail (stderr + message line)
            #   -> recursion guard -> capability gate -> scan and classify the alias -> encode path, claim slot,
            #   write alias + record + readiness -> confirm by read-back -> optional declarations file. Exit 0, no output.
  - KEEP: every other line byte for byte (S2's block may be uncommitted)
  - VERIFY: sh -n bind_repeat.tmux && shellcheck -s sh bind_repeat.tmux

Task 2: CREATE tests/test_packaging.py — ScriptHygieneTests + helpers (verbatim below); run the class
  - `python3 -B -m unittest discover -s tests -p 'test_packaging.py' -k ScriptHygieneTests -v` → Ran 6 tests OK

Task 3: MODIFY README.md — ADD "## Installation" (exact text below) immediately before "## Public interface"

Task 4: CREATE (append) RealServerCase, OutputDisciplineTests, LoadTests, ReadmeRecipeTests in tests/test_packaging.py
  - FOLLOW pattern: S3's by_hand()/explicit_load() (documented in the S3 PRP) — reimplemented here, self-contained
  - DEPENDENCIES: Tasks 1–3
  - RUN: -k OutputDisciplineTests, -k LoadTests, -k ReadmeRecipeTests → 4 + 4 + 1 OK

Task 5: VALIDATE — whole file ×3, full suite, ruff, shellcheck, md5, mutations (Level 4), git status, git ls-files -s
```

### Implementation Patterns & Key Details

```python
# ---- tests/test_packaging.py ----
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
BASHISMS = re.compile(r"\[\[|\bfunction\b|\blocal\b|\bdeclare\b|&>|==\s|\$\{[A-Za-z_]+//|\$'|echo -e|\bread -a\b|\bselect\b")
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
        self.assertIsNone(BASHISMS.search(script(HELPER)), BASHISMS.search(script(HELPER)))
        self.assertTrue(script(HELPER).startswith("#!/bin/sh\n"))

    def test_the_entry_calls_tmux_only_through_t_with_the_invoking_socket(self):
        """Every server call goes through t(): no command-position "tmux" anywhere else (strings and comments
        removed), and t() is the one invocation with -N -S "$SOCKET" (the socket resolved from $TMUX)."""
        code = code_outside_strings(script(ENTRY))
        self.assertEqual(COMMAND_TMUX.findall(code), [])
        self.assertEqual(code.count('"$TMUX_BIN" -N -S "$SOCKET" "$@"'), 1)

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
        self.assertFalse([c for c in calls if "display-message" in c and "-l" in c], calls)   # no message line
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
        self.assertIn("display-message -l %s" % line, self.calls())   # the mirror, through t()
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
                cp = self.srv.run("run-shell", "'~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'", check=False)   # T7: tmux expands ~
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
```

```markdown
<!-- README.md: INSERT immediately before "## Public interface" -->

## Installation

tmux 3.8 or newer on Unix with `/bin/sh`. The plugin needs no Python, Bash, TPM or status line.

**With TPM:** declare the plugin **before** your existing TPM runner and keep only that one runner, where it is.
Install with your normal TPM chord (normally prefix + `I`), then reload the config. The file option is optional; it
lets TPM stay the last line. Use an absolute path after tmux expands `$HOME`.

```tmux
set -g @plugin 'dabstractor/tmux-bind-repeat'
set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"
# Later, as usual: run '~/.tmux/plugins/tpm/tpm'
```

**Without TPM:** clone the release into the path below, then load it synchronously. The `run-shell` line is also the
explicit-source alternative when you need precise ordering after other plugins. Choose **one** file-loading method,
not both — a second load is harmless (one alias), but there is no reason for two.

```tmux
run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'
source-file ~/.config/tmux/repeat-keys.conf
```
```

**Why this shape**: `code_outside_strings` exists because "tmux" is a word in many diagnostic strings and comments
(a bare regex would flag prose); stripping quoted contents leaves only what the shell can execute. `install_logger`
exists because tmux is resolved on PATH at call time (`TMUX_BIN=tmux`), so a wrapper first on PATH records every
server call the entry makes — proving `-N -S SOCKET` on all of them, the `display-message -l` mirror, and its absence
when `TMUX` is unset — without the registration suite's shim. `RealServerCase` is deliberately separate from S3's
`ProductCase` (different file, no client, parallel landing). `test_double_and_triple…` is the "double-load guard"
evidence: `owned` → `ensure_ready` writes nothing; the file is sourced again and `bind-key` is idempotent.

### Integration Points

```yaml
DATABASE: none
CONFIG: none (no option, no environment variable; the tests read @bind-repeat-ready, @_bind_repeat_slot, @_bind_repeat_alias)
ROUTES: none
DOCS:
  - add to: README.md, before "## Public interface"
  - pattern: "## Installation" with the PRD §2 recipes verbatim, "Choose **one** file-loading method, not both"
  - downstream: P1.M5.T3.S1 keeps the recipes in the rewrite; P1.M5.T1.S1 reuses ScriptHygieneTests for the gate;
                P1.M4.T2.S1 reuses the literal-recipe pattern for its cold starts
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
sh -n bind_repeat.tmux && sh -n scripts/bind-repeat.sh && echo syntax-ok
shellcheck -s sh bind_repeat.tmux scripts/bind-repeat.sh && echo shellcheck-ok        # Expected: both silent
ruff check tests/test_packaging.py                                                   # Expected: All checks passed!
python3 -B -c "import ast; ast.parse(open('tests/test_packaging.py').read())" && echo ast-ok
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_packaging.py' -k ScriptHygieneTests -v        # Ran 6 tests … OK
python3 -B -m unittest discover -s tests -p 'test_packaging.py' -k OutputDisciplineTests -v     # Ran 4 tests … OK
python3 -B -m unittest discover -s tests -p 'test_packaging.py' -k LoadTests -v                 # Ran 4 tests … OK
python3 -B -m unittest discover -s tests -p 'test_packaging.py' -k ReadmeRecipeTests -v         # Ran 1 test  … OK
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_packaging.py' 2>&1 | tail -3; done
# Expected: "Ran 15 tests" / "OK" three times; no "skipped", no "FAILED". On failure: fix the cause, never loosen.
```

### Level 3: Integration Testing (System Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -4     # the whole suite incl. S3's 54: OK
git ls-files -s bind_repeat.tmux                                           # 100755 …
git ls-files -s scripts/bind-repeat.sh                                     # 100644 …
md5sum tests/brharness.py                                                  # acbb3dbe685c8906cfe919110b13e748
git status --porcelain | grep -v '^.. plan/'                               # M README.md, M bind_repeat.tmux, ?? tests/test_packaging.py (+ S3's)
git diff --stat -- scripts tests/brharness.py tests/test_registration.py   # no change from THIS item
```

### Level 4: Creative & Domain-Specific Validation (mutations — each MUST fail a named test; revert by hand)

```bash
# M1  chmod -x bind_repeat.tmux          -> ScriptHygieneTests (shebang/exec bit) AND LoadTests (mimic cannot exec: no alias) fail   [chmod +x]
# M2  bind_repeat.tmux: add a line `tmux -V >/dev/null` after `check_capabilities` -> test_the_entry_calls_tmux_only_through_t… fails  [remove it]
# M3  bind_repeat.tmux gate_fail: comment out the `t display-message -l … || :` line
#                                        -> test_a_refusal_with_a_known_socket… fails on the missing mirror                            [restore]
# M4  scripts/bind-repeat.sh: drop `-N -S "$SOCKET"` from one call -> test_the_helper_names_the_socket… fails (6 calls, one bare)   [restore]
# M5  README.md: change the run-shell path to '…/tmux-bind-repeat/entry.tmux' -> ReadmeRecipeTests fails                               [restore]
# M6  touch extra.tmux                   -> test_entry_is_the_only_root_tmux_file… fails (ROOT and checkout)                           [rm extra.tmux]
# M7  bind_repeat.tmux: revert Edit A (gate_fail -> fail on the internal-error line) -> run shellcheck + the suite; then re-apply Edit A
python3 -B -m unittest discover -s tests -p 'test_packaging.py'
# Expected under each mutation: FAILED naming the test above; after the inverse edit: OK
```

## Final Validation Checklist

### Technical Validation

- [ ] All 4 validation levels completed; every mutation failed a named test and was reverted by hand
- [ ] `python3 -B -m unittest discover -s tests -p 'test_packaging.py' -v` → `Ran 15 tests … OK` ×3, zero skips
- [ ] Full suite green: `python3 -B -m unittest discover -s tests -p 'test_*.py'`
- [ ] `shellcheck -s sh bind_repeat.tmux scripts/bind-repeat.sh` silent; `sh -n` clean on both
- [ ] `ruff check tests/test_packaging.py` → `All checks passed!`; `md5sum tests/brharness.py` unchanged
- [ ] `git ls-files -s bind_repeat.tmux` → `100755`; `scripts/`, `tests/test_registration.py`, SPEC, PRD untouched

### Feature Validation

- [ ] All success criteria under "What" met, each by a named test
- [ ] Zero stdout everywhere; no-server refusal before any tmux call; refusal with a socket mirrored via `display-message -l`
- [ ] TPM-like load from a path with spaces; double/triple load → one alias at one slot, declarations identical; HOME-free
- [ ] README and PRD carry the same recipes; README runs literally from both documented paths

### Code Quality Validation

- [ ] Follows the suite's conventions (TestCase subclasses, small helpers, fact-citing docstrings, `python3 -B`)
- [ ] No new pattern where an existing one works (reuses `brharness.Workspace/Server/load_entrypoint/TPM_MIMIC`)
- [ ] Product edits are exactly the two lines; no new dependency; no `tests/__init__.py`

### Documentation & Deployment

- [ ] README `## Installation` verbatim; banner and other paragraphs untouched
- [ ] Result reports: `tests/test_packaging.py` holds the POSIX checks for P1.M5.T1.S1's gate; the literal-recipe pattern
      for P1.M4.T2.S1; `/bin/sh` = bash on this host (T10) for the P1.M5.T2.S1 matrix (run `shellcheck -s sh` and, if
      available, `dash -n` on another OS)

## Anti-Patterns to Avoid

- ❌ Don't assert rc or output of the TPM mimic — TPM swallows both (T5); the mimic proves effects only
- ❌ Don't try to observe the entry's stdout/stderr through `run-shell` — tmux drops the job's stderr; run it by hand
- ❌ Don't rely on `sh -n` as a POSIX proof — `/bin/sh` is bash here (T10); `shellcheck -s sh` is the gate, required
- ❌ Don't regex "tmux" over raw script text — it appears in prose; strip strings first (`code_outside_strings`)
- ❌ Don't assume an alias index or a helper path after a load from another checkout — owned aliases are rewritten in place
- ❌ Don't reorder the recursion guard before dir/socket resolution (it calls `t()`), and don't touch S2's `load_file`
- ❌ Don't edit `tests/test_registration.py` or `README.md`'s troubleshooting table — S3 owns them in parallel
- ❌ Don't make the helper executable "for symmetry" — the alias runs `sh '$HELPER'`; index `100644` is correct
- ❌ Don't revert mutations with `git checkout`/`git stash` — S2's and S3's work may be uncommitted

---

**Confidence Score**: 8/10 — every behavior was probed on the landed product with real tmux 3.8a
(`research/probe_packaging.py`, `research/notes.md` T1–T10), the test module is given in full, the product edits are
two lines, and the README text is PRD §2 verbatim. The remaining two points: `code_outside_strings`/`install_logger`
are new helpers the implementer must run (edge cases are traced in the notes, but a quoting surprise would need a
fix in the helper, not in the product), and a release tree without `.git` silently skips the index-mode assertion by
design.
