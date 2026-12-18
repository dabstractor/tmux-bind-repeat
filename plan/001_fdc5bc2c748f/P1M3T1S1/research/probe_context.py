"""P1.M3.T1.S1 probe: entry-point resolution + fail-closed facts on a private server.

Run: env -u TMUX python3 -B plan/.../research/probe_context.py   (never against the live server)
"""
import os
import shlex
import stat
import subprocess
import sys

sys.path.insert(0, "tests")
import brharness  # noqa: E402

SH = "/bin/sh"
CHECK = r'''
TMUX_BIN=tmux
SOCKET=${TMUX%%,*}
rest=${TMUX#*,}
pid=${rest%%,*}
n=${rest#*,}
case $TMUX in ''|,*) fail=1 ;; esac
case $rest in "$TMUX"|''|,*) fail=1 ;; esac
case $pid in ''|*,*) fail=1 ;; esac
case $n in "$rest"|''|*,*) fail=1 ;; esac
fail=${fail-}
'''


def sh(code, **kw):
    return subprocess.run([SH, "-c", code], env=dict(os.environ, **kw), capture_output=True, text=True)


print("## 1. comma-triple validation (case patterns)")
for v in ["", ",", "abc", "abc,1", ",1,0", "abc,1,0", "/tmp/a b/s.sock,603788,0", "abc,1,", "a,,0", "a,b,c,d"]:
    kw = {"TMUX": v} if v != "<unset>" else {}
    env = {"PATH": "/usr/bin:/bin"}
    env.update({k: v for k, v in kw.items()})
    cp = subprocess.run([SH, "-c", CHECK + 'printf "fail=%s socket=%s\\n" "${fail-0}" "$SOCKET"'],
                        env=env, capture_output=True, text=True)
    print("  %-28r -> %s" % (v, cp.stdout.strip() or cp.stderr.strip()))

print("## 2. unset TMUX with set -u")
cp = subprocess.run([SH, "-c", "set -u; case ${TMUX-} in '') echo unset-ok;; *) echo set;; esac"],
                    env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
print("  ", cp.stdout.strip(), cp.stderr.strip())

print("## 3. dirname/pwd -P from a spaced path, other cwd, dir symlink")
ws = brharness.Workspace()
try:
    plug = ws.path("plug ins", "tmux-bind-repeat")
    os.makedirs(plug)
    entry = os.path.join(plug, "bind_repeat.tmux")
    open(entry, "w").write("#!/bin/sh\n")
    os.chmod(entry, 0o755)
    link = ws.path("linked")
    os.symlink(plug, link)
    RESOLVE = 'PLUGIN_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || exit 3; printf "%s\\n" "$PLUGIN_DIR"'
    for argv, cwd in (([entry], ws.root), ([SH, "-c", RESOLVE, entry], "/"), ([SH, "-c", RESOLVE, os.path.join(link, "bind_repeat.tmux")], "/")):
        cp = subprocess.run(argv, cwd=cwd, env=ws.env, capture_output=True, text=True)
        print("   rc=%d out=%r" % (cp.returncode, cp.stdout.strip()))

    print("## 4. EXIT-trap dump survives the script's own exit 1 (DUMP pattern)")
    DUMP = 'trap \'printf "DUMP %s|%s|rc=%s\\n" "${PLUGIN_DIR-}" "${SOCKET-}" "$?"\' 0; . "$0"'
    body = RESOLVE.replace('printf "%s\\n" "$PLUGIN_DIR"', "") + '\ncase ${TMUX-} in *) SOCKET=${TMUX%%,*};; esac\necho "tmux-bind-repeat: boom" >&2; exit 1\n'
    d = ws.path("dump.sh")
    open(d, "w").write(body)
    cp = subprocess.run([SH, "-c", DUMP, d], env=dict(ws.env, TMUX="/x/y.sock,1,0"), capture_output=True, text=True)
    print("   rc=%d out=%r err=%r" % (cp.returncode, cp.stdout.strip(), cp.stderr.strip()))

    print("## 5. server-side: PATH shim intercepts tmux inside run-shell jobs; TMUX triple; source-file of a sh program")
    shim = ws.path("shim")
    os.mkdir(shim)
    log = ws.path("tmux.argv")
    open(os.path.join(shim, "tmux"), "w").write('#!/bin/sh\n{ printf \'%s\\0\' "$@"; printf \'\\n\'; } >> "' + log + '"\nexit 0\n')
    os.chmod(os.path.join(shim, "tmux"), 0o755)
    ws2 = brharness.Workspace(PATH=shim + os.pathsep + "/usr/bin:/bin")
    try:
        srv = brharness.Server(ws2.socket_path, env=ws2.env, root=ws2.root)
        srv.start([], "sleep 60")
        try:
            ck = ws2.checkout()
            real = os.path.join(ck, brharness.ENTRY_POINT)
            open(real, "w").write("#!/bin/sh\nprintf '%s\\n' \"$TMUX\" > \"" + ws2.root + "/captured\"\ntmux -N -S \"${TMUX%%,*}\" display-message -p ok\ntmux display-message -p default-server\n")
            os.chmod(real, 0o755)
            r = srv.load_entrypoint("explicit", ck)
            print("   explicit rc/stdout/stderr:", r["stdout"] == "", repr(r["stderr"]))
            print("   job TMUX:", open(ws2.path("captured")).read().strip(), "| socket_path:", ws2.socket_path)
            print("   shim log:", open(log).read().replace("\0", " ").replace("\n", " || ").strip())
            # source-file of a /bin/sh program: what does tmux do?
            src = ws2.path("prog.tmux")
            open(src, "w").write("#!/bin/sh\nset -u\nTMUX_BIN=tmux\ncase ${TMUX-} in *) echo hi ;; esac\n")
            before = len(open(log).read())
            cp = srv.run("source-file", src, check=False)
            print("   source-file rc=%d stderr=%r shim-calls-during=%d" % (cp.returncode, cp.stderr.strip(), open(log).read()[before:].count("\n")))
        finally:
            srv.stop()
    finally:
        ws2.close()
finally:
    ws.close()
print("## 6. tmux -N -S <nonexistent> -V")
cp = subprocess.run([brharness.TMUX_BIN, "-N", "-S", "/nonexistent/x.sock", "-V"], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
print("   rc=%d out=%r err=%r" % (cp.returncode, cp.stdout.strip(), cp.stderr.strip()))
