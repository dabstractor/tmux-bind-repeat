---
name: "P1.M4.T2.S3 — Ownership/error paths, two servers, concurrency, hot-path trace"
description: |
  Appends the BR9 evidence (and the BR7 half-independence half of the SPEC row "Ownership and error paths") to
  tests/test_registration.py as one suite, IsolationTraceTests(ProductCase), on the REAL product: two private servers
  loaded from one checkout claim independent alias/slot/readiness and never affect each other; 12 simultaneous loads on
  one server leave one alias, one slot, readiness 1; a 20-key burst after setup spawns zero `sh` invocations (PATH-shim
  log) and leaves no process whose cmdline names the checkout (/proc scan); the SPEC removal snippet unbinds exactly
  the two bindings, is idempotent and leaves alias + metadata; and the uninstall recipe — `set-option -su
  'command-alias[N]'` plus `set-option -su` on @_bind_repeat_alias / @_bind_repeat_slot / @bind-repeat-ready (all SERVER
  options: -gu leaves them, measured) — removes exactly those and is idempotent. That recipe is the text README must
  publish (P1.M5.T3.S1). Test infrastructure only — no product change.
---

## Goal

**Feature Goal**: Turn BR9 ("No install-location assumptions, configuration writes, telemetry, network calls, extra
dependency manager or persistent process." — evidence "Test nondefault path, two servers and process trace"), the
SPEC row "Ownership and error paths" (second server, simultaneous reload) and the row "Hot path and portability"
("Trace a burst of native actions: no helper or shell invocation after setup") into executable evidence on the real
tmux 3.8a server, and validate the two removal texts the release README must publish.

**Deliverable**: `tests/test_registration.py` — one class `IsolationTraceTests(ProductCase)` with module-level
constants, four small helpers and five tests, appended as the last block before `if __name__ == "__main__":` (after
`ColdStartTests` from S1 and, if it has landed, `InvalidInputTests` from S2). Plus `research/` (notes.md,
uninstall_recipe.md — written; the implementer confirms the recipe lines and updates uninstall_recipe.md).

**Success Definition**: `PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_registration.IsolationTraceTests -v`
(from `tests/`) reports 5 tests OK, zero skips, three runs in a row; the whole module stays OK; each mutation in Level 4
fails a named test; `ruff check tests/test_registration.py` clean; `git status` shows only `tests/test_registration.py`.

## User Persona

**Target User**: the release reviewer signing off BR9; the tmux user running two servers from one checkout, reloading
while another load is in flight, or removing the plugin.

**Use Case**: (1) the same checkout is loaded in a work server and a private server; (2) TPM and a manual `run-shell`
reload race at startup; (3) the user holds a repeat key for minutes and wants no plugin process ever to appear;
(4) the user edits a declaration away or uninstalls.

**User Journey**: two servers → each shows its own slot/record/readiness; a change on one never reaches the other →
12 simultaneous loads → one alias, ready, silent → a 20-key burst → `@trace` and pane bytes prove native delivery while
the shim log and `/proc` stay empty → unbind → exactly the two bindings gone, reload rebinds → uninstall → alias, record
and readiness gone, everything else byte-identical, a reload starts from scratch.

**Pain Points Addressed**: plugins that leave a worker per server, spawn a helper per keypress, share state across
servers through files, clobber other aliases on uninstall, or publish an uninstall recipe that does not work.

## Why

- BR9's evidence column names "two servers and process trace"; the SPEC test plan rows "Ownership and error paths"
  and "Hot path and portability" name the second server, simultaneous reload and the burst trace. S3 is that slice of
  P1.M4.T2 (S1: cold start; S2: invalid input).
- Shim tests (`ReloadTests.test_two_private_servers_…`, `ReadyTests.test_two_simultaneous_loads_…`) prove call
  sequences against a fake tmux; only the real server proves the one-list atomicity and the per-server independence.
- PRD §6.3 requires the README to ship "unbind steps"; the item's `-gu` wording conflicts with the implementation
  (server options) — the test pins the recipe that actually works.

## What

- Two servers from one checkout: server 1 (TPM-like, bare) and server 2 (explicit, `command-alias[1]` pre-occupied)
  each hold exactly one bind-repeat entry at their own slot (`"1"` vs `"2"`), record == alias value, readiness 1, the
  same keymap; clearing readiness, the full uninstall and a reload on server 1 leave server 2 byte for byte; a reload
  restores readiness 1 and re-registers at the same slot.
- Simultaneous loads: 12 entry points as background `run-shell` jobs from one command list, alias-only → exactly one
  entry at slot 1, record, readiness 1, no message line; then the same race with `@bind-repeat-file` set → same end
  state plus the members installed.
- Hot path: a PATH-shim `sh` logs exactly one line per declaration at setup (3) and nothing across a 20-key burst
  (prefix + members + nonmembers, `@trace == "ABBDDDABDDA"`, pane `zyzy`, native expiry back to root); `/proc` holds no
  process whose cmdline contains the checkout path after setup and after the burst; `#{pid}` is unchanged.
- Removal snippet: `unbind-key -q -T alpha a; unbind-key -q -T prefix a` → only the two `a` bindings gone (`list-keys
  -T prefix a` → `unknown key: a`), alias/record/readiness untouched, second run rc 0; removing the last member of
  alpha and of beta removes both tables → keymap back to the pre-install snapshot with only alias/metadata left; without
  `-q` rc 1; a final `source-file` rebinds everything through the still-registered alias.
- Uninstall: `set-option -su 'command-alias[N]'`, `-su @_bind_repeat_alias`, `-su @_bind_repeat_slot`, `-su
  @bind-repeat-ready` (+ `-gu @bind-repeat-file`) → no bind-repeat entry, the three names absent from `show-options -s`,
  an unrelated alias / keys / hooks byte-identical, second run all rc 0, `bind-repeat` now `unknown command`, a reload
  re-registers at slot 1 with readiness 1.

### Success Criteria

- [ ] `test_two_private_servers_from_one_checkout_register_and_uninstall_independently` passes (slots "1" and "2";
      readiness loss, uninstall and reload on server 1 never change server 2's snapshots/server options/hooks).
- [ ] `test_simultaneous_loads_on_one_server_leave_one_alias_one_slot_and_readiness` passes for both phases.
- [ ] `test_the_hot_path_runs_no_plugin_process_during_a_twenty_key_burst` passes (3 shim lines at setup, +0 after
      the burst, empty `/proc` scan, exact trace and pane bytes).
- [ ] `test_the_removal_snippet_unbinds_exactly_the_two_bindings_and_is_idempotent` passes.
- [ ] `test_the_uninstall_recipe_removes_alias_record_and_readiness_only_and_is_idempotent` passes.
- [ ] `research/uninstall_recipe.md` holds the confirmed README text; no product, harness or other test file changes.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?" Yes:
the `ProductCase` helpers, the S1 helpers to mirror, every measured rc/message/list-keys text, the shim script, the
`/proc` scanner, the burst table, the recipe and the complete test code are below. Nothing from `test_input.py` is
needed. S2's `InvalidInputTests` is NOT a dependency: this suite only reuses `ProductCase` and existing module
constants/names listed below, and avoids every name S2 defines.

### Documentation & References

```yaml
- file: tests/test_registration.py
  why: the module to append to. ProductCase 1193–1296 (setUp: real server 'sleep 60' on ws.socket_path, default spaced
       checkout self.checkout, PTY client self.client at 160 cols; helpers entry(), value() = ALIAS_VALUE for this
       checkout, read(name, flag='-sv') -> '' when unset (check=False), ready(), slot(), alias(), table(name) -> ''
       when absent, members(name), fixture(text, name='repeat-keys.conf') -> path, tpm_load(file) -> ('','') ALWAYS,
       tpm_load(None) sets @plugin and runs the TPM mimic, explicit_load(), message_line(*patterns),
       assert_silent() (no 'tmux-bind-repeat:' within 1 s), fresh_client()). Module names reused: READY (144),
       FILE_OPTION (113), HELPER (123), alias_value() (138), bind_repeat_aliases(server) -> [(index, quoted line)]
       (1429). ColdStartTests 1436–1577 (S1): second_server() 1447, assert_one_alias 1473 — mirror, don't import.
       The module imports os, re, shlex, subprocess, unittest, brharness; `if __name__ == "__main__": unittest.main()`
       is the last two lines. S2 (in progress) adds state, bindings, VALID_DECLARATION, OK_MEMBER, OK_DISPATCHER,
       REFUSED, InvalidInputTests — never define or reuse those names.
  pattern: ColdStartTests.test_register_only_binds_nothing_through_both_recipes — second server via
    brharness.Server(self.ws.path("…sock"), env=self.ws.env, root=self.ws.root) + addCleanup(srv.stop) + start([], …);
    load_entrypoint("explicit", checkout, declarations=path) -> {"stdout","stderr"}; snapshots compared as bytes
  gotcha: a DIFFERENT ProductCase lives in tests/test_input.py — never import that one; never create tests/__init__.py

- file: bind_repeat.tmux
  why: write_alias() writes command-alias[N], @_bind_repeat_alias, @_bind_repeat_slot and @bind-repeat-ready as ONE
       command list of SERVER options (set-option -s); clear_ready is set-option -s -u; rollback_fail unsets the slot
       with set-option -s -u; ensure_ready restores readiness on an unchanged owned reload; load_file sets
       @_bind_repeat_sourcing (GLOBAL session option) around source-file and the guard refuses an entry that starts
       while it is set; the CHANGED message already says "remove the entry and both '@_bind_repeat_*' options"
  pattern: read-only — assert effects only
  gotcha: ALIAS_VALUE is `bind-repeat=run-shell -E "sh '<physical HELPER>' s#{q:socket_path} k#{q:1} …"` — the inner
    `sh` is resolved through the server's PATH by the job shell (default-shell /bin/sh, absolute)

- file: tests/brharness.py
  why: Workspace(**overrides) accepts PATH (OVERRIDABLE); .env (dict), .path(*parts), .checkout(), .root; Server(socket,
       env=, root=).start([], "sleep 60"), start_recorder(conf_lines) (pane: stty raw -echo; cat >> pane.bin), run(*args,
       check=True) -> CompletedProcess (stdout str), snapshot("keys","options","aliases") -> bytes, trace() -> str,
       pane_bytes(), clear_pane_bytes(); PtyClient(server).attach() (chainable), .send(bytes), .wait_table(name);
       wait_until(predicate, timeout=5.0) raises HarnessError; REPEAT_MS = 600
  pattern: FROZEN — do not touch
  gotcha: run() with the default check=True raises on rc 1 — every read of a possibly-unset option/list-keys of an
    absent table uses check=False

- file: SPEC.md
  why: "Reload and removal" (lines 96–107): the snippet, "remove only the confirmed owned array element with
       `set-option -su 'command-alias[INDEX]'` … plus owned metadata", "Never recommend `unbind -a`"; test plan rows
       127–128; README.md line 82 (the same snippet in prose)
  section: those lines only — PRD/SPEC substance is read-only

- docfile: plan/001_fdc5bc2c748f/P1M4T2S3/research/notes.md
  why: measured facts R1–R6 (the -gu probe, the snippet's rc/messages, run-shell -b env, the shim, the burst table)
  section: all
- docfile: plan/001_fdc5bc2c748f/P1M4T2S3/research/uninstall_recipe.md
  why: the README text to confirm and hand to P1.M5.T3.S1
- docfile: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §3 (hot path is pure native tmux; nonmember resets to root), §5 (run-shell exports TMUX), §6 (hazards)
  section: §3, §5, §6
- docfile: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: "Process trace for the hot path: PATH-shim sh logging every exec … /proc fallback" and the safety invariant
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
    │                          #   TroubleshootingTests 1367–1383 | ColdStartTests 1385–1577 (S1) |
    │                          #   [InvalidInputTests — S2, in progress, appended last] | main guard
    ├── test_input.py           # P1.M4.T1 — do not touch
    └── (no tests/__init__.py — never create one)
```

### Desired Codebase tree

```bash
tests/test_registration.py   # MODIFIED: + constants SPEC_DECLARATIONS, HOT_CONF, PREFIX, BURST, BURST_TRACE,
                              #   BURST_PANE, DISPATCHER, SHIM, RACE_JOBS, UNRELATED_ALIAS, NOTHING;
                              #   + helpers processes_mentioning, owned_summary, full_state, repeat_keys,
                              #   without_line, unbind_group, uninstall, shim_lines, line_count;
                              #   + class IsolationTraceTests(ProductCase) with 5 tests — the LAST block before
                              #   `if __name__ == "__main__":`
plan/001_fdc5bc2c748f/P1M4T2S3/research/   # notes.md + uninstall_recipe.md (update with the confirmed lines)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL (R1): the ownership options are SERVER options. `set-option -gu NAME` leaves them in place (measured on
#   3.8a). The recipe the README publishes — and the test asserts — is `set-option -su` for the alias element and all
#   three names; `set-option -gu @bind-repeat-file` is the user's own GLOBAL SESSION option (separate, optional).
# CRITICAL (R2): unbinding the LAST key of a table removes the table: `list-keys -T alpha` -> rc 1, stdout
#   "table alpha doesn't exist\n". An unbound key in an existing table: rc 1, "unknown key: a\n". `unbind-key` without
#   -q -> rc 1 on an unbound key; with -q -> 0 (idempotent). `set-option -su` on an unset element/option -> rc 0.
#   A removed array element reads back as '' with rc 0 (`show-options -sv command-alias[N]`).
# CRITICAL (R3): completion of the race is signalled by a LOG the job wrapper appends to ("<entry>; echo done >> LOG"),
#   never by sleeping or by /proc alone (a /proc poll can run before tmux has spawned the jobs). wait_until evaluates
#   its predicate with no try/except, so the predicate must treat a not-yet-existing log as 0 lines (line_count).
# CRITICAL (R4): the shim must be first on the SERVER's PATH: start that server with dict(self.ws.env, PATH=…); the
#   harness's own clients and the pane recorder never resolve `sh` through PATH. Count only lines naming HELPER as
#   "helper" lines; compare the whole log (helper + other lines) before and after the burst.
# CRITICAL (R5): list-keys pads to the longest key in the table: a one-key table prints one space (`bind-key -r -T
#   alpha b …`); prefix dispatchers print TWO spaces (`bind-key  -T prefix …`). A bare ';' argv is a command separator —
#   pass the argv element "\\;" (Python) between the race jobs.
# GOTCHA: the race test's alias-only phase may assert silence; the file phase MUST NOT (the recursion guard may
#   refuse a job that starts while another is sourcing — by design; note it in the result, never in the PRD/SPEC).
# GOTCHA: ruff default rules (E4, E7, E9, F): unused names fail, long lines are fine; run python3 -B.
# GOTCHA: mutations are temporary lines INSIDE the named test, removed by the inverse edit; never git checkout/stash.
# GOTCHA: do not duplicate S1 (cold start, nondefault path, byte-identical reload) or S2 (refusals, foreign alias).
```

## Implementation Blueprint

### Data models and structure

Module constants and plain helpers; `snapshot()` is `bytes`, `Server.run` stdout is `str`.

```python
# --- P1.M4.T2.S3: ownership/error paths, two servers, concurrency, hot-path trace (BR7/BR9) ----
SPEC_DECLARATIONS = ("bind-repeat a alpha 'set-option -ag @trace A'",    # SPEC lines 22–24: the acceptance fixture
                     "bind-repeat b alpha 'set-option -ag @trace B'",
                     "bind-repeat d beta 'set-option -ag @trace D'")
HOT_CONF = ("set -g initial-repeat-time %d" % brharness.REPEAT_MS, "set -g repeat-time %d" % brharness.REPEAT_MS)
PREFIX = b"\x02"                       # C-b: the default prefix; the generated conf never changes it
BURST = PREFIX + b"abbz" + PREFIX + b"dddy" + PREFIX + b"abz" + PREFIX + b"ddy" + PREFIX + b"a"   # 20 keys
BURST_TRACE = "ABBDDDABDDA"            # entries A, members B/D, nonmembers z/y go to the pane
BURST_PANE = b"zyzy"
DISPATCHER = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client\n"   # TWO spaces (R5)
SHIM = '#!/bin/sh\n# PATH shim: log every sh the server\'s job shell resolves through PATH, then be the real one\nprintf \'%s\\n\' "$*" >> "@@"\nexec /bin/sh "$@"\n'   # @@ -> the log path
RACE_JOBS = 12                         # what the entry's write_alias comment was probed with
UNRELATED_ALIAS = ("9", "nav=select-window -t")   # a user's own alias at a free slot (builtins hold 0..5)
NOTHING = ([], "", "", "")             # owned_summary() of a server without the plugin
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: MEASURE once (≈1 min, from the repo root with python3 -B, a private brharness server):
  (a) fresh slot: load_entrypoint("explicit", checkout) on a bare server -> show-options -sv @_bind_repeat_slot (expect "1")
  (b) with command-alias[1] occupied ("nav=select-window -t") -> "2"
  (c) source-file of SPEC_DECLARATIONS after uninstalling: rc and text (expect rc 1, "unknown command: bind-repeat")
  (d) the shim: start a server with the shim first on PATH, load SPEC_DECLARATIONS explicitly, attach a PtyClient ->
      exactly 3 lines naming HELPER; note any other lines (attach?) — the test compares the whole log, so that is fine
  (e) unbind-key -q twice and list-keys texts as in R2 (re-run research/notes.md R1/R2 commands if in doubt)
Task 1: MODIFY tests/test_registration.py — append the constants and helpers (code below)
  - PLACEMENT: last block before `if __name__ == "__main__":` (after ColdStartTests / InvalidInputTests if present)
  - NAMING: UPPER_CASE constants, snake_case helpers, like the rest of the module; no name S2 defines
Task 2: CREATE class IsolationTraceTests(ProductCase) with the five tests (code below)
  - FOLLOW pattern: ColdStartTests (ProductCase subclass; docstring per test citing BR9/R-facts; one observable per
    assertion); second server helper mirrors ColdStartTests.second_server with another socket name
  - DEPENDENCIES: ProductCase.fixture/tpm_load/explicit_load/read/slot/value/assert_silent/entry; brharness.*
Task 3: UPDATE research/uninstall_recipe.md with the measured lines (Task 0 c, R1) — the README text for P1.M5.T3.S1
Task 4: VALIDATE — Levels 1–4; three consecutive green runs; whole module once
```

### Implementation Patterns & Key Details

```python
def processes_mentioning(*needles):
    """[(pid, cmdline)] of every process whose NUL-separated cmdline contains any needle (bytes): the process trace
    that needs no strace and no pgrep pattern (which would match its own caller)."""
    found = []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open("/proc/%s/cmdline" % entry, "rb") as handle:
                cmdline = handle.read()
        except OSError:                       # exited between listdir and read
            continue
        if any(needle in cmdline for needle in needles):
            found.append((int(entry), cmdline))
    return found

def owned_summary(server):
    """(bind-repeat entries, recorded slot, record value, readiness) — the whole ownership state; NOTHING without us."""
    return (bind_repeat_aliases(server),
            server.run("show-options", "-sv", "@_bind_repeat_slot", check=False).stdout.rstrip("\n"),
            server.run("show-options", "-sv", "@_bind_repeat_alias", check=False).stdout.rstrip("\n"),
            server.run("show-options", "-sv", READY, check=False).stdout.rstrip("\n"))

def full_state(server):
    """Everything unrelated that an action on ANOTHER server (or an uninstall) must leave byte for byte."""
    return (server.snapshot("keys", "options", "aliases"), server.run("show-options", "-s").stdout,
            server.run("show-hooks", "-g").stdout)

def repeat_keys(server, name):
    """Keys bound with -r in table NAME on `server`, sorted (ProductCase.members is pinned to self.srv)."""
    return sorted(re.findall(r"bind-key -r -T %s (\S+)" % re.escape(name),
                             server.run("list-keys", "-T", name, check=False).stdout))

def without_line(text, line):
    return "".join(other for other in text.splitlines(True) if other != line)

def unbind_group(server, key, table):
    """The SPEC snippet / README line 82: both unbind-key -q calls' exit statuses."""
    return [server.run("unbind-key", "-q", "-T", table, key, check=False).returncode,
            server.run("unbind-key", "-q", "-T", "prefix", key, check=False).returncode]

def uninstall(server, slot, *, file_option=False):
    """The README recipe: the owned array element, both record options and readiness are SERVER options (-su; -gu
    leaves them). The user's @bind-repeat-file is a global session option and a separate step."""
    calls = [("set-option", "-su", "command-alias[%s]" % slot), ("set-option", "-su", "@_bind_repeat_alias"),
             ("set-option", "-su", "@_bind_repeat_slot"), ("set-option", "-su", READY)]
    if file_option:
        calls.append(("set-option", "-gu", FILE_OPTION))
    return [server.run(*call, check=False).returncode for call in calls]

def shim_lines(log):
    """{'helper': [lines naming HELPER], 'other': [the rest]} of the PATH shim's log."""
    with open(log, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    return {"helper": [line for line in lines if HELPER in line], "other": [line for line in lines if HELPER not in line]}

def line_count(path):
    """Lines of a log that may not exist yet (0): race jobs create it as they exit, and wait_until evaluates its
    predicate with no try/except."""
    try:
        with open(path, encoding="utf-8") as handle:
            return len(handle.read().splitlines())
    except FileNotFoundError:
        return 0


class IsolationTraceTests(ProductCase):
    """P1.M4.T2.S3: BR9 on the real product — two servers from one checkout are independent, simultaneous loads
    collapse to one alias, the hot path spawns nothing, and the two removal texts work as published (research R1–R6)."""

    def needles(self):
        """The entry as tmux was given it, and the physical helper path the alias carries (adapter jobs)."""
        return self.entry().encode(), os.path.realpath(os.path.join(self.checkout, HELPER)).encode()

    def peer_server(self, command="sleep 60"):
        """A second private server on another socket of the same workspace (mirrors ColdStartTests.second_server)."""
        srv = brharness.Server(self.ws.path("peer.sock"), env=self.ws.env, root=self.ws.root)
        self.addCleanup(srv.stop)
        srv.start([], command)
        return srv

    def assert_owned(self, server, slot):
        """Exactly one bind-repeat entry at `slot`, the record names the same slot and value, readiness is 1."""
        entries, record_slot, record, ready = owned_summary(server)
        self.assertEqual([index for index, _ in entries], [int(slot)])
        self.assertEqual((record_slot, ready), (slot, "1"))
        self.assertEqual(record, self.value())
        self.assertEqual(server.run("show-options", "-sv", "command-alias[%s]" % slot).stdout.rstrip("\n"), self.value())

    def race(self, jobs=RACE_JOBS):
        """`jobs` entry points as background run-shell jobs from ONE command list — as simultaneous as reloads get.
        Each job appends a line to a log when its entry exits: the deterministic completion signal (R3)."""
        log = self.ws.path("race.log")
        job = "%s; echo done >> %s" % (shlex.quote(self.entry()), shlex.quote(log))
        argv = []
        for _ in range(jobs):
            argv += ["run-shell", "-b", job, "\\;"]
        cp = self.srv.run(*argv[:-1], check=False)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        needles = self.needsles()

        def race_done():
            return line_count(log) == jobs and not processes_mentioning(*needles)
        brharness.wait_until(race_done, timeout=20)   # the log may not exist yet: wait_until has no try/except

    # ---- test 1
    def test_two_private_servers_from_one_checkout_register_and_uninstall_independently(self):
        """BR9 'two servers': one checkout loaded on two private servers claims each server's own lowest free slot,
        record and readiness; a readiness loss, the full uninstall and a reload on one server never touch the other."""
        peer = self.peer_server()
        peer.run("set-option", "-s", "command-alias[1]", "nav=select-window -t")     # occupies our usual slot there
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        self.tpm_load(path)                                        # server 1: TPM-like, bare -> slot 1
        out = peer.load_entrypoint("explicit", self.checkout, declarations=path)   # server 2: explicit -> slot 2
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        self.assert_owned(self.srv, "1")
        self.assert_owned(peer, "2")
        for server in (self.srv, peer):
            self.assertEqual((repeat_keys(server, "alpha"), repeat_keys(server, "beta")), (["a", "b"], ["d"]))
        self.assertEqual(self.srv.snapshot("keys"), peer.snapshot("keys"))      # one keymap, two registrations
        untouched = full_state(peer)
        self.srv.run("set-option", "-s", "-u", READY)                           # readiness lost on server 1 only
        self.assertEqual((self.ready(), peer.run("show-options", "-sv", READY).stdout.strip()), ("", "1"))
        self.assertEqual(full_state(peer), untouched)
        self.tpm_load(path)                                        # reload restores readiness 1; the slot stays
        self.assert_owned(self.srv, "1")
        self.assertEqual(uninstall(self.srv, "1"), [0, 0, 0, 0])    # full uninstall on server 1
        self.assertEqual(owned_summary(self.srv), NOTHING)
        self.assertEqual(repeat_keys(self.srv, "alpha"), ["a", "b"])   # bindings are native: they survive
        self.assertEqual(full_state(peer), untouched)               # server 2: byte for byte
        self.tpm_load(path)                                        # reinstall from scratch on server 1
        self.assert_owned(self.srv, "1")
        self.assertEqual(full_state(peer), untouched)

    # ---- test 2
    def test_simultaneous_loads_on_one_server_leave_one_alias_one_slot_and_readiness(self):
        """SPEC 'simultaneous reload' / G9: 12 racing entry points on one bare server leave one entry at one slot,
        the record and readiness 1, with no refusal; with a declarations file the end state is the same plus the
        members (individual jobs may be refused by the recursion guard there — by design, R3)."""
        self.race()                                                 # alias only: nothing may be refused
        self.assert_owned(self.srv, "1")
        self.assertEqual(bind_repeat_aliases(self.srv).__len__(), 1)
        self.assert_silent()
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        self.srv.run("set-option", "-g", FILE_OPTION, path)
        self.race()                                                 # with the file: same end state
        self.assert_owned(self.srv, "1")
        self.assertEqual((repeat_keys(self.srv, "alpha"), repeat_keys(self.srv, "beta")), (["a", "b"], ["d"]))

    # ---- test 3
    def test_the_hot_path_runs_no_plugin_process_during_a_twenty_key_burst(self):
        """BR9 / SPEC 'Hot path': with a PATH shim logging every sh the server spawns, setup costs one helper per
        declaration (3) and a 20-key burst of prefix, members and nonmembers costs ZERO — traced by the shim log and
        by /proc — while @trace and the pane prove native delivery and native expiry (R4, R5)."""
        shim = self.ws.path("shim")
        os.mkdir(shim)
        log = self.ws.path("shim.log")
        with open(os.path.join(shim, "sh"), "w", encoding="utf-8") as handle:
            handle.write(SHIM.replace("@@", log))
        os.chmod(os.path.join(shim, "sh"), 0o755)
        srv = brharness.Server(self.ws.path("hot.sock"), env=dict(self.ws.env, PATH="%s:/usr/bin:/bin" % shim),
                               root=self.ws.root)
        self.addCleanup(srv.stop)
        srv.start_recorder(HOT_CONF)                                # pane: stty raw -echo; cat >> pane.bin
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        out = srv.load_entrypoint("explicit", self.checkout, declarations=path)
        self.assertEqual((out["stdout"], out["stderr"]), ("", ""))
        client = brharness.PtyClient(srv).attach()
        self.addCleanup(client.close)
        needles = self.needsles()
        brharness.wait_until(lambda: not processes_mentioning(*needles))   # setup is synchronous: nothing of ours is left
        setup = shim_lines(log)
        self.assertEqual(len(setup["helper"]), 3)                  # one bounded helper per declaration is acceptable
        for line in setup["helper"]:
            self.assertIn(os.path.realpath(os.path.join(self.checkout, HELPER)), line)
        pid = srv.run("display-message", "-p", "#{pid}").stdout.strip()
        srv.clear_pane_bytes()
        client.send(BURST)                                        # 20 keys in one write: well inside 600 ms
        brharness.wait_until(lambda: srv.trace() == BURST_TRACE)
        client.wait_table("root")                                  # native expiry ends the burst; no plugin timer
        self.assertEqual(srv.pane_bytes(), BURST_PANE)             # each nonmember delivered once
        self.assertEqual(shim_lines(log), setup)                   # zero sh invocations in 20 keypresses
        self.assertEqual(processes_mentioning(*needles), [])      # zero workers
        self.assertEqual(srv.run("display-message", "-p", "#{pid}").stdout.strip(), pid)   # the same server
        self.assertEqual(owned_summary(srv)[1:], ("1", self.value(), "1"))

    # ---- test 4
    def test_the_removal_snippet_unbinds_exactly_the_two_bindings_and_is_idempotent(self):
        """SPEC 'Reload and removal' / README line 82: `unbind-key -q -T TABLE KEY; unbind-key -q -T prefix KEY`
        removes only the member and its dispatcher, leaves alias, record and readiness, is silent when repeated, and
        the still-registered alias rebinds on the next source-file; the last member takes the table with it (R2)."""
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        fresh = self.srv.snapshot("keys")
        self.tpm_load(path)
        installed = self.srv.snapshot("keys")
        owned = owned_summary(self.srv)
        prefix_installed = self.srv.run("list-keys", "-T", "prefix").stdout
        self.assertEqual(unbind_group(self.srv, "a", "alpha"), [0, 0])
        self.assertEqual(self.srv.run("list-keys", "-T", "alpha").stdout,
                         "bind-key -r -T alpha b set-option -ag @trace B\n")
        cp = self.srv.run("list-keys", "-T", "prefix", "a", check=False)
        self.assertEqual((cp.returncode, cp.stdout), (1, "unknown key: a\n"))
        self.assertEqual(self.srv.run("list-keys", "-T", "prefix").stdout,
                         without_line(prefix_installed, DISPATCHER % ("a", "alpha")))
        self.assertEqual(owned_summary(self.srv), owned)                 # alias and metadata stay
        after = self.srv.snapshot("keys")
        self.assertEqual(unbind_group(self.srv, "a", "alpha"), [0, 0])   # -q: a second run is silent
        self.assertEqual(self.srv.snapshot("keys"), after)
        self.assertEqual(unbind_group(self.srv, "b", "alpha"), [0, 0])   # the last member takes the table
        cp = self.srv.run("list-keys", "-T", "alpha", check=False)
        self.assertEqual((cp.returncode, cp.stdout), (1, "table alpha doesn't exist\n"))
        self.assertEqual(unbind_group(self.srv, "d", "beta"), [0, 0])    # the other group likewise
        cp = self.srv.run("list-keys", "-T", "beta", check=False)
        self.assertEqual((cp.returncode, cp.stdout), (1, "table beta doesn't exist\n"))
        self.assertEqual(unbind_group(self.srv, "a", "alpha"), [0, 0])   # already gone: still silent
        self.assertEqual(self.srv.snapshot("keys"), fresh)              # back to the pre-install keymap
        self.assertEqual(owned_summary(self.srv), owned)                # … with only alias/metadata left
        self.assertEqual(self.srv.run("unbind-key", "-T", "alpha", "a", check=False).returncode, 1)   # why -q
        self.srv.run("source-file", path)                               # the alias still registers
        self.assertEqual(self.srv.snapshot("keys"), installed)

    # ---- test 5
    def test_the_uninstall_recipe_removes_alias_record_and_readiness_only_and_is_idempotent(self):
        """SPEC 'plus owned metadata' / P1.M5.T3.S1: set-option -su 'command-alias[N]' and -su on the three record
        options (SERVER options — -gu leaves them, R1) remove exactly the plugin's footprint; the user's alias,
        bindings and hooks are byte-identical; a second run is all zeros; bind-repeat is then an unknown command and
        a reload re-registers from scratch (slot 1, readiness 1)."""
        path = self.fixture("\n".join(SPEC_DECLARATIONS) + "\n")
        self.srv.run("set-option", "-s", "command-alias[%s]" % UNRELATED_ALIAS[0], UNRELATED_ALIAS[1])
        hooks = self.srv.run("show-hooks", "-g").stdout
        self.tpm_load(path)
        slot = self.slot()
        self.assertNotEqual(slot, UNRELATED_ALIAS[0])
        installed = self.srv.snapshot("keys")
        self.assertEqual(uninstall(self.srv, slot, file_option=True), [0, 0, 0, 0, 0])
        self.assertEqual(owned_summary(self.srv), NOTHING)
        self.assertEqual(self.srv.run("show-options", "-sv", "command-alias[%s]" % slot, check=False).stdout, "")
        self.assertEqual(self.read("command-alias[%s]" % UNRELATED_ALIAS[0]), UNRELATED_ALIAS[1])   # the user's alias
        server_options = self.srv.run("show-options", "-s").stdout
        for name in ("@_bind_repeat_alias", "@_bind_repeat_slot", READY):
            self.assertNotRegex(server_options, r"(?m)^%s " % re.escape(name))
        self.assertEqual(self.srv.run("show-options", "-gv", FILE_OPTION).stdout.strip(), "")  # our own line, unset
        self.assertEqual(self.srv.snapshot("keys"), installed)         # native bindings survive (SPEC line 107)
        self.assertEqual(self.srv.run("show-hooks", "-g").stdout, hooks)
        self.assertEqual(uninstall(self.srv, slot, file_option=True), [0, 0, 0, 0, 0])   # idempotent
        cp = self.srv.run("source-file", path, check=False)             # the alias is really gone
        self.assertEqual(cp.returncode, 1)
        self.assertIn("unknown command: bind-repeat", cp.stdout + cp.stderr)
        self.tpm_load(None)                                             # reinstall: lowest free slot, fresh record
        self.assert_owned(self.srv, "1")
        self.assertEqual(self.srv.snapshot("keys"), installed)
```

Sequence per test: fresh server + client from `setUp` → fixtures/seeds → load(s) → effect assertions → cleanup by
`addCleanup`. No sleeps, no product edits.

### Integration Points

```yaml
SERVER (test fixtures only):
  - declarations: SPEC_DECLARATIONS (alpha a,b; beta d; @trace counters); HOT_CONF pins 600/600 on the hot-path server
  - second server: brharness.Server(self.ws.path("peer.sock"|"hot.sock"), env=…, root=self.ws.root)
  - PATH shim: <ws>/shim/sh (SHIM with the log path), first on that server's PATH only
  - race: run-shell -b "<entry>; echo done >> <ws>/race.log" × 12 in one command list ("\;" between)
README TEXT (handed to P1.M5.T3.S1 via research/uninstall_recipe.md): the two snippets above, -su not -gu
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
PATH=/usr/bin:/bin LANG=C python3 -B -m unittest test_registration.IsolationTraceTests -v
# Expected: 5 tests, "OK", zero skips. ≈ 2–3 min (a race and a burst among them). Run THREE times in a row; a
# non-repeatable pass is a bug (most likely: a /proc poll before the jobs were spawned — use the race log, not /proc).
```

### Level 3: Integration

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
PATH=/usr/bin:/bin LANG=C python3 -B tests/test_registration.py 2>&1 | tail -n 3      # whole module: OK
for f in tests/test_*.py; do PATH=/usr/bin:/bin LANG=C python3 -B "$f" 2>&1 | tail -n 3 | head -n 1; done   # all OK
git status --short tests/brharness.py scripts/ bind_repeat.tmux README.md SPEC.md PRD.md   # no output
# test_input.py belongs to P1.M4.T1; a failure there mid-edit is not this item's — report it.
```

### Level 4: Mutations (each MUST fail a named test; temporary lines inside the test, removed by the inverse edit)

```bash
# M1 — detector works: in test_the_hot_path_…, add "bind-repeat c alpha 'run-shell \"sh -c :\"'" to the fixture and
#      b"c" to the end of BURST   -> FAILS at assertEqual(shim_lines(log), setup)
# M2 — cross effect: in test_two_private_servers_…, run the uninstall on `peer` instead of self.srv
#      -> FAILS at assertEqual(full_state(peer), untouched)
# M3 — disappearing registration: in test_simultaneous_…, seed command-alias[1] with a FOREIGN bind-repeat= value
#      before the first race   -> FAILS at assert_owned (record '' / readiness '')
# M4 — not idempotent: in test_the_removal_snippet_…, drop "-q" from the second unbind_group call
#      -> FAILS at assertEqual(…, [0, 0])
# M5 — wrong recipe: in uninstall(), replace "-su" by "-gu" for the three record options
#      -> FAILS at assertEqual(owned_summary(self.srv), NOTHING)
# M6 — must still PASS: run test_the_hot_path_… twice in one process (-m unittest …test_the_hot_path_runs_…)
```

## Final Validation Checklist

### Technical Validation
- [ ] `ruff check` clean; `py_compile` OK; `IsolationTraceTests` → 5 tests OK ×3; whole module OK; all other modules OK
- [ ] `git status --short` shows only `tests/test_registration.py` (and this item's `research/`)

### Feature Validation
- [ ] Two servers: slots "1"/"2", independent readiness/uninstall/reload, server 2 byte-identical throughout
- [ ] Race: one entry, one slot, readiness 1, silent (alias-only); same end state + members with the file
- [ ] Hot path: 3 helper lines at setup, +0 after 20 keys, empty /proc scan, exact `@trace`/pane bytes, same `#{pid}`
- [ ] Removal snippet: exactly two bindings, idempotent, alias/metadata intact, rebind on source-file, table gone with
      its last key, rc 1 without `-q`
- [ ] Uninstall: alias + record + readiness gone, user alias/keys/hooks byte-identical, idempotent, `unknown command`,
      reinstall at slot 1
- [ ] M1–M5 fail; M6 passes; `research/uninstall_recipe.md` reflects the measured lines

### Code Quality Validation
- [ ] Follows ColdStartTests style; block is the last before the main guard; nothing above edited; no S2 names reused
- [ ] No sleeps, no new dependency, no harness/product change, `python3 -B`, no `tests/__init__.py`

### Documentation & Deployment
- [ ] Nothing in the product to document; the README text is delivered in research/uninstall_recipe.md
- [ ] Report as human-owned observations (never edit PRD/SPEC): the item description names `set-option -gu` for the
      record options, but they are server options — `-su` is the working recipe; and a simultaneous load WITH a file can
      be refused by the recursion guard while another load is sourcing (one more reload succeeds)

---

## Anti-Patterns to Avoid

- ❌ Don't judge the race or a TPM-like load by rc or output — assert effects and (alias-only) silence
- ❌ Don't detect the race's completion by `/proc` alone or by sleeping — use the job log line per job
- ❌ Don't shim `sh` on the test runner's PATH — only on the hot-path server's env; and don't put the shim on `self.srv`
- ❌ Don't hardcode a fresh server's slot anywhere but the two-server "1 vs 2" relation (Task 0 confirms)
- ❌ Don't pass a bare `;` argv between race jobs; don't look up `-`/`;` keys; don't assert `#{…}` text in COMMAND
- ❌ Don't touch `tests/test_input.py`, the harness, product files; don't `git checkout`/`stash`; no `tests/__init__.py`

---

**Confidence Score**: 8/10 — every message, rc and list-keys text is measured; the one unmeasured point (whether
`PtyClient.attach` adds a non-helper shim line) is absorbed by comparing the whole log before/after the burst.
