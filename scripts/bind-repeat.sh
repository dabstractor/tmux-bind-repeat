#!/bin/sh
# tmux-bind-repeat config-time adapter: parse and validate the five tagged alias fields (P1.M2.T1.S1).
# Invoked by the server alias as: sh HELPER_PATH s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}
set -u

die() {
    # die PROBLEM REMEDY
    printf 'tmux-bind-repeat: %s; expected bind-repeat KEY TABLE ...COMMAND...; %s\n' "$1" "$2" >&2
    exit 1
}

untag() {
    # untag LETTER ARG POSITION -> REPLY = ARG minus its tag; dies unless ARG starts with LETTER
    case $2 in
        "$1"*) REPLY=${2#"$1"} ;;
        *) die "field $3 has tag '${2%"${2#?}"}' (expected '$1')" \
             "check the bind-repeat command alias: it must run the adapter as s<socket> k<key> t<table> c<command> x<extra>" ;;
    esac
}

parse_fields() {
    [ "$#" -eq 5 ] || die "expected 5 tagged fields, got $#" \
        "check the bind-repeat command alias: it must run the adapter as s<socket> k<key> t<table> c<command> x<extra>"
    untag s "$1" 1; SOCKET=$REPLY
    untag k "$2" 2; KEY=$REPLY
    untag t "$3" 3; TABLE=$REPLY
    untag c "$4" 4; COMMAND=$REPLY
    untag x "$5" 5; EXTRA=$REPLY
    [ -n "$SOCKET" ] || die "empty socket path" "the alias must pass s#{q:socket_path}; check the bind-repeat command alias"
    [ -n "$KEY" ] || die "empty KEY" "write bind-repeat KEY TABLE 'COMMAND', e.g. bind-repeat Left resize-repeat 'resize-pane -L 2'"
    [ -n "$TABLE" ] || die "empty TABLE for KEY '$KEY'" "write bind-repeat KEY TABLE 'COMMAND', e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'"
    [ -n "$COMMAND" ] || die "empty COMMAND for KEY '$KEY' TABLE '$TABLE'" \
        "bind-repeat needs one tmux command string, e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2'"
    case $COMMAND in
        *[![:space:]]*) ;;
        *) die "blank COMMAND (length ${#COMMAND}) for KEY '$KEY' TABLE '$TABLE'" \
             "bind-repeat needs a nonblank tmux command string, e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2'" ;;
    esac
    [ -z "$EXTRA" ] || die "unexpected extra argument after COMMAND (length ${#EXTRA}) for KEY '$KEY' TABLE '$TABLE'" \
        "bind-repeat takes exactly KEY TABLE COMMAND; remove the extra argument"
}

parse_fields "$@"
# P1.M2.T1.S2: KEY content validation and tmux-boundary escaping.
validate_key() {
    # validate_key -> KEY_ARG: the single argv element bind-key must receive for KEY
    LC_ALL=C; export LC_ALL   # byte semantics for the character classes and for ${#KEY}
    case $KEY in
        *[[:space:][:cntrl:]]*)
            die "invalid KEY (length ${#KEY}) for TABLE '$TABLE': whitespace and control characters are not a key" \
                "write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left $TABLE 'resize-pane -L 2'" ;;
    esac
    case $KEY in
        Any|None|Mouse*|BMouse*|Wheel*|*Mouse|DoubleClick*|TripleClick*)
            die "unsupported KEY '$KEY' for TABLE '$TABLE': wildcard, mouse and wheel keys are not supported" \
                "write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left $TABLE 'resize-pane -L 2'" ;;
    esac
    # shellcheck disable=SC2034  # KEY_ARG is consumed by the P1.M2.T2 bind-key calls
    case $KEY in
        ';') KEY_ARG='\;' ;;   # a bare ';' argv element is a command separator at the tmux CLI boundary
        *) KEY_ARG=$KEY ;;
    esac
}

validate_key
# P1.M2.T1.S3: TABLE and COMMAND validation.
validate_table() {
    # validate_table -> refuses TABLE unless it is a safe, user-owned table name (SPEC: TABLE rule)
    LC_ALL=C; export LC_ALL   # byte semantics for the character class, for ${#TABLE} and for grep
    case $TABLE in
        *[![:print:]]*)
            die "invalid TABLE (length ${#TABLE}) for KEY '$KEY': control characters, newlines and non-ASCII bytes are not a table name" \
                "write a table name of ASCII letters, digits, '_' and '-', e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'" ;;
    esac
    printf '%s\n' "$TABLE" | LC_ALL=C grep -E -q '^[A-Za-z0-9_][A-Za-z0-9_-]*$' || \
        die "invalid TABLE '$TABLE' for KEY '$KEY': use ASCII letters, digits, '_' and '-', starting with a letter, digit or '_'" \
            "write a table name of ASCII letters, digits, '_' and '-', e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'"
    case $TABLE in
        root|prefix|copy-mode|copy-mode-vi|view-mode)
            die "reserved TABLE '$TABLE' for KEY '$KEY': built-in tmux key tables are not owned by bind-repeat" \
                "choose a table name of your own, e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'" ;;
    esac
    DEFAULT_TABLE=$(tmux -N -S "$SOCKET" show-options -gv key-table) || \
        die "cannot read the key-table option for KEY '$KEY' TABLE '$TABLE' (tmux exit $?)" \
            "check that 'tmux show-options -gv key-table' works on this server; see the README troubleshooting table"
    [ "$TABLE" != "$DEFAULT_TABLE" ] || \
        die "reserved TABLE '$TABLE' for KEY '$KEY': it is this server's default key table (key-table)" \
            "choose a table name of your own, e.g. bind-repeat $KEY resize-repeat 'resize-pane -L 2'"
}

validate_command() {
    # validate_command -> COMMAND is one nonblank tmux command string. parse_fields enforces both and runs
    # first, so these restate the gate for any caller that reaches the validators by another path.
    case $COMMAND in
        *[![:space:]]*) ;;
        *) die "blank COMMAND (length ${#COMMAND}) for KEY '$KEY' TABLE '$TABLE'" \
             "bind-repeat needs a nonblank tmux command string, e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2'" ;;
    esac
    [ -z "$EXTRA" ] || die "unexpected extra argument after COMMAND (length ${#EXTRA}) for KEY '$KEY' TABLE '$TABLE'" \
        "bind-repeat takes exactly KEY TABLE COMMAND; remove the extra argument"
}

validate_table
validate_command
# P1.M2.T2.S1: the group binding (the repeatable member). P1.M2.T2.S2: the prefix dispatcher goes here.
bind_member() {
    # bind_member -> installs TABLE[KEY] -> COMMAND (-r) and proves it is listed. COMMAND is ONE argv element (the
    # user's tmux command list, separators included); it is never split or re-parsed here, never echoed in a diagnostic.
    case $COMMAND in
        ';') die "unsupported COMMAND (length 1) for KEY '$KEY' TABLE '$TABLE': a lone ';' is a tmux command separator and would unbind the key" \
             "write a tmux command such as 'resize-pane -L 2', or two joined by ';', e.g. bind-repeat $KEY $TABLE 'resize-pane -L 2; display-message done'" ;;
    esac
    # tmux's own error text quotes the refused command (e.g. `unknown command: <command>`), so it is discarded:
    # the diagnostic names KEY, TABLE and the exit status only — COMMAND is never echoed (README declaration rules).
    tmux -N -S "$SOCKET" bind-key -r -T "$TABLE" -- "$KEY_ARG" "$COMMAND" >/dev/null 2>/dev/null || \
        die "cannot bind KEY '$KEY' in TABLE '$TABLE' (tmux exit $?)" \
            "check that '$KEY' is a tmux key name and '$TABLE' is a table of your own; see the README troubleshooting table"
    TMUX_LINE=$(tmux -N -S "$SOCKET" list-keys -1 -T "$TABLE" -- "$KEY_ARG" 2>&1) || \
        die "cannot confirm KEY '$KEY' in TABLE '$TABLE' after bind-key (tmux exit $?): ${TMUX_LINE:-tmux printed no message}" \
            "check that 'tmux list-keys -1 -T $TABLE' works on this server; see the README troubleshooting table"
}

bind_member
# P1.M2.T2.S2: the prefix dispatcher (the non-repeatable entry point). P1.M2.T2.S3: reload semantics go here.
bind_dispatcher() {
    # bind_dispatcher -> installs prefix[KEY] -> switch-client -T TABLE ; send-keys -K ; refresh-client and proves it
    # is listed. Reached only after bind_member succeeded, so TABLE[KEY] exists. The two separators are the argv
    # element '\;' (a bare ';' is a command separator at the tmux CLI boundary and would run the rest at once).
    # Never -r, no copy of COMMAND, no send-keys to the pane, no timer. On failure the group binding stays installed:
    # report it and give the exact unbind — never unbind here.
    # like bind_member: tmux's error text is discarded so it cannot echo the surrounding command list
    tmux -N -S "$SOCKET" bind-key -T prefix -- "$KEY_ARG" switch-client -T "$TABLE" '\;' send-keys -K '\;' refresh-client >/dev/null 2>/dev/null || \
        die "group binding for KEY '$KEY' installed in TABLE '$TABLE'; prefix dispatcher failed (tmux exit $?)" \
            "undo it with: tmux unbind-key -q -T '$TABLE' '$KEY'; then fix the cause and run the declaration again; see the README troubleshooting table"
    TMUX_LINE=$(tmux -N -S "$SOCKET" list-keys -1 -T prefix -- "$KEY_ARG" 2>&1) || \
        die "group binding for KEY '$KEY' installed in TABLE '$TABLE'; prefix dispatcher not confirmed (tmux exit $?): ${TMUX_LINE:-tmux printed no message}" \
            "inspect: tmux list-keys -T prefix '$KEY' and tmux list-keys -T '$TABLE' '$KEY'; undo it with: tmux unbind-key -q -T '$TABLE' '$KEY'; see the README troubleshooting table"
}

bind_dispatcher
# P1.M2.T2.S3: reload semantics are tmux's own — no registry. Every declaration runs bind-key twice more, so an
# unchanged reload reproduces the same two bindings, a re-declaration replaces prefix[KEY] and TABLE[KEY] only, a key
# moved to another table leaves its old member entry, and an explicit later bind wins until the declaration runs again.
