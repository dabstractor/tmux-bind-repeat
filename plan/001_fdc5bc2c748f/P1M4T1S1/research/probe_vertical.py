import os, sys, time
sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
import brharness
GEOM = "#{pane_left} #{pane_top} #{pane_width} #{pane_height}"
UP, DOWN = b"\x1b[A", b"\x1b[B"
def geom(srv, pane): return srv.run("display-message", "-p", "-t", pane, GEOM).stdout.strip()
def press(c, key, label, pane):
    b = geom(srv, pane); c.send(key); a = b
    dl = time.monotonic() + 1.0
    while time.monotonic() < dl and a == b:
        a = geom(srv, pane); time.sleep(0.01)
    time.sleep(0.05)
    print("%-24s table=%-12r %s -> %s (settled %s)" % (label, srv.tables().get(c.name), b, a, geom(srv, pane)))
with brharness.Workspace() as ws:
    srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
    try:
        km = brharness.Fixture.alpha_beta()
        srv.start_recorder(km.conf_lines)
        pane = srv.run("split-window", "-v", "-P", "-F", "#{pane_id}", "sleep 60").stdout.strip()
        lines = ["bind-repeat Up resizev 'resize-pane -U 2'", "bind-repeat Down resizev 'resize-pane -D 3'"]
        srv.load_entrypoint("explicit", ws.checkout(), declarations=ws.write_declarations(lines))
        c = brharness.PtyClient(srv); c.attach()
        print("window", srv.run("display-message", "-p", "#{window_width}x#{window_height}").stdout.strip(), "pane %s:" % pane, geom(srv, pane), "%0:", geom(srv, "%0"))
        c.send(km.prefix); c.wait_table("prefix"); press(c, UP, "prefix Up (-U 2)", pane)
        press(c, DOWN, "bare Down (-D 3)", pane)
        print("%0:", geom(srv, "%0"), "tables", srv.tables())
        c.wait_table("root")
        c.send(km.prefix); c.wait_table("prefix"); press(c, DOWN, "prefix Down (-D 3)", pane)
        print("%0:", geom(srv, "%0"))
        c.close()
    finally:
        srv.stop()
