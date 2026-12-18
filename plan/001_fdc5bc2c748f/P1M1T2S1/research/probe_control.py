"""Research probe for P1.M1.T2.S1 (run with PYTHONPATH=tests from the repo root).

Replays the control scenario on the CURRENT brharness (S1-S3 only; no Fixture yet)
with an inline stand-in for the S4 Keymap data, to verify the exact trace values,
tables and pane bytes the control test must assert, and the time each step takes
against the 600 ms fixture interval. Prints one line per observation.
"""

import sys
import time

import brharness

# Inline stand-in for the S4 contract (plan/001_fdc5bc2c748f/P1M1T1S4/PRP.md "exact data")
KEYMAPS = {
    "alpha_beta": {
        "prefix": b"\x02",
        "groups": {"alpha": "ab", "beta": "d"},
        "markers": {"a": "A", "b": "B", "d": "D"},
        "root": {},
        "conf_lines": ("set -g prefix C-b", "set -g initial-repeat-time 600", "set -g repeat-time 600"),
    },
    "second": {
        "prefix": b"\x01",
        "groups": {"gamma": "fg", "delta": "h"},
        "markers": {"f": "F", "g": "G", "h": "H"},
        "root": {"r": "R"},
        "conf_lines": (
            "set -g prefix C-a",
            "set -g initial-repeat-time 600",
            "set -g repeat-time 600",
            "bind-key -T root r set-option -ag @trace R",
        ),
    },
}


def bind_pairs(srv, km):
    for table, keys in km["groups"].items():
        for key in keys:
            marker = km["markers"][key]
            srv.run("bind-key", "-r", "-T", table, "--", key, "set-option", "-ag", "@trace", marker)
            srv.run(
                "bind-key", "-T", "prefix", "--", key,
                "switch-client", "-T", table, "\\;", "send-keys", "-K", "\\;", "refresh-client",
            )


def run(name, steps):
    km = KEYMAPS[name]
    with brharness.Workspace() as ws:
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        srv.start_recorder(km["conf_lines"])
        try:
            bind_pairs(srv, km)
            client = brharness.PtyClient(srv)
            client.attach()
            print("[%s] start trace=%r pane=%r table=%s" % (name, srv.trace(), srv.pane_bytes(), srv.tables()[client.name]))
            for label, want_table in steps:
                t0 = time.monotonic()
                if label == "prefix":
                    client.send(km["prefix"])
                else:
                    client.send(label)
                client.wait_table(want_table, 5.0)
                # settle: wait until trace stops growing and pane has the delivered byte
                deadline = time.monotonic() + 2.0
                last = None
                while time.monotonic() < deadline:
                    now = (srv.trace(), srv.pane_bytes())
                    if now == last:
                        break
                    last = now
                    time.sleep(0.05)
                print("[%s] %-7s -> trace=%r pane=%r table=%s (%.0f ms)" % (
                    name, label, last[0], last[1], srv.tables()[client.name], (time.monotonic() - t0) * 1000))
            client.close()
        finally:
            srv.stop()


run("alpha_beta", [("prefix", "prefix"), ("a", "alpha"), ("b", "alpha"), ("d", "root"), ("a", "root"), ("prefix", "prefix"), ("d", "beta")])
run("second", [("prefix", "prefix"), ("f", "gamma"), ("g", "gamma"), ("r", "root"), ("x", "root"), ("prefix", "prefix"), ("h", "delta")])
sys.exit(0)
