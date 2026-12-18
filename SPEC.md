# Technical specification · tmux-bind-repeat v1

**Design, not current implementation.** [PRD](PRD.md) defines the user contract. This document defines the expansion, failure boundaries and release tests. Implement from this repository alone. The [product boundary](PRD.md#product-boundary--mandatory) is normative. Treat all example bindings, colors, paths and group names as arbitrary inputs, not requirements. Do not fetch, read, patch or install into a consumer's config to complete this task.

[Interface](#public-interface) · [Setup](#registration-and-parse-order) · [Bindings](#the-two-bindings) · [Input](#input-and-lifetime-model) · [Removal](#reload-and-removal) · [Tests](#test-and-release-plan)

## Standalone implementation checklist

**Deliverable:** a fresh clone runs its own tests with tmux, POSIX sh and Python 3 stdlib for tests, without network access or sibling repositories. Work only in this repo. No personal defaults in runtime code, fallbacks, installer, fixtures or migration branches. Do not install the result into a live server. The spec controls mechanics; examples never override it.

1. Write `tests/test_isolation.py` first. Stub the transport, prove that a missing or foreign socket is rejected before spawning tmux, then build the isolated PTY harness described below. Test with an empty HOME and a nonstandard checkout path. Never issue a server command to discover the user's current configuration.
2. Build `scripts/bind-repeat.sh` and the native pair. Use a disposable server and a pair of hand-written native bindings as the control. Test validation failures before adding alias loading. Then add executable `bind_repeat.tmux`, ownership and optional file handling. Both scripts must pass `sh -n` and use no Bash extensions.
3. Add `tests/test_registration.py` and `tests/test_input.py`. Provide **one** command from the repository root: `python3 -B -m unittest discover -s tests -p 'test_*.py' -v`. No network, git submodules, user configuration, TPM installation or theme. Missing tmux/PTY capability must be a clear failure for the full suite, not a green run with all integration tests skipped.
4. Run the matrix below from a fresh directory. Capture tmux version, OS, command, counts, failures/skips and native differences. Ship the release README with precise setup and removal examples. Do not mark a behavior supported just because `list-keys` looks correct.
5. Stop at the standalone boundary. Downstream users may now apply any profile by public alias and file loading alone. A real user's profile is an **external test of the unchanged artifact**, never the baseline from which this plugin derives behavior.

### Deterministic acceptance fixture

In the harness create an ordinary attached PTY, a raw byte recorder in the pane and empty `@trace`. The following declarations live **only in a generated fixture**:

```tmux
bind-repeat a alpha 'set-option -ag @trace A'
bind-repeat b alpha 'set-option -ag @trace B'
bind-repeat d beta  'set-option -ag @trace D'
```

Set a generous native repeat interval in the fixture, not the product. With the native prefix, type prefix `a`, bare `b`, bare `d`: `@trace` must be `AB`, the pane receives exactly `d`, and `beta` never activates. Then prefix `d`, wait for actual expiry past the configured interval, type bare `a`: expect `ABD` and pane bytes `da`. Repeat with a fresh server, different prefix, different characters/table names and changed commands; add a root shortcut for the nonmember and expect its marker once instead of pane bytes. Neither profile is a supported-name list. Bind no declarations in a third run and compare the complete keymap to the pre-install snapshot.

## Architecture

| Proposed file | Responsibility |
| --- | --- |
| `bind_repeat.tmux` | Sole executable TPM entry point. POSIX sh, locate its directory, resolve the invoking server, check capabilities, register one alias, optionally source one file. |
| `scripts/bind-repeat.sh` | Config-time adapter only. Validate inputs, quote key/command for tmux, install the two native bindings, report errors. |
| `tests/` | Disposable server harness, fixture config, terminal-driven behavior, input validation and install/reload tests. Python stdlib acceptable for tests only. |
| `README.md`, `PRD.md`, `SPEC.md`, `CHANGELOG.md`, `LICENSE` | Release documentation; the README must distinguish released behavior from future plans. |

No daemon, cache, generated config on disk, user config edits, external package dependency, hook registration or global key-table switch during setup. Prefer an implementation small enough to audit alongside the native equivalent.

## Public interface

| Name | Contract |
| --- | --- |
| `bind-repeat KEY TABLE COMMAND` | Server command alias expanded at parse time; installs bindings, does not execute `COMMAND`. Callers must supply exactly three arguments. The adapter can diagnose a nonempty fourth argument, not arbitrary trailing fields (see registration step 4). |
| `@bind-repeat-file` | Global session option read once per plugin invocation. Empty/unset: install only the alias. Otherwise an absolute, readable file to `source-file` after registration. No glob expansion, list splitting or implicit search. |
| `@bind-repeat-ready` | Server user option, `1` only when this installation's alias is usable. Clear owned readiness on init failure. It signals registration, **not** that every line of the optional file succeeded. Useful for guarded post-TPM sourcing. |

**KEY:** a single concrete tmux keyboard key name or character. Support arrows, modifiers, comma, dot, equals, leading `-`, `[`/`]` and quoted literal `;`. Do not split on spaces or `+`. Reject empty, newline/control injection, `Any`, `None` and wildcard/mouse pseudo-keys. Let tmux perform final key validation and canonicalization; do not invent a second modifier grammar.

**TABLE:** ASCII `[A-Za-z0-9_][A-Za-z0-9_-]*` (case-sensitive). Reserve `root`, `prefix`, built-in mode tables including `copy-mode`, `copy-mode-vi`, `view-mode`, and the effective default key table. Document that callers must avoid tables used by other plugins or as default tables by other sessions. This is the only user field interpolated into the generated dispatcher; validate it first under a deterministic locale.

**COMMAND:** one nonblank string of trusted tmux command syntax. Use single quotes around multiword and multiple commands, e.g. `'display-message "#{pane_id}"; resize-pane -R 2'`. Preserve formats for execution in the pressing client's context. Do not expand `#{pane_id}` in the loader. No brace-block or variadic command API promised. A quoted `run-shell` inside `COMMAND` is user code. Reject missing required fields and a nonempty fourth argument with a usage hint. Test how the tmux version represents missing versus empty trailing arguments and document any parser limitation.

## Registration and parse order

1. Resolve the plugin directory from the executable, not `$PWD`, `$HOME` or a TPM default. Use the invoking server's socket; validate a nonempty socket context, then use explicit `tmux -N -S "$socket"` on follow-up calls. Never retry against a default server. Don't mistake a client message line for query output; use a context-free subprocess for captured queries. Paths with spaces must work when the launcher itself supports them. Do not promise that all TPM versions handle spaces.
2. Target tmux 3.8+ initially. Gate on required behavior: positional arguments to `run-shell`, `-E`, `#{q:...}`, `send-keys -K` with the triggering key, custom repeat tables and native `refresh-client`. Check capabilities without injecting live keys; use isolated release tests for semantics. Report unsupported builds before editing bindings. No version sorting by decimal floats.
3. Read the server's `command-alias` array, including indices and exact values. Identify entries by complete alias name, not substring. Claim a free numeric slot, reusing the same owned slot on reload. No unconditional `[100]`. Record ownership in a namespaced private server option (`@_bind_repeat_*`); compare current value before changing/removing anything. A foreign alias named `bind-repeat`, an ambiguous duplicate, or changed owner value is an error: preserve it and skip the file. Serialize concurrent initializers or use an atomic in-server check so a competing registration cannot silently disappear.
4. Alias value, shown **schematically** for a simple path (not literal shell or tmux source):

   ```text
   command-alias[FREE_INDEX] ← bind-repeat=run-shell -E "sh HELPER_PATH s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"
   ```

   Compute the actual slot and safely encode the absolute helper path through the alias parser and the single shell boundary. Use fixed field prefixes so an empty expansion cannot shift the remaining shell arguments. Require exactly five adapter arguments, validate each tag, strip one character and reject a nonempty extra field. The fourth alias field is an extra-argument sentinel, not part of the public API. The v1 template observes only positions 1–4. An explicit empty fourth argument is indistinguishable from omission to this adapter. Even a nonempty fifth argument after that empty fourth is invisible. This is unsupported input, not a strict arity check. Document that it can install the first three fields as if the extras were absent; never evaluate the extra text. Do not invent a shell parser. Keep `#{q:...}` literal until alias invocation. Never use shell `eval`, concatenate the command into script source, or pass an untrusted string to `sh -c`. Pass each field as its own argument. Cover dollar signs, quotes, hashes, backslashes, whitespace and semicolons in tests.
5. Confirm registration and set readiness. If configured, source the one literal file synchronously in a **new parse** using tmux arguments, not a constructed shell command. Escape any tmux glob characters or reject an ambiguous path with a clear message. Guard recursive sourcing; the file must not load the plugin or TPM. Propagate file errors with path/line where available. An invalid file does not uninstall a valid alias.
6. Never load asynchronously (`run-shell -b`) on the registration path. A post-TPM consumer can use a separate `source-file` instead of `@bind-repeat-file`. No plugin can make an alias visible retroactively to the parser already processing `tmux.conf`.

## The two bindings

For `bind-repeat Left resize-repeat 'resize-pane -L 2'` the behavioral equivalent is:

```tmux
bind-key -r -T resize-repeat Left resize-pane -L 2
bind-key -T prefix Left { switch-client -T resize-repeat ; send-keys -K ; refresh-client }
```

- Install the group binding **first**. Use `bind-key -r -T "$table" -- "$key" "$command"` as arguments to tmux, not reparsed shell text. `--` protects dash keys. A trailing semicolon in a tmux CLI argument is a command separator even if shell-quoted: escape a literal semicolon key at the tmux boundary. Preserve inner command separators; test final separators separately.
- Install the nonrepeatable prefix dispatcher only after the first binding succeeds. The dispatcher is a fixed native command list plus the validated table name. No duplicate copy of `COMMAND`, `send-keys` to the pane, recursive prefix binding or timer. If the second install fails, report the precise partial change; restore only a provably owned change or give exact unbind instructions. Do not claim file-level transactions.
- `switch-client -T` selects the group for the initiating client. `send-keys -K` with **no key arguments** reprocesses the triggering key in that table. This executes the same `-r` binding used for the second press, including tmux's native initial delay and repeat accounting. The prefix dispatcher itself must not be `-r`.
- Use native `refresh-client` for entry feedback. This is not `@tubular_end`, a root reset or a delayed timer. No dependency on `@tubular_refresh` or private theme state. If timing varies by release, test when the table is visible to format consumers; do not introduce sleeps.

## Input and lifetime model

| State / event | Expected transition |
| --- | --- |
| Normal → user's prefix | tmux or user's dispatcher enters `prefix`; plugin does nothing yet. |
| `prefix` + member K | Enter K's group G; execute K once; native repeat lifetime begins if enabled. |
| G + member J before expiry | Execute J once in this client; native repeat interval applies. |
| G + nonmember | No call to another group's prefix dispatcher. tmux handles the nonmatch via normal repeat fallback; ordinary input/root action must be delivered exactly once. |
| Timeout or disabled repeat | No delayed plugin work. Match native behavior for initial vs subsequent delays and zero settings. |
| New prefix, copy mode, detach, command changes table | Defer to native/client configuration. Never restore a stale table asynchronously. |

No root `Any`, no emulated fallthrough. A root-mapped leader that explicitly enters `prefix` may be useful if a native leader retains repeat state on a specific build. Publish tested differences and a **user-owned** example if needed; never change `prefix`, `prefix2`, `key-table` or root routes to fix them. Bindings are server-wide; active tables are per client; delays follow effective session options.

## Reload and removal

Unchanged reloads produce exactly one alias and the same two bindings per key. A declaration replaces the corresponding prefix key and `(TABLE, KEY)` only. Last explicit binding wins. Moving a key to a different group does not remove its old group entry; remove that entry yourself. This is deliberately imperative, not a hidden registry of every user's bindings.

```tmux
# Before removing Left from resize-repeat, inspect both entries with list-keys.
unbind-key -q -T resize-repeat Left
unbind-key -q -T prefix Left
# Then restore your previous prefix binding, if any.
```

A declared `;` key must be written `\;` — quoted as `'\;'` in a shell — in **both** calls: `unbind-key -q -T <TABLE> '\;'` and `unbind-key -q -T prefix '\;'` (the escaping the plugin itself uses when it binds the key). A bare `;` is tmux's command separator: with `-q` the command exits 0 in silence and the binding and its table stay.

For uninstall remove the declaration source and plugin loader. Existing server bindings are native and survive loader removal. Inspect `show-options -s command-alias` and remove only the confirmed owned array element with `set-option -su 'command-alias[INDEX]'` (substitute its number), plus owned metadata. Never recommend `unbind -a`, clearing the alias array, killing a server or resetting user options. A fresh server naturally starts without these registrations.

## Diagnostics and operational limits

- Errors begin `tmux-bind-repeat:`. Give the invalid argument or location, expected syntax and remedy. Do not echo full command text containing secrets. No output on successful load. TPM may discard stdout/stderr; also surface a concise tmux message for setup failures. Missing file: name the path, leave alias usable. Bad declaration: no prefix dispatcher for an invalid entry; unrelated entries already installed remain valid.
- Runtime command errors are ordinary tmux errors. Do not parse the user's command language or run it speculatively. No silent fallback to a different binding or automatic remap.
- Measure setup separately from the hot path. A bounded helper invocation per declaration at load is acceptable. No external process, key hook, polling or option mutation per repeat by the plugin. No network, `$HOME` writes, project-local executable discovery or mandatory `bc`, `jq` or Python.

## Test and release plan

**Safety invariant:** generate a private temporary directory, HOME, XDG roots and absolute socket per test; remove inherited `TMUX`/`TMUX_PANE`, disable real config, shell startup files, TPM and persistence. Start only a disposable `-f /dev/null -S <private>` server. Every subsequent call, including subprocesses and cleanup, must require the owned socket and `-N`. Fail before spawn on missing/foreign socket. Verify ownership and server identity before teardown; never issue an untargeted shutdown or use a user's existing socket. Test any TPM integration with a vendored fixture or disposable checkout only.

| Fixture | Assertions / linked requirements |
| --- | --- |
| Empty config; manual and TPM-like load, path with spaces | No accidental binds; separate parse works from cold; reload three times without duplicate aliases. BR1, BR7, BR9. |
| Real PTY, two clients, two groups with counters | Every key as entry, alternate direction and speed, keypress count and ordered effects, isolation across clients. No extra pane bytes. BR2, BR3. |
| PTY + normal text, paste, Unicode, root Meta shortcut, prefix during repeat | Record bytes/actions, verify exactly once, no cross-group action. Native prefix and custom root-to-prefix dispatch. Test copy mode and user command switching tables. BR3, BR5. |
| Native control pair vs generated pair | Vary initial delay, repeat delay, zero and unequal intervals. Observe table before/after timeout with bounded waits, not fixed short sleeps. No stale reset of a newer table. BR4, BR6. |
| Generated groups of different sizes and names | Arrows, punctuation, brackets, Meta and Shift variants; both commands in a list run once in order; an execution-time format reports the pressing pane. BR1, BR2, BR7. |
| Invalid and adversarial arguments | Empty/extra args, reserved names, injection text, `-`, literal `;`, quotes, `$()`, `#{...}`, trailing separators, missing and recursive files. A sentinel file must not be created at registration. BR8. |
| Ownership and error paths | Occupied candidate slot, foreign alias, changed alias, changed command, deleted line, explicit unbind, second server, simultaneous reload. Verify unrelated bindings/options byte-for-byte. BR7–BR9. |
| Hot path and portability | Trace a burst of native actions: no helper or shell invocation after setup. `sh -n`, POSIX shell checks, minimum and latest supported tmux. Confirm with and without optional theme. BR6, BR9. |

Include both arity fixtures: `bind-repeat a alpha 'display-message ok' extra` must be refused without changing either binding. For `bind-repeat a alpha 'display-message ok' '' 'run-shell false'`, require either parser rejection with no binding change or the exact normal three-field pair. Assert the fifth argument is never executed or embedded in either binding. Document the observed behavior in the release README.

Use a real PTY for key semantics, not just `send-keys` to a pane or snapshots of `list-keys`. Record actual versions and dependencies in the README. Block release on lost/duplicate input, broken cold start, cross-server effects or unknown alias ownership.
