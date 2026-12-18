"""Fourth BR5 probe: copy mode as a member command, step by step, fresh server per scenario."""
import sys, time
sys.path.insert(0, "tests"); sys.path.insert(0, "plan/001_fdc5bc2c748f/P1M4T1S2/research")
import brharness  # noqa: E402
from probe_br5 import setup, obs  # noqa: E402
CA = b"\x01"
KM = brharness.Fixture.second_keymap(repeat_ms=2000)
DECL = KM.declarations + ("bind-repeat v view 'copy-mode'",)
def run(label, keys):
    ws, srv = setup(KM.conf_lines, DECL)
    try:
        c = brharness.PtyClient(srv); c.attach()
        c.send(CA); c.wait_table("prefix"); c.send("v"); c.wait_table("view"); time.sleep(0.1)
        def mode(): return srv.run("display-message", "-p", "-t", "%0", "#{pane_in_mode}").stdout.strip()
        print("%s: start table=%s mode=%s" % (label, srv.tables()[c.name], mode()))
        for key in keys:
            c.send(key); time.sleep(0.2)
            print("  %-12r -> table=%s mode=%s trace=%r pane=%r" % (key, srv.tables().get(c.name), mode(), srv.trace(), srv.pane_bytes()))
        c.close()
    finally: srv.stop(); ws.close()
run("D1 v then q at once", ["q", CA, "f"])
run("D2 v, bare f, then q", ["f", "q", CA, "f"])
run("D3 v, bare f, Escape", ["f", b"\x1b", "q", CA, "f"])
run("D4 v, bare h, q, q", ["h", "q", "q", CA, "f"])
