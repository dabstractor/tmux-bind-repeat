"""P1.M3.T4.S1 probes: output discipline, empty HOME, double load, README recipes. Prints one fact per line."""
import glob, os, shlex, shutil, subprocess, sys
sys.path.insert(0, "tests")
import brharness as H

SH = "/bin/sh"
ws = H.Workspace()
try:
    srv = H.Server(ws.socket_path, env=ws.env, root=ws.root)
    srv.start([], "sleep 60")
    co = ws.checkout("checkout with spaces")
    entry = os.path.join(co, H.ENTRY_POINT)

    def tmux_env():
        pid = srv.run("display-message", "-p", "#{pid}").stdout.strip()
        return dict(ws.env, TMUX="%s,%s,0" % (ws.socket_path, pid))

    def by_hand(env):
        return subprocess.run([SH, entry], env=env, capture_output=True, text=True, timeout=30)

    def ours():
        out = srv.run("show-options", "-s", "command-alias").stdout
        idx = [int(i) for i in __import__("re").findall(r"^command-alias\[(\d+)\]", out, __import__("re").M)]
        return sum(1 for i in idx if srv.run("show-options", "-sv", "command-alias[%d]" % i).stdout.startswith("bind-repeat="))

    print("T1 root *.tmux:", [os.path.basename(p) for p in glob.glob(os.path.join(co, "*.tmux"))])
    p = by_hand(tmux_env()); print("T2 by-hand success rc/out/err:", p.returncode, repr(p.stdout), repr(p.stderr))
    print("T2 ready/slot:", srv.run("show-options", "-sv", H.READY).stdout.strip() if hasattr(H, "READY") else srv.run("show-options", "-sv", "@bind-repeat-ready").stdout.strip(), ours())
    env = tmux_env(); env.pop("HOME")
    p = by_hand(env); print("T3 HOME unset rc/out/err:", p.returncode, repr(p.stdout), repr(p.stderr))
    env["HOME"] = ""; p = by_hand(env); print("T3b HOME='' rc/err:", p.returncode, repr(p.stderr))
    p = by_hand({k: v for k, v in tmux_env().items() if k != "TMUX"}); print("T4 TMUX unset:", p.returncode, repr(p.stdout), p.stderr.strip())
    r = srv.load_entrypoint("tpm", co); print("T5 second load (tpm mimic) stdout/err:", repr(r["stdout"]), repr(r["stderr"]), "aliases:", ours())
    cp = srv.run("run-shell", shlex.quote(entry), check=False); print("T6 third load (explicit) rc/out/err:", cp.returncode, repr(cp.stdout), repr(cp.stderr), "aliases:", ours())
    # README literal recipes inside the private HOME
    home = ws.home
    for layout, recipe in ((".config/tmux/plugins/tmux-bind-repeat", "run-shell '~/.config/tmux/plugins/tmux-bind-repeat/bind_repeat.tmux'"),
                           (".tmux/plugins/tmux-bind-repeat", None)):
        dst = os.path.join(home, layout); os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copytree(str(H.REPO_ROOT), dst, ignore=shutil.ignore_patterns(".git", ".pi", "plan", "__pycache__", "*.bin"))
        if recipe:
            cp = srv.run(*shlex.split(recipe), check=False); print("T7 README recipe", recipe[:40], "rc/out/err:", cp.returncode, repr(cp.stdout), repr(cp.stderr), "aliases:", ours())
        else:
            runner = ws.path(H.TPM_FIXTURE); open(runner, "w").write(H.TPM_MIMIC); os.chmod(runner, 0o755)
            srv.run("set-option", "-g", "@plugin", H.PLUGIN_NAME)
            cp = srv.run("run-shell", " ".join(shlex.quote(x) for x in (runner, os.path.join(dst, H.ENTRY_POINT))))
            print("T8 TPM default path load aliases:", ours(), "ready:", srv.run("show-options", "-sv", "@bind-repeat-ready").stdout.strip())
    print("T9 git modes:", subprocess.run(["git", "ls-files", "-s", H.ENTRY_POINT, "scripts/bind-repeat.sh"], capture_output=True, text=True, cwd=H.REPO_ROOT).stdout.split())
    print("T10 sh is:", os.path.realpath("/bin/sh"))
finally:
    srv.stop(); ws.close()
