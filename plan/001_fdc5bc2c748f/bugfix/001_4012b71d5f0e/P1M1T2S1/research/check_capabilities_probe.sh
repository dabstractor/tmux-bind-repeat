#!/bin/sh
# Research probe for P1.M1.T2.S1 (BUG-002): the COMPLETE proposed check_capabilities() from the PRP,
# exercised with a stub t() that records every call and answers -V from $PROBE_V. Run:
#   PROBE_V='tmux openbsd-7.6' sh research/check_capabilities_probe.sh
# Prints the recorded call words and the resulting message line, then exit status (via subshell).
set -u
MIN_SUPPORTED='3.8'
LOG=${PROBE_LOG:-/tmp/br-check-probe.log}
t() { printf '%s\n' "$*" >> "$LOG"; [ "$1" != -V ] || { printf '%s\n' "$PROBE_V"; }; }
fail() { printf 'tmux-bind-repeat: %s\n' "$1" >&2; exit 1; }
gate_fail() { t display-message -l "tmux-bind-repeat: $1" || :; fail "$1"; }

check_capabilities() {
    # Context-free and read-only: a server that cannot answer is refused here, before any set-option or bind-key.
    # tmux -V output is read as: an optional "tmux " prefix, an optional "next-" (the master build), then
    # MAJOR.MINOR at the very start, then any suffix. Accepted schemes: 3.8, 3.8a, 3.9, 3.10, 4.0, next-3.9 and
    # their "tmux "-prefixed spellings; MAJOR.MINOR is compared as the integer tuple (3, 10) > (3, 8), never a float.
    # MAJOR.MINOR behind any other prefix (OpenBSD's "tmux openbsd-7.6", "foo-3.9") is a different versioning
    # scheme: refused here with the floor message, never misread as (7, 6) >= (3, 8) and diagnosed by a probe.
    # No MAJOR.MINOR at all (garbage, empty output, rc 127) is "cannot determine".
    gate_version=$(t -V) || gate_version=''   # -V never contacts the server; -N -S are harmless
    gate_reported=${gate_version#tmux }        # what the user saw from tmux -V, e.g. 3.8a or next-3.9
    gate_scheme=${gate_reported#next-}         # the optional "next-" dropped: MAJOR.MINOR must start here
    gate_rest=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.[0-9]+//')
    [ "$gate_rest" != "$gate_scheme" ] || gate_scheme=''   # unchanged output = no MAJOR.MINOR at the start
    if [ -z "$gate_scheme" ]; then
        # Not anchored. A MAJOR.MINOR somewhere else is a foreign scheme; none at all cannot be determined.
        gate_any=$(printf '%s\n' "$gate_reported" | LC_ALL=C sed -E 's/[0-9]+\.[0-9]+//')
        [ "$gate_any" = "$gate_reported" ] || \
            gate_fail "tmux $gate_reported is not supported (need >= $MIN_SUPPORTED)"
        gate_fail "cannot determine the tmux version (tmux -V printed '${gate_version:-nothing}'); tmux >= $MIN_SUPPORTED is required"
    fi
    gate_major=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^([0-9]+)\.[0-9]+.*$/\1/')
    gate_minor=$(printf '%s\n' "$gate_scheme" | LC_ALL=C sed -E 's/^[0-9]+\.([0-9]+).*$/\1/')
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
    t run-shell 'test "#{1}" = x' x >/dev/null || \
        gate_fail "tmux $gate_reported does not pass arguments to run-shell; tmux >= $MIN_SUPPORTED is required"
    [ "$(t run-shell -E 'printf %s "#{q:1}"' 'a b')" = 'a\ b' ] || \
        gate_fail "tmux $gate_reported does not accept run-shell -E with escaped arguments; tmux >= $MIN_SUPPORTED is required"
}

: > "$LOG"
check_capabilities
echo "PASS: probes reached (calls: $(tr '\n' '|' < "$LOG"))"
