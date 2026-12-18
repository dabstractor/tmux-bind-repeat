#!/usr/bin/env python3
"""P1.M4.T1.S1 probe 2: real arrow-key bytes, README 'Try it' sequence, vertical split, left-pane-active
semantics, second recorder file for the split pane. python3 -B plan/.../research/probe_resize.py"""

import os
import sys
import time

sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
import brharness  # noqa: E402

GEOM = "#{pane_left} #{pane_top} #{pane_width} #{pane_height} #{pane_active}"
LEFT, RIGHT, UP, DOWN = b"\x1b[D", b"\x1b[C", b"\x1b[A", b"\x1b[B"   # xterm normal-mode arrows


def geom(srv, pane):
    return srv.run("display-message", "-p", "-t", pane, GEOM).stdout.strip()


def active_geom(srv):
    return srv.run("display-message", "-p", GEOM).stdout.strip()


def press(c, key, label, pane):
    before = geom(srv, pane)
    c.send(key)
    after = before
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline and after == before:
        after = geom(srv, pane)
        time.sleep(0.01)
    time.sleep(0.05)
    print("%-26s table=%-16r %s -> %s (settled %s)" % (label, srv.tables().get(c.name), before, after, geom(srv, pane)))
    return geom(srv, pane)


with brharness.Workspace() as ws:
    srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
    try:
        km = brharness.Fixture.alpha_beta()
        srv.start_recorder(km.conf_lines)
        pane1_file = ws.path("pane1.bin")
        pane = srv.run("split-window", "-h", "-P", "-F", "#{pane_id}",
                       "stty raw -echo; cat >> %s" % pane1_file).stdout.strip()
        brharness.wait_until(lambda: os.path.exists(pane1_file))
        print("active pane:", active_geom(srv), "no -t -> same as %s:" % pane, geom(srv, pane))
        lines = ["bind-repeat Left resize-repeat 'resize-pane -L 2'", "bind-repeat Right resize-repeat 'resize-repeat'".replace("'resize-repeat'", "'resize-pane -R 2'"),
                 "bind-repeat , resize-repeat 'resize-pane -L 8'", "bind-repeat . resize-repeat 'resize-pane -R 8'",
                 "bind-repeat Up resizev 'resize-pane -U 2'", "bind-repeat Down resizev 'resize-pane -D 2'"]
        ck = ws.checkout()
        r = srv.load_entrypoint("explicit", ck, declarations=ws.write_declarations(lines))
        assert r["stdout"] == "", r
        c = brharness.PtyClient(srv); c.attach()
        base = geom(srv, pane); print("base %s: %s  %%0: %s" % (pane, base, geom(srv, "%0")))
        # README 'Try it': prefix Left, Right, . quickly -> three adjustments
        c.send(km.prefix); c.wait_table("prefix")
        g1 = press(c, LEFT, "prefix Left (-L 2)", pane)
        g2 = press(c, RIGHT, "bare Right (-R 2)", pane)
        g3 = press(c, b".", "bare . (-R 8)", pane)
        print("tables:", srv.tables())
        c.wait_table("root"); print("expired; tables:", srv.tables())
        c.send(b".")
        brharness.wait_until(lambda: open(pane1_file, "rb").read() == b".")
        print("after expiry: bare . -> split pane file %r; recorder %%0 file %r; geom %s" % (open(pane1_file, "rb").read(), srv.pane_bytes(), geom(srv, pane)))
        # step size leftwards: prefix , then Left then ,
        c.send(km.prefix); c.wait_table("prefix")
        g4 = press(c, b",", "prefix , (-L 8)", pane)
        g5 = press(c, LEFT, "bare Left (-L 2)", pane)
        g6 = press(c, b",", "bare , (-L 8)", pane)
        print("tables:", srv.tables())
        # left pane active: what do -L / -R do there?
        srv.run("select-pane", "-t", "%0")
        print("%%0 active now: no -t ->", active_geom(srv))
        c.send(km.prefix); c.wait_table("prefix"); press(c, RIGHT, "%%0: prefix Right (-R 2)", "%0"); print("   %s: %s" % (pane, geom(srv, pane)))
        c.send(km.prefix); c.wait_table("prefix"); press(c, LEFT, "%%0: prefix Left (-L 2)", "%0"); print("   %s: %s" % (pane, geom(srv, pane)))
        # vertical: split %1 downwards, Up/Down in group resizev
        pane2 = srv.run("split-window", "-v", "-t", pane, "-P", "-F", "#{pane_id}", "sleep 60").stdout.strip()
        print("vertical pane %s geom: %s ; %s: %s" % (pane2, geom(srv, pane2), pane, geom(srv, pane)))
        print("no -t with %s active:" % pane2, active_geom(srv))
        c.send(km.prefix); c.wait_table("prefix"); press(c, UP, "prefix Up (-U 2)", pane2)
        press(c, DOWN, "bare Down (-D 2)", pane2)
        press(c, DOWN, "bare Down (-D 2)", pane2)
        print("final tables:", srv.tables(), "pane1 file:", open(pane1_file, "rb").read())
        c.close()
    finally:
        srv.stop()
