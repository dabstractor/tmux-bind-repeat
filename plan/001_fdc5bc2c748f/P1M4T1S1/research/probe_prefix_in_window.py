import os, sys, time
sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
import brharness
with brharness.Workspace() as ws:
    srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
    try:
        km = brharness.Fixture.alpha_beta()
        srv.start_recorder(km.conf_lines)
        ck = ws.checkout()
        srv.load_entrypoint("explicit", ck, declarations=ws.write_declarations(km.declarations))
        c = brharness.PtyClient(srv); c.attach()
        c.send(km.prefix); c.wait_table("prefix"); c.send("a"); c.wait_table("alpha")
        print("in alpha, trace", srv.trace())
        c.send(km.prefix)                         # prefix WHILE the group is active
        seen = []
        t0 = time.monotonic()
        while time.monotonic() - t0 < 0.9:
            seen.append((round(time.monotonic() - t0, 2), srv.tables()[c.name]))
            time.sleep(0.05)
        seen.append((round(time.monotonic() - t0, 2), srv.tables()[c.name]))
        print("tables over time after prefix-in-window:", seen)
        print("pane bytes:", srv.pane_bytes(), "trace:", srv.trace())
        c.send("b")                                # member key: what happens now?
        time.sleep(0.1)
        print("after b: trace", srv.trace(), "pane", srv.pane_bytes(), "table", srv.tables()[c.name])
        c.wait_table("root"); srv.clear_pane_bytes()
        # now the clean path: expired, prefix, a, b, wait root, prefix d
        c.send(km.prefix); c.wait_table("prefix"); c.send("d"); c.wait_table("beta")
        print("clean re-entry d: trace", srv.trace(), "table", srv.tables()[c.name])
        # repeat-time long (2s): prefix inside the window, then a member key immediately
        srv.run("set-option", "-g", "repeat-time", "2000")
        c.wait_table("root")
        c.send(km.prefix); c.wait_table("prefix"); c.send("a"); c.wait_table("alpha")
        c.send(km.prefix); t = c.wait_table("prefix", 0.3) if srv.tables()[c.name] == "prefix" else None
        print("prefix in 2s window: table now", srv.tables()[c.name], "pane", srv.pane_bytes())
        c.send("b"); time.sleep(0.05)
        print("then b: trace", srv.trace(), "pane", srv.pane_bytes(), "table", srv.tables()[c.name])
        c.close()
    finally:
        srv.stop()
