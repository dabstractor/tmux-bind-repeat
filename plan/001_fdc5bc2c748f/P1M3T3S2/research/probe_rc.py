#!/usr/bin/env python3
"""P1.M3.T3.S2 probe 2 — why a failing alias->run-shell line yields source-file rc 0 (P10) while a plain failing
run-shell yields rc 1 (P5b). Disposable server only. Reproduce: python3 -B plan/001_fdc5bc2c748f/P1M3T3S2/research/probe_rc.py"""
import os, shutil, subprocess, tempfile
tmux = shutil.which("tmux"); here = os.path.dirname(os.path.abspath(__file__))
repo = os.path.normpath(os.path.join(here, "..", "..", "..", "..")); helper = os.path.join(repo, "scripts", "bind-repeat.sh")
d = tempfile.mkdtemp(prefix="br-s2-rc-"); sock = os.path.join(d, "s")
env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")}; env.update(PATH="/usr/bin:/bin", HOME=d)
def t(*a): return subprocess.run([tmux, "-N", "-S", sock, *a], capture_output=True, text=True, env=env, cwd="/")
def w(name, text):
    p = os.path.join(d, name); open(p, "w").write(text); return p
def show(title, cp): print("== %s\n   rc=%d stdout=%r stderr=%r" % (title, cp.returncode, cp.stdout[-160:], cp.stderr[-160:]))
subprocess.run([tmux, "-f", "/dev/null", "-S", sock, "new-session", "-d", "-x", "80", "-y", "24", "sleep 120"], env=env, capture_output=True)
try:
    show("A run-shell -E 'exit 1' alone", t("source-file", w("a.conf", "run-shell -E 'exit 1'\n")))
    show("B failing run-shell then a SUCCESSFUL run-shell", t("source-file", w("b.conf", "run-shell -E 'exit 1'\nrun-shell -E 'true'\n")))
    show("C failing run-shell with a format in the command", t("source-file", w("c.conf", "run-shell -E 'exit 1' '#{socket_path}'\n")))
    t("set-option", "-s", "command-alias[77]", "bind-repeat=run-shell -E \"sh '%s' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\"" % helper)
    show("D bad bind-repeat line alone (last line)", t("source-file", w("d.conf", "bind-repeat Any beta 'display-message -p any'\n")))
    show("E the same expanded form, no alias", t("source-file", w("e.conf", "run-shell -E \"sh '%s' s#{q:socket_path} k#{q:1} t#{q:2} c#{q:3} x#{q:4}\" Any beta 'display-message -p any'\n" % helper)))
    show("F good then bad bind-repeat", t("source-file", w("f.conf", "bind-repeat Up beta 'display-message -p up'\nbind-repeat Any beta 'display-message -p any'\n")))
    show("G bad bind-repeat then a plain set-option", t("source-file", w("g.conf", "bind-repeat Any beta 'display-message -p any'\nset -g @z 1\n")))
    show("H failing run-shell then set-option (control)", t("source-file", w("h.conf", "run-shell -E 'exit 1'\nset -g @y 1\n")))
    show("I run-shell -E failing job WITH args, no format", t("source-file", w("i.conf", "run-shell -E 'exit 1' a b\n")))
    print("   z=%r y=%r" % (t("show-options", "-gv", "@z").stdout, t("show-options", "-gv", "@y").stdout))
finally:
    t("kill-server"); shutil.rmtree(d, ignore_errors=True)
