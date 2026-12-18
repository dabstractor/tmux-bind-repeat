# P1.M3.T4.S1 research notes

Probe: `probe_packaging.py` / `probe_packaging.log` (real tmux 3.8a, uid 1000, PATH=/usr/bin:/bin).

## Facts
- T1 `ls <checkout>/*.tmux` → exactly `bind_repeat.tmux` (checkout = copytree of the repo root, `brharness.Workspace.checkout()` 160–176, default path contains spaces).
- T2 Entry by hand (`sh <entry>`, TMUX set) on success → rc 0, stdout `''`, stderr `''`; ready `1`; one `bind-repeat=` entry.
- T3/T3b Same with `HOME` removed from the environment, and with `HOME=''` → rc 0, silent (the entry never reads HOME; `tmux -N -S` needs no HOME).
- T4 `TMUX` unset → rc 1, stdout `''`, stderr exactly `tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-shell` (fail(): stderr only, before any tmux call — ContextTests already proves zero calls through the shim, test_registration.py ≈237).
- T5 Second load (TPM mimic, spaced checkout) → `('','')`, still one alias. T6 Third load (explicit `run-shell '<entry>'`) → rc 0, `('','')`, one alias. (owned → `ensure_ready` writes nothing.)
- T7 README non-TPM recipe run LITERALLY (`run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'`, tmux expands `~`) with the checkout placed at `$HOME/.config/tmux/plugins/tmux-bind-repeat` inside the private HOME → rc 0 silent; one alias (owned → value rewritten in place to the new helper path).
- T8 TPM default layout `$HOME/.tmux/plugins/tmux-bind-repeat` + `@plugin` set + TPM_MIMIC → one alias, ready 1.
- T9 `git ls-files -s`: `bind_repeat.tmux` 100755 (executable in the index — TPM's `$tmux_file >/dev/null 2>&1` needs it); `scripts/bind-repeat.sh` 100644 (the alias runs it as `sh '$HELPER'`, so no exec bit needed).
- T10 `/bin/sh` and `/usr/bin/sh` are **bash** on this host → `sh -n` is NOT a POSIX proof; `shellcheck -s sh` (0.12.0 installed) is the authoritative check. `shellcheck -s sh` is clean on both scripts; `-o all` only adds style info (SC2250/SC2249) → gate on default severity.
- Static: the entry has no command-position `tmux` token (only `"$TMUX_BIN"` inside `t()`, lines 38–41); the helper's five calls are all `tmux -N -S "$SOCKET"`.
- Product gap found: the post-socket internal-error path (`case $ALIAS_STATE … *) fail "internal error…"`) uses `fail` (stderr only) although SOCKET is known → should be `gate_fail` (stderr + message line), per this item's rule.
- Already covered elsewhere (do not duplicate): shebang/exec bit/`sh -n` on the entry, BASHISMS regex, one root `*.tmux` (`EntryFileTests` test_registration.py 174–242); both recipes from the spaced checkout through the PATH shim (`LoadTests` 374); 12 racing initializers (`ReadyTests` 826); message-line mirror with a client (S3 `ProductCase`/`FileFailureTests`).

## Decisions
- New file `tests/test_packaging.py` (self-contained; S3 edits test_registration.py in parallel). No client needed: output discipline is observed by running the entry by hand, and the tmux calls are observed through a logging `tmux` wrapper first on PATH.
- README [Mode A]: add `## Installation` (PRD §2 recipes verbatim, "choose one") before `## Public interface`; leave the banner and S3's troubleshooting rows alone (P1.M5.T3.S1 rewrites).
- Product: two tiny edits only (flow-map comment; `fail` → `gate_fail` on the internal-error line). No reorder: the recursion guard needs `t()`/SOCKET, so it stays right after dir/socket resolution.
