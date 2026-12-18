#!/bin/sh
# P1.M3.T2.S2 probe: throwaway 3.8a server (pinned default-shell, private HOME, no TMUX). Never the live server.
# Answers: (1) does set-option -s command-alias[N] "$V" store V byte-exact (spaces " ' #{q} \ ; # $VAR ${VAR})?
#          (2) which layer expands $NAME (set time? parse/alias time? sh?) — G17
#          (3) which helper-path characters survive run time under sh and zsh (G18) — the five fields intact?
#          (4) ownership record round-trip with set -s / show-options -sv.
set -u
D=$(mktemp -d) || exit 1
S=$D/s
mkdir -p "$D/home"
printf 'set -g default-shell /bin/sh\n' > "$D/c"
T() { env -u TMUX -u TMUX_PANE HOME="$D/home" brp=ZZZ tmux -N -S "$S" "$@"; }

mk() {  # mk NAME DIRNAME -> helper at $D/DIRNAME/help.sh writing its argv to $D/out-NAME
    mkdir -p "$D/$2"
    printf '#!/bin/sh\n{ printf "argc=%%s\\n" "$#"; n=0; for a in "$@"; do n=$((n+1)); printf "%%s=[%%s]\\n" "$n" "$a"; done; } > "%s"\n' "$D/out-$1" > "$D/$2/help.sh"
    chmod +x "$D/$2/help.sh"
}
helper() { printf '%s' "$D/$1/help.sh"; }
alias_value() {  # alias_value HELPER -> the entry's ALIAS_VALUE (constant parts single-quoted; path inserted raw)
    printf 'bind-repeat=run-shell -E "sh %s s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}"' "'$1'"
}
run_case() {  # run_case NAME HELPER
    local V old
    V=$(alias_value "$2")
    T set-option -s 'command-alias[6]' "$V"
    if [ "$(T show-options -sv 'command-alias[6]')" = "$V" ]; then st=exact; else st="DIFF:$(T show-options -sv 'command-alias[6]')"; fi
    T set-option -s '@_bind_repeat_alias' "$V"; T set-option -s '@_bind_repeat_slot' 6
    if [ "$(T show-options -sv '@_bind_repeat_alias')" = "$V" ] && [ "$(T show-options -sv '@_bind_repeat_slot')" = 6 ]; then rec=exact; else rec=DIFF; fi
    rm -f "$D/out-$1"
    T bind-repeat a alpha 'set-option -ag @trace A; echo "#$x"' extra
    n=0; while [ ! -e "$D/out-$1" ] && [ $n -lt 100 ]; do n=$((n+1)); sleep 0.02; done
    if [ -e "$D/out-$1" ]; then got=$(tr '\n' '|' < "$D/out-$1"); else got="NO-OUTPUT(after $((n*20))ms)"; fi
    printf '%-12s store=%-6s record=%-6s run=%s\n' "$1" "$st" "$rec" "$got"
}

env -u TMUX -u TMUX_PANE HOME="$D/home" brp=ZZZ tmux -S "$S" -f "$D/c" new-session -d -s p 'sleep 60'
T set -g @brp_env_probe "#{brp}" >/dev/null   # (unused; env presence shown by the $brp case below)
mk plain plain; mk space 'sp ace'; mk hash 'di#1'; mk semi 'a;b'; mk bslash 'a\b'
mk dollar_name '$brp'; mk dollar_brace '${brp}'; mk dollar_slash '$/'; mk dollar_dot '$.'; mk dollar_hash '#{brp}'
mk dquote 'a"b'; mk squote "a'b"
run_case plain "$(helper plain)"
run_case space "$(helper 'sp ace')"
run_case hash "$(helper 'di#1')"
run_case semi "$(helper 'a;b')"
run_case bslash "$(helper 'a\b')"
run_case dollar_name "$(helper '$brp')"
run_case dollar_brace "$(helper '${brp}')"
run_case dollar_slash "$(helper '$/')"
run_case dollar_dot "$(helper '$.')"
run_case dollar_hash "$(helper '#{brp}')"
run_case dquote "$(helper 'a\"b')"
run_case squote "$(helper "a'b")"
echo "--- zsh (G18): session default-shell /usr/bin/zsh, two paths, same alias value ---"
T set -t p default-shell /usr/bin/zsh
T show-options -v default-shell
run_case zsh_plain "$(helper plain)"
run_case zsh_space "$(helper 'sp ace')"
echo "--- set-time expansion check: value with \$brp and \${brp} typed through argv ---"
V='x=run-shell -E "sh /a/$brp/${brp}/h.sh s#{q:1}"'
T set-option -s 'command-alias[7]' "$V"
printf 'stored-literal=%s\n' "$([ "$(T show-options -sv 'command-alias[7]')" = "$V" ] && echo yes || echo "NO: $(T show-options -sv 'command-alias[7]')")"
echo "--- listing form of [6] ---"
T show-options -s command-alias | grep -F 'command-alias[6]'
T kill-session -t p 2>/dev/null; sleep 0.3; rm -rf "$D"
