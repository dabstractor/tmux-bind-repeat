#!/bin/sh
# Probe: the member binding on a PRIVATE tmux 3.8a server (no user config, no client).
# Teardown without a kill command: the only pane blocks on a FIFO; releasing it ends the last
# session and the server exits by itself (exit-empty on).
D=$(mktemp -d /tmp/brm2XXXX); S="$D/s.sock"; export HOME="$D" TMUX_TMPDIR="$D"; unset TMUX TMUX_PANE
mkfifo "$D/fifo"
tmux -S "$S" -f /dev/null new-session -d -s brm2 -x 80 -y 24 "set -g default-shell /bin/sh; cat $D/fifo" 2>&1
T() { tmux -N -S "$S" "$@"; }
echo "--- A. lone ; COMMAND / leading ; / escaped \; as the whole COMMAND"
echo "--- 2. trailing separator COMMAND"
T bind-key -r -T alpha -- Left ";"; echo "exit=$?"; T list-keys -1 -T alpha Left; echo "list exit=$?"
T bind-key -r -T alpha -- Right ";display-message hi"; echo "exit=$?"; T list-keys -1 -T alpha Right
T bind-key -r -T alpha -- Down "\;"; echo "exit=$?"; T list-keys -1 -T alpha Down
T bind-key -r -T alpha -- Up "resize-pane -L 3;;display-message two"; echo "exit=$?"; T list-keys -1 -T alpha Up
echo "--- 3. unrelated entry in the same table, then re-run replaces"
T bind-key -T alpha -- X display-message unrelated
T list-keys -T alpha
T bind-key -r -T alpha -- Left 'set-option -ag @trace B'; echo "exit=$?"
T list-keys -T alpha
echo "--- 4. literal ';' key via \\; and a dash-leading key"
T bind-key -r -T alpha -- '\;' 'display-message semi'; echo "exit=$?"
T list-keys -1 -T alpha '\;'; echo "exit=$?"
T bind-key -r -T alpha -- -X 'display-message dash' 2>&1; echo "exit=$?"
T list-keys -1 -T alpha -- -X; echo "exit=$?"; T bind-key -r -T alpha -- - "display-message dashonly"; echo "bind exit=$?"; T list-keys -1 -T alpha -- -; echo "list exit=$?"
echo "--- 5. failure shapes: what tmux prints (exit + stderr)"
T bind-key -r -T alpha -- NoSuchKey-xyz 'display-message x' >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
T bind-key -r -T 'bad table' -- Q 'display-message x' >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
T bind-key -r -T alpha -- Left >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
T bind-key -r -T alpha -- 'C-Nope' 'display-message x' >"$D/o" 2>"$D/e"; echo "exit=$? out=$(cat "$D/o") err=$(cat "$D/e")"
echo "--- Z. full -1 listing"
T list-keys -1 -T alpha
echo > "$D/fifo"; sleep 0.5; rm -rf "$D"
