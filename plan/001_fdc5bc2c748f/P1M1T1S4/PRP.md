---
name: "PRP P1.M1.T1.S4 — Fixture writers, keymap snapshots, product loaders (tests/brharness.py Workspace/Server additions + Fixture + tests/test_fixtures.py)"
description: |
  Test infrastructure only. Adds to the existing `tests/brharness.py` (S1: `Workspace`, `Server.run`;
  S2: `Server.start/stop`; S3: `PtyClient`, observers) four things: `Workspace.write_declarations(lines)`
  → `<ws>/repeat-keys.conf`; `Fixture.alpha_beta()` / `Fixture.second_keymap()` returning `Keymap`
  objects (SPEC "Deterministic acceptance fixture" + an unrelated second keymap); `Server.snapshot()`
  = bytes of `list-keys` + `show-options -s command-alias` + `show-options -g` for byte-compare;
  `Server.load_entrypoint(recipe, checkout, *, declarations=None)` implementing BOTH README recipes
  (`tpm` through a workspace `tpm_fixture.sh` that mimics TPM; `explicit` = `run-shell` then
  `source-file` as a separate `Server.run`). Proven by a NEW file `tests/test_fixtures.py` (unittest,
  stdlib only) against stub entry points written into a workspace COPY of the repo at
  `<ws>/check out dir/`. No product code, no docs, no config change.
---

## Goal

**Feature Goal**: Every later suite — P1.M1.T2 (hand-written control pair), P1.M4.T1 (input), P1.M4.T2.S1 (cold start via both recipes, nondefault path with spaces, keymap snapshot) — can write `ws.write_declarations(km.declarations)`, take `srv.snapshot()` before/after, and load the real product with ONE call per README recipe (`srv.load_entrypoint("tpm", ck, declarations=path)` / `srv.load_entrypoint("explicit", ck, declarations=path)`) against a checkout at a path containing spaces, with a deterministic baseline and the TPM/explicit contracts encoded and proven by tests.

**Deliverable**: `Workspace.write_declarations`, `Workspace.checkout`, `Keymap`, `Fixture.alpha_beta`, `Fixture.second_keymap`, `Server.snapshot`, `Server.load_entrypoint`, module constants and the `TPM_MIMIC` script text in `tests/brharness.py`; new `tests/test_fixtures.py`. Nothing else.

**Success Definition**: From the repository root, `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` prints `OK` with zero skips (S1–S3 files still green); the number of processes whose `/proc/*/cmdline` mentions a `brharness-` workspace is identical before and after the run; `git status --porcelain` shows only `M tests/brharness.py` and `?? tests/test_fixtures.py` (plus whatever S1–S3 still show); no new `*.tmux` at the repository root; `find . -name 'pane*.bin'` unchanged by this item.

## User Persona

**Target User**: The implementing agents of P1.M1.T2 (control pair: needs the fixture's interval conf lines and `@trace` markers), P1.M4.T1 (input semantics: needs `Keymap.prefix/groups/root/markers` to drive a real client), P1.M4.T2.S1 (needs `checkout()`, `snapshot()`, both recipes), P1.M4.T2.S2–S3 (need `snapshot("keys")` for "unrelated bindings/options byte-for-byte").

**Use Case**: `with Workspace() as ws: srv = Server(ws.socket_path, env=ws.env, root=ws.root); srv.start_recorder(Fixture.alpha_beta().conf_lines); ck = ws.checkout(); srv.load_entrypoint("explicit", ck, declarations=ws.write_declarations(Fixture.alpha_beta().declarations)); assert srv.snapshot("keys") != before`

**Pain Points Addressed**: harness_design "Product loaders (the two README recipes, both per test on a fresh server)" and "Keymap snapshot: `list-keys` (all tables) + `show-options -s command-alias` + `show-options -g` → byte-compare before/after"; SPEC "Deterministic acceptance fixture"; external_deps TPM section (entry files are executed with output discarded); PRD §2 "Why not inline? … A separate parse is required"; system_context §5 (`run-shell` exports `TMUX`).

## Why

- harness_design names this item verbatim: "fixture writers, keymap snapshots, product loaders" in `brharness.py`; `tests/fixtures/` "synthetic declarations ONLY (alpha/beta tables, `@trace` counters, arbitrary names); generated into the private workspace at run time; never a root-level `*.tmux`".
- The SPEC acceptance fixture (alpha `a`,`b`; beta `d`; `@trace`; generous interval in the fixture) and its second, unrelated keymap (different prefix `C-a`, different chars/tables/commands, root shortcut for the nonmember) are the inputs of P1.M1.T2 and P1.M4.T1. Writing them once, as data, keeps every later suite on the same arbitrary names and prevents any consumer profile from leaking into fixtures (PRD "Product boundary").
- "Verify every BR row with two unrelated synthetic keymaps, including cold starts without TPM or a theme" (PRD §6.2) requires the two README recipes as harness calls, with the checkout at a path with spaces (SPEC checklist 1).

## What

1. `Workspace.write_declarations(lines, name="repeat-keys.conf") -> str` — writes `<ws>/<name>` (UTF-8, `"\n".join(lines) + "\n"`), refuses (HarnessError, nothing written) any non-`str` or multi-line entry; returns the absolute path.
2. `Workspace.checkout(name="check out dir") -> str` — `shutil.copytree(REPO_ROOT, <ws>/<name>, ignore=.git/.pi/plan/__pycache__/*.bin)` (copy2 keeps modes); refuses if the destination exists; returns the path.
3. `Keymap` container + `Fixture.alpha_beta(*, repeat_ms=600, initial_ms=None)` and `Fixture.second_keymap(*, repeat_ms=600, initial_ms=None)` — see Data models. SPEC fixture exactly: `alpha` {`a`,`b`}, `beta` {`d`}, markers `A`,`B`,`D` to `@trace`; prefix `C-b`. Second keymap: prefix `C-a`, `gamma` {`f`,`g`}, `delta` {`h`}, markers `F`,`G`,`H`, root shortcut `r` → `R`. Both pin `initial-repeat-time`/`repeat-time` (default 600/600) in `conf_lines`; `repeat_ms=None` omits both lines (tmux defaults); `initial_ms=None` = same as `repeat_ms`.
4. `Server.snapshot(*sections) -> bytes` — sections named `keys` (`list-keys`), `aliases` (`show-options -s command-alias`), `options` (`show-options -g`); no args = all three in that order; each section is `b"# " + " ".join(argv) + b"\n" + stdout`; unknown name → HarnessError. Deterministic across fresh servers (verified).
5. `Server.load_entrypoint(recipe, checkout, *, declarations=None) -> dict` — `recipe` ∈ `("tpm", "explicit")`; `checkout` must be an existing directory containing `bind_repeat.tmux` (HarnessError otherwise, naming the missing path); `declarations` (if given) must be an existing file.
   - `tpm`: `set-option -g @plugin 'dabstractor/tmux-bind-repeat'`; if `declarations`: `set-option -g @bind-repeat-file <declarations>` (README order: option BEFORE the runner); write `<ws>/tpm_fixture.sh` (mode 0755, `TPM_MIMIC`), then `run("run-shell", "<quoted fixture> <quoted entry>")`.
   - `explicit`: `run("run-shell", shlex.quote(entry))`; if `declarations`: `run("source-file", declarations)` — a SEPARATE `Server.run` (new parse).
   - Returns `{"recipe", "entry", "declarations", "runner", "stdout", "stderr"}` of the run-shell; a non-zero exit of the entry point under `explicit` is a `HarnessError` (S1's `check=True`), under `tpm` it is swallowed by the mimic (TPM's contract).
6. `tests/test_fixtures.py` proves: writer contents/refusals; both fixtures' exact data and their disjointness from each other and from the PRD examples; the SPEC declarations are valid tmux syntax (three arguments, COMMAND as one quoted argument, via a stub alias); snapshot determinism, section isolation and sensitivity (prefix change visible in `options`, root bind in `keys`, alias in `aliases`); the fresh baseline contains no fixture/product names; `checkout()` layout (spaces, exec bits preserved, `.git`/`plan` absent); both recipes against stubs (TMUX context, synchronous execution, cwd, stdout captured under `explicit` vs discarded under `tpm`, exit status propagated vs swallowed, `@bind-repeat-file` set before the runner, non-executable entry → rc 126 refusal vs silent no-op); the separate-parse property and its inline negative control on a fresh server vs reload.

### Success Criteria

- [ ] `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` → `OK`, exit 0, no `skipped`.
- [ ] `Fixture.alpha_beta().declarations == ("bind-repeat a alpha 'set-option -ag @trace A'", "bind-repeat b alpha 'set-option -ag @trace B'", "bind-repeat d beta 'set-option -ag @trace D'")`; `.groups == {"alpha": "ab", "beta": "d"}`; `.prefix == b"\x02"`; `.conf_lines == ("set -g prefix C-b", "set -g initial-repeat-time 600", "set -g repeat-time 600")`; `.root == {}`.
- [ ] `Fixture.second_keymap()`: `.groups == {"gamma": "fg", "delta": "h"}`, `.prefix == b"\x01"`, `.conf_lines` starts with `"set -g prefix C-a"` and ends with `"bind-key -T root r set-option -ag @trace R"`, `.root == {"r": "R"}`, markers `f→F g→G h→H`; no key/table/marker shared with `alpha_beta()`; neither contains any PRD example token (`Left`, `Right`, `resize`, `swap`, `layout`, `M-n`, `M-p`, `,`, `.`).
- [ ] Two fresh servers with the same conf: `snapshot()` byte-identical; `snapshot("keys")` == `list-keys` bytes; changing a root key changes `keys` only, `set -g prefix C-a` changes `options` only, `set-option -s command-alias[90] x=y` changes `aliases` only.
- [ ] `ws.checkout()` ends with `/check out dir`, contains `tests/brharness.py` with the same mode bits as the original, no `.git`, `plan`, `.pi`, `*.bin`.
- [ ] `load_entrypoint("tpm", ck)` with a stub that records its context: afterwards `show-options -gv @stub_socket` starts with `<socket>,`, `@stub_cwd == ws.root`, `@plugin == dabstractor/tmux-bind-repeat`, `result["stdout"] == ""`, the mimic file exists, is executable and contains `>/dev/null 2>&1`.
- [ ] `load_entrypoint("explicit", ck)` with a chatty stub: `result["stdout"]` contains the stub's text and `@stub_socket` is already set when the call returns (synchronous). With `exit 3`: `HarnessError` mentioning `exited 3`; the same stub under `tpm`: no error and no `@stub_*` option (swallowed).
- [ ] `load_entrypoint("explicit", ck, declarations=d)` with a stub registering `stub-repeat` and `d` containing `stub-repeat`: `show-options -gv @trace == "S"`. A conf with `run-shell <stub>` followed by `stub-repeat` sourced on a FRESH server → rc 1 and `unknown command: stub-repeat`; sourced again once the alias exists → rc 0.
- [ ] Process count (`/proc/*/cmdline` containing `brharness-`) identical before and after the suite; `ls *.tmux` in the repository root → nothing new (the stubs live only inside workspaces).

## All Needed Context

### Context Completeness Check

A reader who knows nothing about this repo needs: the one test command and flat-import convention, the landed S1/S2 API (restated below from the current `tests/brharness.py`), the verified tmux facts in Gotchas, the exact fixture data, and the API/test blueprint. All are in this file; no other doc is required.

### Documentation & References

```yaml
- url: https://man7.org/linux/man-pages/man1/tmux.1.html
  why: list-keys (no -T lists every table), show-options -s command-alias / -g / -v, set-option -ag, set-option -s command-alias[N] name=value, run-shell (synchronous without -b; TMUX exported to the job; job exit status becomes the client's status), source-file (new parse), command-alias expansion at PARSE time ("aliases are expanded when a command is parsed rather than when it is executed")
  critical: command-line run-shell captures the job's stdout in the tmux client's stdout (no view mode) — Server.run() sees it in cp.stdout

- url: https://docs.python.org/3/library/shlex.html#shlex.quote
  why: the run-shell string is parsed by the server's /bin/sh: quote the entry path and the mimic path separately ('<ws>/check out dir/bind_repeat.tmux' must stay ONE shell word)
  critical: never % -format stub/mimic text in Python — '%%' collapses to '%' and breaks ${TMUX%%,*}; use concatenation or str.replace

- url: https://docs.python.org/3/library/shutil.html#shutil.copytree
  why: Workspace.checkout(): copytree(src, dst, ignore=...) with the default copy_function=copy2 preserves permission bits (an entry point needs the exec bit)
- url: https://docs.python.org/3/library/shutil.html#shutil.ignore_patterns
  why: ignore=shutil.ignore_patterns('.git', '.pi', 'plan', '__pycache__', '*.bin')

- file: plan/001_fdc5bc2c748f/architecture/harness_design.md
  why: §Product loaders (both recipes per test on a fresh server; tpm_fixture.sh mimics silently_source_all_tmux_files; second keymap = different prefix C-a, different chars/tables/commands, root shortcut for the nonmember marker; third run with no declarations for the snapshot comparison), §Observers "Keymap snapshot", §Timing parameters (fixture sets intervals; product never does), §Known gotchas ("Repo root must contain only bind_repeat.tmux as *.tmux")
- file: plan/001_fdc5bc2c748f/architecture/external_deps.md
  why: TPM section (scripts/source_plugins.sh executes every *.tmux with output discarded; README recipe order: set -g @plugin before the TPM runner; implications: one root-level *.tmux, executable, #!/bin/sh). show-options -s command-alias prints tmux-quoted values; -sv gives the raw value
- file: plan/001_fdc5bc2c748f/architecture/system_context.md
  why: §5 execution context: run-shell jobs get TMUX=<socket>,<pid>,<n>; the entry point resolves the socket as ${TMUX%%,*}; TPM executes the entry file
- file: SPEC.md
  why: "Deterministic acceptance fixture" (the exact three declarations; prefix a, bare b, bare d → @trace AB, pane gets d; prefix d, expiry, bare a → ABD, pane da; second keymap with root shortcut; third run without declarations compares the complete keymap) — the fixture this item must encode; Architecture table "tests/: disposable server harness, fixture config"
- file: tests/brharness.py
  why: THE base. Landed: HarnessError ('brharness: ' prefix), ENV_WHITELIST, FORBIDDEN_ENV, TMUX_BIN (absolute), REPO_ROOT (pathlib.Path of the repo root, from __file__), Workspace(**overrides) .root/.home/.env/.socket_path/.path(*parts)/.close(); wait_until(predicate, timeout=5.0, interval=0.01) -> bool; PIN_LINE, PANE_WIDTH/HEIGHT, POLL_INTERVAL; Server(socket, tmux_bin=None, *, env, root) .socket/.tmux/._env/._root/.pid/.session_id/.conf_path; run(*args, check=True) -> CompletedProcess (stdout/stderr str, utf-8 with errors='replace'; raises HarnessError on rc≠0 when check; refuses kill-server/empty/missing socket BEFORE spawning); start(conf_lines=(), pane_command=None) (conf = PIN_LINE + lines; single -N-less spawn); stop(); alive(); assert_pane(expected)
  pattern: every refusal raises HarnessError before any spawn; cwd of every spawn = workspace root; messages start with 'brharness: '
  gotcha: do NOT edit S1/S2/S3 code; add new names only, placed after S3's additions
- file: plan/001_fdc5bc2c748f/P1M1T1S3/PRP.md
  why: S3 lands in parallel/just before: adds PtyClient, Server.trace()/tables()/start_recorder()/pane_bytes(), constants CLIENT_TERM/OBSERVE_TIMEOUT/PANE_FILE/RECORDER_*/TABLES_FORMAT/READ_CHUNK, ctrl(letter). THIS ITEM DOES NOT DEPEND ON IT (no PTY needed) — never call trace()/ctrl() in brharness additions; tests read counters with run('show-options', '-gv', '@trace', check=False)
  gotcha: if brharness.py lacks S3 names when you start, re-read that PRP; never invent duplicates
- file: tests/test_isolation.py
  why: house test style — unittest.TestCase, stdlib only, `import brharness`, `ws = brharness.Workspace(); self.addCleanup(ws.close)`, `srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root); self.addCleanup(srv.stop)`, assertions through `brharness.<name>`; class docstrings cite the SPEC/architecture item
  pattern: test_{subject}_{expected}; no skip* anywhere; per-test fresh Workspace and Server (start(..., 'sleep 60'))
- file: plan/001_fdc5bc2c748f/P1M1T1S4/research/loader-snapshot-findings.md
  why: the verification table behind every Gotcha below (determinism, synchronous run-shell, captured stdout, exit-status propagation, TMUX fields, separate parse vs inline, stub-alias arity proof, TPM reference script)
```

### Current Codebase tree

```bash
# repository root — S1/S2 landed; S3 may still be in flight
.
├── PRD.md  SPEC.md  README.md      # human-owned, read-only
├── .gitignore                        # do not touch
├── tests/
│   ├── brharness.py                  # S1+S2 (S3: PtyClient, observers — do not touch)
│   ├── test_isolation.py             # S1 — do NOT edit
│   ├── test_server.py                # S2 — do NOT edit
│   └── test_client.py                # S3 — do NOT edit
└── plan/001_fdc5bc2c748f/            # orchestrator workspace (not product)
```

### Desired Codebase tree

```bash
tests/
├── brharness.py        # MODIFY: + imports (shlex, shutil already imported by S1; collections if used),
                        #   + constants DECLARATIONS_FILE, CHECKOUT_DIR, ENTRY_POINT, TPM_FIXTURE, PLUGIN_NAME,
                        #     RECIPES, REPEAT_MS, SNAPSHOT_SECTIONS, TPM_MIMIC,
                        #   + Workspace.write_declarations/checkout, + class Keymap, + class Fixture,
                        #   + Server.snapshot/load_entrypoint (S1/S2/S3 code untouched), docstring +1 line
└── test_fixtures.py    # ADD: unittest cases (DeclarationWriterTests, FixtureTests, SnapshotTests,
                        #      CheckoutTests, LoaderTests, ParseOrderTests)
```

### Known Gotchas of our codebase & Library Quirks

```python
# CRITICAL: NEVER write a *.tmux file into REPO_ROOT (TPM executes every root-level *.tmux; the hygiene gate
#           counts them). Stubs go into the workspace COPY: ws.checkout() + os.path.join(ck, ENTRY_POINT).
# CRITICAL: a synchronous run-shell from Server.run() (a command-line client) does NOT show output in view mode:
#           the job's stdout lands in cp.stdout and its exit status becomes the client's exit status
#           (stub `exit 3` -> HarnessError "tmux exited 3"; non-executable file -> rc 126). Under the TPM mimic
#           both are swallowed (TPM discards output; its script exits 0 regardless) — tests of the tpm recipe
#           must assert on EFFECTS (options set by the stub), never on rc or stdout.
# CRITICAL: aliases are expanded when a command is PARSED. On a fresh server, a conf with `run-shell <entry>`
#           on line 1 and an alias-using line on line 2 fails with rc 1, stdout "<file>:2: unknown command: X"
#           (stderr empty). Sourced again once the alias exists -> rc 0 ("works on reload"). That is why the
#           explicit recipe sources the declarations in a SEPARATE Server.run.
# CRITICAL: run-shell job env: TMUX="<socket>,<pid>,<n>" (3 fields here; the count is not a contract — resolve
#           the socket as ${TMUX%%,*}), PWD=<workspace root> (session cwd), HOME=<ws>/home, PATH=/usr/bin:/bin.
# CRITICAL: Python-side: never build stub/mimic text with %-formatting — '%%' collapses to '%' and turns
#           ${TMUX%%,*} into ${TMUX%,*} (wrong: leaves "<socket>,<pid>"). Use ''.join([...]) or str.replace.
# CRITICAL: tmux expands #{...} and $... in the run-shell string. Workspace paths from tempfile.mkdtemp are
#           alnum; REPO_ROOT may not be — always load from ws.checkout(), never from REPO_ROOT itself.
# GOTCHA: show-options -sv 'command-alias[N]' returns rc 0 and '' for an EMPTY slot: test "is set" on the value.
# GOTCHA: a fresh tmux 3.8a server already has ~20 default command aliases (split-pane, server-info, ...):
#         show-options -s command-alias is never empty; use slots >= 80 for stubs (STUB_SLOT = 81, ARITY_SLOT = 95).
# GOTCHA: set -g prefix C-a does not change list-keys; only show-options -g shows it -> snapshot() includes it.
# GOTCHA: alias arguments are APPENDED to the alias value: `stub-repeat x` with value `set-option -ag @trace S`
#         errors ("too many arguments"). Alias stubs that take arguments must consume them (run-shell with
#         #{1}..#{3}); alias stubs that ignore arguments must be invoked without any.
# GOTCHA: run-shell -b (background, used only by the arity stub) is asynchronous: wait_until(lambda: log has 3 lines).
# GOTCHA: tmux error text from source-file goes to STDOUT ("<file>:<line>: unknown command: ..."); a missing file
#         is reported on stderr ("No such file or directory: <path>"). Both rc 1.
# GOTCHA: `${TMUX%%,*}` and all stub lines run under /bin/sh (this host: bash; keep the stubs POSIX anyway).
# GOTCHA: shutil.copytree copies REPO_ROOT including plan/ and .git/ unless ignored — ignore them (size), plus
#         __pycache__ and *.bin (a stray pane.bin must not travel with the checkout).
# GOTCHA: unittest discover -s tests puts tests/ on sys.path -> `import brharness`; no tests/__init__.py; run
#         from the repo root with -B (no __pycache__); Python 3.8+ syntax only (no match, no PEP 604 unions).
# GOTCHA: LANG=C (Workspace env) rewrites TAB in tmux output to '_': never use '\t' as a separator; use '\n'.
```

## Implementation Blueprint

### Data models and structure

```python
# tests/brharness.py — additions ONLY (stdlib: shlex, shutil are already imported by S1; os/pathlib too)
DECLARATIONS_FILE = "repeat-keys.conf"      # README name; written INSIDE the workspace
CHECKOUT_DIR = "check out dir"              # spaces on purpose (SPEC checklist 1)
ENTRY_POINT = "bind_repeat.tmux"            # the sole root-level *.tmux of the product (P1.M3)
TPM_FIXTURE = "tpm_fixture.sh"              # workspace stand-in for TPM's source_plugins.sh
PLUGIN_NAME = "dabstractor/tmux-bind-repeat"
RECIPES = ("tpm", "explicit")
REPEAT_MS = 600                             # "generous" native interval, set by the fixture (never the product)
SNAPSHOT_SECTIONS = (
    ("keys", ("list-keys",)),
    ("aliases", ("show-options", "-s", "command-alias")),
    ("options", ("show-options", "-g")),
)
TPM_MIMIC = """#!/bin/sh
# brharness stand-in for tmux-plugins/tpm scripts/source_plugins.sh
# silently_source_all_tmux_files(): every plugin entry file is EXECUTED as a
# program with stdout and stderr discarded. TPM globs "$plugin_path"*.tmux
# unquoted; here the exact entry path is passed as an argument so a checkout
# path containing spaces survives (TPM's own word splitting is out of scope).
for tmux_file in "$@"; do
	[ -f "$tmux_file" ] || continue
	"$tmux_file" >/dev/null 2>&1
done
exit 0
"""

class Keymap:
    """One synthetic keymap: what the server conf pins and what the declarations file binds."""
    name: str            # 'alpha_beta' | 'second'
    prefix: bytes        # b'\x02' (C-b) | b'\x01' (C-a) — the byte a test sends to enter the prefix table
    groups: dict         # insertion-ordered {table: member keys} e.g. {'alpha': 'ab', 'beta': 'd'}
    root: dict           # {root key: marker} shortcuts for nonmembers ({} for alpha_beta)
    repeat_ms: int|None  # pinned in conf_lines; None = tmux default
    initial_ms: int|None # None = same as repeat_ms
    @property declarations -> tuple   # "bind-repeat <key> <table> 'set-option -ag @trace <MARKER>'" per member, in order
    @property conf_lines -> tuple     # ("set -g prefix <C-x>", ["set -g initial-repeat-time N"], ["set -g repeat-time N"], *root binds)
    def markers(self) -> dict         # {key: marker} for members AND root shortcuts
    def table_of(self, key) -> str    # group table of a member key, 'root' for a root shortcut, else ''

class Fixture:                       # namespace of static builders
    @staticmethod alpha_beta(*, repeat_ms=REPEAT_MS, initial_ms=None) -> Keymap
    @staticmethod second_keymap(*, repeat_ms=REPEAT_MS, initial_ms=None) -> Keymap

# exact data
alpha_beta:     prefix C-b; groups {'alpha': 'ab', 'beta': 'd'}; markers a->A b->B d->D; root {}
second_keymap:  prefix C-a; groups {'gamma': 'fg', 'delta': 'h'}; markers f->F g->G h->H; root {'r': 'R'}
                conf_lines = ("set -g prefix C-a", "set -g initial-repeat-time 600", "set -g repeat-time 600",
                              "bind-key -T root r set-option -ag @trace R")
# markers are the key's upper-case letter; "changed commands" = different markers per keymap

class Workspace:
    def write_declarations(self, lines, name=DECLARATIONS_FILE) -> str   # validates then writes; absolute path
    def checkout(self, name=CHECKOUT_DIR) -> str                        # copytree with ignore; refuses if it exists

class Server:
    def snapshot(self, *sections) -> bytes        # b"# list-keys\n" + out, b"# show-options -s command-alias\n" + out, ...
    def load_entrypoint(self, recipe, checkout, *, declarations=None) -> dict
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 1: CREATE tests/test_fixtures.py FIRST (red)
  - IMPLEMENT: the test classes under "Implementation Patterns" (names are the contract; add assertions, not fewer cases)
  - STYLE: unittest.TestCase; stdlib only; per test: ws = brharness.Workspace(); self.addCleanup(ws.close);
           srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root); self.addCleanup(srv.stop); srv.start([...], 'sleep 60')
  - RUN: python3 -B -m unittest discover -s tests -p 'test_fixtures.py' -v → ERROR (AttributeError: no Fixture) — the correct red state

Task 2: ADD constants, Workspace.write_declarations, Workspace.checkout, Keymap, Fixture to tests/brharness.py
  - RUN: DeclarationWriterTests, FixtureTests (data cases), CheckoutTests green

Task 3: ADD Server.snapshot, TPM_MIMIC and Server.load_entrypoint
  - PATTERN: every tmux call through self.run(); refusals raise HarnessError BEFORE any spawn (recipe/checkout/entry/
           declarations validated first); paths joined with os.path.join; quoting with shlex.quote per path
  - RUN: SnapshotTests, LoaderTests, ParseOrderTests green, then the full discover command → OK

Task 4: HYGIENE
  - RUN: git status --porcelain → only tests/brharness.py modified + tests/test_fixtures.py new (plus S1–S3 files if still untracked)
  - RUN: ls *.tmux in the repo root → nothing new; grep -c "time.sleep" tests/brharness.py → unchanged by this item (no new sleep)
  - RUN: find tests -name __pycache__ -o -name __init__.py → empty; find . -name 'pane*.bin' -not -path './.git/*' → unchanged
```

### Implementation Patterns & Key Details

```python
# --- Workspace additions -------------------------------------------------------------------
def write_declarations(self, lines, name=DECLARATIONS_FILE):
    lines = list(lines)
    for line in lines:
        if not isinstance(line, str) or "\n" in line:
            raise HarnessError("brharness: declaration lines must be single-line str")   # nothing written
    path = os.path.join(self.root, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path

def checkout(self, name=CHECKOUT_DIR):
    dst = os.path.join(self.root, name)
    if os.path.exists(dst):
        raise HarnessError("brharness: checkout %r already exists" % dst)
    shutil.copytree(str(REPO_ROOT), dst, ignore=shutil.ignore_patterns(".git", ".pi", "plan", "__pycache__", "*.bin"))
    return dst

# --- Keymap / Fixture ----------------------------------------------------------------------
class Keymap:
    def __init__(self, name, prefix, groups, root, repeat_ms, initial_ms):
        self.name, self.prefix, self.groups, self.root = name, prefix, dict(groups), dict(root)
        self.repeat_ms, self.initial_ms = repeat_ms, repeat_ms if initial_ms is None else initial_ms

    @property
    def declarations(self):
        return tuple("bind-repeat %s %s 'set-option -ag @trace %s'" % (key, table, key.upper())
                     for table, keys in self.groups.items() for key in keys)

    @property
    def conf_lines(self):
        lines = ["set -g prefix %s" % ("C-b" if self.prefix == b"\x02" else "C-a")]
        if self.initial_ms is not None:
            lines.append("set -g initial-repeat-time %d" % self.initial_ms)
        if self.repeat_ms is not None:
            lines.append("set -g repeat-time %d" % self.repeat_ms)
        lines.extend("bind-key -T root %s set-option -ag @trace %s" % (key, marker) for key, marker in self.root.items())
        return tuple(lines)

    def markers(self):
        out = {key: key.upper() for keys in self.groups.values() for key in keys}
        out.update(self.root)
        return out

    def table_of(self, key):
        for table, keys in self.groups.items():
            if key in keys:
                return table
        return "root" if key in self.root else ""

class Fixture:
    @staticmethod
    def alpha_beta(*, repeat_ms=REPEAT_MS, initial_ms=None):
        return Keymap("alpha_beta", b"\x02", {"alpha": "ab", "beta": "d"}, {}, repeat_ms, initial_ms)

    @staticmethod
    def second_keymap(*, repeat_ms=REPEAT_MS, initial_ms=None):
        return Keymap("second", b"\x01", {"gamma": "fg", "delta": "h"}, {"r": "R"}, repeat_ms, initial_ms)

# --- Server.snapshot ---------------------------------------------------------------------
def snapshot(self, *sections):
    names = [name for name, _ in SNAPSHOT_SECTIONS] if not sections else list(sections)
    known = dict(SNAPSHOT_SECTIONS)
    for name in names:
        if name not in known:
            raise HarnessError("brharness: unknown snapshot section %r (choose from %s)" % (name, ", ".join(known)))
    out = []
    for name in names:
        argv = known[name]
        out.append(("# " + " ".join(argv) + "\n").encode("utf-8") + self.run(*argv).stdout.encode("utf-8"))
    return b"".join(out)

# --- Server.load_entrypoint ----------------------------------------------------------------
def load_entrypoint(self, recipe, checkout, *, declarations=None):
    if recipe not in RECIPES:
        raise HarnessError("brharness: unknown recipe %r (choose from %s)" % (recipe, ", ".join(RECIPES)))
    if not isinstance(checkout, str) or not os.path.isdir(checkout):
        raise HarnessError("brharness: checkout %r is not a directory" % (checkout,))
    entry = os.path.join(checkout, ENTRY_POINT)
    if not os.path.isfile(entry):
        raise HarnessError("brharness: no entry point at %r; use ws.checkout() and (until P1.M3 lands) write a stub" % entry)
    if declarations is not None and not (isinstance(declarations, str) and os.path.isfile(declarations)):
        raise HarnessError("brharness: declarations %r is not a file" % (declarations,))
    if recipe == "tpm":
        self.run("set-option", "-g", "@plugin", PLUGIN_NAME)
        if declarations is not None:
            self.run("set-option", "-g", "@bind-repeat-file", declarations)      # README order: option BEFORE the runner
        runner = os.path.join(self._root, TPM_FIXTURE)
        with open(runner, "w", encoding="utf-8") as f:
            f.write(TPM_MIMIC)
        os.chmod(runner, 0o755)
        cp = self.run("run-shell", " ".join(shlex.quote(part) for part in (runner, entry)))  # /bin/sh -c '<mimic> <entry>'
    else:
        runner = None
        cp = self.run("run-shell", shlex.quote(entry))                                   # synchronous; rc/status propagate
        if declarations is not None:
            self.run("source-file", declarations)                                        # SEPARATE run = new parse
    return {"recipe": recipe, "entry": entry, "declarations": declarations, "runner": runner,
            "stdout": cp.stdout, "stderr": cp.stderr}
```

```python
# --- tests/test_fixtures.py — helpers (module level) --------------------------------------------------
STUB_TMUX = brharness.TMUX_BIN            # absolute: the workspace PATH is /usr/bin:/bin and BRHARNESS_TMUX may differ
STUB_SLOT, ARITY_SLOT = 81, 95            # default aliases end well below 80

def write_stub(checkout, body=""):
    """Stand-in entry point at <checkout>/bind_repeat.tmux (0755). Concatenation only — no % formatting."""
    path = os.path.join(checkout, brharness.ENTRY_POINT)
    head = ('#!/bin/sh\n'
            '# brharness stand-in for the product entry point (valid until P1.M3 lands)\n'
            '[ -n "${TMUX:-}" ] || { echo "tmux-bind-repeat: no socket context" >&2; exit 1; }\n'
            'socket="${TMUX%%,*}"\n')
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + body)
    os.chmod(path, 0o755)
    return path

def context_body():                      # records the job context in server options; prints nothing; exits 0
    return "".join([
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_socket "$TMUX"\n',
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_cwd "$PWD"\n',
        'file=$(', STUB_TMUX, ' -N -S "$socket" show-options -gv @bind-repeat-file 2>/dev/null)\n',
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_file "$file"\n',
        STUB_TMUX, ' -N -S "$socket" set-option -g @stub_done 1\n',
    ])

def alias_body():                        # registers a fake alias usable by a SEPARATE source-file
    return STUB_TMUX + ' -N -S "$socket" set-option -s command-alias[%d] "stub-repeat=set-option -ag @trace S"\n' % STUB_SLOT

def option(srv, name):                   # '' when unset (rc 1 'invalid option')
    return srv.run("show-options", "-gv", name, check=False).stdout.strip()
```

```python
# --- required cases (names are the contract) -----------------------------------------------------------------
class DeclarationWriterTests(TestCase):
    test_write_declarations_creates_repeat_keys_conf_with_a_trailing_newline
        # lines = Fixture.alpha_beta().declarations; p = ws.write_declarations(lines); p == ws.path('repeat-keys.conf');
        # os.path.isabs(p); open(p,'rb').read() == ("\n".join(lines) + "\n").encode(); second call with name='other.conf' -> ws.path('other.conf')
    test_write_declarations_refuses_non_string_and_multiline_lines_writing_nothing
        # assertRaises(HarnessError) for [b'x'], ['a\nb'], [None]; os.listdir(ws.root) has no 'repeat-keys.conf'

class FixtureTests(TestCase):
    test_alpha_beta_is_the_spec_fixture                     # exact data (Success Criteria bullet 2); .name == 'alpha_beta'; markers() == {'a':'A','b':'B','d':'D'}
    test_second_keymap_is_unrelated_to_alpha_beta           # exact data (bullet 3); table_of('f') == 'gamma', table_of('h') == 'delta', table_of('r') == 'root', table_of('z') == ''
    test_fixtures_use_no_prd_example_names                  # for both: no token from ('Left','Right','resize','swap','layout','M-n','M-p',',','.') in any declaration or conf line;
                                                             # 'bind-repeat' occurs exactly once per declaration; groups disjoint; keys disjoint; markers disjoint
    test_fixture_intervals_are_pinned_and_optional           # alpha_beta(repeat_ms=0) -> ('set -g prefix C-b','set -g initial-repeat-time 0','set -g repeat-time 0');
                                                             # alpha_beta(repeat_ms=None, initial_ms=250) -> ('set -g prefix C-b','set -g initial-repeat-time 250')
    test_fixture_conf_lines_are_accepted_by_a_real_server   # srv.start(Fixture.second_keymap().conf_lines, 'sleep 60'); show-options -gv prefix == 'C-a';
                                                             # repeat-time == '600'; list-keys contains '-T root' and ' r ' line (root shortcut exists); Fixture.alpha_beta().conf_lines likewise with 'C-b'
    test_fixture_declarations_are_valid_tmux_syntax_with_three_arguments
        # srv.start([], 'sleep 60'); log = ws.path('decl.log'); srv.run('set-option','-s','command-alias[%d]' % ARITY_SLOT,
        #   'bind-repeat=run-shell -b ' + shlex.quote('echo "#{1}|#{2}|#{3}|#{q:3}" >> ' + log));   # the stub alias CONSUMES the three arguments
        # srv.run('source-file', ws.write_declarations(Fixture.alpha_beta().declarations));
        # wait_until(lambda: os.path.exists(log) and open(log).read().count('\n') == 3, 5.0); then the log equals
        # "a|alpha|set-option -ag @trace A|set-option\\ -ag\\ @trace\\ A\nb|alpha|set-option -ag @trace B|set-option\\ -ag\\ @trace\\ B\n"
        # "d|beta|set-option -ag @trace D|set-option\\ -ag\\ @trace\\ D\n"   (#{q:3} = sh-escaped COMMAND)

class SnapshotTests(TestCase):
    test_snapshot_is_deterministic_across_fresh_servers
        # srv2 = brharness.Server(ws.path('t.sock'), env=ws.env, root=ws.root).start([], 'sleep 60'); self.addCleanup(srv2.stop)
        # a = srv.snapshot(); a == srv2.snapshot(); a.startswith(b'# list-keys\n'); b'# show-options -s command-alias\n' in a; b'# show-options -g\n' in a
    test_snapshot_sections_are_isolated_bytes
        # keys = srv.snapshot('keys'); keys == b'# list-keys\n' + srv.run('list-keys').stdout.encode(); srv.snapshot('keys','options') == keys + srv.snapshot('options')
        # srv.run('set-option','-g','prefix','C-a') -> snapshot('keys') unchanged, snapshot('options') changed;
        # srv.run('bind-key','-T','root','r','set-option','-ag','@trace','R') -> snapshot('options') unchanged vs. previous, snapshot('keys') changed;
        # srv.run('set-option','-s','command-alias[90]','x=y') -> only snapshot('aliases') changed
    test_snapshot_refuses_unknown_sections_without_spawning
        # patch('brharness.subprocess.run') as sp; assertRaises(HarnessError, srv.snapshot, 'bogus'); sp.assert_not_called()
    test_fresh_server_snapshot_has_no_fixture_or_product_names
        # snap = srv.snapshot(); for token in ('alpha','beta','gamma','delta','bind-repeat','@trace','stub','bind-repeat-file'): token.encode() not in snap

class CheckoutTests(TestCase):
    test_checkout_copies_the_repo_into_a_path_with_spaces_and_preserves_modes
        # ck = ws.checkout(); ck == ws.path('check out dir'); os.path.isdir(os.path.join(ck,'tests')); same mode bits for
        # tests/brharness.py in REPO_ROOT and ck (stat.S_IMODE equal); none of .git, plan, .pi exist under ck; no *.bin anywhere under ck;
        # os.path.exists(os.path.join(ck, ENTRY_POINT)) == os.path.exists(os.path.join(str(brharness.REPO_ROOT), ENTRY_POINT))
    test_checkout_refuses_an_existing_destination          # second ws.checkout() -> HarnessError mentioning 'already exists'

class LoaderTests(TestCase):
    test_load_entrypoint_refuses_bad_input_before_any_spawn
        # ck = ws.checkout(); patch('brharness.subprocess.run') as sp; wrong recipe, missing dir, missing entry, missing declarations -> HarnessError each; sp.assert_not_called()
    test_tpm_recipe_executes_the_entry_point_through_the_mimic_with_output_discarded
        # write_stub(ck, context_body() + 'echo STUB-STDOUT\n'); r = srv.load_entrypoint('tpm', ck); r['recipe']=='tpm'; r['runner'] == ws.path('tpm_fixture.sh');
        # os.access(r['runner'], os.X_OK); '>/dev/null 2>&1' in open(r['runner']).read(); r['stdout'] == ''; option(srv,'@plugin') == 'dabstractor/tmux-bind-repeat';
        # option(srv,'@stub_socket').startswith(ws.socket_path + ','); option(srv,'@stub_cwd') == ws.root; option(srv,'@stub_done') == '1'
    test_explicit_recipe_runs_the_entry_point_synchronously_and_surfaces_stdout
        # write_stub(ck, context_body() + 'echo STUB-STDOUT\n'); r = srv.load_entrypoint('explicit', ck); 'STUB-STDOUT' in r['stdout']; r['runner'] is None;
        # option(srv,'@stub_done') == '1' immediately (no wait); option(srv,'@plugin') == '' (explicit recipe sets no @plugin)
    test_explicit_recipe_propagates_a_failing_entry_point_tpm_swallows_it
        # write_stub(ck, 'exit 3\n'); assertRaises(HarnessError, srv.load_entrypoint, 'explicit', ck) with 'exited 3' in str(cm.exception);
        # fresh server: srv.load_entrypoint('tpm', ck) returns rc-side nothing to check -> option(srv,'@stub_done') == '' (no effect) and no exception
    test_non_executable_entry_point_is_a_refusal_under_explicit_and_a_silent_no_op_under_tpm
        # write_stub(ck, context_body()); os.chmod(entry, 0o644); assertRaises(HarnessError, ... 'explicit') with 'exited 126'; then under 'tpm' no error, option(srv,'@stub_done') == ''
        # os.chmod(entry, 0o755); explicit again -> @stub_done == '1'
    test_tpm_recipe_sets_the_file_option_before_running_the_mimic
        # write_stub(ck, context_body()); d = ws.write_declarations(['# none']); srv.load_entrypoint('tpm', ck, declarations=d);
        # option(srv,'@bind-repeat-file') == d; option(srv,'@stub_file') == d   (the stub read it DURING the run)
    test_explicit_recipe_with_declarations_sources_after_the_entry_point
        # write_stub(ck, alias_body()); d = ws.write_declarations(['stub-repeat']); r = srv.load_entrypoint('explicit', ck, declarations=d); r['declarations'] == d;
        # option(srv,'@trace') == 'S'

class ParseOrderTests(TestCase):          # PRD §2 "Why not inline?" encoded
    test_separate_source_file_sees_an_alias_registered_by_the_entry_point   # same as the last loader test, on its own server
    test_inline_declarations_fail_on_a_fresh_server_and_pass_on_reload
        # write_stub(ck, alias_body()); conf = ws.path('inline.conf') = "run-shell " + shlex.quote(entry) + "\nstub-repeat\n"
        # cp = srv.run('source-file', conf, check=False); cp.returncode == 1; 'unknown command: stub-repeat' in cp.stdout
        # srv.load_entrypoint('explicit', ck)  (alias now exists for sure); cp = srv.run('source-file', conf, check=False); cp.returncode == 0; option(srv,'@trace') == 'S'
    test_stub_outside_the_workspace_is_never_written
        # after all loader tests: os.path.exists(os.path.join(str(brharness.REPO_ROOT), ENTRY_POINT)) unchanged (False until P1.M3) — assert not created by this test:
        # write_stub raises HarnessError when checkout is not under ws.root? (no: just assert REPO_ROOT has no new *.tmux: glob('*.tmux') in REPO_ROOT == the product's entry only)
```

### Integration Points

```yaml
TEST_RUNNER:      # the one command, from the repository root (harness_design; S1's gate)
  - command: "python3 -B -m unittest discover -s tests -p 'test_*.py' -v"
  - orchestrator gate: no .prd/checks.json exists → this command IS the required gate; exit 0, no skips
LATER_SUBTASKS:   # consumers — do NOT implement here
  - P1.M1.T2 (control pair): srv.start_recorder(Fixture.alpha_beta(repeat_ms=...).conf_lines); bind members by hand with
    bind-key -r -T alpha a set-option -ag @trace A; markers via Keymap.markers()
  - P1.M4.T1.S1: two keymaps = Fixture.alpha_beta() and Fixture.second_keymap(); prefix bytes from Keymap.prefix; the
    nonmember in alpha_beta is 'd' (pane bytes), in second_keymap it is 'r' (root marker 'R', no pane bytes)
  - P1.M4.T2.S1: ck = ws.checkout(); before = srv.snapshot('keys'); srv.load_entrypoint(recipe, ck) with no
    declarations → snapshot('keys') == before; with declarations → differs; both recipes, path with spaces
  - P1.M4.T2.S2/S3: snapshot('aliases') / snapshot('options') for "unrelated bindings/options byte-for-byte"
  - P1.M3 (product): writes REPO_ROOT/bind_repeat.tmux (executable, #!/bin/sh); from then on ws.checkout() carries the
    real entry point and the stubs in test_fixtures.py are only used where a stub is the point (stdout/exit/parse order)
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat      # must be the repo root
python3 -B -c "import ast,sys; [ast.parse(open(f).read(), f) for f in sys.argv[1:]]" tests/brharness.py tests/test_fixtures.py   # no output = OK; no __pycache__ created
python3 -B -c "import sys; sys.path.insert(0,'tests'); import brharness as b; f=b.Fixture.alpha_beta(); s=b.Fixture.second_keymap(); print(f.declarations[0], s.prefix, s.conf_lines[0], b.checkout if hasattr(b,'checkout') else '', b.TPM_MIMIC.splitlines()[0])"
# Expected: "bind-repeat a alpha 'set-option -ag @trace A' b'\x01' set -g prefix C-a  #!/bin/sh". Do NOT use python3 -m py_compile (writes __pycache__).
```

### Level 2: Unit Tests (the deliverable)

```bash
python3 -B -m unittest discover -s tests -p 'test_fixtures.py' -v     # every test ... ok; "OK"; exit 0; no "skipped" (≈ 4–6 s: ~14 servers, each run-shell ≈ 5 ms)
python3 -B -m unittest discover -s tests -p 'test_*.py' -v             # S1 + S2 + S3 + S4 → OK
```

### Level 3: Integration Testing (no leaked servers, fail-not-skip, no stray artifacts)

```bash
count() { python3 -c "import glob; print(sum(1 for p in glob.glob('/proc/[0-9]*/cmdline') if b'brharness-' in open(p,'rb').read()))"; }
before=$(count); python3 -B -m unittest discover -s tests -p 'test_*.py' >/dev/null 2>&1; rc=$?; after=$(count); echo "rc=$rc before=$before after=$after"
# Expected: rc=0 and before == after (normally 0 == 0)
BRHARNESS_TMUX=/nonexistent/tmux python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | grep -E "FAILED|RuntimeError" | head -2   # FAILED (errors=N), never "skipped"
ls -d /tmp/brharness-* 2>/dev/null | head -1                     # Expected: no output
ls *.tmux 2>/dev/null                                           # Expected: nothing until P1.M3 lands (never a stub here)
python3 -B -m unittest discover -s tests -p 'test_fixtures.py' -v 2>&1 | grep -E "test_tpm_recipe_executes|test_inline_declarations"   # both "... ok"
```

### Level 4: Hygiene

```bash
git status --porcelain                                              # Expected: " M tests/brharness.py", "?? tests/test_fixtures.py" (+ S1–S3 files if still untracked)
find tests -name __pycache__ -o -name __init__.py | wc -l           # Expected: 0
grep -c "skipTest\|skipIf\|skipUnless\|expectedFailure" tests/test_fixtures.py   # Expected: 0
grep -n "kill-server\|SIGKILL\|pkill\|pgrep\|shell=True\|threading\|time.sleep" tests/test_fixtures.py   # Expected: nothing (sleep only inside S2's wait_until)
grep -n '\btrace()\|ctrl(' tests/brharness.py | grep -v "S3"        # additions must not call S3 names (this item is PTY-free)
grep -n "% " tests/test_fixtures.py | grep -v "STUB_SLOT\|ARITY_SLOT\|%d\|% ("   # no %-formatted stub text
```

## Final Validation Checklist

### Technical Validation
- [ ] Level 1 syntax/import check passes with no `__pycache__`
- [ ] Level 2: `test_fixtures.py` OK; full discover command OK, exit 0, zero skips
- [ ] Level 3: `brharness-` process count identical before/after; missing tmux still fails the suite; no `*.tmux` added to the repository root
- [ ] Level 4: only `tests/brharness.py` modified and `tests/test_fixtures.py` added; S1/S2/S3 code untouched except additions; no stray recorder/declaration files in the checkout

### Feature Validation
- [ ] `write_declarations`: exact bytes, trailing newline, refusals write nothing
- [ ] Fixtures: exact SPEC data; second keymap disjoint and unrelated; no PRD example names; intervals pinned and optional; conf lines accepted by a real server; declarations parse as three arguments with COMMAND as one quoted argument
- [ ] `snapshot()`: deterministic, section-isolated, sensitive to prefix/root/alias changes, unknown section refused before spawning; fresh baseline has no fixture/product names
- [ ] `checkout()`: `<ws>/check out dir`, modes preserved, `.git`/`plan`/`.pi`/`*.bin` excluded, second call refused
- [ ] Loaders: TPM mimic executes the entry with output discarded and `@plugin`/`@bind-repeat-file` set before it; explicit runs synchronously, captures stdout, propagates exit status (rc 126 for non-executable); TPM swallows failures; explicit sources declarations in a separate parse; inline declarations fail on a fresh server and pass on reload

### Code Quality Validation
- [ ] Public names exactly: `DECLARATIONS_FILE`, `CHECKOUT_DIR`, `ENTRY_POINT`, `TPM_FIXTURE`, `PLUGIN_NAME`, `RECIPES`, `REPEAT_MS`, `SNAPSHOT_SECTIONS`, `TPM_MIMIC`, `Keymap(name, prefix, groups, root, repeat_ms, initial_ms)` with `declarations/conf_lines/markers()/table_of()`, `Fixture.alpha_beta/second_keymap`, `Workspace.write_declarations/checkout`, `Server.snapshot/load_entrypoint`
- [ ] stdlib only; Python 3.8+ syntax; messages prefixed `brharness: `; no thread, no sleep, no `kill-server`, no signal; no `%`-formatted shell text
- [ ] No P1.M2/P1.M3 functionality (no adapter, no alias slot logic, no real entry point); `test_isolation.py`/`test_server.py`/`test_client.py` unchanged

### Documentation & Deployment
- [ ] No README/PRD/SPEC/CHANGELOG changes (test infrastructure only)
- [ ] Module docstring of `brharness.py` gains one line documenting fixtures/snapshots/loaders; nothing user-facing

---

## Anti-Patterns to Avoid

- ❌ Writing a `*.tmux` (stub or fixture) into the repository root — TPM executes every root-level `*.tmux`; stubs live only in `ws.checkout()`
- ❌ `source-file` of the declarations in the SAME parse as the `run-shell` (works on reload, fails on a fresh server) — always a separate `Server.run`
- ❌ `%`-formatting stub or mimic text (breaks `${TMUX%%,*}`); passing `REPO_ROOT` to the loader instead of the workspace copy; unquoted paths in the `run-shell` string
- ❌ Asserting on rc/stdout under the TPM recipe (both are discarded by contract) — assert on effects
- ❌ `show-options -sv command-alias[N]` rc as "is set" (rc 0 for empty slots); slots below 80 for stubs (default aliases live there); `stub-repeat x` with an argument-less alias value
- ❌ Calling S3's `trace()`/`ctrl()` from brharness additions (this item is PTY-free); editing S1/S2/S3 code; `skip*`/`expectedFailure`; `tests/__init__.py`; `python3 -m py_compile`
- ❌ TAB as a separator in any parsing of tmux output (`LANG=C` rewrites it to `_`)

**Confidence Score**: 9/10 — every behaviour the design depends on was verified on this host (tmux 3.8a, Python 3.14) against the landed S1/S2 code: snapshot determinism, synchronous `run-shell` with captured stdout and propagated exit status, the TPM mimic with a spaced path, `TMUX` resolution, the separate-parse property and its inline negative control, the three-argument arity of the SPEC declarations, and the fresh-server baseline. Residual risk: S3 landing with overlapping names (none of the names above appear in its PRP) and a workspace copy that is slower than expected on a cold filesystem (ignored dirs keep it to a few files).
