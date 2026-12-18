"""BR4 on the REAL product against the hand-written native control (P1.M4.T3.S1): the SAME keystroke script runs
twice per (initial-repeat-time, repeat-time) pair, each on a FRESH server — once with the hand-written pairs of
tests/test_control.py (bind_control_pairs: what the plugin must reproduce) and once with the bindings the product
generates from the same declarations (README explicit recipe). Both runs must leave identical @trace sequences,
identical pane bytes and identical client key-table transitions, and every measured window must land in
[interval, interval + MARGIN_S] on BOTH rigs, with the interval predicted by test_control.native_window_ms (the
measured 3.8a rule: repeat-time 0 -> no window; the same key again -> repeat-time; any other member ->
initial-repeat-time, 0 -> repeat-time). The stale-reset probe runs inside the same script: prefix a, wait past
the interval, prefix d, then IMMEDIATELY bare b (a member of the expired alpha): b reaches the pane while beta
is the active table — alpha is never restored. Every pair prints two "[br4-timing]" lines (rig=control,
rig=product) in the test_control format so P1.M5.T2.S1 collects one timing table per tmux version.
Measured facts: plan/001_fdc5bc2c748f/P1M4T3S1/research/notes.md (F1–F6, tmux 3.8a)."""

import collections
import time
import unittest

import brharness
import test_control
import test_input

SETTLE_S = 0.3  # must-not window after the last key of a step: a stale restore or a second run lands here
Record = collections.namedtuple("Record", "trace pane tables timings")


class Rig:
    """One FRESH pinned server with the raw recorder pane and ONE real client, plus the timing helpers of
    test_control.ControlCase — built from the hand-written pairs (product=False) or from the product's own
    bindings (product=True). One Workspace per rig: recorder file, conf and socket are per workspace root (F1)."""

    def __init__(self, case, ws, srv, km, *, product):
        self.case, self.km, self.srv = case, km, srv
        self.seen = []                                       # every table a poll actually confirmed, in order
        srv.start_recorder(km.conf_lines)                    # the pair is pinned IN THE CONF; never set-option
        if product:
            path = ws.write_declarations(km.declarations)
            out = srv.load_entrypoint("explicit", ws.checkout(), declarations=path)   # README explicit recipe
            case.assertEqual((out["stdout"], out["stderr"]), ("", ""))
            for table in sorted(km.groups):
                srv.run("list-keys", "-T", table)            # both groups really landed
        else:
            test_control.bind_control_pairs(srv, km)         # the hand-written native pairs
        self.client = brharness.PtyClient(srv)
        case.addCleanup(self.client.close)
        self.client.attach()
        case.assertEqual(srv.tables(), {self.client.name: "root"})
        case.assertEqual((srv.trace(), srv.pane_bytes()), ("", b""))

    def trace(self):
        return self.srv.trace()

    def pane(self):
        return self.srv.pane_bytes()

    def table(self):
        return self.srv.tables()[self.client.name]

    def land(self, table):
        """Bounded wait until THIS client is in `table`; record the table the poll confirmed (the transitions)."""
        self.client.wait_table(table)
        self.seen.append(self.table())

    def press(self, key, table):
        self.client.send(key)
        self.land(table)

    def wait_trace(self, expected):
        seen = [""]

        def grown():
            seen[0] = self.srv.trace()
            return len(seen[0]) >= len(expected)             # fail fast on overshoot

        if not brharness.wait_until(grown) or seen[0] != expected:
            self.case.fail("@trace is %r, expected %r" % (seen[0], expected))

    def wait_pane(self, expected):
        if not brharness.wait_until(lambda: self.srv.pane_bytes() == expected):
            self.case.fail("pane bytes are %r, expected %r" % (self.srv.pane_bytes(), expected))

    def no_change(self, trace, pane):
        """Must-not window: neither @trace nor the pane may change."""
        seen = [(self.srv.trace(), self.srv.pane_bytes())]

        def changed():
            seen[0] = (self.srv.trace(), self.srv.pane_bytes())
            return seen[0] != (trace, pane)

        self.case.assertFalse(brharness.wait_until(changed, SETTLE_S),
                              "a stale restore changed @trace/pane: now %r, expected %r" % (seen[0], (trace, pane)))

    def enter_to_root(self, key, table):
        """prefix + key, then the native expiry: seconds from JUST BEFORE the key is sent until the client is
        back in root (F3: wait_table's own clock starts too late for the lower bound)."""
        self.press(self.km.prefix, "prefix")
        started = time.monotonic()
        self.client.send(key)
        self.land(table)                                     # the entry happened (window > 0 only)
        self.land("root")                                    # bounded by the native timer
        return time.monotonic() - started

    def member_to_root(self, key, table):
        """A member key pressed INSIDE the window (the client is already in `table`), then the native expiry."""
        started = time.monotonic()
        self.client.send(key)
        self.land(table)                                     # at once: already in the group
        self.land("root")
        return time.monotonic() - started


def stale_probe(rig, trace, pane):
    """The contract's probe: the client is in root and an OLDER group (alpha) has expired. prefix d enters beta;
    b — a member of alpha, NOT of beta — follows IMMEDIATELY (one write: two presses, F4): b is judged in beta,
    ends that group and reaches the pane once (F5). Alpha is never restored: no B marker, table root."""
    rig.press(rig.km.prefix, "prefix")
    rig.client.send(b"db")
    rig.wait_trace(trace + "D")
    rig.land("root")
    rig.wait_pane(pane + b"b")
    rig.no_change(trace + "D", pane + b"b")


def run_script(rig, initial_ms, repeat_ms):
    """THE keystroke script — identical for both rigs; every expectation is LITERAL, so a wrong control can never
    mask a wrong product. Returns the Record; the caller compares the two and judges each rig's windows."""
    case, timings = rig.case, {}
    if repeat_ms == 0:
        # (600,0) and (0,0): no window at all. switch-client and the native reset happen in ONE key event, so a
        # CLI poll never sees alpha (F3): proven behaviourally — a bare member (even the SAME key) reaches the
        # pane — never by a timing lower bound of 0.
        rig.press(rig.km.prefix, "prefix")
        started = time.monotonic()
        rig.client.send("a")
        rig.wait_trace("A")                                  # the entry ran exactly once ('AA' fails)
        rig.land("root")
        timings["entry_to_root"] = time.monotonic() - started
        rig.client.send("b")                                 # no active group: a bare member is text
        rig.wait_pane(b"b")
        rig.wait_trace("A")
        rig.press(rig.km.prefix, "prefix")
        rig.client.send("a")
        rig.wait_trace("AA")
        rig.land("root")
        rig.client.send("a")                                 # the SAME key again: still no repeat
        rig.wait_pane(b"ba")
        rig.wait_trace("AA")
        trace, pane = "AA", b"ba"                            # pre-probe state; the probe appends D and one b
    else:
        timings["entry"] = rig.enter_to_root("a", "alpha")   # the first-key window (0 -> repeat-time)
        rig.wait_trace("A")
        rig.client.send("b")                                 # after the expiry: plain text, no stale reset
        rig.wait_pane(b"b")
        rig.wait_trace("A")
        rig.press(rig.km.prefix, "prefix")
        rig.client.send("a")
        rig.land("alpha")
        timings["member"] = rig.member_to_root("b", "alpha")    # a DIFFERENT member: the first-key interval again
        rig.wait_trace("AAB")                                # verified AFTER the press (150 ms budget)
        rig.client.send("b")                                 # after that expiry: text again
        rig.wait_pane(b"bb")
        rig.wait_trace("AAB")
        rig.press(rig.km.prefix, "prefix")
        rig.client.send("a")
        rig.land("alpha")
        timings["same_key"] = rig.member_to_root("a", "alpha")  # the SAME key: repeat-time
        rig.wait_trace("AABAA")
        trace, pane = "AABAA", b"bb"
    case.assertEqual(rig.table(), "root")
    case.assertEqual((rig.trace(), rig.pane()), (trace, pane))
    stale_probe(rig, trace, pane)                            # appends D and one b
    case.assertEqual((rig.table(), rig.trace(), rig.pane()), ("root", trace + "D", pane + b"b"))
    return Record(trace + "D", pane + b"b", tuple(rig.seen), timings)


def timing_line(rig, version, initial_ms, repeat_ms, timings):
    """The test_control stdout contract with ONE added token (rig=): P1.M5.T2.S1 greps '[br4-timing]'."""
    head = "[br4-timing] tmux=%s initial=%d repeat=%d rig=%s" % (version, initial_ms, repeat_ms, rig)
    if "entry_to_root" in timings:
        return head + " no-window entry_to_root=%.3f" % timings["entry_to_root"]
    return head + " entry=%.3f member=%.3f same_key=%.3f" % (timings["entry"], timings["member"], timings["same_key"])


class TimingCase(test_input.ProductCase):
    """P1.M4.T3.S1 base: two rigs per test on the keymap's fixture — the product rig on ProductCase's own
    server (self.srv, self.ws), the control rig on a SECOND private workspace (F1)."""

    def product_rig(self, km):
        return Rig(self, self.ws, self.srv, km, product=True)

    def control_rig(self, km):
        ws = brharness.Workspace()
        self.addCleanup(ws.close)
        srv = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        self.addCleanup(srv.stop)
        return Rig(self, ws, srv, km, product=False)

    def version(self):
        return self.srv.run("display-message", "-p", "#{version}").stdout.strip()

    def assert_windows(self, record, initial_ms, repeat_ms, rig_name):
        """BR4: every measured window lands in [interval - TIMER_JITTER_S, interval + MARGIN_S], interval
        = the native rule; the no-window entry_to_root is printed, never judged."""
        for label, elapsed in sorted(record.timings.items()):
            if label == "entry_to_root":
                continue
            expected_ms = test_control.native_window_ms(initial_ms, repeat_ms, same_key=label == "same_key")
            low = expected_ms / 1000.0 - test_control.TIMER_JITTER_S
            self.assertTrue(low <= elapsed <= low + test_control.TIMER_JITTER_S + test_control.MARGIN_S,
                            "%s %s window %.3fs outside [%.3f, %.3f] (tmux %s)"
                            % (rig_name, label, elapsed, low,
                               low + test_control.TIMER_JITTER_S + test_control.MARGIN_S, self.version()))

    def assert_options_untouched(self, km):
        """BR4 'never change those options': the product left both intervals as the fixture pinned them."""
        self.assertEqual(self.srv.run("show-options", "-gv", "initial-repeat-time").stdout.strip(), str(km.initial_ms))
        self.assertEqual(self.srv.run("show-options", "-gv", "repeat-time").stdout.strip(), str(km.repeat_ms))

    def compare(self, km, initial_ms, repeat_ms):
        """Run the script on both rigs: one trace, one pane, one transition sequence; windows judged per rig;
        two [br4-timing] lines for P1.M5.T2.S1."""
        control = run_script(self.control_rig(km), initial_ms, repeat_ms)
        product = run_script(self.product_rig(km), initial_ms, repeat_ms)
        self.assertEqual(product[:3], control[:3])           # trace, pane bytes, table transitions
        self.assertEqual(sorted(product.timings), sorted(control.timings))
        for name, record in (("control", control), ("product", product)):
            self.assert_windows(record, initial_ms, repeat_ms, name)
            print(timing_line(name, self.version(), initial_ms, repeat_ms, record.timings))
        self.assert_options_untouched(km)


def _pair_test(initial_ms, repeat_ms):
    def test(self):
        self.compare(brharness.Fixture.alpha_beta(repeat_ms=repeat_ms, initial_ms=initial_ms), initial_ms, repeat_ms)
    test.__name__ = "test_generated_pair_matches_hand_written_pair_initial_%d_repeat_%d" % (initial_ms, repeat_ms)
    test.__doc__ = ("BR4: alpha_beta with initial-repeat-time %d / repeat-time %d — same script, same trace, pane "
                    "and tables on both rigs; every window per the native rule" % (initial_ms, repeat_ms))
    return test


class GeneratedVsHandWrittenTimingTests(TimingCase):
    """BR4 'Compare against a hand-written native control group': one fresh control server AND a fresh product
    server per (initial-repeat-time, repeat-time) pair of test_control.INTERVAL_CASES — incl. both zeros."""


for _initial, _repeat in test_control.INTERVAL_CASES:
    setattr(GeneratedVsHandWrittenTimingTests,
            "test_generated_pair_matches_hand_written_pair_initial_%d_repeat_%d" % (_initial, _repeat),
            _pair_test(_initial, _repeat))


class StaleResetTests(TimingCase):
    """BR4 'Do not reset a subsequent table on expiry' — the contract's probe, spelled out step by step."""

    def test_expiry_returns_to_root_and_never_restores_the_older_group(self):
        """prefix a -> wait past the interval -> prefix d -> IMMEDIATELY bare b (member of alpha): b reaches the
        pane while beta is the active table; the expired alpha is never restored (no B, root afterwards)."""
        km = brharness.Fixture.alpha_beta()                  # 600/600
        records = []
        for name, make in (("control", self.control_rig), ("product", self.product_rig)):
            # Both rigs run BEFORE the [br4-timing] lines print: self.version() asks the PRODUCT server,
            # which does not exist until product_rig() starts it.
            rig = make(km)
            rig.press(km.prefix, "prefix")                   # prefix a ...
            rig.client.send(b"a")
            rig.land("alpha")
            rig.wait_trace("A")
            rig.land("root")                                 # ... wait past the interval: native expiry, root
            rig.press(km.prefix, "prefix")                   # prefix d: beta is the active table ...
            rig.client.send(b"db")                           # ... and IMMEDIATELY bare b: one write, two presses
            rig.wait_trace("AD")                             # D once; nothing of alpha fired
            rig.land("root")                                 # the nonmember ended beta
            rig.wait_pane(b"b")                              # b reached the pane once
            rig.no_change("AD", b"b")                        # alpha is never restored
            self.assertEqual(rig.table(), "root")
            records.append((name, rig.trace(), rig.pane(), tuple(rig.seen)))
        self.assertEqual(records[1][1:], records[0][1:])
        for name, _trace, _pane, _seen in records:
            print("[br4-timing] tmux=%s initial=%d repeat=%d rig=%s stale-reset=none"
                  % (self.version(), km.initial_ms, km.repeat_ms, name))
        self.assert_options_untouched(km)


if __name__ == "__main__":
    unittest.main()
