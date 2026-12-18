# P1.M4.T2.S1 — cold-start research notes (BR1 / BR7 / BR9 evidence, `tests/test_registration.py`)

Probe: `probe_cold_start.py` (log: `probe_cold_start.log`), run from the repository root with
`PATH=/usr/bin:/bin LANG=C python3 -B`, tmux 3.8a, product = P1.M3 `bind_repeat.tmux` + `scripts/bind-repeat.sh`.

## Facts (each measured, each cited in the PRP as R#)

| # | Fact | Consequence for the test |
| --- | --- | --- |
| R1 | Register-only load (TPM mimic, no declarations) on a fresh 3.8a server: `list-keys` 308 lines before and after, **byte-identical, same order**; `show-options -g` 67 lines, byte-identical. | `snapshot("keys", "options")` before == after is the BR1 assertion. |
| R2 | `show-options -s command-alias` gains exactly ONE line — `command-alias[6] "bind-repeat=run-shell -E \"sh '<checkout>/scripts/bind-repeat.sh' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""` — nothing removed. Slot 6 because the builtins hold 0..5 on a fresh server; **read the slot, never hardcode 6**. | "Exactly one `bind-repeat=` entry" = one line whose entry NAME is `bind-repeat`, at the recorded slot. |
| R3 | `show-options -s` gains exactly four lines: `@_bind_repeat_alias "<value>"`, `@_bind_repeat_slot N`, `@bind-repeat-ready 1`, `command-alias[N] "<value>"`. `show-hooks -g` and `show-environment -g` are byte-identical before/after. | Those four are the plugin's whole footprint; compare the SET of leading words (`@_bind_repeat_alias`, `@_bind_repeat_slot`, `@bind-repeat-ready`, `command-alias[N]`). |
| R4 | `list-keys -T prefix M-Up` exits 0 even on a server where nothing was loaded (the default prefix table binds M-Up to `swap-pane -U`). | Assert on `list-keys` TEXT, never on its exit status. |
| R5 | Exact `list-keys` text after the two PRD §2 declarations: `bind-key -r -T layout-repeat M-Up previous-layout\n`; `bind-key -r -T move-repeat M-n swap-window -t +1 \; select-window -t +1\n` (tmux prints the inner separator as backslash-semicolon, no quotes); `bind-key  -T prefix M-Up switch-client -T layout-repeat \; send-keys -K \; refresh-client\n` and the same for `M-n`/`move-repeat` — **two spaces** after `bind-key` (the `-r` column is empty). | Use these strings byte for byte as expected values (Python literal `"\\;"`). |
| R6 | The README option value `"$HOME/.config/tmux/repeat-keys.conf"` passed through the tmux CLI (`set-option -g @bind-repeat-file …`) is stored LITERALLY (`"$HOME/…"`, `$HOME` not expanded) — same as P1.M3.T3.S1 P5. The same line in a file given to `source-file` (tmux's config parser) is stored EXPANDED to the server's `$HOME` (`/tmp/brharness-*/home/.config/tmux/repeat-keys.conf`; HOME is in `show-environment -g`). | Reproduce the README flow with `source-file` of a two-line conf; never pass the README literal via the CLI. |
| R7 | TPM-like load from a NONDEFAULT nested spaced checkout (`<ws>/vendor plugins/release 1.0/tmux-bind-repeat`), declarations under `$HOME/.config/tmux/`, `@bind-repeat-file` set via `source-file`: `run-shell` rc 0, `''` stdout/stderr, `@bind-repeat-ready` = 1, slot 6, record carries the deep checkout's realpath. `list-keys -T layout-repeat` = R5 line. | `ws.checkout(os.path.join("vendor plugins", "release 1.0", "tmux-bind-repeat"))` works: `copytree` makes the intermediate dirs. |
| R8 | HOME tree (`.config`, `.config/tmux`, `.config/tmux/repeat-keys.conf`, `.tmux.conf` sentinel: kind, mode, size, mtime_ns, sha256) is **identical** before/after the load; the three XDG dirs stay empty. | Tree tuple with mtime_ns and content digest is a sound "no configuration write" check (a create+delete would bump the directory mtime). |
| R9 | Explicit recipe on a SECOND server (`ws.path("second.sock")`, same `ws.env`, same checkout, same declarations): `list-keys` **byte-identical** to the TPM-like server's. Neither the member binding nor the dispatcher embeds the plugin path; only the alias does. | Two servers from one workspace: `brharness.Server(ws.path("second.sock"), env=ws.env, root=ws.root).start([], "sleep 60")`. |
| R10 | `load_entrypoint("tpm", checkout)` with `declarations=None` sets `@plugin` only, then runs the mimic; re-setting `@plugin` to the value the test already set is a no-op for `show-options -g`. | Seed `@plugin` before the pre-install snapshot so the `-g` section stays comparable. |
| R11 | A fresh server's `list-keys` is 308 lines and includes every default binding — the `-g` options 67 lines — so identity is a strong statement, not a vacuous one. | No fixture needs extra bindings for R1 to be meaningful; still seed one unrelated alias, root binding and hook for BR7. |
| R12 | `show-options -s` prints user options tmux-QUOTED (`\"` inside, `#{q:…}` verbatim); `show-options -sv` prints the raw value. Compare `-s` lines as text; compare raw values with `-sv`. | Never re-quote; derive the alias line's expectation from the `-sv` reads. |

## Existing coverage in `tests/test_registration.py` (not duplicated here)

- `LoadTests` (shim PATH, lines 374–395): the two recipes bind nothing on a SHIMMED tmux.
- `ReloadTests.test_two_private_servers…` (965, shim): independence of two servers' records.
- `ProductCase` (1192–1296): real server + PTY client + `tpm_load(file)`, `explicit_load()`, `fixture()`,
  `table()`, `members()`, `value()`, `ready()`, `slot()`, `alias()`, `read()` — reused as-is by the new suite.
- Nothing compares a pre-install snapshot on the REAL product, nothing checks HOME, nothing checks the
  `list-keys` text of the PRD §2 declarations or the cross-recipe identity. That is this item.
