#!/bin/sh
# validate.sh — run every standalone validation gate for tmux-bind-repeat, in order, from the repository root:
# shell syntax (sh -n), shellcheck, then the full unittest suite. Nonzero exit on the first failure.
# The pipeline's declared checks parse and lint this file; running it is the developer-facing shortcut for all of them.
set -u

cd "$(dirname "$0")" || exit 1

fail() {
    # fail PROBLEM -> "validate: PROBLEM" on stderr, nonzero exit (set -u guards the caller's env, not ours)
    printf 'validate: %s\n' "$1" >&2
    exit 1
}

[ -f ./bind_repeat.tmux ] || fail "missing ./bind_repeat.tmux"
[ -f ./scripts/bind-repeat.sh ] || fail "missing ./scripts/bind-repeat.sh"
[ -d ./tests ] || fail "missing ./tests"

sh -n ./bind_repeat.tmux || fail "sh -n bind_repeat.tmux failed"
sh -n ./scripts/bind-repeat.sh || fail "sh -n scripts/bind-repeat.sh failed"
command -v shellcheck >/dev/null 2>&1 || fail "shellcheck is not installed"
shellcheck -x ./bind_repeat.tmux ./scripts/bind-repeat.sh || fail "shellcheck failed"

python3 -B -m unittest discover -s tests -p 'test_*.py' || fail "the unittest suite failed"

printf 'validate: all checks passed\n'
