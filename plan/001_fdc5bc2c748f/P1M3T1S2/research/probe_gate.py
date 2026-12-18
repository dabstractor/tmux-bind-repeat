"""P1.M3.T1.S2 probe: capability-gate facts on a private brharness server (never the live one)."""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "tests"))
for k in ("TMUX",):
    os.environ.pop(k, None)
import brharness  # noqa: E402

ws = brharness.Workspace()
try:
    srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
    srv.start([], "sleep 60")
    sock = ws.socket_path

    def t(*a, check=True):
        return srv.run(*a, check=check)

    v = subprocess.run(["tmux", "-V"], capture_output=True, text=True, env=ws.env)
    print("1 tmux -V:", repr(v.stdout), "rc", v.returncode)
    v2 = t("-V")
    print("2 t -V:", repr(v2.stdout), "rc", v2.returncode)
    v3 = subprocess.run(["tmux", "-N", "-S", "/nonexistent-xyz.sock", "-V"], capture_output=True, text=True, env=ws.env)
    print("3 -N -S nonexistent -V:", repr(v3.stdout), "rc", v3.returncode, repr(v3.stderr))

    def sedver(s):
        mj = re.sub(r"^([0-9]+)\..*", r"\1", s)
        mn = re.sub(r"^[0-9]+\.([0-9]+).*", r"\1", s)
        return mj, mn
    print("4 sed:", [(x, sedver(x)) for x in ("3.8a", "3.4", "3.10", "next-3.9", "3.8", "openbsd-7")])
    sh = ['printf "%s %s\\n" "$(printf %s \'tmux 3.8a\' | sed -E \'s/^tmux ([0-9]+).*/\\1/\')" "$(printf %s \'tmux 3.8a\' | sed -E \'s/^tmux [0-9]+\\.([0-9]+).*/\\1/\')"']
    print("5 sed -E sh:", subprocess.run(["/bin/sh", "-c", *sh], capture_output=True, text=True).stdout.split())

    # sync run-shell exit propagation
    for cmd, args in (("test \"#{1}\" = x'", ["x"]), ("test \"#{1}\" = x'", ["y"])):
        cp = t("run-shell", cmd, *args, check=False)
        print("6 run-shell", cmd, args, "-> rc", cp.returncode, repr(cp.stdout), repr(cp.stderr))
    cp = t("run-shell", "exit 3", check=False)
    print("6b run-shell exit 3 -> rc", cp.returncode, repr(cp.stdout), repr(cp.stderr))
    # alternate proof: write a marker file
    marker = ws.path("ok.marker")
    cp = t("run-shell", "test \"#{1}\" = x && touch \"#{2}\"", "x", marker, check=False)
    print("6c marker:", os.path.exists(marker), "rc", cp.returncode)
    cp = t("run-shell", "test \"#{q:1}\" = x", "x", check=False)
    print("6d q:1 -> rc", cp.returncode)
    cp = t("run-shell", "printf '%s' \"#{1}\"", "a b", check=False)
    print("6e stdout of run-shell printf (sync, no -E):", repr(cp.stdout), "rc", cp.returncode)

    # display-message -p
    cp = t("display-message", "-p", "#{q:x}")
    print("7 display-message -p q:x:", repr(cp.stdout), "rc", cp.returncode)
    for probe in ("'", '"', "\\", "$", "a b", ""):
        cp = t("display-message", "-p", "#{q:" + probe + "}")
        print("7b", repr(probe), "->", repr(cp.stdout.strip()))
    cp = t("display-message", "-p", "#{q:socket_path} #{socket_path} #{pid}")
    print("7c", repr(cp.stdout))
    cp = t("display-message", "-p", "pre#{q:x}")
    print("7d pre#{q:x}:", repr(cp.stdout))
    cp = t("display-message", "-p", "#{q:client_session}")
    print("7e no client format -> rc", cp.returncode, repr(cp.stdout), repr(cp.stderr))

    # show-options
    cp = t("show-options", "-s", "command-alias")
    print("8 show-options -s command-alias (empty):", repr(cp.stdout), "rc", cp.returncode, repr(cp.stderr))
    t("set", "-s", "command-alias[1]", "probe=display-message -p ok")
    cp = t("show-options", "-s", "command-alias")
    print("8b after set:", repr(cp.stdout))
    cp = t("show-options", "-sv", "command-alias[1]")
    print("8c -sv:", repr(cp.stdout))
    cp = t("probe")
    print("8d alias call:", repr(cp.stdout))
    t("set", "-su", "command-alias[1]")

    # ordering: does a failing `display-message` inside a command list abort? and does client exit 1?
    cp = t("display-message", "-p", "#{q:x}", ";", "display-message", "zzz", check=False)
    print("9 list w/ error -> rc", cp.returncode, repr(cp.stdout), repr(cp.stderr))

    # stderr/stdout of a failing client: where do errors go?
    cp = t("display-message", "nosuchvar#{nosuchformat}", check=False)
    print("10 bad format -> rc", cp.returncode, repr(cp.stdout), repr(cp.stderr))
    cp = t("show-options", "-s", "nosuch-option", check=False)
    print("10b nosuch option -> rc", cp.returncode, repr(cp.stdout), repr(cp.stderr))
finally:
    ws.close()
