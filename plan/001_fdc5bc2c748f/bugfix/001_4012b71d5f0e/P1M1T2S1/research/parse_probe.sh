#!/bin/sh
# Research probe for P1.M1.T2.S1 (BUG-002): the anchored version parse proposed for
# bind_repeat.tmux check_capabilities(), run standalone over every tmux -V form the
# suite scripts plus the foreign schemes. Run:  sh research/parse_probe.sh
# Each line: INPUT -> CLASS (major, minor) reported=...
# CLASS: pass | below-floor | foreign-scheme ("not supported") | undetermined ("cannot determine")
set -u
MIN_SUPPORTED='3.8'
min_major=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^([0-9]+)\..*$/\1/')
min_minor=$(printf '%s\n' "$MIN_SUPPORTED" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+)$/\1/')

classify() {   # classify GATE_VERSION -> prints one line; same logic as the PRP's check_capabilities
    gate_version=$1
    gate_reported=${gate_version#tmux }   # what the user saw from tmux -V, e.g. 3.8a or next-3.9
    gate_scheme=${gate_reported#next-}    # the optional "next-" (master build) dropped: MAJOR.MINOR must start here
    gate_rest=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.[0-9]+//')
    [ "$gate_rest" != "$gate_scheme" ] || gate_scheme=''   # unchanged = no MAJOR.MINOR at the very start
    if [ -n "$gate_scheme" ]; then
        gate_major=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^([0-9]+)\.[0-9]+.*$/\1/')
        gate_minor=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+).*$/\1/')
        if [ "$gate_major" -gt "$min_major" ] || { [ "$gate_major" -eq "$min_major" ] && [ "$gate_minor" -ge "$min_minor" ]; }; then
            printf '%-22s -> pass (%s, %s) reported=%s\n' "'$gate_version'" "$gate_major" "$gate_minor" "$gate_reported"
        else
            printf '%-22s -> below-floor (%s, %s) reported=%s\n' "'$gate_version'" "$gate_major" "$gate_minor" "$gate_reported"
        fi
        return
    fi
    gate_any=$(printf '%s\n' "$gate_reported" | LC_ALL=C sed -E 's/[0-9]+\.[0-9]+//')
    if [ "$gate_any" != "$gate_reported" ]; then
        printf '%-22s -> foreign-scheme reported=%s  [tmux %s is not supported (need >= %s)]\n' "'$gate_version'" "$gate_reported" "$gate_reported" "$MIN_SUPPORTED"
    else
        printf '%-22s -> undetermined printed=%s\n' "'$gate_version'" "${gate_version:-nothing}"
    fi
}

for v in 3.8 3.8a 3.9 3.10 4.0 next-3.9 'tmux 3.8' 'tmux 3.8a' 'tmux next-3.9' 'tmux 3.10' 3.8-rc1 03.08 \
         3.4 3.7c 'tmux 3.4' 0.0 3.7 2.99 \
         openbsd-7.6 'tmux openbsd-7.6' foo-3.9 'TMUX 3.9' v3.8 'next-next-3.9' '7.6-openbsd' \
         'tmux garbage' garbage '' 7 'tmux 7' 3 3.x x.8 'tmux  3.8a' 'next-' 'tmux ' 127; do
    classify "$v"
done
