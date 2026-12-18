#!/usr/bin/env python3
"""P1.M3.T3.S1 probe: how tmux 3.8a presents @bind-repeat-file, and the /bin/sh pattern that refuses it.

Runs against a PRIVATE, disposable server (never the default socket). Reproduce:
    python3 -B plan/001_fdc5bc2c748f/P1M3T3S1/research/probe_file.py | tee plan/001_fdc5bc2c748f/P1M3T3S1/research/probe_file.log
"""
import os
import pathlib
import shutil
import subprocess
import tempfile

TMUX = shutil.which("tmux")
root = tempfile.mkdtemp(prefix="brprobe-file-")
sock = os.path.join(root, "s")
conf = pathlib.Path(root, "repeat-keys.conf")
conf.write_text("display-message -p probe-file\n", encoding="utf-8")
pathlib.Path(root, "a dir").mkdir()


def run(*argv, check=True):
    proc = subprocess.run([TMUX, "-S", sock, *argv], capture_output=True, text=True)
    print("$ tmux", " ".join(argv), "-> rc", proc.returncode, "out", repr(proc.stdout), "err", repr(proc.stderr.strip()))
    if check and proc.returncode:
        raise SystemExit("probe command failed")
    return proc


server = subprocess.run([TMUX, "-S", sock, "-f", "/dev/null", "new-session", "-d", "-x", "80", "-y", "24", "sleep 60"],
                        capture_output=True, text=True)
try:
    print("tmux -V:", subprocess.run([TMUX, "-V"], capture_output=True, text=True).stdout.strip())
    print("\nP1 unset option, -gv (what load_file issues):")
    run("show-options", "-gv", "@bind-repeat-file", check=False)

    print("\nP2 a value with a space, read back raw (-v prints the value unquoted):")
    run("set", "-g", "@bind-repeat-file", "/tmp/x y.conf")
    run("show-options", "-gv", "@bind-repeat-file")
    run("show-options", "-g", "@bind-repeat-file")

    print("\nP3 empty string is a SET option: exit 0, empty value:")
    run("set", "-g", "@bind-repeat-file", "")
    run("show-options", "-gv", "@bind-repeat-file")
    run("show-options", "-g", "@bind-repeat-file")

    print("\nP4 unset with -g -u, then read: exit 1 again:")
    run("set", "-g", "-u", "@bind-repeat-file")
    run("show-options", "-gv", "@bind-repeat-file", check=False)

    print("\nP5 tmux expands $HOME itself when the CLI/config passes it literally (single-quoted for the shell):")
    proc = subprocess.run([TMUX, "-S", sock, "set", "-g", "@bind-repeat-file", '"$HOME/rk.conf"'], capture_output=True, text=True)
    print("  set rc", proc.returncode, repr(proc.stderr.strip()))
    run("show-options", "-gv", "@bind-repeat-file")
    proc = subprocess.run([TMUX, "-S", sock, "set", "-g", "@bind-repeat-file", "'$HOME/rk.conf'"], capture_output=True, text=True)
    print("  single-quoted-in-tmux set rc", proc.returncode, repr(proc.stderr.strip()))
    run("show-options", "-gv", "@bind-repeat-file")
    run("set", "-g", "-u", "@bind-repeat-file")

    print("\nP6 glob characters are stored verbatim; show-options -g lists the option (it is in snapshot('options')):")
    run("set", "-g", "@bind-repeat-file", "/etc/*.conf")
    run("show-options", "-gv", "@bind-repeat-file")
    listed = run("show-options", "-g").stdout
    print("  listed under show-options -g:", [line for line in listed.splitlines() if "bind-repeat" in line])
    run("set", "-g", "-u", "@bind-repeat-file")
    listed = run("show-options", "-g").stdout
    print("  after unset:", [line for line in listed.splitlines() if "bind-repeat" in line])

    print("\nP7 source-file on a relative / glob / missing path from the server (why the entry refuses them first):")
    for path in ("repeat-keys.conf", str(root) + "/*.conf", str(root) + "/nope.conf", str(root) + "/a dir", str(conf)):
        run("source-file", path, check=False)
    run("set", "-g", "-u", "@bind-repeat-file")

    print("\nP8 the POSIX sh refusal pattern `*'*'*|*'?'*|*'['*` and the absolute test `/*`:")
    pattern = r'''
for f in "$@"; do
    bad=''
    case $f in /*) ;; *) bad=abs ;; esac
    case $f in *'*'*|*'?'*|*'['*) bad="${bad:+$bad+}glob" ;; esac
    printf '%-28s -> %s\n' "$f" "${bad:-ok}"
done'''
    subprocess.run(["/bin/sh", "-c", pattern, "sh", "/a.conf", "a.conf", "~/a.conf", "$HOME/a.conf", "/x/*.conf", "/x/?.conf",
                    "/x/[a].conf", "/x/].conf", "/x/a.conf ", "/x/*[?"], check=True)
finally:
    subprocess.run([TMUX, "-S", sock, "kill-server"], capture_output=True)
    shutil.rmtree(root, ignore_errors=True)
