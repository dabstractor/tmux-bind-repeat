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
# P1.M2.T2: the two bind-key calls go here (always -- "$KEY_ARG"; pass "$TABLE" and "$COMMAND" verbatim).
