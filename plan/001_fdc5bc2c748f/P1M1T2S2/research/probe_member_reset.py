"""Probe 3: does a DIFFERENT member key pressed inside the window reset the timer (with initial-repeat-time),
or leave the first key's timer running? sleep is research-only."""
import sys, time
sys.path.insert(0, "/home/dustin/.config/tmux/plugins/tmux-bind-repeat/tests")
import brharness as b
from probe_expiry import bind
for I, Rv, wait in ((600, 150, 0.3), (600, 600, 0.3), (0, 600, 0.3), (150, 600, 0.05)):
    km = b.Fixture.alpha_beta(repeat_ms=Rv, initial_ms=I)
    ws = b.Workspace()
    try:
        srv = b.Server(ws.socket_path, env=ws.env, root=ws.root)
        try:
            srv.start_recorder(km.conf_lines); bind(srv, km)
            c = b.PtyClient(srv); c.attach()
            tbl = lambda: srv.tables()[c.name]
            c.send(km.prefix); c.wait_table("prefix"); c.send("a"); c.wait_table("alpha")
            time.sleep(wait); assert tbl() == "alpha"
            t0 = time.monotonic(); c.send("b"); c.wait_table("alpha")
            el = c.wait_table("root"); el = round(time.monotonic() - t0, 3)
            print("I=%d R=%d wait=%.2f then DIFFERENT key b: expiry_from_b=%.3f trace=%r [reset+initial=%.2f untouched=%.2f reset+repeat=%.2f]"
                  % (I, Rv, wait, el, srv.trace(), I / 1000.0, I / 1000.0 - wait, Rv / 1000.0))
            c.close()
        finally:
            srv.stop()
    finally:
        ws.close()
