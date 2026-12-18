#!/bin/sh
# Probe 2: ownership-record scope, unset-user-option output, empty-array construction. Private server only.
D=$(mktemp -d) && S="$D/p.sock" && mkdir -p "$D/home"
printf 'set -g default-shell /bin/sh\n' >"$D/conf"
env -u TMUX -u TMUX_PANE HOME="$D/home" tmux -S "$S" -f "$D/conf" new-session -d -s p 'sleep 30' || exit 1
T() { env -u TMUX -u TMUX_PANE HOME="$D/home" tmux -N -S "$S" "$@"; }
echo "== A server-scoped user option"; T set -s '@_bind_repeat_alias' 'bind-repeat=run-shell x'; echo "set rc=$?"
echo "A1 -sv:";   T show-options -sv '@_bind_repeat_alias'; echo "rc=$?"
echo "A2 -gv:";   T show-options -gv '@_bind_repeat_alias'; echo "rc=$?"
echo "A3 -v (session scope):"; T show-options -v '@_bind_repeat_alias'; echo "rc=$?"
echo "== B unset user option, server scope"; T set -s -u '@_bind_repeat_slot'; T show-options -sv '@_bind_repeat_slot'; echo "rc=$?"
echo "== C empty-valued user option, server scope"; T set -s '@_bind_repeat_slot' ''; T show-options -sv '@_bind_repeat_slot'; echo "rc=$?"
echo "== D record value with spaces/quotes roundtrip via -sv"; V='bind-repeat=run-shell -E "sh /p a/h.sh s#{q:1}"'; T set -s '@_bind_repeat_alias' "$V"; [ "$(T show-options -sv '@_bind_repeat_alias')" = "$V" ] && echo same || echo DIFFERENT
echo "== E unset every default index -> empty?"; for n in 0 1 2 3 4 5; do T set -s -u "command-alias[$n]"; done; T show-options -s command-alias; echo "rc=$? (listing above; empty = no lines)"
echo "== E2 set -s -u command-alias alone after that"; T set -s 'command-alias[2]' 'q=x'; T set -s -u command-alias; T show-options -s command-alias; echo "rc=$?"
echo "== F set only [0] -> listing"; T set -s -u 'command-alias[0]' 2>/dev/null; T set -s 'command-alias[0]' 'z=x'; T show-options -s command-alias
echo "== G listing when a value contains ] and newline-ish chars"; T set -s 'command-alias[4]' 'a]=display-message ] [2]'; T show-options -s command-alias
echo "== H -sv absent index vs empty value: both empty?"; T set -s -u 'command-alias[9]'; printf '[9]('; T show-options -sv 'command-alias[9]'; printf ')(' ; T set -s 'command-alias[9]' ''; T show-options -sv 'command-alias[9]'; echo ')'
echo "== I case sensitivity of alias names"; T set -s 'command-alias[7]' 'Bind-Repeat=display-message CAP'; T Bind-Repeat; echo "rc=$?"
echo "== J shellcheck on the for-loop idiom"; printf '#!/bin/sh\nl="1 3 5"\nfor n in $l; do printf "%%s\\n" "$n"; done\ni=$(printf "%%s\\n" "$l" | LC_ALL=C sed -nE "s/^command-alias\\\\[([0-9]+)\\\\] .*/\\\\1/p" | tr "\\n" " ")\n' >"$D/x.sh"; shellcheck "$D/x.sh" && echo "shellcheck clean"; sh "$D/x.sh"
T kill-session -t p; rm -rf "$D"; echo "== done"
