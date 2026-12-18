#!/usr/bin/env python3
"""Probe for P1.M1.T1.S3 (PTY client, raw recorder, bounded-wait observers).

Run from OUTSIDE the repo (no __pycache__, no stray pane.bin):
    cd /tmp && python3 -B <repo>/plan/001_fdc5bc2c748f/P1M1T1S3/research/pty_probe.py
Safety: private Workspace + private socket via the landed S1 harness, pinned default-shell,
teardown = kill-session -t <session id> + bounded wait + unlink. Never kill-server.
"""
import errno
import fcntl
import os
import pty
import select
import signal
import struct
import subprocess
import sys
import termios
import time

REPO = "/home/dustin/.config/tmux/plugins/tmux-bind-repeat"
sys.path.insert(0, os.path.join(REPO, "tests"))
import brharness as bh  # noqa: E402


def wait_until(pred, timeout=5.0, interval=0.01):
    deadline = time.monotonic() + timeout
    while True:
        v = pred()
        if v:
            return v
        if time.monotonic() >= deadline:
            return None
        time.sleep(interval)


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class Client:
    def __init__(self, srv, conf, session, term="xterm-256color", rows=24, cols=80, extra_env=None, argv=None):
        self.srv, self.buf, self.status, self.eof, self.errno = srv, bytearray(), None, False, None
        env = dict(srv._env)
        env["TERM"] = term
        if extra_env:
            env.update(extra_env)
        if argv is None:
            argv = [srv.tmux, "-N", "-S", srv.socket, "-f", conf, "-u", "attach-session", "-t", session]
        self.argv = argv
        pid, master = pty.fork()
        if pid == 0:  # child
            try:
                fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
                fd = os.open("/tmp/br-s3-child-master.txt", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
                try:
                    os.fstat(master)
                    os.write(fd, b"master-open-in-child")
                except OSError as e:
                    os.write(fd, b"master-closed-in-child errno=%d" % e.errno)
                os.close(fd)
                os.execve(srv.tmux, argv, env)
            except BaseException:
                os._exit(127)
        self.pid, self.master = pid, master
        try:
            self.tty = os.ptsname(master)
        except OSError as e:
            self.tty = "ptsname-error:%s" % e

    def drain(self):
        while True:
            r, _, _ = select.select([self.master], [], [], 0)
            if not r:
                return
            try:
                chunk = os.read(self.master, 65536)
            except OSError as e:
                self.eof, self.errno = True, e.errno
                return
            if not chunk:
                self.eof = True
                return
            self.buf += chunk

    def read_until(self, pat, timeout=5.0):
        deadline = time.monotonic() + timeout
        self.drain()
        while self.buf.find(pat) < 0 and not self.eof and time.monotonic() < deadline:
            select.select([self.master], [], [], 0.05)
            self.drain()
        return self.buf.find(pat) >= 0

    def reap(self, timeout=2.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                p, st = os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:
                return "already-reaped"
            if p == self.pid:
                self.status = st
                return st
            time.sleep(0.01)
        return None

    def kill(self):
        try:
            os.kill(self.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def out(label, value):
    print("%-58s %s" % (label, value), flush=True)


def main():
    ws = bh.Workspace()
    conf = ws.path("tmux.conf")
    pane = ws.path("pane.bin")
    clients = []
    srv = None
    spid = None
    try:
        with open(conf, "w") as f:
            f.write("set -g default-shell /bin/sh\n")
            f.write("set -g repeat-time 400\n")
            f.write("set -g initial-repeat-time 400\n")
            f.write("bind-key -T root x set-option -ag @trace X\n")
            f.write("bind-key -T root q set-option -ag @trace Q\n")
        os.unlink("/tmp/br-s3-child-master.txt") if os.path.exists("/tmp/br-s3-child-master.txt") else None
        cp = subprocess.run([bh.TMUX_BIN, "-S", ws.socket_path, "-f", conf, "new-session", "-d", "-x", "80", "-y", "24",
                             "stty raw -echo; cat >> " + pane], cwd=ws.root, env=ws.env, capture_output=True, text=True)
        out("start rc", cp.returncode)
        srv = bh.Server(ws.socket_path, env=ws.env, root=ws.root)
        ident = srv.run("display-message", "-p", "#{pid}|#{session_id}|#{pane_pid}|#{pane_current_command}").stdout.strip()
        pass
        spid, sess, pane_pid, leader = [x for x in ident.split("|") if x != ""]
        spid = int(spid)
        out("identity", ident)
        out("recorder file exists right after start", os.path.exists(pane))

        # 1. list-clients with no clients
        cp = srv.run("list-clients", "-F", "#{client_name} #{client_key_table}", check=False)
        out("[1] list-clients none: rc/stdout/stderr", (cp.returncode, repr(cp.stdout), repr(cp.stderr)))
        # 2. @trace unset
        cp = srv.run("show-options", "-gv", "@trace", check=False)
        out("[2] show-options -gv @trace unset: rc/out/err", (cp.returncode, repr(cp.stdout), repr(cp.stderr)))
        cp = srv.run("show-options", "-gv", "@trace", check=False) if False else None

        # 3. attach with -N
        t0 = time.monotonic()
        c = Client(srv, conf, sess)
        clients.append(c)
        out("child master fd after pty.fork", open("/tmp/br-s3-child-master.txt").read() if os.path.exists("/tmp/br-s3-child-master.txt") else "NO FILE (child never reached the check)")
        listed = wait_until(lambda: c.tty in dict(l.split() for l in srv.run("list-clients", "-F", "#{client_name} #{client_key_table}").stdout.splitlines() if l) if True else None, 5.0)
        out("[3] attach(-N) listed within", "%.3fs" % (time.monotonic() - t0))
        out("[3] os.ptsname(master) == client_name", c.tty)
        cp = srv.run("list-clients", "-F", "#{client_name} #{client_key_table} #{client_width}x#{client_height} #{client_termname} #{client_utf8}")
        out("[3] list-clients detail", cp.stdout.strip())
        # termios on master
        attrs = termios.tcgetattr(c.master)
        out("[3] tcgetattr(master) lflag ICANON/ECHO", (bool(attrs[3] & termios.ICANON), bool(attrs[3] & termios.ECHO)))
        # initial output size
        time.sleep(0.3)
        c.drain()
        out("[3] bytes drawn on attach", len(c.buf))
        out("[3] client pid comm", open("/proc/%d/comm" % c.pid).read().strip())
        out("[3] client /proc cmdline", open("/proc/%d/cmdline" % c.pid, "rb").read().replace(b"\0", b" ").decode())
        out("[3] server /proc cmdline", open("/proc/%d/cmdline" % spid, "rb").read().replace(b"\0", b" ").decode())
        out("[3] server comm", open("/proc/%d/comm" % spid).read().strip())

        # 7. bound root key -> @trace within bounded wait
        t0 = time.monotonic()
        os.write(c.master, b"x")
        ok = wait_until(lambda: srv.run("show-options", "-gv", "@trace", check=False).stdout.strip() == "X", 5.0)
        out("[7] bound 'x' -> @trace == X within", "%.3fs ok=%s" % (time.monotonic() - t0, ok))
        out("[7] table after root-bound key", dict(l.split() for l in srv.run("list-clients", "-F", "#{client_name} #{client_key_table}").stdout.splitlines() if l).get(c.tty))
        # 8. unbound key -> pane.bin immediately
        t0 = time.monotonic()
        os.write(c.master, b"y")
        ok = wait_until(lambda: open(pane, "rb").read() == b"y", 5.0)
        out("[8] unbound 'y' -> pane.bin == b'y' within", "%.3fs ok=%s" % (time.monotonic() - t0, ok))
        # multi-byte + control byte
        os.write(c.master, b"\x1b[Z\x7f")
        ok = wait_until(lambda: open(pane, "rb").read() == b"y\x1b[Z\x7f", 2.0)
        out("[8] 'S-Tab'(\\x1b[Z) + Bspace delivered raw", ok)
        # 9. display-message -> read_until
        srv.run("display-message", "-t", sess, "PROBE-PATTERN-42")
        t0 = time.monotonic()
        ok = c.read_until(b"PROBE-PATTERN-42", 5.0)
        out("[9] display-message text contiguous in pty output", "%s within %.3fs" % (ok, time.monotonic() - t0))

        # 6. switch-client -T and tables
        cp = srv.run("switch-client", "-t", c.tty, "-T", "alpha", check=False)
        out("[6] switch-client -T alpha rc", (cp.returncode, cp.stderr.strip()))
        out("[6] tables", dict(l.split() for l in srv.run("list-clients", "-F", "#{client_name} #{client_key_table}").stdout.splitlines() if l).get(c.tty))
        os.write(c.master, b"w")  # unbound, not in alpha -> back to root
        t0 = time.monotonic()
        ok = wait_until(lambda: dict(l.split() for l in srv.run("list-clients", "-F", "#{client_name} #{client_key_table}").stdout.splitlines() if l).get(c.tty) == "root", 5.0)
        out("[6] unbound key in alpha -> root within", "%.3fs ok=%s" % (time.monotonic() - t0, ok))
        out("[6] @trace unchanged by 'w'", srv.run("show-options", "-gv", "@trace").stdout.strip())

        # prefix table observation: C-b then Escape? use prefix + unbound
        os.write(c.master, b"\x02")
        t0 = time.monotonic()
        ok = wait_until(lambda: dict(l.split() for l in srv.run("list-clients", "-F", "#{client_name} #{client_key_table}").stdout.splitlines() if l).get(c.tty) == "prefix", 5.0)
        out("[6] C-b -> prefix table within", "%.3fs ok=%s" % (time.monotonic() - t0, ok))

        # 5. detach-client
        cp = srv.run("detach-client", "-t", c.tty, check=False)
        t0 = time.monotonic()
        st = c.reap()
        out("[5] detach-client rc", (cp.returncode, cp.stderr.strip()))
        out("[5] client reaped in / status", "%.3fs %s" % (time.monotonic() - t0, st))
        c.drain()
        out("[5] eof/errno after detach", (c.eof, c.errno))
        out("[5] session_attached after detach", srv.run("display-message", "-p", "#{session_attached}").stdout.strip())
        os.close(c.master)

        # 19. re-attach, then close master without detach -> SIGHUP
        c2 = Client(srv, conf, sess)
        clients.append(c2)
        wait_until(lambda: c2.tty in srv.run("list-clients", "-F", "#{client_name}").stdout, 5.0)
        out("[19] re-attach listed", c2.tty)
        os.close(c2.master)
        t0 = time.monotonic()
        st = c2.reap()
        out("[19] close(master) -> client gone in / status", "%.3fs %s (signal=%s)" % (time.monotonic() - t0, st, st is not None and st < 0))
        out("[19] tables after HUP", srv.run("list-clients", "-F", "#{client_name} #{client_key_table}").stdout.strip() or "{}")
        out("[19] server still alive", pid_alive(spid))

        # 10. attach with TMUX in env -> nested refusal text
        c3 = Client(srv, conf, sess, extra_env={"TMUX": "/tmp/tmux-1000/default,1,0"})
        clients.append(c3)
        st = c3.reap()
        time.sleep(0.2)
        c3.drain()
        out("[10] TMUX set: status / output", (st, bytes(c3.buf)[:160]))
        os.close(c3.master)

        # 11. attach -N against a dead server: do it at the end (after kill-session)
        # 12. kill the session while a client is attached -> what the client sees
        c4 = Client(srv, conf, sess)
        clients.append(c4)
        wait_until(lambda: c4.tty in srv.run("list-clients", "-F", "#{client_name}").stdout, 5.0)
        out("[12] second client attached", c4.tty)
        srv.run("kill-session", "-t", sess)
        t0 = time.monotonic()
        st = c4.reap()
        time.sleep(0.1)
        c4.drain()
        out("[12] kill-session: client status", "%s in %.3fs eof=%s errno=%s" % (st, time.monotonic() - t0, c4.eof, c4.errno))
        out("[12] client output tail", bytes(c4.buf)[-120:])
        os.close(c4.master)
        out("[12] server alive after kill-session", pid_alive(spid))
        out("[12] socket left behind", os.path.exists(ws.socket_path))

        # 11. attach -N against the dead server
        c5 = Client(srv, conf, sess)
        clients.append(c5)
        st = c5.reap()
        time.sleep(0.2)
        c5.drain()
        out("[11] attach -N, no server: status / output", (st, bytes(c5.buf)[:160]))
        os.close(c5.master)
        out("[11] still no server", not pid_alive(spid))
        # 11b. attach WITHOUT -N against the dead server -> would start a server? (we pass -f pinned; check)
        c6 = Client(srv, conf, sess, argv=[srv.tmux, "-S", srv.socket, "-f", conf, "-u", "attach-session", "-t", sess])
        clients.append(c6)
        time.sleep(0.5)
        cp = srv.run("display-message", "-p", "#{pid}", check=False)
        out("[11b] attach WITHOUT -N on dead socket: rc/pid", (cp.returncode, cp.stdout.strip()))
        if cp.returncode == 0:
            newpid = int(cp.stdout.strip())
            srv.run("kill-session", "-t", sess)
            wait_until(lambda: not pid_alive(newpid), 5.0)
        c6.reap()
        try:
            os.close(c6.master)
        except OSError:
            pass

        # 13. TERM=screen variant sizes
        # 14. pty buffer: bytes writable before blocking when master unread
        r, w = os.pipe()
        bufpid, m = pty.fork()
        if bufpid == 0:
            try:
                os.close(m)
                os.close(r)
                chunk = b"A" * 1024
                n = 0
                while True:
                    os.write(1, chunk)
                    n += 1
                    os.write(w, ("%d\n" % n).encode())
            except BaseException:
                os._exit(127)
        os.close(w)
        time.sleep(1.0)
        progress = os.read(r, 4096).split(b"\n")
        out("[14] KB written to pty before blocking (master unread, 1s)", progress[-2] if len(progress) > 1 else progress)
        os.kill(bufpid, signal.SIGTERM)
        os.waitpid(bufpid, 0)
        os.close(r)
        os.close(m)

        # 18. recorder leader detail
        out("[18] recorder pane leader / pane_pid comm", (leader, open("/proc/%s/comm" % pane_pid).read().strip() if os.path.exists("/proc/%s" % pane_pid) else "gone"))
        out("[18] pane.bin final", open(pane, "rb").read())
    finally:
        for c in clients:
            try:
                os.close(c.master)
            except OSError:
                pass
            if c.reap(0.5) is None:
                c.kill()
                c.reap(1.0)
        if srv is not None:
            try:
                srv.run("kill-session", "-t", "$0", check=False)
            except bh.HarnessError:
                pass
            wait_until(lambda: not pid_alive(spid), 5.0)
        if os.path.exists(ws.socket_path):
            os.unlink(ws.socket_path)
        ws.close()
        print("cleanup done; socket exists:", os.path.exists(ws.socket_path))


if __name__ == "__main__":
    main()
