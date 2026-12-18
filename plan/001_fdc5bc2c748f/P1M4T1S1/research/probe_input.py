#!/usr/bin/env python3
"""P1.M4.T1.S1 research probe: two clients on the PRODUCT (explicit recipe + alpha/beta declarations) and a
resize fixture on a split window. Run from the repository root:
    python3 -B plan/001_fdc5bc2c748f/P1M4T1S1/research/probe_input.py
Falls back to the hand-written control pair when the entry point is not loadable yet (parallel item)."""

import os
import sys
import time

sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
import brharness  # noqa: E402

GEOM = "#{pane_left} #{pane_top} #{pane_width} #{pane_height} #{pane_active}"


def geom(srv, pane):
    return srv.run("display-message", "-p", "-t", pane, GEOM).stdout.strip()


def product_or_control(ws, srv, km, label):
    """Load the product via the explicit recipe; on failure bind the control pair by hand."""
    ck = ws.checkout()
    dec = ws.write_declarations(km.declarations)
    try:
        r = srv.load_entrypoint("explicit", ck, declarations=dec)
        print("[%s] product loaded via explicit recipe: stdout=%r stderr=%r" % (label, r["stdout"], r["stderr"]))
        print("[%s] alias: %r" % (label, srv.run("show-options", "-sv", "command-alias[0]", check=False).stdout.strip()))
        print("[%s] list-keys -T alpha: %r" % (label, srv.run("list-keys", "-T", "alpha").stdout))
        print("[%s] list-keys -1 -T prefix a: %r" % (label, srv.run("list-keys", "-1", "-T", "prefix", "--", "a", check=False).stdout.strip()))
        return "product"
    except Exception as e:  # noqa: BLE001
        print("[%s] PRODUCT LOAD FAILED (%s: %s) -> hand-written control pair" % (label, type(e).__name__, e))
        for table, keys in km.groups.items():
            for key in keys:
                srv.run("bind-key", "-r", "-T", table, "--", key, "set-option", "-ag", "@trace", key.upper())
                srv.run("bind-key", "-T", "prefix", "--", key, "switch-client", "-T", table, "\\;",
                        "send-keys", "-K", "\\;", "refresh-client")
        return "control"


def two_clients():
    print("=== two clients, alpha/beta, prefix C-b, repeat 600 ===")
    with brharness.Workspace() as ws:
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        try:
            km = brharness.Fixture.alpha_beta()
            srv.start_recorder(km.conf_lines)
            mode = product_or_control(ws, srv, km, "ab")
            a = brharness.PtyClient(srv); a.attach()
            b = brharness.PtyClient(srv); b.attach()
            print("tables:", srv.tables())
            a.send(km.prefix); a.wait_table("prefix")
            a.send("a"); a.wait_table("alpha")
            print("after A prefix a: trace=%r tables=%r pane=%r" % (srv.trace(), srv.tables(), srv.pane_bytes()))
            a.send("b"); print("  (A bare b) trace=%r tables=%r" % (srv.trace(), srv.tables()))
            a.send("d"); a.wait_table("root")
            print("after A bare d (nonmember): trace=%r tables=%r pane=%r" % (srv.trace(), srv.tables(), srv.pane_bytes()))
            a.send("a")
            brharness.wait_until(lambda: srv.pane_bytes() == b"da")
            print("after A bare a (unbound in root): trace=%r pane=%r tables=%r" % (srv.trace(), srv.pane_bytes(), srv.tables()))
            # client B: bare b while nothing active for B
            b.send("b")
            brharness.wait_until(lambda: srv.pane_bytes() == b"dab")
            print("after B bare b (B in root): trace=%r pane=%r tables=%r" % (srv.trace(), srv.pane_bytes(), srv.tables()))
            # A enters alpha again, then B presses b at once: must reach the pane, never fire the group for B
            a.send(km.prefix); a.wait_table("prefix"); a.send("a"); a.wait_table("alpha")
            t0 = time.monotonic()
            b.send("b")
            brharness.wait_until(lambda: srv.pane_bytes() == b"dabb")
            print("A in alpha; B bare b: trace=%r pane=%r tables=%r dt=%.3f" % (srv.trace(), srv.pane_bytes(), srv.tables(), time.monotonic() - t0))
            # B enters beta itself: independent entry point per client
            b.send(km.prefix); b.wait_table("prefix"); b.send("d"); b.wait_table("beta")
            print("B prefix d: trace=%r tables=%r pane=%r" % (srv.trace(), srv.tables(), srv.pane_bytes()))
            b.send("b"); b.wait_table("root")   # nonmember of beta on B
            brharness.wait_until(lambda: srv.pane_bytes() == b"dabbb")
            print("B bare b in beta: trace=%r pane=%r tables=%r" % (srv.trace(), srv.pane_bytes(), srv.tables()))
            # member repeat on B while in beta: d d
            b.send(km.prefix); b.wait_table("prefix"); b.send("d"); b.wait_table("beta")
            b.send("d"); brharness.wait_until(lambda: srv.trace() == "ABAABDD")
            print("B prefix d d: trace=%r tables=%r pane=%r" % (srv.trace(), srv.tables(), srv.pane_bytes()))
            a.close(); b.close()
        finally:
            srv.stop()


def resize():
    print("=== resize fixture: side-by-side panes, README 'Try it' declarations ===")
    with brharness.Workspace() as ws:
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        try:
            km = brharness.Fixture.alpha_beta()   # prefix C-b, repeat 600; groups unused here
            srv.start_recorder(km.conf_lines)
            pane = srv.run("split-window", "-h", "-P", "-F", "#{pane_id}", "sleep 60").stdout.strip()
            print("new pane:", pane, "recorder pane alive:", srv.run("display-message", "-p", "-t", "%0", "#{pane_current_command}").stdout.strip())
            print("window size:", srv.run("display-message", "-p", "#{window_width}x#{window_height}").stdout.strip())
            lines = ["bind-repeat Left resize-repeat 'resize-pane -L 2'", "bind-repeat Right resize-repeat 'resize-pane -R 2'",
                     "bind-repeat , resize-repeat 'resize-pane -L 8'", "bind-repeat . resize-repeat 'resize-pane -R 8'"]
            km2 = brharness.Keymap("resize", b"\x02", {"resize-repeat": "Left"}, {}, 600, None)  # only for the fallback binder
            try:
                ck = ws.checkout()
                dec = ws.write_declarations(lines)
                r = srv.load_entrypoint("explicit", ck, declarations=dec)
                print("product loaded: stdout=%r" % r["stdout"])
                print("list-keys -T resize-repeat:\n%s" % srv.run("list-keys", "-T", "resize-repeat").stdout)
                print("prefix Left: %r" % srv.run("list-keys", "-1", "-T", "prefix", "--", "Left", check=False).stdout.strip())
                print("prefix ,: %r" % srv.run("list-keys", "-1", "-T", "prefix", "--", ",", check=False).stdout.strip())
            except Exception as e:  # noqa: BLE001
                print("PRODUCT LOAD FAILED (%s: %s) -> hand-written pairs" % (type(e).__name__, e))
                for key, cmd in (("Left", "resize-pane -L 2"), ("Right", "resize-pane -R 2"), (",", "resize-pane -L 8"), (".", "resize-pane -R 8")):
                    srv.run("bind-key", "-r", "-T", "resize-repeat", "--", key, *cmd.split())
                    srv.run("bind-key", "-T", "prefix", "--", key, "switch-client", "-T", "resize-repeat", "\\;", "send-keys", "-K", "\\;", "refresh-client")
            c = brharness.PtyClient(srv); c.attach()
            print("client tables:", srv.tables(), "pane %s geom (left top width height active): %r" % (pane, geom(srv, pane)))
            print("recorder pane %0 geom:", geom(srv, "%0"))

            def press(key, label):
                before = geom(srv, pane)
                c.send(key)
                deadline = time.monotonic() + 1.0
                after = before
                while time.monotonic() < deadline:   # bounded: geometry must move
                    after = geom(srv, pane)
                    if after != before:
                        break
                    time.sleep(0.01)
                time.sleep(0.05)  # then a must-not window for a second adjustment
                settled = geom(srv, pane)
                print("%-28s table=%-14r %s -> %s (settled %s)" % (label, srv.tables().get(c.name), before, after, settled))

            c.send(km.prefix); c.wait_table("prefix")
            press("Left", "prefix Left  (-L 2)")
            press("Right", "bare Right  (-R 2)")
            press(".", "bare .      (-R 8)")
            print("tables now:", srv.tables())
            c.wait_table("root")
            print("expired ->", srv.tables())
            press("Right", "bare Right after expiry (text)")
            print("pane_bytes (sleep pane got the text? recorder pane is %%0 -> nothing): %r" % srv.pane_bytes())
            c.send(km.prefix); c.wait_table("prefix")
            press(",", "prefix ,    (-L 8)")
            press("Left", "bare Left  (-L 2)")
            press(",", "bare ,      (-L 8)")
            print("final %s geom: %s   %%0 geom: %s   tables: %r" % (pane, geom(srv, pane), geom(srv, "%0"), srv.tables()))
            c.close()
        finally:
            srv.stop()


if __name__ == "__main__":
    two_clients()
    resize()
