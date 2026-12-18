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

import fcntl
import os
import pty
import struct
import termios
import time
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
LEADER = b"\x1bm"                          # M-m on xterm-256color: the USER-owned root leader of the BR5 fixture
BRACKETED_PASTE = b"\x1b[200~%s\x1b[201~"  # what a terminal sends for a paste
WIDE_MS = 2000                             # repeat-time of the "during the group" sequences (research/notes.md R4–R14)
PANE_MODE = "#{pane_in_mode}"              # display-message -p -t %0: 1 while copy mode is active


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


class RootLeaderKeymap(brharness.Keymap):
    """BR5 (b): no native prefix (prefix None) and a USER-owned root leader M-m that enters the prefix table with
    switch-client -T prefix and nothing else (no send-keys -K: the leader is not a member). Same groups and root
    shortcut as Fixture.second_keymap(), so the keystroke script of (a) and (b) is literally the same. The frozen
    Keymap.conf_lines cannot express 'prefix None', hence the override."""

    def __init__(self, repeat_ms=brharness.REPEAT_MS):
        super().__init__("root_leader", LEADER, {"gamma": "fg", "delta": "h"}, {"r": "R"}, repeat_ms, None)

    @property
    def conf_lines(self):
        return ("set -g prefix None",
                "set -g repeat-time %d" % self.repeat_ms,
                "bind-key -T root r set-option -ag @trace R",
                "bind-key -T root M-m switch-client -T prefix")


class ReadOnlyPtyClient(brharness.PtyClient):
    """attach-session -r (spec_gaps G19). The frozen harness has no flag for it, so attach() is repeated here with
    '-r'; send, read_until, wait_table and close are inherited."""

    def attach(self, timeout=brharness.OBSERVE_TIMEOUT):
        srv = self._server
        if self.pid is not None or getattr(srv, "conf_path", None) is None:
            raise brharness.HarnessError("brharness: read-only client needs a started server")
        env = dict(srv._env)
        env["TERM"] = self._term
        for key in brharness.FORBIDDEN_ENV:
            env.pop(key, None)
        argv = [srv.tmux, "-N", "-S", srv.socket, "-f", srv.conf_path, "-u", "attach-session", "-r"]
        if getattr(srv, "session_id", None):
            argv += ["-t", srv.session_id]
        pid, master = pty.fork()
        if pid == 0:
            try:
                winsz = struct.pack("HHHH", self._rows, self._cols, 0, 0)
                fcntl.ioctl(0, termios.TIOCSWINSZ, winsz)
                os.execve(srv.tmux, argv, env)
            except BaseException:
                os._exit(127)
        self.pid, self._master = pid, master
        self._buf, self._eof = bytearray(), False
        self.tty = os.ptsname(master)
        if not brharness.wait_until(lambda: self.tty in srv.tables(), timeout):
            self._hangup()
            self._reap(timeout)
            raise brharness.HarnessError("brharness: read-only client not listed within %.1fs" % timeout)
        self.name, self.attached = self.tty, True
        return self


class LeaderCase(ProductCase):
    """P1.M4.T1.S2 base: the BR5 observables on top of ProductCase (research/notes.md R1–R14)."""

    def mode(self):
        """'1' while the recorder pane is in copy mode, '0' otherwise."""
        return self.srv.run("display-message", "-p", "-t", "%0", PANE_MODE).stdout.strip()

    def no_change(self, client, pane_bytes, trace, window=0.3):
        """Must-not window: neither @trace nor the pane may change (a discarded key leaves no trace at all)."""
        seen = [self.srv.trace(), self.srv.pane_bytes()]

        def changed():
            seen[0] = (self.srv.trace(), self.srv.pane_bytes())
            return seen[0] != (trace, pane_bytes)

        self.assertFalse(brharness.wait_until(changed, window),
                         "a discarded key changed @trace/pane: now %r, expected %r" % (seen[0], (trace, pane_bytes)))

    def assert_no_message(self, client, text, window=0.3):
        """Must-not window on the client's terminal: `text` must not appear (read_until raises on timeout)."""
        try:
            client.read_until(text, window)
        except brharness.HarnessError:
            return
        self.fail("%r appeared on client %s" % (text, client.name))

    def replay_roles(self):
        """THE keystroke script of (a) and (b): entry once, member repeat, nonmember to root and to the pane
        once, plain member in root, the root shortcut, the second group's entry point, leader + unbound key
        discarded. The entry key is self.km.prefix: C-a for (a), M-m for (b)."""
        client = self.attach()
        self.enter(client, "f", "gamma")            # entry: executed exactly once, nothing to the pane
        self.wait_trace("F")
        self.assertEqual(self.srv.pane_bytes(), b"")
        client.send("g")                            # bare g: member repeats natively
        self.wait_trace("FG")
        self.assertEqual(self.table(client), "gamma")
        client.send("h")                            # bare h: member of delta, NONMEMBER of gamma -> root, pane once
        client.wait_table("root")
        self.wait_trace("FG")
        self.wait_pane(b"h")
        client.send("f")                            # bare f in root: plain text, no re-entry
        self.wait_pane(b"hf")
        client.send("r")                            # the root shortcut in root: once
        self.wait_trace("FGR")
        self.assertEqual(self.table(client), "root")
        self.enter(client, "h", "delta")            # the second group's entry point through the same leader
        self.wait_trace("FGRH")
        client.wait_table("root")                   # the group must end first (R4: a prefix press during an active
                                                    # group is judged at root on the next key)
        self.press(client, self.km.prefix, "prefix")
        client.send("b")                            # leader + unbound key: discarded (tmux's own rule, R2; b
                                                    # is bound neither in the prefix table nor in root and is
                                                    # no member -- x would hit tmux's default kill-pane confirm)
        client.wait_table("root")
        self.no_change(client, b"hf", "FGRH")
        self.assertEqual(self.srv.pane_bytes(), b"hf")


class NativePrefixAndRootLeaderTests(LeaderCase):
    """BR5: the same script works with the native prefix and with a user-owned root leader; the product has no
    prefix of its own (R1, R2, R3)."""

    def test_same_script_with_the_native_prefix_c_a(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))   # prefix C-a; gamma {f, g}; delta {h}; r -> R
        self.assertEqual(self.srv.run("show-options", "-gv", "prefix").stdout.strip(), "C-a")
        self.replay_roles()

    def test_same_script_with_a_user_owned_root_leader_and_prefix_none(self):
        self.load(RootLeaderKeymap(repeat_ms=WIDE_MS))                  # prefix None; root M-m -> switch-client -T prefix
        self.assertEqual(self.srv.run("show-options", "-gv", "prefix").stdout.strip(), "None")
        self.replay_roles()
        client = self.clients[0]
        client.wait_table("root")
        client.send(b"\x01")                           # the old prefix key is not one any more: plain input, once
        self.wait_pane(b"hf\x01")
        self.wait_trace("FGRH")
        self.assertEqual(self.table(client), "root")


class PrefixDuringRepeatTests(LeaderCase):
    """What a leader pressed DURING an active group does on tmux 3.8a (the per-version re-entry notes), plus
    paste and Unicode (R4–R8)."""

    def test_native_prefix_during_a_group_does_not_re_enter(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))
        client = self.attach()
        self.enter(client, "f", "gamma")
        self.wait_trace("F")
        self.press(client, b"\x01", "prefix")         # the native prefix inside the window: table 'prefix'...
        client.send("g")                              # ...but the next key is judged at root: member g -> the pane
        client.wait_table("root")
        self.wait_pane(b"g")
        self.wait_trace("F")
        client.send("f")                              # and a bare member afterwards does not fire
        self.wait_pane(b"gf")
        self.wait_trace("F")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FF")
        self.press(client, b"\x01", "prefix")
        client.send("h")                              # h IS bound in prefix (delta's entry): not fired either
        client.wait_table("root")
        self.wait_pane(b"gfh")
        self.wait_trace("FF")
        self.assertEqual(self.table(client), "root")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFF")
        self.press(client, b"\x01", "prefix")
        client.send("f")                              # not a re-entry
        client.wait_table("root")
        self.wait_pane(b"gfhf")
        self.wait_trace("FFF")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFFF")
        self.press(client, b"\x01", "prefix")
        client.send("r")                              # judged at root: the root shortcut fires once
        self.wait_trace("FFFFR")
        client.wait_table("root")
        self.assertEqual(self.srv.pane_bytes(), b"gfhf")

    def test_root_leader_during_a_group_re_enters(self):
        self.load(RootLeaderKeymap(repeat_ms=WIDE_MS))
        client = self.attach()
        self.enter(client, "f", "gamma")
        self.wait_trace("F")
        self.press(client, LEADER, "prefix")          # the leader is a ROOT binding: it fires from inside the group
        client.send("f")                              # and the next key IS looked up in prefix: a fresh entry
        client.wait_table("gamma")
        self.wait_trace("FF")                         #   'FFF' fails here: entry once
        client.send("g")
        self.wait_trace("FFG")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFGF")
        self.press(client, LEADER, "prefix")
        client.send("g")                              # another member through its prefix binding (R5: fires once)
        client.wait_table("gamma")
        self.wait_trace("FFGFG")                      #   'FFGFGG' fails here: the dispatcher executed it once
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFGFGF")
        self.press(client, LEADER, "prefix")
        client.send("h")                              # and another GROUP through the leader
        client.wait_table("delta")
        self.wait_trace("FFGFGFH")
        self.assertEqual(self.srv.pane_bytes(), b"")

    def test_paste_and_unicode_reach_the_pane_once_and_end_the_group(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))
        client = self.attach()
        self.enter(client, "f", "gamma")
        self.wait_trace("F")
        client.send(BRACKETED_PASTE % b"g")          # a paste is not a member press (R6)
        client.wait_table("root")
        self.wait_pane(b"g")
        self.wait_trace("F")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FF")
        client.send("gg")                            # two bytes in one write: two presses (R7), not a paste
        self.wait_trace("FFGG")
        self.assertEqual(self.table(client), "gamma")
        self.assertEqual(self.srv.pane_bytes(), b"g")
        client.wait_table("root")
        self.enter(client, "f", "gamma")
        self.wait_trace("FFGGF")
        client.send("é")                              # LANG=C: the UTF-8 bytes, a nonmember (R8)
        client.wait_table("root")
        self.wait_pane(b"g\xc3\xa9")
        self.wait_trace("FFGGF")
        client.send(BRACKETED_PASTE % b"\x01f")      # a prefix inside a paste is not a prefix
        self.wait_pane(b"g\xc3\xa9\x01f")
        self.wait_trace("FFGGF")
        self.assertEqual(self.table(client), "root")


class CopyModeMemberTests(LeaderCase):
    """A member command may change tables; the plugin neither helps nor interferes (PRD §4: no copy-mode
    integration). Measured on 3.8a: R9–R12."""

    def test_copy_mode_member_stays_in_the_group_until_a_nonmember_then_q_exits(self):
        km = brharness.Fixture.second_keymap(repeat_ms=WIDE_MS)
        self.load(km, km.declarations + ("bind-repeat v view 'copy-mode'",))
        client = self.attach()
        self.enter(client, "v", "view")
        self.assertEqual(self.mode(), "1")            # copy mode is active on the recorder pane...
        self.assertEqual(self.table(client), "view")  # ...while the CLIENT stays in the group's table
        self.assertEqual(self.srv.trace(), "")
        client.send("f")                              # member of gamma: not fired; the nonmember ends the group
        client.wait_table("root")
        self.no_change(client, b"", "")
        self.assertEqual(self.mode(), "1")            # copy mode itself is untouched
        client.send("q")                              # in root, q is copy mode's cancel
        self.assertTrue(brharness.wait_until(lambda: self.mode() == "0"), "q did not leave copy mode")
        client.send("q")                              # plain text again
        self.wait_pane(b"q")
        client.wait_table("root")
        self.enter(client, "f", "gamma")              # nothing stale: a fresh entry works
        self.wait_trace("F")
        client.wait_table("root")
        self.enter(client, "v", "view")
        client.send("q")                              # q AT ONCE is a NONMEMBER of view: the group ends...
        client.wait_table("root")
        self.assertEqual(self.mode(), "1")            # ...and copy mode stays
        client.send("q")                              # the second q, from root, exits
        self.assertTrue(brharness.wait_until(lambda: self.mode() == "0"), "second q did not leave copy mode")
        self.wait_trace("F")
        self.assertEqual(self.srv.pane_bytes(), b"q")


class ReadOnlyClientTests(LeaderCase):
    """attach -r (spec_gaps G19): the entry press is refused by tmux after switch-client -T already ran; the
    client recovers on the next key. Documented, not worked around (PRD forbids interceptors)."""

    def test_read_only_client_shows_the_error_and_recovers_on_the_next_key(self):
        self.load(brharness.Fixture.second_keymap(repeat_ms=WIDE_MS))
        writer = self.attach()
        reader = ReadOnlyPtyClient(self.srv)
        self.addCleanup(reader.close)
        reader.attach()
        clients = self.srv.run("list-clients", "-F", "#{client_name} #{client_readonly}").stdout
        self.assertIn("%s 1" % reader.name, clients, "the read-only client is not listed with client_readonly 1")
        for attempt in (1, 2):                        # refused, then recovered and refused again
            self.press(reader, b"\x01", "prefix")     # switch-client -T is allowed for a read-only client...
            reader.send("f")                          # ...send-keys -K is not: the error reaches ITS terminal
            reader.read_until("read-only")
            self.assertEqual(self.table(reader), "root")
            self.assertEqual((self.srv.trace(), self.srv.pane_bytes()), ("", b""))
            reader.send("g")                          # the next key: no second error, nothing anywhere
            self.assert_no_message(reader, "read-only")
            self.assertEqual(self.table(reader), "root")
        self.enter(writer, "f", "gamma")              # the writable client is unaffected
        self.wait_trace("F")
        reader.send("g")
        self.no_change(reader, b"", "F")
        self.assertEqual((self.table(writer), self.table(reader)), ("gamma", "root"))


STATUS_LINE = "set -g status-format[0] '[#{client_key_table}]'"  # the live table, verbatim, no theme (BR6)
INERT_TUBULAR = (  # text only — Tubular is not installed (BR9); what a user may already have set
    "set -g @tubular_tables ' alpha:resize'",
    "set -g @tubular_alpha_color '#ffa066'",
)


class StatusLineKeymap(brharness.Keymap):
    """alpha_beta plus the synthetic status line and two inert Tubular options in the server conf."""

    @property
    def conf_lines(self):
        return super().conf_lines + (STATUS_LINE,) + INERT_TUBULAR   # the base sequence type, extended


def status_line_keymap():
    """Fixture.alpha_beta's keymap on the status-line conf."""
    return StatusLineKeymap("alpha_beta", b"\x02", {"alpha": "ab", "beta": "d"}, {}, brharness.REPEAT_MS, None)


class StatusLineTableTests(ProductCase):
    """BR6: the live table name reaches a plain status line verbatim — on entry, at the native timeout and on an
    early exit through a nonmember — and neither the load nor the hot path writes any option (above all
    @tubular_*, which is also BR9: no configuration writes). Research facts R1–R12."""

    def load(self, km, declarations=None):
        """ProductCase.load with the options snapshot bracketed around the product load: the server must be
        running for a snapshot and ProductCase.load starts it, so the steps are spelled out here (the server
        cannot be started twice, R11)."""
        self.km = km
        self.srv.start_recorder(km.conf_lines)
        self.options_before = self.srv.snapshot("options")
        path = self.ws.write_declarations(km.declarations if declarations is None else tuple(declarations))
        result = self.srv.load_entrypoint("explicit", self.ws.checkout(), declarations=path)
        self.options_after_load = self.srv.snapshot("options")
        return result

    def rendered(self, client, text, timeout):
        """Consume the status-line redraw that shows `text` (verbatim); a timeout FAILS with a message instead
        of erroring (R9: read_until raises HarnessError and consumes through the match)."""
        try:
            return client.read_until(text, timeout)
        except brharness.HarnessError:
            self.fail("the status line never showed %r within %.1f s" % (text, timeout))

    @staticmethod
    def tubular_lines(snapshot):
        """The @tubular_* lines of a show-options -g snapshot, as tmux printed them (R8: quoted, sorted)."""
        return [line for line in snapshot.decode().splitlines() if line.startswith("@tubular")]

    @staticmethod
    def without_trace(snapshot):
        """The snapshot minus the fixture's own @trace line (the member commands append to the GLOBAL option,
        F11; the product must not add anything beyond it, R7)."""
        return b"\n".join(line for line in snapshot.splitlines() if not line.startswith(b"@trace"))

    def test_table_name_reaches_the_status_line_on_entry_timeout_and_early_exit(self):
        """BR6: a plain status-format[0] '[#{client_key_table}]' shows alpha on entry, root after the native
        timeout with no key, and root right after a nonmember exits — the name verbatim, no theme (R1–R6)."""
        self.load(status_line_keymap())
        client = self.attach()
        self.rendered(client, b"[root]", 1.0)                    # R1: written whole, at once, on attach
        # Live entry: prefix a — 'alpha' verbatim (R2: +1 ms). `pressed` is taken BEFORE the member key: the
        # bounded wait below must hold even when its poll lands a few ms late.
        self.press(client, self.km.prefix, "prefix")
        pressed = time.monotonic()
        self.press(client, b"a", "alpha")
        self.rendered(client, b"[alpha]", 1.0)
        self.assertEqual(self.table(client), "alpha")
        # Native timeout: no key; 'root' again once the window ended (R3: +602 ms at repeat-time 600; the
        # redraw is event-driven, R4 — status-interval is never touched).
        self.rendered(client, b"[root]", brharness.REPEAT_MS / 1000 + 1.0)   # bounded wait PAST repeat-time
        self.assertGreaterEqual(time.monotonic() - pressed, brharness.REPEAT_MS / 1000)
        self.assertEqual(self.table(client), "root")
        # Early exit through a nonmember: 'd' is beta's member, not alpha's — root at once (R6: +0 ms) and the
        # key reaches the pane once.
        self.enter(client, b"a", "alpha")
        self.rendered(client, b"[alpha]", 1.0)
        client.send(b"d")
        self.rendered(client, b"[root]", 1.0)
        self.assertEqual(self.table(client), "root")
        self.wait_pane(b"d")

    def test_neither_the_load_nor_the_hot_path_writes_an_option(self):
        """BR9: the options snapshot is byte-identical before/after the product load and after the key sequence
        (minus the fixture's own @trace line, R7); the seeded @tubular_* options survive verbatim (R8) and
        status-format[0] is untouched — no restyle, no theme, no auto-registered anything."""
        self.load(status_line_keymap())
        self.assertEqual(self.options_after_load, self.options_before)       # R7: byte-identical
        self.assertEqual(self.tubular_lines(self.options_before),
                         ['@tubular_alpha_color "#ffa066"', '@tubular_tables " alpha:resize"'])  # R8: sorted
        client = self.attach()
        self.enter(client, b"a", "alpha")
        self.rendered(client, b"[alpha]", 1.0)
        client.send(b"d")
        self.rendered(client, b"[root]", 1.0)
        after = self.srv.snapshot("options")
        self.assertEqual(self.without_trace(after), self.without_trace(self.options_before))
        self.assertEqual(self.tubular_lines(after), self.tubular_lines(self.options_before))
        self.assertEqual(self.srv.run("show-options", "-gv", "status-format[0]").stdout.strip(),
                         "[#{client_key_table}]")                            # no restyle, no theme


if __name__ == "__main__":
    unittest.main()
