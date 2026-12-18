"""KEY validation and tmux-boundary escaping tests for scripts/bind-repeat.sh (PRP P1.M2.T1.S2).

After the P1.M2.T1.S1 field protocol, KEY is refused when it contains whitespace
or control characters (reported by length only, never echoed) or is a wildcard or
mouse/wheel pseudo-key (Any, None, Mouse*, BMouse*, Wheel*, *Mouse, DoubleClick*,
TripleClick*). KEY_ARG is '\\;' for a lone ';' — the argv element bind-key needs at
the tmux CLI boundary — and KEY unchanged otherwise. Nothing reaches tmux here
(P1.M2.T2 adds the bind-key calls).
"""

import subprocess
import unittest

from test_adapter import SHAPE, AdapterCase, SH, SCRIPT, fields

# Like test_adapter.DUMP, but reads back the KEY contract of this item.
DUMP_KEY = '. "$0" "$@"; printf \'%s\\0\' "$KEY" "$KEY_ARG" "$TABLE"'


def key_remedy(table):
    return "write one tmux key such as Left, M-Up or C-x, e.g. bind-repeat Left %s 'resize-pane -L 2'" % table


PASSTHROUGH = ("Left", "M-Up", "C-x", ",", ".", "=", "-", "[", "]", "Up", "F1", "Space", "Enter", "Tab",
               "BSpace", "S-Left", "C-M-Left", "~", "#", "é", "a;b", ";foo", "C-;", "-x")
CTRL = "\t\n\r\x01\x1b\x7f"


class KeyValidationTests(AdapterCase):
    def read_back(self, key):
        """Run the script with `key` and return KEY, KEY_ARG, TABLE read back NUL-terminated."""
        argv = [SH, "-c", DUMP_KEY, SCRIPT] + fields(key=key)
        proc = subprocess.run(argv, env=self.env, capture_output=True, timeout=10)
        self.assertEqual((proc.returncode, proc.stderr), (0, b""), proc.stdout)
        self.assertEqual(self.install_calls(), [])  # the probe, then the P1.M2.T2.S1 install calls
        return proc.stdout.decode().split("\0")

    def test_keys_pass_through_unchanged(self):
        for key in PASSTHROUGH:
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""), key)  # silent, no tmux
            self.assertEqual(self.read_back(key), [key, key, "resize-repeat", ""], key)

    def test_literal_semicolon_is_escaped(self):
        self.assertEqual(self.read_back(";"), [";", "\\;", "resize-repeat", ""])
        self.assertEqual(self.read_back("\\;"), ["\\;", "\\;", "resize-repeat", ""])  # already escaped: verbatim
        proc = self.run_adapter(fields(key=";", table="alpha", command="display-message ;"))
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (0, b"", b""))

    def test_whitespace_and_control_keys_are_rejected_without_echo(self):
        for key in (" ", "Left ", "a b", "a\tb", "a\nb", "\r", "\x01", "\x1b", "\x7f"):
            proc = self.run_adapter(fields(key=key))
            self.assertEqual((proc.returncode, proc.stdout), (1, b""), repr(key))
            match = SHAPE.match(proc.stderr.decode())
            self.assertIsNotNone(match, repr(key))  # one line: the key never breaks the diagnostic shape
            self.assertEqual(match.group("problem"),
                             "invalid KEY (length %d) for TABLE 'resize-repeat': "
                             "whitespace and control characters are not a key" % len(key.encode()), repr(key))
            self.assertEqual(match.group("remedy"), key_remedy("resize-repeat"))
            lines = proc.stderr.decode().split("\n")  # control bytes are never echoed: one line, one newline
            self.assertEqual(lines[1:], [""], repr(key))
            for byte in CTRL:
                self.assertNotIn(byte, lines[0], repr(key))
        self.assertEqual(self.tmux_calls(), 0)

    def test_pseudo_keys_are_rejected_by_name(self):
        for key in ("Any", "None", "Mouse", "MouseDown1", "MouseDragEnd1Pane", "BMouseDown1", "WheelUp",
                    "WheelDown", "DoubleClick1", "TripleClick1", "DragMouse"):
            match = self.assert_rejected(fields(key=key, table="beta"),
                                         "unsupported KEY '%s' for TABLE 'beta': "
                                         "wildcard, mouse and wheel keys are not supported" % key)
            self.assertEqual(match.group("remedy"), key_remedy("beta"))

    def test_field_protocol_runs_first(self):
        self.assert_rejected(["s/tmp/br.sock", "k", "tresize-repeat", "cresize-pane -L 2", "x"], "empty KEY")
        self.assert_rejected(fields(key="Any", extra="oops"), "unexpected extra argument after COMMAND")
        self.assert_rejected(fields(key=" ", command=" \t"), "blank COMMAND (length 2) for KEY ' '")
        self.assert_rejected(fields(key=" "), "invalid KEY (length 1)")

    def test_lengths_are_bytes_under_forced_c_locale(self):
        self.env["LC_ALL"] = "C.utf8"  # the script must still count bytes: NBSP is 2 bytes, 1 character
        self.assert_rejected(fields(key=" \u00a0"), "invalid KEY (length 3) for TABLE 'resize-repeat'")
        # NBSP alone is not ASCII whitespace: left to tmux (let tmux canonicalize)
        self.assertEqual(self.read_back("\u00a0"), ["\u00a0", "\u00a0", "resize-repeat", ""])


if __name__ == "__main__":
    unittest.main()
