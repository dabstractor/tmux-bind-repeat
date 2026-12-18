#!/bin/sh
# Probe: readiness option + command-list write on a throwaway tmux server (never the user's).
D=$(mktemp -d); printf 'set -g default-shell /bin/sh\n' > "$D/c"
export HOME="$D"; unset TMUX TMUX_PANE
T() { tmux -N -S "$D/s" "$@"; }
tmux -S "$D/s" -f "$D/c" new-session -d -s p 'sleep 60'
V='bind-repeat=run-shell -E "sh /x/h.sh s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"'
echo "tmux $(tmux -V | cut -d' ' -f2)"
T set-option -s -u 'command-alias[7]' 2>&1; echo "P1 unset free index rc=$?"
T set-option -s -u @bind-repeat-ready 2>&1; echo "P2 unset never-set ready rc=$?"
T set-option -s 'command-alias[7]' "$V" ';' set-option -s @_bind_repeat_alias "$V" ';' set-option -s @_bind_repeat_slot 7 ';' set-option -s @bind-repeat-ready 1 2>&1; echo "P3 list rc=$?"
T show-options -sv @bind-repeat-ready; T show-options -sv @_bind_repeat_slot; T show-options -sv 'command-alias[7]'
echo "P4 list with a failing middle command:"
T set-option -s 'command-alias[8]' "$V" ';' set-option -s no-such-option X ';' set-option -s @after 1 2>&1; echo "P4 rc=$?"
T show-options -sv 'command-alias[8]' 2>&1; echo "P4 alias[8] rc=$?"; T show-options -sv @after 2>&1; echo "P4 @after rc=$?"
T set-option -s -u @bind-repeat-ready 2>&1; echo "P5 unset set ready rc=$?"; T show-options -sv @bind-repeat-ready 2>&1; echo "P5 read rc=$?"
echo "P6 two background jobs, each scan-then-list at the lowest free slot (after reset):"
T set-option -s -u 'command-alias[7]' ';' set-option -s -u 'command-alias[8]' ';' set-option -s -u @_bind_repeat_alias ';' set-option -s -u @_bind_repeat_slot ';' set-option -s -u @bind-repeat-ready ';' set-option -s -u @after
for i in 1 2 3 4; do
  for j in 1 2 3; do
    T run-shell -b "n=\$(tmux -N -S '$D/s' show-options -s command-alias | grep -c 'bind-repeat='); tmux -N -S '$D/s' set-option -s 'command-alias[9]' '$V' ';' set-option -s @_bind_repeat_alias '$V' ';' set-option -s @bind-repeat-ready 1" >/dev/null
  done
  T run-shell 'true'   # synchronous job: the queue drains the background jobs first? (observes whether it waits)
  T wait-for -S done  # no-op
done
T run-shell 'sleep 1'  # give the 12 jobs time to finish (probe only)
echo "entries named bind-repeat: $(T show-options -s command-alias | grep -c 'bind-repeat=')"; T show-options -sv @bind-repeat-ready
tmux -S "$D/s" kill-server 2>/dev/null; rm -rf "$D"
