#!/bin/sh
# P1.M2.T2.S3 research probe: native reload/replacement/collision semantics on a private tmux server.
# S2 (bind_dispatcher) is not in scripts/bind-repeat.sh yet, so pair() runs exactly the five adapter calls by hand.
set -u
D=$(mktemp -d /tmp/brs3XXXX); S=$D/s.sock; S2=$D/two.sock
T() { tmux -N -S "$S" "$@"; }
T2() { tmux -N -S "$S2" "$@"; }
pair() { # pair KEY TABLE COMMAND — the five adapter calls (probe, member, member proof, dispatcher, dispatcher proof)
  T show-options -gv key-table >/dev/null &&
  T bind-key -r -T "$2" -- "$1" "$3" &&
  T list-keys -1 -T "$2" -- "$1" >/dev/null &&
  T bind-key -T prefix -- "$1" switch-client -T "$2" '\;' send-keys -K '\;' refresh-client &&
  T list-keys -1 -T prefix -- "$1" >/dev/null
}
snap() { # snapshot in brharness order: keys, aliases, options; plus hooks
  { echo '# list-keys'; T list-keys; echo '# show-options -s command-alias'; T show-options -s command-alias
    echo '# show-options -g'; T show-options -g; echo '# show-hooks -g'; T show-hooks -g; }
}
tmux -S "$S" -f /dev/null new-session -d -s t -x 80 -y 24 'sleep 120'
echo "## 1. bare server: tables and line counts"
T list-keys | sed -E 's/^(bind-key +-T [^ ]+) .*/\1/' | sort | uniq -c
echo "## 1b. bare prefix table keys (bound by default):"
T list-keys -T prefix | awk '{print $4}' | tr '\n' ' '; echo
echo "## 1c. bare root table keys:"; T list-keys -T root | awk '{print $4}' | tr '\n' ' '; echo
echo "## 1d. bare aliases / options / hooks (first 6 lines each):"
T show-options -s command-alias | head -6; echo "--"; T show-options -g | head -6; echo "--"; T show-hooks -g | head -6
echo "## 2. unrelated state: alias, root binding, prefix binding, option, hook"
T set -s -a my-alias 'display-message alias-ok'; T bind-key -T root -- F9 display-message root-F9
T bind-key -T prefix -- y display-message user-y; T set -g status-left 'u'; T set-hook -g after-select-pane 'display-message hook'
snap > "$D/before"
echo "## 3. declare three unbound keys (A alpha, B alpha, C beta)"
pair A alpha 'set-option -ag @trace A'; pair B alpha 'set-option -ag @trace B'; pair C beta 'set-option -ag @trace C'
snap > "$D/after1"
echo "removed:"; diff "$D/before" "$D/after1" | grep '^<' ; echo "added:"; diff "$D/before" "$D/after1" | grep '^>'
echo "## 4. re-declare unchanged x3 -> identical?"
pair A alpha 'set-option -ag @trace A'; pair B alpha 'set-option -ag @trace B'; pair C beta 'set-option -ag @trace C'
pair A alpha 'set-option -ag @trace A'; pair B alpha 'set-option -ag @trace B'; pair C beta 'set-option -ag @trace C'
pair A alpha 'set-option -ag @trace A'; pair B alpha 'set-option -ag @trace B'; pair C beta 'set-option -ag @trace C'
snap > "$D/after3"; cmp "$D/after1" "$D/after3" && echo "after1 == after3 (byte-identical)"
echo "## 5. change COMMAND of B -> diff vs after1"
pair B alpha 'set-option -ag @trace B2'; snap > "$D/after4"
echo "removed:"; diff "$D/after1" "$D/after4" | grep '^<'; echo "added:"; diff "$D/after1" "$D/after4" | grep '^>'
echo "## 6. key X in alpha then beta -> prefix X -> beta, 'alpha X' remains"
pair X alpha 'set-option -ag @trace X'; snap > "$D/after5"
pair X beta 'set-option -ag @trace X'; snap > "$D/after6"
echo "removed:"; diff "$D/after5" "$D/after6" | grep '^<'; echo "added:"; diff "$D/after5" "$D/after6" | grep '^>'
echo "prefix X: $(T list-keys -1 -T prefix -- X)"; echo "alpha X:  $(T list-keys -1 -T alpha -- X)"; echo "beta X:   $(T list-keys -1 -T beta -- X)"
echo "## 7. explicit later user binds win until re-declared"
T bind-key -T prefix -- A display-message mine; T bind-key -r -T alpha -- A display-message also-mine; T bind-key -T root -- A display-message root-A
echo "prefix A: $(T list-keys -1 -T prefix -- A)"; echo "alpha A:  $(T list-keys -1 -T alpha -- A)"
pair A alpha 'set-option -ag @trace A'
echo "after re-declare prefix A: $(T list-keys -1 -T prefix -- A)"; echo "after re-declare alpha A:  $(T list-keys -1 -T alpha -- A)"; echo "root A (untouched): $(T list-keys -1 -T root -- A)"
echo "## 8. user's PRIOR binding for the declared key is replaced; neighbouring key untouched"
T bind-key -T prefix -- z display-message old-z; T bind-key -T alpha -- z display-message old-z-member; T bind-key -T prefix -- w display-message user-w
snap > "$D/before8"; pair z alpha 'set-option -ag @trace Z'; snap > "$D/after8"
echo "removed:"; diff "$D/before8" "$D/after8" | grep '^<'; echo "added:"; diff "$D/before8" "$D/after8" | grep '^>'
echo "prefix w: $(T list-keys -1 -T prefix -- w)"
echo "## 9. cold start on a second server vs the reloaded server (keys section only, then whole snapshot)"
tmux -S "$S2" -f /dev/null new-session -d -s t -x 80 -y 24 'sleep 120'
T2 set -s -a my-alias 'display-message alias-ok'; T2 bind-key -T root -- F9 display-message root-F9; T2 bind-key -T prefix -- y display-message user-y
T2 set -g status-left 'u'; T2 set-hook -g after-select-pane 'display-message hook'
T2 list-keys > "$D/keys-cold"; T list-keys > "$D/keys-reloaded"
cmp "$D/keys-cold" "$D/keys-reloaded" || { echo "keys differ:"; diff "$D/keys-cold" "$D/keys-reloaded"; }
# replay the exact same final declarations on the cold server: one pass each
pair2() { T2 bind-key -r -T "$2" -- "$1" "$3" && T2 bind-key -T prefix -- "$1" switch-client -T "$2" '\;' send-keys -K '\;' refresh-client; }
pair2 A alpha 'set-option -ag @trace A'; pair2 B alpha 'set-option -ag @trace B2'; pair2 C beta 'set-option -ag @trace C'
pair2 X beta 'set-option -ag @trace X'; pair2 z alpha 'set-option -ag @trace Z'
T2 bind-key -r -T alpha -- X 'set-option -ag @trace X'   # the old member left by the move
{ echo '# list-keys'; T2 list-keys; echo '# show-options -s command-alias'; T2 show-options -s command-alias
  echo '# show-options -g'; T2 show-options -g; echo '# show-hooks -g'; T2 show-hooks -g; } > "$D/cold"
# reload-equivalent state on server 1 (after the user's A binds were re-declared)
snap > "$D/final1"; cmp "$D/cold" "$D/final1" && echo "cold == reloaded (whole snapshot incl. aliases/options/hooks)" || diff "$D/cold" "$D/final1"
echo "## 10. unbind-key -q exit codes: present / absent"
T unbind-key -q -T no-such-table -- NoKey; echo "absent table+key -> $?"; T unbind-key -q -T alpha -- z; echo "present -> $?"
echo "## 11. flag column padding: -r vs none"; T list-keys -1 -T alpha -- A; T list-keys -1 -T prefix -- A | cut -c1-30
echo "## 12. version: $(tmux -V)"
T kill-session -t t; T2 kill-session -t t; sleep 0.3; rm -rf "$D"
