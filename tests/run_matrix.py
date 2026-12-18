"""Version/OS matrix for tmux-bind-repeat (PRP P1.M5.T2.S1).

stdlib only; NOT a test module (its name never matches -p 'test_*.py'). For
each tmux binary — BR_TMUX_BINARIES (space-separated paths) or the PATH tmux,
optionally plus every tmux-*.pkg.tar.zst in a pacman cache directory — copy
this checkout to a path containing a space and run the release suite there
with BR_TMUX=<binary>; print one Markdown evidence row per binary. An older
version failing is a valid result, never a crash. Runs are sequential: the
timing tests measure 150 ms vs 600 ms windows and must not fight for the host.
"""

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISCOVERY = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"]
RELEASE_INNER = "BIND_REPEAT_RELEASE_INNER"  # test_release.py's recursion guard
IGNORE = shutil.ignore_patterns("__pycache__", ".ruff_cache", "*.pyc", ".pi")
FAILLINE = re.compile(r"\(test_([a-z0-9_]+)\.[^)]*\) \.\.\. (FAIL|ERROR|skipped)")
RAN = re.compile(r"^Ran (\d+) tests? in ([0-9.]+)s$", re.M)
COUNTS = re.compile(r"\b(failures|errors|skipped)=(\d+)")
NOTE = re.compile(r"^\[br4-[a-z-]+\] .*$", re.M)
PKG = re.compile(r"tmux-.*\.pkg\.tar\.zst")
VERDICTS = ("pass", "fail", "skipped", "harness error", "binary unusable")
DEFAULT_TIMEOUT = 3600  # per binary, upper bound; the report records the real time
SELFCHECK = (
    "import brharness;"
    "w = brharness.Workspace();"
    "print(brharness.TMUX_BIN);"
    "print(w.env['PATH']);"
    "w.close()"
)


def run_cmd(argv, **kw):
    """Every subprocess here: argv list, no stdin, captured, text."""
    return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def as_text(data):
    if data is None:
        return ""
    if isinstance(data, bytes):  # TimeoutExpired carries bytes even with text=True
        return data.decode("utf-8", "replace")
    return data


def os_uname_string():
    u = os.uname()
    return "%s %s %s" % (u.sysname, u.release, u.machine)


def pretty_name():
    try:
        with open("/etc/os-release", encoding="utf-8") as rel:
            for line in rel:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "unknown"


def tmux_version(binary):
    """(version string, rc); (None, rc) when the binary cannot report one."""
    try:
        cp = run_cmd([binary, "-V"], timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None, 127
    return (cp.stdout.strip() or None) if cp.returncode == 0 else None, cp.returncode


def version_token(version):
    m = re.fullmatch(r"tmux (\S+)", version or "")
    return m.group(1) if m else "unknown"


def extract_cached(cache, extract_root):
    """[(binary, version)] for every cached tmux package that probes usable."""
    found = []
    for name in sorted(os.listdir(cache)):
        if not PKG.fullmatch(name):  # never .sig
            continue
        dest = tempfile.mkdtemp(prefix="pkg ", dir=extract_root)
        cp = run_cmd(["bsdtar", "-xf", os.path.join(cache, name), "-C", dest, "usr/bin/tmux"])
        binary = os.path.join(dest, "usr", "bin", "tmux")  # bsdtar keeps the package path
        if cp.returncode != 0 or not os.path.isfile(binary):
            print("run_matrix: %s: extraction failed: %s" % (name, (cp.stderr or "").strip()), file=sys.stderr)
            continue
        version, rc = tmux_version(binary)
        if version is None:
            print("run_matrix: %s: binary unusable (rc=%d)" % (name, rc), file=sys.stderr)
            continue
        found.append((binary, version))
    return found


def resolve_binaries(spec, cache, extract_root):
    """[(binary, version_or_None)], deduped by version string, first seen wins.

    Explicitly named binaries keep their row even when unusable; extracted
    cache binaries need a usable probe. The system binary (first in the base
    list) wins for its version, so a cached 3.8a package never shadows it."""
    if spec:
        base = [os.path.abspath(p) for p in spec.split()]
    else:
        system = shutil.which("tmux")
        if not system:
            return None
        base = [os.path.abspath(system)]
    rows, seen = [], set()
    for binary in base:
        version, _rc = tmux_version(binary)
        if version is not None and version in seen:
            continue
        if version is not None:
            seen.add(version)
        rows.append((binary, version))
    if cache:
        for binary, version in extract_cached(cache, extract_root):
            if version in seen:
                continue
            seen.add(version)
            rows.append((binary, version))
    return rows


def copy_checkout(dest, clone):
    """Populate dest with this checkout; return the source-mode description.

    Default: a copy of the WORKING TREE including .git — uncommitted edits are
    exactly the tree that will ship. --clone: git clone, HEAD only (uncommitted
    changes are silently absent). A source without .git gets a fresh commit in
    the COPY only, so git ls-files -s / git clone work at the copy root."""
    if clone:
        cp = run_cmd(["git", "clone", "--quiet", ROOT, dest])
        if cp.returncode != 0:
            raise RuntimeError("git clone failed: %s" % (cp.stderr or "").strip())
        return "git clone (HEAD only)"
    shutil.copytree(ROOT, dest, ignore=IGNORE)  # .git is copied on purpose
    if not os.path.exists(os.path.join(dest, ".git")):
        for argv in (
            ["git", "-C", dest, "init", "-q"],
            ["git", "-C", dest, "add", "-A"],
            [
                "git",
                "-C",
                dest,
                "-c",
                "user.name=matrix",
                "-c",
                "user.email=matrix@invalid",
                "commit",
                "-q",
                "-m",
                "matrix",
            ],
        ):
            cp = run_cmd(argv)
            if cp.returncode != 0:
                raise RuntimeError(
                    "git could not initialise the copy (%s): %s"
                    % (" ".join(argv[3:]), (cp.stderr or "").strip())
                )
        return "working-tree copy (fresh git history inside the copy)"
    return "working-tree copy (uncommitted edits included)"


def suite_env(binary, nested):
    env = dict(os.environ)  # inherited verbatim: the harness's own hooks survive
    env["BR_TMUX"] = binary
    if not nested:
        env[RELEASE_INNER] = "1"  # the matrix already is a fresh-copy run
    return env


def run_suite(cwd, binary, timeout, nested):
    return subprocess.run(
        DISCOVERY,
        cwd=cwd,
        env=suite_env(binary, nested),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def self_check(copy_root, env):
    """(TMUX_BIN, PATH) as the copied harness resolves them, proving the harness
    binary and the product PATH agree."""
    cp = run_cmd([sys.executable, "-B", "-c", SELFCHECK], cwd=os.path.join(copy_root, "tests"), env=env)
    if cp.returncode == 0:
        lines = cp.stdout.strip().splitlines()
        return (lines[0] if lines else ""), (lines[1] if len(lines) > 1 else "")
    return "", "self-check failed rc=%d: %s" % (cp.returncode, (cp.stderr or cp.stdout).strip()[:200])


def summarize(cp):
    lines = cp.stderr.strip().splitlines()
    last = lines[-1] if lines else ""
    m = RAN.search(cp.stderr)
    if cp.returncode == 0 and last == "OK":  # "OK (skipped=n)" is NOT a pass
        verdict = "pass"
    elif last.startswith("OK ("):
        verdict = "skipped"
    elif last.startswith("FAILED"):
        verdict = "fail"
    else:
        verdict = "harness error"
    counts = {k: int(v) for k, v in COUNTS.findall(last)}
    reds = {}
    for module, status in FAILLINE.findall(cp.stderr):
        reds.setdefault(module, {})
        reds[module][status] = reds[module].get(status, 0) + 1
    return {
        "verdict": verdict,
        "tests": int(m.group(1)) if m else None,
        "suite_seconds": float(m.group(2)) if m else None,
        "counts": counts,
        "summary": last,
        "notes": NOTE.findall(cp.stdout),
        "reds": reds,
    }


def write_logs(log_dir, token, row):
    os.makedirs(log_dir, exist_ok=True)
    for stream in ("stdout", "stderr"):
        with open(os.path.join(log_dir, "%s.%s.log" % (token, stream)), "w", encoding="utf-8") as log:
            log.write(row.get("_" + stream) or "")


def run_one(entry, args, tmp_root):
    binary, version = entry
    started = time.monotonic()
    row = {
        "binary": binary,
        "version": version,
        "os": os_uname_string(),
        "verdict": None,
        "tests": None,
        "suite_seconds": None,
        "counts": {},
        "summary": "",
        "notes": [],
        "reds": {},
        "rc": None,
        "_stdout": "",
        "_stderr": "",
        "selfcheck": ("", ""),
        "copy_mode": "",
        "wall": 0.0,
    }
    if version is None:  # tmux -V unusable: a row, then continue
        row["verdict"] = "binary unusable"
        row["summary"] = "tmux -V failed"
        row["wall"] = time.monotonic() - started
        print("[run_matrix] %s: binary unusable" % binary, file=sys.stderr)
        return row
    token = version_token(version)
    copy_dir = os.path.join(tmp_root, "matrix %s" % token)  # spaces on purpose
    os.makedirs(copy_dir)
    checkout = os.path.join(copy_dir, "checkout")
    try:
        print("[run_matrix] %s: copying checkout ..." % version, file=sys.stderr)
        row["copy_mode"] = copy_checkout(checkout, args.clone)
        env = suite_env(binary, args.nested)
        print("[run_matrix] %s: running suite ..." % version, file=sys.stderr)
        try:
            cp = run_suite(checkout, binary, args.timeout, args.nested)
        except subprocess.TimeoutExpired as exc:
            row["verdict"] = "harness error"
            row["summary"] = "timeout after %ds" % args.timeout
            row["_stdout"], row["_stderr"] = as_text(exc.stdout), as_text(exc.stderr)
            row["notes"] = NOTE.findall(row["_stdout"])
        else:
            row.update(summarize(cp))
            row["rc"] = cp.returncode
            row["_stdout"], row["_stderr"] = cp.stdout, cp.stderr
        row["selfcheck"] = self_check(checkout, env)
        row["wall"] = time.monotonic() - started
        if args.log_dir:
            write_logs(args.log_dir, token, row)
        print(
            "[run_matrix] %s: %s (%.1fs wall)" % (version, row["verdict"], row["wall"]),
            file=sys.stderr,
        )
        return row
    finally:
        shutil.rmtree(copy_dir, ignore_errors=True)


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def normalise(line):
    line = re.sub(r"^(\[br4-[a-z-]+\] tmux=)\S+", r"\1X", line)
    return re.sub(r"\b\d+\.\d+\b", "F", line)


def find_reference(rows):
    """The row for the system tmux (the reference for the native-difference diff)."""
    system = shutil.which("tmux")
    if not system:
        return None
    real = os.path.realpath(system)
    for row in rows:
        if os.path.realpath(row["binary"]) == real:
            return row
    return None


def print_dry_run(entries, args):
    print("# tmux version matrix — dry run (no suite run)")
    print("- date: %s" % datetime.now().replace(microsecond=0).isoformat())
    print("- uname -srm: %s" % os_uname_string())
    print("- os: %s" % pretty_name())
    print("- python: %s" % sys.version.split()[0])
    print("- source mode: %s" % ("git clone (HEAD only)" if args.clone else "working-tree copy (uncommitted edits included)"))
    print("- recursion guard: %s" % ("unset (--nested)" if args.nested else RELEASE_INNER + "=1 set (default)"))
    print("- command: `%s`" % shlex.join(DISCOVERY))
    print("- BR_TMUX_BINARIES: %s" % (os.environ.get("BR_TMUX_BINARIES") or "(unset; PATH tmux)"))
    print("- pacman cache: %s" % (args.pacman_cache or "(none)"))
    print("")
    for binary, version in entries:
        print("%s  →  %s" % (binary, version or "unusable (tmux -V failed)"))


def report(rows, args, source_mode):
    out = []
    ref = find_reference(rows)
    out.append("# tmux-bind-repeat release matrix")
    out.append("")
    out.append("- date: %s" % datetime.now().replace(microsecond=0).isoformat())
    out.append("- uname -srm: %s" % os_uname_string())
    out.append("- os: %s" % pretty_name())
    out.append("- python: %s" % sys.version.split()[0])
    out.append("- source mode: %s" % (source_mode or "n/a"))
    out.append("- recursion guard: %s" % ("unset (--nested: the strictest run)" if args.nested else RELEASE_INNER + "=1 set (default: the release clone-suite recursion is short-circuited)"))
    out.append("- command: `%s`" % shlex.join(DISCOVERY))
    out.append("- BR_TMUX_BINARIES: %s" % (os.environ.get("BR_TMUX_BINARIES") or "(unset; PATH tmux)"))
    out.append("- pacman cache: %s" % (args.pacman_cache or "(none)"))
    out.append("- log dir: %s" % (args.log_dir or "(none)"))
    out.append("")
    out.append("| tmux | binary | OS | verdict | tests | failures | errors | skipped | wall s | summary |")
    out.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in rows:
        label = row["version"] or version_token(row["version"])
        counts = row["counts"]
        out.append(
            "| %s | %s | %s | %s | %s | %s | %s | %s | %.1f | %s |" % (
                cell(label),
                cell(row["binary"]),
                cell(row["os"]),
                cell(row["verdict"]),
                cell(row["tests"] if row["tests"] is not None else "-"),
                cell(counts.get("failures", "-")),
                cell(counts.get("errors", "-")),
                cell(counts.get("skipped", "-")),
                row["wall"],
                cell(row["summary"] or "-"),
            )
        )
    out.append("")
    if not args.nested:
        out.append("Every row ran with %s=1 (footnote: the matrix itself already is a fresh-copy run at a path with spaces; use --nested for the strictest run)." % RELEASE_INNER)
        out.append("")
    out.append("## Timing notes")
    out.append("")
    for row in rows:
        label = row["version"] or version_token(row["version"])
        out.append("### %s" % label)
        out.append("")
        sc_tmux, sc_path = row["selfcheck"]
        out.append("- self-check: harness `TMUX_BIN=%s`; workspace `PATH=%s`" % (sc_tmux or "?", sc_path or "?"))
        if row["reds"]:
            for module, statuses in sorted(row["reds"].items()):
                detail = ", ".join("%s %d" % (status, n) for status, n in sorted(statuses.items()))
                out.append("- red/skipped in %s: %s" % (module, detail))
        else:
            out.append("- red/skipped modules: none")
        out.append("- raw `[br4-timing]` lines (%d):" % len(row["notes"]))
        out.append("")
        out.append("```")
        for line in row["notes"]:
            out.append(line)
        if not row["notes"]:
            out.append("(no [br4-timing] lines)")
        out.append("```")
        out.append("")
    out.append("## Native differences vs reference (normalised lines)")
    out.append("")
    out.append("The diff is over normalised lines — the `tmux=` token and every measured float are replaced, since the `%.3f` values are jitter; the per-version blocks above keep the raw lines.")
    out.append("")
    if ref is None or not ref["notes"]:
        out.append("- reference row (the system tmux) missing or produced no `[br4-timing]` lines; no comparison.")
    else:
        ref_norm = {normalise(line) for line in ref["notes"]}
        ref_label = version_token(ref["version"])
        for row in rows:
            if row is ref:
                continue
            label = row["version"] or version_token(row["version"])
            if row["verdict"] == "binary unusable":
                out.append("- %s: binary unusable; no timing lines." % label)
                continue
            row_norm = {normalise(line) for line in row["notes"]}
            only_ref = sorted(ref_norm - row_norm)
            only_row = sorted(row_norm - ref_norm)
            if not only_ref and not only_row:
                out.append("- %s vs %s: identical (%d normalised lines)." % (label, ref_label, len(ref_norm)))
                continue
            out.append("- %s vs %s differs:" % (label, ref_label))
            for line in only_ref:
                out.append("  - only in %s: `%s`" % (ref_label, line))
            for line in only_row:
                out.append("  - only in %s: `%s`" % (label, line))
    return "\n".join(out) + "\n"


def exit_code(rows):
    """0 iff the system-binary row is pass and every row carries a verdict."""
    ref = find_reference(rows)
    if ref is not None and ref["verdict"] == "pass" and all(r["verdict"] in VERDICTS for r in rows):
        return 0
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the release suite per tmux binary and print a Markdown evidence table.",
    )
    parser.add_argument("--dry-run", action="store_true", help="resolve and probe the binaries, print them, run no suite")
    parser.add_argument("--pacman-cache", metavar="DIR", help="also extract every cached tmux-*.pkg.tar.zst")
    parser.add_argument("--clone", action="store_true", help="copy via git clone (HEAD only); default copies the working tree with .git")
    parser.add_argument("--nested", action="store_true", help="leave BIND_REPEAT_RELEASE_INNER unset (strictest run)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, metavar="S", help="per-binary suite timeout (default %d)" % DEFAULT_TIMEOUT)
    parser.add_argument("--log-dir", metavar="DIR", help="write <version>.stdout.log / .stderr.log here")
    args = parser.parse_args(argv)
    if args.pacman_cache and not os.path.isdir(args.pacman_cache):
        parser.error("--pacman-cache %r is not a directory" % args.pacman_cache)  # exit 2
    spec = os.environ.get("BR_TMUX_BINARIES", "").strip()
    tmp_root = tempfile.mkdtemp(prefix="bind repeat matrix ")
    try:
        entries = resolve_binaries(spec, args.pacman_cache, tmp_root)
        if entries is None:
            print("run_matrix: no BR_TMUX_BINARIES and no tmux on PATH", file=sys.stderr)
            return 2
        if args.dry_run:
            print_dry_run(entries, args)
            return 0
        rows = [run_one(entry, args, tmp_root) for entry in entries]
        source_mode = next((r["copy_mode"] for r in rows if r["copy_mode"]), None)
        sys.stdout.write(report(rows, args, source_mode))
        return exit_code(rows)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
