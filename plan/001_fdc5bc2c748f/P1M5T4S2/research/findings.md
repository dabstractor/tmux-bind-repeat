# Cross-link findings — P1.M5.T4.S2 research run

Verdict: `DOCLINK_OK (45 links: 22 anchor, 13 relative, 8 external, 2 definitions; 25 ok, 1 warn)`

| Level | Check | Finding |
| --- | --- | --- |
| ok | selftest | 7 slug vectors; broken fixture 3 FAIL; clean fixture 0 FAIL |
| ok | headings | README.md: 14 ATX headings, 13 H2, no fence-comment slug |
| ok | headings | CHANGELOG.md: 6 ATX headings, 2 H2, no fence-comment slug |
| ok | headings | PRD.md: 9 ATX headings, 7 H2, no fence-comment slug |
| ok | headings | SPEC.md: 11 ATX headings, 9 H2, no fence-comment slug |
| ok | links | README.md: 16 anchor + 7 relative + 3 external; all resolve |
| ok | links | CHANGELOG.md: 0 anchor + 1 relative + 4 external; all resolve |
| ok | links | PRD.md: 0 anchor + 3 relative + 1 external; all resolve |
| ok | links | SPEC.md: 6 anchor + 2 relative + 0 external; all resolve |
| INFO | links | 5 unique / 10 total external URLs counted, not fetched (offline check) |
| ok | readme→spec | SPEC.md#standalone-implementation-checklist -> /home/dustin/.config/tmux/plugins/tmux-bind-repeat/SPEC.md resolves |
| ok | refs | 2 uses / 2 definitions |
| ok | prose-xref | "(README, Removal and uninstall)" names a README heading |
| ok | xdoc-version | README names the verified version 3.8a |
| ok | xdoc-version | README no longer says "3.7 and older are unsupported" |
| ok | xdoc-version | README says "3.8 and older are unsupported" |
| ok | xdoc-version | README carries the 263-test count |
| ok | xdoc-version | CHANGELOG names the verified version 3.8a |
| ok | xdoc-version | CHANGELOG no longer says "3.7 and older are unsupported" |
| ok | xdoc-version | CHANGELOG says "3.8 and older are unsupported" |
| ok | xdoc-version | CHANGELOG carries the 263-test count |
| ok | xdoc-version | CHANGELOG rejected versions == matrix fail rows (3.6a, 3.6b, 3.7c, 3.8) |
| ok | drift-quotes | 14 quotes verified at their PRD.md/SPEC.md lines; 9 cited test names found in tests/ |
| ok | scope | PRD.md, SPEC.md unmodified |
| ok | scope | outside plan/: M CHANGELOG.md |
| WARN | scope | __pycache__ present: /home/dustin/.config/tmux/plugins/tmux-bind-repeat/plan/001_fdc5bc2c748f/P1M3T3S3/research/__pycache__ |
