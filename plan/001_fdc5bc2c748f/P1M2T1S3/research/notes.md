# P1.M2.T1.S3 research notes — TABLE/COMMAND validation; diagnostic format

Host: tmux 3.8a, Python 3.14, /bin/sh is bash (no /bin/dash installed — dash-cleanliness is by inspection, as in S2).
Everything below was executed; artefacts in this directory: `s3_block.sh` (the insertion), `probe_bind_repeat.sh`
(S2 end state + block = expected END STATE of scripts/bind-repeat.sh), `probe_test_table.py` (= tests/test_table.py,
8 tests green x3, ruff clean), `test_adapter.diff`, `test_key.diff` (the two sibling-test relaxations).

## 1. Verified facts

- SPEC.md line 50: TABLE = ASCII `[A-Za-z0-9_][A-Za-z0-9_-]*` (case-sensitive); reserve `root`, `prefix`,
  `copy-mode`, `copy-mode-vi`, `view-mode` + the effective default key table; "only user field interpolated into
  the generated dispatcher; validate it first under a deterministic locale". G16: the default table is read live
  with `show-options -gv key-table`.
- `tmux -L X -f /dev/null start-server \; show-options -gv key-table` prints `root\n` (trailing newline; `$(...)`
  strips it). `key-table` is a SESSION option: `-g` reads the global value; a per-session `set key-table foo`
  override is invisible to this read (reported as a limit).
- `prefix1` and `view-mode` do NOT exist as tables on a fresh 3.8a server (`list-keys -T …` -> "table … doesn't
  exist"): tables are created on first bind. Reserved names are therefore refused BY NAME, before any tmux call.
  `prefix1` is not in the SPEC/contract list -> reported for P1.M5.T4.S2 (possible spec addition), not added.
- **grep is line-oriented**: `printf '%s\n' "$(printf 'a\nb')" | LC_ALL=C grep -E -q '^[A-Za-z0-9_][A-Za-z0-9_-]*$'`
  -> exit 0 (FALSE ACCEPT: both lines match). Hence the `case $TABLE in *[![:print:]]*)` guard BEFORE grep: under
  LC_ALL=C, `[:print:]` is 0x20-0x7E, so newline, tab, control bytes and every byte >= 0x80 are refused by length
  (never echoed, one line). A trailing newline (`a\n`) is caught the same way (grep alone would count 1 line).
- `X=$(false) || die "… $?"` prints `exit 1` under /bin/sh (bash): `$?` inside the `||` operand is the failed
  command's status. Used for "(tmux exit N)".
- bind-key with COMMAND containing `;` inside ONE argv element: `list-keys` shows `resize-pane -Z \; display-message ok`
  -> COMMAND passes verbatim; no escaping in S3. A COMMAND that is a BARE `;` argv element IS a CLI separator
  (S2 probe) -> boundary note for P1.M2.T2, out of scope here.
- GNU grep 3.12 at /usr/bin/grep (on the harness PATH whitelist /usr/bin:/bin). `case` pattern classes and the
  `-q -E` regex are byte-based under LC_ALL=C (S2 exports it; validate_table re-exports so it is self-contained).

## 2. Integration hazard (the important finding)

validate_table's live read `tmux -N -S "$SOCKET" show-options -gv key-table` runs on the SUCCESS path (it is the
only way to know the effective default). S1's tests (`assert_rejected`, `test_valid_fields_exit_zero_silently`,
`test_command_text_is_never_executed`) and S2's `read_back` assert ZERO tmux calls -> they would fail once S3 lands.
Also S2's `test_literal_semicolon_is_escaped` uses `table="a;b"`, which S3 now rejects.
Fix (verified green x3): add `PROBE` + `AdapterCase.tmux_argv()` / `other_calls()` to tests/test_adapter.py and make
the three success/rejection assertions ignore exactly the probe (`-N -S <any socket> show-options -gv key-table`);
`tests/test_key.py`: `tmux_calls()==0` -> `other_calls()==[]` in read_back, `table="a;b"` -> `table="alpha"`.
`assert_rejected` keeps meaning "rejected input made no tmux call other than the probe"; S1's own rejections still
make zero calls (they precede the probe). brharness.py is untouched (md5 acbb3dbe685c8906cfe919110b13e748).

## 3. Messages (all one line, exit 1, empty stdout; verified byte-exact from / with a PATH shim)

| trigger | PROBLEM | REMEDY |
| --- | --- | --- |
| control/newline/non-ASCII byte | `invalid TABLE (length N) for KEY 'K': control characters, newlines and non-ASCII bytes are not a table name` | `write a table name of ASCII letters, digits, '_' and '-', e.g. bind-repeat K resize-repeat 'resize-pane -L 2'` |
| regex fails (printable) | `invalid TABLE 'T' for KEY 'K': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'` | same |
| root/prefix/copy-mode/copy-mode-vi/view-mode | `reserved TABLE 'T' for KEY 'K': built-in tmux key tables are not owned by bind-repeat` | `choose a table name of your own, e.g. bind-repeat K resize-repeat 'resize-pane -L 2'` |
| T == key-table value | `reserved TABLE 'T' for KEY 'K': it is this server's default key table (key-table)` | same |
| show-options fails | `cannot read the key-table option for KEY 'K' TABLE 'T' (tmux exit N)` | `check that 'tmux show-options -gv key-table' works on this server; see the README troubleshooting table` |

Order: S1 checks -> KEY rules (S2) -> TABLE guard -> TABLE regex -> built-in names -> live read (default table)
-> validate_command (restates S1's blank/extra rules; unreachable via parse_fields by construction, pinned by
precedence tests instead). DEFAULT_TABLE stays set as a global (P1.M2.T2.S2's nonmember reset targets it, G16).

## 4. Mutations (scratch copy; each fails exactly the named tests)

(a) guard removed -> control_and_non_ascii, diagnostic_shape, valid_tables (3); (b) fail-closed `|| die` removed ->
unreadable, valid_tables (2); (c) reserved list emptied -> builtin, valid_tables (2); (d) default-table rule removed
-> default_key_table, valid_tables (2); (e) `^` anchor dropped -> diagnostic_shape, invalid_by_name, valid_tables (3);
(f) probe on another socket -> default_key_table, unreadable, valid_tables (3). Restored -> OK.

## 5. Full suite

`python3 -B -m unittest discover -s tests -p 'test_*.py'` from a scratch copy: 124 tests, only
`test_repo_root_points_at_the_checkout` fails (it asserts the checkout root). Run from the repo root.
