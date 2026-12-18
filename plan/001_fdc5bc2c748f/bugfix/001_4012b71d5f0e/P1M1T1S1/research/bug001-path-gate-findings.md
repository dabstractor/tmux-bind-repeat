# Research notes — bugfix P1.M1.T1.S1 (BUG-001: refuse `#(` in the plugin path)

Verified facts (read, not re-run — PRD h3.0 is a verified fact):

| Anchor | Fact |
| --- | --- |
| `bind_repeat.tmux:49-54` | `gate_fail PROBLEM` → `t display-message -l "tmux-bind-repeat: $1" \|\| :` then `fail "$1"` (stderr line + message-line mirror, nothing written) |
| `bind_repeat.tmux:159-175` | comment (159-163), `HELPER=$PLUGIN_DIR/scripts/bind-repeat.sh` (164), CR/LF `case` checks (168-172), then `if LC_ALL=C printf '%s\n' "$HELPER" \| LC_ALL=C grep -q -e '[$][A-Za-z_0-9{]' -e '#{'; then gate_fail "plugin path '$PLUGIN_DIR' contains '\$NAME', '\${NAME}' or '#{'; tmux would expand it in the command alias; move the checkout"` (173-175) |
| `tests/test_registration.py` | `gate_calls` (74), `array_indices` (93), `scan_calls` (98), `mirror_call`, `alias_value` (138); `WriteTests.load` (670+); names tuple at ~755: `("pay$name", "pay${name}", "pay#{x}", "it's")`; `ProductCase` (1193): `by_hand()` runs the entry as a program with `TMUX` set → full diagnostic on stderr; `load_entrypoint('explicit', …)` raises `HarnessError` on a non-zero exit; `'tpm'` discards output; `message_line(*patterns)` consumes PTY bytes in stream order; `fresh_client()` |
| `tests/brharness.py:177-192` | `checkout(name)` → `os.path.join(root, name)` + `shutil.copytree` (creates intermediate dirs, so a name with embedded `/` works); refuses an existing destination |
| `README.md:149` | troubleshooting row text ends `(or a line break, or \`$NAME\`, \`${NAME}\` or \`#{\`)` |
| `TroubleshootingTests` (1368) | asserts other rows only; does not pin the path row today |
| Tooling | `shellcheck 0.12.0` present; `validate.sh` does NOT exist in the repo (the declared shell-syntax/shellcheck gates name it — see PRP) |

Grep fact: in POSIX BRE, `(` is literal, so `-e '#('` matches the two characters `#(`; keep `LC_ALL=C` so the bracket range `[A-Za-z_0-9{]` is ASCII-only.
