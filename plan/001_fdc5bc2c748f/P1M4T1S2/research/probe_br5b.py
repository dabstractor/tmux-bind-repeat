"""Second BR5 probe: fresh entry before every observation. Run from the repository root."""
import sys, time
sys.path.insert(0, "tests"); sys.path.insert(0, "plan/001_fdc5bc2c748f/P1M4T1S2/research")
import brharness  # noqa: E402
from probe_br5 import setup, attach_ro, LEADER, obs, grow  # noqa: E402

CA = b"\x01"
def enter(c, key=b"f", table="gamma"):
    c.wait_table("root"); c.send(CA); c.wait_table("prefix"); c.send(key); c.wait_table(table)
def settle(srv, n=1):
    brharness.wait_until(lambda: len(srv.pane_bytes()) >= n, 1.0); time.sleep(0.15)
def p(decl, conf, fn):
    ws, srv = setup(conf, decl)
    try: fn(srv)
    except Exception as e: print("  ERROR", repr(e)[:200])
    finally: srv.stop(); ws.close()

KM = brharness.Fixture.second_keymap(repeat_ms=2000)
def b1(srv):
    c = brharness.PtyClient(srv); c.attach()
    enter(c); c.send("r"); settle(srv); obs("B1 gamma + bare r (root shortcut)", srv, c)
    c.wait_table("root"); enter(c); c.send(CA); c.wait_table("prefix"); c.send("r"); settle(srv); obs("B1 gamma + C-a then r", srv, c)
    c.wait_table("root"); c.send("x"); settle(srv, 2); obs("B1 bare x in root", srv, c)
    enter(c); c.send(CA); c.wait_table("prefix"); settle(srv, 2); obs("B1 gamma + C-a, then wait", srv, c)
    c.close()
def b2(srv):
    print("  root keys:", srv.run("list-keys", "-T", "root").stdout.strip().replace("\n", " | "))
    c = brharness.PtyClient(srv); c.attach()
    c.send(LEADER); c.wait_table("prefix"); c.send("f"); c.wait_table("gamma"); obs("B2 M-m f", srv, c)
    c.send("r"); settle(srv); obs("B2 gamma + bare r", srv, c)
    c.wait_table("root"); c.send("r"); settle(srv); obs("B2 bare r in root", srv, c)
    c.send(LEADER); c.wait_table("prefix"); c.send("r"); settle(srv); obs("B2 M-m then r", srv, c)
    c.send("x"); settle(srv, 2); obs("B2 bare x in root", srv, c)
    c.send(LEADER); c.wait_table("prefix"); c.send("g"); settle(srv, 3); obs("B2 M-m then g (nonmember)", srv, c)
    enter(c); c.send(LEADER); time.sleep(0.1); obs("B2 gamma + M-m", srv, c)
    c.send("f"); settle(srv, 3); obs("B2   then f", srv, c)
    enter(c); c.send(LEADER); time.sleep(0.1); c.send("g"); settle(srv, 4); obs("B2 gamma + M-m then g", srv, c)
    enter(c); c.send(LEADER); time.sleep(0.1); c.send(LEADER); time.sleep(0.1); obs("B2 gamma + M-m M-m", srv, c)
    c.send("f"); settle(srv, 5); obs("B2   then f", srv, c)
    c.close()
def b3(srv):
    print("  view v:", srv.run("list-keys", "-T", "view").stdout.strip(), "| prefix v:", srv.run("list-keys", "-1", "-T", "prefix", "v").stdout.strip())
    c = brharness.PtyClient(srv); c.attach()
    def mode(): return srv.run("display-message", "-p", "-t", "%0", "#{pane_in_mode}").stdout.strip()
    c.send(CA); c.wait_table("prefix"); c.send("v"); time.sleep(0.2)
    print("  B3 after C-a v: table=%s pane_in_mode=%s" % (srv.tables()[c.name], mode())); obs("B3 C-a v", srv, c)
    c.send("f"); c.send("g"); settle(srv); obs("B3 bare f g in copy-mode", srv, c)
    c.send(CA); settle(srv); obs("B3 C-a in copy-mode", srv, c)
    c.send("q"); c.wait_table("root"); time.sleep(0.1); print("  B3 after q pane_in_mode=%s" % mode()); obs("B3 after q", srv, c)
    c.send("f"); settle(srv, 1); obs("B3 bare f after q", srv, c)
    enter(c); obs("B3 C-a f again", srv, c)
    c.wait_table("root"); c.send(CA); c.wait_table("prefix"); c.send("v"); time.sleep(0.2); c.send("h"); settle(srv, 2); obs("B3 copy-mode + bare h", srv, c)
    c.close()
def b4(srv):
    c = brharness.PtyClient(srv); c.attach()
    enter(c); c.send(b"\x1b[200~g\x1b[201~"); settle(srv); obs("B4 gamma + bracketed paste g", srv, c)
    enter(c); c.send("gg"); time.sleep(0.2); obs("B4 gamma + 'gg' one write", srv, c)
    enter(c); c.send(b"gg"); settle(srv, 5); obs("B4 gamma + b'gg' bytes", srv, c)
    enter(c); c.send("é"); time.sleep(0.2); obs("B4 gamma + é", srv, c)
    enter(c); c.send("€"); time.sleep(0.2); obs("B4 gamma + €", srv, c)
    c.wait_table("root"); c.send("é"); time.sleep(0.2); obs("B4 root + é", srv, c)
    c.close()
def b5(srv):
    w = brharness.PtyClient(srv); w.attach(); ro = attach_ro(srv)
    ro.send(CA); ro.wait_table("prefix"); ro.send("f"); out = ro.read_until("read-only", 2.0); print("  B5 msg:", out[out.find(b"Client"):].decode(errors="replace").strip())
    obs("B5 ro C-a f", srv, ro)
    ro.send("g"); time.sleep(0.2); obs("B5 ro next key g", srv, ro)
    try: ro.read_until("read-only", 0.5); print("  B5 g produced another read-only error")
    except brharness.HarnessError: print("  B5 no second error for g")
    ro.send(CA); ro.wait_table("prefix"); ro.send("f"); out = ro.read_until("read-only", 2.0); print("  B5 second C-a f -> error again, table", srv.tables()[ro.name])
    ro.send(b"\x1b"); time.sleep(0.2); obs("B5 ro Escape", srv, ro)
    w.send(CA); w.wait_table("prefix"); w.send("f"); obs("B5 rw C-a f", srv, ro)
    ro.send("g"); time.sleep(0.1); obs("B5 ro g while rw in gamma", srv, ro)
    ro.close(); w.close()
for name, fn in (("B1", b1), ("B2", b2), ("B3", b3), ("B4", b4), ("B5", b5)):
    print(name)
    if name == "B2":
        p(KM.declarations, ("set -g prefix None", "set -g repeat-time 2000", "bind-key -T root r set-option -ag @trace R", "bind-key -T root M-m switch-client -T prefix"), fn)
    elif name == "B3":
        p(KM.declarations + ("bind-repeat v view 'copy-mode'",), KM.conf_lines, fn)
    else:
        p(KM.declarations, KM.conf_lines, fn)
