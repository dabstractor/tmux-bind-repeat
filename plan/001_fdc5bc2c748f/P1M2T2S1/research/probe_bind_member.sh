#!/bin/sh
# Probe: the member binding on a PRIVATE tmux 3.8a server (no user config, no client).
# Teardown without a kill command: the only pane blocks on a FIFO; releasing it ends the last
# session and the server exits by itself (exit-empty on).
D=$(mktemp -d /tmp/brm2XXXX); S="$D/s.sock"; export HOME="$D" TMUX_TMPDIR="$D"; unset TMUX TMUX_PANE
mkfifo "$D/fifo"
tmux -S "$S" -f /dev/null new-session -d -s brm2 -x 80 -y 24 "set -g default-shell /bin/sh; cat $D/fifo" 2>&1
T() { tmux -N -S "$S" "$@"; }
echo "--- 1. two-command COMMAND (argv kept as ONE element)"
T bind-key -r -T alpha -- Left 'set-option -ag @trace A; display-message hi'; echo "exit=$?"
T list-keys -1 -T alpha Left; echo "exit=$?"
echo "--- 2. trailing separator COMMAND"
T bind-key -r -T alpha -- Down 'resize-pane -D;'; echo "exit=$?"
T list-keys -1 -T alpha Down
T bind-key -r -T alpha -- Up 'resize-pane -U ;'; echo "exit=$?"
T list-keys -1 -T alpha Up
echo "--- 3. unrelated entry in the same table, then re-run replaces"
T bind-key -T alpha -- X display-message unrelated
T list-keys -T alpha
T bind-key -r -T alpha -- Left 'set-option -ag @trace B'; echo "exit=$?"
T list-keys -T alpha
echo "--- 4. literal ';' key via \\; and a dash-leading key"
T bind-key -r -T alpha -- '\;' 'display-message semi'; echo "exit=$?"
T list-keys -1 -T alpha '\;'; echo "exit=$?"
T bind-key -r -T alpha -- -X 'display-message dash' 2>&1; echo "exit=$?"
T list-keys -1 -T alpha -X; echo "exit=$?"
echo "--- 5. failure shapes: what tmux prints (exit + stderr)"
T bind-key -r -T alpha -- NoSuchKey-xyz 'display-message x' >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
T bind-key -r -T 'bad table' -- Q 'display-message x' >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
T bind-key -r -T alpha -- Left >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
T bind-key -r -T alpha -- 'C-Nope' 'display-message x' >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
echo "--- 6. list-keys -1 exact bytes (od of the Left line)"
T list-keys -1 -T alpha Left | od -c | head -6
echo "--- 7. key-table option and entry count on this server"
T show-options -gv key-table
T list-keys -T alpha | wc -l
echo "--- 8. verification probe misses / hits"
T list-keys -1 -T alpha NoSuchKey >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
T list-keys -1 -T beta Left >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
echo "--- 9. C-x style key and M-Up"
T bind-key -r -T alpha -- C-x 'display-message cx'; T list-keys -1 -T alpha C-x
T bind-key -r -T alpha -- M-Up 'display-message mup'; T list-keys -1 -T alpha M-Up
echo > "$D/fifo"; sleep 0.5; [ -S "$S" ] && echo "socket still present" || echo "socket gone"
rm -rf "$D"
