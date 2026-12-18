---
name: "P1.M4.T1.S2 — Native prefix, custom root-to-prefix dispatcher, prefix during repeat, copy mode (tests/test_input.py + README paragraph)"
description: |
  BR5 evidence on the REAL product through real PTY clients, appended to S1's tests/test_input.py: the same keystroke
  script under the native prefix C-a (Fixture.second_keymap()) and under `prefix None` with a USER-owned root leader
  `bind-key -T root M-m switch-client -T prefix`; the measured 3.8a re-entry facts (native prefix during a group is
  judged at root — no re-entry; a root leader DOES re-enter); bracketed paste and Unicode reach the pane once and end
  the group; a member command `copy-mode` keeps the client in the group table until a nonmember, then `q` exits; a
  read-only client (`attach -r`) shows `Client is read-only` and recovers (G19). Then one README paragraph with the
  user-owned leader example and the tested constraints (G20 Tubular note). Test + doc only; no product change.
---

## Goal

**Feature Goal**: Prove BR5 ("No hardcoded prefix key or prefix setting. Support native prefix and a custom root
dispatcher entering `prefix`. Never rewrite the user's leader logic.") on the shipped `bind_repeat.tmux` +
`scripts/bind-repeat.sh`, loaded through the README explicit recipe, with **target-pane evidence** (never binding
text): the identical keystroke script works under (a) the native prefix `C-a` and under (b) `prefix None` plus a
user-owned root leader `M-m` that only runs `switch-client -T prefix` (no `-K`: the leader is not a member);
the old prefix key is plain input under (b). Characterize — and document in the README — what tmux 3.8a does
when a leader is pressed DURING an active group (R4/R5 below; the item's working hypothesis "the next key is
looked up in prefix" is contradicted by measurement for the native prefix), that paste and Unicode reach the
pane once, that a member command `copy-mode` behaves natively (no integration, PRD §4), and that a read-only
client shows the native error and recovers (spec_gaps G19).

**Deliverable**: (1) APPEND to `tests/test_input.py` (the P1.M4.T1 module S1 creates): four imports, four
constants, `RootLeaderKeymap`, `ReadOnlyPtyClient`, `LeaderCase(ProductCase)` and four test classes with 7 tests.
(2) MODIFY `README.md`: one paragraph "**A different leader.**" with the two-line user-owned example and the tested
constraints, inserted after "**Declaration rules.**" and before the link bullets. Nothing else: NO edit to
`tests/brharness.py` (frozen, md5 `acbb3dbe685c8906cfe919110b13e748`), S1's `ProductCase` code (only the import
block gains lines), the product, `PRD.md`, `SPEC.md` or any other test file.

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_input.py' -v` → `Ran 11 tests … OK`
(S1's 4 + these 7), zero skips, three consecutive runs; `ruff check tests/test_input.py` silent; the full suite
green; each Level 4 mutation below fails a NAMED test; `README.md` contains the paragraph verbatim and
`test_packaging.py` (the README recipe test) still passes; `git status --porcelain | grep -v '^.. plan/'` shows
` M README.md`, `?? tests/test_input.py` and nothing else of this item's making.

## User Persona

**Target User**: the maintainer who must document "any native re-entry constraints for each supported version"
(BR5 release column) and the user who wants a root leader instead of the prefix key.

**Use Case**: `python3 -B -m unittest discover -s tests -p 'test_input.py' -v` on tmux ≥ the version floor (3.8a
here); and a reader of the README who copies the two-line leader example.

**Pain Points Addressed**: "a plugin that only works with C-b/C-a"; leaders that inject their own key (double
execution); a prefix press during a repeat window silently doing something else per version; copy mode entered by
a member leaving the client in an unexpected table; read-only clients showing an error nobody documented.

## Why

- BR5's release evidence ("Test both; document any native re-entry constraints") is produced here, in a rerunnable
  form, on the shipped artifact — P1.M4.T1.S1 proved BR2/BR3 only with the native prefix.
- The measured R4/R5 difference is exactly SPEC's sentence "A root-mapped leader that explicitly enters `prefix`
  may be useful if a native leader retains repeat state on a specific build. Publish tested differences and a
  **user-owned** example if needed; never change `prefix`, `prefix2`, `key-table` or root routes to fix them."
- P1.M4.T3 (native control comparison) and P1.M5.T2 (version matrix) reuse these sequences; P1.M5.T3.S1 rewrites the
  README and keeps this paragraph's content.

## What

Per test: a private pinned server with the raw recorder pane, the keymap conf (native `C-a` or `prefix None` +
the user-owned `M-m` leader; `repeat-time 2000`), the declarations sourced as a separate run after the entry point,
one or two real `PtyClient`s (one of them read-only). Observed: `@trace`, `client_key_table` per client, raw pane
bytes, `#{pane_in_mode}`, the read-only client's terminal output, `show-options -gv prefix`.

### Success Criteria

- [ ] Same script under (a) native `C-a` and (b) `prefix None` + user leader `M-m`: entry → `@trace 'F'`, table
      gamma, pane empty; bare `g` → `'FG'`; bare `h` → root, pane `b"h"`, trace unchanged; bare `f` → pane `b"hf"`;
      bare `r` (root shortcut) → `'FGR'`; leader + `h` → `'FGRH'`, table delta; leader + unbound `x` → discarded
      (no marker, no pane byte, table root). Under (b) `show-options -gv prefix` is `None` and a bare `C-a`
      reaches the pane as `b"\x01"`.
- [ ] Native prefix during gamma (table shows `prefix`): the next key is judged at ROOT — `g` → pane, not fired;
      `h` (bound in prefix) → pane, delta NOT entered; `f` → pane, no re-entry; `r` → fires once; table root after.
- [ ] User leader during gamma (table `prefix`): `f` → `'FF'`, gamma (fresh entry, once); `g` → `'…G'`, gamma;
      `h` → `'…H'`, delta — a root leader DOES re-enter.
- [ ] Bracketed paste `g` during gamma → pane `b"g"` once, trace unchanged, table root; `"gg"` in one write →
      `'…GG'`, table gamma (two presses, not a paste); `é` during gamma → pane `b"\xc3\xa9"`, trace unchanged;
      a paste containing `\x01f` from root → pane `b"…\x01f"`, trace unchanged.
- [ ] `bind-repeat v view 'copy-mode'`: `C-a v` → `pane_in_mode 1`, client table `view` (not `copy-mode`);
      bare `f` → not fired, table root, still in mode; `q` (client in root) → mode `0`; next `q` is plain text;
      `C-a f` → `'F'`. `q` pressed at once after `v` is a nonmember: group ends, mode stays `1`; a second `q` exits.
- [ ] Read-only client: `list-clients` shows `client_readonly 1`; `C-a` → table `prefix`; `f` → `read-only` in
      its terminal within a bounded wait, nothing runs, table root; the next key → no second error; `C-a f` again →
      the error again; the writable client's `C-a f` → `'F'`, gamma, unaffected.
- [ ] README.md carries the paragraph of "Implementation Patterns" verbatim.

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
— Yes: S1's `ProductCase` API is fixed by its PRP (quoted below), the frozen harness API is enumerated, every
expected value below was measured on the real product (research/notes.md R1–R14, four probe scripts with their
outputs in `research/`), the complete appended code is given, and the README paragraph is given verbatim.

**PRECONDITION**: P1.M4.T1.S1 has landed — `tests/test_input.py` exists with `ProductCase` and S1's 4 tests
green. Run S1's module first; if `ProductCase` or a helper named below is missing, STOP and report (do not
re-implement S1). Helper names used from S1: `load(km, declarations=None)`, `attach()`, `table(client)`,
`press(client, key, table)`, `enter(client, key, table)`, `wait_trace(expected)`, `wait_pane(expected)`, and the
attributes `self.ws`, `self.srv`, `self.km`, `self.clients`.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- url: https://man.openbsd.org/tmux.1#switch-client
  why: "-T key-table: the next key will be looked up using key-table. After that key, the client is returned to
       its default key table" — the mechanism of BOTH leaders and of the plugin's prefix dispatcher
  critical: MEASURED on 3.8a inside a native repeat window the sentence does not hold for the native prefix (R4:
            the next key is judged at root, prefix bindings do not fire) but it holds for a root-table leader (R5).
            Implement the assertions from R4/R5, not from the man page.
- url: https://man.openbsd.org/tmux.1#send-keys
  why: "-K: keys are sent to target-client, so they are looked up in the client's key table … If no keys are given
       and the command is bound to a key, then that key is used"; on a read-only client the command fails
  critical: "Client is read-only" is what the read-only client's terminal shows after switch-client -T already ran
            (G19); the leader example must NOT contain send-keys -K (the leader is not a member)
- url: https://man.openbsd.org/tmux.1#attach-session
  why: "-r: set the client as read-only" — ReadOnlyPtyClient repeats PtyClient.attach() with '-r'
  critical: a read-only client cannot type into the pane either (its plain keys change nothing anywhere)
- url: https://man.openbsd.org/tmux.1#assume-paste-time
  why: bound keys are never assumed to be pasted — two member bytes in one write are two presses (R7); only a
       BRACKETED paste (\x1b[200~ … \x1b[201~) bypasses bindings (R6)
  critical: the pane recorder has not enabled bracketed paste, so tmux strips the brackets and pastes the text
- url: https://man.openbsd.org/tmux.1#escape-time
  why: default 500 ms — an Escape byte swallows the next key (R13)
  critical: never send b"\x1b" in these tests
- url: https://man.openbsd.org/tmux.1#copy-mode
  why: copy-mode enters the pane's mode; in the emacs table 'q' is 'send-keys -X cancel' (list-keys -T copy-mode q)
  critical: the CLIENT table is what the plugin left (the group's table), not 'copy-mode' (R9); 'q' exits only
            once the client is in root (R11/R12)

- file: tests/brharness.py            # 964 lines, FROZEN (md5 acbb3dbe685c8906cfe919110b13e748) — DO NOT EDIT
  why: the only harness you may use
  pattern: |
    Workspace() 86 (LANG=C, PATH=/usr/bin:/bin); write_declarations(lines) 145; checkout() 160.
    Server(socket, env=ws.env, root=ws.root) 240; run(*args, check=True) 273 (returns CompletedProcess, text
      stdout/stderr); start_recorder(conf_lines) 462 (raw recorder pane '%0'); pane_bytes() 476; trace() 497;
      tables() 502 ({client_name: key_table}); load_entrypoint('explicit', checkout, declarations=path) 533.
    PtyClient(server) 588: attributes _server, _term, _rows, _cols, pid, tty, name, attached, _master, _buf, _eof;
      attach() 610 builds argv [tmux, -N, -S socket, -f conf_path, -u, attach-session, (-t session_id)] and
      forks; send(data) 679; read_until(pattern, timeout) 698 (raises HarnessError on timeout — the must-not
      idiom); wait_table(name, timeout) 730; close() 776; private _hangup()/_reap() usable from a subclass.
    Keymap(name, prefix, groups, root, repeat_ms, initial_ms) 908: declarations 917 ("bind-repeat k TABLE
      'set-option -ag @trace K'"), conf_lines 926 (ONLY 'set -g prefix C-b' or 'C-a' — it cannot express
      'prefix None' or a leader: hence RootLeaderKeymap overrides conf_lines), markers() 939, table_of() 945.
    Fixture.second_keymap(repeat_ms=600, initial_ms=None) 962 = Keymap('second', b'\x01', {'gamma': 'fg',
      'delta': 'h'}, {'r': 'R'}, …): prefix C-a; conf binds 'bind-key -T root r set-option -ag @trace R'.
    Constants REPEAT_MS 600, OBSERVE_TIMEOUT 5.0, FORBIDDEN_ENV, PANE_WIDTH/HEIGHT 80/24.
  gotcha: import works only because discovery uses '-s tests' (tests/ is not a package; never add __init__.py)

- file: plan/001_fdc5bc2c748f/P1M4T1S1/PRP.md     # the CONTRACT this item builds on (read "Implementation
  # Patterns & Key Details": the complete ProductCase). Helpers: load(km, declarations=None)  [start_recorder(
  # km.conf_lines) → write_declarations → load_entrypoint('explicit', …) → list-keys -T <table> precondition for
  # every table named in the declarations], attach() [asserts root, registers cleanup, appends to self.clients],
  # table(client), press(client, key, table) [send + wait_table], enter(client, key, table) [asserts root, presses
  # self.km.prefix then key], wait_trace(expected) [fails fast on overshoot], wait_pane(expected).
  why: S2's classes subclass ProductCase and call exactly these; load() takes ANY object with .conf_lines and
       .declarations — RootLeaderKeymap needs no change to it
  gotcha: never edit S1's class bodies or its four tests; only the import block gains four lines

- file: tests/test_control.py       # 74–128 ControlCase helpers; 222 the assertFalse(wait_until(…, 0.3)) idiom
  why: the must-not window idiom reused in no_change()/assert_no_message()

- file: README.md                   # 66 lines; line 21 "**Declaration rules.** …"; line 23 "- [Product
  # requirements](PRD.md)" (first bullet). The paragraph goes between them.
  why: DOCS Mode A; P1.M3.T4.S1's tests/test_packaging.py ReadmeRecipeTests only checks the Installation
       recipe lines — a new paragraph cannot break it, but run it
  gotcha: PRD.md and SPEC.md are human-owned: if you believe their wording should change, say so in your result

- docfile: plan/001_fdc5bc2c748f/P1M4T1S2/research/notes.md
  why: the measured facts R1–R14 and the decisions; probe scripts probe_br5.py (helpers setup/attach_ro/obs),
       probe_br5b.py, probe_br5c.py, probe_br5d.py with outputs probe_output*.txt
  section: "Facts" table — R4, R5, R9–R12, R14 above all

- docfile: plan/001_fdc5bc2c748f/architecture/spec_gaps.md
  why: G19 (read-only clients: send-keys -K errors after switch-client -T ran; document, no workaround),
       G20 (Tubular replaces the prefix mechanism; register tables before Tubular; avoid its style/prefix names),
       G15 (paste/Unicode: assert bytes, not decoding)
  section: rows G15, G19, G20
```

### Current Codebase tree (repository root; tests run as uid 1000, PATH=/usr/bin:/bin, LANG=C, `python3 -B`)

```bash
.
├── bind_repeat.tmux            # the product entry (committed, P1.M3 complete)
├── scripts/bind-repeat.sh      # the config-time adapter
├── README.md                   # 66 lines; this item adds ONE paragraph (Mode A)
├── PRD.md  SPEC.md             # read-only, human-owned
└── tests/
    ├── brharness.py            # FROZEN — md5 acbb3dbe685c8906cfe919110b13e748
    ├── test_input.py           # S1's module (ProductCase + 4 tests) — this item APPENDS to it
    └── test_*.py               # control, client, fixtures, isolation, key, member, registration, reload, server, table, packaging
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
├── README.md                   # M: + "**A different leader.**" paragraph (after Declaration rules)
└── tests/
    └── test_input.py           # M: + imports fcntl/pty/struct/termios; constants LEADER, BRACKETED_PASTE,
                                #    WIDE_MS, PANE_MODE; RootLeaderKeymap; ReadOnlyPtyClient; LeaderCase;
                                #    NativePrefixAndRootLeaderTests (2), PrefixDuringRepeatTests (3),
                                #    CopyModeMemberTests (1), ReadOnlyClientTests (1) — placed BEFORE the
                                #    `if __name__ == "__main__":` block, after S1's classes.
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL (R4): on 3.8a the native prefix pressed DURING an active group shows client_key_table 'prefix' but the
#   next key is judged at ROOT: members and prefix bindings reach the pane unfired, root shortcuts fire, the group
#   ends. Do not write an assertion from the man page ("looked up using key-table") — write it from R4.
# CRITICAL (R5): a ROOT-TABLE leader (bind-key -T root M-m switch-client -T prefix) fires from inside a group and
#   the next key IS looked up in prefix: leader + member = fresh entry (once), leader + other member = that group.
# CRITICAL: the next key after a prefix/leader press must be sent IMMEDIATELY after wait_table("prefix") — the
#   repeat timer still returns the client to root at repeat-time (F7); 2000 ms leaves ample margin.
# CRITICAL (R6): a bracketed paste ENDS the group (table root) and reaches the pane once; "gg" in one write is two
#   presses (R7) — different observables, do not confuse them.
# CRITICAL (R9–R12): copy-mode as a member leaves the CLIENT in the group's table; the first nonmember ends the
#   group; 'q' exits copy mode only when the client is in root. A 'q' pressed at once after 'v' is the nonmember.
# CRITICAL (R13): never send b"\x1b" (escape-time 500 ms swallows the next key). M-m is b"\x1bm" (ESC m): fine,
#   tmux decodes it as one Meta key.
# CRITICAL (R14): read-only clients cannot type into the pane either; their entry press shows "Client is read-only"
#   in the terminal output (read_until("read-only")), the table returns to root, the next key is error-free.
# CRITICAL (S1 F3/F7/F11 still apply): arrow keys are bytes; every entry starts from root; @trace is GLOBAL.
# GOTCHA: Keymap.conf_lines only emits 'prefix C-b'/'C-a' — that is why RootLeaderKeymap overrides conf_lines;
#   load() only needs km.conf_lines, km.declarations, and enter() needs km.prefix (b"\x1bm").
# GOTCHA: PtyClient.attach() has no flag for -r — ReadOnlyPtyClient repeats the fork with '-r' and keeps the
#   inherited send/read_until/wait_table/close. Register its cleanup with addCleanup BEFORE attach(); the server's
#   stop cleanup was registered first (LIFO: clients close first).
# GOTCHA: read_until() raises HarnessError on timeout — that IS the must-not idiom (assert_no_message).
# GOTCHA: the harness never fixed-sleeps; must-not windows are assertFalse(wait_until(..., 0.3)).
# GOTCHA: never %-format a string containing '#{…}' with a '%' inside; BRACKETED_PASTE uses b"%s" formatting with
#   bytes only. Run with python3 -B; no tests/__init__.py.
# GOTCHA: ruff default rules (E4, E7, E9, F): unused imports fail — all four new imports are used.
# GOTCHA: mutations below are temporary lines INSIDE the named test (after load()), removed by the inverse edit;
#   never git checkout/stash (S1's file may be uncommitted).
```

## Implementation Blueprint

### Data models and structure

The "models" are the constants, the keymap subclass and the client subclass:

```python
LEADER = b"\x1bm"                          # M-m on xterm-256color: the USER-owned root leader (R1/R5)
BRACKETED_PASTE = b"\x1b[200~%s\x1b[201~"  # bytes % bytes
WIDE_MS = 2000                             # repeat-time of every S2 sequence (R4–R14 were measured with it)
PANE_MODE = "#{pane_in_mode}"              # display-message -p -t %0
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PRECONDITION — run S1's module
  - RUN: python3 -B -m unittest discover -s tests -p 'test_input.py' -v  → "Ran 4 tests … OK"
  - IF ProductCase or a helper named in "All Needed Context" is missing: STOP and report.

Task 1: MODIFY tests/test_input.py — imports and constants
  - ADD to the import block: fcntl, pty, struct, termios (alphabetical with os/unittest; brharness last)
  - ADD the four constants after S1's SETTLE_S
  - PLACEMENT: header only; no other line of S1's code changes

Task 2: CREATE RootLeaderKeymap and ReadOnlyPtyClient (code below) in tests/test_input.py
  - FOLLOW pattern: brharness.Keymap (constructor signature) and brharness.PtyClient.attach() 610–676 (argv/fork)
  - DEPENDENCIES: Task 1
  - PLACEMENT: after S1's classes, before the __main__ block

Task 3: CREATE LeaderCase(ProductCase) with mode(), no_change(), assert_no_message(), replay_roles()
  - FOLLOW pattern: ProductCase helpers (bounded waits, fail messages that quote the observables)
  - DEPENDENCIES: Task 2

Task 4: CREATE the four test classes (7 tests) — code below
  - FOLLOW pattern: S1's TwoClientsTwoGroupsTests (one comment per press, long descriptive names)
  - DEPENDENCIES: Task 3

Task 5: MODIFY README.md — the "**A different leader.**" paragraph (text below) between the end of the
        "**Declaration rules.**" paragraph and the "- [Product requirements](PRD.md)" bullet
  - EDIT anchor (unique): "skips only that declaration.\n\n- [Product requirements](PRD.md)"
  - DOCS: Mode A — README only; PRD.md/SPEC.md untouched

Task 6: VALIDATE — Levels 1–4 below, three consecutive green runs, the four mutations
```

### Implementation Patterns & Key Details

```python
# ---- tests/test_input.py — APPENDED by P1.M4.T1.S2 (placed before `if __name__ == "__main__`:`) ------------
# header additions: import fcntl / import pty / import struct / import termios  (os, unittest, brharness: S1)

LEADER = b"\x1bm"                          # M-m on xterm-256color: the USER-owned root leader of the BR5 fixture
BRACKETED_PASTE = b"\x1b[200~%s\x1b[201~"  # what a terminal sends for a paste
WIDE_MS = 2000                             # repeat-time of the "during the group" sequences (research/notes.md R4–R14)
PANE_MODE = "#{pane_in_mode}"              # display-message -p -t %0: 1 while copy mode is active


class RootLeaderKeymap(brharness.Keymap):
    """BR5 (b): no native prefix (prefix None) and a USER-owned root leader M-m that enters the prefix table with
    switch-client -T prefix and nothing else (no send-keys -K: the leader is not a member). Same groups and root
    shortcut as Fixture.second_keymap(), so the keystroke script of (a) and (b) is literally the same. The frozen
    Keymap.conf_lines cannot express 'prefix None', hence the override."""

    def __init__(self, repeat_ms=brharness.REPEAT_MS):
        super().__init__("root_leader", LEADER, {"gamma": "fg", "delta": "h"}, {"r": "R"}, repeat_ms, None)

    @property
    def conf_lines(self):
        return ("set -g prefix None",
                "set -g repeat-time %d" % self.repeat_ms,
                "bind-key -T root r set-option -ag @trace R",
                "bind-key -T root M-m switch-client -T prefix")


class ReadOnlyPtyClient(brharness.PtyClient):
    """attach-session -r (spec_gaps G19). The frozen harness has no flag for it, so attach() is repeated here with
    '-r'; send, read_until, wait_table and close are inherited."""

    def attach(self, timeout=brharness.OBSERVE_TIMEOUT):
        srv = self._server
        if self.pid is not None or getattr(srv, "conf_path", None) is None:
            raise brharness.HarnessError("brharness: read-only client needs a started server")
        env = dict(srv._env)
        env["TERM"] = self._term
        for key in brharness.FORBIDDEN_ENV:
            env.pop(key, None)
        argv = [srv.tmux, "-N", "-S", srv.socket, "-f", srv.conf_path, "-u", "attach-session", "-r"]
        if getattr(srv, "session_id", None):
            argv += ["-t", srv.session_id]
        pid, master = pty.fork()
        if pid == 0:
            try:
                winsz = struct.pack("HHHH", self._rows, self._cols, 0, 0)
                fcntl.ioctl(0, termios.TIOCSWINSZ, winsz)
                os.execve(srv.tmux, argv, env)
            except BaseException:
                os._exit(127)
        self.pid, self._master = pid, master
        self._buf, self._eof = bytearray(), False
        self.tty = os.ptsname(master)
        if not brharness.wait_until(lambda: self.tty in srv.tables(), timeout):
            self._hangup()
            self._reap(timeout)
            raise brharness.HarnessError("brharness: read-only client not listed within %.1fs" % timeout)
        self.name, self.attached = self.tty, True
        return self


class LeaderCase(ProductCase):
    """P1.M4.T1.S2 base: the BR5 observables on top of ProductCase (research/notes.md R1–R14)."""

    def mode(self):
        """'1' while the recorder pane is in copy mode, '0' otherwise."""
        return self.srv.run("display-message", "-p", "-t", "%0", PANE_MODE).stdout.strip()

    def no_change(self, client, pane_bytes, trace, window=0.3):
        """Must-not window: neither @trace nor the pane may change (a discarded key leaves no trace at all)."""
        seen = [self.srv.trace(), self.srv.pane_bytes()]

        def changed():
            seen[0] = (self.srv.trace(), self.srv.pane_bytes())
            return seen[0] != (trace, pane_bytes)

        self.assertFalse(brharness.wait_until(changed, window),
                         "a discarded key changed @trace/pane: now %r, expected %r" % (seen[0], (trace, pane_bytes)))

    def assert_no_message(self, client, text, window=0.3):
        """Must-not window on the client's terminal: `text` must not appear (read_until raises on timeout)."""
        try:
            client.read_until(text, window)
        except brharness.HarnessError:
            return
        self.fail("%r appeared on client %s" % (text, client.name))

    def replay_roles(self):
        """THE keystroke script of (a) and (b): entry once, member repeat, nonmember to root and to the pane
        once, plain member in root, the root shortcut, the second group's entry point, leader + unbound key
        discarded. The entry key is self.km.prefix: C-a for (a), M-m for (b)."""
        client = self.attach()
        self.enter(client, "f", "gamma")            # entry: executed exactly once, nothing to the pane
        self.wait_trace("F")
        self.assertEqual(self.srv.pane_bytes(), b"")
        client.send("g")                            # bare g: member repeats natively
        self.wait_trace("FG")
        self.assertEqual(self.table(client), "gamma")
        client.send("h")                            # bare h: member of delta, NONMEMBER of gamma -> root, pane once
        client.wait_table("root")
        self.wait_trace("FG")
        self.wait_pane(b"h")
        client.send("f")                            # bare f in root: plain text, no re-entry
        self.wait_pane(b"hf")
        client.send("r")                            # the root shortcut in root: once
        self.wait_trace("FGR")
        self.assertEqual(self.table(client), "root")
        self.enter(client, "h", "delta")            # the second group's entry point through the same leader
        self.wait_trace("FGRH")
        self.press(client, self.km.prefix, "prefix")
        client.send("x")                            # leader + unbound key: discarded (tmux's own rule, R2)
        client.wait_table("root")
        self.no_change(client, b"hf", "FGRH")
        self.assertEqual(self.srv.pane_bytes(), b"hf")


class NativePrefixAndRootLeaderTests(LeaderCase):
    """BR5: the same script works with the native prefix and with a user-owned root leader; the product has no
    prefix of its own (R1, R2, R3)."""

    def test_same_script_with_the_native_prefix_c_a(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))   # prefix C-a; gamma {f, g}; delta {h}; r -> R
        self.assertEqual(self.srv.run("show-options", "-gv", "prefix").stdout.strip(), "C-a")
        self.replay_roles()

    def test_same_script_with_a_user_owned_root_leader_and_prefix_none(self):
        self.load(RootLeaderKeymap(repeat_ms=WIDE_MS))                  # prefix None; root M-m -> switch-client -T prefix
        self.assertEqual(self.srv.run("show-options", "-gv", "prefix").stdout.strip(), "None")
        self.replay_roles()
        client = self.clients[0]
        client.wait_table("root")
        client.send(b"\x01")                           # the old prefix key is not one any more: plain input, once
        self.wait_pane(b"hf\x01")
        self.wait_trace("FGRH")
        self.assertEqual(self.table(client), "root")


class PrefixDuringRepeatTests(LeaderCase):
    """What a leader pressed DURING an active group does on tmux 3.8a (the per-version re-entry notes), plus
    paste and Unicode (R4–R8)."""

    def test_native_prefix_during_a_group_does_not_re_enter(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))
        client = self.attach()
        self.enter(client, "f", "gamma")
        self.wait_trace("F")
        self.press(client, b"\x01", "prefix")         # the native prefix inside the window: table 'prefix'...
        client.send("g")                              # ...but the next key is judged at root: member g -> the pane
        client.wait_table("root")
        self.wait_pane(b"g")
        self.wait_trace("F")
        client.send("f")                              # and a bare member afterwards does not fire
        self.wait_pane(b"gf")
        self.wait_trace("F")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FF")
        self.press(client, b"\x01", "prefix")
        client.send("h")                              # h IS bound in prefix (delta's entry): not fired either
        client.wait_table("root")
        self.wait_pane(b"gfh")
        self.wait_trace("FF")
        self.assertEqual(self.table(client), "root")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFF")
        self.press(client, b"\x01", "prefix")
        client.send("f")                              # not a re-entry
        client.wait_table("root")
        self.wait_pane(b"gfhgf")
        self.wait_trace("FFF")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFFF")
        self.press(client, b"\x01", "prefix")
        client.send("r")                              # judged at root: the root shortcut fires once
        self.wait_trace("FFFFR")
        client.wait_table("root")
        self.assertEqual(self.srv.pane_bytes(), b"gfhgf")

    def test_root_leader_during_a_group_re_enters(self):
        self.load(RootLeaderKeymap(repeat_ms=WIDE_MS))
        client = self.attach()
        self.enter(client, "f", "gamma")
        self.wait_trace("F")
        self.press(client, LEADER, "prefix")          # the leader is a ROOT binding: it fires from inside the group
        client.send("f")                              # and the next key IS looked up in prefix: a fresh entry
        client.wait_table("gamma")
        self.wait_trace("FF")                         #   'FFF' fails here: entry once
        client.send("g")
        self.wait_trace("FFG")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFGF")
        self.press(client, LEADER, "prefix")
        client.send("g")                              # another member through its prefix binding
        client.wait_table("gamma")
        self.wait_trace("FFGFGG")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFGFGGF")
        self.press(client, LEADER, "prefix")
        client.send("h")                              # and another GROUP through the leader
        client.wait_table("delta")
        self.wait_trace("FFGFGGFH")
        self.assertEqual(self.srv.pane_bytes(), b"")

    def test_paste_and_unicode_reach_the_pane_once_and_end_the_group(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))
        client = self.attach()
        self.enter(client, "f", "gamma")
        self.wait_trace("F")
        client.send(BRACKETED_PASTE % b"g")          # a paste is not a member press (R6)
        client.wait_table("root")
        self.wait_pane(b"g")
        self.wait_trace("F")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FF")
        client.send("gg")                            # two bytes in one write: two presses (R7), not a paste
        self.wait_trace("FFGG")
        self.assertEqual(self.table(client), "gamma")
        self.assertEqual(self.srv.pane_bytes(), b"g")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFGGF")
        client.send("é")                              # LANG=C: the UTF-8 bytes, a nonmember (R8)
        client.wait_table("root")
        self.wait_pane(b"g\xc3\xa9")
        self.wait_trace("FFGGF")
        client.send(BRACKETED_PASTE % b"\x01f")      # a prefix inside a paste is not a prefix
        self.wait_pane(b"g\xc3\xa9\x01f")
        self.wait_trace("FFGGF")
        self.assertEqual(self.table(client), "root")


class CopyModeMemberTests(LeaderCase):
    """A member command may change tables; the plugin neither helps nor interferes (PRD §4: no copy-mode
    integration). Measured on 3.8a: R9–R12."""

    def test_copy_mode_member_stays_in_the_group_until_a_nonmember_then_q_exits(self):
        km = brharness.Fixture.second_keymap(repeat_ms=WIDE_MS)
        self.load(km, km.declarations + ("bind-repeat v view 'copy-mode'",))
        client = self.attach()
        self.enter(client, "v", "view")
        self.assertEqual(self.mode(), "1")            # copy mode is active on the recorder pane...
        self.assertEqual(self.table(client), "view")  # ...while the CLIENT stays in the group's table
        self.assertEqual(self.srv.trace(), "")
        client.send("f")                              # member of gamma: not fired; the nonmember ends the group
        client.wait_table("root")
        self.no_change(client, b"", "")
        self.assertEqual(self.mode(), "1")            # copy mode itself is untouched
        client.send("q")                              # in root, q is copy mode's cancel
        self.assertTrue(brharness.wait_until(lambda: self.mode() == "0"), "q did not leave copy mode")
        client.send("q")                              # plain text again
        self.wait_pane(b"q")
        client.wait_table("root")
        self.enter(client, "f", "gamma")              # nothing stale: a fresh entry works
        self.wait_trace("F")
        client.wait_table("root")
        self.enter(client, "v", "view")
        client.send("q")                              # q AT ONCE is a NONMEMBER of view: the group ends...
        client.wait_table("root")
        self.assertEqual(self.mode(), "1")            # ...and copy mode stays
        client.send("q")                              # the second q, from root, exits
        self.assertTrue(brharness.wait_until(lambda: self.mode() == "0"), "second q did not leave copy mode")
        self.wait_trace("F")
        self.assertEqual(self.srv.pane_bytes(), b"q")


class ReadOnlyClientTests(LeaderCase):
    """attach -r (spec_gaps G19): the entry press is refused by tmux after switch-client -T already ran; the
    client recovers on the next key. Documented, not worked around (PRD forbids interceptors)."""

    def test_read_only_client_shows_the_error_and_recovers_on_the_next_key(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))
        writer = self.attach()
        reader = ReadOnlyPtyClient(self.srv)
        self.addCleanup(reader.close)
        reader.attach()
        self.assertEqual(self.srv.run("list-clients", "-t", reader.name, "-F", "#{client_readonly}").stdout.strip(), "1")
        for attempt in (1, 2):                        # refused, then recovered and refused again
            self.press(reader, b"\x01", "prefix")     # switch-client -T is allowed for a read-only client...
            reader.send("f")                          # ...send-keys -K is not: the error reaches ITS terminal
            reader.read_until("read-only")
            self.assertEqual(self.table(reader), "root")
            self.assertEqual((self.srv.trace(), self.srv.pane_bytes()), ("", b""))
            reader.send("g")                          # the next key: no second error, nothing anywhere
            self.assert_no_message(reader, "read-only")
            self.assertEqual(self.table(reader), "root")
        self.enter(writer, "f", "gamma")              # the writable client is unaffected
        self.wait_trace("F")
        reader.send("g")
        self.no_change(reader, b"", "F")
        self.assertEqual((self.table(writer), self.table(reader)), ("gamma", "root"))
```

README paragraph (README.md, inserted between the "**Declaration rules.**" paragraph and the bullets; the
edit anchor is `skips only that declaration.\n\n- [Product requirements](PRD.md)`):

```markdown
**A different leader.** The plugin never sets or assumes a prefix: it binds in whatever table tmux uses as `prefix`. To enter your groups from a root key of your own instead, keep the leader user-owned and make it enter that table and nothing else — no `send-keys -K`, because the leader is not a member:

```tmux
set -g prefix None
bind-key -T root M-m switch-client -T prefix
```

`M-m` then `f` now enters `f`'s group exactly as `prefix f` would (tested on tmux 3.8a). Two things measured on that version while a group is still active: the native prefix shows `prefix` but the next key is judged at root — a root shortcut fires, a member or another prefix binding does not, the key reaches the pane and the group ends — so wait for the group to end before starting a new sequence; a root leader such as `M-m` does re-enter, so `M-m` then a member is a fresh entry. After either leader an unbound key is discarded, as in tmux itself. A read-only client (`attach -r`) sees `Client is read-only` on the entry press and runs nothing; it works again on the next key. With [Tubular](https://github.com/dabstractor/tubular-tmux), register the exact table before Tubular loads and keep table names distinct from Tubular's style and leader names.
```

### Integration Points

```yaml
DATABASE: none
CONFIG: none   # the server conf is the keymap's conf_lines; the leader and prefix None are USER config, never installed by the plugin
ROUTES: none   # test infrastructure + one README paragraph; no user-facing, option, alias or hook change
DOCS: README.md — Mode A paragraph above (the only documentation change of this item)
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
ruff check tests/test_input.py            # Expected: silent (default rules: E4, E7, E9, F)
python3 -B -c "import ast; ast.parse(open('tests/test_input.py').read())"   # Expected: no output
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_input.py' -v
# Expected: S1's 4 tests + test_same_script_with_the_native_prefix_c_a, test_same_script_with_a_user_owned_root_leader_…,
#           test_native_prefix_during_a_group_does_not_re_enter, test_root_leader_during_a_group_re_enters,
#           test_paste_and_unicode_…, test_copy_mode_member_…, test_read_only_client_… — "Ran 11 tests … OK", zero skips.
# Each test owns a fresh server; the S2 tests wait for native expiries (repeat-time 2000): the module takes ≈ 40–60 s.
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_input.py' 2>&1 | tail -n 1; done   # OK ×3
```

Failures and what they mean: `client … is in table 'root', never 'prefix'` after a leader press → the root
binding is missing or the leader bytes are wrong (M-m must be `b"\x1bm"`); `client is not in root: wait for the
native expiry first` → a missing `wait_table("root")` before an entry (S1 F7); `@trace is 'FFF', expected 'FF'` →
the leader executed the member twice (a `-K` crept into the leader); `a discarded key changed @trace/pane` → the
unbound key after the leader was delivered or fired (product interception — BR3/BR5 violation); `q did not leave
copy mode` → the client was not in root when `q` was sent; `read-only` not seen within 5 s → the read-only client
did not attach with `-r` (check `client_readonly`).

### Level 3: Integration Testing (System Validation)

```bash
python3 -B -m unittest discover -s tests -v 2>&1 | tail -n 5                 # whole suite OK, zero failures/errors/skips
python3 -B -m unittest discover -s tests -p 'test_packaging.py' 2>&1 | tail -n 3   # README recipe test still OK
md5sum tests/brharness.py                                                    # acbb3dbe685c8906cfe919110b13e748
grep -n "A different leader" README.md                                       # one line, between Declaration rules and the bullets
git status --porcelain | grep -v '^.. plan/'                                 #  M README.md, ?? tests/test_input.py (+ parallel items only)
# The measured facts still hold on the current product (regression shows here first):
python3 -B plan/001_fdc5bc2c748f/P1M4T1S2/research/probe_br5d.py | head -n 8   # D1/D2 as in research/notes.md R11/R12
```

### Level 4: Creative & Domain-Specific Validation (mutations — each MUST fail a named test)

Add one line as the FIRST statement after `self.load(...)` in the named test, run the module, observe the named
failure, then remove it by the inverse edit (never `git checkout`/`git stash`):

```python
# M1 — the user's leader disappears: test_root_leader_during_a_group_re_enters fails at press(..., "prefix")
#      ("never 'prefix'"), and test_same_script_with_a_user_owned_root_leader_… fails at its first enter()
self.srv.run("unbind-key", "-T", "root", "M-m")
# M2 — a hardcoded prefix sneaks in: test_same_script_with_a_user_owned_root_leader_… fails at wait_pane(b"hf\x01")
#      (C-a is the prefix again: the pane never gets \x01)
self.srv.run("set-option", "-g", "prefix", "C-a")
# M3 — the member command no longer enters copy mode: test_copy_mode_member_… fails at assertEqual(self.mode(), "1")
self.srv.run("bind-key", "-r", "-T", "view", "v", "set-option -ag @trace V")
# M4 — prove "judged at root": a root binding for g fires after the prefix-in-group:
#      test_native_prefix_during_a_group_does_not_re_enter fails at wait_trace("F") ("@trace is 'FX'")
self.srv.run("bind-key", "-T", "root", "g", "set-option -ag @trace X")
```

Expected: `FAILED (failures=1)` with the named test each time; `OK` again after the inverse edit.

## Final Validation Checklist

### Technical Validation

- [ ] `ruff check tests/test_input.py` silent
- [ ] `python3 -B -m unittest discover -s tests -p 'test_input.py' -v` → `Ran 11 tests … OK`, zero skips, three consecutive runs
- [ ] Full suite `python3 -B -m unittest discover -s tests -v` → OK; `test_packaging.py` OK
- [ ] `md5sum tests/brharness.py` → `acbb3dbe685c8906cfe919110b13e748` (untouched)

### Feature Validation

- [ ] All seven Success Criteria bullets met exactly (trace, tables, pane bytes, pane_in_mode, read-only terminal)
- [ ] Every assertion reads an observable — none parses `list-keys` output
- [ ] Level 4 mutations M1–M4 each fail a named test
- [ ] No `time.sleep`, no `b"\x1b"` key; must-not windows are `assertFalse(wait_until(...))` / `read_until` timeouts
- [ ] README paragraph present verbatim; PRD.md/SPEC.md unchanged (`git status` shows no edit to them)

### Code Quality Validation

- [ ] S1's `ProductCase` and its 4 tests unchanged except the four added imports; new code sits before the `__main__` block
- [ ] `RootLeaderKeymap` reuses `Keymap` (only `conf_lines` overridden); `ReadOnlyPtyClient` reuses `PtyClient` (only `attach`)
- [ ] No `tests/__init__.py`; no `__pycache__` left (run with `-B`); probes stay in `plan/…/P1M4T1S2/research/`

### Documentation & Deployment

- [ ] README: the paragraph states the user-owned example, the 3.8a re-entry facts (native vs leader), the discard
      rule, the read-only limit and the Tubular note — and nothing the tests did not measure
- [ ] Nothing new to configure: the leader and `prefix None` are the USER's config, never installed by the plugin
- [ ] If the measured R4/R5 facts suggest a PRD/SPEC wording change, it is REPORTED in the result, not edited

---

## Anti-Patterns to Avoid

- ❌ Don't assert the man-page sentence ("the next key will be looked up using key-table") for the native prefix
  inside a group — on 3.8a the next key is judged at root (R4); assert the measured behavior
- ❌ Don't give the README leader a `send-keys -K` — the leader is not a member; that would be a second dispatcher
- ❌ Don't edit `tests/brharness.py` to add a `prefix None` fixture or an `-r` flag — subclass `Keymap`/`PtyClient`
- ❌ Don't press a key more than one repeat window after the prefix/leader — send it right after `wait_table("prefix")`
- ❌ Don't send `Escape` between keys (escape-time swallows the next key) or key names instead of bytes
- ❌ Don't expect the client in `copy-mode` after a `copy-mode` member — it stays in the group's table; `q` exits
  only from root, and a `q` pressed at once is the nonmember that ends the group
- ❌ Don't `time.sleep` or bare-read the read-only client's pty — `read_until` / `assert_no_message` are bounded
- ❌ Don't edit PRD.md or SPEC.md to "fix" their wording — report it

---

**Confidence Score**: 8/10 — every expected value was measured on the real product (notes.md R1–R14, four probe
scripts with outputs), S1's `ProductCase` is a written contract, the harness is frozen and its API enumerated, and
the complete code and README text are given. Residual risks: S1's landed helpers differing from its PRP (the
precondition run turns that into an immediate, legible failure) and one inferred sequence (leader + `h` from inside
gamma, R5 variant — the same prefix-binding path measured for `g` and for `M-m h` from root).
