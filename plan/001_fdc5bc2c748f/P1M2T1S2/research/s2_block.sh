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
# P1.M2.T1.S3: TABLE/COMMAND content validation goes here. P1.M2.T2: the two bind-key calls go here (use -- "$KEY_ARG").
