#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
# SPDX-FileCopyrightText: 2026 Anime4000
"""PPPoE sessions of pppd against a small server on a TAP device.

usage: session.py upstream|plugin|builtin <ppp build tree>

The server is a stand-in, not a BRAS. The case "unifi" does what docs/tm-unifi.md has measured:
PPP-Max-Payload 1500, our MRU of 1500 accepted, 1492 asked for by the server itself.
"""
import errno, fcntl, os, select, signal, socket, struct, subprocess, sys, tempfile, time

DEV, SID = "tmtu0", 0x1234
MAC = b"\x02\x00\x00\x00\x00\x01"
LCP, IPCP = 0xC021, 0x8021
REQ, ACK, NAK, REJ = 1, 2, 3, 4


def ifreq(sock, op, fmt, value):
    fcntl.ioctl(sock, op, struct.pack("16s" + fmt, DEV.encode(), value).ljust(40, b"\0"))


def tap():
    fd = os.open("/dev/net/tun", os.O_RDWR | os.O_NONBLOCK)
    fcntl.ioctl(fd, 0x400454CA, struct.pack("16sH22x", DEV.encode(), 0x0002 | 0x1000))  # TAP, no header
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        ifreq(s, 0x8922, "i", 1508)  # SIOCSIFMTU: 1500 and the 8 bytes of PPPoE
        ifreq(s, 0x8914, "H", 0x41)  # SIOCSIFFLAGS: up, running
    return fd


def options(data):
    out = []
    while len(data) >= 2 and 2 <= data[1] <= len(data):
        out.append((data[0], data[2:data[1]]))
        data = data[data[1]:]
    return out


def pack(opts):
    return b"".join(bytes((t, len(v) + 2)) + v for t, v in opts)


class Server:
    """tag: PPP-Max-Payload of PADO and PADS, or None. mru: what the server asks for itself.
    ours: what it does with our MRU option: ack, nak (to 1492) or reject."""

    def __init__(self, fd, tag, mru, ours="ack"):
        self.fd, self.tag, self.mru, self.ours = fd, tag, mru, ours
        self.peer, self.asked, self.sent_ipcp, self.largest = None, [], False, 0

    def eth(self, kind, code, sid, payload):
        os.write(self.fd, self.peer + MAC + struct.pack("!HBBHH", kind, 0x11, code, sid, len(payload)) + payload)

    def ppp(self, proto, code, ident, data):
        self.eth(0x8864, 0, SID, struct.pack("!HBBH", proto, code, ident, len(data) + 4) + data)

    def frame(self, f):
        if len(f) < 20 or f[12:14] not in (b"\x88\x63", b"\x88\x64"):
            return
        self.peer = f[6:12]
        code, length = f[15], struct.unpack("!H", f[18:20])[0]
        body = f[20:20 + length]
        if f[13] == 0x63:
            self.discovery(code, body)
        elif len(body) >= 6:
            proto, c, ident, n = struct.unpack("!HBBH", body[:6])
            if proto == 0x0021:
                self.largest = max(self.largest, length - 2)
            elif proto == LCP:
                self.lcp(c, ident, body[6:2 + n])
            elif proto == IPCP:
                self.ipcp(c, ident, body[6:2 + n])

    def discovery(self, code, body):
        tags = [(0x0101, b""), (0x0102, b"test")]
        while len(body) >= 4:
            t, n = struct.unpack("!HH", body[:4])
            if t == 0x0103:
                tags.append((t, body[4:4 + n]))
            body = body[4 + n:]
        if self.tag:
            tags.append((0x0120, struct.pack("!H", self.tag)))
        answer = b"".join(struct.pack("!HH", t, len(v)) + v for t, v in tags)
        if code == 0x09:
            self.eth(0x8863, 0x07, 0, answer)
        elif code == 0x19:
            self.eth(0x8863, 0x65, SID, answer)

    def lcp(self, code, ident, data):
        if code == REQ:
            opts = options(data)
            mru = [struct.unpack("!H", v)[0] for t, v in opts if t == 1]
            self.asked.append(mru[0] if mru else None)
            if len(self.asked) == 1:  # not after PADS: pppd has no session socket yet, the frame would be lost
                self.ppp(LCP, REQ, 1, pack([(1, struct.pack("!H", self.mru)), (5, b"\x11\x22\x33\x44")]))
            if mru and self.ours == "reject":
                self.ppp(LCP, REJ, ident, pack([o for o in opts if o[0] == 1]))
            elif mru and mru[0] > 1492 and self.ours == "nak":
                self.ppp(LCP, NAK, ident, pack([(1, struct.pack("!H", 1492))]))
            else:
                self.ppp(LCP, ACK, ident, data)
        elif code == 5:
            self.ppp(LCP, 6, ident, b"")
        elif code == 9 and len(data) < 1000:  # no answer to a large echo
            self.ppp(LCP, 10, ident, b"\x11\x22\x33\x44" + data[4:])

    def ipcp(self, code, ident, data):
        if code != REQ:
            return
        want = [(3, bytes((10, 0, 0, 2)))]
        if not self.sent_ipcp:
            self.sent_ipcp = True
            self.ppp(IPCP, REQ, 1, pack([(3, bytes((10, 0, 0, 1)))]))
        self.ppp(IPCP, ACK if options(data) == want else NAK, ident, data if options(data) == want else pack(want))


def session(kind, tree, extra, **server):
    """One session. Gives MTU of ppp0, MRU of ip-up, the MRU values asked for, the largest IP packet up."""
    fd = tap()
    srv = Server(fd, **server)
    with tempfile.TemporaryDirectory() as d:
        script, result = d + "/ip-up", d + "/result"
        with open(script, "w") as f:
            f.write(f'#!/bin/sh\necho "$(cat /sys/class/net/$1/mtu) ${{MRU:-none}}" >{result}.new\nmv {result}.new {result}\n')
        os.chmod(script, 0o755)
        cmd = [tree + "/pppd/" + (".libs/pppd" if os.path.exists(tree + "/pppd/.libs/pppd") else "pppd")]
        if kind != "builtin":
            cmd += ["plugin", tree + "/pppd/plugins/pppoe/.libs/pppoe.so"]
        cmd += ["nic-" + DEV, "nodetach", "noauth", "user", "test", "password", "test", "mtu", "1500", "mru", "1500",
                "noipdefault", "nodefaultroute", "noaccomp", "nopcomp", "novj", "noccp", "noipv6",
                "ip-up-script", script] + extra
        log = open(d + "/log", "w+")
        p = subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
        up, until = None, time.time() + 20
        try:
            while time.time() < until and p.poll() is None:
                if select.select([fd], [], [], 0.05)[0]:
                    srv.frame(os.read(fd, 4096))
                if up is None and os.path.exists(result):
                    up = open(result).read().split()
                    until = time.time() + 0.5
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                        s.setsockopt(socket.IPPROTO_IP, 10, 2)  # IP_MTU_DISCOVER: DF, no pieces
                        for size in (1492, 1500):
                            try:
                                s.sendto(bytes(size - 28), ("10.0.0.1", 9))
                            except OSError as e:
                                if e.errno != errno.EMSGSIZE:
                                    raise
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGTERM)
                end = time.time() + 5
                while p.poll() is None and time.time() < end:
                    if select.select([fd], [], [], 0.05)[0]:
                        srv.frame(os.read(fd, 4096))
                if p.poll() is None:
                    p.kill()
                p.wait()
            os.close(fd)
        if up is None:
            log.seek(0)
            print(log.read())
            return None
    return int(up[0]), up[1], srv.asked, srv.largest


UNIFI = dict(tag=1500, mru=1492)
BOTH = ["send-mru", "ignore-peer-mru"]
# name, options, server, expected: MTU, MRU for ip-up, MRU options sent, largest IP packet up
CASES = [
    ("unifi, no option", [], UNIFI, (1492, "1500", [None], 1492)),
    ("unifi, send-mru", ["send-mru"], UNIFI, (1492, "1500", [1500], 1492)),
    ("unifi, send-mru ignore-peer-mru", BOTH, UNIFI, (1500, "1500", [1500], 1500)),
    ("no tag, send-mru", ["send-mru"], dict(tag=None, mru=1492), (1492, "1492", [1492], 1492)),
    ("no tag, send-mru ignore-peer-mru", BOTH, dict(tag=None, mru=1492), (1500, "1500", [1500], 1500)),
    ("RFC 4638 server, no option", [], dict(tag=1500, mru=1500), (1500, "1500", [None], 1500)),
    ("RFC 4638 server, send-mru", ["send-mru"], dict(tag=1500, mru=1500), (1500, "1500", [1500], 1500)),
    ("MRU answered with nak 1492, send-mru", ["send-mru"], dict(tag=1500, mru=1492, ours="nak"),
     (1492, "1492", [1500, 1492], 1492)),
    ("MRU rejected, send-mru", ["send-mru"], dict(tag=1500, mru=1492, ours="reject"),
     (1492, "1500", [1500, None], 1492)),
]


def main():
    kind, tree = sys.argv[1], os.path.abspath(sys.argv[2])
    bad = 0
    for name, extra, server, want in CASES:
        if kind == "upstream":
            if extra:
                continue  # upstream has no such options
            want = (want[0], "none") + want[2:]  # and gives no MRU to ip-up
        got = session(kind, tree, extra, **server)
        bad += got != want
        print(f"{'ok  ' if got == want else 'FAIL'} {kind}: {name}: MTU, MRU, asked, largest = {got}"
              + ("" if got == want else f", expected {want}"), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
