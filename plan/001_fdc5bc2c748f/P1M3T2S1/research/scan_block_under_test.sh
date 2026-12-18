#!/bin/sh
set -u
TMUX_BIN=tmux
SOCKET=/tmp/tmp.RekwoJCyns/s
fail() { printf "tmux-bind-repeat: %s\n" "$1" >&2; exit 1; }
t() { "$TMUX_BIN" -N -S "$SOCKET" "$@"; }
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

printf "%s|%s|%s|%s\n" "$ALIAS_STATE" "$ALIAS_INDEX" "$ALIAS_MATCHES" "$FREE_INDEX"
