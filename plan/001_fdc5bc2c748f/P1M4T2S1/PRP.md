---
name: "P1.M4.T2.S1 — Cold start via both recipes, nondefault path with spaces, keymap snapshot"
description: |
  Appends the BR1 / BR7 / BR9 cold-start evidence to tests/test_registration.py as one suite, ColdStartTests
  (ProductCase), with three tests on the REAL product: (1) a register-only load through BOTH README recipes keeps
  every key binding, global option and hook byte for byte and adds exactly one `bind-repeat=` alias plus its
  ownership record; (2) a TPM-like load with @bind-repeat-file binds the two PRD §2 declarations (unquoted and
  quoted, through tmux's own parser) to the exact list-keys text and is byte-identical to the explicit recipe on a
  second server, and an unchanged reload moves nothing; (3) a checkout at a nested, spaced, nondefault path loads
  TPM-like with the README's own "$HOME/…" line and writes nothing under HOME or the XDG dirs (tree snapshots
  identical down to mode, size, mtime and content digest). Test infrastructure only — no product change.
---

## Goal

**Feature Goal**: Turn three PRD contract rows into executable cold-start evidence on the real product:
BR1 ("Registering the plugin alone binds nothing" — "Cold start via both loading recipes; inspect bindings"),
BR7 (unchanged reload idempotent; unrelated aliases, bindings, options and hooks preserved) and BR9 (no
install-location assumption, no configuration writes) — all through the two README recipes, TPM's contract
respected (the entry runs with output discarded and exit swallowed: assert effects, never rc/stdout).

**Deliverable**: `tests/test_registration.py` — `import hashlib` plus module constants, three small helpers
(`tree`, `added_removed`, `bind_repeat_aliases`) and one class `ColdStartTests(ProductCase)` with three tests,
appended as the last class before `if __name__ == "__main__":` (line 1384 today).

**Success Definition**: `PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_registration.ColdStartTests -v`
(from `tests/`) reports 3 tests OK, zero skips, three runs in a row; the whole module stays OK; each mutation in
Level 4 fails a named test; `ruff check tests/test_registration.py` is clean; `git status` shows only
`tests/test_registration.py` (plus this item's `research/`).

## User Persona

**Target User**: the release reviewer who must sign off BR1/BR7/BR9 ("Cold start via both loading recipes; inspect
bindings", "Cold start, three reloads, edit and collision fixtures", "Test nondefault path …") and the tmux user
who installs the plugin under TPM at an unusual path with an unusual `$HOME` and wants proof nothing else moved.

**Use Case**: A fresh tmux server loads the plugin — with TPM (`@plugin`, optional `@bind-repeat-file`, then the
TPM runner as the last line) or without it (`run-shell '<plugin>/bind_repeat.tmux'` then `source-file
repeat-keys.conf`) — and the user inspects `list-keys`, `show-options -s command-alias` and their home directory.

**User Journey**: start the server → `list-keys` shows only tmux's defaults → the plugin registers → `list-keys`
unchanged, one `bind-repeat=` alias appears → the declarations are parsed → `list-keys -T layout-repeat M-Up`
shows `previous-layout`, `-T move-repeat M-n` the quoted two-command string, `-T prefix M-Up` / `M-n` the
dispatchers → `~/.config/tmux/repeat-keys.conf` is read, never rewritten, nothing else appears under `$HOME`.

**Pain Points Addressed**: plugins that install "helper" bindings or options at registration, that rewrite the
declarations file or drop state under `~/.cache`, that only work from `~/.tmux/plugins/<name>`, or that bind
differently depending on whether TPM or `run-shell` loaded them.

## Why

- BR1, BR7 and BR9 are release-blocking rows whose evidence column names exactly these checks; P1.M4.T2 is the
  milestone that produces them and S1 is its cold-start slice (S2: invalid/adversarial input; S3: ownership paths,
  two servers, concurrency, trace).
- The existing `LoadTests` (shimmed tmux) prove the entry issues no `bind-key`; only the real server proves the
  keymap is byte-identical, which is what a user sees in `list-keys`.
- `@bind-repeat-file` exists so TPM can be the last line (external_deps.md, TPM section): the test must show the
  TPM-like load yields the same bindings as the explicit `source-file` recipe — that is the PRD §2 promise.

## What

- Register-only (no declarations): `snapshot("keys", "options")` and `show-hooks -g` are byte-identical before and
  after the load, through BOTH recipes; `show-options -s` gains exactly the alias line and the three ownership
  lines (`@_bind_repeat_alias`, `@_bind_repeat_slot`, `@bind-repeat-ready 1`) and loses nothing; exactly one
  command-alias entry named `bind-repeat`, at the recorded slot, equal to the entry's own ALIAS_VALUE; no
  `layout-repeat` table exists.
- TPM-like load with `@bind-repeat-file` (README order: `@plugin`, the file option, THEN the runner): the two PRD §2
  declarations — `bind-repeat M-Up layout-repeat previous-layout` (unquoted) and `bind-repeat M-n move-repeat
  'swap-window -t +1; select-window -t +1'` (quoted, one argument) — produce the exact `list-keys` text (R5) for
  the members AND the prefix dispatchers; `list-keys` is byte-identical to the explicit recipe's on a second
  server; a second unchanged TPM-like load leaves keys and aliases byte-identical (BR7).
- Nondefault nested spaced checkout + HOME: `@bind-repeat-file` set by tmux's config parser from the README's
  literal `"$HOME/.config/tmux/repeat-keys.conf"`; the TPM-like load binds everything, readiness is 1, the alias
  carries the deep checkout's helper path, and the HOME / XDG trees (kind, mode, size, mtime_ns, sha256) are
  identical before and after — no configuration write (BR9).

### Success Criteria

- [ ] `test_register_only_binds_nothing_through_both_recipes` passes for the explicit recipe on the suite's server
      and for the TPM recipe on a second server: keys, `-g` options, hooks identical; four added server-option
      lines and nothing removed; one `bind-repeat=` alias at the recorded slot; no repeat table.
- [ ] `test_tpm_like_load_with_the_file_option_binds_what_the_explicit_recipe_binds` passes: the four R5 lines on
      both servers, `snapshot("keys")` equal across servers, one alias each, unchanged reload byte-identical.
- [ ] `test_nondefault_spaced_checkout_loads_from_an_untouched_home` passes: the stored option is the absolute
      `$HOME` path; HOME holds exactly `.config`, `.config/tmux`, `.config/tmux/repeat-keys.conf`, `.tmux.conf`
      before AND after with identical tuples; XDG trees empty; member and dispatcher lines present; alias value
      from the deep checkout.
- [ ] No product, harness or other test file changes; no new dependency; no `tests/__init__.py`.
- [ ] Three consecutive green runs of the suite and one green run of the whole module; ruff clean.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the harness loaders and snapshot sections (names, semantics, line numbers), the `ProductCase` helpers reused
(every method with its exact behaviour), the measured `list-keys` text, the four server-option lines a load
writes, the `$HOME` expansion facts, the checkout-with-spaces path, the exact insertion point and the complete test
code are all below. Nothing from P1.M4.T1 (test_input.py) is needed: that file is being edited in parallel by
P1.M4.T1.S3 and this item does not touch it.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- url: https://man.openbsd.org/tmux.1#command-alias
  why: command-alias[] is a server-scoped ARRAY option; show-options -s command-alias prints 'command-alias[N] "name=value"'
  critical: the plugin's entry claims the lowest free slot (6 on a fresh 3.8a server; builtins hold 0..5) — read
    @_bind_repeat_slot, never hardcode the index (R2)
- url: https://man.openbsd.org/tmux.1#list-keys
  why: list-keys -T TABLE [KEY] prints 'bind-key [-r] -T TABLE KEY COMMAND' with \; for an embedded separator
  critical: text is the evidence (R5): the dispatcher line has TWO spaces after bind-key (empty -r column);
    'list-keys -T prefix M-Up' exits 0 even before any load because of the default binding (R4) — never assert rc
- url: https://man.openbsd.org/tmux.1#source-file
  why: source-file parses with tmux's configuration parser, which expands $HOME from the server's global environment
  critical: the CLI route (set-option -g @bind-repeat-file "$HOME/…") stores the value LITERALLY (R6, P1.M3.T3.S1
    P5) — reproduce the README line through source-file, never through Server.run
- url: https://man.openbsd.org/tmux.1#show-options
  why: -s prints server options tmux-quoted; -sv prints a raw value
  critical: compare -s output as whole lines; derive the alias expectation from -sv reads (R12) — never re-quote
- url: https://github.com/tmux-plugins/tpm/blob/master/scripts/source_plugins.sh
  why: silently_source_all_tmux_files EXECUTES every *.tmux entry with stdout/stderr discarded and swallows failures
  critical: the harness TPM_MIMIC reproduces exactly that; a TPM-like load is judged by effects only (R7)

- file: tests/test_registration.py
  why: the module to append to. ProductCase 1192–1296 (setUp starts the real server with 'sleep 60', makes the
       DEFAULT spaced checkout self.checkout, attaches a PTY client; helpers entry(), value() = ALIAS_VALUE for
       self.checkout, read(name, flag='-sv'), ready(), slot(), alias(), table(name), members(name),
       fixture(text, name='repeat-keys.conf') -> path, tpm_load(file=None) -> (stdout, stderr), explicit_load()
       -> CompletedProcess); module constants HELPER='scripts/bind-repeat.sh' (122), READY='@bind-repeat-ready'
       (143), alias_value(helper) (137); `if __name__ == "__main__": unittest.main()` at 1384–1385; imports 25–33
  pattern: long test names, docstrings citing BR rows and research facts, double quotes, default ruff rules only
  gotcha: a DIFFERENT ProductCase lives in tests/test_input.py (P1.M4.T1) — never import that one; the module
    imports `from test_adapter import AdapterCase`, so run it as `python3 -B tests/test_registration.py` from
    the root or `-m unittest test_registration…` from tests/ (no tests/__init__.py, never create one)

- file: tests/brharness.py
  why: FROZEN harness. Server.snapshot(*sections) 513–520 -> BYTES, '# <argv>' header + raw stdout per section;
       SNAPSHOT_SECTIONS 879–883: keys = list-keys, aliases = show-options -s command-alias, options =
       show-options -g. Server.load_entrypoint(recipe, checkout, *, declarations=None) 533–586: 'tpm' sets
       @plugin (and @bind-repeat-file BEFORE the runner when declarations is given), runs TPM_MIMIC (output
       discarded, failure swallowed); 'explicit' runs the entry via run-shell synchronously then sources the
       declarations as a SEPARATE run. Server.run(*args, check=True) 273 -> CompletedProcess (text). Server(socket,
       tmux_bin=None, *, env, root) 251; start(conf_lines, pane_command) 317; stop() idempotent. Workspace.checkout(name)
       160–176 copies REPO_ROOT to <root>/<name> (default 'check out dir', spaces on purpose; refuses an existing
       destination; copytree creates intermediate dirs). Workspace.home / xdg_config_home / xdg_data_home /
       xdg_runtime_dir (0o700) 96–101 are EMPTY on a fresh workspace; ws.path(*parts); ws.env (HOME=ws.home).
       CHECKOUT_DIR, TPM_FIXTURE, PLUGIN_NAME, RECIPES 873–877
  pattern: assert on effects: snapshot bytes, show-options lines, list-keys text
  gotcha: the server cannot be started twice (the pre-install snapshot needs it running: take it in the test,
    after seeding, before the load); one Workspace per test; checkout() refuses a second default checkout —
    a second checkout must use another name

- file: bind_repeat.tmux
  why: what a load writes — ALL server-scoped: set-option -s command-alias[N] "$ALIAS_VALUE" ; set-option -s
       @_bind_repeat_alias "$ALIAS_VALUE" ; set-option -s @_bind_repeat_slot N ; set-option -s @bind-repeat-ready 1
       (lines 244–247); ALIAS_VALUE 178 = bind-repeat=run-shell -E "sh '<realpath helper>' s#{q:socket_path}
       k#{q:1} t#{q:2} c#{q:3} x#{q:4}"; the guard @_bind_repeat_sourcing is -g and UNSET after the load (59–62,
       118–119 of the test module); no bind-key, no unbind, no global option written by the entry
  pattern: read-only — do not touch; the test asserts the entry's footprint is exactly these four lines (R3)
  gotcha: the alias value embeds the PHYSICAL path of the checkout's scripts/bind-repeat.sh — differs per checkout
    (default vs deep), identical across recipes from one checkout (R9)

- file: scripts/bind-repeat.sh
  why: the two bindings per declaration: `tmux -N -S SOCK bind-key -r -T TABLE -- KEY COMMAND` (113) and the prefix
       dispatcher `bind-key -T prefix -- KEY switch-client -T TABLE '\;' send-keys -K '\;' refresh-client` (129)
  pattern: neither embeds a path — hence list-keys is byte-identical across recipes and checkouts (R9)
  gotcha: list-keys prints the dispatcher as 'bind-key  -T prefix M-Up switch-client -T layout-repeat \; send-keys
    -K \; refresh-client' (two spaces, R5)

- file: plan/001_fdc5bc2c748f/P1M4T2S1/research/notes.md  (+ probe_cold_start.py, probe_cold_start.log)
  why: every measured fact R1–R12 the PRP cites (sections, counts, list-keys text, $HOME expansion, HOME tree)
  pattern: the probe is literally the three tests' sequence; re-run it (python3 -B from the root) if anything
    below seems off
  gotcha: the probe's 'alias (explicit)' line read command-alias[1] (a builtin) by mistake — the slot is 6; the
    log is otherwise authoritative

- docfile: plan/001_fdc5bc2c748f/architecture/external_deps.md
  why: TPM section (lines 32–40): TPM EXECUTES each entry file with output discarded; README recipe puts
       `set -g @plugin` before the runner; @bind-repeat-file exists so TPM can stay the last line
  section: "TPM (tmux-plugins/tpm, upstream master, fetched 2025-12)"

- docfile: plan/001_fdc5bc2c748f/prd_snapshot.md
  why: BR1/BR7/BR9 rows and §2 (the two recipes, the declarations file, "Use an absolute path after tmux expands
       $HOME", "Why not inline? … A separate parse is required")
  section: "3. Required behavior" table; "2. First run, as it should appear in the release README"
```

### Current Codebase tree (repository root; tests run as the current uid, PATH=/usr/bin:/bin, LANG=C, `python3 -B`)

```bash
.
├── bind_repeat.tmux            # product entry point (P1.M3) — read-only for this item
├── scripts/bind-repeat.sh      # config-time adapter (P1.M2) — read-only
├── README.md, PRD.md, SPEC.md  # human-owned / other items — read-only
└── tests/
    ├── brharness.py            # FROZEN harness (964 lines) — do not touch
    ├── test_input.py           # P1.M4.T1 (S3 appending in parallel) — do not touch
    ├── test_registration.py    # 1385 lines: shim suites 174–1191 | ProductCase 1192–1296 | FileFailureTests
    │                           #   1297–1366 | TroubleshootingTests 1367–1383 | main guard 1384
    ├── test_adapter.py, test_key.py, test_table.py, test_member.py, test_dispatcher.py, test_reload.py,
    │   test_packaging.py, test_control.py, test_isolation.py, test_server.py, test_client.py, test_fixtures.py
    └── (no tests/__init__.py — never create one)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
tests/test_registration.py   # MODIFIED: + import hashlib; + PRD_DECLARATIONS, MEMBER_LINES, DISPATCHER_LINES,
                              #   README_FILE_LINE, DEEP_CHECKOUT, OWN_OPTIONS; + tree(), added_removed(),
                              #   bind_repeat_aliases(); + class ColdStartTests(ProductCase) with 3 tests —
                              #   ALL appended as the last block before `if __name__ == "__main__":`
plan/001_fdc5bc2c748f/P1M4T2S1/research/   # notes.md, probe_cold_start.py, probe_cold_start.log (this research)
```

No new file outside `research/`. Siblings P1.M4.T2.S2/S3 will append their suites AFTER this block, before the
main guard — keep the block self-contained (no edits above `FileFailureTests`).

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL (R4): `list-keys -T prefix M-Up` exits 0 BEFORE any load (default binding swap-pane -U) and
#   `list-keys -T layout-repeat` exits 1 when the table does not exist — assert on TEXT / rc!=0 with check=False.
# CRITICAL (R5): the dispatcher line is 'bind-key  -T prefix M-Up …' with TWO spaces (no -r); embedded separators
#   are printed as backslash-semicolon: write them in Python as "\\;".
# CRITICAL (R6): Server.run("set-option", "-g", "@bind-repeat-file", '"$HOME/…"') stores the value LITERALLY. The
#   README line only expands through tmux's config parser: write the two README lines to a file and source-file it.
# CRITICAL (R2): the slot is 6 on a fresh 3.8a server but it is the LOWEST FREE index — read
#   show-options -sv @_bind_repeat_slot; never hardcode; builtins at 0..5 mean an unrelated alias must use a
#   higher index (9) or the plugin would skip it.
# CRITICAL (R3): the four lines a load adds to show-options -s are the plugin's WHOLE footprint; compare the
#   sorted leading words ('@_bind_repeat_alias', '@_bind_repeat_slot', '@bind-repeat-ready', 'command-alias[N]').
# CRITICAL (R12): show-options -s prints tmux-QUOTED values; -sv prints raw. Compare -s lines as text and raw
#   values with -sv; never re-quote or parse the quoted form.
# CRITICAL (R10): load_entrypoint("tpm", …) sets @plugin itself — seed @plugin BEFORE the pre-install snapshot so
#   the -g section is comparable; with declarations=None it leaves @bind-repeat-file alone (R7 route).
# CRITICAL (harness): the server starts ONCE (ProductCase.setUp) — the "pre-install" snapshot is taken in the test
#   after seeding and before the load; the server has a PTY client attached (harmless: bindings are global).
# CRITICAL (parallel S3 of P1.M4.T1): edits tests/test_input.py only — this item never touches that file.
# GOTCHA: Workspace.checkout() refuses an existing destination; the second checkout uses DEEP_CHECKOUT (nested,
#   spaced) — copytree creates "vendor plugins/release 1.0" itself.
# GOTCHA: tree() must include mode, size, mtime_ns AND a content digest: a create-then-delete bumps the parent
#   directory's mtime; a rewrite keeps size — the digest catches it.
# GOTCHA: ruff default rules (E4, E7, E9, F): unused imports/variables fail, long lines are fine; run python3 -B.
# GOTCHA: Level 4 mutations are temporary lines INSIDE the named test, removed by the inverse edit — never edit
#   product files, never git checkout/stash (siblings' work may be uncommitted).
```

## Implementation Blueprint

### Data models and structure

No ORM — module constants (exact expected text) and three helpers. Types: `snapshot()` is `bytes`; `Server.run`
stdout is `str`.

```python
PRD_DECLARATIONS = (   # PRD §2: one unquoted single command, one quoted two-command string (one argument)
    "bind-repeat M-Up layout-repeat previous-layout",
    "bind-repeat M-n move-repeat 'swap-window -t +1; select-window -t +1'",
)
MEMBER_LINES = (       # list-keys text, byte for byte (R5): the inner separator prints as backslash-semicolon
    "bind-key -r -T layout-repeat M-Up previous-layout\n",
    "bind-key -r -T move-repeat M-n swap-window -t +1 \\; select-window -t +1\n",
)
DISPATCHER_LINES = (   # TWO spaces after bind-key: the -r column is empty (R5)
    "bind-key  -T prefix M-Up switch-client -T layout-repeat \\; send-keys -K \\; refresh-client\n",
    "bind-key  -T prefix M-n switch-client -T move-repeat \\; send-keys -K \\; refresh-client\n",
)
README_FILE_LINE = '"$HOME/.config/tmux/repeat-keys.conf"'                        # README option value, quotes included
DEEP_CHECKOUT = os.path.join("vendor plugins", "release 1.0", "tmux-bind-repeat")  # nondefault, nested, spaced
OWN_OPTIONS = ("@_bind_repeat_alias", "@_bind_repeat_slot", READY)                # server options a load writes
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: MODIFY tests/test_registration.py — imports
  - ADD: import hashlib  (sorted between import glob and import os)
  - PRESERVE: every existing import, class and line order

Task 2: CREATE module constants + helpers — appended before `if __name__ == "__main__":`
  - IMPLEMENT: PRD_DECLARATIONS, MEMBER_LINES, DISPATCHER_LINES, README_FILE_LINE, DEEP_CHECKOUT, OWN_OPTIONS;
    tree(root) -> sorted [(relpath, kind, mode, size, mtime_ns, digest)] with the root's own stat first;
    added_removed(before, after) -> (lines only in after, lines only in before);
    bind_repeat_aliases(server) -> [(index, line)] for entries whose NAME is exactly bind-repeat
  - FOLLOW pattern: module helpers alias_value() / refusal() / read_log() (125–172): plain functions, one line docstring
  - NAMING: UPPER_CASE constants, snake_case functions, like the rest of the module
  - PLACEMENT: after TroubleshootingTests, before the main guard

Task 3: CREATE class ColdStartTests(ProductCase) — helpers + 3 tests (same block)
  - IMPLEMENT: second_server(); seed(server); server_options(server); assert_one_alias(server, value);
    assert_register_only_footprint(before, srv);
    test_register_only_binds_nothing_through_both_recipes;
    test_tpm_like_load_with_the_file_option_binds_what_the_explicit_recipe_binds;
    test_nondefault_spaced_checkout_loads_from_an_untouched_home
  - FOLLOW pattern: FileFailureTests (1297–1366) — ProductCase subclass, one docstring per test citing the BR rows
    and the R-facts, one observable per assertion
  - NAMING: test_<what is observed>, long like the module's
  - DEPENDENCIES: Tasks 1–2; reuses ProductCase.fixture/tpm_load/explicit_load/members/value and brharness loaders
  - PLACEMENT: last class in the module

Task 4: VALIDATE — Level 1–4 below; three consecutive green runs of the suite; the whole module once
```

### Implementation Patterns & Key Details

```python
# ---- tests/test_registration.py — APPENDED by P1.M4.T2.S1 (the block before `if __name__ == "__main__":`) -----


def tree(root):
    """The root's own stat, then (relative path, kind, mode, size, mtime_ns, content digest) of every entry under
    root, sorted: identical lists mean nothing was created, removed, rewritten or re-chmodded (BR9)."""
    info = os.lstat(root)
    out = [(".", "d", oct(info.st_mode & 0o7777), info.st_size, info.st_mtime_ns, "")]
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            path = os.path.join(dirpath, name)
            info = os.lstat(path)
            digest = ""
            if os.path.isfile(path):
                with open(path, "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()[:12]
            out.append((os.path.relpath(path, root), "d" if os.path.isdir(path) else "f",
                        oct(info.st_mode & 0o7777), info.st_size, info.st_mtime_ns, digest))
    return out


def added_removed(before, after):
    """(lines only in after, lines only in before) of two show-options texts, as tmux printed them."""
    return ([line for line in after.splitlines() if line not in before.splitlines()],
            [line for line in before.splitlines() if line not in after.splitlines()])


def bind_repeat_aliases(server):
    """[(index, line)] of command-alias entries whose name is exactly bind-repeat, in show-options -s order."""
    text = server.run("show-options", "-s", "command-alias").stdout
    return [(int(index), line)
            for line, index in re.findall(r'^(command-alias\[(\d+)\] "bind-repeat=.*)$', text, re.M)]


class ColdStartTests(ProductCase):
    """P1.M4.T2.S1: cold-start evidence for BR1 (registering binds nothing), BR7 (an unchanged reload moves
    nothing; unrelated aliases, bindings, options and hooks survive) and BR9 (no install-location assumption, no
    configuration write) on the REAL product through both README recipes. TPM's contract applies to the TPM-like
    loads: the entry runs with its output discarded and its exit swallowed, so every check is an effect on the
    server (research notes R1–R12)."""

    UNRELATED_ALIAS = ("9", '"nav=select-window -t"')       # a user's own alias at a free slot (builtins hold 0..5)
    UNRELATED_ROOT = ("bind-key", "-T", "root", "F1", "display-message", "root F1")
    UNRELATED_HOOK = ("set-hook", "-g", "alert-activity", "display-message activity")

    def second_server(self):
        """A second private server on another socket of the same workspace, started like setUp's; stopped before
        the workspace goes (R9)."""
        srv = brharness.Server(self.ws.path("second.sock"), env=self.ws.env, root=self.ws.root)
        self.addCleanup(srv.stop)
        srv.start([], "sleep 60")
        return srv

    def seed(self, server):
        """What a user's conf leaves on a fresh server: @plugin (the README line, before the runner), one alias,
        one root binding, one hook — all of which the plugin must leave byte for byte (BR7, R10)."""
        server.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
        server.run("set-option", "-s", "command-alias[%s]" % self.UNRELATED_ALIAS[0], self.UNRELATED_ALIAS[1])
        server.run(*self.UNRELATED_ROOT)
        server.run(*self.UNRELATED_HOOK)

    @staticmethod
    def server_options(server):
        return server.run("show-options", "-s").stdout

    def assert_one_alias(self, server, value):
        """Exactly one command-alias entry named bind-repeat, at the recorded slot, holding `value` (the entry as
        this checkout computes it); readiness is 1 (R2, R12)."""
        entries = bind_repeat_aliases(server)
        self.assertEqual(len(entries), 1, entries)
        slot = server.run("show-options", "-sv", "@_bind_repeat_slot").stdout.strip()
        self.assertEqual(entries[0][0], int(slot))
        self.assertEqual(server.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n"), value)
        self.assertEqual(server.run("show-options", "-sv", READY).stdout.strip(), "1")

    def assert_register_only_footprint(self, before, srv):
        """After a load WITHOUT declarations: keys, global options and hooks are byte-identical to `before`; the
        server options gained exactly the ownership lines and the alias line, all sharing one value, and lost
        nothing; no repeat table exists (R1, R3, R4)."""
        self.assertEqual(srv.snapshot("keys", "options"), before["snapshot"])
        self.assertEqual(srv.run("show-hooks", "-g").stdout, before["hooks"])
        added, removed = added_removed(before["server"], self.server_options(srv))
        self.assertEqual(removed, [])
        slot = srv.run("show-options", "-sv", "@_bind_repeat_slot").stdout.strip()
        self.assertEqual(sorted(line.split()[0] for line in added), sorted(OWN_OPTIONS + ("command-alias[%s]" % slot,)))
        record = srv.run("show-options", "-sv", "@_bind_repeat_alias").stdout.rstrip("\n")
        self.assertEqual(srv.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n"), record)
        self.assertNotEqual(srv.run("list-keys", "-T", "layout-repeat", check=False).returncode, 0)

    def test_register_only_binds_nothing_through_both_recipes(self):
        """BR1/BR7: a cold server that loads the entry WITHOUT declarations keeps every key binding, global option
        and hook byte for byte; the only additions are the alias and its ownership record; no repeat table exists —
        through run-shell (this server) and through the TPM mimic (a second server)."""
        self.seed(self.srv)
        first = {"snapshot": self.srv.snapshot("keys", "options"),
                 "hooks": self.srv.run("show-hooks", "-g").stdout,
                 "server": self.server_options(self.srv)}
        cp = self.explicit_load()                              # README recipe 2 without the source-file line
        self.assertEqual((cp.returncode, cp.stdout, cp.stderr), (0, "", ""))
        self.assert_register_only_footprint(first, self.srv)
        self.assert_one_alias(self.srv, self.value())
        second = self.second_server()
        self.seed(second)
        before = {"snapshot": second.snapshot("keys", "options"),
                  "hooks": second.run("show-hooks", "-g").stdout,
                  "server": self.server_options(second)}
        self.assertEqual(self.tpm_load(), ("", ""))           # README recipe 1 without @bind-repeat-file: effects only
        self.assert_register_only_footprint(before, second)
        self.assert_one_alias(second, self.value())

    def test_tpm_like_load_with_the_file_option_binds_what_the_explicit_recipe_binds(self):
        """BR1/BR7: through tmux's own parser, the unquoted single command and the quoted two-command string land as
        the member bindings below with their prefix dispatchers; the TPM-like recipe's list-keys output is byte
        identical to the explicit recipe's on a second server; an unchanged reload moves nothing (R5, R9)."""
        path = self.fixture("\n".join(PRD_DECLARATIONS) + "\n")
        self.tpm_load(path)                                   # @plugin, @bind-repeat-file, THEN the runner (README order)
        second = self.second_server()
        out = second.load_entrypoint("explicit", self.checkout, declarations=path)
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        for srv in (self.srv, second):
            self.assertEqual(srv.run("list-keys", "-T", "layout-repeat").stdout, MEMBER_LINES[0])
            self.assertEqual(srv.run("list-keys", "-T", "move-repeat").stdout, MEMBER_LINES[1])
            self.assertEqual(srv.run("list-keys", "-T", "prefix", "M-Up").stdout, DISPATCHER_LINES[0])
            self.assertEqual(srv.run("list-keys", "-T", "prefix", "M-n").stdout, DISPATCHER_LINES[1])
            self.assertEqual(srv.members("layout-repeat"), ["M-Up"])
            self.assertEqual(srv.members("move-repeat"), ["M-n"])
            self.assert_one_alias(srv, self.value())
        self.assertEqual(self.srv.snapshot("keys"), second.snapshot("keys"))   # byte-identical keymaps
        first = (self.srv.snapshot("keys"), self.srv.snapshot("aliases"))
        self.tpm_load(path)                                   # an unchanged reload (BR7): nothing moves
        self.assertEqual((self.srv.snapshot("keys"), self.srv.snapshot("aliases")), first)
        self.assertEqual(len(bind_repeat_aliases(self.srv)), 1)

    def test_nondefault_spaced_checkout_loads_from_an_untouched_home(self):
        """BR9: a checkout at a nested, spaced, nondefault path, loaded TPM-like with the README's own "$HOME/…"
        line (expanded by tmux's config parser), binds the declarations and writes nothing under HOME or the XDG
        directories — the trees are identical down to mode, size, mtime and digest (R6, R7, R8)."""
        deep = self.ws.checkout(DEEP_CHECKOUT)
        conf_dir = os.path.join(self.ws.home, ".config", "tmux")        # the README layout, under the pinned HOME
        os.makedirs(conf_dir)
        declarations = os.path.join(conf_dir, "repeat-keys.conf")
        with open(declarations, "w", encoding="utf-8") as handle:
            handle.write("\n".join(PRD_DECLARATIONS) + "\n")
        with open(os.path.join(self.ws.home, ".tmux.conf"), "w", encoding="utf-8") as handle:   # a user's conf: untouched
            handle.write("set -g status-position top\n")
        readme = self.ws.path("readme.conf")                  # the README's two lines, as a CONFIG file (R6)
        with open(readme, "w", encoding="utf-8") as handle:
            handle.write("set -g @plugin '%s'\nset -g @bind-repeat-file %s\n" % (brharness.PLUGIN_NAME, README_FILE_LINE))
        self.srv.run("source-file", readme)
        self.assertEqual(self.srv.run("show-options", "-gv", "@bind-repeat-file").stdout.strip(), declarations)
        roots = (self.ws.home, self.ws.xdg_config_home, self.ws.xdg_data_home, self.ws.xdg_runtime_dir)
        before = [tree(root) for root in roots]
        options = self.srv.snapshot("options")
        self.assertEqual(sorted(entry[0] for entry in before[0]),
                         sorted([".", ".config", ".tmux.conf", ".config/tmux", ".config/tmux/repeat-keys.conf"]))
        out = self.srv.load_entrypoint("tpm", deep)          # re-sets the same @plugin, then the runner (R10)
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        self.assertEqual([tree(root) for root in roots], before)        # BR9: no configuration write, anywhere
        self.assertEqual(self.srv.snapshot("options"), options)          # BR7: no global option written
        self.assert_one_alias(self.srv, alias_value(os.path.realpath(os.path.join(deep, HELPER))))
        self.assertEqual(self.srv.run("list-keys", "-T", "layout-repeat").stdout, MEMBER_LINES[0])
        self.assertEqual(self.srv.run("list-keys", "-T", "move-repeat").stdout, MEMBER_LINES[1])
        self.assertEqual(self.srv.run("list-keys", "-T", "prefix", "M-n").stdout, DISPATCHER_LINES[1])
        self.assertEqual(self.srv.run("show-options", "-gv", "@bind-repeat-file").stdout.strip(), declarations)
```

Sequence per test: fresh server (+ client) from `setUp` → seed / write fixtures → pre-install snapshot → ONE load
through the harness loader → post-install snapshot and text assertions → cleanup (client, server(s), workspace)
by `addCleanup`, LIFO. No sleeps, no PTY reads, no product edits.

### Integration Points

```yaml
SERVER (test fixtures only — never the product):
  - seed: "set-option -g @plugin dabstractor/tmux-bind-repeat", "set-option -s command-alias[9] \"nav=select-window -t\"",
          "bind-key -T root F1 display-message 'root F1'", "set-hook -g alert-activity 'display-message activity'"
  - readme.conf (workspace): "set -g @plugin 'dabstractor/tmux-bind-repeat'" + "set -g @bind-repeat-file \"$HOME/.config/tmux/repeat-keys.conf\""
  - declarations (workspace or $HOME/.config/tmux): the two PRD §2 lines

NO product, harness, migration, option or documentation change. No new env var, no new file outside research/.
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_registration.py            # default rules (E4, E7, E9, F): unused names fail; expected: clean
python3 -B -m py_compile tests/test_registration.py && echo compiled
# Expected: zero errors. If errors exist, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat/tests
PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_registration.ColdStartTests -v
# Expected: 3 tests — test_register_only_binds_nothing_through_both_recipes,
#           test_tpm_like_load_with_the_file_option_binds_what_the_explicit_recipe_binds,
#           test_nondefault_spaced_checkout_loads_from_an_untouched_home — "Ran 3 tests … OK", zero skips.
# Each test starts its own server(s): ≈ 10 s for the suite. Run it THREE times in a row — a pass that is not
# repeatable is a bug (most likely a hardcoded slot or an unsorted walk), not a pass.
```

### Level 3: Integration Testing (System Validation)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
PATH=/usr/bin:/bin LANG=C python3 -B tests/test_registration.py 2>&1 | tail -n 3
# Expected: "OK" with the module's previous test count + 3 (the shim suites and FileFailureTests stay green).

# The measured facts still hold on the current product (a regression shows here first):
PATH=/usr/bin:/bin LANG=C python3 -B plan/001_fdc5bc2c748f/P1M4T2S1/research/probe_cold_start.py | grep -E "identical|byte-identical|bind-repeat alias"
# Expected: list-keys order-identical=True, show-options -g order-identical=True, "hooks identical: True",
#           "HOME tree identical: True", "list-keys byte-identical to the TPM-like server: True".

# Every other module stays green (nothing here touches them):
for f in tests/test_*.py; do PATH=/usr/bin:/bin LANG=C python3 -B "$f" 2>&1 | tail -n 3 | head -n 1; done
# Expected: "OK" for every module (test_input.py belongs to P1.M4.T1 — if S3 is mid-edit, a failure there is
#           not this item's; report it, do not fix it).

# Frozen surfaces untouched:
git status --short tests/brharness.py scripts/ bind_repeat.tmux   # Expected: no output
```

### Level 4: Creative & Domain-Specific Validation (mutations — each MUST fail a named test)

```bash
# M1 — a plugin that "helps" with a root binding: inside test_register_only_…, right after cp = self.explicit_load(),
#      add   self.srv.run("bind-key", "-T", "root", "F2", "display-message", "x")
#      -> FAILS in assert_register_only_footprint at the snapshot equality. Remove the line.
# M2 — a plugin that drops state under HOME: inside test_nondefault_…, right after out = self.srv.load_entrypoint(...),
#      add   open(os.path.join(self.ws.home, ".cache"), "w").close()
#      -> FAILS at the tree equality (a new entry, and the HOME dir's own mtime_ns). Remove the line.
# M3 — a second alias entry: inside test_register_only_…, after the explicit load, add
#      self.srv.run("set-option", "-s", "command-alias[%d]" % (int(self.srv.slot()) + 1), self.value())
#      -> FAILS in assert_one_alias (len(entries) == 2) and in the sorted leading words. Remove the line.
# M4 — sanity, must still PASS: run test_tpm_like_… with the trailing self.tpm_load(path) duplicated once more
#      (three loads): the byte-identity and the single-entry assertions still hold (BR7). Restore the test.
# Each mutation is a temporary line INSIDE the named test, removed by the inverse edit; never touch product files.
```

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check tests/test_registration.py` clean; `python3 -B -m py_compile` OK
- [ ] `ColdStartTests` → "Ran 3 tests … OK", zero skips, three consecutive runs
- [ ] Whole module OK (`python3 -B tests/test_registration.py`); every other `tests/test_*.py` OK
- [ ] `git status --short` shows changes only in `tests/test_registration.py` (and this item's `research/`)

### Feature Validation

- [ ] Register-only: keys / `-g` options / hooks byte-identical through BOTH recipes; exactly the four server-option
      lines added, nothing removed; one `bind-repeat=` alias at the recorded slot; no repeat table
- [ ] TPM-like vs explicit: the four R5 `list-keys` lines on both servers; `list-keys` byte-identical across
      recipes; unchanged reload byte-identical (keys and aliases)
- [ ] Deep spaced checkout + HOME: option stored as the absolute `$HOME` path; HOME/XDG trees identical (mode,
      size, mtime_ns, digest); alias value from the deep checkout; readiness 1
- [ ] M1, M2 and M3 fail their named tests; M4 still passes

### Code Quality Validation

- [ ] Follows `FileFailureTests` style (ProductCase subclass, docstrings with BR rows and R-facts, long names)
- [ ] Block sits before `if __name__ == "__main__":`; nothing above it edited except the `hashlib` import
- [ ] No sleeps, no PTY reads, no new dependency, no harness change; `python3 -B`, no `tests/__init__.py`
- [ ] Slot never hardcoded; `-s` lines compared as text, raw values via `-sv`

### Documentation & Deployment

- [ ] Nothing to document: no user-facing, config or API surface changes (test infrastructure only)
- [ ] Test docstrings cite BR1/BR7/BR9 and the research facts (R-numbers) like the rest of the module

---

## Anti-Patterns to Avoid

- ❌ Don't judge a TPM-like load by exit status or stdout — TPM discards both; assert effects on the server
- ❌ Don't pass the README literal `"$HOME/…"` through the tmux CLI and expect expansion — use `source-file`
- ❌ Don't hardcode slot 6, the builtin alias count or the `list-keys` line count — read and compare
- ❌ Don't assert `list-keys -T prefix KEY` by exit status (0 even before the load) or parse `show-options -s`
      quoting — compare text and `-sv` values
- ❌ Don't compare the `aliases` section for identity after a load (the alias IS the change) — compare `keys` and
      `options` for identity and `show-options -s` for exactly-four-added / none-removed
- ❌ Don't touch `tests/test_input.py` (P1.M4.T1.S3 edits it in parallel), the harness, or any product file
- ❌ Don't `git checkout`/`stash` to undo a mutation — siblings' work may be uncommitted; undo by the inverse edit
- ❌ Don't add `tests/__init__.py`, don't run without `-B`, don't sleep
