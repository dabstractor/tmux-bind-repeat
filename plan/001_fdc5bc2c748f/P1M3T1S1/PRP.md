---
name: "PRP P1.M3.T1.S1 — Resolve plugin directory and invoking socket; fail closed (bind_repeat.tmux, tests/test_registration.py)"
description: |
Creates the product's sole executable entry point `bind_repeat.tmux` (#!/bin/sh, 0755, POSIX, `set -u`): PLUGIN_DIR
is the PHYSICAL directory of `$0` (`CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P`), proven by `scripts/bind-repeat.sh`
being present; SOCKET is the first comma-separated field of the `SOCKET,PID,COUNT` triple tmux exports as `$TMUX` to
run-shell jobs (where both TPM and the README recipe run the file); without a usable context it prints ONE
`tmux-bind-repeat:` line on stderr and exits 1 BEFORE any tmux call (recording PATH shim proves zero calls);
`t() { "$TMUX_BIN" -N -S "$SOCKET" "$@"; }` is defined for every later step. A NEW `tests/test_registration.py`
(10 unittest tests, stdlib only) pins this by direct execution (exec bit + shebang, `env -u TMUX`, eight malformed
triples, an unresolvable `$0`, a lone copy without scripts/), by an EXIT-trap dump (values + the real `t` call through
the shim, from the repo, a spaced checkout and a directory symlink, cwd=/), and on a private brharness server through
BOTH README recipes from `<workspace>/check out dir` with a shim first on the server's PATH (silent, keys unchanged =
BR1, every call names the invoking socket, `source-file` of the entry installs nothing). README.md gains one "Loading"
paragraph (Mode A: TPM or run-shell, never source-file, and why). No other file changes.
---

## Goal

**Feature Goal**: SPEC "Registration and parse order" step 1 becomes real, executable code: `bind_repeat.tmux` finds
its own directory from its own path and the server that invoked it from `$TMUX`, refuses to run otherwise, and exposes
`PLUGIN_DIR`, `SOCKET` and `t()` as the foundation P1.M3.T1.S2 (gate), P1.M3.T2 (alias slot) and P1.M3.T3 (file) build on.

**Deliverable**: CREATE `bind_repeat.tmux` (repo root; the ONLY root-level `*.tmux`; complete file under
"Implementation Patterns"); CREATE `tests/test_registration.py` (complete file under "Implementation Patterns");
MODIFY `README.md` (insert one paragraph after "The file is separate on purpose. …" — exact text under Task 4).

**Success Definition**: `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 10 tests … OK`
(zero skips); full suite green; `sh -n bind_repeat.tmux` + `shellcheck bind_repeat.tmux` clean; bashism grep 0;
`ruff check tests/test_registration.py` clean; `tests/brharness.py` byte-identical; the mutations under Level 4 each
fail at least one named test; `git status --porcelain | grep -v '^.. plan/'` shows exactly `?? bind_repeat.tmux`,
`?? tests/test_registration.py`, ` M README.md` (plus whatever P1.M2.T2.S3 is still landing in parallel — see Task 0).

## User Persona

**Target User**: the implementing agent; then P1.M3.T1.S2 (calls `t`), P1.M3.T2.S2 (uses `"$PLUGIN_DIR/scripts/bind-repeat.sh"`),
P1.M4.T2.S1/S3 (extend `tests/test_registration.py`; reuse `RegistrationCase`, `read_log`, `UNSET`, `MALFORMED`), and
the end user who installs the plugin anywhere (path with spaces, no TPM) or misloads it.

**Use Case**: a user clones the plugin under `~/.config/tmux/plugins/tmux-bind-repeat` and either lets TPM run it or
writes `run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'`. tmux hands the job `TMUX=<socket>,<pid>,<n>`;
the entry derives everything from that and from its own path. A user who runs it from a shell or `source-file`s it gets
one line telling them to load it with TPM or run-shell, and nothing on their server changes.

**User Journey**: (1) tmux config runs TPM (or the run-shell line) → (2) the file executes, resolves `PLUGIN_DIR` (physical,
spaces-safe) and `SOCKET` → (3) later steps register the alias and load the file through `t`, always on that socket →
(4) misloaded without `$TMUX`, it exits 1 before touching anything.

**Pain Points Addressed**: plugins that assume `~/.tmux/plugins/…`, break on spaces, or quietly run against a default
server (`tmux` without `-S` reaches `/tmp/tmux-<uid>/default` — on this machine the user's LIVE server). The shim in
every test makes a default-server retry visible instead of destructive.

## Why

- **Business value**: BR9 ("No install-location assumptions … Test nondefault path, two servers") and BR1 ("Registering
  the plugin alone binds nothing") start here; SPEC step 1 is a hard safety rule ("Never retry against a default server").
- **Integration**: consumes `brharness.Workspace.checkout`/`Server.load_entrypoint`/`snapshot` and `test_adapter.SHIM`/
  `AdapterCase` (P1.M1.T1.S4, P1.M2.T1.S1); `scripts/bind-repeat.sh` is untouched (P1.M2.T2.S3 may be adding a comment
  in parallel — no conflict).
- **Problems solved**: one auditable resolution block; a fail-closed boundary with an exact message; a permanent
  `tests/test_registration.py` home for the P1.M4.T2 suites.

## What

1. **Input**: none (new file). Reads only `$0` and `$TMUX`; touches the filesystem only to test `-f "$PLUGIN_DIR/scripts/bind-repeat.sh"`.
2. **Logic**: as the complete script below. Order: resolve+prove directory → validate `$TMUX` → define `t()`. Any failure:
   `tmux-bind-repeat: …` on stderr, exit 1, zero tmux calls, nothing bound or set.
   | `$TMUX` | Result |
   | --- | --- |
   | unset, `''` | exit 1, `…no tmux server context (TMUX is unset); load this file with TPM or run-shell` |
   | `,` `,1,0` `abc` `abc,1` `abc,1,` `a,,0` `a,b,c,d` | exit 1, `…no tmux server context (TMUX is malformed); load this file with TPM or run-shell` |
   | `abc,1,0`, `/tmp/a b/s.sock,603788,0` | exit 0, silent, no tmux call yet (S2 adds the gate) |
   | `$0` not in a directory, or the directory lacks `scripts/bind-repeat.sh` | exit 1 naming `$0` / the directory, zero calls |
3. **Output**: `PLUGIN_DIR` (physical, absolute), `SOCKET`, `t()` in `bind_repeat.tmux`; exit 0 and no output on success.
4. **Docs**: README.md "Loading" paragraph (Mode A edit).
5. **Out of scope**: the version/capability gate (P1.M3.T1.S2 — the script ends with its marker), alias ownership
   (P1.M3.T2), `@bind-repeat-file` loading (P1.M3.T3), `display-message` surfacing (needs a server; impossible on this
   path by construction), release README rewrite (P1.M5.T3.S1), POSIX gate (P1.M5.T1.S1).

### Success Criteria

- [ ] `bind_repeat.tmux` is the only root-level `*.tmux`, starts `#!/bin/sh`, is executable (0755), passes `sh -n`, shellcheck (no directives needed) and the bashism grep
- [ ] Direct execution without `$TMUX` (whitelist env == `env -u TMUX`) and with `TMUX=''`: exit 1, empty stdout, the exact UNSET line, ZERO tmux calls (shim log absent)
- [ ] Eight malformed triples: exit 1, empty stdout, exact MALFORMED line, zero calls
- [ ] Valid triple: exit 0, no output; any tmux call (none yet) begins `-N -S <that socket>`
- [ ] `$0` in a non-directory / a directory without `scripts/bind-repeat.sh`: exit 1, message names `$0` / the physical directory, zero calls
- [ ] Dump from the repo entry, from `<ws>/check out dir/bind_repeat.tmux` and through a directory symlink, with `cwd=/`: `PLUGIN_DIR` == physical directory, `SOCKET` == the part before the first comma of a socket path containing a space; the trap-issued `t display-message -p probe` reaches the shim as `["-N","-S",socket,"display-message","-p","probe"]`
- [ ] TPM recipe and explicit recipe on a private server from the spaced checkout: exit silent, `list-keys` byte-identical before/after, every shim-logged call begins `["-N","-S",<server socket>]`; `source-file` of the entry → nonzero rc, keys unchanged, zero calls
- [ ] README names TPM/run-shell as the loaders, says never `source-file`, and gives the unset-context message
- [ ] `tests/brharness.py`, `scripts/bind-repeat.sh`, every other test file unchanged; full suite green, zero skips

## All Needed Context

### Context Completeness Check

"If someone knew nothing about this codebase, would they have everything needed to implement this successfully?"
Yes: the complete script, the complete test file, the exact README paragraph, every verified tmux/shell fact the
assertions rest on (notes §1), the harness contracts (`checkout`, `load_entrypoint`, `snapshot`, `Workspace(PATH=…)`
override limits, `AdapterCase`), the parallel-work caveat, and mutations that prove the tests bite.

### Documentation & References

```yaml
# MUST READ - Include these in your context window
- file: bind_repeat.tmux   (does not exist yet — CREATE it from "Implementation Patterns" verbatim, then chmod 755)
  why: the deliverable. POSIX sh, set -u, no bashisms; ends with the S2 marker line.
  gotcha: `CDPATH='' cd` (not `CDPATH= cd`: shellcheck SC1007); never `%`-format Python strings containing `${TMUX%%,*}`.
- file: tests/test_registration.py   (does not exist yet — CREATE it from "Implementation Patterns" verbatim)
  why: the second deliverable. Subclasses test_adapter.AdapterCase for direct execution; RegistrationCase for servers.
- file: tests/test_adapter.py   (SHIM, AdapterCase: ws, shim first on PATH, self.log, self.env, tmux_argv())
  why: reuse, do not copy. `AdapterCase.setUp` builds the whitelist env (no TMUX, private HOME, PATH=/usr/bin:/bin with
       the shim first) and `TMUX_SHIM_LOG`. It has no test methods of its own, so subclassing adds no tests.
  gotcha: the shim log accumulates within a test — remove `self.log` between subTests.
- file: tests/brharness.py   (Workspace, Workspace.checkout, Server.run/start/snapshot/load_entrypoint, ENTRY_POINT, TPM_MIMIC)
  why: `ws.checkout()` → `<root>/check out dir` (copy2: exec bit survives; .git/.pi/plan ignored). `srv.load_entrypoint("tpm", ck)`
       runs the mimic `<root>/tpm_fixture.sh <entry>` via run-shell (output discarded, failures swallowed) after setting
       `@plugin`; `("explicit", ck)` runs `run-shell <quoted entry>` synchronously (nonzero exit → HarnessError; stdout/stderr
       returned). `srv.snapshot("keys")` → bytes of `list-keys`. `Server(socket, env=…, root=…)` accepts any env dict.
  gotcha: never edit brharness.py; `OVERRIDABLE` is PATH/LANG/TERM/SHELL only (a job cannot carry TMUX_SHIM_LOG → the
       server-side shim bakes its log path in); `Server.start` refuses a second call; teardown is addCleanup(srv.stop).
- file: tests/test_fixtures.py   (write_stub, context_body, LoaderTests)
  why: the existing stub-based proof that a job sees TMUX=<socket>,<pid>,0 and the mimic mechanics; its `write_stub`
       overwrites the checkout's entry — still fine once the real file exists (the checkout-equality test at line 316 is conditional).
- file: scripts/bind-repeat.sh   (line 83: `tmux -N -S "$SOCKET" …`)
  why: the entry's `t()` mirrors the adapter's call shape and bare `tmux` PATH lookup. Do not modify it.
- file: README.md
  why: Mode A edit — insert the Task 4 paragraph after the paragraph "The file is separate on purpose: …".
  gotcha: keep the "Design stage" banner and everything else (P1.M5.T3.S1 owns the rewrite).
- file: plan/001_fdc5bc2c748f/P1M2T2S3/PRP.md   ("Success Definition", Task 0)
  why: S3 is being implemented IN PARALLEL: ` M scripts/bind-repeat.sh` (comment-only) and/or `?? tests/test_reload.py` in
       `git status` are EXPECTED and not a reason to stop. S3's rule "never create a root-level *.tmux" was scoped to its
       own work; this item is the one that creates the single allowed file.
- file: plan/001_fdc5bc2c748f/P1M3T1S1/research/notes.md   (verified facts table, design decisions, hazards)
  why: every assertion in the tests traces to a row there; probe_context.py reproduces them.
- file: plan/001_fdc5bc2c748f/architecture/system_context.md   (§5 "Execution context of the entry point")
  why: run-shell exports TMUX=<socket>,<pid>,<n>; TPM executes `*.tmux` files with output discarded; any root-level
       `*.tmux` would be executed by TPM.
- url: https://man.openbsd.org/tmux.1#ENVIRONMENT
  why: "TMUX … the socket path, the PID of the server and the session ID (or 0), separated by commas" — the triple parsed here.
  critical: a socket path containing a comma cannot be recovered from `$TMUX`; TPM gives the entry no arguments, so this is a documented limit, not a bug to fix.
- url: https://man.openbsd.org/tmux.1#run-shell
  why: run-shell (no -b) is synchronous, runs `/bin/sh -c` in the current pane's directory (so `$0` may be relative — `dirname` handles it) and inherits the server's PATH.
  critical: a `tmux` call without `-S` inside a job reaches the DEFAULT socket (/tmp/tmux-<uid>/default) — the user's live server; only `-N -S "$SOCKET"` is allowed, and the shim makes any violation visible.
- url: https://github.com/tmux-plugins/tpm/blob/master/scripts/source_plugins.sh
  why: `silently_source_all_tmux_files` executes `"$tmux_file" >/dev/null 2>&1` → shebang + exec bit required; output discarded (what the harness TPM_MIMIC reproduces).
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_06_02
  why: `${parameter%%word}`, `${parameter#word}` (shortest/longest prefix/suffix removal) — the triple validation.
  critical: `case` patterns cannot express "exactly two commas" (`*` matches commas); use the `#`/`%%` chain exactly as written.
- url: https://pubs.opengroup.org/onlinepubs/9699919799/utilities/cd.html  and  https://pubs.opengroup.org/onlinepubs/9699919799/utilities/pwd.html
  why: `cd -P`/`pwd -P` physical path; `CDPATH=''` prefix assignment; `trap … 0` runs on shell exit even after `exit` in a dot-sourced file (the dump pattern).
- url: https://www.shellcheck.net/wiki/SC1007  and  https://www.shellcheck.net/wiki/SC2034
  why: why `CDPATH='' cd` and why PLUGIN_DIR is proven with `-f` (a use), so the file needs no shellcheck directives.
```

### Current Codebase tree

```bash
# repo root: /home/dustin/.config/tmux/plugins/tmux-bind-repeat   (tmux 3.8a, /bin/sh -> bash, Python 3.14, unittest, stdlib only)
scripts/
  bind-repeat.sh      # P1.M2 adapter; uses bare `tmux -N -S "$SOCKET"`; S3 may be touching its last comment in parallel
tests/
  brharness.py        # md5 acbb3dbe685c8906cfe919110b13e748 — DO NOT EDIT (Workspace.checkout, Server.load_entrypoint/snapshot, TPM_MIMIC)
  test_adapter.py     # SHIM, AdapterCase (recording PATH shim), fields()
  test_fixtures.py    # write_stub/context_body + LoaderTests (stub entry through both recipes)
  test_key.py test_table.py test_member.py test_dispatcher.py test_reload.py(S3, landing)   # untouched
  test_registration.py   # does not exist yet (this item creates it)
README.md             # "Design stage" README; no install section yet — one paragraph is added here
bind_repeat.tmux      # does not exist yet (this item creates it; the only root-level *.tmux)
```

### Desired Codebase tree with files to be added and responsibility of file

```bash
bind_repeat.tmux          # NEW 0755: resolve dir + socket, fail closed, define t(); S2 marker at the end
tests/test_registration.py   # NEW: EntryFileTests ×1, ContextTests(AdapterCase) ×6, LoadTests(RegistrationCase) ×3
README.md                 # MODIFIED: one "Loading" paragraph inserted (Mode A)
everything else           # UNCHANGED
```

### Known Gotchas of our Codebase & Library Quirks

```sh
# CRITICAL: the tmux client does NOT use $TMUX to find its server: a bare `tmux` inside a run-shell job hits the
#   default socket (/tmp/tmux-<uid>/default = the user's LIVE server on this machine). Hence t() always passes -N -S,
#   and every server-side test starts its server with a recording shim first on PATH (a violation is logged, not executed).
# CRITICAL: never pass os.environ (or a dict built from it) to the entry: the agent's own TMUX names the live server.
#   Build env from ws.env / AdapterCase.env (whitelist: no TMUX, private HOME). Direct execution there == `env -u TMUX`.
# CRITICAL: run-shell jobs inherit the SERVER's environment; Workspace overrides are PATH/LANG/TERM/SHELL only, so the
#   server-side shim must bake its log path into the script (test_adapter.SHIM reads $TMUX_SHIM_LOG — unusable in a job).
# CRITICAL: `case $TMUX in *,*,*)` is WRONG (shell `*` matches commas) — use the #/%% chain in the script verbatim.
# CRITICAL: the script runs under set -u: `${TMUX%%,*}` on an UNSET TMUX aborts with "TMUX: unbound variable"
#   (rc 1, wrong message) — the `case ${TMUX-}` guard must come BEFORE any other expansion of TMUX. Verified the hard way.
# CRITICAL: Python '%'-formatting a string that contains ${TMUX%%,*} collapses '%%' — concatenate (test_fixtures warns).
# GOTCHA: the TPM recipe swallows everything (rc, stdout, stderr): its only observables are "no harm" (keys unchanged)
#   and the shim log. The explicit recipe propagates rc (126 without the exec bit → HarnessError).
# GOTCHA: the shim log accumulates within one test; os.remove(self.log) between subTests; slice by `before` otherwise.
# GOTCHA: `source-file` of the entry returns rc 1 with EMPTY stderr under -N (errors go to the message line): assert rc only.
# GOTCHA: bash prints its own `cd: …: Not a directory` line before ours → assert stderr *ends with* our message there.
# GOTCHA: dash is not installed: POSIX by inspection (sh -n, shellcheck, bashism grep). Never create tests/__init__.py.
# GOTCHA: the checkout copies the working tree: S3's in-progress files may appear in it — irrelevant to these tests.
```

## Implementation Blueprint

### Data models and structure

```sh
# bind_repeat.tmux — variables and function (the contract later items consume)
TMUX_BIN=tmux                         # PATH lookup at call time, like the adapter; no environment knob
PLUGIN_DIR=<physical dir of $0>       # proven by -f "$PLUGIN_DIR/scripts/bind-repeat.sh"; T2.S2 uses it for the helper path
SOCKET=${TMUX%%,*}                    # the invoking server's socket; valid only when TMUX is SOCKET,PID,COUNT
t COMMAND ARGS...                     # == "$TMUX_BIN" -N -S "$SOCKET" COMMAND ARGS...   (every later server call)
```

```python
# tests/test_registration.py
UNSET, MALFORMED               # the two exact stderr lines (bytes compared)
read_log(path) -> [argv, …]    # shim log (NUL-separated fields, one call per line) -> list of argv lists
EntryFileTests                  # the only root *.tmux; shebang; X_OK; sh -n; bashism regex
ContextTests(AdapterCase)       # run_entry(tmux="<unset>", argv0=None); assert_fails_closed(proc, msg); dump(entry, tmux) -> (PLUGIN_DIR, SOCKET)
RegistrationCase               # ws + baked-log shim + Server(env=PATH-shim first) + ws.checkout(); calls(); keys(); assert_only_invoking_socket()
LoadTests(RegistrationCase)     # both recipes + source-file
```

### Implementation Tasks (ordered by dependencies)

```yaml
Task 0: PREFLIGHT (no writes)
  - RUN: cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat && git status --porcelain | grep -v '^.. plan/'
        # EXPECTED: nothing from THIS item's files (no bind_repeat.tmux, tests/test_registration.py). ` M scripts/bind-repeat.sh`
        # and/or `?? tests/test_reload.py` / `?? tests/test_dispatcher.py` are S2/S3 landing in parallel — IGNORE them.
        # Anything touching tests/brharness.py or README.md → STOP and report.
  - RUN: ls tests/__init__.py 2>/dev/null; md5sum tests/brharness.py     # no __init__.py ; acbb3dbe685c8906cfe919110b13e748
  - RUN: PYTHONPATH=tests python3 -c "import brharness, test_adapter; assert brharness.ENTRY_POINT == 'bind_repeat.tmux' and brharness.CHECKOUT_DIR == 'check out dir'; assert not [m for m in dir(test_adapter.AdapterCase) if m.startswith('test_')]; print('contract ok')"
  - RUN: python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3      # OK before you start (baseline)

Task 1: CREATE bind_repeat.tmux — copy the script under "Implementation Patterns" verbatim; chmod 755
  - RUN: sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean      # no output before "clean" = no findings
  - RUN: grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
  - RUN: env -u TMUX ./bind_repeat.tmux; echo "rc=$?"   # the UNSET line, rc=1  (NEVER run it with your own TMUX)

Task 2: CREATE tests/test_registration.py — copy the file under "Implementation Patterns" verbatim
  - RUN: ruff check tests/test_registration.py && python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
        # expected: 10 "test_… ok", "Ran 10 tests", "OK", no "skipped"
        # a failure here is a bug in the TEST or the script copy — never "fix" brharness.py or the adapter

Task 3: MODIFY README.md — insert the Task 3 paragraph after the paragraph beginning "The file is separate on purpose"
  - RUN: grep -c "Never \`source-file\` it" README.md; grep -c 'load this file with TPM or run-shell' README.md   # 1 ; 1

Task 4: VALIDATE — Levels 1–4 below, then the Final Validation Checklist; report the two diagnostics verbatim in the result.
```

### Implementation Patterns & Key Details

```sh
# ---- bind_repeat.tmux (complete; chmod 755) ----
#!/bin/sh
# tmux-bind-repeat entry point: a /bin/sh program run by TPM or by run-shell '<plugin>/bind_repeat.tmux'.
# Never source-file it (tmux would parse it as configuration) and never run it outside a tmux server.
# Step 1 (P1.M3.T1.S1): resolve the plugin directory and the invoking server; fail closed without one.
set -u

TMUX_BIN=tmux   # looked up on PATH at call time, like the adapter the alias runs; every call goes through t()

fail() {
    # fail PROBLEM -> one "tmux-bind-repeat: PROBLEM" line on stderr, exit 1. Nothing has been bound or set.
    printf 'tmux-bind-repeat: %s\n' "$1" >&2
    exit 1
}

# The plugin directory is the physical directory of this executable: not $PWD, $HOME or a TPM default.
PLUGIN_DIR=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P) || \
    fail "cannot resolve the plugin directory from '$0' (keep bind_repeat.tmux next to scripts/)"
[ -f "$PLUGIN_DIR/scripts/bind-repeat.sh" ] || \
    fail "plugin directory '$PLUGIN_DIR' has no scripts/bind-repeat.sh; keep the checkout together and load it by its own path"

# tmux exports TMUX=SOCKET,PID,COUNT to run-shell jobs, which is where TPM and run-shell both run this file.
# Check ${TMUX-} first: under set -u, expanding an unset TMUX any other way aborts with "unbound variable".
case ${TMUX-} in
    '') fail "no tmux server context (TMUX is unset); load this file with TPM or run-shell" ;;
esac
SOCKET=${TMUX%%,*}
after1=${TMUX#*,}      # PID,COUNT  (equals TMUX when there is no comma)
pid=${after1%%,*}
after2=${after1#*,}    # COUNT      (equals after1 when there is only one comma)
count=${after2%%,*}
after3=${after2#*,}   # nothing    (equals after2 when there are exactly two commas)
if [ -z "$SOCKET" ] || [ "$after1" = "$TMUX" ] || [ -z "$pid" ] || [ "$after2" = "$after1" ] || \
    [ -z "$count" ] || [ "$after3" != "$after2" ]; then
    fail "no tmux server context (TMUX is malformed); load this file with TPM or run-shell"
fi

t() {
    # t COMMAND ARGS... -> every server call names the invoking socket explicitly; never a default server
    "$TMUX_BIN" -N -S "$SOCKET" "$@"
}

# P1.M3.T1.S2: version floor and capability gate go here (use t for every server call).
```

**Why this shape**: `${TMUX%%,*}` is the only socket source (TPM passes no arguments); the `#`/`%%` chain proves
"exactly two commas, three nonempty fields" because `case` patterns cannot; `t()` is the single place the socket is
named, so the shim test "every call begins `-N -S <socket>`" is the complete "never a default server" proof. The
directory proof (`-f scripts/bind-repeat.sh`) is what makes `PLUGIN_DIR` trustworthy for the alias T2.S2 will write.

```python
# ---- tests/test_registration.py (complete) ----
"""Registration tests for bind_repeat.tmux, the executable entry point (PRP P1.M3.T1.S1).

P1.M3.T1.S1 pins step 1 of the SPEC's registration order: the entry resolves its plugin
directory from its own path (physical, spaces safe, independent of $PWD and $HOME) and the
invoking server from the SOCKET,PID,COUNT triple tmux exports as $TMUX to run-shell jobs
(where both TPM and the README's run-shell recipe run it). Without a usable context it fails
closed with one "tmux-bind-repeat:" line on stderr and exit 1 BEFORE any tmux call, which a
recording PATH shim proves. Loaded for real on a private server (brharness) from a checkout
whose path contains spaces, through both README recipes, it is silent, binds nothing (BR1) and
every tmux call it makes — none yet; P1.M3.T1.S2 adds the gate — names the invoking socket.
source-file of the entry installs nothing: it is a program, not configuration.
"""

import glob
import os
import re
import shutil
import stat
import subprocess
import unittest

import brharness
from test_adapter import AdapterCase

ROOT = str(brharness.REPO_ROOT)
ENTRY = os.path.join(ROOT, brharness.ENTRY_POINT)
SH = "/bin/sh"
UNSET = "tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-shell\n"
MALFORMED = "tmux-bind-repeat: no tmux server context (TMUX is malformed); load this file with TPM or run-shell\n"
BASHISMS = re.compile(r"\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//")
# Runs the entry with $0 = ARGV0 and, at shell exit (even after the entry's own exit), dumps the resolved values
# and issues one real t call through the shim. Concatenation only: '%' formatting would collapse ${TMUX%%,*}.
DUMP = 'trap \'printf "%s\\n%s\\n" "${PLUGIN_DIR-}" "${SOCKET-}"; t display-message -p probe\' 0; . "$0"'
MALFORMED_TRIPLES = (",", ",1,0", "abc", "abc,1", "abc,1,", "a,,0", "a,b,c,d")


def read_log(path):
    """Shim log -> list of argv lists (NUL-separated fields, one call per line); [] when no call was made."""
    if not os.path.exists(path):
        return []
    with open(path, "rb") as handle:
        return [line.rstrip(b"\0").decode("utf-8", "surrogateescape").split("\0")
                for line in handle.read().split(b"\n") if line]


class EntryFileTests(unittest.TestCase):
    def test_bind_repeat_tmux_is_the_only_root_tmux_file_and_a_posix_sh_program(self):
        self.assertEqual([os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "*.tmux"))],
                         [brharness.ENTRY_POINT])   # TPM executes every root-level *.tmux: exactly one may exist
        with open(ENTRY, "rb") as handle:
            self.assertEqual(handle.readline(), b"#!/bin/sh\n")
        self.assertTrue(os.access(ENTRY, os.X_OK), oct(stat.S_IMODE(os.stat(ENTRY).st_mode)))
        self.assertEqual(subprocess.run([SH, "-n", ENTRY], capture_output=True).returncode, 0)
        with open(ENTRY, encoding="utf-8") as handle:
            code = "".join(line for line in handle if not line.lstrip().startswith("#"))
        self.assertIsNone(BASHISMS.search(code), BASHISMS.search(code))


class ContextTests(AdapterCase):
    """Direct execution with the recording tmux shim first on PATH: no server, no socket, nothing to reach."""

    def run_entry(self, tmux="<unset>", argv0=None):
        """The real file as a program (exec bit + shebang, as TPM and run-shell run it) in the whitelist env (== env -u TMUX)."""
        env = dict(self.env)
        if tmux != "<unset>":
            env["TMUX"] = tmux
        if argv0 is None:
            argv = [ENTRY]
        else:   # the script text as the command with $0 forced: a path whose directory cannot be entered
            with open(ENTRY, encoding="utf-8") as handle:
                argv = [SH, "-c", handle.read(), argv0]
        return subprocess.run(argv, env=env, cwd=self.ws.root, capture_output=True, timeout=10)

    def assert_fails_closed(self, proc, message):
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (1, b"", message.encode("utf-8")))
        self.assertEqual(self.tmux_argv(), [])   # the diagnostic came BEFORE any tmux call

    def test_direct_execution_without_tmux_fails_closed_before_any_tmux_call(self):
        self.assert_fails_closed(self.run_entry(), UNSET)
        self.assert_fails_closed(self.run_entry(tmux=""), UNSET)

    def test_malformed_tmux_triples_fail_closed(self):
        for tmux in MALFORMED_TRIPLES:
            with self.subTest(TMUX=tmux):
                if os.path.exists(self.log):
                    os.remove(self.log)
                self.assert_fails_closed(self.run_entry(tmux=tmux), MALFORMED)

    def test_a_valid_triple_is_accepted_silently_and_names_only_that_socket(self):
        for socket in ("abc", self.ws.path("s ocket.sock")):
            with self.subTest(socket=socket):
                if os.path.exists(self.log):
                    os.remove(self.log)
                proc = self.run_entry(tmux=socket + ",603788,0")
                self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))
                for argv in self.tmux_argv():   # none yet (P1.M3.T1.S2 adds the gate); any call must name the socket
                    self.assertEqual(argv[:3], ["-N", "-S", socket], argv)

    def test_unresolvable_plugin_directory_fails_closed(self):
        proc = self.run_entry(tmux="abc,1,0", argv0="/etc/passwd/bind_repeat.tmux")
        self.assertEqual((proc.returncode, proc.stdout), (1, b""))
        self.assertTrue(proc.stderr.endswith(  # the shell prints its own cd error line first
            b"tmux-bind-repeat: cannot resolve the plugin directory from '/etc/passwd/bind_repeat.tmux' "
            b"(keep bind_repeat.tmux next to scripts/)\n"), proc.stderr)
        self.assertEqual(self.tmux_argv(), [])

    def test_a_directory_without_the_adapter_fails_closed(self):
        lone = self.ws.path("lone plugin")
        os.mkdir(lone)
        shutil.copy(ENTRY, lone)   # copy keeps the mode: the exec bit is there, the plugin is not whole
        proc = subprocess.run([os.path.join(lone, brharness.ENTRY_POINT)], env=dict(self.env, TMUX="abc,1,0"),
                              cwd="/", capture_output=True, timeout=10)
        self.assert_fails_closed(proc, "tmux-bind-repeat: plugin directory '%s' has no scripts/bind-repeat.sh; "
                                       "keep the checkout together and load it by its own path\n" % os.path.realpath(lone))

    def dump(self, entry, tmux):
        proc = subprocess.run([SH, "-c", DUMP, entry], env=dict(self.env, TMUX=tmux), cwd="/",
                              capture_output=True, timeout=10)
        lines = proc.stdout.decode("utf-8", "surrogateescape").splitlines()   # PLUGIN_DIR, SOCKET: one line each
        self.assertEqual(len(lines), 2, proc.stderr)
        return lines

    def test_resolution_uses_the_executable_not_cwd_and_the_socket_before_the_first_comma(self):
        checkout = self.ws.checkout()                 # a path with spaces under a private root
        linked = self.ws.path("linked")               # a directory symlink: resolved to the physical target
        os.symlink(checkout, linked)
        for entry, directory in ((ENTRY, ROOT),
                                 (os.path.join(checkout, brharness.ENTRY_POINT), checkout),
                                 (os.path.join(linked, brharness.ENTRY_POINT), checkout)):
            with self.subTest(entry=entry):
                if os.path.exists(self.log):
                    os.remove(self.log)
                socket = self.ws.path("s ocket.sock")
                plugin_dir, resolved = self.dump(entry, socket + ",603788,0")   # cwd=/ : $PWD is irrelevant
                self.assertEqual((plugin_dir, resolved), (os.path.realpath(directory), socket))
                self.assertEqual(self.tmux_argv(), [["-N", "-S", socket, "display-message", "-p", "probe"]])


class RegistrationCase(unittest.TestCase):
    """A private pinned server whose run-shell jobs see a recording tmux shim first on PATH, plus a spaced-path
    checkout of the repository (the entry included, exec bit preserved). Reused by the P1.M4.T2 suites."""

    def setUp(self):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        self.ws = ws
        shim_dir = ws.path("shim")
        os.mkdir(shim_dir)
        self.log = ws.path("tmux.argv")
        with open(os.path.join(shim_dir, "tmux"), "w", encoding="utf-8") as shim:   # log path baked in: jobs carry no extra env
            shim.write('#!/bin/sh\n{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "' + self.log + '"\nexit 0\n')
        os.chmod(os.path.join(shim_dir, "tmux"), 0o755)
        env = ws.env
        env["PATH"] = shim_dir + os.pathsep + env["PATH"]
        self.srv = brharness.Server(ws.socket_path, env=env, root=ws.root)
        self.addCleanup(self.srv.stop)
        self.srv.start([], "sleep 60")
        self.checkout = ws.checkout()

    def calls(self):
        return read_log(self.log)

    def keys(self):
        return self.srv.snapshot("keys")

    def assert_only_invoking_socket(self):
        for argv in self.calls():   # the "never a default server" oracle: every call names the owned socket
            self.assertEqual(argv[:3], ["-N", "-S", self.ws.socket_path], argv)


class LoadTests(RegistrationCase):
    def test_tpm_recipe_from_the_spaced_checkout_binds_nothing_and_never_a_default_server(self):
        before = self.keys()
        result = self.srv.load_entrypoint("tpm", self.checkout)   # executed by the mimic, output discarded
        self.assertEqual((result["recipe"], result["stdout"]), ("tpm", ""))
        self.assertEqual(self.keys(), before)                     # BR1: registering the plugin binds nothing
        self.assert_only_invoking_socket()

    def test_explicit_recipe_is_silent_and_binds_nothing(self):
        before = self.keys()
        result = self.srv.load_entrypoint("explicit", self.checkout)   # synchronous; a nonzero exit raises
        self.assertEqual((result["stdout"], result["stderr"]), ("", ""))   # no output on successful load
        self.assertEqual(self.keys(), before)
        self.assert_only_invoking_socket()

    def test_source_file_of_the_entry_installs_nothing(self):
        before = self.keys()
        cp = self.srv.run("source-file", os.path.join(self.checkout, brharness.ENTRY_POINT), check=False)
        self.assertNotEqual(cp.returncode, 0)   # tmux parses it as configuration: unknown commands, nothing installed
        self.assertEqual(self.keys(), before)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
```

```markdown
---- README.md: insert this paragraph (Mode A) after the paragraph that starts "The file is separate on purpose." ----

**Loading.** `bind_repeat.tmux` is a `/bin/sh` program, not tmux configuration. TPM runs it, or load it yourself with `run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'`. It finds its own directory from its own path (the clone may live anywhere, spaces included) and talks only to the server that started it, through the socket tmux exports as `$TMUX` to `run-shell` jobs. Never `source-file` it: tmux would parse the shell script as commands, install nothing and report `unknown command` errors. Run without a server it refuses: `tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-shell`.
```

### Integration Points

```yaml
PRODUCT:
  - file: bind_repeat.tmux   # 0755; sole root-level *.tmux; ends with "# P1.M3.T1.S2: version floor and capability gate go here"
  - contract: "PLUGIN_DIR (physical dir), SOCKET (${TMUX%%,*}), t() { \"$TMUX_BIN\" -N -S \"$SOCKET\" \"$@\"; } — P1.M3.T1.S2/T2/T3 use only these"
  - contract: "fail() PROBLEM -> 'tmux-bind-repeat: PROBLEM' on stderr + exit 1; nothing bound or set on any failure"
TESTS (consumed by P1.M4.T2.S1/S3 when they extend this file):
  - importable: "UNSET, MALFORMED, read_log, RegistrationCase (setUp with shim + server + checkout; calls(), keys(), assert_only_invoking_socket())"
  - note: "Server-side assertions here are permanent invariants (keys unchanged, silence, socket prefix). S2 makes the prefix check non-vacuous; T2 adds an alias (not in `keys`), so keys() stays valid."
DOCS:
  - README.md: "one 'Loading' paragraph; P1.M5.T3.S1 folds it into the release install section"
NO CHANGE: scripts/bind-repeat.sh, tests/brharness.py, tests/test_adapter.py (only imported), PRD.md, SPEC.md
```

## Validation Loop

### Level 1: Syntax & Style (Immediate Feedback)

```bash
cd /home/dustin/.config/tmux/plugins/tmux-bind-repeat
sh -n bind_repeat.tmux && shellcheck bind_repeat.tmux && echo clean        # "clean" only; no findings, no directives
grep -cE '\blocal\b|\[\[[^:]|\beval\b|\bdeclare\b|\bread -a\b|\$\{[A-Za-z_]+//' bind_repeat.tmux   # 0
ls -l bind_repeat.tmux | cut -c1-10                                            # -rwxr-xr-x
ruff check tests/test_registration.py                                          # All checks passed!
git diff --stat README.md                                                      # 1 file changed, 2 insertions(+) (blank line + paragraph)
# Expected: zero errors. If any, READ the output and fix before proceeding.
```

### Level 2: Unit Tests (Component Validation)

```bash
python3 -B -m unittest discover -s tests -p 'test_registration.py' -v 2>&1 | grep -E 'test_|^Ran|^OK|^FAIL|^ERROR' | sed -E 's/ \(test_registration[^)]*\)//'
# Expected: 10 "test_… ok", "Ran 10 tests", "OK", no "skipped". Run it three times (no timing, so no flake).
python3 -B -m unittest discover -s tests -p 'test_*.py' 2>&1 | tail -3
# Expected: OK, zero skips — sibling files unchanged: adapter 9, client 19, control 3, dispatcher 10, fixtures 24,
# isolation 26, key 6, member 9, server 17, table 8, reload 8 (once S3 lands) + registration 10.
```

### Level 3: Integration Testing (System Validation)

```bash
# The private-server tests ARE the integration run (both README recipes from a spaced checkout). Manual echo of each:
env -u TMUX ./bind_repeat.tmux; echo "rc=$?"                       # the UNSET line, rc=1
env -u TMUX TMUX='a,b' ./bind_repeat.tmux; echo "rc=$?"            # the MALFORMED line, rc=1  (-u BEFORE the assignment)
env -u TMUX TMUX='/nonexistent/x.sock,1,0' ./bind_repeat.tmux; echo "rc=$?"   # rc=0, no output (valid triple; no call made yet)
# NEVER run it with your own environment's TMUX: it names the live server.
```

### Level 4: Creative & Domain-Specific Validation (each mutation on a SCRATCH COPY must fail the named tests)

```bash
S=$(mktemp -d) && git ls-files -z | xargs -0 -I{} cp --parents {} "$S"/ 2>/dev/null; cp bind_repeat.tmux tests/test_registration.py "$S"/ 2>/dev/null; cp bind_repeat.tmux "$S"/; cp tests/test_registration.py "$S"/tests/
# (a) exec bit removed:            chmod -x "$S"/bind_repeat.tmux            -> EntryFileTests + test_explicit_recipe… (126 → HarnessError)
# (b) `pwd -P` → `pwd`:            sed -i 's/pwd -P/pwd/' "$S"/bind_repeat.tmux  -> test_resolution_… (symlink subTest: logical path)
# (c) TMUX check removed:          sed -i "/^case \${TMUX-}/,+1d" "$S"/bind_repeat.tmux  -> test_direct_execution_without_tmux… (rc 0)
# (d) SOCKET=${TMUX}:              sed -i 's/SOCKET=${TMUX%%,\*}/SOCKET=${TMUX}/' "$S"/bind_repeat.tmux  -> test_resolution_… (socket keeps ",603788,0")
# (e) t() without -N -S:          sed -i 's/"\$TMUX_BIN" -N -S "\$SOCKET"/"\$TMUX_BIN"/' "$S"/bind_repeat.tmux  -> test_resolution_… (argv [-N,-S,…])
# (f) directory proof removed:    sed -i '/bind-repeat.sh" \]/,+1d' "$S"/bind_repeat.tmux  -> test_a_directory_without_the_adapter…
# (g) README paragraph reverted:  git checkout README.md                       -> Task 3 greps (0, 0)
# Expected: every mutation fails at least its named test; the unmodified tree passes all.
# Safety review: grep -nE '(^|[^-])\btmux\b' bind_repeat.tmux | grep -v '^[0-9]*:#'   # only the TMUX_BIN=tmux line and t()
```

## Final Validation Checklist

### Technical Validation

- [ ] `sh -n`, shellcheck clean, bashism grep 0, mode 0755, `#!/bin/sh` first line, only root-level `*.tmux`
- [ ] `python3 -B -m unittest discover -s tests -p 'test_registration.py' -v` → `Ran 10 tests … OK` ×3, zero skips
- [ ] Full suite `python3 -B -m unittest discover -s tests -p 'test_*.py'` → OK, zero skips; `ruff check tests/test_registration.py` clean
- [ ] `md5sum tests/brharness.py` still `acbb3dbe685c8906cfe919110b13e748`; `git diff --stat` lists only README.md among tracked files

### Feature Validation

- [ ] All "What" table rows hold (unset/empty, eight malformed triples, two valid triples, unresolvable `$0`, lone directory)
- [ ] Dump from repo / spaced checkout / directory symlink with `cwd=/`: values exact; `t` call reaches the shim as `-N -S <socket> display-message -p probe`
- [ ] TPM and explicit recipes: silent, `list-keys` unchanged, every logged call names the invoking socket; `source-file` rc≠0, nothing installed
- [ ] README states TPM/run-shell, never `source-file`, why, and the unset-context message

### Code Quality Validation

- [ ] No edit to brharness.py, the adapter or any sibling test; `AdapterCase` reused, `SHIM` not copied for direct tests
- [ ] No new environment knob, no `eval`, no `local`, no `[[`, no `set -e`; every later server call goes through `t` (S2 marker in place)

### Documentation & Deployment

- [ ] Report both diagnostic lines verbatim and the two permanent-invariant notes for P1.M3.T1.S2 and P1.M4.T2 in the result
- [ ] No PRD/SPEC change needed; the comma-in-socket-path limit is a README note for P1.M5.T3.S1 (report, do not edit SPEC)

---

## Anti-Patterns to Avoid

- ❌ Don't resolve the directory from `$PWD`, `$HOME`, `~/.tmux/plugins` or a TPM variable — only from `$0`
- ❌ Don't call `tmux` anywhere except inside `t()`; don't drop `-N` (never spawn a server) or `-S` (never the default socket)
- ❌ Don't retry against a default server or attach to one to "discover" context
- ❌ Don't print diagnostics to stdout or use `echo -e`/`local`/`[[`/`eval`; `printf` to stderr, exit 1
- ❌ Don't write tests that pass `os.environ` to the entry or spawn a server without the shim first on PATH
- ❌ Don't "make it source-able" or add a `TMUX_BIN` override to satisfy a test
- ❌ Don't edit brharness.py, the adapter or sibling tests to make this pass; don't create another root-level `*.tmux`
