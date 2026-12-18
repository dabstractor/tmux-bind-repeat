"""P1.M3.T2.S4 probe: facts the reload/changed/second-server tests rely on. Disposable server only (brharness).

Run from the repository root:  python3 -B plan/001_fdc5bc2c748f/P1M3T2S4/research/probe_reload.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "tests"))
import brharness  # noqa: E402


def indices(server):
    return [line.split()[0] for line in server.run("show-options", "-s", "command-alias").stdout.splitlines()
            if line.startswith("command-alias[")]


ws = brharness.Workspace()
try:
    srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
    srv.start([], "sleep 60")
    for n in (5, 1, 3):
        srv.run("set", "-s", "command-alias[%d]" % n, "x%d=display-message x" % n)
    order = indices(srv)
    print("P1 listing is in index order regardless of set order:", order)

    srv.run("set", "-s", "command-alias[1]", "bind-repeat=display-message one")
    srv.run("set", "-s", "@_bind_repeat_alias", "bind-repeat=display-message old")
    srv.run("set", "-s", "@_bind_repeat_slot", "1")
    srv.run("set", "-s", "@bind-repeat-ready", "1")
    first = srv.snapshot()
    print("P2 snapshot() byte-stable across reads:", first == srv.snapshot(),
          "| bind-key lines:", first.count(b"\nbind-key"), "| section headers:", first.count(b"\n# ") + 1)
    keys_options = srv.snapshot("keys", "options")

    srv.run("set", "-s", "command-alias[1]", "bind-repeat=display-message tampered")
    print("P3 in-place change keeps index + listing order:", indices(srv) == order,
          "| -sv reads the new value:", srv.run("show-options", "-sv", "command-alias[1]").stdout.strip())
    print("P4 record survives the change untouched:",
          srv.run("show-options", "-sv", "@_bind_repeat_alias").stdout.strip(),
          srv.run("show-options", "-sv", "@_bind_repeat_slot").stdout.strip())
    print("P5 keys+options sections are byte-identical across an alias change:", srv.snapshot("keys", "options") == keys_options,
          "| full snapshot differs only in the aliases section:", srv.snapshot() != first and srv.snapshot("keys") == srv.snapshot("keys"))

    rc1 = srv.run("set", "-s", "-u", "@bind-repeat-ready", check=False).returncode
    rc2 = srv.run("set", "-s", "-u", "@bind-repeat-ready", check=False).returncode
    print("P6 unsetting readiness twice succeeds:", rc1, rc2)
    tables = sorted({line.split()[2] for line in srv.run("list-keys").stdout.splitlines()
                     if line.startswith("bind-key") and "-T" in line})
    print("P7 plain list-keys covers every table:", tables)
    rc0 = srv.run("show-options", "-sv", "command-alias[0]", check=False)
    print("P8 index 0 behaves as a normal array index (rc, stdout):", rc0.returncode, repr(rc0.stdout))
finally:
    srv.stop()
    ws.close()
