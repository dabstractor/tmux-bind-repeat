"""P1.M4.T2.S2 probe: the BR8 matrix on a private 3.8a server through the REAL alias (TPM-like load)."""
import os, re, shlex, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import brharness as bh  # noqa: E402

SENT = os.path.join  # shorthand
ws = bh.Workspace()
srv = bh.Server(ws.socket_path, env=ws.env, root=ws.root)
srv.start([], "sleep 60")
checkout = ws.checkout()
client = bh.PtyClient(srv, cols=200).attach()

def entry():
    return os.path.join(checkout, bh.ENTRY_POINT)

def tpm(file=None):
    if file is None:
        srv.run("set-option", "-g", "@plugin", bh.PLUGIN_NAME)
        runner = ws.path(bh.TPM_FIXTURE)
        with open(runner, "w") as h:
            h.write(bh.TPM_MIMIC)
        os.chmod(runner, 0o755)
        cp = srv.run("run-shell", " ".join(shlex.quote(p) for p in (runner, entry())))
        return cp.stdout, cp.stderr
    out = srv.load_entrypoint("tpm", checkout, declarations=file)
    return out["stdout"], out["stderr"]

def fixture(text):
    p = ws.path("repeat-keys.conf")
    with open(p, "w") as h:
        h.write(text)
    return p

def fresh():
    global client
    client.close()
    client = bh.PtyClient(srv, cols=200).attach()

def message():
    """Text of the message line if one is painted within 2 s, else ''."""
    try:
        client.read_until("tmux-bind-repeat:", 2.0)
    except bh.HarnessError:
        return ""
    time.sleep(0.25)
    client._drain()
    text = bytes(client._buf[:260]).decode("utf-8", "replace").replace("\x1b", "<ESC>")
    client._buf = bytearray()
    return "tmux-bind-repeat:" + text

def lk(*args):
    cp = srv.run(*args, check=False)
    return cp.returncode, cp.stdout, cp.stderr.strip()

VALID = "bind-repeat M-Right alpha 'display-message -p ok'\n"
sentinel = ws.path("sentinel")
print("register:", tpm(fixture(VALID)))
fresh()
print("valid load message:", repr(message()))
base = {"keys": srv.snapshot("keys"), "options": srv.snapshot("options"),
        "hooks": srv.run("show-hooks", "-g").stdout, "server": srv.run("show-options", "-s").stdout}
print("list-keys -T prefix M-Right:", repr(lk("list-keys", "-T", "prefix", "M-Right")[1]))
print("list-keys -T alpha:", repr(lk("list-keys", "-T", "alpha")[1]))
print("list-keys -T prefix Up (default):", repr(lk("list-keys", "-T", "prefix", "Up")[1]))

def unchanged():
    after = {"keys": srv.snapshot("keys"), "options": srv.snapshot("options"),
             "hooks": srv.run("show-hooks", "-g").stdout, "server": srv.run("show-options", "-s").stdout}
    return tuple(after[k] == base[k] for k in ("keys", "options", "hooks", "server"))

BAD = [
    ("empty KEY", "bind-repeat '' alpha 'display-message -p x'"),
    ("empty TABLE", "bind-repeat M-Left '' 'display-message -p x'"),
    ("TABLE root", "bind-repeat M-Left root 'display-message -p x'"),
    ("TABLE prefix", "bind-repeat M-Left prefix 'display-message -p x'"),
    ("TABLE copy-mode-vi", "bind-repeat M-Left copy-mode-vi 'display-message -p x'"),
    ("KEY Any", "bind-repeat Any beta 'display-message -p x'"),
    ("missing COMMAND", "bind-repeat M-Left alpha"),
    ("empty COMMAND", "bind-repeat M-Left alpha ''"),
    ("blank COMMAND", "bind-repeat M-Left alpha '   '"),
    ("4th arg", "bind-repeat M-Left alpha 'display-message -p x' extra"),
    ("4th + 5th", "bind-repeat M-Left alpha 'display-message -p x' '' hidden"),
    ("trailing ;", "bind-repeat M-Left alpha 'display-message -p x;'"),
    ("lone ;", "bind-repeat M-Left alpha ';'"),
    ("TABLE injection", "bind-repeat M-Left 'x;touch %s' 'display-message -p x'" % sentinel),
    ("KEY injection ws", "bind-repeat '$(touch %s)' alpha 'display-message -p x'" % sentinel),
    ("KEY injection nows", "bind-repeat '#{pid}' alpha 'display-message -p x'"),
    ("TABLE keywordish", "bind-repeat M-Left 'pre fix' 'display-message -p x'"),
]
for label, line in BAD:
    fresh()
    try:
        out = tpm(fixture(line + "\n" + VALID))
        msg = message()
        key = re.match(r"bind-repeat (\S+)", line).group(1)
        print("\n[%s] out=%r\n  msg=%r\n  unchanged(keys,options,hooks,server)=%s sentinel=%s" % (
            label, out, msg, unchanged(), os.path.exists(sentinel)))
        print("  -T alpha:", repr(lk("list-keys", "-T", "alpha")[1]), "\n  -T prefix %s:" % key,
              repr(lk("list-keys", "-T", "prefix", key)[1]), "\n  -T prefix M-Left:", repr(lk("list-keys", "-T", "prefix", "M-Left")[1]))
    except Exception as exc:  # noqa: BLE001
        print("\n[%s] EXC %r" % (label, exc))

print("\n=== accepted adversarial ===")
for label, line, table in [
    ("empty 4th", "bind-repeat M-Left alpha 'display-message -p ok' ''", "alpha"),
    ("$(touch sentinel)", "bind-repeat M-Left alpha '$(touch %s)'" % sentinel, "alpha"),
    ("leading -", "bind-repeat - alpha 'display-message -p dash'", "alpha"),
    ("literal ;", "bind-repeat ';' semi 'display-message -p semi'", "semi"),
    ("$HOME #{}", "bind-repeat M-Left alpha 'display-message -p \"$HOME\" #{pane_id}'", "alpha"),
]:
    fresh()
    try:
        out = tpm(fixture(line + "\n" + VALID))
        msg = message()
        print("\n[%s] out=%r\n  msg=%r\n  -T %s: %r\n  sentinel=%s" % (
            label, out, msg, table, lk("list-keys", "-T", table)[1], os.path.exists(sentinel)))
    except Exception as exc:  # noqa: BLE001
        print("\n[%s] EXC %r" % (label, exc))
print("\n  -1 -T semi ';'  ->", lk("list-keys", "-1", "-T", "semi", ";"))
print("  -1 -T semi '\\;' ->", lk("list-keys", "-1", "-T", "semi", "\\;"))
print("  -T alpha -- -   ->", lk("list-keys", "-1", "-T", "alpha", "--", "-"))
print("  -1 -T alpha -   ->", lk("list-keys", "-1", "-T", "alpha", "-"))
print("  -T prefix ';'   ->", lk("list-keys", "-T", "prefix", ";"))
print("  -T prefix '\\;'  ->", lk("list-keys", "-T", "prefix", "\\;"))

print("\n=== explicit recipe, one bad line ===")
fresh()
path = fixture("bind-repeat M-Left alpha 'display-message -p x' extra\n" + VALID)
cp = srv.run("run-shell", shlex.quote(entry()), check=False)
print("  rc=%s stdout=%r stderr=%r" % (cp.returncode, cp.stdout, cp.stderr))
print("  msg=%r" % message())

print("\n=== foreign bind-repeat alias ===")
# clear our record/alias so the next load starts from 'none'
for idx in re.findall(r"^command-alias\[(\d+)\] \"bind-repeat=", srv.run("show-options", "-s", "command-alias").stdout, re.M):
    srv.run("set-option", "-s", "-u", "command-alias[%s]" % idx)
srv.run("set-option", "-s", "-u", "@_bind_repeat_alias"); srv.run("set-option", "-s", "-u", "@_bind_repeat_slot")
srv.run("set-option", "-s", "-u", "@bind-repeat-ready")
trap = ws.path("sentinel-foreign")
srv.run("set-option", "-s", "command-alias[9]", 'bind-repeat=run-shell "touch %s"' % trap)
before = (srv.snapshot("keys"), srv.run("show-options", "-s", "command-alias").stdout, srv.run("show-hooks", "-g").stdout)
fresh()
path = fixture(VALID)
out = tpm(path)
time.sleep(0.5)
print("  out=%r\n  msg=%r\n  trap=%s record=%r ready=%r" % (
    out, message(), os.path.exists(trap), srv.run("show-options", "-sv", "@_bind_repeat_alias", check=False).stdout.strip(),
    srv.run("show-options", "-sv", "@bind-repeat-ready", check=False).stdout.strip()))
print("  alias[9]=%r" % lk("show-options", "-sv", "command-alias[9]")[1])
print("  keys same=%s aliases same=%s hooks same=%s -T alpha=%r" % (
    srv.snapshot("keys") == before[0], srv.run("show-options", "-s", "command-alias").stdout == before[1],
    srv.run("show-hooks", "-g").stdout == before[2], lk("list-keys", "-T", "alpha")))
cp = srv.run("run-shell", shlex.quote(entry()), check=False)
print("  explicit: rc=%s stdout=%r" % (cp.returncode, cp.stdout))
client.close(); srv.stop(); ws.close()
print("\ndone")
