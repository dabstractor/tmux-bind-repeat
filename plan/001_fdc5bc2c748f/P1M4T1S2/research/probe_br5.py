"""BR5 probe: native prefix, user-owned root leader, prefix during repeat, paste/Unicode, copy mode, read-only client.
Run from the repository root: python3 -B plan/001_fdc5bc2c748f/P1M4T1S2/research/probe_br5.py"""
import os
import pty
import sys
import time

sys.path.insert(0, "tests")
import brharness  # noqa: E402

LEADER = b"\x1bm"  # M-m on xterm
PASTE = b"\x1b[200~g\x1b[201~"


def setup(conf, declarations):
    ws = brharness.Workspace()
    srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
    srv.start_recorder(conf)
    path = ws.write_declarations(declarations)
    srv.load_entrypoint("explicit", ws.checkout(), declarations=path)
    return ws, srv


def attach_ro(srv):
    c = brharness.PtyClient(srv)
    env = dict(srv._env)
    env["TERM"] = c._term
    for k in brharness.FORBIDDEN_ENV:
        env.pop(k, None)
    argv = [srv.tmux, "-N", "-S", srv.socket, "-f", srv.conf_path, "-u", "attach-session", "-r"]
    if srv.session_id:
        argv += ["-t", srv.session_id]
    pid, master = pty.fork()
    if pid == 0:
        try:
            os.execve(srv.tmux, argv, env)
        except BaseException:
            os._exit(127)
    c.pid, c._master = pid, master
    c._buf, c._eof = bytearray(), False
    c.tty = os.ptsname(master)
    brharness.wait_until(lambda: c.tty in srv.tables())
    c.name, c.attached = c.tty, True
    return c


def obs(label, srv, *clients):
    print("%-44s tables=%s trace=%r pane=%r" % (label, {c.name[-2:]: srv.tables()[c.name] for c in clients if c.name in srv.tables()}, srv.trace(), srv.pane_bytes()))


def grow(srv, n):
    return brharness.wait_until(lambda: len(srv.pane_bytes()) >= n, 2.0)


def p1():
    km = brharness.Fixture.second_keymap(repeat_ms=2000)
    ws, srv = setup(km.conf_lines, km.declarations)
    c = brharness.PtyClient(srv)
    c.attach()
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("f")
    c.wait_table("gamma")
    obs("P1 C-a f", srv, c)
    c.send("g")
    brharness.wait_until(lambda: srv.trace() == "FG")
    obs("P1 bare g", srv, c)
    c.send("h")
    c.wait_table("root")
    obs("P1 bare h (delta member)", srv, c)
    c.send("f")
    grow(srv, 2)
    obs("P1 bare f in root", srv, c)
    c.close()
    srv.stop()
    ws.close()


def p2():
    km = brharness.Fixture.second_keymap(repeat_ms=2000)
    conf = ("set -g prefix None", "set -g repeat-time 2000", "bind-key -T root M-m switch-client -T prefix")
    ws, srv = setup(conf, km.declarations)
    print("P2 prefix option:", srv.run("show-options", "-gv", "prefix").stdout.strip(),
          "| root M-m:", srv.run("list-keys", "-T", "root", "M-m").stdout.strip())
    c = brharness.PtyClient(srv)
    c.attach()
    c.send(LEADER)
    c.wait_table("prefix")
    c.send("f")
    c.wait_table("gamma")
    obs("P2 M-m f", srv, c)
    c.send("g")
    brharness.wait_until(lambda: srv.trace() == "FG")
    obs("P2 bare g", srv, c)
    c.send("h")
    c.wait_table("root")
    grow(srv, 1)
    obs("P2 bare h", srv, c)
    c.send("f")
    grow(srv, 2)
    obs("P2 bare f in root", srv, c)
    c.send(b"\x01")
    grow(srv, 3)
    obs("P2 bare C-a (no prefix now)", srv, c)
    c.send(LEADER)
    c.wait_table("prefix")
    c.send("r")
    obs("P2 M-m then r (root shortcut)", srv, c)
    time.sleep(0.1)
    obs("P2   settled", srv, c)
    c.send(LEADER)
    c.wait_table("prefix")
    c.send("h")
    c.wait_table("delta")
    obs("P2 M-m h", srv, c)
    c.send(LEADER)
    c.wait_table("prefix")
    c.send("x")
    time.sleep(0.2)
    obs("P2 M-m then unbound x", srv, c)
    c.wait_table("root")
    c.send("r")
    brharness.wait_until(lambda: srv.trace() == "FGHR")
    obs("P2 bare r in root", srv, c)
    c.close()
    srv.stop()
    ws.close()


def p3():
    km = brharness.Fixture.second_keymap(repeat_ms=2000)
    ws, srv = setup(km.conf_lines, km.declarations)
    c = brharness.PtyClient(srv)
    c.attach()
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("f")
    c.wait_table("gamma")
    c.send(b"\x01")
    c.wait_table("prefix")
    obs("P3 gamma + C-a", srv, c)
    c.send("g")
    time.sleep(0.1)
    obs("P3   then g at once", srv, c)
    c.send("f")
    grow(srv, 2)
    obs("P3   then bare f", srv, c)
    c.wait_table("root")
    obs("P3   after expiry", srv, c)
    # re-entry through the prefix: gamma active, C-a, then h (bound in prefix)
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("f")
    c.wait_table("gamma")
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("h")
    time.sleep(0.1)
    obs("P3 gamma + C-a then h", srv, c)
    c.send("g")
    time.sleep(0.1)
    obs("P3   then g (nonmember of delta)", srv, c)
    c.wait_table("root")
    # same with the leader instead of the native prefix
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("f")
    c.wait_table("gamma")
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("f")
    brharness.wait_until(lambda: srv.trace() == "FGHFGF")
    obs("P3 gamma + C-a then f (re-entry)", srv, c)
    c.close()
    srv.stop()
    ws.close()


def p4():
    km = brharness.Fixture.second_keymap(repeat_ms=2000)
    ws, srv = setup(km.conf_lines, km.declarations)
    c = brharness.PtyClient(srv)
    c.attach()
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("f")
    c.wait_table("gamma")
    c.send(PASTE)
    time.sleep(0.3)
    obs("P4 gamma + bracketed paste g", srv, c)
    c.send("gg")
    time.sleep(0.3)
    obs("P4 gamma + 'gg' one write", srv, c)
    c.send("é")
    time.sleep(0.3)
    obs("P4 gamma + Unicode é", srv, c)
    c.send("h")
    c.wait_table("root")
    obs("P4 bare h", srv, c)
    c.wait_table("root")
    c.send(b"\x1b[200~\x01f\x1b[201~")
    time.sleep(0.3)
    obs("P4 root + paste containing C-a f", srv, c)
    c.close()
    srv.stop()
    ws.close()


def p5():
    km = brharness.Fixture.second_keymap(repeat_ms=2000)
    decl = km.declarations + ("bind-repeat v view 'copy-mode'",)
    ws, srv = setup(km.conf_lines, decl)
    c = brharness.PtyClient(srv)
    c.attach()
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("v")
    c.wait_table("copy-mode")
    print("P5 pane_in_mode:", srv.run("display-message", "-p", "-t", "%0", "#{pane_in_mode}").stdout.strip())
    obs("P5 C-a v", srv, c)
    c.send("f")
    c.send("g")
    time.sleep(0.3)
    obs("P5 bare f g in copy-mode", srv, c)
    c.send("q")
    c.wait_table("root")
    print("P5 after q pane_in_mode:", srv.run("display-message", "-p", "-t", "%0", "#{pane_in_mode}").stdout.strip())
    obs("P5 after q", srv, c)
    c.send("f")
    grow(srv, 1)
    obs("P5 bare f after q", srv, c)
    c.send(b"\x01")
    c.wait_table("prefix")
    c.send("f")
    brharness.wait_until(lambda: srv.trace() == "F")
    obs("P5 C-a f again", srv, c)
    c.close()
    srv.stop()
    ws.close()


def p6():
    km = brharness.Fixture.second_keymap(repeat_ms=2000)
    ws, srv = setup(km.conf_lines, km.declarations)
    w = brharness.PtyClient(srv)
    w.attach()
    ro = attach_ro(srv)
    print("P6 clients:", srv.run("list-clients", "-F", "#{client_name} ro=#{client_readonly} #{client_key_table}").stdout.strip().replace("\n", " | "))
    ro.send(b"\x01")
    ro.wait_table("prefix")
    ro.send("f")
    try:
        out = ro.read_until("read-only", 2.0)
        print("P6 ro output:", repr(out[-80:]))
    except brharness.HarnessError as e:
        print("P6 no 'read-only' in output:", str(e)[-200:])
    time.sleep(0.1)
    obs("P6 ro: C-a f", srv, w, ro)
    ro.send("g")
    time.sleep(0.2)
    obs("P6 ro: next key g", srv, w, ro)
    ro.wait_table("root")
    ro.send("x")
    time.sleep(0.2)
    obs("P6 ro: x in root", srv, w, ro)
    ro.send(LEADER if False else b"\x01")
    ro.wait_table("prefix")
    ro.send("h")
    time.sleep(0.2)
    obs("P6 ro: C-a h", srv, w, ro)
    w.send(b"\x01")
    w.wait_table("prefix")
    w.send("f")
    brharness.wait_until(lambda: srv.trace() == "F")
    obs("P6 rw: C-a f", srv, w, ro)
    try:
        ro.read_until("read-only", 0.5)
    except brharness.HarnessError:
        pass
    ro.close()
    w.close()
    srv.stop()
    ws.close()


if __name__ == "__main__":
    for name, fn in (("P1", p1), ("P2", p2), ("P3", p3), ("P4", p4), ("P5", p5), ("P6", p6)):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            print(name, "ERROR:", repr(e)[:300])
