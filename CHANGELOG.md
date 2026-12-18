# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- The plugin-path gate refuses a `#(` in the checkout path, next to `$NAME`, `${NAME}` and `#{`. tmux format-expands
  the `run-shell` argument of the command alias at every `bind-repeat` declaration, and `#(cmd)` is tmux's
  process substitution, so a path such as `/x#(cmd)y/` would have run the embedded command each time a declaration
  was parsed and then failed to find the helper. Such a checkout is now refused before anything is written, with the
  existing "contains … move the checkout" message, and the README troubleshooting table lists the new case (BUG-001).
- The version floor reads `tmux -V` as a `MAJOR.MINOR` anchored at the start, behind at most an optional `tmux ` or
  `next-` prefix, and refuses every other scheme — OpenBSD's in-tree `tmux openbsd-7.6` for example, which was parsed
  as 7.6 and so passed the floor — with `tmux openbsd-7.6 is not supported (need >= 3.8)` instead of a misleading
  missing-option diagnostic; output with no `MAJOR.MINOR` at all is reported as `cannot determine the tmux version`.
  The README's floor paragraph and version-refusal row say the same (BUG-002).
- The README removal recipe states that a declared `;` key must be written `\;` — quoted as `'\;'` in a shell — in
  both `unbind-key` calls, the escaping the plugin itself uses when it binds the key. A bare `;` is tmux's
  command separator: with `-q` the command exited 0 in silence and the binding and its table stayed in place (BUG-003).
- A failed `bind-key` at registration is reported without tmux's own error text: tmux's message for a refused
  command repeats the command verbatim (`unknown command: <command>`), so forwarding it echoed the declaration's
  COMMAND, contradicting the README's declaration rule that COMMAND is never echoed in diagnostics. The bind-failure
  diagnostics now name KEY, TABLE and the tmux exit status with the remedy only, and tmux's stderr is discarded at
  the call (both in the group-binding and the prefix-dispatcher step).
- The SPEC's "Reload and removal" recipe states the same `\;` escaping as the README's removal section, so the two
  documents no longer disagree on how to unbind a declared `;` key (a follow-up to BUG-003).

## [1.0.0] - 2026-12-18

### Added

- `bind-repeat KEY TABLE 'COMMAND'` — a server command alias (a `command-alias` entry) installed by the plugin
  and expanded by tmux while parsing; each declaration installs two native bindings in TABLE, a prefix entry and
  a repeatable member. Implemented in `scripts/bind-repeat.sh`.
- `bind_repeat.tmux` — the TPM entry point, also loadable without TPM. Registers one alias per tmux server,
  records ownership in the `@_bind_repeat_alias` and `@_bind_repeat_slot` options, and refuses an unsupported
  tmux version before touching any binding.
- `@bind-repeat-ready` — a server option set to `1` once the alias is registered and confirmed by reading it
  back; it signals registration only, not that every line of a declarations file succeeded.
- `@bind-repeat-file` — a global session option naming an optional declarations file sourced right after the
  alias is registered (absolute path, no glob characters; unset or empty registers only the alias).
- Installation with TPM (`set -g @plugin 'dabstractor/tmux-bind-repeat'` before the TPM runner) and without TPM
  (`run-shell` of `bind_repeat.tmux` followed by `source-file` of the declarations) — both documented in README.
- Supported matrix: tmux 3.8a on Arch Linux (`Linux 7.3.9-arch1-1 x86_64`) passed the full release suite
  (263 tests, 0 skipped); tmux 3.8, 3.7c, 3.6b and 3.6a were tested and rejected; tmux 3.8 and older are
  unsupported because the `send-keys -K` dispatch the two-binding expansion relies on changed in 3.8
  ([tmux issue 3476](https://github.com/tmux/tmux/issues/3476)).
- Project license: MIT (see [LICENSE](LICENSE)).

### Changed

- Minimum supported tmux set to 3.8 from the matrix evidence — the first release whose `send-keys -K` dispatch
  the two-binding expansion relies on ([tmux issue 3476](https://github.com/tmux/tmux/issues/3476)); tmux 3.8
  and older are unsupported even if `list-keys` still shows the bindings; the entry point refuses
  versions below 3.8.
- README rewritten as the release README: install recipes, public interface, declaration rules, troubleshooting,
  limitations, upgrade and uninstall.

### Known limitations

- Deleting or renaming a declaration is not an unbind: the old native entries stay bound until they are removed
  (README, Removal and uninstall).
- Moving a key to a different group leaves the old group's entry in place.
- It is a binding, not a mode manager: no root-entry option, no `Any` wildcard, no paste interception, no mouse
  handling and no copy-mode integration.
- Read-only clients (`attach -r`) cannot trigger entry.
- An explicitly empty fourth argument is the only permitted extra, and tmux cannot tell it from an absent one.
- `run-shell -b` (background load) is unsupported.
- Leader behavior is measured on tmux 3.8a only, and tmux 3.8 and older are unsupported.

[Unreleased]: https://github.com/dabstractor/tmux-bind-repeat/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/dabstractor/tmux-bind-repeat/releases/tag/v1.0.0
