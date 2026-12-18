"""P1.M4.T1.S3 probe (tmux 3.8a, REAL product, README explicit recipe).

Questions: (1) does status-format[0] '[#{client_key_table}]' render the live table on the PTY byte stream at
entry, at the native expiry and at an early exit through a nonmember, and how fast; (2) how the bytes look
(whole '[root]' vs the changed cells only); (3) whether loading the product or pressing keys writes any
option, above all @tubular_*; (4) whether status-interval matters.

Run from the repository root: python3 -B plan/001_fdc5bc2c748f/P1M4T1S3/research/probe_status.py
"""
import sys
import time

sys.path.insert(0, "tests")
import brharness as h  # noqa: E402

STATUS = "set -g status-format[0] '[#{client_key_table}]'"
INERT = ("set -g @tubular_tables ' alpha:resize'", "set -g @tubular_alpha_color '#ffa066'")


def ms(t0):
    return "%4.0f ms" % ((time.monotonic() - t0) * 1000)


def new_lines(before, after):
    return [line for line in after.splitlines() if line not in before.splitlines()]


def run(repeat_ms, extra, label):
    print("=== %s ===" % label)
    ws = h.Workspace()
    srv = h.Server(ws.socket_path, env=ws.env, root=ws.root)
    try:
        km = h.Fixture.alpha_beta(repeat_ms=repeat_ms)
        srv.start_recorder(list(km.conf_lines) + [STATUS] + list(INERT) + list(extra))
        print("status-interval =", srv.run("show-options", "-gv", "status-interval").stdout.strip())
        before = srv.snapshot("options")
        path = ws.write_declarations(km.declarations)
        srv.load_entrypoint("explicit", ws.checkout(), declarations=path)
        after = srv.snapshot("options")
        print("options lines added by the load:", new_lines(before, after))
        client = h.PtyClient(srv)
        try:
            client.attach()
            t0 = time.monotonic()
            got = client.read_until(b"[root]")
            print("baseline '[root]' +%s  bytes=%r" % (ms(t0), got[-30:]))
            # entry
            client.send(km.prefix)
            client.wait_table("prefix")
            t1 = time.monotonic()
            client.send(b"a")
            got = client.read_until(b"alpha]")
            print("entry 'alpha]' +%s  bytes=%r" % (ms(t1), got[-60:]))
            print("   table now %r" % srv.tables()[client.name])
            # expiry: no key, bounded wait
            got = client.read_until(b"root")
            print("expiry 'root' +%s after the entry press  bytes=%r" % (ms(t1), got[:80]))
            print("   table now %r" % srv.tables()[client.name])
            # must-not: nothing else arrives for a while
            try:
                extra_bytes = client.read_until(b"x", 0.5)
                print("UNEXPECTED bytes within 0.5 s: %r" % extra_bytes[:80])
            except h.HarnessError:
                print("   silence for 0.5 s after the expiry redraw (clean stream)")
            # early exit through a nonmember
            while srv.tables()[client.name] != "root":
                time.sleep(0.01)
            client.send(km.prefix)
            client.wait_table("prefix")
            client.send(b"a")
            client.read_until(b"alpha]")
            t3 = time.monotonic()
            client.send(b"d")
            got = client.read_until(b"root")
            print("early exit 'root' +%s  bytes=%r" % (ms(t3), got[:80]))
            print("   table now %r  pane=%r" % (srv.tables()[client.name], srv.pane_bytes()))
            after2 = srv.snapshot("options")
            print("options snapshot identical after the key sequences:",
                  [l for l in after2.decode().splitlines() if not l.startswith("@trace")]
                  == [l for l in after.decode().splitlines() if not l.startswith("@trace")])
            print("options lines changed by the key sequences (minus @trace):",
                  [line for line in after2.decode().splitlines()
                   if line not in after.decode().splitlines() and not line.startswith("@trace")])
            print("@tubular lines now:", [line for line in after2.decode().splitlines() if line.startswith("@tubular")])
            print("options snapshot identical after the load (both directions):",
                  after == before, " removed:",
                  [l for l in before.decode().splitlines() if l not in after.decode().splitlines()])
            print("status-format[0] now:", srv.run("show-options", "-gv", "status-format[0]").stdout.strip())
            print("list-keys -T alpha:", srv.run("list-keys", "-T", "alpha").stdout.strip().splitlines()[:2])
        finally:
            client.close()
    finally:
        srv.stop()
        ws.close()


run(600, (), "default status-interval, repeat-time 600")
run(600, ("set -g status-interval 0",), "status-interval 0, repeat-time 600")
