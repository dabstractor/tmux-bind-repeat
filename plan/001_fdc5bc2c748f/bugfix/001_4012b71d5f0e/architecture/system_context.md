# System context — tmux-bind-repeat bug-fix release (bugfix 001_4012b71d5f0e)

Scope: three Minor defects (BUG-001..003) reported by the v1.0.0 bug hunt (PRD h2.3). No Critical or Major
defects. Every PRD claim is a verified fact (project AGENTS.md): this research maps the code, tests and docs each
defect touches so the PRP agents can write precise plans; it does not re-run the bug hunt.

## 1. Repository map (cwd /home/dustin/.config/tmux/plugins/tmux-bind-repeat)

| File | Role | Anchors that matter here |
| --- | --- | --- |
| `bind_repeat.tmux` (330 lines) | Entry point run by TPM or `run-shell '<plugin>/bind_repeat.tmux'`; registers the `bind-repeat` command alias on the invoking server | `gate_fail()` (~53-57: stderr + message-line mirror, exit 1, nothing written); `check_capabilities()` 70-82 (version floor + capability probes); path gate ~140-153 (`HELPER`, `'`, CR/LF, `grep -q -e '[$][A-Za-z_0-9{]' -e '#{'`); `ALIAS_VALUE`; `scan_alias`, `write_alias`, `confirm_alias`, `load_file` |
| `scripts/bind-repeat.sh` (140 lines) | Config-time adapter the alias runs: `sh HELPER s… k… t… c… x…` → validates KEY TABLE COMMAND, binds the repeatable member and the prefix dispatcher | `validate_key()` with `';') KEY_ARG='\;'` (PRD anchor: 72-74); `bind_member`, `bind_dispatcher` (failure remedy text `undo it with: tmux unbind-key -q -T '$TABLE' '$KEY'`) |
| `README.md` (231 lines) | User documentation; rows and recipes are test-pinned (§3) | Supported tmux / OS 70-82 (line 77: `OK — 263 tests, 0 skipped`); Troubleshooting table 136-155; Limitations 157-171; Reload and upgrade 173-177; Removal and uninstall 179-207; Development 209-217 (suite command) |
| `SPEC.md`, `PRD.md` | Requirement sources — human-owned, never edited by this changeset | SPEC "Registration and parse order" steps 2-5 (54-67), "Reload and removal" (96-107), "Diagnostics and operational limits" (109-113), "Test and release plan" (115+) |
| `CHANGELOG.md` | Keep a Changelog 1.1.0; `## [Unreleased]` (line 8) is empty; `[1.0.0] - 2026-12-18` follows with Added/Changed/Known limitations | new `### Fixed` entries go under `[Unreleased]` |
| `tests/` | 19 files, 263 tests on tmux 3.8a | `brharness.py` (`Workspace.checkout`, `Server.load_entrypoint`, `Server.run`, isolated `-f /dev/null -S <private>` servers); `test_registration.py` 2088 lines — `GateCase`/`GATE_SHIM` 188-243, `GateTests` 398-462, `GateLoadTests` 463-512, `ScanCase`/`WriteTests` 670-826, `ProductCase` 1193-1297, `TroubleshootingTests` 1368-1382, `InvalidInputTests` 1616+, `IsolationTraceTests` 1883+; `test_key.py:44`, `test_member.py:166`, `test_dispatcher.py:45-47` |

## 2. Load flow of `bind_repeat.tmux` — where each fix lands

1. Resolve `PLUGIN_DIR` (physical dir of `$0`); require `TMUX=SOCKET,PID,COUNT`; every server call goes through `t()` = `tmux -N -S "$SOCKET"`.
2. Recursion guard (`@_bind_repeat_sourcing`) — first server call.
3. `check_capabilities` — **BUG-002 lands here.** `gate_version=$(t -V)`; `gate_reported=${gate_version#tmux }`;
   `gate_major`/`gate_minor` = the first `N.M` anywhere (`sed -E 's/^[^0-9]*([0-9]+)\..*$/\1/'`, same for minor);
   no `N.M` → `cannot determine the tmux version (tmux -V printed '…')`; below the floor (integer tuple vs
   `MIN_SUPPORTED='3.8'`) → `tmux <reported> is not supported (need >= 3.8)`; then the probes (`command-alias` array,
   `#{q:}`, `run-shell` arguments, `run-shell -E`). Every refusal is `gate_fail`: `display-message -l`, stderr, exit 1.
4. `scan_alias` (read-only) → `ALIAS_STATE` none | owned | foreign | changed | ambiguous.
5. Path gate — **BUG-001 lands here.** Refuses `'`, CR/LF, `[$][A-Za-z_0-9{]`, `#{`; then
   `ALIAS_VALUE="bind-repeat=run-shell -E \"sh '$HELPER' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""`.
6. `write_alias` (alias + record + readiness as ONE command list) → `confirm_alias` read-back → `load_file` sources
   `@bind-repeat-file`; each `bind-repeat KEY TABLE 'COMMAND'` line runs the alias → `scripts/bind-repeat.sh` →
   `bind_member` (`TABLE[KEY] → COMMAND`, `-r`) + `bind_dispatcher` (`prefix[KEY] → switch-client -T TABLE \; send-keys -K \; refresh-client`).

## 3. Test harness patterns to reuse (TDD is implied for every subtask)

- Command (README Development): `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` against tmux 3.8a on
  `PATH`; Python 3 and `shellcheck` are required — missing tooling fails the gate, never skips. Every test spawns its
  own disposable server (SPEC safety invariant). No network.
- Scripted gate (`GateCase`, 188-243): writes `GATE_SHIM` into the workspace shim dir; `self.answer(cmd, out=, rc=)`
  scripts per-subcommand answers (`answers/<cmd>.out|.rc`; `answer_option(name)` for `-sv/-gv` reads);
  `self.run_entry(tmux="abc,1,0")` executes the real file; `self.tmux_argv()` / `assert_calls(expected)` compare the
  exact `-N -S socket …` call sequences; helpers `gate_calls(socket)`, `GUARD_READ`, `scan_calls`, `write_calls`,
  `self.mirror(text)`; message constants `VERSION` / `UNDETERMINED` at lines 51-52; `assert_fails_closed`.
- Real server + scripted `-V` (`GateLoadTests.test_an_older_tmux_answer_refuses_on_a_real_server_and_binds_nothing`,
  ~491-510): `self.install_shim("3.4")` then `self.srv.load_entrypoint(recipe, self.checkout)` for
  `("explicit", "tpm")`; asserts only `GUARD_READ`, `-V`, `display-message -l <message>` reached tmux and
  `self.keys()` is unchanged. `assert_gate_only(calls)` asserts the five read-only gate calls.
- Real server, odd checkout names (`WriteTests`, 747-773): `self.ws.checkout(name)`, `self.load(path)`,
  `self.run_alias()`, `self.raw_values()`, `self.listing()`, `array_indices(...)`; the refusal test runs the entry
  with the shim on `PATH` via `SCAN_DUMP` and compares `gate_calls + scan_calls + mirror(stderr)`.
  `ProductCase` (1193+) helpers: `self.srv.load_entrypoint(recipe, checkout)`, `self.ready()`, `self.alias()`,
  `self.slot()`, `self.table(name)`, `self.members(name)`, `self.message_line(*patterns)`, `self.assert_silent()`,
  `self.fixture(text)` / `tpm_load()` / `explicit_load()`.
- README is test-pinned: `TroubleshootingTests.test_the_troubleshooting_table_has_the_startup_stale_group_and_file_failure_rows`
  (1372-1382) asserts substrings of every `|` row of the README — among them
  `` `tmux unbind-key -q -T <TABLE> <KEY>` and `tmux unbind-key -q -T prefix <KEY> `` (line 1381) and
  `| Group remains after editing |`; `test_the_removal_snippet_unbinds_exactly_the_two_bindings_and_is_idempotent`
  (2008) and `test_the_uninstall_recipe_…` (2053) execute the recipes on a live server through
  `unbind_group(srv, table, key)` (~1850: `server.run("unbind-key", "-q", "-T", table, key)` — the key is ONE argv element).
- Pinned behaviours the fixes must NOT break:
  - checkouts `tag #1;x` and `back\slash` install byte for byte and run; `pay$.load` stays literal (747-773);
  - version forms `3.8`, `3.8a`, `3.9`, `3.10`, `4.0`, `next-3.9` pass the floor as integer tuples (415-427); `3.4`,
    `3.7c` are refused; `tmux garbage`, empty output, rc 127 → "cannot determine" (428-441);
  - a `;` KEY binds as `\;` in both tables: `bind-repeat ';' semi 'display-message -p semi'` (1723-1745),
    `tests/test_key.py:44 test_literal_semicolon_is_escaped`, `tests/test_member.py:166-169`.

## 4. Sequencing

P1.M1.T1 → P1.M1.T2 → P1.M1.T3 → P1.M1.T4. T1 and T2 both edit `bind_repeat.tmux` (different blocks),
`tests/test_registration.py` (WriteTests vs GateTests/GateLoadTests) and different rows of the README troubleshooting
table; running them in sequence avoids merge conflicts. T4 depends on all three and runs last.
