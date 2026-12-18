#!/usr/bin/env python3
"""P1.M4.T2.S1 research probe: cold start facts on the REAL product (run from the repository root with python3 -B).

R1  register-only load (tpm recipe, no declarations): which snapshot sections change, and by what
R2  show-options -s / show-hooks -g before vs after a register-only load
R3  README literal  set -g @bind-repeat-file "$HOME/.config/tmux/repeat-keys.conf"  passed through the CLI
R4  TPM-like load from a NONDEFAULT checkout path with spaces, declarations under an (otherwise empty) HOME:
    loads? HOME tree identical?
R5  list-keys text for the two PRD §2 declarations (unquoted / quoted) and the prefix dispatchers
R6  explicit recipe on a second server from the SAME checkout: list-keys byte-identical to R4's
"""
import hashlib
import os
import shlex
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "tests"))
import brharness  # noqa: E402

DECLARATIONS = (
    "bind-repeat M-Up layout-repeat previous-layout",
    "bind-repeat M-n move-repeat 'swap-window -t +1; select-window -t +1'",
)
README_FILE_LINE = '"$HOME/.config/tmux/repeat-keys.conf"'   # the README's option VALUE, quotes included


def tree(root):
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            path = os.path.join(dirpath, name)
            st = os.lstat(path)
            kind = "d" if os.path.isdir(path) else "f"
            digest = ""
            if kind == "f":
                with open(path, "rb") as handle:
                    digest = hashlib.sha256(handle.read()).hexdigest()[:12]
            out.append((os.path.relpath(path, root), kind, oct(st.st_mode & 0o7777), st.st_size, st.st_mtime_ns, digest))
    return out


def sections(blob):
    out, current = {}, None
    for line in blob.splitlines(keepends=True):
        if line.startswith(b"# "):
            current = line[2:].strip().decode()
            out[current] = []
        else:
            out[current].append(line)
    return out


def diff(before, after):
    b, a = sections(before), sections(after)
    for name in b:
        bd = [l for l in b[name] if l not in a[name]]
        ad = [l for l in a[name] if l not in b[name]]
        print("  section %-28s before=%d after=%d  removed=%d added=%d  order-identical=%s"
              % (name, len(b[name]), len(a[name]), len(bd), len(ad), b[name] == a[name]))
        for line in bd:
            print("    -", line.decode().rstrip()[:150])
        for line in ad:
            print("    +", line.decode().rstrip()[:150])


def tpm_by_hand(srv, ws, entry):
    runner = ws.path(brharness.TPM_FIXTURE)
    with open(runner, "w", encoding="utf-8") as mimic:
        mimic.write(brharness.TPM_MIMIC)
    os.chmod(runner, 0o755)
    return srv.run("run-shell", " ".join(shlex.quote(p) for p in (runner, entry)))


def main():
    ws = brharness.Workspace()
    try:
        # ---- server 1: register only ---------------------------------------------------------------
        srv1 = brharness.Server(ws.socket_path, env=ws.env, root=ws.root)
        srv1.start([], "sleep 60")
        try:
            srv1.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)   # so the tpm recipe's set is a no-op
            checkout = ws.checkout()                                        # default spaced dir
            before = srv1.snapshot()
            so_before = srv1.run("show-options", "-s").stdout
            hooks_before = srv1.run("show-hooks", "-g").stdout
            env_before = srv1.run("show-environment", "-g").stdout
            print("R1 register-only (tpm mimic, no declarations)")
            out = srv1.load_entrypoint("tpm", checkout)
            print("  stdout=%r stderr=%r" % (out["stdout"], out["stderr"]))
            diff(before, srv1.snapshot())
            print("R2 server options / hooks / global env after register-only")
            so_after = srv1.run("show-options", "-s").stdout
            for line in so_before.splitlines():
                if line not in so_after.splitlines():
                    print("    - server option lost:", line)
            for line in so_after.splitlines():
                if line not in so_before.splitlines():
                    print("    + server option added:", line[:160])
            print("  hooks identical:", hooks_before == srv1.run("show-hooks", "-g").stdout)
            print("  global env identical:", env_before == srv1.run("show-environment", "-g").stdout)
            print("  HOME in global env:", [l for l in env_before.splitlines() if l.startswith("HOME=")])
            bind_aliases = [l for l in srv1.run("show-options", "-s", "command-alias").stdout.splitlines()
                            if "bind-repeat=" in l]
            print("  bind-repeat alias entries: %d -> %s" % (len(bind_aliases), [l[:90] for l in bind_aliases]))
            print("  list-keys -T prefix M-Up rc:", srv1.run("list-keys", "-T", "prefix", "M-Up", check=False).returncode)
        finally:
            srv1.stop()

        # ---- server 2: TPM-like load, nondefault spaced path, declarations under HOME -----------------
        srv2 = brharness.Server(ws.path("second.sock"), env=ws.env, root=ws.root)
        srv2.start([], "sleep 60")
        try:
            deep = ws.checkout(os.path.join("vendor plugins", "release 1.0", "tmux-bind-repeat"))
            entry = os.path.join(deep, brharness.ENTRY_POINT)
            conf_dir = os.path.join(ws.home, ".config", "tmux")
            os.makedirs(conf_dir)
            with open(os.path.join(conf_dir, "repeat-keys.conf"), "w", encoding="utf-8") as handle:
                handle.write("\n".join(DECLARATIONS) + "\n")
            with open(os.path.join(ws.home, ".tmux.conf"), "w", encoding="utf-8") as handle:   # a sentinel
                handle.write("set -g status-position top\n")
            home_before = tree(ws.home)
            print("R3/R4 TPM-like load: entry=%r" % entry)
            print("  HOME tree before: %s" % (home_before,))
            srv2.run("set-option", "-g", "@plugin", brharness.PLUGIN_NAME)
            srv2.run("set-option", "-g", "@bind-repeat-file", README_FILE_LINE)       # README literal through the CLI
            print("  @bind-repeat-file via CLI as stored: %r" % srv2.run("show-options", "-gv", "@bind-repeat-file").stdout.strip())
            readme = ws.path("readme.conf")                                  # the README lines as a CONFIG FILE (real parser)
            with open(readme, "w", encoding="utf-8") as handle:
                handle.write("set -g @plugin '%s'\nset -g @bind-repeat-file %s\n" % (brharness.PLUGIN_NAME, README_FILE_LINE))
            srv2.run("source-file", readme)
            print("  @bind-repeat-file via source-file as stored: %r" % srv2.run("show-options", "-gv", "@bind-repeat-file").stdout.strip())
            cp = tpm_by_hand(srv2, ws, entry)
            print("  run-shell rc=%d stdout=%r stderr=%r" % (cp.returncode, cp.stdout, cp.stderr))
            print("  ready=%r record=%r slot=%r" % (
                srv2.run("show-options", "-sv", "@bind-repeat-ready", check=False).stdout.strip(),
                srv2.run("show-options", "-sv", "@_bind_repeat_alias", check=False).stdout.strip()[:100],
                srv2.run("show-options", "-sv", "@_bind_repeat_slot", check=False).stdout.strip()))
            home_after = tree(ws.home)
            print("  HOME tree identical:", home_before == home_after, "" if home_before == home_after else (home_before, home_after))
            print("  XDG trees: %s %s" % (tree(ws.xdg_config_home), tree(ws.xdg_data_home)))
            print("  @bind-repeat-file still: %r" % srv2.run("show-options", "-gv", "@bind-repeat-file").stdout.strip())
            print("  show-options -g lines mentioning bind-repeat:", [l for l in srv2.run("show-options", "-g").stdout.splitlines() if "bind-repeat" in l])
            print("R5 list-keys text")
            for argv in (("list-keys", "-T", "layout-repeat"), ("list-keys", "-T", "layout-repeat", "M-Up"),
                         ("list-keys", "-T", "move-repeat"), ("list-keys", "-T", "move-repeat", "M-n"),
                         ("list-keys", "-T", "prefix", "M-Up"), ("list-keys", "-T", "prefix", "M-n")):
                cp = srv2.run(*argv, check=False)
                print("  %s -> rc=%d %r" % (" ".join(argv), cp.returncode, cp.stdout))
            print("  server options:")
            for line in srv2.run("show-options", "-s").stdout.splitlines():
                if "bind" in line:
                    print("    ", line[:170])
            keys2 = srv2.snapshot("keys")
        finally:
            srv2.stop()

        # ---- server 3: explicit recipe from the SAME checkout, same declarations ----------------------
        srv3 = brharness.Server(ws.path("third.sock"), env=ws.env, root=ws.root)
        srv3.start([], "sleep 60")
        try:
            print("R6 explicit recipe")
            out = srv3.load_entrypoint("explicit", deep, declarations=os.path.join(conf_dir, "repeat-keys.conf"))
            print("  stdout=%r stderr=%r" % (out["stdout"], out["stderr"]))
            keys3 = srv3.snapshot("keys")
            print("  list-keys byte-identical to the TPM-like server:", keys2 == keys3)
            if keys2 != keys3:
                for a, b in zip(keys2.splitlines(), keys3.splitlines()):
                    if a != b:
                        print("    ", a, "|", b)
            print("  ready=%r" % srv3.run("show-options", "-sv", "@bind-repeat-ready", check=False).stdout.strip())
            print("  alias (explicit) %r" % srv3.run("show-options", "-sv", "command-alias[1]", check=False).stdout.strip()[:120])
            print("  alias (tpm-like) %r" % srv2.run("show-options", "-sv", "command-alias[1]", check=False).stdout.strip()[:120] if False else "")
        finally:
            srv3.stop()
    finally:
        ws.close()


if __name__ == "__main__":
    main()
