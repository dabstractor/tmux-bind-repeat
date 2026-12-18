"""P1.M1.T2.S2 probe: native expiry / initial-vs-repeat intervals incl. zero, root shortcut (tmux 3.8a).
Run: PYTHONPATH=tests python3 -B plan/001_fdc5bc2c748f/P1M1T2S2/research/probe_expiry.py"""
import time
import brharness as b

SEP = "\\;"

def member(key, table, marker):
    return ("bind-key", "-r", "-T", table, "--", key, "set-option", "-ag", "@trace", marker)

def dispatcher(key, table):
    return ("bind-key", "-T", "prefix", "--", key, "switch-client", "-T", table, SEP, "send-keys", "-K", SEP, "refresh-client")

def bind(srv, km):
    for table, keys in km.groups.items():
        for key in keys:
            srv.run(*member(key, table, km.markers()[key]))
            srv.run(*dispatcher(key, table))

def version():
    ws = b.Workspace()
    try:
        srv = b.Server(ws.socket_path, env=ws.env, root=ws.root)
        srv.start_recorder()
        for args in (("-V",), ("display-message", "-p", "#{version}")):
            try:
                print("version", args, "->", repr(srv.run(*args)))
            except Exception as e:
                print("version", args, "-> ERR", e)
        srv.stop()
    finally:
        ws.close()

def scenario(km, I, Rv, tag):
    ws = b.Workspace()
    try:
        srv = b.Server(ws.socket_path, env=ws.env, root=ws.root)
        try:
            srv.start_recorder(km.conf_lines)
            bind(srv, km)
            c = b.PtyClient(srv)
            c.attach()
            tbl = lambda: srv.tables()[c.name]
            first, second = list(km.groups)[0], list(km.groups)[1]
            k1, k2 = km.groups[first][0], km.groups[first][1]
            rootkey = next(iter(km.root), None)
            print("[%s I=%d R=%d] conf=%r" % (tag, I, Rv, km.conf_lines[1:3]))
            # --- entry expiry, monotonic clock started BEFORE send(k1) ---
            c.send(km.prefix); c.wait_table("prefix")
            t0 = time.monotonic(); c.send(k1)
            try:
                seen = round(c.wait_table(first, 0.3), 3)
            except b.HarnessError:
                seen = None
            try:
                e_root = round(c.wait_table("root"), 3)   # wait_table's OWN clock (starts after the observation above)
            except b.HarnessError:
                e_root = "TIMEOUT"
            el = round(time.monotonic() - t0, 3)
            print("  entry: saw_%s=%s wait_root_own_clock=%s elapsed_from_send=%.3f trace=%r table=%s pane=%r"
                  % (first, seen, e_root, el, srv.trace(), tbl(), srv.pane_bytes()))
            if Rv == 0:
                c.send(k2); b.wait_until(lambda: srv.pane_bytes() == k2.encode())
                print("  R=0 bare member %r after entry: pane=%r trace=%r table=%s" % (k2, srv.pane_bytes(), srv.trace(), tbl()))
                c.send(km.prefix); c.wait_table("prefix"); t0 = time.monotonic(); c.send(k1)
                try:
                    seen = round(c.wait_table(first, 0.3), 3)
                except b.HarnessError:
                    seen = None
                print("  R=0 re-entry: saw_%s=%s elapsed=%.3f table=%s trace=%r" % (first, seen, time.monotonic() - t0, tbl(), srv.trace()))
                if rootkey:
                    c.send(rootkey); b.wait_until(lambda: srv.trace().endswith(km.markers()[rootkey]))
                    print("  R=0 root shortcut from root: trace=%r pane=%r table=%s" % (srv.trace(), srv.pane_bytes(), tbl()))
            else:
                c.send(km.prefix); c.wait_table("prefix"); c.send(k1); c.wait_table(first)
                t0 = time.monotonic(); c.send(k2); c.wait_table(first); tr = srv.trace()
                e_root = round(c.wait_table("root"), 3)
                print("  repeat: trace_after_b=%r expiry_from_send_b: wait_root_own_clock=%s elapsed=%.3f table=%s trace=%r"
                      % (tr, e_root, time.monotonic() - t0, tbl(), srv.trace()))
                c.send(k2); b.wait_until(lambda: srv.pane_bytes() == k2.encode())
                print("  bare member %r after expiry: pane=%r trace=%r table=%s" % (k2, srv.pane_bytes(), srv.trace(), tbl()))
                if rootkey:
                    c.send(km.prefix); c.wait_table("prefix"); c.send(k1); c.wait_table(first); c.send(k2); c.wait_table(first)
                    c.send(rootkey); c.wait_table("root")
                    print("  root shortcut %r during repeat: trace=%r pane=%r table=%s" % (rootkey, srv.trace(), srv.pane_bytes(), tbl()))
                    c.send(k2); b.wait_until(lambda: srv.pane_bytes().endswith(k2.encode()))
                    print("  bare member %r after that reset: pane=%r trace=%r table=%s" % (k2, srv.pane_bytes(), srv.trace(), tbl()))
            c.close()
        finally:
            srv.stop()
    finally:
        ws.close()

version()
for I, Rv in ((600, 600), (0, 600), (600, 0), (0, 0), (150, 600), (600, 150)):
    scenario(b.Fixture.alpha_beta(repeat_ms=Rv, initial_ms=I), I, Rv, "alpha_beta")
for I, Rv in ((600, 600), (600, 0), (150, 600)):
    scenario(b.Fixture.second_keymap(repeat_ms=Rv, initial_ms=I), I, Rv, "second")
