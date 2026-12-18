"""Third BR5 probe: leader during a group; copy mode step by step."""
import sys, time
sys.path.insert(0, "tests"); sys.path.insert(0, "plan/001_fdc5bc2c748f/P1M4T1S2/research")
import brharness  # noqa: E402
from probe_br5 import setup, LEADER, obs  # noqa: E402
CA = b"\x01"
KM = brharness.Fixture.second_keymap(repeat_ms=2000)
def snap(label, srv, c):
    time.sleep(0.05); obs(label, srv, c)
def b6(srv):
    c = brharness.PtyClient(srv); c.attach()
    c.wait_table("root"); c.send(LEADER); c.wait_table("prefix"); c.send("f"); c.wait_table("gamma")
    c.send(LEADER); snap("B6 gamma + M-m", srv, c)
    c.send("f"); time.sleep(0.15); obs("B6   then f", srv, c)
    c.wait_table("root"); c.send(LEADER); c.wait_table("prefix"); c.send("f"); c.wait_table("gamma")
    c.send(LEADER); time.sleep(0.15); obs("B6 gamma + M-m after 0.15s", srv, c)
    c.send("g"); time.sleep(0.15); obs("B6   then g", srv, c)
    c.wait_table("root"); c.send(LEADER); c.wait_table("prefix"); c.send("f"); c.wait_table("gamma")
    c.send(LEADER); time.sleep(0.05); c.send(LEADER); time.sleep(0.15); obs("B6 gamma + M-m M-m", srv, c)
    c.send("f"); time.sleep(0.15); obs("B6   then f", srv, c)
    c.close()
def b7(srv):
    print("  copy-mode q:", srv.run("list-keys", "-T", "copy-mode", "q").stdout.strip(), "| mode-keys:", srv.run("show-options", "-gv", "mode-keys").stdout.strip())
    def mode(): return srv.run("display-message", "-p", "-t", "%0", "#{pane_in_mode}").stdout.strip()
    c = brharness.PtyClient(srv); c.attach()
    c.send(CA); c.wait_table("prefix"); c.send("v"); c.wait_table("view"); time.sleep(0.1)
    print("  B7 after C-a v: pane_in_mode=%s" % mode()); obs("B7 C-a v", srv, c)
    c.send("f"); snap("B7 bare f (gamma member)", srv, c)
    c.send("g"); snap("B7 bare g", srv, c)
    c.send("q"); time.sleep(0.15); print("  B7 after q: pane_in_mode=%s" % mode()); obs("B7 after q", srv, c)
    c.send("f"); time.sleep(0.15); obs("B7 bare f after q", srv, c)
    c.wait_table("root"); c.send(CA); c.wait_table("prefix"); c.send("f"); brharness.wait_until(lambda: srv.trace() == "F"); obs("B7 C-a f", srv, c)
    c.wait_table("root"); c.send(CA); c.wait_table("prefix"); c.send("v"); c.wait_table("view"); time.sleep(0.1)
    c.send("h"); snap("B7 copy-mode + bare h", srv, c)
    c.send("q"); time.sleep(0.15); print("  B7 after q: pane_in_mode=%s" % mode()); obs("B7 after q", srv, c)
    c.send("x"); time.sleep(0.15); obs("B7 bare x after q", srv, c)
    c.close()
for name, decl, conf, fn in (("B6", KM.declarations, ("set -g prefix None", "set -g repeat-time 2000", "bind-key -T root r set-option -ag @trace R", "bind-key -T root M-m switch-client -T prefix"), b6),
                             ("B7", KM.declarations + ("bind-repeat v view 'copy-mode'",), KM.conf_lines, b7)):
    print(name); ws, srv = setup(conf, decl)
    try: fn(srv)
    except Exception as e: print("  ERROR", repr(e)[:200])
    finally: srv.stop(); ws.close()
