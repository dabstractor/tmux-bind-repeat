#!/bin/sh
# P1.M2.T2.S3 follow-up probe: alias syntax, absent keys, list-keys formats, hooks. Private server only.
set -u
D=$(mktemp -d /tmp/brs3XXXX); S=$D/s.sock
T() { tmux -N -S "$S" "$@"; }
tmux -S "$S" -f /dev/null new-session -d -s t -x 80 -y 24 'sleep 120'
echo "## alias"; T set-option -s -a command-alias 'my-alias=display-message alias-ok'; echo "exit=$?"
T show-options -s command-alias | grep -n 'my-alias'; echo "count: $(T show-options -s command-alias | wc -l)"
echo "## absent"; for k in a b e X A; do T list-keys -1 -T prefix -- $k >/dev/null 2>$D/err; echo "$k -> $? $(cat $D/err)"; done
echo "## pair"; T bind-key -r -T alpha -- a 'set-option -ag @trace A' && T bind-key -T prefix -- a switch-client -T alpha '\;' send-keys -K '\;' refresh-client
echo "## -1 all tables"; T list-keys -1 | grep -n -- ' alpha \| switch-client'; echo "count: $(T list-keys -1 | wc -l)"
echo "## padded"; T list-keys | grep -- ' alpha \| switch-client' | sed -n l
T bind-key -r -T a-very-long-table-name-1234567890 -- Q 'display-message x'
echo "## long table padded"; T list-keys | grep 'a-very-long' | sed -n l; T list-keys -1 | grep 'a-very-long'
echo "## hooks"; T set-hook -g after-select-pane 'display-message hook'; T show-hooks -g | grep 'after-select-pane'
echo "## S2 landed?"; tail -1 scripts/bind-repeat.sh | cut -c1-90; ls tests/test_dispatcher.py 2>&1 | head -1
echo "## test_member"; grep -n '^class \|^from \|^import \|    def ' tests/test_member.py | head -24
tmux -N -S "$S" kill-session -t t; sleep 0.3; rm -rf "$D"
