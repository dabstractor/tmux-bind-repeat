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

# P1.M3.T1.S2: version floor and capability gate. Nothing is bound or set until every check has passed.
MIN_SUPPORTED='3.8'   # compared as the integer tuple (3, 8), never as a float or a string: 3.10 > 3.8

gate_fail() {
    # gate_fail PROBLEM -> the "tmux-bind-repeat: PROBLEM" line on stderr (run-shell shows it) and the same text in
    # the tmux message line (TPM discards stderr). Nothing has been bound or set. -l keeps '#' literal.
    t display-message -l "tmux-bind-repeat: $1" || :
    fail "$1"
}

check_capabilities() {
    # Context-free and read-only: a server that cannot answer is refused here, before any set-option or bind-key.
    gate_version=$(t -V) || gate_version=''   # "tmux 3.8a"; -V never contacts the server, -N -S are harmless
    gate_reported=${gate_version#tmux }        # what the user saw from tmux -V, e.g. 3.8a or next-3.9
    gate_major=$(printf '%s\n' "$gate_version" | LC_ALL=C sed -E 's/^[^0-9]*([0-9]+)\..*$/\1/')
    gate_minor=$(printf '%s\n' "$gate_version" | LC_ALL=C sed -E 's/^[^0-9]*[0-9]+\.([0-9]+).*$/\1/')
    if ! { [ "${gate_major:-x}" -ge 0 ] 2>/dev/null && [ "${gate_minor:-x}" -ge 0 ] 2>/dev/null; }; then
        gate_fail "cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required"
    fi
    min_major=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^([0-9]+)\..*$/\1/')
    min_minor=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+)$/\1/')
    if ! { [ "$gate_major" -gt "$min_major" ] || { [ "$gate_major" -eq "$min_major" ] && [ "$gate_minor" -ge "$min_minor" ]; }; }; then
        gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
    fi

    # The alias is a command-alias[] array entry whose value runs a shell job with #{q:}-escaped placeholders.
    t show-options -s command-alias >/dev/null || \
        gate_fail "tmux $gate_reported has no 'command-alias' array option; tmux >= $MIN_SUPPORTED is required"
    gate_q=$(t display-message -p '#{q:pid}') || gate_q=''   # an unknown modifier expands to nothing
    [ -n "$gate_q" ] || \
        gate_fail "tmux $gate_reported does not know the #{q:} shell escape; tmux >= $MIN_SUPPORTED is required"
    # run-shell ARGUMENT ... expands #{1} and its exit status becomes the client's; #{q:N} is the sh-escaped argument.
    t run-shell 'test "#{1}" = x' x >/dev/null || \
        gate_fail "tmux $gate_reported does not pass arguments to run-shell; tmux >= $MIN_SUPPORTED is required"
    [ "$(t run-shell -E 'printf %s "#{q:1}"' 'a b')" = 'a\ b' ] || \
        gate_fail "tmux $gate_reported does not accept run-shell -E with escaped arguments; tmux >= $MIN_SUPPORTED is required"
}

check_capabilities

# P1.M3.T2.S1: scan and classify the server's command-alias array against our ownership record. Read-only.
scan_alias() {
    # Sets, for the slot logic that follows:
    #   ALIAS_STATE   none | owned | foreign | ambiguous
    #   ALIAS_INDEX   the lowest array index whose alias name is exactly "bind-repeat" ('' when none)
    #   ALIAS_MATCHES every such index, ascending, space-separated ('' when none)
    #   FREE_INDEX    the lowest N >= 1 that is absent from the array
    #   RECORD_ALIAS, RECORD_SLOT   our recorded ownership value and slot ('' when unset or empty)
    # Ownership (G9): name "bind-repeat" AND raw value == @_bind_repeat_alias, with a recorded slot. The record alone proves nothing.
    # The listing is read for its indices only: its values are tmux-quoted only when needed. Raw values come from -sv.
    alias_list=$(t show-options -s command-alias 2>/dev/null) || alias_list=''
    alias_indices=$(printf '%s\n' "$alias_list" | LC_ALL=C sed -nE 's/^command-alias\[([0-9]+)\] .*/\1/p' | tr '\n' ' ')
    # The record is a server option (SPEC step 3): -sv, never -gv; an unset one answers "invalid option" (expected at first install).
    RECORD_ALIAS=$(t show-options -sv @_bind_repeat_alias 2>/dev/null) || RECORD_ALIAS=''
    RECORD_SLOT=$(t show-options -sv @_bind_repeat_slot 2>/dev/null) || RECORD_SLOT=''
    ALIAS_STATE=none
    ALIAS_INDEX=''
    ALIAS_MATCHES=''
    for alias_n in $alias_indices; do
        alias_raw=$(t show-options -sv "command-alias[$alias_n]" 2>/dev/null) || alias_raw=''
        case $alias_raw in
            bind-repeat=*) ;;             # the complete name, then '=': bind-repeat-x=, xbind-repeat=, Bind-Repeat=, a bare bind-repeat are not ours
            *) continue ;;
        esac
        if [ -z "$ALIAS_INDEX" ]; then
            ALIAS_INDEX=$alias_n
            if [ "$alias_raw" = "$RECORD_ALIAS" ] && [ -n "$RECORD_SLOT" ]; then
                ALIAS_STATE=owned        # the record is the pair (value, slot); an empty or half record never matches
            else
                ALIAS_STATE=foreign
            fi
        else
            ALIAS_STATE=ambiguous        # a second bind-repeat entry (tmux would run the lowest); we touch neither
        fi
        ALIAS_MATCHES="${ALIAS_MATCHES:+$ALIAS_MATCHES }$alias_n"
    done
    FREE_INDEX=1
    while :; do
        case " $alias_indices " in
            *" $FREE_INDEX "*) FREE_INDEX=$((FREE_INDEX + 1)) ;;
            *) break ;;
        esac
    done
}

scan_alias

# The slot logic that follows relies on a known state; anything else is a bug, so stop before anything is written.
case $ALIAS_STATE in
    none|owned|foreign|ambiguous) ;;
    *) fail "internal error: unexpected alias state '$ALIAS_STATE'" ;;
esac

# P1.M3.T2.S2: encode the helper path; claim the slot; write the alias and the ownership record go here.
