# PROJECT INITIATION

**INPUT DOCUMENTATION (PRD):**
# Bug Fix Requirements

## Overview
Tested the two runtime scripts (bind_repeat.tmux, scripts/bind-repeat.sh) against a disposable tmux 3.8a server with synthetic declarations: registration/readiness/slot claim, 15-declaration validation fixture (extra arg, bad/reserved/leading-dash tables, Any/empty keys, missing/blank/lone-';' commands, unknown tmux command, trailing separator) — every bad line was refused with nothing bound and the good ones installed; idempotent reload (one alias, same bindings); @bind-repeat-file relative/glob/missing refused with the alias left usable and readiness intact; foreign alias preserved and readiness cleared; diagnostics visible in the message line; TPM's loader on disk (scripts/source_plugins.sh) globs *.tmux and execs them directly, so bind_repeat.tmux is found; no-server refusal; sh -n clean. Verified unbind claims (last-member table removal) and the ;/- key bindings. Three minor issues found: a '#(' in the plugin path is accepted and executed by tmux's format expansion at the first declaration; OpenBSD-style version strings pass the floor; the removal recipe omits the ';' escaping it needs. No critical or major defects.


## Critical Issues (Must Fix)
Issues that prevent core functionality from working.

None.


## Major Issues (Should Fix)
Issues that significantly impact user experience or functionality.

None.


## Minor Issues (Nice to Fix)
Small improvements or polish items.

### Issue 1: Plugin-path gate misses tmux's #() format: a '#(' in the checkout path runs a shell command on every bind-repeat
**Severity**: Minor
**ID**: BUG-001
**Location**: bind_repeat.tmux:151-153

**Description**:
bind_repeat.tmux refuses a plugin directory containing '$NAME', '${NAME' or '#{' because tmux expands them in the command alias, but it does not refuse '#('. tmux format-expands the run-shell argument of the alias when the alias is invoked, and '#(cmd)' is the process-substitution format, so a checkout under a path like '/x#(touch /tmp/PWN)y/' is accepted (rc 0, alias written, @bind-repeat-ready=1) and then every bind-repeat declaration executes the embedded command and fails to find the helper (declaration refused, nothing bound). Violates the SPEC registration step 4/5 intent ('safely encode the absolute helper path through the alias parser', refuse what tmux would expand) and BR8/BR9 (no unexpected execution at load). Exotic trigger, but the same class the gate already guards; one more case pattern.

**Steps to Reproduce**:
Disposable server: tmux -f /dev/null -S /tmp/s new-session -d. mkdir -p '/tmp/px#(touch /tmp/PWN)y/scripts'; copy bind_repeat.tmux and scripts/bind-repeat.sh into it; ln -s that dir /tmp/link. tmux -S /tmp/s run-shell /tmp/link/bind_repeat.tmux -> rc 0 (gate passes; alias[6] contains sh '/tmp/px#(touch /tmp/PWN)y/scripts/bind-repeat.sh'). Set @bind-repeat-file to a file with one bind-repeat line and load again -> /tmp/PWN exists, the declaration is refused, table never created.

### Issue 2: Version floor misreads OpenBSD-style 'tmux openbsd-7.N' as 7.N >= 3.8
**Severity**: Minor
**ID**: BUG-002
**Location**: bind_repeat.tmux:70-82

**Description**:
check_capabilities() derives (major, minor) from the first 'N.M' in 'tmux -V' output. OpenBSD's in-tree tmux prints 'tmux openbsd-7.6', which parses as major 7, minor 6 and therefore passes the '>= 3.8' floor; the server is then refused (or accepted) by the capability probes with a misleading message instead of the documented 'tmux <version> is not supported (need >= 3.8)'. PRD §6 asks for the floor to be set from evidence and README says 'tmux 3.8 and older are unsupported'; a different versioning scheme should be refused by the floor, not diagnosed as a missing option.

**Steps to Reproduce**:
Create a stub tmux on PATH: #!/bin/sh; case "$*" in *-V) echo 'tmux openbsd-7.6';; esac; exit 1. PATH=stub:$PATH TMUX=/tmp/s,1,0 sh bind_repeat.tmux -> 'tmux-bind-repeat: tmux openbsd-7.6 has no 'command-alias' array option; tmux >= 3.8 is required' (the floor check passed; the same stub printing 'tmux 3.10' yields the same downstream message, as expected for a supported version).

### Issue 3: Removal recipe silently no-ops for the supported ';' key (needs '\;' at the tmux CLI boundary)
**Severity**: Minor
**ID**: BUG-003
**Location**: README.md:187-193 (Removal and uninstall); scripts/bind-repeat.sh:72-74

**Description**:
README supports the quoted literal ';' as a KEY and the adapter correctly binds it as '\;', but the 'Remove one key' section gives only 'unbind-key -q -T <TABLE> <KEY>'. Writing the key as ';' makes tmux treat the argument as a command separator; with -q the error is suppressed, exit status is 0, and the binding and its table remain. The user following the documented recipe for ';' believes the key is removed. SPEC 'Reload and removal' should state the escaping the plugin itself relies on (bind-repeat.sh:KEY_ARG='\;').

**Steps to Reproduce**:
bind-repeat ';' semi 'display-message semi'; tmux unbind-key -q -T semi ';' -> rc 0; tmux list-keys -T semi still shows 'bind-key -r -T semi \; display-message semi'. tmux unbind-key -q -T semi '\;' removes it and the table.

## Testing Summary
- Total bugs found: 3
- Critical: 0
- Major: 0
- Minor: 3

## Recommendations
- Add '#(' (and ideally any '#' followed by a format-opening character) to the refused-path patterns in bind_repeat.tmux next to '#{' and extend the README troubleshooting row.
- Anchor the version regex to an optional 'tmux ' prefix and refuse unknown schemes (e.g. 'openbsd-') with the 'not supported (need >= 3.8)' message, or treat them as 'cannot determine the tmux version'.
- In the removal recipe, note that ';' must be written as '\;' (or quoted '\;') in unbind-key, matching the adapter's own KEY_ARG escaping.


**PRD STRUCTURE INDEX:**
Use these selectors in `prd_selectors` to reference specific sections for each subtask.
Downstream PRP agents will only receive the selected sections, not the full PRD.

```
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
```

**INSTRUCTIONS:**
1.  **Analyze** the PRD above.
2.  **Spawn** subagents immediately to research the current codebase state and external documentation. validate that the PRD is feasible and identify architectural patterns to follow.
3.  **Store** your high-level research findings in the `plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/architecture/` directory. This is critical: the downstream PRP agents will rely on this documentation to generate implementation plans.
4.  **Decompose** the project into the JSON Backlog format defined in the System Prompt. Ensure your breakdown is grounded in the reality of the research you just performed.
5.  **Populate `prd_selectors`** for each subtask using selectors from the PRD STRUCTURE INDEX. Reference ALL relevant sections.
6.  **CRITICAL: Write the JSON to `./plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/tasks.json` (current working directory) using your file writing tools.** Do NOT output the JSON to the conversation. Do NOT search for or modify any existing tasks.json files in other directories. Create a NEW file at `./plan/001_fdc5bc2c748f/bugfix/001_4012b71d5f0e/tasks.json`. The file MUST exist when you are done.
