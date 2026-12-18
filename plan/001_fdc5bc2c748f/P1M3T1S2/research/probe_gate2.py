"""P1.M3.T1.S2 probe 2: q: candidates, -N run-shell rc, argv quoting, error channels. Private server only."""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "tests"))
os.environ.pop("TMUX", None)
import brharness  # noqa: E402

ws = brharness.Workspace()
try:
    srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
    srv.start([], "sleep 60")
    sock = ws.socket_path

    def t(*a):
        # exactly what t() does in the entry: -N -S SOCKET, captured separately (stdout vs stderr)
        return subprocess.run(["tmux", "-N", "-S", sock, *a], capture_output=True, text=True, env=ws.env, cwd=ws.root)

    for f in ("#{q:pid}", "#{pid}", "#{q:version}", "#{q:#{?pid,a b,a b}}", "#{q:#{?pid,a'b,a'b}}", "#{q:b:pid}",
              "#{q:p8:pid}", "#{?pid,yes,no}", "#{q:socket_path}", "#{q:host}", "#{q:#{version}}", "#{q:#{pid} #{pid}}"):
        cp = t("display-message", "-p", f)
        print("A", repr(f), "->", repr(cp.stdout), "rc", cp.returncode, repr(cp.stderr))

    cp = t("display-message", "plain message without -p")
    print("B display-message no -p, no client: rc", cp.returncode, repr(cp.stdout), repr(cp.stderr))
    cp = t("display-message", "-p", "#{q:x}")
    print("B2 #{q:x}: ", repr(cp.stdout))

    for cmd, args in (("test \"#{1}\" = x", ["x"]), ("test \"#{1}\" = x", ["y"]),
                      ("test \"#{q:1}\" = \"a b\"", ["a b"]), ("test \"#{q:1}\" = \"a b\"", ["a c"]),
                      ("test \"#{1}\" = \"a b\"", ["a b"]), ("printf '[%s]' \"#{q:1}\"; test 0 = 0", ["a b"]),
                      ("test \"#{q:1}\" = a", ["a"]), ("test \"#{q:1}\" = a", ["'"])):
        cp = t("run-shell", cmd, *args)
        print("C run-shell", repr(cmd), args, "-> rc", cp.returncode, "out", repr(cp.stdout), "err", repr(cp.stderr))
    cp = t("run-shell", "printf '%s' \"#{1}\"", "a b", "-E")
    print("C2 -E printf:", repr(cp.stdout), "rc", cp.returncode)
    cp = t("run-shell", "printf '%s' \"#{q:1}\"", "a b", "-E")
    print("C3 -E printf q:1:", repr(cp.stdout), "rc", cp.returncode)
    cp = t("run-shell", "printf '%s' \"#{q:1}\"", "a'b", "-E")
    print("C4 -E printf q:1 quote:", repr(cp.stdout), "rc", cp.returncode)
    cp = t("run-shell", "printf '%s' \"#{q:1}\"", "a b", "-b", "-E")
    print("C5 -b printf:", repr(cp.stdout), "rc", cp.returncode)
    cp = t("show-options", "-s", "command-alias")
    print("D show-options -s command-alias -N: rc", cp.returncode, "lines", cp.stdout.count("\n"), repr(cp.stderr))
    cp = t("-V")
    print("E -N -S sock -V:", repr(cp.stdout), "rc", cp.returncode)
    cp = t("display-message", "-p", "#{q:pid}", ";", "display-message", "-p", "#{pid}")
    print("F list of two -p:", repr(cp.stdout))
    cp = t("display-message", "-p", "#{e|default:}")
    print("G unknown modifier:", repr(cp.stdout), "rc", cp.returncode, repr(cp.stderr))
    cp = t("display-message", "-p", "#{q:pid", )
    print("H unterminated:", repr(cp.stdout), "rc", cp.returncode, repr(cp.stderr))
finally:
    ws.close()
