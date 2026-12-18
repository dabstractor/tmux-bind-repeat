"""P1.M1.T2.S2 probe 2: which window does a SECOND member press get (same key vs different key)?
Run: PYTHONPATH=tests python3 -B plan/001_fdc5bc2c748f/P1M1T2S2/research/probe_repeat_window.py"""
import time
import brharness as b
from probe_expiry import bind  # noqa: E402  (same directory; run from it)

def window(I, Rv, wait, key2, label):
    km = b.Fixture.alpha_beta(repeat_ms=Rv, initial_ms=I)
    ws = b.Workspace()
    try:
        srv = b.Server(ws.socket_path, env=ws.env, root=ws.root)
        try:
            srv.start_recorder(km.conf_lines); bind(srv, km)
            c = b.PtyClient(srv); c.attach()
            tbl = lambda: srv.tables()[c.name]
            c.send(km.prefix); c.wait_table("prefix"); c.send("a"); c.wait_table("alpha")
            time.sleep(wait)                               # research-only fixed wait
            assert tbl() == "alpha", tbl()                 # still inside the window
            t0 = time.monotonic(); c.send(key2)
            c.wait_table("alpha") if key2 != "a" else None # same key: table may flip; just observe
            el = round(c.wait_table("root"), 3) if key2 == "a" else round(time.monotonic() - t0, 3)
            el = round(time.monotonic() - t0, 3)
            print("I=%d R=%d wait=%.2f second_key=%r(%s): expiry_from_second_send=%.3f trace=%r  [R=%d, I=%d, I-wait=%.2f]"
                  % (I, Rv, wait, key2, label, el, srv.trace(), Rv, I, (I / 1000.0) - wait))
            c.close()
        finally:
            srv.stop()
    finally:
        ws.close()

for I, Rv, w in ((150, 600, 0.075), (600, 150, 0.3), (600, 600, 0.3), (0, 600, 0.3), (150, 600, 0.075)):
    window(I, Rv, w, "b", "different key")
    window(I, Rv, w, "a", "same key")
