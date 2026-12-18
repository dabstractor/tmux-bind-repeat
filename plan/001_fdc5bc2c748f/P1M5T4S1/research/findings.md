# README consistency findings — P1.M5.T4.S1 research run

Verdict: `README_CONSISTENCY_FAIL (6 fail, 4 warn)`

| Level | Check | Finding |
| --- | --- | --- |
| FAIL | vocabulary | stale or pre-release wording: L31 "After release, install with the user's normal TPM install ch" |
| ok | diagnostics | both scripts print the tmux-bind-repeat: prefix through printf (fail/gate_fail) and die |
| ok | diagnostics | 13 quoted `tmux-bind-repeat:` messages verified against bind_repeat.tmux / scripts/bind-repeat.sh |
| ok | options | @_bind_repeat_alias: Public interface states 'server' |
| ok | options | @_bind_repeat_slot: Public interface states 'server' |
| ok | options | @_bind_repeat_sourcing: Public interface states 'server' |
| ok | options | @bind-repeat-file: Public interface states 'global session' |
| ok | options | @bind-repeat-ready: Public interface states 'server' |
| ok | options | code scopes agree: @bind-repeat-file read with show-options -gv (global session); @bind-repeat-ready set with set-option -s (server) |
| ok | matrix | 3.8a: README pass row matches the report |
| ok | matrix | rejected list == report fail rows |
| ok | version floor | README quotes the gate message with the real MIN_SUPPORTED (3.8) |
| ok | overview | overview names 'TPM' (both loading recipes and the file option) |
| FAIL | overview | overview names 'run-shell' (both loading recipes and the file option) |
| FAIL | overview | overview names '@bind-repeat-file' (both loading recipes and the file option) |
| FAIL | version floor | Development names shellcheck as a suite prerequisite (tests/test_release.py fails the gate without it) |
| FAIL | version floor | Development section does not name tmux 3.8a |
| WARN | version floor | L21 states the floor without the verified version nearby: 'Target tmux 3.8+ on Unix with `/bin/sh`; support for earlier releases must be de' |
| WARN | version floor | L211 states the floor without the verified version nearby: 'Run the test suite against tmux 3.8+ on `PATH`. Every test runs its own isolated' |
| ok | proven claims | tests/test_input.py::test_try_it_three_adjustments_not_four_then_direction_and_step_changes |
| ok | proven claims | tests/test_input.py::test_prefix_a_b_d_a_then_prefix_d_entry_once_member_repeat_nonmember_delivered_once |
| ok | proven claims | tests/test_input.py::test_same_script_with_a_user_owned_root_leader_and_prefix_none |
| ok | proven claims | tests/test_input.py::test_native_prefix_during_a_group_does_not_re_enter |
| ok | proven claims | tests/test_input.py::test_root_leader_during_a_group_re_enters |
| ok | proven claims | tests/test_input.py::test_read_only_client_shows_the_error_and_recovers_on_the_next_key |
| ok | proven claims | tests/test_input.py::test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit |
| ok | proven claims | tests/test_input.py::test_neither_the_load_nor_the_hot_path_writes_an_option |
| ok | proven claims | tests/test_fixtures.py::test_inline_declarations_fail_on_a_fresh_server_and_pass_on_reload |
| FAIL | proven claims | Try-it presses prefix + M-Up (layout-repeat) but no real-client test proves layout selection: mark it 'expected, untested on tmux 3.8a' or drop the sentence |
| ok | headings | 13 ## headings in blueprint order |
| ok | pinned recipes | "set -g @plugin 'dabstractor/tmux-bind-repeat'" |
| ok | pinned recipes | 'set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"' |
| ok | pinned recipes | "run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'" |
| ok | pinned recipes | 'source-file ~/.config/tmux/repeat-keys.conf' |
| ok | pinned recipes | '## Installation' |
| ok | pinned recipes | 'Choose **one** file-loading method, not both' |
| ok | pinned recipes | 'tmux 3.8' |
| ok | pinned recipes | every PRD tmux block is byte-identical in README |
| ok | live | show-options -sv @bind-repeat-ready after the run-shell load: '1' |
| ok | live | show-options -s lists the ownership records and readiness:  |
| WARN | live | show-options -g does not show server options: README must point at -s/-sv for these |
| ok | live | show-options -s command-alias shows exactly one bind-repeat entry:  |
| WARN | live | README "fresh server first free slot is 6" claim: slot here is '6' |
| ok | live | tmux show-options -v repeat-time: rc=0  |
| ok | live | tmux show-options -v initial-repeat-time: rc=0  |
| ok | live | tmux list-keys -T prefix Left: rc=0  |
| ok | live | tmux unbind-key -q -T resize-repeat Nope: rc=0  |
| ok | live | tmux set-option -su @no_such_br_option: rc=0  |
| ok | live | tmux set-option -gu @bind-repeat-file: rc=0  |
| ok | live | tmux run-shell -b true: rc=0  |
| ok | live | tmux unbind-key -T <missing table> <KEY> (no -q) answers with an error: rc=1 |
| ok | live | source-file of the README declarations block on the loaded server:  |
| ok | live | list-keys -T prefix Left shows the documented dispatcher: bind-key  -T prefix Left switch-client -T resize-repeat \; send-keys -K \; refresh-client |
| ok | live | list-keys -T resize-repeat Left shows the command: bind-key -r -T resize-repeat Left resize-pane -L 2 |
| ok | live | entry point outside a server prints the README-quoted message, rc 1: tmux-bind-repeat: no tmux server context (TMUX is unset); load this file with TPM or run-s |
| ok | live | python3 -B tests/run_matrix.py --dry-run |
| ok | scope | PRD.md, SPEC.md, bind_repeat.tmux, scripts/, tests/ are unmodified |
