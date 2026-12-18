"""Behavioral verification of the REAL product through real clients (P1.M4.T1; BR2, BR3; README 'Try it').

The product is loaded the way the README tells a user to (brharness.Server.load_entrypoint('explicit', …): the
entry point through run-shell, then the declarations file sourced as a separate run). Each declaration expands,
through the 'bind-repeat' alias the entry registered, into the two native bindings of SPEC "Deterministic
acceptance fixture": a NON-repeatable prefix dispatcher (switch-client -T TABLE \\; send-keys -K \\;
refresh-client) and the repeatable member (bind-key -r -T TABLE -- KEY COMMAND). Everything here is asserted
through what a user sees — the @trace counter, client_key_table per client, raw pane bytes and pane geometry —
never through binding text. S1 (this item) writes ProductCase; P1.M4.T1.S2 and S3 append their classes here.
Measured facts: plan/001_fdc5bc2c748f/P1M4T1S1/research/notes.md (F1–F12, tmux 3.8a).
"""

import os
import unittest

import brharness

ARROW = {"Left": b"\x1b[D", "Right": b"\x1b[C", "Up": b"\x1b[A", "Down": b"\x1b[B"}  # F3: bytes, not names
GEOMETRY_FORMAT = "#{pane_left} #{pane_top} #{pane_width} #{pane_height}"  # '-t <pane_id>'; LANG=C: no tabs
TRY_IT_RESIZE = (  # PRD.md §2 "Try it" / README 'Try it', verbatim
    "bind-repeat Left  resize-repeat 'resize-pane -L 2'",
    "bind-repeat Right resize-repeat 'resize-pane -R 2'",
    "bind-repeat ,     resize-repeat 'resize-pane -L 8'",
    "bind-repeat .     resize-repeat 'resize-pane -R 8'",
)
VERTICAL_RESIZE = ("bind-repeat Up resizev 'resize-pane -U 2'", "bind-repeat Down resizev 'resize-pane -D 3'")
SETTLE_S = 0.3  # must-not window after one adjustment (a second run of the command would land here)


class ProductCase(unittest.TestCase):
    """A fresh pinned server with the raw recorder pane, the REAL product loaded through the README explicit
    recipe, and real PTY clients. Shared by every P1.M4.T1 test (S1 writes it; S2/S3 subclass it)."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.km = None
        self.clients = []

    def load(self, km, declarations=None):
        """Recorder pane with the keymap conf, then the repository checkout loaded through the explicit recipe
        with the declarations (default: km.declarations) sourced as a separate run. Precondition: every table
        the declarations name exists afterwards (list-keys -T NAME exits 1 otherwise) — the product's
        output discipline and slot bookkeeping are P1.M3/P1.M4.T2's business, not asserted here."""
        self.km = km
        self.srv.start_recorder(km.conf_lines)
        lines = km.declarations if declarations is None else tuple(declarations)
        path = self.ws.write_declarations(lines)
        result = self.srv.load_entrypoint("explicit", self.ws.checkout(), declarations=path)
        for table in sorted({line.split()[2] for line in lines}):
            self.srv.run("list-keys", "-T", table)
        return result

    def attach(self):
        client = brharness.PtyClient(self.srv)
        self.addCleanup(client.close)
        client.attach()
        self.assertEqual(self.srv.tables()[client.name], "root")
        self.clients.append(client)
        return client

    def table(self, client):
        return self.srv.tables()[client.name]

    def press(self, client, key, table):
        """Send one key; bounded wait until THIS client is in `table` (at once if it already is)."""
        client.send(key)
        client.wait_table(table)

    def enter(self, client, key, table):
        """prefix then key: the group entry point. Only valid while the client is in root (F7)."""
        self.assertEqual(self.table(client), "root", "client is not in root: wait for the native expiry first")
        self.press(client, self.km.prefix, "prefix")
        self.press(client, key, table)

    def wait_trace(self, expected):
        """Stop polling once @trace has grown to len(expected) (fail fast on overshoot), require equality."""
        seen = [""]

        def grown():
            seen[0] = self.srv.trace()
            return len(seen[0]) >= len(expected)

        if not brharness.wait_until(grown) or seen[0] != expected:
            self.fail("@trace is %r, expected %r" % (seen[0], expected))

    def wait_pane(self, expected):
        if not brharness.wait_until(lambda: self.srv.pane_bytes() == expected):
            self.fail("pane bytes are %r, expected %r" % (self.srv.pane_bytes(), expected))

    # -- geometry (the 'Try it' evidence: the target pane, not binding text) ----------------------------

    def geometry(self, pane):
        """(left, top, width, height) of the pane: ids '%0', '%1'… from split-window -P -F '#{pane_id}'."""
        out = self.srv.run("display-message", "-p", "-t", pane, GEOMETRY_FORMAT).stdout.split()
        return tuple(int(n) for n in out)

    def adjust(self, client, key, pane, before):
        """One member press (the client is already in the group): bounded wait until the geometry of `pane`
        moved, a must-not window in which it must not move again (exactly one run of the command), then the
        settled geometry. The caller compares it with the exact expectation (a doubled run shows as a doubled
        delta here AND as a second move inside the window)."""
        client.send(key)
        seen = [None]

        def moved():
            seen[0] = self.geometry(pane)
            return seen[0] != before

        if not brharness.wait_until(moved, 1.0):
            self.fail("%r did not resize %s: still %s (client table %r, @trace %r)"
                      % (key, pane, before, self.table(client), self.srv.trace()))
        self.assertFalse(brharness.wait_until(lambda: self.geometry(pane) != seen[0], SETTLE_S),
                         "%r resized %s more than once: %s -> %s -> %s"
                         % (key, pane, before, seen[0], self.geometry(pane)))
        return seen[0]

    def enter_adjust(self, client, key, pane, before):
        """Entry by prefix (from root) followed by adjust() — the first press must do useful work once."""
        self.assertEqual(self.table(client), "root", "client is not in root: wait for the native expiry first")
        self.press(client, self.km.prefix, "prefix")
        return self.adjust(client, key, pane, before)

    @staticmethod
    def file_bytes(path):
        with open(path, "rb") as recorded:
            return recorded.read()

    def wait_file(self, path, expected, timeout=1.0):
        if not brharness.wait_until(lambda: self.file_bytes(path) == expected, timeout):
            self.fail("%s holds %r, expected %r" % (path, self.file_bytes(path), expected))


class TwoClientsTwoGroupsTests(ProductCase):
    """BR2/BR3 on the product: entry once, member repeat, nonmember to root and the pane once, no cross-group
    entry — and client_key_table is per client: a group active on client A never fires for client B (F1, F2)."""

    def test_prefix_a_b_d_a_then_prefix_d_entry_once_member_repeat_nonmember_delivered_once(self):
        self.load(brharness.Fixture.alpha_beta())   # prefix C-b; alpha {a, b}; beta {d}; repeat-time 600
        a = self.attach()
        b = self.attach()                            # a second client on the same session and pane, idle in root
        self.assertEqual(self.srv.tables(), {a.name: "root", b.name: "root"})
        self.enter(a, "a", "alpha")                  # prefix a: the entry point, executed exactly once
        self.wait_trace("A")                         #   'AA' fails here
        self.assertEqual(self.table(b), "root")      #   the other client is untouched
        a.send("b")                                  # bare b: member repeats natively (no dispatcher involved)
        self.wait_trace("AB")
        self.assertEqual(self.table(a), "alpha")
        a.send("d")                                  # bare d: member of beta, NONMEMBER of alpha -> root
        a.wait_table("root")
        self.wait_trace("AB")                        #   no cross-group entry, no marker
        self.wait_pane(b"d")                         #   delivered to the pane exactly once
        a.send("a")                                  # bare a in root: unbound, plain text, no re-entry
        self.wait_pane(b"da")
        self.wait_trace("AB")                        #   (already in root: the pane is the observable here)
        self.assertEqual(self.table(a), "root")
        self.enter(a, "d", "beta")                   # prefix d: the second group's entry point
        self.wait_trace("ABD")
        self.assertEqual(self.table(a), "beta")
        self.assertEqual(self.table(b), "root")
        self.assertEqual(self.srv.pane_bytes(), b"da")  # nothing but d and a ever reached the pane

    def test_group_active_on_client_a_never_fires_for_client_b(self):
        self.load(brharness.Fixture.alpha_beta())
        a = self.attach()
        b = self.attach()
        self.enter(a, "a", "alpha")                  # client A is inside alpha
        self.wait_trace("A")
        self.assertEqual(self.srv.tables(), {a.name: "alpha", b.name: "root"})
        b.send("b")                                  # the same member key on client B (in root)
        self.wait_pane(b"b")                         #   plain text for B: delivered once
        self.wait_trace("A")                         #   the group active on A did not run for B
        self.assertEqual(self.table(b), "root")
        self.assertEqual(self.table(a), "alpha")     # and A is still inside its group
        a.send("b")                                  # A's own member still repeats
        self.wait_trace("AB")
        self.assertEqual(self.srv.pane_bytes(), b"b")
        self.enter(b, "d", "beta")                   # client B's own entry point (B is in root)
        self.wait_trace("ABD")
        self.assertEqual(self.table(b), "beta")
        b.send("a")                                  # bare a: member of alpha, NONMEMBER of beta -> no entry
        b.wait_table("root")
        self.wait_pane(b"ba")
        self.wait_trace("ABD")
        a.wait_table("root")                         # both native expiries (A's window may still be running)
        b.wait_table("root")
        self.enter(b, "d", "beta")                   # re-entry on B after the reset
        b.send("d")                                  #   then the same member again: entry + repeat
        self.wait_trace("ABDDD")
        self.assertEqual(self.srv.pane_bytes(), b"ba")  # nothing but b and a ever reached the pane
        self.assertEqual(self.table(a), "root")


class ResizeTryItTests(ProductCase):
    """README 'Try it' evidence: real resize commands on a split window change the TARGET pane's geometry by
    exactly one step per press — direction and step size change on the bare key, nothing moves after the native
    expiry (F4–F6, F9, F10)."""

    def test_try_it_three_adjustments_not_four_then_direction_and_step_changes(self):
        self.load(brharness.Fixture.alpha_beta(), TRY_IT_RESIZE)
        client = self.attach()                       # BEFORE the split: the status line fixes the pane height (F8)
        pane1_file = self.ws.path("pane1.bin")       # the split pane's own recorder: 'normal input' lands here
        pane1 = self.srv.run("split-window", "-h", "-P", "-F", "#{pane_id}",
                             "stty raw -echo; cat >> %s" % pane1_file).stdout.strip()
        self.assertTrue(brharness.wait_until(lambda: os.path.exists(pane1_file)), "split recorder not ready")
        base = self.geometry(pane1)                  # %1: the right pane, ACTIVE — (41, 0, 39, 23) on 80x24
        base0 = self.geometry("%0")                  # the harness recorder pane — (0, 0, 40, 23)
        self.assertEqual((base[0], base[0] + base[2]), (base0[2] + 1, brharness.PANE_WIDTH))  # divider column
        self.assertEqual((base[1], base[3]), (0, base0[3]))                                  # same row span
        self.assertEqual(self.srv.run("display-message", "-p", "-t", pane1, "#{pane_active}").stdout.strip(), "1")

        # README: "press prefix + Left, then Right, then `.` quickly. Expect three adjustments, not four."
        g1 = self.enter_adjust(client, ARROW["Left"], pane1, base)       # prefix Left: -L 2 moves the divider LEFT
        self.assertEqual(g1, (base[0] - 2, base[1], base[2] + 2, base[3]))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2] - 2, base0[3]))
        self.assertEqual(self.table(client), "resize-repeat")             # the table name, verbatim
        g2 = self.adjust(client, ARROW["Right"], pane1, g1)              # bare Right: direction change, no prefix
        self.assertEqual(g2, base)
        self.assertEqual(self.geometry("%0"), base0)
        g3 = self.adjust(client, b".", pane1, g2)                        # bare . : step 8, still no prefix
        self.assertEqual(g3, (base[0] + 8, base[1], base[2] - 8, base[3]))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2] + 8, base0[3]))
        self.assertEqual(self.srv.pane_bytes(), b"")                     # nothing reached the recorder pane
        # "Pause beyond both native repeat intervals. The next `.` is normal input."
        client.wait_table("root")
        client.send(b".")
        self.wait_file(pane1_file, b".")                                 # delivered to the ACTIVE pane once
        self.assertEqual(self.geometry(pane1), g3)                       # and nothing moved: not a fourth adjustment
        # Direction and step size from a fresh entry: ',' (8 left), Left (2 left), ',' (8 left).
        g4 = self.enter_adjust(client, b",", pane1, g3)
        self.assertEqual(g4, base)
        g5 = self.adjust(client, ARROW["Left"], pane1, g4)
        self.assertEqual(g5, (base[0] - 2, base[1], base[2] + 2, base[3]))
        g6 = self.adjust(client, b",", pane1, g5)
        self.assertEqual(g6, (base[0] - 10, base[1], base[2] + 10, base[3]))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2] - 10, base0[3]))
        self.assertEqual(self.file_bytes(pane1_file), b".")               # the members never leaked to the pane
        self.assertEqual(self.srv.pane_bytes(), b"")

    def test_vertical_resize_changes_the_active_panes_height_once_per_press(self):
        self.load(brharness.Fixture.alpha_beta(), VERTICAL_RESIZE)
        client = self.attach()
        pane = self.srv.run("split-window", "-v", "-P", "-F", "#{pane_id}", "sleep 600").stdout.strip()
        base = self.geometry(pane)                   # %1: the bottom pane, ACTIVE — (0, 12, 80, 11) on 80x24
        base0 = self.geometry("%0")                  # (0, 0, 80, 11): the divider row is %0's height + 1
        self.assertEqual((base[0], base0[0], base[2], base0[2]), (0, 0, brharness.PANE_WIDTH, brharness.PANE_WIDTH))
        self.assertEqual(base[1], base0[3] + 1)
        g1 = self.enter_adjust(client, ARROW["Up"], pane, base)          # prefix Up: -U 2 moves the divider UP
        self.assertEqual(g1, (base[0], base[1] - 2, base[2], base[3] + 2))
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2], base0[3] - 2))  # the top pane gives way
        g2 = self.adjust(client, ARROW["Down"], pane, g1)                # bare Down: -D 3, a different step
        self.assertEqual(g2, (base[0], base[1] + 1, base[2], base[3] - 1))  # 12 - 2 + 3 = 13 (F5)
        self.assertEqual(self.geometry("%0"), (base0[0], base0[1], base0[2], base0[3] + 1))  # -2 then +3: 11 -> 12
        client.wait_table("root")                    # the native expiry ends the group; no stale adjustment
        self.assertEqual(self.geometry(pane), g2)
        self.assertEqual(self.srv.pane_bytes(), b"")


if __name__ == "__main__":
    unittest.main()
