#!/bin/sh
# validate.sh — the project's real validation gate, runnable in one command.
#
# Runs, in order:
#   0. environment record   tmux/python/shellcheck versions, UTC timestamp
#   1. shell-syntax gate    sh -n over bind_repeat.tmux, scripts/bind-repeat.sh, validate.sh
#   2. shellcheck gate      shellcheck -x over the same three files
#   3. test-suite gate      the project's unittest discovery over tests/ (each test gets a
#                           private HOME/XDG workspace with a real tmux server and pty client)
#   4. optional --matrix    tests/run_matrix.py version/OS matrix (slow; one evidence row
#                           per tmux binary from BR_TMUX_BINARIES, the pacman cache or PATH)
#
# A verdict JSON records every gate outcome (default validation_result.json; override with
# --json PATH). Exit status: 0 all gates passed, 1 any gate failed, 2 usage/tooling error.

set -u
cd "$(dirname "$0")" || exit 2

JSON=validation_result.json
MATRIX=0
while [ $# -gt 0 ]; do
    case $1 in
        --matrix) MATRIX=1 ;;
        --json)
            [ $# -ge 2 ] || { printf 'validate.sh: --json needs a path\n' >&2; exit 2; }
            JSON=$2; shift ;;
        *) printf "validate.sh: unknown argument '%s'\n" "$1" >&2; exit 2 ;;
    esac
    shift
done

for tool in tmux python3 shellcheck; do
    command -v "$tool" >/dev/null 2>&1 || {
        printf 'validate.sh: %s not found on PATH\n' "$tool" >&2
        exit 2
    }
done

TSV=$(mktemp)
LOGDIR=$(mktemp -d)
trap 'rm -rf "$TSV" "$LOGDIR"' EXIT HUP INT TERM
FAILED=0

gate() {
    # gate NAME TIMEOUT -- command...
    name=$1; tmo=$2; shift 3
    printf '\n=== gate %s: %s\n' "$name" "$*"
    if out=$(timeout "$tmo" "$@" 2>&1); then
        outcome=pass; detail=''
    else
        outcome=fail; detail="rc=$?"
        FAILED=1
    fi
    printf '%s\n' "$out" >"$LOGDIR/$name.log"
    tail -5 "$LOGDIR/$name.log"
    [ "$outcome" = pass ] || printf '=== gate %s FAILED (%s); full output: %s/%s.log\n' "$name" "$detail" "$LOGDIR" "$name"
    printf '%s\t%s\t%s\n' "$name" "$outcome" "$detail" >>"$TSV"
}

TMUX_V=$(tmux -V 2>&1)
PY_V=$(python3 -V 2>&1)
SC_V=$(shellcheck --version 2>/dev/null | sed -n 's/^version: //p')

printf '=== tmux-bind-repeat validation run — %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
printf 'environment: %s | %s | shellcheck %s\n' "$TMUX_V" "$PY_V" "$SC_V"

gate shell-syntax 60 -- sh -n bind_repeat.tmux scripts/bind-repeat.sh validate.sh
gate shellcheck 120 -- shellcheck -x bind_repeat.tmux scripts/bind-repeat.sh validate.sh
gate test-suite 1800 -- python3 -B -m unittest discover -s tests -p 'test_*.py' -v
[ "$MATRIX" -eq 1 ] && gate version-matrix 3600 -- python3 tests/run_matrix.py

python3 - "$JSON" "$TSV" "$LOGDIR" "$TMUX_V" "$PY_V" "$SC_V" "$FAILED" <<'PY'
import datetime
import json
import pathlib
import re
import sys

json_path, tsv_path, logdir, tmux_v, py_v, sc_v, failed = sys.argv[1:]

checks = []
suite = {}
for line in pathlib.Path(tsv_path).read_text().splitlines():
    name, outcome, detail = line.split("\t")
    entry = {"name": name, "outcome": outcome}
    if detail:
        entry["detail"] = detail
    checks.append(entry)
    if name == "test-suite":
        text = (pathlib.Path(logdir) / "test-suite.log").read_text(errors="replace")
        m = re.search(r"^Ran (\d+) tests? in ([0-9.]+)s", text, re.M)
        if m:
            suite = {"ran": int(m.group(1)), "seconds": float(m.group(2))}
        for key in ("failures", "errors", "skipped"):
            m2 = re.search(r"\b%s=(\d+)" % key, text)
            if m2:
                suite[key] = int(m2.group(1))

bad = [c["name"] for c in checks if c["outcome"] != "pass"]
verdict = {
    "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "environment": {"tmux": tmux_v, "python": py_v, "shellcheck": sc_v},
    "checks": checks,
    "suite": suite,
    "hasIssues": bool(bad),
    "issueCount": len(bad),
    "summary": (
        "all %d gates passed" % len(checks)
        if not bad
        else "failed gates: %s" % ", ".join(bad)
    ),
}
pathlib.Path(json_path).write_text(json.dumps(verdict, indent=2) + "\n")
print("\n=== verdict: %s -> %s\n" % (verdict["summary"], json_path))
sys.exit(1 if bad else 0)
PY
STATUS=$?
exit $STATUS
