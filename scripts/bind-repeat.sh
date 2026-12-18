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
# P1.M2.T1.S2/S3: KEY/TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here.
