"""Hand-written NATIVE control pair (no product code): the reference the product is compared against
(BR2, BR3; BR4 evidence "compare against a hand-written native control group"; SPEC "Deterministic
acceptance fixture"). For every member of a synthetic keymap two native bindings are installed BY HAND
through Server.run — the tmux CLI boundary — exactly what the plugin must reproduce:
    prefix[KEY] -> switch-client -T TABLE \\; send-keys -K \\; refresh-client   (non-repeatable dispatcher)
    TABLE[KEY]  -> set-option -ag @trace MARKER                               (bind-key -r member)
Everything is asserted through the @trace counter, the client key table and the raw pane bytes — never
through binding text. P1.M1.T2.S2 adds expiry/interval tests on ControlCase;
P1.M4 compares the product against these helpers. See architecture/harness_design.md ("Known gotchas
encoded as tests") and the S4 fixture contract (Fixture.alpha_beta / Fixture.second_keymap).

P1.M1.T2.S2 adds the BR4 timing oracle. The rule below is MEASURED on tmux 3.8a (research/notes.md
§1), not inferred: repeat-time 0 grants no window at all (the switch and the reset happen in one key
event, so a CLI poll never sees the group table); inside a window the SAME key re-arms the timer
with repeat-time while any DIFFERENT member key re-arms it with initial-repeat-time (0 ->
repeat-time). native_window_ms() encodes that rule, and every generated interval/root-shortcut test
prints one "[br4-timing]" line so P1.M5.T2.S1 can collect the evidence per tmux version.
"""

import time
import unittest

import brharness

ESCAPED_SEPARATOR = "\\;"  # ONE argv element (backslash + ';'): at the tmux CLI boundary a bare ';' is a command separator


def member_argv(key, table, marker):
    """The repeatable group member: bind-key -r -T TABLE -- KEY set-option -ag @trace MARKER."""
    return ("bind-key", "-r", "-T", table, "--", key, "set-option", "-ag", "@trace", marker)


def dispatcher_argv(key, table):
    """The prefix entry point: switch-client -T TABLE \\; send-keys -K \\; refresh-client (no -r)."""
    return (
        "bind-key", "-T", "prefix", "--", key,
        "switch-client", "-T", table, ESCAPED_SEPARATOR,
        "send-keys", "-K", ESCAPED_SEPARATOR,
        "refresh-client",
    )


def bind_control_pairs(srv, km):
    """Install member + dispatcher for every member of Keymap km, in km.groups order."""
    for table, keys in km.groups.items():
        for key in keys:
            srv.run(*member_argv(key, table, km.markers()[key]))
            srv.run(*dispatcher_argv(key, table))


# (initial-repeat-time, repeat-time) in ms — one fresh server per pair, pinned IN THE FIXTURE conf
# only (BR4: the test never runs set-option; the two options are never touched anywhere else).
INTERVAL_CASES = ((600, 600), (0, 600), (600, 0), (0, 0), (150, 600), (600, 150))
MARGIN_S = 0.30  # upper slack on every measured window (observed overshoot < 0.02 s on 3.8a)
TIMER_JITTER_S = 0.01  # lower-bound slack: the server's event loop fires ms-truncated timers up to
# ~4 ms early (0.5996 s and 0.596 s measured for a 600 ms window on 3.8a, matrix pre-check and
# research/notes.md §2); a genuinely missing window is hundreds of ms short, never 10 ms


def native_window_ms(initial_ms, repeat_ms, same_key=False) -> int:
    """The window (ms) tmux grants after a member press — measured on 3.8a (research/notes.md §1):
    repeat-time 0 -> no window at all; the SAME key pressed again inside the window -> repeat-time;
    any other member -> initial-repeat-time (0 -> repeat-time). BR4: the product must honor exactly
    this. Pure and importable (P1.M4.T3.S1 compares the product's windows against it)."""
    if repeat_ms == 0:
        return 0
    if same_key:
        return repeat_ms
    return repeat_ms if initial_ms == 0 else initial_ms


class ControlCase(unittest.TestCase):
    """A fresh pinned server, hand-written pairs and ONE real PTY client; shared by every control test."""

    def setUp(self):
        self.ws = brharness.Workspace()
        self.addCleanup(self.ws.close)
        self.srv = brharness.Server(self.ws.socket_path, env=self.ws.env, root=self.ws.root)
        self.addCleanup(self.srv.stop)
        self.km = None
        self.client = None

    def start(self, km):
        """Recorder pane with the keymap's conf, the hand-written pairs, one client attached in root."""
        self.km = km
        self.srv.start_recorder(km.conf_lines)
        bind_control_pairs(self.srv, km)
        self.assertEqual(self.srv.trace(), "")      # '@trace' starts empty ('' while unset)
        self.assertEqual(self.srv.pane_bytes(), b"")
        self.client = brharness.PtyClient(self.srv)
        self.addCleanup(self.client.close)
        self.client.attach()
        self.assertEqual(self.srv.tables(), {self.client.name: "root"})

    def table(self):
        return self.srv.tables()[self.client.name]

    def press(self, key, table):
        """Send one key; bounded wait until the client is in `table` (at once if it already is)."""
        self.client.send(key)
        self.client.wait_table(table)

    def enter(self, key, table):
        """prefix then key: the group entry point."""
        self.press(self.km.prefix, "prefix")
        self.press(key, table)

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

    def version(self):
        """The server's tmux version ('3.8a' on this host) — recorded on every [br4-timing] line."""
        return self.srv.run("display-message", "-p", "#{version}").stdout.strip()

    def enter_to_root(self, key, table):
        """prefix + key, then the native expiry: seconds from JUST BEFORE the key is sent until the
        client is back in root. The clock starts before send() because wait_table()'s own clock starts
        too late for the elapsed >= interval lower bound (research/notes.md §2: 0.596 s measured for a
        600 ms window when the observation is nested inside another wait)."""
        self.press(self.km.prefix, "prefix")
        started = time.monotonic()
        self.client.send(key)
        self.client.wait_table(table)         # the entry happened (repeat > 0 only)
        self.client.wait_table("root")        # bounded by OBSERVE_TIMEOUT: the native timer ends the wait
        return time.monotonic() - started

    def member_to_root(self, key, table):
        """A member key pressed INSIDE the window (the client is already in `table`), then the native
        expiry — the window runs from THIS press."""
        started = time.monotonic()
        self.client.send(key)
        self.client.wait_table(table)         # at once: already in the group — proves nothing on its own
        self.client.wait_table("root")        # the window running from this press
        return time.monotonic() - started

    def assert_window(self, elapsed, expected_ms, label):
        """BR4 windows: expected_ms - TIMER_JITTER_S <= elapsed <= expected_ms + MARGIN_S (never a
        sleep; the poll ends with the native timer; the lower bound carries the ms-truncation
        epsilon — see TIMER_JITTER_S)."""
        low = expected_ms / 1000.0 - TIMER_JITTER_S
        self.assertTrue(
            low <= elapsed <= low + TIMER_JITTER_S + MARGIN_S,
            "%s window %.3fs outside [%.3f, %.3f] (tmux %s)"
            % (label, elapsed, low, low + TIMER_JITTER_S + MARGIN_S, self.version()),
        )


class EntryOnceMemberRepeatNonmemberTests(ControlCase):
    """BR2: every member is a prefix entry point; entry and later presses run exactly once.
    BR3: a bare member of ANOTHER group never enters it; plain text keeps native nonmember behavior."""

    def test_alpha_beta_entry_once_member_repeat_nonmember_delivered_once(self):
        self.start(brharness.Fixture.alpha_beta())      # prefix C-b; alpha {a,b}; beta {d}; no root shortcut
        self.enter("a", "alpha")                        # prefix a: the entry point
        self.wait_trace("A")                            #   executed exactly once ('AA' fails here)
        self.assertEqual(self.table(), "alpha")
        self.press("b", "alpha")                        # bare b: member repeats natively
        self.wait_trace("AB")
        self.assertEqual(self.table(), "alpha")
        self.press("d", "root")                         # bare d: member of beta, NONmember of alpha -> root
        self.wait_trace("AB")                           #   no cross-group entry, no marker
        self.wait_pane(b"d")                            #   delivered to the pane once
        self.press("a", "root")                         # bare a: unbound in root, plain text
        self.wait_trace("AB")                           #   no re-entry; wait_table("root") proves nothing
        self.wait_pane(b"da")                           #   here (already in root), so observe the pane
        self.assertEqual(self.table(), "root")
        self.enter("d", "beta")                         # prefix d: the second group's entry point
        self.wait_trace("ABD")
        self.assertEqual(self.table(), "beta")
        self.assertEqual(self.srv.pane_bytes(), b"da")  # nothing but d and a ever reached the pane

    def test_second_keymap_root_shortcut_marker_once_and_no_pane_bytes(self):
        self.start(brharness.Fixture.second_keymap())   # prefix C-a; gamma {f,g}; delta {h}; root r -> R
        self.enter("f", "gamma")
        self.wait_trace("F")
        self.press("g", "gamma")
        self.wait_trace("FG")
        self.press("r", "root")                         # bare r: nonmember of gamma, bound in root
        self.wait_trace("FGR")                          #   root shortcut fires exactly once
        self.assertEqual(self.srv.pane_bytes(), b"")    #   and nothing reached the pane
        self.press("x", "root")                         # bare x: unbound plain text
        self.wait_trace("FGR")
        self.wait_pane(b"x")                            #   delivered once
        self.enter("h", "delta")
        self.wait_trace("FGRH")
        self.assertEqual(self.srv.pane_bytes(), b"x")   # r never reached the pane; x did, once


class DispatcherSeparatorTests(ControlCase):
    """Why the dispatcher uses the argv element '\\;': a bare ';' argv element is a command separator at
    the tmux CLI boundary — the binding is truncated after switch-client and the rest runs immediately
    against no client (harness_design "Known gotchas encoded as tests")."""

    def test_bare_semicolon_argv_truncates_the_dispatcher_and_never_executes_the_entry(self):
        km = brharness.Fixture.alpha_beta()
        self.km = km                                    # enter() below reads km.prefix
        self.srv.start_recorder(km.conf_lines)
        self.srv.run(*member_argv("a", "alpha", km.markers()["a"]))
        with self.assertRaisesRegex(brharness.HarnessError, r"tmux exited [1-9]"):
            self.srv.run(
                "bind-key", "-T", "prefix", "--", "a",
                "switch-client", "-T", "alpha", ";", "send-keys", "-K", ";", "refresh-client",  # bare ';'
            )
        self.client = brharness.PtyClient(self.srv)
        self.addCleanup(self.client.close)
        self.client.attach()
        self.enter("a", "alpha")                        # the truncated dispatcher only switched the table
        self.assertFalse(                               # the entry never executed: bounded 0.3 s must-not window
            brharness.wait_until(lambda: self.srv.trace(), 0.3),
            "a dispatcher bound with bare ';' executed the entry: %r" % self.srv.trace(),
        )


def _interval_test(initial_ms, repeat_ms):
    """One generated Family A method per (initial-repeat-time, repeat-time) pair — the pair lives in
    the fixture conf, so each pair needs its own fresh server (its own setUp)."""

    def test(self):
        self.start(brharness.Fixture.alpha_beta(repeat_ms=repeat_ms, initial_ms=initial_ms))
        expected = native_window_ms(initial_ms, repeat_ms)          # the first-key window (0 -> no window)
        if repeat_ms == 0:
            # (600,0) and (0,0): the entry runs exactly once and the client is back in root right
            # after the key — switch-client and the native reset happen in ONE key event, so a CLI
            # poll never sees alpha (wait_table("alpha") would time out). The zero window is proven
            # behaviourally — a bare member (even the SAME key) reaches the pane — never by a timing
            # lower bound of 0.
            self.press(self.km.prefix, "prefix")
            self.client.send("a")
            self.wait_trace("A")                                     # exactly once ('AA' fails)
            to_root = self.client.wait_table("root")                # prompt: already root (~poll interval)
            self.assertEqual(self.table(), "root")
            self.press("b", "root")                                  # no active group: a bare member is text
            self.wait_pane(b"b")
            self.wait_trace("A")                                     # unchanged
            self.press(self.km.prefix, "prefix")
            self.client.send("a")
            self.wait_trace("AA")
            self.assertEqual(self.table(), "root")
            self.client.send("a")                                    # the SAME key again: still no repeat
            self.wait_pane(b"ba")
            self.wait_trace("AA")
            print("[br4-timing] tmux=%s initial=%d repeat=%d no-window entry_to_root=%.3f"
                  % (self.version(), initial_ms, repeat_ms, to_root))
            return
        # Window after the entry key: initial-repeat-time (0 -> repeat-time). enter_to_root starts the
        # clock before send() so elapsed >= interval actually holds.
        t_entry = self.enter_to_root("a", "alpha")
        self.wait_trace("A")
        self.assert_window(t_entry, expected, "entry")
        self.client.send("b")                                        # after the expiry: plain text, no stale reset
        self.wait_pane(b"b")
        self.wait_trace("A")
        self.assertEqual(self.table(), "root")
        # A DIFFERENT member inside the window: the timer restarts with the FIRST-key interval (3.8a,
        # measured — not repeat-time). Press it at once: with a 150 ms entry window the budget is only
        # ~130 ms, and the trace is verified AFTER the press, never before it.
        self.press(self.km.prefix, "prefix")
        self.client.send("a")
        self.client.wait_table("alpha")
        t_member = self.member_to_root("b", "alpha")
        self.wait_trace("AAB")
        self.assert_window(t_member, expected, "member")
        self.client.send("b")                                        # after that expiry: text again
        self.wait_pane(b"bb")
        self.wait_trace("AAB")
        # The SAME key inside the window: repeat-time.
        self.press(self.km.prefix, "prefix")
        self.client.send("a")
        self.client.wait_table("alpha")
        t_same = self.member_to_root("a", "alpha")
        self.wait_trace("AABAA")
        self.assert_window(t_same, native_window_ms(initial_ms, repeat_ms, same_key=True), "same key")
        self.assertEqual(self.srv.pane_bytes(), b"bb")               # nothing but the two bare b's reached the pane
        self.assertEqual(self.table(), "root")
        print("[br4-timing] tmux=%s initial=%d repeat=%d entry=%.3f member=%.3f same_key=%.3f"
              % (self.version(), initial_ms, repeat_ms, t_entry, t_member, t_same))
    test.__name__ = "test_intervals_initial_%d_repeat_%d" % (initial_ms, repeat_ms)
    test.__doc__ = "alpha_beta with initial-repeat-time %d / repeat-time %d (BR4)" % (initial_ms, repeat_ms)
    return test


class IntervalControlTests(ControlCase):
    """BR4: native expiry and the two intervals incl. zero, one fresh server per pair (conf-pinned)."""


for _initial, _repeat in INTERVAL_CASES:
    setattr(IntervalControlTests, "test_intervals_initial_%d_repeat_%d" % (_initial, _repeat),
            _interval_test(_initial, _repeat))


def _root_shortcut_test(initial_ms, repeat_ms):
    """One generated Family B method per (initial-repeat-time, repeat-time) pair."""

    def test(self):
        self.start(brharness.Fixture.second_keymap(repeat_ms=repeat_ms, initial_ms=initial_ms))  # root r -> R
        self.press(self.km.prefix, "prefix")
        self.client.send("f")
        if repeat_ms:                                                # an ACTIVE group exists
            self.client.wait_table("gamma")
            self.wait_trace("F")
            self.press("g", "gamma")                                 # inside the window, at once
            self.wait_trace("FG")
            expected = "FGR"
        else:                                                        # no window: the entry already left us in root
            self.wait_trace("F")
            self.assertEqual(self.table(), "root")                   # no active group to be "during"
            expected = "FR"
        self.press("r", "root")                                      # bare r: nonmember of gamma, bound in root
        self.wait_trace(expected)                                    # fires exactly once, resets to root
        self.assertEqual(self.srv.pane_bytes(), b"")                 # and nothing reached the pane
        self.press("g", "root")                                      # after the reset a bare member is plain text
        self.wait_pane(b"g")
        self.wait_trace(expected)
        self.assertEqual(self.table(), "root")
        print("[br4-timing] tmux=%s initial=%d repeat=%d root_shortcut=once"
              % (self.version(), initial_ms, repeat_ms))
    test.__name__ = "test_root_shortcut_initial_%d_repeat_%d" % (initial_ms, repeat_ms)
    test.__doc__ = "second_keymap with initial-repeat-time %d / repeat-time %d (BR3/BR4)" % (initial_ms, repeat_ms)
    return test


class RootShortcutDuringRepeatTests(ControlCase):
    """BR3/BR4: a root shortcut during an active group fires once and resets to root; with repeat-time 0
    there is no active group and the shortcut fires from root."""


for _initial, _repeat in INTERVAL_CASES:
    setattr(RootShortcutDuringRepeatTests, "test_root_shortcut_initial_%d_repeat_%d" % (_initial, _repeat),
            _root_shortcut_test(_initial, _repeat))
