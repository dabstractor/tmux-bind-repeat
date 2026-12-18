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
"""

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
