"""Probe 2: ambiguous cases on distinct keys (no leftovers) + attribution of $HOME expansion to tmux's parser."""
import os, re, shlex, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import brharness as bh  # noqa: E402
ws = bh.Workspace(); srv = bh.Server(ws.socket_path, env=ws.env, root=ws.root); srv.start([], "sleep 60")
co = ws.checkout(); client = bh.PtyClient(srv, cols=200).attach()
entry = os.path.join(co, bh.ENTRY_POINT)
srv.run("set-option", "-g", "@plugin", bh.PLUGIN_NAME)
runner = ws.path(bh.TPM_FIXTURE); open(runner, "w").write(bh.TPM_MIMIC); os.chmod(runner, 0o755)
sent = ws.path("sentinel")
def load(text):
    p = ws.path("repeat-keys.conf"); open(p, "w").write(text)
    srv.run("set-option", "-g", "@bind-repeat-file", p)
    global client
    client.close(); client = bh.PtyClient(srv, cols=200).attach()
    cp = srv.run("run-shell", " ".join(shlex.quote(x) for x in (runner, entry)))
    try:
        client.read_until("tmux-bind-repeat:", 2.0); time.sleep(0.25); client._drain()
        m = bytes(client._buf[:300]).decode("utf-8", "replace"); client._buf = bytearray()
        m = "tmux-bind-repeat:" + m
    except bh.HarnessError:
        m = ""
    return m, os.path.exists(sent)
def lk(*a):
    cp = srv.run(*a, check=False); return (cp.returncode, cp.stdout.strip()[:120], cp.stderr.strip()[:100])
V = "bind-repeat M-Right alpha 'display-message -p ok'"
m, s = load(V + "\n"); print("valid: msg=%r sentinel=%s" % (m, s))
m, s = load("bind-repeat M-Left alpha '$(touch %s)'\n%s\n" % (sent, V))
print("\n[$(touch sentinel)] msg=%r\n  sentinel=%s  -T alpha M-Left=%r" % (re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", m), s, lk("list-keys", "-T", "alpha", "M-Left")))
m, s = load("bind-repeat C-a alpha 'display-message -p x;'\n%s\n" % V)
print("\n[trailing ;] msg=%r\n  -T alpha C-a=%r  -T prefix C-a=%r" % (re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", m), lk("list-keys", "-T", "alpha", "C-a"), lk("list-keys", "-T", "prefix", "C-a")))
m, s = load("bind-repeat C-b alpha ';'\n%s\n" % V)
print("\n[lone ;] msg=%r\n  -T alpha C-b=%r" % (re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", m), lk("list-keys", "-T", "alpha", "C-b")))
m, s = load("bind-repeat C-c alpha 'display-message -p \"$HOME\" #{pane_id} $(id) `id`'\n%s\n" % V)
print("\n[$HOME #{} $() backtick] msg=%r\n  -T alpha C-c=%r" % (re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", m), lk("list-keys", "-T", "alpha", "C-c")))
srv.run("bind-key", "-T", "alpha", "K", 'display-message -p "$HOME" #{pane_id}')
print("  plain bind-key (no alias):", lk("list-keys", "-T", "alpha", "K"))
srv.run("set-option", "-s", "command-alias[77]", "probe=display-message -p #{q:1}")
srv.run("probe", 'a"$HOME"b #{x} $(id)')
print("  bare alias w/ q:1 bound?  n/a; alias expansion test via list-keys next")
srv.run("set-option", "-s", "command-alias[78]", "pb=bind-key -T alpha J #{q:1}")
srv.run("pb", 'display-message -p "$HOME" #{pane_id}')
print("  alias->bind-key with #{q:1}:", lk("list-keys", "-T", "alpha", "J"))
print("  list-keys -T semi '\\;' (empty table expected):", lk("list-keys", "-T", "semi", "\\;"))
print("  list-keys -T alpha -- C-a:", lk("list-keys", "-T", "alpha", "--", "C-a"))
client.close(); srv.stop(); ws.close(); print("\ndone")
