# P1.M3.T2.S2 research notes — alias write, slot claim, ownership record

Probe: `probe_alias_write.sh` → `probe_alias_write.log` (throwaway 3.8a server, pinned `default-shell /bin/sh`,
private HOME, `env -u TMUX`). Second ad-hoc probe (zsh timing, key-less client) described in §3.

## 1. Verified facts (tmux 3.8a)

| # | Fact | Evidence |
| --- | --- | --- |
| 1 | `set-option -s 'command-alias[N]' "$V"` stores V **byte for byte** — spaces, inner `"`, `'`, `#{q:…}`, `;`, `#`, `\`, `$NAME`, `${NAME}` all read back identical from `show-options -sv`. No format or `$` expansion at set time. | `store=exact` × 13 cases; `stored-literal=yes` |
| 2 | The record pair round-trips the same way: `set-option -s @_bind_repeat_alias "$V"`, `-sv` returns V; slot as a decimal string. | `record=exact` |
| 3 | **When the alias is parsed (used), tmux expands `$NAME`, `${NAME}` and `#{…}` inside the alias value from the server environment**: a helper at `/…/$brp/help.sh` ran `/…/ZZZ/help.sh` (brp=ZZZ in the server env). `$/` and `$.` stay literal. | `dollar_name`, `dollar_brace`, `dollar_hash` → `ZZZ … No such file`, rc 127; `dollar_slash`, `dollar_dot` → fields intact |
| 4 | Helper paths with **space, `#`, `;`, `"`** work at run time: the helper receives 5 argv elements `s<sock> k<key> t<table> c<command> x<extra>` with `"`, `#`, `$`, `;`, spaces inside COMMAND verbatim. | `plain`, `space`, `hash`, `semi`, `dquote` |
| 5 | A **backslash** in the helper path installs intact but is **eaten at run time** by tmux's double-quoted string parser: `a\b/help.sh` → `ab/help.sh`, sh: No such file (rc 127, shown in view mode). Not fixable in this item (template would need `\\`). | `bslash` |
| 6 | A **single quote** in the path breaks the sh string (`unexpected EOF while looking for matching '`, rc 2). | `squote` |
| 7 | **G18**: with the session's `default-shell /usr/bin/zsh` the alias still delivers all five fields intact — but zsh startup here takes 2–4 s (system zshenv), so a 2 s wait sees nothing; poll ≥ 10 s. The job uses the *session's* default-shell (job_run with the target session); a client command with no attached client resolves to the best session. | second probe: `zsh-after-4s: argc=5 [s/tmp/…/s][ka][talpha][cc md][xextra]` |
| 8 | `send-keys C-b h` on a detached session does NOT go through the prefix table (no client → no key table): the alias cannot be exercised "by key" without a PTY client (P1.M4). | `key-under-zsh: none` |
| 9 | The listing prints the stored value tmux-quoted: `command-alias[6] "bind-repeat=run-shell -E \"sh '/…/sp ace/help.sh' s#{q:socket_path} …\""`. | last probe line |

## 2. Decisions

- `ALIAS_VALUE="bind-repeat=run-shell -E \"sh '$HELPER' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""` built
  in sh; passed as ONE argv element through `t()` (fact 1) — no shell quoting games at the tmux boundary.
- Reject before any write: `'` (fact 6), CR/LF (cannot live in an option value), and `[$][A-Za-z_0-9{]` or `#{`
  (fact 3; `$N` positional substitution is documented for tmux aliases — refused conservatively, not probed).
  Message mirrors through `gate_fail` (TPM discards stderr).
- Sequence per claim: `set-option -s command-alias[N] V` → `show-options -sv` (byte-for-byte confirm) →
  `set-option -s @_bind_repeat_alias V` → `set-option -s @_bind_repeat_slot N`. Four `t` calls, deterministic oracle.
- owned + same value → ONE `-sv` read, nothing written (BR7). owned + stale value → rewrite at ALIAS_INDEX
  (not FREE_INDEX) with the old value as the rollback target. none → claim FREE_INDEX with `''` as the previous value.
- Failure after a successful alias write → rollback (restore old value / `set-option -s -u` the slot) then gate_fail
  with the slot named. A failed alias write itself needs no rollback (tmux rejected it; slot unchanged).
- foreign/ambiguous → exact item text, exit 1, mirrored; S4 owns richer diagnostics (ALIAS_INDEX/ALIAS_MATCHES).
- Shim delegation list grows by `set-option` (the entry's writes) and `bind-key`/`list-keys` (the real adapter's
  calls when a test runs the installed alias). Exact-sequence assertions still catch any unexpected call.
- G18 proof runs the REAL adapter through the installed alias: `rep[Left] -> resize-pane -L 2` and
  `prefix[Left] -> switch-client -T rep ; …` appear on the owned server ⇒ s, k, t, c intact; x empty.
  A control job (`run-shell -t SESSION.0 'printf ${ZSH_VERSION:-not-zsh}'`) proves the session option took effect.

## 3. Hazards

- S1's `ScanCase.scan()` asserts exit 0 / empty stderr / no mutation for every state; after this item foreign and
  ambiguous exit 1 with the message and `none`/stale-owned write. The oracle is rewritten to derive expectations
  from the dumped state (S1's test bodies unchanged).
- Scripted-shim tests (GateCase) that drive the entry to a successful end now need `answers/show-options.out` to hold
  the exact ALIAS_VALUE (the confirm read is answered from it) and `write_calls` appended to the expected sequence.
- `list-keys -1 -T rep -- Left` exits 1 while nothing is bound → poll with `check=False`.
- Never `set -s -u command-alias` in fixtures unless you WANT the six defaults back (S1 hazard) — used once, on
  purpose, for the "fresh server" test.

## 4. Spec drift to report (human-owned docs; not modified here)

1. SPEC G17 names `$NAME` only; `#{…}` in a helper path is expanded by tmux the same way (fact 3) — this item refuses both.
2. SPEC G6 lists `\` as a fixture character: installs intact, broken at run time by tmux itself (fact 5). Needs a
   README limitation (P1.M5.T3.S1) or a template change (`\\`) — a human decision.
3. S1's PRP assumed "S2 writes both record options in one command list"; this item issues two `set-option` calls
   (cleaner oracle; the rollback between them is tested).
