#!/bin/sh
# Probe: show-options on the command-alias array (tmux 3.8a, private server). Read/write only the private server.
D=$(mktemp -d) && S="$D/p.sock" && mkdir -p "$D/home"
CONF="$D/conf"; printf 'set -g default-shell /bin/sh\n' >"$CONF"
env -u TMUX -u TMUX_PANE HOME="$D/home" tmux -S "$S" -f "$CONF" new-session -d -s p 'sleep 30' || exit 1   # the one spawn: no -N
T() { env -u TMUX -u TMUX_PANE HOME="$D/home" tmux -N -S "$S" "$@"; }
echo "== 1 fresh listing"; T show-options -s command-alias; echo "rc=$?"
echo "== 2 -sv of a default index"; T show-options -sv 'command-alias[0]'; echo "rc=$?"
echo "== 3 -sv of an absent index"; T show-options -sv 'command-alias[77]'; echo "rc=$?"
echo "== 4 unset user option via -gv"; T show-options -gv '@_bind_repeat_alias'; echo "rc=$?"
echo "== 5 set empty user option via -gv"; T set -s '@_bind_repeat_alias' ''; T show-options -gv '@_bind_repeat_alias'; echo "rc=$?"
echo "== 6 clear all aliases"; T set -s -u command-alias; T show-options -s command-alias; echo "rc=$?"
T set -s 'command-alias[1]' 'foo=display-message one'; T set -s 'command-alias[3]' 'bar=display-message three'
T set -s 'command-alias[5]' 'bind-repeat=display-message nope'
echo "== 7 sparse listing [1],[3],[5]"; T show-options -s command-alias; echo "rc=$?"
echo "== 8 raw [5]"; T show-options -sv 'command-alias[5]'; echo "rc=$?"
V='bind-repeat=run-shell -E "sh /p a/h.sh s#{q:socket_path}"'; T set -s 'command-alias[5]' "$V"
echo "== 9 listing with inner quotes"; T show-options -s command-alias | grep 5
echo "== 10 raw equals input?"; [ "$(T show-options -sv 'command-alias[5]')" = "$V" ] && echo yes || echo no
T set -s '@_bind_repeat_alias' "$V"; echo "== 11 record via -gv roundtrip"; [ "$(T show-options -gv '@_bind_repeat_alias')" = "$V" ] && echo yes || echo no
T set -s 'command-alias[7]' 'bind-repeat=display-message second'
echo "== 12 duplicate name: which wins"; T bind-repeat
echo "== 13 unset one index"; T set -s -u 'command-alias[7]'; T show-options -s command-alias | grep -c 7
echo "== 14 -u on absent index"; T set -s -u 'command-alias[77]'; echo "rc=$?"
echo "== 15 index 0 settable?"; T set -s 'command-alias[0]' 'z=display-message'; T show-options -s command-alias | head -1
echo "== 16 empty value"; T set -s 'command-alias[9]' ''; T show-options -s command-alias | grep 9; T show-options -sv 'command-alias[9]'; echo "rc=$?"
echo "== 17 sed extraction"; T show-options -s command-alias | LC_ALL=C sed -nE 's/^command-alias\[([0-9]+)\] .*/\1/p' | tr '\n' ' '; echo
T kill-session -t p; rm -rf "$D"; echo "== done"
