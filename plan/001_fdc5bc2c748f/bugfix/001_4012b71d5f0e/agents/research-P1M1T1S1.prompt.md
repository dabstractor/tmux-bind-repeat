Create a PRP for Subtask P1.M1.T1.S1 of the PRD. Store it at plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/P1M1T1S1/PRP.md.

SCOPE: Write ONLY this item's PRP (P1.M1.T1.S1). You were asked for ONE PRP. Writing PRPs for other items in this session is allowed ONLY after you clear the MULTI-PRP BATCHING POLICY in the prompt (full task tree + full PRD + thorough per-item research for EVERY PRP you write). When in doubt, write one.
<item_title>Add '#(' to the refused plugin-path patterns with tests and README row</item_title>
<item_description>CONTRACT DEFINITION:
1. RESEARCH NOTE: Read plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/bug_analysis.md (BUG-001), system_context.md sections 2-3 and external_deps.md. The path gate in bind_repeat.tmux (~lines 140-153) refuses a helper path containing a single quote, CR/LF, the grep patterns '[$][A-Za-z_0-9{]' and '#{'. tmux format-expands the alias's run-shell argument when the alias is invoked, and '#(cmd)' is process substitution: a checkout under '/x#(cmd)y/' registers (rc 0, @bind-repeat-ready=1) and every declaration runs cmd, then fails to find the helper (PRD h3.0 - verified fact; do not re-verify on a live checkout). Tests pin that the checkouts 'tag #1;x' and 'back\slash' install byte for byte and run and that 'pay$.load' stays literal (tests/test_registration.py, WriteTests ~747-773): the fix must be specific to '#(' and '#{', never a blanket '#'.
2. INPUT: HELPER="$PLUGIN_DIR/scripts/bind-repeat.sh" and gate_fail PROBLEM in bind_repeat.tmux (~53-57, ~147-153). Tests: WriteTests.test_a_dollar_tmux_would_expand_is_refused_before_any_write_and_other_dollars_stay_literal (names tuple at ~755) with its helpers gate_calls, scan_calls, array_indices and the display-message mirror; a real-server ProductCase fixture (self.ws.checkout(name), self.srv.load_entrypoint(recipe, checkout), self.ready(), self.alias(), self.table(name), self.message_line(...)).
3. LOGIC: (a) Failing tests first: add 'pay#(x)' to the WriteTests names tuple and assert rc 1, the message naming the realpath, the call sequence == gate_calls + scan_calls + display-message mirror, and the alias listing unchanged. Add one real-server regression that creates a checkout under a directory whose name embeds '#(touch <private tmp>/MARKER)', loads it through both recipes ('explicit', 'tpm') and asserts: the refusal is on stderr (explicit recipe) and in the message line, @bind-repeat-ready is unset, no bind-repeat alias exists, no key table was created, and MARKER does not exist afterwards (the no-execution proof). (b) Implement in bind_repeat.tmux: extend the refused-pattern check (~151-153) so a HELPER containing '#(' is refused exactly like '#{' (a third grep -e '#(' or the bracket expression '#[({]'), before any write; update the comment above it (~140-146) to state the invocation-time '#()' hazard; extend the gate_fail text to "plugin path '$PLUGIN_DIR' contains '$NAME', '${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout". Keep LC_ALL=C. (c) Mock nothing beyond the harness: the scripted test already routes tmux through the shim; the real-server test uses the harness's disposable -f /dev/null -S <private> server.
4. OUTPUT: bind_repeat.tmux with the widened gate and the new message; nothing else in the load flow changes (same call sequence as the other path refusals). Suite green: python3 -B -m unittest discover -s tests -p 'test_*.py' (tmux 3.8a on PATH, shellcheck required); sh -n bind_repeat.tmux clean. P1.M1.T4.S1 and P1.M1.T4.S2 summarise this change.
5. DOCS: [Mode A] README.md troubleshooting row "`tmux-bind-repeat: plugin path '…' contains a single quote` (or a line break, or `$NAME`, `${NAME}` or `#{`)" (~line 150): add `#(` to the symptom/cause text; the fix column is unchanged. TroubleshootingTests (~1372-1382) must stay green. Do NOT edit SPEC.md or PRD.md (human-owned; the SPEC step 4 gap is recorded in architecture/spec_gaps.md item 2).</item_description>
<prd_selectors>["h2.0","h2.3","h2.3/h3.0","h2.5"]</prd_selectors>
<selected_prd_content>
heading:h2.0:
## Overview

Tested the two runtime scripts (bind\_repeat.tmux, scripts/bind-repeat.sh) against a disposable tmux 3.8a server with synthetic declarations: registration/readiness/slot claim, 15-declaration validation fixture (extra arg, bad/reserved/leading-dash tables, Any/empty keys, missing/blank/lone-';' commands, unknown tmux command, trailing separator) — every bad line was refused with nothing bound and the good ones installed; idempotent reload (one alias, same bindings); @bind-repeat-file relative/glob/missing refused with the alias left usable and readiness intact; foreign alias preserved and readiness cleared; diagnostics visible in the message line; TPM's loader on disk (scripts/source\_plugins.sh) globs \*.tmux and execs them directly, so bind\_repeat.tmux is found; no-server refusal; sh -n clean. Verified unbind claims (last-member table removal) and the ;/- key bindings. Three minor issues found: a '#(' in the plugin path is accepted and executed by tmux's format expansion at the first declaration; OpenBSD-style version strings pass the floor; the removal recipe omits the ';' escaping it needs. No critical or major defects.
heading:h2.3:
## Minor Issues (Nice to Fix)

Small improvements or polish items.

### Issue 1: Plugin-path gate misses tmux's #() format: a '#(' in the checkout path runs a shell command on every bind-repeat

**Severity**: Minor
**ID**: BUG-001
**Location**: bind\_repeat.tmux:151-153

**Description**:
bind\_repeat.tmux refuses a plugin directory containing '$NAME', '${NAME' or '#{' because tmux expands them in the command alias, but it does not refuse '#('. tmux format-expands the run-shell argument of the alias when the alias is invoked, and '#(cmd)' is the process-substitution format, so a checkout under a path like '/x#(touch /tmp/PWN)y/' is accepted (rc 0, alias written, @bind-repeat-ready=1) and then every bind-repeat declaration executes the embedded command and fails to find the helper (declaration refused, nothing bound). Violates the SPEC registration step 4/5 intent ('safely encode the absolute helper path through the alias parser', refuse what tmux would expand) and BR8/BR9 (no unexpected execution at load). Exotic trigger, but the same class the gate already guards; one more case pattern.

**Steps to Reproduce**:
Disposable server: tmux -f /dev/null -S /tmp/s new-session -d. mkdir -p '/tmp/px#(touch /tmp/PWN)y/scripts'; copy bind\_repeat.tmux and scripts/bind-repeat.sh into it; ln -s that dir /tmp/link. tmux -S /tmp/s run-shell /tmp/link/bind\_repeat.tmux -> rc 0 (gate passes; alias\[6] contains sh '/tmp/px#(touch /tmp/PWN)y/scripts/bind-repeat.sh'). Set @bind-repeat-file to a file with one bind-repeat line and load again -> /tmp/PWN exists, the declaration is refused, table never created.

### Issue 2: Version floor misreads OpenBSD-style 'tmux openbsd-7.N' as 7.N >= 3.8

**Severity**: Minor
**ID**: BUG-002
**Location**: bind\_repeat.tmux:70-82

**Description**:
check\_capabilities() derives (major, minor) from the first 'N.M' in 'tmux -V' output. OpenBSD's in-tree tmux prints 'tmux openbsd-7.6', which parses as major 7, minor 6 and therefore passes the '>= 3.8' floor; the server is then refused (or accepted) by the capability probes with a misleading message instead of the documented 'tmux <version> is not supported (need >= 3.8)'. PRD §6 asks for the floor to be set from evidence and README says 'tmux 3.8 and older are unsupported'; a different versioning scheme should be refused by the floor, not diagnosed as a missing option.

**Steps to Reproduce**:
Create a stub tmux on PATH: #!/bin/sh; case "$\*" in \*-V) echo 'tmux openbsd-7.6';; esac; exit 1. PATH=stub:$PATH TMUX=/tmp/s,1,0 sh bind\_repeat.tmux -> 'tmux-bind-repeat: tmux openbsd-7.6 has no 'command-alias' array option; tmux >= 3.8 is required' (the floor check passed; the same stub printing 'tmux 3.10' yields the same downstream message, as expected for a supported version).

### Issue 3: Removal recipe silently no-ops for the supported ';' key (needs ';' at the tmux CLI boundary)

**Severity**: Minor
**ID**: BUG-003
**Location**: README.md:187-193 (Removal and uninstall); scripts/bind-repeat.sh:72-74

**Description**:
README supports the quoted literal ';' as a KEY and the adapter correctly binds it as ';', but the 'Remove one key' section gives only 'unbind-key -q -T <TABLE> <KEY>'. Writing the key as ';' makes tmux treat the argument as a command separator; with -q the error is suppressed, exit status is 0, and the binding and its table remain. The user following the documented recipe for ';' believes the key is removed. SPEC 'Reload and removal' should state the escaping the plugin itself relies on (bind-repeat.sh:KEY\_ARG=';').

**Steps to Reproduce**:
bind-repeat ';' semi 'display-message semi'; tmux unbind-key -q -T semi ';' -> rc 0; tmux list-keys -T semi still shows 'bind-key -r -T semi ; display-message semi'. tmux unbind-key -q -T semi ';' removes it and the table.
heading:h2.3/heading:h3.0:
### Issue 1: Plugin-path gate misses tmux's #() format: a '#(' in the checkout path runs a shell command on every bind-repeat

**Severity**: Minor
**ID**: BUG-001
**Location**: bind\_repeat.tmux:151-153

**Description**:
bind\_repeat.tmux refuses a plugin directory containing '$NAME', '${NAME' or '#{' because tmux expands them in the command alias, but it does not refuse '#('. tmux format-expands the run-shell argument of the alias when the alias is invoked, and '#(cmd)' is the process-substitution format, so a checkout under a path like '/x#(touch /tmp/PWN)y/' is accepted (rc 0, alias written, @bind-repeat-ready=1) and then every bind-repeat declaration executes the embedded command and fails to find the helper (declaration refused, nothing bound). Violates the SPEC registration step 4/5 intent ('safely encode the absolute helper path through the alias parser', refuse what tmux would expand) and BR8/BR9 (no unexpected execution at load). Exotic trigger, but the same class the gate already guards; one more case pattern.

**Steps to Reproduce**:
Disposable server: tmux -f /dev/null -S /tmp/s new-session -d. mkdir -p '/tmp/px#(touch /tmp/PWN)y/scripts'; copy bind\_repeat.tmux and scripts/bind-repeat.sh into it; ln -s that dir /tmp/link. tmux -S /tmp/s run-shell /tmp/link/bind\_repeat.tmux -> rc 0 (gate passes; alias\[6] contains sh '/tmp/px#(touch /tmp/PWN)y/scripts/bind-repeat.sh'). Set @bind-repeat-file to a file with one bind-repeat line and load again -> /tmp/PWN exists, the declaration is refused, table never created.
heading:h2.5:
## Recommendations

* Add '#(' (and ideally any '#' followed by a format-opening character) to the refused-path patterns in bind\_repeat.tmux next to '#{' and extend the README troubleshooting row.
* Anchor the version regex to an optional 'tmux ' prefix and refuse unknown schemes (e.g. 'openbsd-') with the 'not supported (need >= 3.8)' message, or treat them as 'cannot determine the tmux version'.
* In the removal recipe, note that ';' must be written as ';' (or quoted ';') in unbind-key, matching the adapter's own KEY\_ARG escaping.
</selected_prd_content>
<prd_index>
h1.0 Bug Fix Requirements
 h2.0 Overview
 h2.1 Critical Issues (Must Fix)
 h2.2 Major Issues (Should Fix)
 h2.3 Minor Issues (Nice to Fix)
  h3.0 Issue 1: Plugin-path gate misses tmux's #() format: a '#(' in the checkout path runs a shell command on every bind-repeat
  h3.1 Issue 2: Version floor misreads OpenBSD-style 'tmux openbsd-7.N' as 7.N >= 3.8
  h3.2 Issue 3: Removal recipe silently no-ops for the supported ';' key (needs ';' at the tmux CLI boundary)
 h2.4 Testing Summary
 h2.5 Recommendations
---
para:15 list:2
</prd_index>
<issue_feedback>

</issue_feedback>
<plan_status>Task Status Summary
==================================================

P1: Bug-fix release: close the three Minor defects from the v1.0.0 bug hunt - Planned
  P1.M1: Fix BUG-001, BUG-002 and BUG-003 and sync the release docs - Planned
    P1.M1.T1: Refuse tmux's '#(' process substitution in the plugin path (BUG-001) - Researching
      P1.M1.T1.S1: Add '#(' to the refused plugin-path patterns with tests and README row - Researching (2 points)
    P1.M1.T2: Refuse unknown tmux version schemes at the floor (BUG-002) - Planned
      P1.M1.T2.S1: Anchor the version parse and refuse foreign schemes with tests and README text - Planned (2 points)
    P1.M1.T3: Document the '\;' escaping in the removal recipe (BUG-003) - Planned
      P1.M1.T3.S1: State the '\;' form for the ';' key in README removal and troubleshooting, with a test - Planned (1 points)
    P1.M1.T4: Sync changeset-level documentation - Planned
      P1.M1.T4.S1: Add the three fixes to CHANGELOG [Unreleased] as '### Fixed' - Planned (1 points)
      P1.M1.T4.S2: Sweep README against the shipped fixes and refresh the verified suite count - Planned (1 points)</plan_status>
