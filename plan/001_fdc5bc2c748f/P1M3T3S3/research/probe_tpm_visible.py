#!/usr/bin/env python3
"""P1.M3.T3.S3 research probe: what an attached PTY client sees when @bind-repeat-file fails during a
TPM-like load (the harness mimic: entry run as a program, output discarded, rc swallowed) and during the
explicit recipe (synchronous run-shell from the CLI). Runs the REAL product. The malformed-declaration
cases patch the CHECKOUT COPY in the private workspace with P1.M3.T3.S2's contract block — never the repo.
Run from the repository root: python3 -B plan/001_fdc5bc2c748f/P1M3T3S3/research/probe_tpm_visible.py
"""
import os
import re
import shlex
import subprocess
import sys
import time

sys.path.insert(0, "tests")
import brharness as bh  # noqa: E402

S2_BLOCK = r'''    SOURCING=@_bind_repeat_sourcing
    t set-option -g "$SOURCING" 1
    file_err=$(t source-file "$FILE" 2>&1)
    file_rc=$?
    t set-option -gu "$SOURCING" 2>/dev/null || :
    case $file_err in
        *" returned "[1-9]*) file_rc=1 ;;
    esac
    if [ "$file_rc" -ne 0 ]; then
        [ -n "$file_err" ] || file_err="tmux exited $file_rc"
        gate_fail "failed to source $FILE: ${file_err%%"$LF"*}"
    fi'''
MARKER = '    # P1.M3.T3.S2: source "$FILE" here as ONE tmux argument'


def patch_with_s2_block(checkout):
    """Replace the S2 marker line in the CHECKOUT COPY's entry with the S2 contract block (research only)."""
    path = os.path.join(checkout, bh.ENTRY_POINT)
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(MARKER)]
    assert len(hits) == 1, hits
    lines[hits[0]] = S2_BLOCK
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    subprocess.run(["sh", "-n", path], check=True)
    return path


def tm(sock, *args):
    """Real tmux against the owned socket; never raises."""
    return subprocess.run([bh.TMUX_BIN, "-N", "-S", sock] + list(args), capture_output=True, text=True, timeout=30)


def show(sock, name):
    cp = tm(sock, "show-options", "-sv", name)
    return cp.stdout.rstrip("\n") if cp.returncode == 0 else "<unset rc=%d>" % cp.returncode


def keys(sock, table):
    return tm(sock, "list-keys", "-T", table).stdout


def visible(data):
    """Strip CSI/OSC sequences so the probe log shows what a user would read."""
    text = data.decode("utf-8", "replace")
    text = re.sub(r"\x1b\([[0-9;?]*[A-Za-z]", "", text)
    text = text.replace("\x1b(B", "").replace("\x1b[?12", "")
    return text.replace("\r\n", "\\n")


def seen(client, pattern, timeout=5.0):
    """read_until as a test would call it; then whatever the client drew afterwards (drained after 0.9 s)."""
    started = time.monotonic()
    try:
        data = client.read_until(pattern, timeout)
    except bh.HarnessError as error:
        return "TIMEOUT/ERR (%.2fs): %s" % (time.monotonic() - started, str(error)[-300:])
    elapsed = time.monotonic() - started
    time.sleep(0.9)
    client._drain()
    rest = bytes(client._buf)
    del client._buf[:]
    return "%.2fs tail=%r | AFTER MATCH: %r" % (elapsed, visible(data)[-90:], visible(rest)[:400])


def scenario(title, *, file_text=None, missing=False, patch=False, cols=80, explicit_too=True):
    print("=" * 100)
    print("SCENARIO:", title)
    ws = bh.Workspace()
    srv = bh.Server(ws.socket_path, env=ws.env, root=ws.root)
    client = None
    try:
        srv.start([], "sleep 60")
        sock = ws.socket_path
        checkout = ws.checkout()
        entry = os.path.join(checkout, bh.ENTRY_POINT)
        if patch:
            patch_with_s2_block(checkout)
        if missing:
            decl = ws.path("no-such-file.conf")
        elif file_text is not None:
            decl = ws.path("repeat-keys.conf")   # written by hand: the harness writer takes single-line input
            with open(decl, "w", encoding="utf-8") as handle:
                handle.write(file_text)
        else:
            decl = None
        print("display-time:", tm(sock, "show-options", "-gv", "display-time").stdout.strip(),
              "| tmux:", tm(sock, "-V").stdout.strip())
        client = bh.PtyClient(srv, cols=cols).attach()
        print("client attached:", client.name, "cols", cols)
        # --- TPM-like load: the mimic runs the entry as a program with output discarded, exit swallowed
        started = time.monotonic()
        if missing:   # load_entrypoint refuses a non-file: the README order (option BEFORE the runner) by hand
            srv.run("set-option", "-g", "@plugin", bh.PLUGIN_NAME)
            srv.run("set-option", "-g", "@bind-repeat-file", decl)
            runner = ws.path(bh.TPM_FIXTURE)
            with open(runner, "w", encoding="utf-8") as mimic:
                mimic.write(bh.TPM_MIMIC)
            os.chmod(runner, 0o755)
            cp = srv.run("run-shell", " ".join(shlex.quote(p) for p in (runner, entry)))
            out = {"stdout": cp.stdout, "stderr": cp.stderr}
        else:
            out = srv.load_entrypoint("tpm", checkout, declarations=decl)
        print("TPM-like load: mimic rc 0, elapsed %.2fs, stdout %r stderr %r" % (
            time.monotonic() - started, out["stdout"], out["stderr"]))
        print("  client read_until('tmux-bind-repeat:'):", seen(client, "tmux-bind-repeat:"))
        print("  client read_until('returned')       :", seen(client, "returned", 1.0))
        print("  ready:", show(sock, "@bind-repeat-ready"), "| record slot:", show(sock, "@_bind_repeat_slot"),
              "| alias[1]:", show(sock, "command-alias[1]")[:36], "| sourcing:", repr(show(sock, "@_bind_repeat_sourcing")))
        print("  list-keys -T alpha:", repr(keys(sock, "alpha")))
        print("  list-keys -T prefix:", repr(keys(sock, "prefix")))
        if explicit_too:
            # --- explicit recipe: synchronous run-shell from the CLI, rc NOT swallowed
            started = time.monotonic()
            cp = srv.run("run-shell", shlex.quote(entry), check=False)
            print("EXPLICIT run-shell '<entry>': rc %d, elapsed %.2fs\n  stdout %r\n  stderr %r" % (
                cp.returncode, time.monotonic() - started, cp.stdout[-300:], cp.stderr[-400:]))
            print("  client read_until('tmux-bind-repeat:'):", seen(client, "tmux-bind-repeat:"))
            print("  client read_until('returned')       :", seen(client, "returned", 1.0))
            print("  ready:", show(sock, "@bind-repeat-ready"), "| alias[1]:", show(sock, "command-alias[1]")[:36])
            # what the job's stderr would be when run by hand (what TPM drops)
            env = dict(ws.env)
            env["TMUX"] = "%s,%s,0" % (sock, tm(sock, "display-message", "-p", "#{pid}").stdout.strip())
            hand = subprocess.run([bh.DEFAULT_SHELL, entry], env=env, capture_output=True, text=True, timeout=30)
            print("BY HAND (sh entry with TMUX set): rc %d stdout %r stderr %r" % (
                hand.returncode, hand.stdout, hand.stderr[-300:]))
    finally:
        if client is not None:
            try:
                client.close()
            except Exception as error:  # noqa: BLE001
                print("client close:", error)
        srv.stop()
        ws.close()


GOOD = "bind-repeat Left alpha 'resize-pane -L 2'\n"
MIXED = ("bind-repeat Up alpha 'display-message -p up'\n"
         "bind-repeat Any alpha 'display-message -p any'\n"
         "bind-repeat Down alpha 'display-pane'\n")

scenario("A. missing file, S1 entry as is, 80 cols", missing=True)
scenario("B. missing file, S1 entry as is, 160 cols", missing=True, cols=160, explicit_too=False)
scenario("C. one bad declaration among good ones, S2 block in the COPY, 160 cols", file_text=MIXED, patch=True, cols=160)
scenario("D. same, 80 cols (truncation)", file_text=MIXED, patch=True, explicit_too=False)
scenario("E. valid file, S2 block in the COPY (control: silent)", file_text=GOOD, patch=True)
