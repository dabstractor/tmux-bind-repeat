#!/bin/sh
# tmux-bind-repeat entry point: a /bin/sh program run by TPM or by run-shell '<plugin>/bind_repeat.tmux'.
# Never source-file it (tmux would parse it as configuration) and never run it outside a tmux server.
# Step 1 (P1.M3.T1.S1): resolve the plugin directory and the invoking server; fail closed without one.
set -u

TMUX_BIN=tmux   # looked up on PATH at call time, like the adapter the alias runs; every call goes through t()

fail() {
    # fail PROBLEM -> one "tmux-bind-repeat: PROBLEM" line on stderr, exit 1. Nothing has been bound or set.
    printf 'tmux-bind-repeat: %s\n' "$1" >&2
    exit 1
}

# The plugin directory is the physical directory of this executable: not $PWD, $HOME or a TPM default.
PLUGIN_DIR=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P) || \
    fail "cannot resolve the plugin directory from '$0' (keep bind_repeat.tmux next to scripts/)"
[ -f "$PLUGIN_DIR/scripts/bind-repeat.sh" ] || \
    fail "plugin directory '$PLUGIN_DIR' has no scripts/bind-repeat.sh; keep the checkout together and load it by its own path"

# tmux exports TMUX=SOCKET,PID,COUNT to run-shell jobs, which is where TPM and run-shell both run this file.
# The unset check comes first: under set -u, expanding ${TMUX%%,*} on an unset TMUX would die with a
# shell diagnostic instead of the fail() line.
case ${TMUX-} in
    '') fail "no tmux server context (TMUX is unset); load this file with TPM or run-shell" ;;
esac
SOCKET=${TMUX%%,*}
after1=${TMUX#*,}      # PID,COUNT  (equals TMUX when there is no comma)
pid=${after1%%,*}
after2=${after1#*,}    # COUNT      (equals after1 when there is only one comma)
count=${after2%%,*}
after3=${after2#*,}   # nothing    (equals after2 when there are exactly two commas)
if [ -z "$SOCKET" ] || [ "$after1" = "$TMUX" ] || [ -z "$pid" ] || [ "$after2" = "$after1" ] || \
    [ -z "$count" ] || [ "$after3" != "$after2" ]; then
    fail "no tmux server context (TMUX is malformed); load this file with TPM or run-shell"
fi

t() {
    # t COMMAND ARGS... -> every server call names the invoking socket explicitly; never a default server
    "$TMUX_BIN" -N -S "$SOCKET" "$@"
}

# P1.M3.T1.S2: version floor and capability gate go here (use t for every server call).
