---
name: "PRP P1.M2.T2.S3 — Reload, replacement and collision semantics (tests/test_reload.py, adapter comment)"
description: |
Proves BR7 at the adapter level with a NEW `tests/test_reload.py` (unittest, stdlib only: 1 shim test + 7 private-server
tests through the REAL adapter `sh scripts/bind-repeat.sh s<sock> k<key> t<table> c<command> x`): three declarations add
exactly their six `list-keys` lines and remove nothing; three unchanged re-declarations reproduce the snapshot
(keys, aliases, options) and hooks byte for byte; a cold server equals a three-times-reloaded server; a changed
COMMAND replaces only that member line (the dispatcher bytes are identical); a KEY moved from `alpha` to `beta`
retargets `prefix KEY` and leaves `alpha KEY` (documented, not fixed); unrelated alias/binding/option/hook survive
declare + reload + edit + move; an explicit later user bind wins until the declaration runs again (never `root`);
a user's prior binding for the declared key is replaced, its neighbour is not. At the argv level a reload issues the
same five tmux calls again and never unbinds, writes an option or reads anything but the key-table probe (no registry).
The adapter gains NO logic: reload semantics are native `bind-key` replacement (SPEC "Reload and removal"), so the only
script change is replacing S2's stale `# P1.M2.T2.S3: … go here` marker with a comment that records that decision.
---

## Goal

**Feature Goal**: turn the SPEC's "Reload and removal" contract into executable BR7 evidence against the real
adapter on a private tmux 3.8a server, so that P1.M4.T2.S1 (cold start via both recipes, keymap snapshot) reuses the
helpers and P1.M5.T3.S1 can document the semantics from passing tests instead of prose.

**Deliverable**: CREATE `tests/test_reload.py` (8 tests: `ReloadShimTests(AdapterCase)` ×1, `ReloadOnServerTests(ReloadCase)`
×7 — complete file under "Implementation Patterns"); MODIFY `scripts/bind-repeat.sh` (comment-only: the last line,
S2's S3 marker, becomes the three-line comment under Task 3 — no behaviour change). No README, PRD or SPEC change
(DOCS: none — P1.M5.T3.S1 owns the README wording; report the semantics in the result).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_reload.py' -v` → `Ran 8 tests … OK` three
times, zero skips; `test_dispatcher.py` 10 OK, `test_member.py` 9 OK, `test_table.py` 8 OK, `test_adapter.py` 9 OK,
`test_key.py` 6 OK; full suite green from the repo root; `shellcheck scripts/bind-repeat.sh` clean, bashism grep 0;
`ruff check tests/test_reload.py` clean; `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748` unchanged;
Level 4 mutations (a)–(c) each fail at least the named tests on a scratch copy; `git status --porcelain | grep -v '^.. plan/' | grep -v '__pycache__'`
shows exactly ` M scripts/bind-repeat.sh` and `?? tests/test_reload.py`.

## User Persona

**Target User**: the implementing agent; then P1.M4.T2.S1 (imports `diff`, `squash`, `sections`, `pair`, `lines_for`,
`DECLARATIONS`, `ReloadCase`), P1.M4.T2.S3 (two servers), P1.M5.T3.S1 (README reload/removal wording), the end user
who reloads a declarations file several times or edits it.

**Use Case**: a user sources their declarations file on a cold server, then again after each edit; keys move between
groups; other configuration binds the same keys before or after. The product must behave exactly like tmux's own
`bind-key`: same result after one or N reloads, only the re-declared entries change, last bind wins.

**User Journey**: (1) `source-file repeat-keys.conf` → each `bind-repeat` line runs the adapter once (probe, member,
member proof, dispatcher, dispatcher proof) → (2) the user sources it twice more → nothing changes (snapshot identical)
→ (3) they edit one COMMAND and source again → exactly that member line differs → (4) they move `X` from `alpha` to
`beta` → `prefix X` now enters `beta`; `alpha X` still exists, as the SPEC documents ("remove that entry yourself")
→ (5) a later `bind-key -T prefix … X …` from another file wins until the declaration runs again.

**Pain Points Addressed**: a hidden registry that remembers declarations would "clean up" moved keys and break
SPEC/PRD §4 ("No attempt to back up and reconstruct someone else's keymap"); a reload that skips already-bound keys
would leave a user's later bind in place instead of restoring the declared entry; a reload that unbinds first would
momentarily remove bindings and could kill a group entry that the SPEC says must stay. Tests pin all three away.

## Why

- **Business value**: BR7 ("Reloading unchanged declarations is idempotent. Updated commands replace old ones. Preserve
  unrelated aliases, bindings, options and hooks") is a release requirement whose evidence is "Cold start, three
  reloads, edit and collision fixtures" — this item produces exactly those fixtures at the adapter level.
- **Integration**: consumes the complete pair installed by P1.M2.T2.S1 (`bind_member`) + S2 (`bind_dispatcher`) and
  the snapshot tooling of P1.M1.T1.S4 (`brharness.Server.snapshot`); adds no tmux call, no option, no hook.
- **Problems solved**: documents (in code and tests) that reload semantics are native and imperative, so no later item
  adds a registry; gives P1.M4.T2.S1 a byte-exact diff oracle to reuse through the real entry point.

## What

1. **Input**: globals and the five-call shape exactly as S2 leaves them per accepted declaration — `show-options -gv
   key-table` (probe), `bind-key -r -T TABLE -- KEY_ARG COMMAND`, `list-keys -1 -T TABLE -- KEY_ARG`,
   `bind-key -T prefix -- KEY_ARG switch-client -T TABLE '\;' send-keys -K '\;' refresh-client`,
   `list-keys -1 -T prefix -- KEY_ARG`. The adapter is invoked directly (`SH SCRIPT + fields(...)`) because the alias
   arrives in P1.M3.
2. **Logic (verified, tmux 3.8a — research/notes.md §1)**:

| Scenario | Snapshot result | Exact lines (`list-keys -1 -T T -- K`) |
| --- | --- | --- |
| 3 new keys (`a`,`b` in alpha, `e` in beta) on a server with unrelated state | +6 lines, −0 | `bind-key -r -T alpha a set-option -ag @trace A`, `bind-key  -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client` (TWO spaces) … |
| same declarations ×3 | bytes identical (keys, aliases, options, hooks) | same |
| cold server (one pass) vs reloaded server (three passes) | bytes identical | same |
| COMMAND of `b` edited | −1 old member, +1 new member; dispatcher bytes unchanged | `bind-key -r -T alpha b set-option -ag @trace B2` |
| `X` in alpha, then `X` in beta | −1 `prefix X → alpha`, +1 `beta X` member, +1 `prefix X → beta`; `alpha X` stays | `bind-key  -T prefix X switch-client -T beta …` |
| user later binds `prefix a`, `alpha a`, `root a` | user's lines win; after re-declaring `a` the pair is back to the clean bytes and `root a` is untouched | `bind-key  -T prefix a display-message mine` → dispatcher again |
| user's PRIOR `prefix a` / `alpha a` | replaced by the declaration; `prefix b` (user) untouched | −2 user lines, +2 product lines |

3. **Output**: BR7 evidence; reusable helpers (contract under Integration Points).
4. **Out of scope**: the alias-level reload of P1.M3.T2.S4; declarations-file loading (P1.M3.T3); PTY behaviour
   (P1.M4.T1); the README (P1.M5.T3.S1). No adapter behaviour change (no registry, no pre-unbind, no "already bound" skip).

### Success Criteria

- [ ] `tests/test_reload.py` has exactly the 8 tests below and passes 3× (`Ran 8 tests`, `OK`, zero skips)
- [ ] Three declarations: `diff` of the full snapshot = exactly the six squashed product lines added, nothing removed; per key the two `-1` lines byte-exact (member ONE space, dispatcher TWO)
- [ ] Three unchanged re-declarations: snapshot bytes and `show-hooks -g` identical to the first pass; a second (cold) server with one pass equals the three-pass server byte for byte
- [ ] Edited COMMAND: exactly one member line removed and one added; `prefix b` still the byte-identical dispatcher
- [ ] Moved KEY: `prefix X → beta`, `alpha X` remains, `beta X` added; the SPEC `unbind-key -q` recipe removes exactly those two and nothing else
- [ ] Unrelated alias (`command-alias[6] "my-alias=display-message alias-ok"`), `root F9`, `prefix y`, `status-left user` and the `after-select-pane` hook survive declare + reload + edit + move: aliases/options sections byte-identical, hooks identical, added lines exactly the nine final product lines, none removed
- [ ] Explicit later binds win; re-declaring restores the pair to the clean bytes; `root a` never touched
- [ ] Shim: three reloads issue the identical five-call sequence each time; a table move changes only the TABLE operands; `install_calls() == []` (no unbind-key / set-option / registry read)
- [ ] `scripts/bind-repeat.sh`: comment-only diff (S2 marker → decision comment); `sh -n`, shellcheck clean; bashism grep 0; sibling suites unchanged and green

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete test file, the exact comment replacement, every tmux rendering observed on 3.8a (padded full
listing vs `-1` per-key lines, two-space dispatcher, `unknown key:` on absence, alias and hook syntax), the list of
keys tmux pre-binds in `prefix` (so "adds six lines, removes nothing" is literally true for a/b/e/X), the preflight
that proves S2 landed, and verified mutations. Residual dependency: S2's importable names (`DISPATCH_ARGV`,
`PREFIX_LIST_ARGV`) — pinned by its PRP contract and checked in Task 0.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: tests/test_reload.py   (does not exist yet — CREATE it from "Implementation Patterns" verbatim)
  why: the deliverable. Shim test through AdapterCase; server tests through the real adapter on brharness servers.
- file: scripts/bind-repeat.sh   (state after P1.M2.T2.S2 — Task 0 proves it)
  why: behaviour-identical after this item. Its LAST line is S2's marker `# P1.M2.T2.S3: reload, replacement and
       collision semantics go here (the pair above is complete; re-binding replaces).` preceded by `bind_dispatcher`.
       Replace only that line (Task 3). Nothing above `bind_member`'s call changes; no new tmux call anywhere.
  gotcha: `set -u`; POSIX sh; `# shellcheck` discipline — the new lines are comments only.
- file: plan/001_fdc5bc2c748f/P1M2T2S2/PRP.md   ("What" table, "Contract" under Integration Points, the complete tests/test_dispatcher.py)
  why: the contract this item consumes: call order probe → member bind → member proof → dispatcher bind → prefix
       proof; `LISTED = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client"`;
       `DispatcherOnServerTests.setUp/start/adapter/line` is the pattern `ReloadCase` follows; its
       `test_pair_is_listed_verbatim_and_replaced_on_rerun` already notes "old member stays (S3's business)".
  gotcha: S2 is being implemented in parallel — if `bind_dispatcher` or tests/test_dispatcher.py are missing, STOP.
- file: tests/test_adapter.py   (SH, SCRIPT, AdapterCase, fields(), INSTALL, install_calls())
  why: `AdapterCase` = private Workspace + recording PATH shim (`SHIM`); `run_adapter(args)` → CompletedProcess;
       `tmux_argv()` → list of argv lists; `install_calls()` = everything that is neither the probe nor a bind-key/
       list-keys call — the "no registry" oracle. `fields(key, table, command, extra, socket)` builds the five tags.
  gotcha: never invoke the script by path in the shim tests; the shim log accumulates within a test (slice by `before`).
- file: tests/test_member.py   (MemberOnServerTests, PROBE_ARGV, BIND_ARGV, LIST_ARGV)
  why: PROBE_ARGV/BIND_ARGV/LIST_ARGV are importable and use socket `/tmp/br.sock` == `fields()` default.
       `BIND_ARGV` = `[-N, -S, sock, bind-key, -r, -T, TABLE, --, KEY, COMMAND]` (TABLE at index 6);
       `LIST_ARGV` = `[-N, -S, sock, list-keys, -1, -T, TABLE, --, KEY]` (TABLE at index 6).
- file: tests/test_dispatcher.py   (DISPATCH_ARGV 16 elements: TABLE at index 10, KEY_ARG at 7, '\;' at 11 and 14; PREFIX_LIST_ARGV)
  why: the argv constants the shim test compares against (import, never copy).
- file: tests/brharness.py   (Workspace, Server.run/start/snapshot, ENV_WHITELIST, SNAPSHOT_SECTIONS)
  why: `Server.snapshot()` returns bytes = `# list-keys\n<full list-keys>` + `# show-options -s command-alias\n…` +
       `# show-options -g\n…` — the byte-comparable oracle. `Server.run(*argv, check=True)` returns a text
       CompletedProcess and raises on nonzero. `start(conf_lines, pane_command)` starts the pinned server once.
  gotcha: never edit brharness.py; hooks are NOT in the snapshot — capture `run("show-hooks", "-g").stdout` yourself;
         teardown is `addCleanup(srv.stop)` / `addCleanup(ws.close)`; never `kill-server`.
- file: SPEC.md   (lines 96–107 "Reload and removal")
  why: the contract being pinned: "Unchanged reloads produce exactly one alias and the same two bindings per key. A
       declaration replaces the corresponding prefix key and (TABLE, KEY) only. Last explicit binding wins. Moving a key
       to a different group does not remove its old group entry; remove that entry yourself. This is deliberately
       imperative, not a hidden registry"; the `unbind-key -q -T resize-repeat Left` / `unbind-key -q -T prefix Left` recipe.
- file: plan/001_fdc5bc2c748f/P1M2T2S3/research/notes.md   (§1 table of verified facts, transcripts)
  why: every byte the tests assert was observed there on tmux 3.8a.
- url: https://man.openbsd.org/tmux.1#bind-key
  why: "bind-key … replaces any existing binding" — replacement is native; `-r` repeat flag.
  critical: `bind-key -T prefix -- K cmd` REPLACES `prefix[K]` even if a previous binding was `-r` or non-`-r`.
- url: https://man.openbsd.org/tmux.1#list-keys
  why: `-1` = "list only the first matching key" (NOT a format flag) → always pass `-T TABLE -- KEY`; `-N` in the
       adapter's calls is the CLI-wide "do not start a server" flag, not a list-keys option.
  critical: the FULL listing pads its columns (`bind-key    -T prefix       a     …`); the per-key `-1` listing is
       compact with TWO spaces after `bind-key` for a non-repeatable binding, ONE for `-r`.
- url: https://man.openbsd.org/tmux.1#set-option
  why: server array append syntax `set-option -s -a command-alias 'name=cmd'`; `set-hook -g NAME command`.
- url: https://man.openbsd.org/tmux.1#unbind-key
  why: `-q` silences "unknown key" errors — SPEC's recipe is safe when an entry is already gone (exit 0, verified).
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, Python 3.14, unittest, stdlib only)
scripts/
  bind-repeat.sh      # P1.M2.T1 validators + S1 bind_member + S2 bind_dispatcher; LAST line = S2's S3 marker (quoted above)
tests/
  test_adapter.py     # AdapterCase, fields, PROBE, INSTALL, install_calls(), SHAPE (9 tests)
  test_key.py test_table.py test_member.py test_dispatcher.py   # 6 / 8 / 9 / 10 tests (S1, S2)
  test_reload.py      # does not exist yet (this item creates it)
  brharness.py test_isolation.py test_server.py test_client.py test_fixtures.py test_control.py   # untouched
plan/001_fdc5bc2c748f/P1M2T2S3/research/   # notes.md, probe.sh, probe2.sh, transcript.txt, transcript2.txt
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
scripts/
  bind-repeat.sh      # MODIFIED (comment only): last line → the three-line reload-semantics decision comment
tests/
  test_reload.py      # NEW: ReloadShimTests (argv-level no-registry proof) + ReloadCase/ReloadOnServerTests (BR7 fixtures)
  everything else     # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: full `list-keys` output is PADDED (`bind-key    -T prefix       a                         switch-client …`).
#   Never hand-format those lines. Compare snapshots byte-for-byte for identity, and compare DIFF lines only after
#   squash(): " ".join(line.split()). Exact bytes come from `list-keys -1 -T TABLE -- KEY` (compact form).
# CRITICAL: `list-keys -1` with no key prints ONE line (the first match) — -1 limits, it does not format.
# CRITICAL: a bare server's `prefix` table pre-binds C D E L M T c d f g i l m n o p q r s t w x z and punctuation.
#   Use only never-bound keys for "adds six lines, removes nothing": a b e h j k u v y and most capitals (X, A, B …).
# CRITICAL: alias syntax is `set-option -s -a command-alias 'name=command args'` — `set -s -a name …` is "invalid option".
# CRITICAL: hooks are not in Server.snapshot(); capture `run("show-hooks", "-g").stdout` separately.
# CRITICAL: table names longer than 12 chars widen the padded column of EVERY list-keys line → keep alpha/beta/gamma.
# CRITICAL: do not add logic to the adapter (registry, pre-unbind, "skip if bound"). SPEC: imperative, no registry.
# GOTCHA: two servers in one test = two Workspaces (each owns its tmp root); `Server.start` refuses a second call.
# GOTCHA: Server.run raises on nonzero — pass check=False only for the expected `unknown key:` absence check.
# GOTCHA: running the full suite from a SCRATCH COPY fails test_repo_root_points_at_the_checkout — scratch copies are
#   for mutations only. Never create tests/__init__.py or a root-level *.tmux. dash is not installed: POSIX by inspection.
```

## Implementation Blueprint

### Data models and structure

```python
# tests/test_reload.py
MEMBER       = "bind-key -r -T %s %s %s"                                              # TABLE, KEY, COMMAND — ONE space
DISPATCHER   = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client"   # KEY, TABLE — TWO spaces
CALLS        = [PROBE_ARGV, BIND_ARGV, LIST_ARGV, DISPATCH_ARGV, PREFIX_LIST_ARGV]   # one accepted declaration (S1/S2)
DECLARATIONS = (("a", "alpha", "set-option -ag @trace A"), ("b", "alpha", "set-option -ag @trace B"),
                ("e", "beta", "set-option -ag @trace E"))                           # never-bound keys only
squash(line) -> collapsed whitespace; sections(snapshot_bytes) -> {header: [lines]}; diff(before, after) -> (removed, added)
pair(key, table, command) -> [member line, dispatcher line]; lines_for(declarations) -> sorted squashed lines
class ReloadCase(unittest.TestCase): server() / start(srv) / adapter(key, table, command, target) / declare(declarations, target) / state(target)
class ReloadShimTests(AdapterCase): 1 test     class ReloadOnServerTests(ReloadCase): 7 tests
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes) — proves S2 landed exactly as its PRP says; STOP and report on any drift
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/' | grep -v '__pycache__'
        # expected: EMPTY. If it lists scripts/bind-repeat.sh, tests/test_member.py, tests/test_table.py, README.md or
        # tests/test_dispatcher.py (S2 still uncommitted) → STOP and report "P1.M2.T2.S2 not landed".
  - RUN: grep -c '^bind_dispatcher$' scripts/bind-repeat.sh; tail -1 scripts/bind-repeat.sh
        # 1 ; EXACTLY: # P1.M2.T2.S3: reload, replacement and collision semantics go here (the pair above is complete; re-binding replaces).
  - RUN: grep -cE 'tmux -N -S "\$SOCKET" (unbind-key|set-option|show-hooks|show-options -s|command-alias)' scripts/bind-repeat.sh   # 0 real call lines (S2's two 'undo it with: tmux unbind-key …' diagnostic STRINGS are expected and untouched; the oracle is install_calls() == [])
  - RUN: PYTHONPATH=tests python3 -c "from test_dispatcher import DISPATCH_ARGV, PREFIX_LIST_ARGV; from test_member import PROBE_ARGV, BIND_ARGV, LIST_ARGV; assert len(DISPATCH_ARGV) == 16 and DISPATCH_ARGV[10] == 'resize-repeat' and DISPATCH_ARGV[7] == 'Left'; assert BIND_ARGV[6] == LIST_ARGV[6] == 'resize-repeat' and len(BIND_ARGV) == 10 and len(LIST_ARGV) == 9; print('contract ok')"
  - RUN: md5sum tests/brharness.py        # acbb3dbe685c8906cfe919110b13e748
  - RUN: python3 -B -m unittest discover -s tests -p 'test_[adkmt]*.py' 2>&1 | tail -1     # OK (Ran 42 tests)

Task 1: CREATE tests/test_reload.py — copy the file under "Implementation Patterns" verbatim
  - RUN: ruff check tests/test_reload.py && python3 -B -m unittest discover -s tests -p 'test_reload.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_reload[^)]*\)//'
        # expected against S2's landed script: 8 "test_… ok", "Ran 8 tests", "OK", no "skipped"
        # (this suite pins existing native behaviour; it must be green immediately — a failure here is a harness bug
        #  in the test, not a product change: fix the TEST, never the adapter)

Task 2: MODIFY scripts/bind-repeat.sh — replace the LAST LINE (S2's marker) with exactly the comment under Task 3
  - RUN: sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh      # no output = clean
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # 0
  - RUN: git diff --stat scripts/bind-repeat.sh; git diff scripts/bind-repeat.sh | grep -E '^[-+][^-+]' | grep -vc '^[-+]#'   # 0 non-comment lines changed

Task 3: VALIDATE — Levels 1–4 below; report for P1.M5.T3.S1 the semantics wording (Final Validation Checklist).
```

### Implementation Patterns & Key Details

```sh
# ---- REPLACE the last line of scripts/bind-repeat.sh (S2's marker) with exactly these three lines ----
# P1.M2.T2.S3: reload semantics are tmux's own — no registry. Every declaration runs bind-key twice more, so an
# unchanged reload reproduces the same two bindings, a re-declaration replaces prefix[KEY] and TABLE[KEY] only, a key
# moved to another table leaves its old member entry, and an explicit later bind wins until the declaration runs again.
```

**Why no code**: each of the six LOGIC bullets of this item is a consequence of `bind-key` replacing an existing
`(table, key)` entry in place (verified, notes §1). A registry would be required only to *remove* stale entries when a
key moves — which SPEC forbids ("remove that entry yourself"). Any pre-unbind or "skip when already bound" would break
"last explicit binding wins until re-declared" (mutation (c) below demonstrates it).

```python
# ---- tests/test_reload.py (complete) ----
"""Reload, replacement and collision tests for the config-time adapter (PRP P1.M2.T2.S3).

The adapter keeps no registry: every declaration simply runs bind-key twice more, so the
reload semantics are tmux's own (SPEC "Reload and removal"): an unchanged reload reproduces
the same two bindings per key byte for byte, a re-declaration replaces prefix[KEY] and
(TABLE, KEY) only, the last explicit bind wins until the declaration runs again, and moving
a key to another table leaves its old member entry behind. Pinned on a private server
(brharness) through the real adapter (`sh scripts/bind-repeat.sh s... k... t... c... x`) with
byte-comparable snapshots (list-keys, command aliases, session options, plus hooks), and at
the argv level with the recording shim: a reload issues the same five tmux calls again and
never unbinds, writes an option or reads anything but the key-table probe.
"""

import subprocess
import unittest
from collections import Counter

import brharness
from test_adapter import SH, SCRIPT, AdapterCase, fields
from test_dispatcher import DISPATCH_ARGV, PREFIX_LIST_ARGV
from test_member import BIND_ARGV, LIST_ARGV, PROBE_ARGV

MEMBER = "bind-key -r -T %s %s %s"                       # TABLE, KEY, COMMAND — as `list-keys -1 -T TABLE -- KEY` prints it
DISPATCHER = "bind-key  -T prefix %s switch-client -T %s \\; send-keys -K \\; refresh-client"   # KEY, TABLE — TWO spaces: no -r
CALLS = [PROBE_ARGV, BIND_ARGV, LIST_ARGV, DISPATCH_ARGV, PREFIX_LIST_ARGV]                     # one accepted declaration
DECLARATIONS = (("a", "alpha", "set-option -ag @trace A"), ("b", "alpha", "set-option -ag @trace B"),
                ("e", "beta", "set-option -ag @trace E"))                                       # never-bound keys only
TRACE_X = "set-option -ag @trace X"


def squash(line):
    """A snapshot line with runs of whitespace collapsed: the full `list-keys` listing pads its columns."""
    return " ".join(line.split())


def sections(blob):
    """Snapshot bytes -> {"<argv header>": [lines]} (brharness writes a '# <argv>' header before each section)."""
    out, name = {}, None
    for line in blob.decode("utf-8").splitlines():
        if line.startswith("# "):
            name = line[2:]
            out[name] = []
        else:
            out[name].append(line)
    return out


def diff(before, after):
    """(removed, added) snapshot lines as sorted multisets — order-insensitive, padding-preserving."""
    old, new = Counter(before.decode("utf-8").splitlines()), Counter(after.decode("utf-8").splitlines())
    return sorted((old - new).elements()), sorted((new - old).elements())


def pair(key, table, command):
    """The two lines one declaration owns: the repeatable member and the non-repeatable entry point."""
    return [MEMBER % (table, key, command), DISPATCHER % (key, table)]


def lines_for(declarations):
    """Sorted squashed lines of `pair` for every (key, table, command) declaration."""
    return sorted(squash(line) for key, table, command in declarations for line in pair(key, table, command))


def squashed(lines):
    return [squash(line) for line in lines]


class ReloadShimTests(AdapterCase):
    def test_a_reload_issues_the_same_five_calls_and_keeps_no_registry(self):
        for _ in range(3):                                            # three unchanged reloads
            before = len(self.tmux_argv())                            # the shim log accumulates within a test
            proc = self.run_adapter(fields())
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
            self.assertEqual(self.tmux_argv()[before:], CALLS)
        before = len(self.tmux_argv())                                # the same KEY moved to another table: only TABLE moves
        self.assertEqual(self.run_adapter(fields(table="beta")).returncode, 0)
        probe, bind, proof, dispatcher, prefix_proof = self.tmux_argv()[before:]
        self.assertEqual((bind[6], proof[6], dispatcher[10]), ("beta", "beta", "beta"))
        self.assertEqual((probe, prefix_proof), (PROBE_ARGV, PREFIX_LIST_ARGV))   # neither names the table
        self.assertEqual((dispatcher[:10], dispatcher[11:]), (DISPATCH_ARGV[:10], DISPATCH_ARGV[11:]))
        self.assertEqual(self.install_calls(), [])   # no unbind-key, no set-option, no registry read: probe/bind/proof only


class ReloadCase(unittest.TestCase):
    """A private pinned server and the real adapter, invoked the way the P1.M3 alias will (s k t c x fields)."""

    def server(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        return ws, srv

    def setUp(self):
        self.target = self.server()

    @staticmethod
    def start(target):
        ws, srv = target
        srv.start([], "sleep 60")
        srv.run("set-option", "-s", "-a", "command-alias", "my-alias=display-message alias-ok")   # unrelated alias
        srv.run("bind-key", "-T", "root", "--", "F9", "display-message root-F9")                  # unrelated root binding
        srv.run("bind-key", "-T", "prefix", "--", "y", "display-message user-y")                  # unrelated prefix binding
        srv.run("set-option", "-g", "status-left", "user")                                       # unrelated option
        srv.run("set-hook", "-g", "after-select-pane", "display-message hook")                   # unrelated hook

    def adapter(self, key, table, command, target=None):
        ws, srv = target or self.target
        argv = [SH, SCRIPT] + fields(key=key, table=table, command=command, socket=srv.socket_path)
        proc = subprocess.run(argv, env=ws.env, capture_output=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), (key, table, command))
        return proc

    def declare(self, declarations, target=None):
        for key, table, command in declarations:
            self.adapter(key, table, command, target)

    @staticmethod
    def state(target=None, srv=None):
        """The whole comparable state: the snapshot bytes (keys, aliases, options) and the global hooks."""
        srv = srv or target[1]
        return srv.snapshot(), srv.run("show-hooks", "-g").stdout.encode("utf-8")


class ReloadOnServerTests(ReloadCase):
    def setUp(self):
        super().setUp()
        self.start(self.target)

    def listed(self, table, key):
        return self.target[1].run("list-keys", "-1", "-T", table, "--", key).stdout.strip()

    def test_three_declarations_add_exactly_their_six_lines(self):
        before = self.state()
        self.declare(DECLARATIONS)
        removed, added = diff(before[0], self.state()[0])
        self.assertEqual(removed, [])                                    # nothing removed: the keys were unbound
        self.assertEqual(squashed(added), lines_for(DECLARATIONS))
        self.assertEqual(self.state()[1], before[1])                    # hooks untouched
        for key, table, command in DECLARATIONS:
            self.assertEqual((self.listed(table, key), self.listed("prefix", key)), tuple(pair(key, table, command)))

    def test_three_unchanged_reloads_are_byte_identical(self):
        self.declare(DECLARATIONS)
        first = self.state()
        for _ in range(3):
            self.declare(DECLARATIONS)
            self.assertEqual(self.state(), first)                       # keys, aliases, options and hooks: same bytes

    def test_cold_start_equals_three_reloads_on_a_second_server(self):
        cold = self.server()
        self.start(cold)
        self.declare(DECLARATIONS, cold)                                # one pass on a fresh server
        self.declare(DECLARATIONS)
        for _ in range(3):
            self.declare(DECLARATIONS)                                  # three more passes here
        self.assertEqual(self.state(), self.state(cold))                # identical servers, aliases and options included

    def test_changed_command_replaces_only_that_member_line(self):
        self.declare(DECLARATIONS)
        before = self.state()[0]
        self.adapter("b", "alpha", "set-option -ag @trace B2")
        removed, added = diff(before, self.state()[0])
        self.assertEqual(squashed(removed), squashed([MEMBER % ("alpha", "b", "set-option -ag @trace B")]))
        self.assertEqual(squashed(added), squashed([MEMBER % ("alpha", "b", "set-option -ag @trace B2")]))
        self.assertEqual(self.listed("alpha", "b"), MEMBER % ("alpha", "b", "set-option -ag @trace B2"))
        self.assertEqual(self.listed("prefix", "b"), DISPATCHER % ("b", "alpha"))   # re-bound, same bytes: no COMMAND inside

    def test_moving_a_key_leaves_its_old_member_entry(self):
        self.declare(DECLARATIONS)
        self.adapter("X", "alpha", TRACE_X)
        before = self.state()[0]
        self.adapter("X", "beta", TRACE_X)                              # same KEY, another table
        removed, added = diff(before, self.state()[0])
        self.assertEqual(squashed(removed), squashed([DISPATCHER % ("X", "alpha")]))
        self.assertEqual(squashed(added), lines_for([("X", "beta", TRACE_X)]))
        self.assertEqual(self.listed("prefix", "X"), DISPATCHER % ("X", "beta"))          # the last declaration wins
        self.assertEqual(self.listed("alpha", "X"), MEMBER % ("alpha", "X", TRACE_X))    # documented, not fixed (SPEC)
        self.assertEqual(self.listed("beta", "X"), MEMBER % ("beta", "X", TRACE_X))
        srv = self.target[1]                                            # the SPEC removal recipe, by hand, -q
        srv.run("unbind-key", "-q", "-T", "alpha", "X")
        srv.run("unbind-key", "-q", "-T", "prefix", "X")
        self.assertEqual(srv.run("list-keys", "-1", "-T", "prefix", "--", "X", check=False).returncode, 1)
        gone = srv.run("list-keys", "-1", "-T", "alpha", "--", "X", check=False)   # never listed() here: run() raises on exit 1
        self.assertEqual((gone.stdout.strip(), gone.returncode), ("", 1))         # gone: empty stdout, exit 1 ("unknown key: X" on stderr)
        self.assertEqual(self.listed("beta", "X"), MEMBER % ("beta", "X", TRACE_X))      # the other member stays

    def test_unrelated_state_survives_declare_reload_edit_and_move(self):
        before = self.state()
        self.declare(DECLARATIONS)
        self.declare(DECLARATIONS)                                      # one reload
        self.adapter("b", "alpha", "set-option -ag @trace B2")          # edit
        self.adapter("X", "alpha", TRACE_X)
        self.adapter("X", "beta", TRACE_X)                              # move
        after = self.state()
        old, new = sections(before[0]), sections(after[0])
        self.assertEqual((new["show-options -s command-alias"], new["show-options -g"]),
                         (old["show-options -s command-alias"], old["show-options -g"]))   # aliases and options: same bytes
        self.assertEqual(after[1], before[1])                                            # hooks: same bytes
        final = pair("a", "alpha", "set-option -ag @trace A") + pair("b", "alpha", "set-option -ag @trace B2") \
            + pair("e", "beta", "set-option -ag @trace E") + [MEMBER % ("alpha", "X", TRACE_X)] + pair("X", "beta", TRACE_X)
        removed, added = diff(before[0], after[0])
        self.assertEqual((removed, squashed(added)), ([], sorted(squash(line) for line in final)))   # exactly the final lines
        self.assertIn("my-alias=display-message alias-ok", new["show-options -s command-alias"])
        for line in ("bind-key  -T prefix y display-message user-y", "bind-key  -T root F9 display-message root-F9"):
            self.assertIn(squash(line), {squash(l) for l in new["list-keys"]})
        self.assertEqual(self.target[1].run("show-options", "-gv", "status-left").stdout.strip(), "user")

    def test_explicit_later_binds_win_until_the_declaration_runs_again(self):
        self.declare(DECLARATIONS)
        clean = self.state()[0]
        srv = self.target[1]
        srv.run("bind-key", "-T", "prefix", "--", "a", "display-message", "mine")
        srv.run("bind-key", "-r", "-T", "alpha", "--", "a", "display-message", "also-mine")
        srv.run("bind-key", "-T", "root", "--", "a", "display-message", "root-a")
        self.assertEqual((self.listed("prefix", "a"), self.listed("alpha", "a")),
                         ("bind-key  -T prefix a display-message mine", "bind-key -r -T alpha a display-message also-mine"))
        self.adapter("a", "alpha", "set-option -ag @trace A")           # the user re-runs the one declaration
        self.assertEqual((self.listed("prefix", "a"), self.listed("alpha", "a")),
                         tuple(pair("a", "alpha", "set-option -ag @trace A")))
        self.assertEqual(self.listed("root", "a"), "bind-key  -T root a display-message root-a")   # never ours (BR3)
        removed, added = diff(clean, self.state()[0])
        self.assertEqual((removed, squashed(added)), ([], ["bind-key -T root a display-message root-a"]))

    def test_a_declaration_replaces_the_users_prior_binding_for_that_key_only(self):
        srv = self.target[1]
        srv.run("bind-key", "-T", "prefix", "--", "a", "display-message", "old-a")
        srv.run("bind-key", "-T", "alpha", "--", "a", "display-message", "old-a-member")
        srv.run("bind-key", "-T", "prefix", "--", "b", "display-message", "user-b")
        before = self.state()[0]
        self.adapter("a", "alpha", "set-option -ag @trace A")
        removed, added = diff(before, self.state()[0])
        self.assertEqual(squashed(removed), sorted(["bind-key -T prefix a display-message old-a",
                                                    "bind-key -T alpha a display-message old-a-member"]))
        self.assertEqual(squashed(added), lines_for([("a", "alpha", "set-option -ag @trace A")]))
        self.assertEqual(self.listed("prefix", "b"), "bind-key  -T prefix b display-message user-b")   # the neighbour stays


if __name__ == "__main__":
    unittest.main()
```

**Notes on the test file**: `ReloadCase.start` gives every server the same unrelated state (alias, root binding, prefix
binding, option, hook) so "preserve unrelated …" is checked against real content, not an empty server. `state()` pairs the
snapshot bytes with the hooks because `Server.snapshot()` has no hooks section. `ReloadCase`/`diff`/`squash`/`sections`/
`pair`/`lines_for`/`DECLARATIONS` are the importable surface for P1.M4.T2.S1 (which will call `state()` after
`load_entrypoint` instead of `declare()`).

### Integration Points

```yaml
CONFIG: none
DATABASE: none
DOCS: none in the repo (P1.M5.T3.S1 owns the README). Report to it: "Unchanged reloads reproduce the same two bindings
  per key; a re-declaration replaces prefix[KEY] and (TABLE, KEY) only; the last explicit bind wins until the declaration
  runs again; moving a key to another table leaves its old member entry — remove it with
  `unbind-key -q -T <TABLE> <KEY>; unbind-key -q -T prefix <KEY>` and restore your previous prefix binding, if any."
HARNESS: tests/brharness.py byte-identical (md5 acbb3dbe685c8906cfe919110b13e748). No new AdapterCase vocabulary.
SCRIPT: scripts/bind-repeat.sh — comment-only diff; same five tmux calls per accepted declaration; no unbind, no option.
CONTRACT (consumed by P1.M4.T2.S1, P1.M4.T2.S3, P1.M5.T3.S1 — keep the names):
  - tests/test_reload.py: MEMBER, DISPATCHER, CALLS, DECLARATIONS, TRACE_X, squash(), sections(), diff(), pair(),
    lines_for(), ReloadCase (server(), start(target), adapter(key, table, command, target), declare(declarations, target),
    state(target)), ReloadShimTests, ReloadOnServerTests — importable under `unittest discover -s tests`
  - exact per-key renderings on tmux 3.8a: member `bind-key -r -T T K COMMAND`; dispatcher
    `bind-key  -T prefix K switch-client -T T \; send-keys -K \; refresh-client`; a non-repeatable user bind
    `bind-key  -T T K COMMAND`; absence → exit 1 `unknown key: K`
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n scripts/bind-repeat.sh && shellcheck scripts/bind-repeat.sh                 # no output = clean
grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//' scripts/bind-repeat.sh   # 0
grep -cE 'tmux -N -S "\$SOCKET" (unbind-key|set-option|show-hooks|show-options -s|command-alias)' scripts/bind-repeat.sh   # 0 real call lines (the two unbind-key diagnostic strings are S2's; the oracle is install_calls() == [])
ruff check tests/test_reload.py                                                   # All checks passed!
git diff scripts/bind-repeat.sh | grep -E '^[-+][^-+]' | grep -vc '^[-+]#'       # 0 (comment-only change)
ls *.tmux tests/__init__.py 2>/dev/null | wc -l                                   # 0
md5sum tests/brharness.py                                                         # acbb3dbe685c8906cfe919110b13e748
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_reload.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_reload[^)]*\)//'
# expected: 8 "test_… ok" lines, "Ran 8 tests", "OK", no "skipped"
python3 -B -m unittest discover -s tests -p 'test_dispatcher.py' 2>&1 | tail -1   # OK (Ran 10 tests)
python3 -B -m unittest discover -s tests -p 'test_member.py'      2>&1 | tail -1   # OK (Ran 9 tests)
python3 -B -m unittest discover -s tests -p 'test_table.py'       2>&1 | tail -1   # OK (Ran 8 tests)
python3 -B -m unittest discover -s tests -p 'test_adapter.py'     2>&1 | tail -1   # OK (Ran 9 tests)
python3 -B -m unittest discover -s tests -p 'test_key.py'         2>&1 | tail -1   # OK (Ran 6 tests)
PYTHONPATH=tests python3 -c "import test_reload as m; assert sum(n.startswith('test_') for n in dir(m.ReloadShimTests)) == 1; assert sum(n.startswith('test_') for n in dir(m.ReloadOnServerTests)) == 7; assert m.squash('bind-key    -T prefix       a   x') == 'bind-key -T prefix a x'; assert m.lines_for(m.DECLARATIONS) == sorted(m.squash(l) for k, t, c in m.DECLARATIONS for l in m.pair(k, t, c)); print('contract ok')"
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E '^(Ran|OK|FAILED)'   # full suite FROM THE REPO ROOT
#   timing-sensitive control tests can flake — rerun once; never touch tests/test_control.py
```

### Level 3: Integration Testing (a live private server, by hand — the real adapter)

```bash
D=$(mktemp -d /tmp/brs3XXXX); tmux -S "$D/s.sock" -f /dev/null new-session -d -s t -x 80 -y 24 'sleep 120'
B=/home/dustin/.config/tmux/plugins/tmux-bind-repeat/scripts/bind-repeat.sh
R() { tmux -N -S "$D/s.sock" list-keys > "$D/$1"; }      # padded full listing = the snapshot's keys section
R 0
for i in 1 2 3; do env -i PATH=/usr/bin:/bin sh $B s$D/s.sock ka talpha 'cset-option -ag @trace A' x || echo "FAIL run $i"; done
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kX talpha 'cset-option -ag @trace X' x; R 1
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock kX tbeta  'cset-option -ag @trace X' x; R 2
tmux -N -S "$D/s.sock" list-keys -1 -T prefix -- X     # bind-key  -T prefix X switch-client -T beta \; send-keys -K \; refresh-client
tmux -N -S "$D/s.sock" list-keys -1 -T alpha  -- X     # bind-key -r -T alpha X set-option -ag @trace X      (still there — documented)
tmux -N -S "$D/s.sock" list-keys -1 -T prefix -- a     # the dispatcher for a, ONE line (not three): -1 lists the first match
diff "$D/1" "$D/2" | grep -c '^[<>]'                    # 3 (old dispatcher removed; beta X member + new dispatcher added)
tmux -N -S "$D/s.sock" bind-key -T prefix -- a display-message mine
env -i PATH=/usr/bin:/bin sh $B s$D/s.sock ka talpha 'cset-option -ag @trace A' x
tmux -N -S "$D/s.sock" list-keys -1 -T prefix -- a     # back to: bind-key  -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client
tmux -N -S "$D/s.sock" kill-session -t t; sleep 0.3; rm -rf "$D"   # owned socket only; never kill-server
#   (if your shell policy refuses kill-session, just rm -rf "$D": the server exits by itself when the sleep 120 pane ends)
# Isolation, before AND after Level 2:
git status --porcelain | grep -v '^.. plan/' | grep -v '__pycache__'   # exactly:  M scripts/bind-repeat.sh  ?? tests/test_reload.py
grep -lsa 'brharnes[s]-' /proc/[0-9]*/cmdline 2>/dev/null | wc -l   # 0 when idle
```

### Level 4: Stability and "the tests can fail" (Creative & Domain-Specific Validation)

```bash
# 4a. Three consecutive runs of the new suite plus its siblings:
for i in 1 2 3; do python3 -B -m unittest discover -s tests -p 'test_[adkmrt]*.py' 2>&1 | tail -1; done   # OK / OK / OK (Ran 50 tests)
# 4b. Mutations on a SCRATCH COPY (never the real files; SCRIPT derives from __file__, so the copy is self-contained):
M=/tmp/brmut8; rm -rf $M && mkdir -p $M && cp -r scripts tests $M/
run() { python3 -B -m unittest discover -s $M/tests -p 'test_reload.py' 2>&1 | grep -E '^(FAIL|ERROR):|^OK|^FAILED' | sed -E 's/ \(test_reload[^)]*\)//' | tr '\n' ' '; echo; }
restore() { cp scripts/bind-repeat.sh $M/scripts/bind-repeat.sh; }
restore; sed -i 's/^bind_member$/tmux -N -S "$SOCKET" unbind-key -q -T "$TABLE" "$KEY_ARG" 2>\/dev\/null\nbind_member/' $M/scripts/bind-repeat.sh; echo "(a) pre-unbind before each declaration:"; run
#   expected: FAIL test_a_reload_issues… (unbind-key in install_calls), test_moving_a_key… (alpha X is gone) FAILED
restore; sed -i 's/^bind_member$/tmux -N -S "$SOCKET" set-option -g @_bind_repeat_seen "$TABLE:$KEY" 2>\/dev\/null\nbind_member/' $M/scripts/bind-repeat.sh; echo "(b) a registry write:"; run
#   expected: FAIL test_a_reload_issues…, test_unrelated_state… (options section differs), test_three_unchanged… (B overwrites A: bytes differ) FAILED
restore; sed -i 's/^bind_dispatcher$/TMUX_LINE=$(tmux -N -S "$SOCKET" list-keys -1 -T prefix -- "$KEY_ARG" 2>\/dev\/null) \&\& return 0\nbind_dispatcher/' $M/scripts/bind-repeat.sh; echo "(c) skip when already bound:"; run
#   expected: FAIL test_a_reload_issues… (4 calls, not 5), test_explicit_later_binds… (the user's bind survives), test_a_declaration_replaces… FAILED
restore; run; rm -rf $M                   # expected: OK
# 4c. The adapters's proof step is what makes a reload silent-exit-0: on the scratch copy remove the dispatcher proof
#     (the `list-keys -1 -T prefix` capture) and run test_dispatcher.py: S2's test_unconfirmed_dispatcher_fails_closed
#     must FAIL — S3 adds no proof of its own and must not weaken S2's.
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n` + `shellcheck scripts/bind-repeat.sh` clean; bashism grep 0; no `unbind-key`/`set-option`/`show-options -s` in the adapter; `ruff check` clean on the test file
- [ ] `test_reload.py` → `Ran 8 tests`, `OK`, zero skips, ×3; siblings 10/9/8/9/6 OK; full suite green from the repo root (a non-reproducing `test_control.py` flake → rerun once, report, never touch)
- [ ] `tests/brharness.py` md5 `acbb3dbe685c8906cfe919110b13e748`; no `tests/__init__.py`; no root `*.tmux`
- [ ] Mutations (a)–(c) fail at least the named tests on the scratch copy; 4c keeps S2's proof test honest

### Feature Validation

- [ ] Three declarations: exactly six lines added, none removed; member ONE space / dispatcher TWO spaces per key
- [ ] Reload ×3: snapshot and hooks byte-identical; cold server (one pass) == reloaded server (three passes), aliases and options included
- [ ] Edited COMMAND: exactly one member line each way; dispatcher bytes unchanged
- [ ] Moved KEY: `prefix X → beta`, `alpha X` remains, `beta X` added; the SPEC `-q` unbind recipe removes exactly those two
- [ ] Unrelated alias, root binding, prefix binding, option and hook survive the whole sequence; added lines exactly the nine final product lines
- [ ] Explicit later binds win until re-declared; `root a` never touched; a user's prior binding for the declared key is replaced, its neighbour is not
- [ ] Shim: three reloads = identical five-call sequences; a table move changes only the TABLE operands; `install_calls() == []`

### Code Quality Validation

- [ ] `scripts/bind-repeat.sh` diff is comment-only (0 non-comment lines); behaviour byte-identical to S2's
- [ ] Test module follows `tests/test_member.py`/`test_dispatcher.py` style (docstring naming the PRP, stdlib, ≤100 cols); imports the S1/S2 contracts instead of copying them; no padded-line literals
- [ ] No PRD/SPEC/README change; no server option, hook or alias is set by the product; nothing bound in `root`

### Documentation & Deployment

- [ ] Trailing comment records the "no registry" decision where a future item would be tempted to add one
- [ ] Result reports for P1.M5.T3.S1 the reload/removal wording (Integration Points → DOCS) and for P1.M4.T2.S1 the importable helpers

---

## Anti-Patterns to Avoid

- ❌ Don't add a registry, a pre-unbind, or a "skip when already bound" to the adapter — SPEC: imperative, last bind wins, moved keys keep their old entry
- ❌ Don't hand-format full `list-keys` lines (padded columns); exact bytes come from `list-keys -1 -T T -- K`
- ❌ Don't call `list-keys -1` without `-T` and a key (it prints only the first match)
- ❌ Don't use `c d f g i l n o p q r s t w x z`, `C D E L M T` or punctuation as "unbound" keys in a bare prefix table — use a b e X …
- ❌ Don't write the alias as `set -s -a name …` (invalid option) — `set-option -s -a command-alias 'name=cmd'`
- ❌ Don't expect hooks inside `Server.snapshot()`; capture `show-hooks -g` yourself
- ❌ Don't call `Server.start()` twice on one server; a second server means a second `Workspace`
- ❌ Don't "fix" the moved-key case or the user's later bind — both are the contract; assert them, don't repair them
- ❌ Don't edit `tests/brharness.py`, `tests/test_control.py`, `tests/test_dispatcher.py`, `tests/test_member.py`, PRD.md, SPEC.md or README.md
- ❌ Don't run the full suite from a scratch copy; don't skip the mutations (Level 4)

---

**Confidence Score**: 9/10 — every rendered line, exit code and diff this PRP asserts was reproduced on a private
tmux 3.8a server (research/notes.md §1, transcripts), the helpers compose S1/S2's importable contracts, and the
mutations show the tests fail for the three plausible wrong designs (registry, pre-unbind, skip-if-bound). Residual
risk: S2 is still being implemented in parallel — Task 0 stops the agent before any edit if its dispatcher or test
module has not landed and been committed; `list-keys` padding is cosmetic and compared only through `squash()`.
