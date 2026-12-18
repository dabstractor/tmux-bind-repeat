# Research notes — P1.M2.T1.S2 (KEY validation and tmux-boundary escaping)

Host: Arch, `tmux 3.8a`, `/bin/sh -> bash`, Python 3.14, shellcheck 0.12, locales `C`, `C.utf8`, `en_US.utf8`.
State when researched: P1.M2.T1.S1 is COMMITTED (`scripts/bind-repeat.sh` ends with the marker comment
`# P1.M2.T1.S2/S3: KEY/TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here.`
followed by `parse_fields "$@"` above it; `tests/test_adapter.py` has 9 tests, all green; full suite 110 OK).

## 1. Probe 1 — what tmux 3.8a does with each argv element at the `bind-key` boundary

Private server (`-f /dev/null`, `SHELL=/bin/sh`, private `HOME`, `TMUX` unset), then for each key:
`tmux -N -S sock bind-key -T probe -- KEY 'display-message x'` → rc, stderr, `list-keys -T probe`.

| argv KEY | rc | `list-keys -T probe` shows | Note |
| --- | --- | --- | --- |
| `Left` `M-Up` `C-x` `Up` `F1` `Space` `Enter` `Tab` `BSpace` `S-Left` `C-M-Left` | 0 | unchanged | named keys pass verbatim |
| `,` `.` `=` `[` `]` | 0 | unchanged | punctuation passes verbatim |
| `-` (with `--`) | 0 | `-` | **`--` is required**: `bind-key -T probe - Left …` → rc 1 `unknown command: Left` |
| `\;` (backslash+semicolon) | 0 | `\;` | the literal `;` key, bound correctly |
| `;` (bare) | 1 | table not created | **CLI separator**: `command bind-key: too few arguments (need at least 1)` (the rest of the line ran as a command) |
| `#` `'` `\` `{` `~` | 0 | `\#` `\'` `\\` `\{` `\~` | accepted; list-keys escapes them on output — no adapter escaping needed |
| `é` | 0 | `é` | UTF-8 single char is a valid tmux key (let tmux canonicalize) |
| `C-;` `M-;` | 1 | — | `unknown command: display-message x` — the embedded `;` confuses the CLI; `C-\;` / `M-\;` DO bind (`"C-;"`). Out of this item's scope (spec: lone `;` only) — candidate follow-up |
| `\;;` | 1 | — | `unknown command` (trailing bare `;` again) |
| `;foo` `a;b` `; x` `a b` `a\nb` | 1 | — | `unknown key: …` (the embedded `;` cases give `unknown command`) — tmux's own error at bind time |
| `-x` | 1 | — | `unknown key: -x` |
| `Any` | **0** | `Any` | tmux ACCEPTS `Any` (binds every key) — the adapter MUST reject it (BR3) |
| `None` | 1 | — | `unknown key: None` |
| `MouseDown1` `MouseDrag1` `MouseUp1` `WheelUp` `DoubleClick1` `TripleClick1` `BMouseDown1` | 1 | — | `unknown key` on 3.8a CLI |
| `MouseDragEnd1Pane` | **0** | bound | a REAL mouse pseudo-key that tmux accepts — caught by the `Mouse*` prefix |

Conclusions: (1) pass `--` then the key as ONE argv element (M2.T2's job); (2) a lone `;` must become `\;`;
(3) everything else passes unchanged — tmux canonicalizes or errors; (4) `Any` and `Mouse*`/`Wheel*` are the
dangerous accepts; `None`, `DoubleClick*`, `TripleClick*`, `*Mouse` are defensive rejects per SPEC line 48.

## 2. Probe 2 — bracket classes and lengths in `/bin/sh` (bash)

`case $k in *[[:space:][:cntrl:]]*)` works in `sh`; `\x01 \x7f \t \r` → cntrl; under both `LC_ALL=C` and
`LC_ALL=C.utf8` a UTF-8 NBSP (`\xc2\xa0`) is NOT space (bash does not widen it) → left to tmux.
`${#k}`: NBSP = **2** under `LC_ALL=C`, **1** under `C.utf8` → forcing `LC_ALL=C` makes the reported lengths
byte-based and deterministic (and the test for it fails the moment `LC_ALL=C` is removed — verified, mutation b).

## 3. Verified artefacts (all in this directory)

- `s2_block.sh` — the exact text that REPLACES the S1 marker comment at the end of `scripts/bind-repeat.sh`.
- `probe_bind_repeat.sh` — S1's committed script + `s2_block.sh`, byte-exact: `sh -n` ok, **shellcheck clean**
  (needs the `# shellcheck disable=SC2034` directive because `KEY_ARG` is consumed only by P1.M2.T2).
- `probe_test_key.py` → copied as `tests/test_key.py`: ruff clean, **6 tests OK ×3**, imports from `test_adapter`.
- Full suite with the new file: 116 tests; one run showed 1 non-reproducing failure (baseline 110 OK —
  timing-sensitive control tests); every `test_key` run was OK.
- Refined bashism grep → 0: `grep -cE '\blocal\b|\[\[[^:]|\beval\b|declare|read -a|\$\{[A-Za-z_]+//'`
  (S1's `\[\[` pattern false-positives on the POSIX class `[[:space:]]`).
- Mutations on a scratch copy each kill exactly the named test:
  (a) pseudo-key list → `NEVER*)` ⇒ `test_pseudo_keys_are_rejected_by_name`;
  (b) `LC_ALL=C; export LC_ALL` → `:` ⇒ `test_lengths_are_bytes_under_forced_c_locale`;
  (c) `KEY_ARG='\;'` → `KEY_ARG=';'` ⇒ `test_literal_semicolon_is_escaped`;
  (d) whitespace case → `NEVER*)` ⇒ `test_whitespace_and_control…`, `test_field_protocol_runs_first`, `test_lengths…`;
  (e) trimming KEY before the call ⇒ `test_keys_pass_through_unchanged` (+ others).
- Manual: `Any` → `unsupported KEY 'Any' for TABLE 'alpha': …` exit 1; `k<Left TAB>` → `invalid KEY (length 5) …`
  exit 1; `k;` → `KEY_ARG` = `[\;]`, exit 0; runs from `/` fine (no `$PWD`/`$HOME` use).

## 4. Gotchas encoded in the PRP

- S1's `parse_fields "$@"` runs to completion FIRST (incl. the EXTRA check), so `fields(key="Any", extra="oops")`
  reports the S1 "unexpected extra argument" — order pinned by a test.
- S1's diagnostics print KEY verbatim; a KEY containing a newline combined with an S1 failure (blank COMMAND,
  nonempty EXTRA) yields a two-line message. S2's own diagnostics are always single-line (length only). Reported
  as a limit for the docs item; not fixed here (S1 owns `parse_fields`).
- Remedy strings embed `$TABLE` — tests build the expectation with `key_remedy(table)`.
- `die` ends its line with `\n`, so the "never echoed" check must look at `stderr.split("\n")[0]`.
- Never use `${KEY//…}` (bashism) — the lone-`;` rule is a `case` branch.
