# P1.M1.T3.S1 research notes — BUG-003: '\;' in the removal recipe

Verified in the working tree on 2026-12-18 (tmux 3.8a; T1's PathSubstitutionTests already landed, T2 in flight).

## Facts read from the code

- `scripts/bind-repeat.sh` 59-74 `validate_key`: `case $KEY in ';') KEY_ARG='\;' ;;` with the comment
  "a bare ';' argv element is a command separator at the tmux CLI boundary". The adapter never passes a bare `;`.
- `README.md` 104 "Declaration rules": KEY "such as `Left`, `M-Up`, `C-x`, `,` or a quoted `;`".
- `README.md` 179-193 "## Removal and uninstall" / "**Remove one key.**": code block with
  `unbind-key -q -T resize-repeat Left` / `unbind-key -q -T prefix Left`, then three bullets
  (`-q … rc 0`, "Unbinding the last member of a table removes the table itself.", alias/record stay).
  No word on `;`.
- `README.md` ~145 troubleshooting row `| Group remains after editing | … | … Unbind both —
  `tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>` — then restore your previous
  prefix binding, if any (see [Removal and uninstall](#removal-and-uninstall)). |`
- `tests/test_registration.py` 1414-1430 `TroubleshootingTests.test_the_troubleshooting_table_has_…`:
  line 1428 pins `` "`tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY>`" ``
  inside the joined `|` rows, plus `| Group remains after editing |` and `never clear a shared table`.
  T2 adds a NEW method to this class (version row) — do not touch the existing method.
- `tests/test_registration.py` 1770-1790 `InvalidInputTests.test_trailing_separator_dash_and_semicolon_keys_bind_the_documented_way`
  (test 4): `self.fixture("bind-repeat ';' semi 'display-message -p semi'\n")`, `self.tpm_load(path) == ("", "")`,
  `self.table("semi") == "bind-key -r -T semi \\; display-message -p semi\n"`, `self.members("semi") == ["\\;"]`,
  `self.srv.run("list-keys", "-T", "prefix", "\\;", check=False).stdout ==
   "bind-key  -T prefix \\; switch-client -T semi \\; send-keys -K \\; refresh-client\n"`.
- `tests/test_registration.py` 1896-1899 module helper `unbind_group(server, key, table)` → `[rc of run("unbind-key","-q","-T",table,key,check=False),
  rc of run("unbind-key","-q","-T","prefix",key,check=False)]`; the key is ONE argv element (brharness `run(*args)`).
- `tests/test_registration.py` 2055-2097 `IsolationTraceTests.test_the_removal_snippet_unbinds_exactly…`: a GONE table is
  `self.srv.run("list-keys", "-T", "alpha", check=False)` → `(1, "", "table alpha doesn't exist\n")`; a gone key →
  `(1, "", "unknown key: a\n")`; without `-q` on a gone table → rc 1. `self.srv.snapshot("keys")` is the whole-keymap oracle.
- `ProductCase` (1193+): `fixture(text, name=)`, `tpm_load(file=None)`, `table(name)`, `members(name)`, `fresh_client()`,
  `self.srv.run(*args, check=True)` → CompletedProcess with TEXT stdout/stderr (newlines kept).
- Architecture: `bug_analysis.md` §BUG-003 (49-63), `external_deps.md` 16-18 ("`;` at the tmux CLI boundary"),
  `spec_gaps.md` item 1 (SPEC 96-107, human-owned) and item 5 (bind_dispatcher remedy, out of scope).

## Verified-fact contract (PRD h3.2, not re-verified)

`tmux unbind-key -q -T semi ';'` (shell strips quotes) → rc 0, silent, binding AND table remain.
`tmux unbind-key -q -T semi '\;'` → binding gone, table gone. Same two steps for `prefix`.

## Python quoting gotcha (the one real trap for the implementer)

`'\;'` in Python source is an invalid escape sequence (SyntaxWarning on 3.12+, ruff W605). Every literal must be
written `"\\;"` (or `r"\;"`), exactly like the existing tests do (lines 1787-1790). In the README the text is the
three characters `'\;'` — the assertion string is `"`tmux unbind-key -q -T <TABLE> '\\;'`"`.

## Line-number drift (parallel items)

T1 landed: `PathSubstitutionTests` before `TroubleshootingTests` (now 1368 / 1414). T2 will add ~45 lines above
`InvalidInputTests` (GateTests, GateLoadTests, a new TroubleshootingTests method) → test 4 of InvalidInputTests moves
from 1770 to ~1815. T2 edits README lines 80 and 148 (version row); T1 edits README line 149 (path row). This item's
README lines: the "Group remains after editing" row (~145) and the bullets under Remove one key (~191-193). Use
exact-text edits; never rewrite a file.
