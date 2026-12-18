# Research notes — P1.M1.T2.S1 (BUG-002: anchored version parse, foreign schemes refused by the floor)

Host: Arch Linux, tmux 3.8a, /bin/sh → bash (POSIX mode), shellcheck 0.12, ruff 0.14 (pyflakes broken). Working tree at
research time: P1.M1.T1.S1 IN FLIGHT (uncommitted `M README.md` line 149, `M bind_repeat.tmux` hunks @@158 and @@170,
`M tests/test_registration.py`: WriteTests @@752, new `PathSubstitutionTests(ProductCase)` before TroubleshootingTests,
one assertIn line in TroubleshootingTests' existing method @@1375). Nothing of T1 was touched.

## 1. Current code (bind_repeat.tmux 66-94) and why it misreads

`gate_major`/`gate_minor` come from `sed -E 's/^[^0-9]*([0-9]+)\..*$/\1/'` (and the minor twin) on the raw `tmux -V`
output: `^[^0-9]*` swallows ANY prefix, so `tmux openbsd-7.6` → (7, 6) ≥ (3, 8) passes the floor; the probes then
refuse with "tmux openbsd-7.6 has no 'command-alias' array option; tmux >= 3.8 is required" (reproduced below).
"cannot determine" is produced by `[ "${gate_major:-x}" -ge 0 ] 2>/dev/null` failing (sed left the input unchanged).

## 2. The replacement parse — verified (research/parse_probe.sh, research/check_capabilities_probe.sh)

```
gate_reported=${gate_version#tmux }      # "3.8a" | "next-3.9" | "openbsd-7.6"
gate_scheme=${gate_reported#next-}       # MAJOR.MINOR must start here
gate_rest=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.[0-9]+//')
[ "$gate_rest" != "$gate_scheme" ] || gate_scheme=''     # unchanged = no anchored MAJOR.MINOR
if [ -z "$gate_scheme" ]; then
    gate_any=$(printf '%s\n' "$gate_reported" | LC_ALL=C sed -E 's/[0-9]+\.[0-9]+//')
    [ "$gate_any" = "$gate_reported" ] || gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
    gate_fail "cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required"
fi
gate_major=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^([0-9]+)\.[0-9]+.*$/\1/')
gate_minor=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+).*$/\1/')
# min_major/min_minor, the integer-tuple comparison and the five probes: unchanged
```

Classification over 40 inputs (parse_probe.sh): pass — `3.8 3.8a 3.9 3.10 4.0 next-3.9 tmux 3.8 tmux 3.8a tmux next-3.9
tmux 3.10 3.8-rc1 03.08`; below floor (VERSION) — `3.4 3.7c tmux 3.4 0.0 3.7 2.99`; foreign scheme (VERSION, reported =
output minus ONE optional leading `tmux `) — `openbsd-7.6 tmux openbsd-7.6 foo-3.9 TMUX 3.9 v3.8 next-next-3.9
'tmux  3.8a' (double space)`; UNDETERMINED (raw output) — `tmux garbage garbage '' 7 tmux 7 3 3.x x.8 next- 'tmux '`.
`7.6-openbsd` passes as (7, 6): digits at the anchor with a suffix, by the contract ("then any suffix").

With a stub `t()` the call log of every refusal is exactly `-V` then `display-message -l …` (plus the guard read above the
function): no probe, no scan, no write — the same three calls as the 3.4 refusal. `sh -n` and `shellcheck -s sh` clean.

## 3. Test scaffolds (tests/test_registration.py) — the two-shim quirk

- `GATE_SHIM` (GateCase, scripted) prints `answers/<cmd>.out` VERBATIM: `self.answer("-V", out="openbsd-7.6")` reaches
  the entry WITHOUT a `tmux ` prefix → the scripted test must script both spellings itself.
- `RegistrationCase.install_shim(version)` prints `tmux <version>` for -V and exits 0 (logged) for everything else →
  the real-server leg only sees the prefixed spelling; the `display-message -l` mirror is logged and swallowed.
- Message constants at 51-52: `VERSION = "tmux-bind-repeat: tmux %s is not supported (need >= 3.8)\n"`,
  `UNDETERMINED = "tmux-bind-repeat: cannot determine the tmux version (tmux -V printed '%s'); tmux >= 3.8 is required\n"`.
- Subset runs: `cd tests && python3 -B -m unittest -v test_registration.GateTests …` (7 tests, 1.5 s before this
  item). `python3 -m unittest tests.test_registration.GateTests` from the root FAILS (no package) — verified.
- Pinned forms today: passing `("3.8","3.8a","3.9","3.10","4.0","next-3.9")` (418); cannot-determine
  `(("tmux garbage",None,"tmux garbage"),("",None,"nothing"),(None,127,"nothing"))` (~430); refused `3.4`,`3.7c` (405).
  All stay green under the new parse (the bare `tmux 7` addition stays "cannot determine").

## 4. Reproduction and mutation commands (verified on the current, unfixed tree)

- Stub keyed on the FLAG (`$4` of `tmux -N -S sock -V`): `case "${4-}" in -V) printf 'tmux openbsd-7.6\n'; exit 0;; esac; exit 1`.
  A `*" -V "*` pattern misfires twice: it never matches a trailing `-V` and it DOES match the mirror's text
  "(tmux -V printed …)" (seen with `sh -x`). With the correct stub the current entry prints
  `tmux-bind-repeat: tmux openbsd-7.6 has no 'command-alias' array option; tmux >= 3.8 is required` (the bug);
  after the fix it must print the floor message and `grep -c command-alias` → 0.
- Mutation: `sed -i "s|s/^\[0-9\]+\\\\.\[0-9\]+//|s/^[^0-9]*[0-9]+\\\\.[0-9]+//|"` turns the anchored first sed into
  the old prefix swallow (verified on an identical line); the scripted foreign-scheme test must then FAIL.

## 5. README targets (exact current text)

- Line ~148: `| `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)` | The server's tmux is older than the
  supported floor. | See [Supported tmux / OS](#supported-tmux--os): 3.8 and older are unsupported, and the entry point
  refuses them before touching a binding. |`
- Line ~80 (`**Why tmux 3.8a.**`): "The entry point refuses anything older before touching a binding, on stderr and in the
  message line (for example `tmux-bind-repeat: tmux <version> is not supported (need >= 3.8)`), then asks the server …"
- Not pinned by any test (grep: only test_registration.py:498 uses the message, in the 3.4 refusal). Line 149 is T1's
  row; line 77 (`OK — 263 tests`) is T4.S2's.

## 6. Out of scope (recorded for the implementer)

`.prd/checks.json` shell-syntax gate names a root `validate.sh` that does not exist (only plan/…/validate.sh) —
pre-existing; report, do not create. `tests/run_matrix.py` `version_token()` is the matrix labeller's own regex.
CHANGELOG `### Fixed` and the README suite count belong to P1.M1.T4.S1/S2 (report: +3 test methods from this item).
