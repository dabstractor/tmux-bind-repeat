# P1.M4.T2.S2 research notes — BR8 invalid/adversarial input on the REAL product (tmux 3.8a)

Probes (run from the repo root, `PATH=/usr/bin:/bin LANG=C python3 -B <file>`): `probe_adversarial.py` / `.log`
(full matrix on one server, shared state) and `probe_isolated.py` / `.log` (ambiguous cases on distinct keys,
attribution of `$HOME`). Both use the frozen harness (private socket, PTY client at 200 cols, TPM mimic) and the
REAL alias: `tpm_load(file)` → the entry → `source-file` → tmux expands `bind-repeat` → the adapter.

## R-facts (measured 2025-12-18)

- **R1 diagnostic surface.** Every REFUSED declaration paints one message line on the attached client:
  `tmux-bind-repeat: failed to source <FILE>: tmux-bind-repeat: <PROBLEM>; expected …; <REMEDY>` (the entry's
  `gate_fail "failed to source $FILE: <first line>"`, the first line being the adapter's own stderr via
  `run-shell -E`). It names the FILE and the offending KEY/TABLE (BR8). `tpm_load(path)` returns `("","")` always.
  Read it with `message_line("tmux-bind-repeat:", path, "tmux-bind-repeat:", <fragment>)` on a client attached
  BEFORE the load (`fresh_client()` first — `display-message` does not repaint for later clients).
- **R2 locality.** After each refused [bad line + valid line] load: `snapshot("keys","options")`, `show-hooks -g`
  and `show-options -s` are byte-identical to the baseline taken after loading the valid line alone; tmux continues
  past the failed declaration and installs the valid one. Alias, record and readiness untouched (owned reload).
- **R3 exact PROBLEM fragments** (KEY/TABLE as in the declaration):
  empty KEY → `empty KEY; expected`; empty TABLE → `empty TABLE for KEY 'M-Left'`; root / prefix / copy-mode-vi →
  `reserved TABLE '<T>' for KEY 'M-Left': built-in tmux key tables are not owned by bind-repeat`;
  `Any` → `unsupported KEY 'Any' for TABLE 'beta': wildcard, mouse and wheel keys are not supported`;
  missing COMMAND and `''` → `empty COMMAND for KEY 'M-Left' TABLE 'alpha'`; `'   '` →
  `blank COMMAND (length 3) for KEY 'M-Left' TABLE 'alpha'`; nonempty 4th `extra` →
  `unexpected extra argument after COMMAND (length 5) for KEY 'M-Left' TABLE 'alpha'`;
  lone `';'` COMMAND → `unsupported COMMAND (length 1) for KEY 'C-b' TABLE 'alpha': a lone ';' is a tmux command separator`;
  TABLE `'x;touch /ws/sentinel'` → `invalid TABLE 'x;touch /ws/sentinel' for KEY 'M-Left': use ASCII letters, digits, '_'`;
  KEY `'$(touch /ws/sentinel)'` → `invalid KEY (length N) for TABLE 'alpha': whitespace and control characters are not a key`;
  KEY `'#{pid}'` (no whitespace) → reaches tmux: `cannot bind KEY '#{pid}' in TABLE 'alpha' (tmux exit 1): unknown key: #{pid}`;
  COMMAND `'$(touch /ws/sentinel)'` → tmux refuses it: `cannot bind KEY 'M-Left' in TABLE 'alpha' (tmux exit 1): unknown command: $(touch`.
  In every refused case nothing is bound for the key (no member, no dispatcher) and no sentinel exists.
- **R4 accepted, silent (`display-time` window shows nothing):** explicit empty 4th (`''`) AND empty 4th + 5th
  (`'' hidden`) install exactly the 3-field pair (SPEC step 4 limit: "invisible"); trailing separator
  `'display-message -p x;'` is accepted and stored WITHOUT the separator (`bind-key -r -T alpha C-a display-message -p x`);
  leading `-` key is accepted (`bind-key -r -T alpha -       display-message -p dash` in a table whose longest key
  is 7 chars); literal `;` key is accepted: `list-keys -T semi` → `bind-key -r -T semi \; display-message -p semi`,
  `list-keys -T prefix '\;'` → `bind-key  -T prefix \; switch-client -T semi \; send-keys -K \; refresh-client`.
- **R5 list-keys quirks.** Keys are padded to (longest key in the table + 1) — a single-key table prints
  `KEY COMMAND` with one space. `list-keys -1 -T semi ';'` (the SPEC's wording) prints NOTHING, exit 0: a bare `;`
  argv is a command separator; `list-keys -T prefix ';'` lists the WHOLE prefix table; `-1 -T semi '\;'` and
  `-T alpha -- -` also print nothing (exit 0). Never look up `-` or `;` by key — assert on the whole table text.
- **R6 explicit recipe.** `run-shell '<entry>'` from the CLI with a bad file: rc 1, stdout
  `''<checkout>/bind_repeat.tmux'' returned 1\n` (path shlex-quoted by the harness, tmux adds its own quotes),
  stderr `''`; the message line is painted again; readiness stays 1, alias intact (G1).
- **R7 foreign alias.** With `command-alias[9] "bind-repeat=run-shell \"touch <ws>/sentinel-foreign\""` seeded
  before the load: `tpm_load(valid file)` → the file is SKIPPED (trap never created), message
  `tmux-bind-repeat: command alias bind-repeat at command-alias[9] was not installed by this checkout (it does not
  match the ownership record); remove it or rename yours`, alias[9] raw value preserved, `@_bind_repeat_alias` /
  `@_bind_repeat_slot` / `@bind-repeat-ready` all unset, keys/aliases/hooks byte-identical; explicit recipe rc 1.
- **R8 observation (NOT this item's assertion; report in the result).** On 3.8a a COMMAND containing `"$HOME"`
  and `#{pane_id}` is stored as `display-message -p /tmp/<ws>/home` — `$HOME` expanded and `#{pane_id}` gone —
  through the alias AND through a plain `tmux bind-key` from the CLI (harness `Server.run`). This is tmux's own
  CLI/parser boundary, not the plugin's; SPEC "Preserve formats … Do not expand #{pane_id} in the loader" is only
  provable at the adapter boundary (P1.M2 shim tests). Do not assert format preservation here.
- Already covered elsewhere (do not duplicate): missing/unreadable file, recursion guard → `FileFailureTests`
  (P1.M3.T3.S3); `bind-repeat Any alpha` as a file-failure example → `test_a_bad_declaration_gets_no_binding…`;
  changed/ambiguous alias, two servers, concurrency → P1.M4.T2.S3; cold start snapshots → `ColdStartTests` (S1).
