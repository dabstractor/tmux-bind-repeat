# Spec gaps and human-owned documents (bugfix 001_4012b71d5f0e)

Never edit `PRD.md`, `SPEC.md` or the bugfix PRD snapshot: they are requirement sources owned by the human. Findings
for the human — none of these becomes a task; the implementing subtasks record them in their context:

1. **SPEC "Reload and removal" (SPEC.md 96-107)** shows the unbind recipe (`unbind-key -q -T resize-repeat Left` …)
   without the `\;` escaping a `;` KEY needs, while the adapter binds `;` as `\;` and README/SPEC admit `;` as a KEY.
   BUG-003 fixes the README only; the SPEC snippet keeps the gap until the human updates it.
2. **SPEC step 4** ("safely encode the absolute helper path through the alias parser … Cover dollar signs, quotes,
   hashes, backslashes, whitespace and semicolons in tests") does not enumerate tmux's `#()` process substitution.
   After BUG-001 the gate refuses `$NAME`, `${NAME}`, `#{` and `#(` while plain hashes still install.
3. **SPEC step 2** ("Report unsupported builds before editing bindings. No version sorting by decimal floats.") does
   not say which diagnostic an unreadable version scheme gets. PRD h2.5 allows "not supported" or "cannot determine";
   this changeset uses the documented floor message (see bug_analysis.md, BUG-002).
4. **README line 77** (`OK — 263 tests, 0 skipped`, dated 2026-12-18) is a hand-maintained count — `tests/run_matrix.py`
   and `tests/test_release.py` do not generate or pin it. Adding tests in T1-T3 makes it stale → P1.M1.T4.S2 updates it
   from an actual run only.
5. **Out of PRD scope (recommend a follow-up):** the adapter's dispatcher-failure remedy in `scripts/bind-repeat.sh`
   (`undo it with: tmux unbind-key -q -T '$TABLE' '$KEY'`; pinned by `tests/test_dispatcher.py:45-47`) prints the
   key un-escaped, so for `;` it pastes as the same silent no-op as BUG-003. The PRD names only the README recipe.
