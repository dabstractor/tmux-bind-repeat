# P1.M2.T2.S3 research notes — reload, replacement and collision semantics

Verified on tmux 3.8a with private servers (`tmux -S <sock> -f /dev/null new-session -d`); transcripts:
`transcript.txt` (probe.sh) and `transcript2.txt` (probe2.sh). S2's dispatcher was not in
`scripts/bind-repeat.sh` yet, so the probes ran the five adapter calls by hand with S2's exact argv.

## 1. Verified facts (the contract the tests pin)

| # | Fact | Evidence |
| --- | --- | --- |
| 1 | `bind-key` replaces natively: declaring 3 never-bound keys adds exactly 6 `list-keys` lines (3 `-r` members, 3 dispatchers) and removes nothing | transcript §3 (the one removed line there was `prefix C`, which tmux pre-binds to `customize-mode -Z` — an artifact of my key choice) |
| 2 | Re-declaring unchanged ×3 → `list-keys` + `show-options -s command-alias` + `show-options -g` + `show-hooks -g` byte-identical (`cmp`) | §4 `after1 == after3` |
| 3 | Changing COMMAND of one key → diff is exactly the old and the new MEMBER line; the dispatcher line does not contain COMMAND and is byte-identical | §5 |
| 4 | KEY `X` in `alpha` then `beta` → `prefix X` follows the last declaration (`switch-client -T beta`), `alpha X` REMAINS, `beta X` added (SPEC: "does not remove its old group entry") | §6 |
| 5 | Explicit later user binds (`prefix A`, `-r alpha A`) win; re-running the declaration restores both product lines byte-exactly; a user bind in `root` is never touched | §7 |
| 6 | A user's PRIOR `prefix z` / `alpha z` binding is replaced by the declaration; neighbouring `prefix w` untouched | §8 |
| 7 | Two servers with the same unrelated state + the same final declarations → whole snapshot (keys, aliases, options) and hooks byte-identical: cold start == three reloads | §9 (the only differing lines were ones my cold replay deliberately omitted) |
| 8 | `list-keys -1 -T T -- K` prints `bind-key -r -T alpha a set-option -ag @trace A` / `bind-key  -T prefix a switch-client -T alpha \; send-keys -K \; refresh-client` (TWO spaces) / `bind-key  -T root A display-message root-A`; absent key → exit 1 `unknown key: K` | transcript2 |
| 9 | Full `list-keys` (what `brharness.Server.snapshot()` runs) is COLUMN-PADDED: `bind-key    -T prefix       a                         switch-client …` (four spaces after `bind-key` for a non-`-r` line, one for `-r`; table and key columns padded). Never hand-format those lines — compare them squashed (`" ".join(line.split())`) or use `list-keys -1 -T T -- K` for exact bytes | transcript2 "padded" |
| 10 | `list-keys -1` WITHOUT a key lists only the FIRST match (one line) — `-1` is not a format flag; always pass `-T` and the key | transcript2 "count: 1" |
| 11 | Bare `prefix` table pre-binds: Tab Space ! " # $ % & ' ( ) * , - . / 0-9 : ; < = > ? @ C D E L M T [ ] c d f g i l m n o p q r s t w x z { } ~ prefix PPage. Unbound single keys: a b e h j k u v y, A B F G H I J K N O P Q R S U V W X Y Z. `root` holds only Mouse* keys by default | transcript §1b/1c, transcript2 "absent" |
| 12 | Server alias syntax is `set-option -s -a command-alias 'my-alias=display-message alias-ok'` (`set -s -a my-alias …` → `invalid option`); it lists as `command-alias[6] "my-alias=display-message alias-ok"` (6 default aliases precede it) | transcript2 "alias" |
| 13 | Hooks: `set-hook -g after-select-pane 'display-message hook'` → `show-hooks -g` prints `after-select-pane[0] display-message hook`; a bare server prints every hook name with an empty value (deterministic) | transcript2, transcript §1d |
| 14 | `unbind-key -q -T alpha -- z` exits 0 whether present or not (even for an absent table) — SPEC's removal recipe is safe to recommend | transcript §10 |
| 15 | Padding hazard: a table name longer than `copy-mode-vi` (12) widens the padded column of EVERY `list-keys` line → keep test tables short (alpha/beta/gamma) | transcript2 "long table padded" |

## 2. Design decisions

- **No adapter logic**: every reload semantic is native `bind-key` replacement; SPEC "Reload and removal" is
  "deliberately imperative, not a hidden registry". The adapter therefore stays behaviour-identical; S2's stale
  marker line (`# P1.M2.T2.S3: … go here`) is replaced by a comment recording that decision.
- **New module `tests/test_reload.py`** (name proposed in S2's PRP contract) rather than adding to
  `tests/test_adapter.py`: `AdapterCase` is shim-only by design ("nothing here can reach a real tmux server").
  The item's "tests/test_adapter.py integration on a private server" intent = integration tests OF the adapter.
- Keys `a`, `b` (alpha), `e` (beta), `X` (moved key) are unbound in a bare prefix table, so "adds exactly six
  lines, removes nothing" holds literally. User-owned unrelated state: alias `my-alias`, `root F9`, `prefix y`,
  `status-left user`, hook `after-select-pane`.
- Exact bytes come from `list-keys -1 -T T -- K`; the snapshot diff (`brharness.Server.snapshot()`) is compared as
  sorted multisets of whitespace-squashed lines, and byte-for-byte for identity (reload ×3, cold vs reloaded).
- Reusable by P1.M4.T2.S1: `squash`, `sections`, `diff`, `MEMBER`, `DISPATCHER`, `pair`, `lines_for`,
  `DECLARATIONS`, `ReloadCase` (private server + unrelated state + `adapter()`/`declare()`/`state()`).

## 3. Sibling state (2025-12-17): S1 committed (b43222d); S2 mid-implementation — `tests/test_dispatcher.py`
exists, `scripts/bind-repeat.sh` still ends with S2's own marker and has no `bind_dispatcher` yet. S3's Task 0
preflight requires S2 landed and committed.
