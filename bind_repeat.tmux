#!/bin/sh
# tmux-bind-repeat entry point: a /bin/sh program run by TPM or by run-shell '<plugin>/bind_repeat.tmux'.
# Never source-file it (tmux would parse it as configuration) and never run it outside a tmux server.
# Step 1 (P1.M3.T1.S1): resolve the plugin directory and the invoking server; fail closed without one.
#   Flow: resolve plugin dir and invoking socket (fail: stderr only) -> t() / gate_fail (stderr + message line)
#   -> recursion guard -> capability gate -> scan and classify the alias -> encode path, claim slot,
#   write alias + record + readiness -> confirm by read-back -> optional declarations file. Exit 0, no output.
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

# P1.M3.T3.S2: recursion guard (G11). load_file below sources the declarations file with @_bind_repeat_sourcing set;
# that file must not load the plugin or TPM — an entry started from inside it would source the file again, without
# end. Refuse FIRST: before the gate and before any read of the alias array, so such an entry writes nothing. The
# flag is a global session option (probed: a run-shell job inside a sourced file reads it with -gv; -sv cannot).
# First server call of every load; defined after gate_fail(), which it calls (before check_capabilities runs).
SOURCING=@_bind_repeat_sourcing
case $(t show-options -gv "$SOURCING" 2>/dev/null) in    # unset: "invalid option", exit 1 -> '' -> not sourcing
    1) gate_fail "declarations file must not load the plugin or TPM" ;;
esac

check_capabilities() {
    # Context-free and read-only: a server that cannot answer is refused here, before any set-option or bind-key.
    # tmux -V output is read as: an optional "tmux " prefix, an optional "next-" (the master build), then MAJOR.MINOR at
    # the very start, then any suffix. Accepted schemes: 3.8, 3.8a, 3.9, 3.10, 4.0, next-3.9 and their "tmux "-prefixed
    # spellings; MAJOR.MINOR is compared as the integer tuple (3, 10) > (3, 8), never as a float or a string.
    # MAJOR.MINOR behind any other prefix (OpenBSD's in-tree "tmux openbsd-7.6", "foo-3.9") is a different versioning
    # scheme: refused here with the floor message, never misread as (7, 6) >= (3, 8) and diagnosed by a probe.
    # Output with no MAJOR.MINOR at all ("tmux garbage", nothing, rc 127) cannot be determined.
    gate_version=$(t -V) || gate_version=''   # -V never contacts the server; -N -S are harmless
    gate_reported=${gate_version#tmux }        # what the user saw from tmux -V, e.g. 3.8a or next-3.9
    gate_scheme=${gate_reported#next-}         # the optional "next-" dropped: MAJOR.MINOR must start here
    gate_rest=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.[0-9]+//')
    [ "$gate_rest" != "$gate_scheme" ] || gate_scheme=''   # sed left it unchanged: no MAJOR.MINOR at the start
    if [ -z "$gate_scheme" ]; then
        # Not anchored. A MAJOR.MINOR somewhere else is a foreign scheme; none at all cannot be determined.
        gate_any=$(printf '%s\n' "$gate_reported" | LC_ALL=C sed -E 's/[0-9]+\.[0-9]+//')
        [ "$gate_any" = "$gate_reported" ] || \
            gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
        gate_fail "cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required"
    fi
    gate_major=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^([0-9]+)\.[0-9]+.*$/\1/')
    gate_minor=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+).*$/\1/')
    min_major=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^([0-9]+)\..*$/\1/')   # unchanged from here on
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
    #   changed       ours by position, not by value — see P1.M3.T2.S4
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

# P1.M3.T2.S4: a changed alias — ours by position (it sits at the recorded slot) but not by value. The scan called it
# foreign; a record WITH a value turns it into "changed": something altered our alias after we installed it (SPEC step 3:
# "changed owner value is an error: preserve it"). A record without a value is no record (S1); an entry elsewhere than
# the recorded slot is not ours (nothing of ours is left) and stays foreign. No server call, no global but the state.
if [ "$ALIAS_STATE" = foreign ] && [ -n "$RECORD_ALIAS" ] && [ "$ALIAS_INDEX" = "$RECORD_SLOT" ]; then
    ALIAS_STATE=changed
fi

# The slot logic that follows relies on a known state; anything else is a bug, so stop before anything is written.
case $ALIAS_STATE in
    none|owned|foreign|changed|ambiguous) ;;
    *) gate_fail "internal error: unexpected alias state '$ALIAS_STATE'" ;;
esac

# P1.M3.T2.S2: encode the helper path; claim a slot; write the alias and the ownership record.
# The alias value is a tmux template. tmux expands #{…} when the alias runs (each alias argument shell-quoted), and it
# ALSO expands $NAME, ${NAME} and #{…} in the value when the alias is parsed (probed on 3.8a: '/x/$HOME/h' ran
# '/x//home/u/h'), AND it format-expands the run-shell argument when the alias is INVOKED: there '#(cmd)' is process
# substitution, so the embedded command would run at every declaration (BUG-001). set-option stores the value byte
# for byte, so the hazard is at use time: a path tmux would rewrite is refused here, before anything is written. The
# outer string is parsed by the session's default-shell, where only ' quotes everything — so a ' in the path cannot
# be carried. CR/LF cannot live in an option value.
HELPER=$PLUGIN_DIR/scripts/bind-repeat.sh
CR=$(printf '\r')   # \r survives command substitution; a trailing LF would not
LF=$(printf '\nx'); LF=${LF%x}   # 'x' guards the newline against $(…)'s trailing-newline strip
case $HELPER in
    *"'"*) gate_fail "plugin path '$PLUGIN_DIR' contains a single quote; the command alias cannot quote it; move the checkout" ;;
esac
case $HELPER in
    *"$CR"*|*"$LF"*) gate_fail "plugin path '$PLUGIN_DIR' contains a line break; move the checkout" ;;
esac
if LC_ALL=C printf '%s\n' "$HELPER" | LC_ALL=C grep -q -e '[$][A-Za-z_0-9{]' -e '#{' -e '#(' ; then
    gate_fail "plugin path '$PLUGIN_DIR' contains '\$NAME', '\${NAME}', '#{' or '#('; tmux would expand it in the command alias; move the checkout"
fi
# ALIAS_VALUE: -E merges the helper's stderr into what run-shell shows; without -b run-shell is synchronous and shows
# the exit status. Passed as one argv element: tmux never re-parses it.
ALIAS_VALUE="bind-repeat=run-shell -E \"sh '$HELPER' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\""

# P1.M3.T2.S3: readiness and concurrent-initializer safety.
# @bind-repeat-ready (server user option) is 1 ONLY while this installation's alias is confirmed usable: set in the SAME
# command list as the alias and the record (one client, one list: a competing initializer sees all or nothing — SPEC step 3,
# G9), read back with everything else, and cleared whenever the alias cannot be confirmed. Declarations-file errors
# (P1.M3.T3) never clear it (G1).
READY=@bind-repeat-ready

clear_ready() {
    # Unsetting an unset option succeeds (probed), so this is safe on every path.
    t set-option -s -u "$READY" 2>/dev/null || :
}

ensure_ready() {
    # An owned, unchanged alias writes nothing on reload (BR7) — except restoring readiness a failed init cleared.
    ready_current=$(t show-options -sv "$READY" 2>/dev/null) || ready_current=''
    [ "$ready_current" = 1 ] || t set-option -s "$READY" 1 || \
        gate_fail "cannot set $READY (tmux exit $?)"
}

confirm_alias() {
    # confirm_alias SLOT -> every artifact of the claim reads back byte for byte. A command list stops at its first
    # failing command (probed: alias written, later options not), so the list's exit status proves nothing by itself.
    confirm_back=$(t show-options -sv "command-alias[$1]" 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = "$ALIAS_VALUE" ] || \
        rollback_fail "the command alias at command-alias[$1] does not read back as written"
    confirm_back=$(t show-options -sv @_bind_repeat_alias 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = "$ALIAS_VALUE" ] || \
        rollback_fail "the ownership record for command-alias[$1] does not read back as written"
    confirm_back=$(t show-options -sv @_bind_repeat_slot 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = "$1" ] || \
        rollback_fail "the recorded slot for command-alias[$1] does not read back as written"
    confirm_back=$(t show-options -sv "$READY" 2>/dev/null) || confirm_back=''
    [ "$confirm_back" = 1 ] || rollback_fail "$READY does not read back as 1 for command-alias[$1]"
}

rollback_fail() {
    # rollback_fail PROBLEM -> put the slot back the way this run found it (write_before, or nothing when it was
    # free), clear readiness (the alias is gone or not ours to use), then refuse the way the gate does. Safe even when
    # the refused list never reached tmux: unsetting a free index or an unset option succeeds. The record is not touched:
    # without its entry it proves nothing (S1).
    if [ -n "$write_before" ]; then
        if t set-option -s "command-alias[$write_slot]" "$write_before"; then
            write_note="command-alias[$write_slot] was restored"
        else
            write_note="restoring command-alias[$write_slot] FAILED; inspect 'tmux show-options -sv command-alias[$write_slot]'"
        fi
    else
        if t set-option -s -u "command-alias[$write_slot]" 2>/dev/null; then
            write_note="command-alias[$write_slot] was removed again"
        else
            write_note="removing command-alias[$write_slot] FAILED; inspect 'tmux show-options -sv command-alias[$write_slot]'"
        fi
    fi
    clear_ready
    gate_fail "$1; $write_note"
}

write_alias() {
    # write_alias SLOT PREVIOUS -> the alias value at SLOT (free, or ours already) with the ownership record and
    # readiness, as ONE command list: the server runs a list from one client as a unit, so a concurrent initializer never
    # finds or leaves the alias without its record, and two initializers of one checkout write identical bytes to the
    # identical slot (probed: 12 racing jobs, one entry). Then the read-back.
    write_slot=$1
    write_before=$2
    t set-option -s "command-alias[$write_slot]" "$ALIAS_VALUE" ';' \
        set-option -s @_bind_repeat_alias "$ALIAS_VALUE" ';' \
        set-option -s @_bind_repeat_slot "$write_slot" ';' \
        set-option -s "$READY" 1 || \
        rollback_fail "cannot install the command alias at command-alias[$write_slot] (tmux exit $?)"
    confirm_alias "$write_slot"
}

case $ALIAS_STATE in
    none)
        write_alias "$FREE_INDEX" '' ;;
    owned)
        # Ours already: the slot stays where it is. Only a stale value (the checkout moved, the template changed) is
        # rewritten, in place — never at FREE_INDEX — with the old value as the rollback target. An unchanged reload
        # writes nothing (BR7) except restoring a readiness a failed init cleared.
        alias_current=$(t show-options -sv "command-alias[$ALIAS_INDEX]" 2>/dev/null) || alias_current=''
        if [ "$alias_current" = "$ALIAS_VALUE" ]; then
            ensure_ready
        else
            write_alias "$ALIAS_INDEX" "$alias_current"
        fi ;;
    changed)
        # Ours by position, not by value: the entry at the recorded slot no longer equals @_bind_repeat_alias.
        # Preserve it and the record byte for byte (restoring the registered value makes the next load owned again),
        # claim no other slot (a second entry would make tmux run the lowest and leave a stray), and clear OUR
        # readiness: this checkout's alias is not usable. The value is not echoed: it is command text.
        clear_ready
        gate_fail "the command alias at command-alias[$ALIAS_INDEX] changed after this checkout registered it and no longer matches '@_bind_repeat_alias'; restore that value or remove the entry and both '@_bind_repeat_*' options, then reload" ;;
    ambiguous)
        # Two or more bind-repeat entries: tmux would run only the lowest; we touch neither. Name every slot, in array order.
        clear_ready
        ambiguous_at=''
        for alias_n in $ALIAS_MATCHES; do
            ambiguous_at="${ambiguous_at:+$ambiguous_at and }command-alias[$alias_n]"
        done
        gate_fail "command alias bind-repeat is declared more than once (at $ambiguous_at); tmux would run only the lowest; remove every entry but one, then reload" ;;
    foreign)
        # Not ours: no record, a record without a value, or an entry that is not the recorded one. Preserve it; name it.
        clear_ready
        gate_fail "command alias bind-repeat at command-alias[$ALIAS_INDEX] was not installed by this checkout (it does not match the ownership record); remove it or rename yours" ;;
esac

# P1.M3.T3.S1: read and validate @bind-repeat-file — a GLOBAL SESSION option (SPEC Public interface), read ONCE per
# invocation, after the alias is registered or refused (the state case above exits on every alias refusal, so the option
# is never consulted then). Unset or empty: the alias alone is this load's product (FILE=''). Otherwise the value must be
# an absolute path without glob characters naming a readable regular file: source-file (P1.M3.T3.S2) takes a tmux-expanded
# path — a relative path resolves from the server's working directory and `*`, `?` or `[` match several files or none
# (G10; probed: source-file '/x/*.conf' runs every match). Nothing is tried on bad input, and the plugin never expands
# `~` or `$HOME` itself (tmux does that when it parses tmux.conf). A refused file never touches the alias, the record or
# OUR readiness (G1): the alias is registered and usable without the file.
load_file() {
    FILE=$(t show-options -gv @bind-repeat-file 2>/dev/null) || FILE=''   # unset: "invalid option", exit 1 (probed)
    [ -n "$FILE" ] || return 0                                           # unset or '': alias only
    file_bad=''
    case $FILE in
        /*) ;;
        *) file_bad=1 ;;
    esac
    case $FILE in
        *'*'*|*'?'*|*'['*) file_bad=1 ;;    # the quoted metacharacters match themselves (POSIX; `]` stays legal)
    esac
    if [ -n "$file_bad" ]; then
        gate_fail "@bind-repeat-file must be an absolute path without glob characters: $FILE"
    fi
    if [ ! -f "$FILE" ] || [ ! -r "$FILE" ]; then
        gate_fail "@bind-repeat-file is not a readable file: $FILE; point it at one readable file by absolute path, or unset it (tmux set -gu @bind-repeat-file) to register the alias only"
    fi
    # P1.M3.T3.S2: source FILE synchronously in a NEW parse, as ONE tmux argument — never a constructed shell
    # command, never run-shell -b (the load must not return before the declarations are bound, and the alias must
    # exist when tmux parses the file: tmux expands aliases while parsing). The flag marks the parse for the guard at
    # the top of this file and is cleared on every path. tmux continues past a declaration that fails and reports it
    # as a message; source-file's exit status is that of the LAST job that reported one, so a bad declaration
    # followed by a good one exits 0 (probed): the output decides, not the status. A parse error rejects the whole
    # file and names path and line; the path is added here either way. Nothing here uninstalls the alias (G1).
    t set-option -g "$SOURCING" 1
    file_err=$(t source-file "$FILE" 2>&1)   # stdout (messages) and stderr (runtime errors) in one stream
    file_rc=$?
    t set-option -gu "$SOURCING" 2>/dev/null || :   # always; unsetting an unset option succeeds (probed)
    case $file_err in
        *" returned "[1-9]*) file_rc=1 ;;    # a job inside the file failed: "'CMD' returned N" is tmux's report
    esac
    if [ "$file_rc" -ne 0 ]; then
        [ -n "$file_err" ] || file_err="tmux exited $file_rc"
        gate_fail "failed to source $FILE: ${file_err%%"$LF"*}"   # the first reported line only (a path is fine to echo)
    fi
}
load_file
