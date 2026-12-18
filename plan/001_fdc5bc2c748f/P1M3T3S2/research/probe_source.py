#!/usr/bin/env python3
"""P1.M3.T3.S2 probe — how tmux reports source-file failures.

Private disposable server only (-f /dev/null, private socket, empty HOME, no TMUX/TMUX_PANE). Nothing here touches
the checkout except reading scripts/bind-repeat.sh (the adapter talks only to the socket it is given).
Reproduce: python3 -B plan/001_fdc5bc2c748f/P1M3T3S2/research/probe_source.py | diff - research/probe_source.log
"""
import os
import shutil
import subprocess
import tempfile

tmux = shutil.which("tmux")
here = os.path.dirname(os.path.abspath(__file__))
repo = os.path.normpath(os.path.join(here, "..", "..", "..", ".."))
helper = os.path.join(repo, "scripts", "bind-repeat.sh")
d = tempfile.mkdtemp(prefix="br-s2-probe-")
sock = os.path.join(d, "s")
env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}
env["PATH"] = "/usr/bin:/bin"
env["HOME"] = d


def t(*args):
    return subprocess.run([tmux, "-N", "-S", sock, *args], capture_output=True, text=True, env=env, cwd="/")


def show(title, cp):
    print("== %s" % title)
    print("   rc=%d stdout=%r stderr=%r" % (cp.returncode, cp.stdout, cp.stderr))


def opt(name):
    return t("show-options", "-gv", name).stdout.rstrip("\n")


def write(name, text, mode=None):
    path = os.path.join(d, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    if mode is not None:
        os.chmod(path, mode)
    return path


srv = subprocess.run([tmux, "-f", "/dev/null", "-S", sock, "new-session", "-d", "-x", "80", "-y", "24", "sleep 300"],
                     env=env, capture_output=True, text=True)
print("server rc", srv.returncode, repr(srv.stderr), "tmux", subprocess.run([tmux, "-V"], capture_output=True, text=True).stdout.strip())
try:
    show("P1 good file", t("source-file", write("good.conf", "set -g @probe_a 1\nset -g @probe_b 2\n")))
    print("   a=%r b=%r" % (opt("@probe_a"), opt("@probe_b")))

    show("P2 parse error on line 2 of 3", t("source-file", write("bad.conf", "set -g @p1 x\nthis-is-not-a-command\nset -g @p2 y\n")))
    print("   p1=%r p2=%r" % (opt("@p1"), opt("@p2")))

    show("P3 runtime error on line 2 of 3", t("source-file", write("rt.conf", "set -g @q1 1\nselect-window -t :999\nset -g @q2 2\n")))
    print("   q1=%r q2=%r" % (opt("@q1"), opt("@q2")))

    show("P4 two parse errors (lines 1 and 3)", t("source-file", write("two.conf", "nope-1\nset -g @r1 1\nnope-2\n")))
    print("   r1=%r" % opt("@r1"))

    failsh = write("fail.sh", "#!/bin/sh\necho out\nprintf 'tmux-bind-repeat: inner problem\\n' >&2\nexit 1\n", 0o755)
    show("P5a sync run-shell failing on line 2, no -E", t("source-file", write("rs.conf", "set -g @s1 1\nrun-shell '%s'\nset -g @s2 2\n" % failsh)))
    print("   s1=%r s2=%r" % (opt("@s1"), opt("@s2")))
    show("P5b sync run-shell -E failing on line 2", t("source-file", write("rsE.conf", "set -g @t1 1\nrun-shell -E '%s'\nset -g @t2 2\n" % failsh)))
    print("   t1=%r t2=%r" % (opt("@t1"), opt("@t2")))

    show("P6a set -g flag", t("set-option", "-g", "@_bind_repeat_sourcing", "1"))
    show("P6b read -gv", t("show-options", "-gv", "@_bind_repeat_sourcing"))
    show("P6g -sv read of the -g option (scope check)", t("show-options", "-sv", "@_bind_repeat_sourcing"))
    job = write("job.sh", "#!/bin/sh\nprintf 'TMUX=%%s\\n' \"${TMUX-}\"\nexec %s -N -S %s show-options -gv @_bind_repeat_sourcing\n" % (tmux, sock), 0o755)
    show("P6c read from a run-shell -E job inside a sourced file (flag set)", t("source-file", write("flag.conf", "run-shell -E '%s'\n" % job)))
    show("P6d unset -gu", t("set-option", "-gu", "@_bind_repeat_sourcing"))
    show("P6e read after unset", t("show-options", "-gv", "@_bind_repeat_sourcing"))
    show("P6f unset when already unset", t("set-option", "-gu", "@_bind_repeat_sourcing"))

    guard = write("guard.sh", "#!/bin/sh\n[ \"$(%s -N -S %s show-options -gv @_bind_repeat_sourcing 2>/dev/null)\" = 1 ] && { printf 'tmux-bind-repeat: declarations file must not load the plugin or TPM\\n' >&2; exit 1; }\necho ok\n" % (tmux, sock), 0o755)
    rec = write("rec.conf", "set -g @u1 1\nrun-shell -E '%s'\nset -g @u2 2\n" % guard)
    t("set-option", "-g", "@_bind_repeat_sourcing", "1")
    show("P7a emulated recursion, flag set (-E)", t("source-file", rec))
    print("   u1=%r u2=%r" % (opt("@u1"), opt("@u2")))
    t("set-option", "-gu", "@_bind_repeat_sourcing")
    show("P7b same file, flag unset", t("source-file", rec))
    rec2 = write("rec2.conf", "run-shell '%s'\n" % guard)
    t("set-option", "-g", "@_bind_repeat_sourcing", "1")
    show("P7c emulated recursion, flag set (no -E)", t("source-file", rec2))
    t("set-option", "-gu", "@_bind_repeat_sourcing")
    rec3 = write("rec3.conf", "run-shell -E '%s'\nrun-shell -E '%s'\n" % (guard, guard))
    t("set-option", "-g", "@_bind_repeat_sourcing", "1")
    show("P7d two failing lines (joined with '; '?)", t("source-file", rec3))
    t("set-option", "-gu", "@_bind_repeat_sourcing")

    show("P8a missing file", t("source-file", os.path.join(d, "nope.conf")))
    show("P8b directory", t("source-file", d))

    val = "bind-repeat=run-shell -E \"sh '%s' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\"" % helper
    show("P9a write alias directly", t("set-option", "-s", "command-alias[77]", val))
    show("P9b source declarations (alias expanded at parse time of the NEW parse)",
         t("source-file", write("dec.conf", "bind-repeat Left alpha 'display-message -p left'\nbind-repeat Right alpha 'display-message -p right'\n")))
    show("P9c list-keys -T alpha", t("list-keys", "-T", "alpha"))
    show("P9d list-keys -T prefix", t("list-keys", "-T", "prefix"))

    dec2 = write("dec2.conf", "bind-repeat Up beta 'display-message -p up'\nbind-repeat Any beta 'display-message -p any'\nbind-repeat Down beta 'display-message -p down'\n")
    show("P10 source with a bad declaration on line 2 (Any is not a key)", t("source-file", dec2))
    show("P10 list-keys -T beta", t("list-keys", "-T", "beta"))
    show("P10 list-keys -T prefix", t("list-keys", "-T", "prefix"))

    show("P11 adapter direct: what its stderr line looks like",
         subprocess.run(["/bin/sh", helper, "s" + sock, "kAny", "tbeta", "cdisplay-message -p any", "x"], capture_output=True, text=True, env=env))

    show("P12 -q: does quiet change rc/text", t("source-file", "-q", write("q.conf", "nope\n")))
    show("P13 display-message -l with no attached client", t("display-message", "-l", "hello"))
    show("P14 combined capture of a bad source: 2>&1 as the entry will do it",
         subprocess.run("%s -N -S %s source-file %s 2>&1; echo rc=$?" % (tmux, sock, dec2), shell=True, capture_output=True, text=True, env=env, cwd="/"))
finally:
    t("kill-server")
    shutil.rmtree(d, ignore_errors=True)
