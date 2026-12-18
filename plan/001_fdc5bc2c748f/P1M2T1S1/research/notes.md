# Research notes — P1.M2.T1.S1 (parse and validate the five tagged alias fields)

Host facts (unchanged from architecture/system_context.md): `/bin/sh -> bash` (POSIX mode when invoked as `sh`),
`shellcheck 0.12.0` present, no `dash`/`busybox`/`shfmt`, Python 3.14, unittest + stdlib only, `ruff 0.14.13`
with default rules (E, F — it flags E702 `;` statements and F841 unused variables), no `tests/__init__.py`.

## 1. Protocol (what the adapter receives) — SPEC.md step 4, system_context.md §4

Alias: `bind-repeat=run-shell -E "sh HELPER_PATH s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"`.
`#{q:N}` shell-quotes each alias argument, so the helper gets five **separate argv elements**:
`s<socket>`, `k<key>`, `t<table>`, `c<command>`, `x<extra>`.

- `bind-repeat a alpha 'set-option -ag @trace A'` → `s/tmp/x.sock`, `ka`, `talpha`, `cset-option -ag @trace A`, `x`.
- Missing 4th argument and explicit `''` 4th argument are **indistinguishable** → `x` alone (the sentinel). Only a
  nonempty extra is detectable (`xextra`). Missing COMMAND arrives as `c` (empty) and must be rejected (BR8).
- SPEC step 4 wording: "Require exactly five adapter arguments, validate each tag, strip one character and reject a
  nonempty extra field … Pass each field as its own argument … Never use shell `eval`".
- Scope boundary inside P1.M2.T1: S1 = argc, tag prefixes, one-char strip, empty s/k/t, empty/blank-only c,
  nonempty EXTRA, the `die()` shape. S2 = KEY content rules + tmux-boundary escaping; S3 = TABLE/COMMAND content
  rules + diagnostic refinements; P1.M2.T2 = the two `bind-key` calls. S1's script makes **no** tmux call.

## 2. Probes run (artifacts in this directory, rerunnable)

`probe_bind_repeat.sh` — reference implementation of the whole item (the PRP ships it verbatim as the sketch).
`probe_test_adapter.py` — the test skeleton (PATH-shim tmux logging argv to a file, `/bin/sh` invocation,
variable dump by sourcing). Run: `PYTHONPATH=tests python3 -B plan/001_fdc5bc2c748f/P1M2T1S1/research/probe_test_adapter.py`
→ `Ran 7 tests … OK`; `shellcheck probe_bind_repeat.sh` → clean.

Verified behaviours (tmux 3.8a host, `/bin/sh` = bash 5.x):

| Check | Result |
| --- | --- |
| `set -u`; `f "$@""` with zero args | `$#` = 0, no "unbound variable" error |
| `${2#"${2#?}"}` = first char of a field | `""` for an empty field → message `field 5 has tag '' (expected 'x')` |
| `case $v in *[![:space:]]*)` | `""`, `" "`, `"\t\n"` → blank; `"a"` → nonblank (POSIX class works in `case`) |
| argc message | `tmux-bind-repeat: expected 5 tagged fields, got 7; expected bind-repeat KEY TABLE ...COMMAND...; <alias remedy>` |
| empty COMMAND | `… empty COMMAND for KEY 'Left' TABLE 'resize-repeat'; … bind-repeat needs one tmux command string, …` |
| blank COMMAND (`c<TAB>`) | `… blank COMMAND (length 2) for KEY 'Left' TABLE 'resize-repeat'; …` |
| extra `xY` | `… unexpected extra argument after COMMAND (length 1) for KEY 'Left' TABLE 'resize-repeat'; …` |
| rejected input + shim | zero lines in the shim log in every rejection; stdout empty; exit 1 |
| valid COMMAND `$(touch /tmp/nope)` / `touch <marker>` | not executed (no file), exit 0, no output, zero tmux calls |
| variable dump via `sh -c '. "$0" "$@"; printf "%s\0" "$SOCKET" …' SCRIPT fields…` | values verbatim incl. newline, tab, `$HOME`, `\;`, quotes — **`printf '%s\0'` emits a NUL after EVERY element, including the last** (expected bytes = join + trailing NUL) |

## 3. Gotchas that shaped the PRP

1. The argc check must run **before any `$N` reference**: under `set -u`, `$5` with four args aborts with bash's
   own `5: unbound variable` (exit 1, wrong message). `parse_fields` opens with `[ "$#" -eq 5 ] || die …`.
2. Tag check must be `case $2 in "$1"*)` (literal letter) — `s?*` would report an empty value as a wrong tag.
3. Never print a whole field on a tag mismatch: a wrong-tag field 4 is command text in disguise. Print only the
   first character (`${2%"${2#?}"}`). COMMAND is never echoed anywhere; only KEY/TABLE and `${#COMMAND}`.
4. Check order (pinned so S2/S3/M2.T2 and the tests agree): argc → tags 1..5 → empty SOCKET → empty KEY → empty
   TABLE → empty COMMAND → blank-only COMMAND → nonempty EXTRA.
5. POSIX-only: no `local`, arrays, `[[`, `eval`, `read -a`; `set -u` only (no `-e`: S2/M2.T2 handle tmux status
   explicitly). Functions set globals (SOCKET, KEY, TABLE, COMMAND, EXTRA, REPLY) unless run in `$(…)`.
6. Sourcing (`. FILE ARGS`) sets `"$@"` for the sourced file in bash POSIX mode; `parse_fields "$@"` therefore sees
   the fields — that is how the tests read the parsed variables without a test hook in the product.
7. `brharness.Workspace.env` is a whitelist (PATH `/usr/bin:/bin`, no `TMUX`): prepend the shim dir and add
   `TMUX_SHIM_LOG`; the shim needs mode 0o755; `/usr/bin/sh` resolves because `/bin` → `/usr/bin` on Arch.
8. `tests/test_control.py` is being modified concurrently (P1.M1.T2.S2): never touch it; a full-suite failure there
   is reported, not fixed. `tests/test_adapter.py` is a NEW file; `scripts/` is a NEW directory.
9. No exec bit needed (the alias runs `sh HELPER_PATH`); `#!/bin/sh` is required (shellcheck SC2148) and the tests
   invoke `/bin/sh SCRIPT`, never the file by path.
