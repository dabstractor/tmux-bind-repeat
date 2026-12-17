Create a PRP for Subtask P1.M1.T1.S1 of the PRD. Store it at plan/001_fdc5bc2c748f/P1M1T1S1/PRP.md.

SCOPE: Write ONLY this item's PRP (P1.M1.T1.S1). You were asked for ONE PRP. Writing PRPs for other items in this session is allowed ONLY after you clear the MULTI-PRP BATCHING POLICY in the prompt (full task tree + full PRD + thorough per-item research for EVERY PRP you write). When in doubt, write one.
<item_title>Workspace and fail-closed transport</item_title>
<item_description>CONTRACT DEFINITION:
1. RESEARCH NOTE: plan/001_fdc5bc2c748f/architecture/system_context.md §5 ('tmux -N -S <missing>' fails with 'error connecting' and spawns nothing) and §6; plan/001_fdc5bc2c748f/architecture/harness_design.md §Safety invariant. SPEC checklist item 1 demands tests/test_isolation.py FIRST with a stubbed transport.
2. INPUT: None (greenfield). Python 3 stdlib only; checkout under test = repository root.
3. LOGIC: Write failing tests in tests/test_isolation.py, then tests/brharness.py. Workspace() makes a tempfile.mkdtemp dir with private HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_RUNTIME_DIR and an env whitelist (PATH=/usr/bin:/bin, LANG=C, TERM, SHELL=/bin/sh; TMUX/TMUX_PANE/TMUX_TMPDIR never present). Server(socket, tmux_bin).run(*args) raises HarnessError BEFORE any subprocess when the socket is not the owned path, is missing or is not a socket; otherwise runs [tmux, '-N', '-S', socket, *args] as an argv list (never a shell string) with the workspace env. Prove zero spawns on rejection by monkeypatching subprocess.run. Missing tmux binary -> RuntimeError at import (suite FAILS, never skips).
4. OUTPUT: Module tests/brharness.py exporting Workspace, Server.run, HarnessError for every later test subtask.
5. DOCS: none — no user-facing/config/API surface change (test infrastructure only).</item_description>
<prd_selectors>["h2.6","h2.0"]</prd_selectors>
<selected_prd_content>
heading:h2.6:
## 6. Delivery and definition of done

1. Prove the two-binding expansion and key redispatch against a real client. Set the version floor from evidence. If an advertised ordinary key is swallowed, fix the implementation or narrow the supported behavior before release; do not paper over it with root interceptors.
2. Package the alias, diagnostic path and optional file loading. Verify every BR row with two unrelated synthetic keymaps, including cold starts without TPM or a theme. Do not load or copy any real user's config. Only after these pass may a separate consumer checkout exercise its own profile as a normal end-to-end test.
3. Ship working README recipes, supported tmux/OS matrix, limitations, upgrade and unbind steps, changelog and project license. Remove design-stage banners only with runnable code and passing isolated tests. No dependency on the author's config repository at installation or runtime.
heading:h2.0:
## Product boundary — mandatory

Build and verify this plugin **before** integrating any real dotfiles. The plugin owns the alias, validation and native two-binding expansion. The consumer owns every key, group name, action, repeat interval, prefix route, conflict resolution and visual choice. Examples illustrate syntax only. No built-in groups, personal presets, special cases for the author's keys, paths, alias slots, editor, other plugins or preferred shell. Do not ship a copy of a consumer profile, even as a default-off preset or required test fixture.

A clean checkout must work offline against stock tmux with synthetic declarations written for these tests. A downstream configuration may later apply its preferences through the same public interface as any other user. If that needs a private option, a patch, or recognition of a particular keymap, the extraction has failed.
</selected_prd_content>
<prd_index>
h1.0 Product requirements · tmux-bind-repeat v1
 h2.0 Product boundary — mandatory
 h2.1 1. The problem
  h3.0 Users and success measures
 h2.2 2. First run, as it should appear in the release README
 h2.3 3. Required behavior
 h2.4 4. Deliberate boundaries
 h2.5 5. Optional feedback and troubleshooting
 h2.6 6. Delivery and definition of done
---
code:4 para:13 list:3 table:2
</prd_index>
<issue_feedback>

</issue_feedback>
<plan_status>Task Status Summary
==================================================

P1: tmux-bind-repeat v1 — standalone plugin, isolated proof, release docs - Planned
  P1.M1: Isolated harness and native mechanism proof - Planned
    P1.M1.T1: Isolated server harness (tests/brharness.py, tests/test_isolation.py) - Planned
      P1.M1.T1.S1: Workspace and fail-closed transport - Researching (2 points)
      P1.M1.T1.S2: Server lifecycle: pinned default-shell, identity, safe teardown - Planned (1 points)
      P1.M1.T1.S3: PTY client, raw pane recorder, bounded-wait observers - Planned (2 points)
      P1.M1.T1.S4: Fixture writers, keymap snapshots, product loaders - Planned (2 points)
    P1.M1.T2: Hand-written native control pair (tests/test_control.py, no product code) - Planned
      P1.M1.T2.S1: Control: entry once, member repeat, nonmember delivered once - Planned (2 points)
      P1.M1.T2.S2: Control: expiry, initial vs repeat intervals incl. zero, root shortcut - Planned (2 points)
  P1.M2: Config-time adapter (scripts/bind-repeat.sh) - Planned
    P1.M2.T1: Tagged-field protocol and input validation (scripts/bind-repeat.sh) - Planned
      P1.M2.T1.S1: Parse and validate the five tagged alias fields - Planned (1 points)
      P1.M2.T1.S2: KEY validation and tmux-boundary escaping - Planned (1 points)
      P1.M2.T1.S3: TABLE and COMMAND validation; diagnostic format - Planned (1 points)
    P1.M2.T2: Install the two native bindings - Planned
      P1.M2.T2.S1: Group binding: bind-key -r -T TABLE -- KEY COMMAND - Planned (1 points)
      P1.M2.T2.S2: Prefix dispatcher with escaped separators and partial-failure reporting - Planned (2 points)
      P1.M2.T2.S3: Reload, replacement and collision semantics - Planned (1 points)
  P1.M3: Entry point (bind_repeat.tmux): registration, ownership, file loading - Planned
    P1.M3.T1: Execution context and capability gate (bind_repeat.tmux) - Planned
      P1.M3.T1.S1: Resolve plugin directory and invoking socket; fail closed - Planned (1 points)
      P1.M3.T1.S2: Version floor and capability gate - Planned (1 points)
    P1.M3.T2: Alias ownership and slot management - Planned
      P1.M3.T2.S1: Scan and classify the command-alias array by exact name - Planned (2 points)
      P1.M3.T2.S2: Encode helper path; claim slot; write alias and ownership metadata - Planned (2 points)
      P1.M3.T2.S3: Readiness option and concurrent-initializer safety - Planned (1 points)
      P1.M3.T2.S4: Reload idempotence, foreign and changed alias handling - Planned (1 points)
    P1.M3.T3: Optional declarations file loading and readiness - Planned
      P1.M3.T3.S1: Read and validate @bind-repeat-file - Planned (1 points)
      P1.M3.T3.S2: Synchronous source-file with recursion guard and error propagation - Planned (2 points)
      P1.M3.T3.S3: File-failure semantics and TPM-visible diagnostics - Planned (1 points)
    P1.M3.T4: Executable packaging for TPM and run-shell loading - Planned
      P1.M3.T4.S1: POSIX entry script orchestration, output discipline, double-load guard - Planned (1 points)
  P1.M4: Behavioral verification of the real product - Planned
    P1.M4.T1: Input semantics through a real client (tests/test_input.py) - Planned
      P1.M4.T1.S1: Two groups, two clients: entry, direction change, nonmember, pane delivery - Planned (2 points)
      P1.M4.T1.S2: Native prefix, custom root-to-prefix dispatcher, prefix during repeat, copy mode - Planned (2 points)
      P1.M4.T1.S3: Table name verbatim without a theme (synthetic status line) - Planned (1 points)
    P1.M4.T2: Registration, reload, errors and isolation (tests/test_registration.py) - Planned
      P1.M4.T2.S1: Cold start via both recipes, nondefault path with spaces, keymap snapshot - Planned (2 points)
      P1.M4.T2.S2: Invalid and adversarial input including foreign alias and sentinel guard - Planned (2 points)
      P1.M4.T2.S3: Ownership/error paths, two servers, concurrency, hot-path trace - Planned (2 points)
    P1.M4.T3: Native control comparison for repeat timing (BR4) - Planned
      P1.M4.T3.S1: Generated pair vs hand-written pair across delays; timeout; no stale reset - Planned (2 points)
  P1.M5: Release: hygiene gate, version/OS matrix, documentation - Planned
    P1.M5.T1: Release hygiene gate - Planned
      P1.M5.T1.S1: Single-command suite, fail-not-skip, POSIX checks - Planned (1 points)
    P1.M5.T2: Supported-version and OS matrix - Planned
      P1.M5.T2.S1: Run the matrix on available tmux versions and capture evidence - Planned (1 points)
    P1.M5.T3: Release documentation (README, CHANGELOG, LICENSE) - Planned
      P1.M5.T3.S1: README release rewrite - Planned (2 points)
      P1.M5.T3.S2: CHANGELOG.md and LICENSE - Planned (1 points)
    P1.M5.T4: Sync changeset-level documentation - Planned
      P1.M5.T4.S1: README overview/features/options consistency sweep - Planned (1 points)
      P1.M5.T4.S2: Cross-link check and report human-owned spec drift - Planned (1 points)</plan_status>
