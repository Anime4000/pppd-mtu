# pppd-mtu

Patches for the Linux PPP daemon, [ppp](https://github.com/ppp-project/ppp) 2.5.5: PPPoE with an MTU of 1500 on servers that do not
negotiate it cleanly, as the vBRAS of Huawei. Also ready for a PPPoE half-bridge.

They come from [Nijika Luna](https://github.com/Anime4000/nijika-luna), a firmware for GPON sticks, and are here for use in any Linux.

## The problem

PPPoE needs 8 bytes of each Ethernet frame, so its MTU is 1492. RFC 4638 allows 1500: both sides send the PPP-Max-Payload tag, and then an
MRU of 1500 in LCP. Some servers do only a part of it. The MikroTik forum has a long thread on this,
[PPPoE Compatibility Issues with vBRAS/NFV](https://forum.mikrotik.com/t/pppoe-compatibility-issues-with-vbras-nfv/182546):

- It blames Huawei's vBRAS (control plane VNE9000, user plane ME60 or NE40). LCP goes through a VXLAN tunnel to the control plane, and
  large LCP frames do not fit into it. This is the analysis of its author, without a packet capture.
- RouterOS tests an MTU above 1488 with an LCP echo of full size. No answer comes back, so it goes down to 1480 a few seconds later.
- What helps on RouterOS, from 7.20beta2: `keepalive-timeout=disabled` on the PPPoE client.

It is the PPPoE server that matters, not the OLT. The same server can be behind an OLT of any vendor.

**Test case: TM Unifi, Malaysia.** Anime4000 reports the same effect there on RouterOS, and that `keepalive-timeout=disabled` solves it. Measured with
these patches: the server gives PPP-Max-Payload 1500, accepts our MRU of 1500, asks for 1492 itself, and answers no LCP echo of
1000 bytes or more. IPv4 packets of 1500 bytes pass up, and larger ones than 1492 come down in pieces. Details: [docs/tm-unifi.md](docs/tm-unifi.md).

### What pppd does

pppd has no such echo test, so it does not go to 1480. It has two other limits, which these patches lift:

| Upstream pppd | With the patches |
|---|---|
| never sends an MRU of 1500, because that is the default of PPP. Some servers need it by name | `send-mru` |
| takes 1492 when the server sends no PPP-Max-Payload or asks for an MRU of 1492 | `ignore-peer-mru` |

These patches are for a Linux with pppd. They change nothing on a MikroTik.

## Patches

In the order of [patches/series](patches/series):

| Patch | Content | Needed for |
|---|---|---|
| [0001-static-pppoe](patches/0001-static-pppoe.patch) | PPPoE inside pppd, for a static program without `dlopen`. Only with `-DNIJIKA_PPPOE` | small firmware |
| [0002-mru-for-ip-up](patches/0002-mru-for-ip-up.patch) | `MRU` in the environment of `ip-up` | half-bridge |
| [0003-mru-1500](patches/0003-mru-1500.patch) | the options `send-mru` and `ignore-peer-mru`, and both MRU values in the log | MTU 1500 |
| [0004-pppoe-discovery-link](patches/0004-pppoe-discovery-link.patch) | `pppoe-discovery` links again after 0003 | a build with plug-ins |

Without the two options the MTU and the negotiation are as in upstream.

## Build

```sh
tar xf ppp-2.5.5.tar.gz
./apply.sh ppp-2.5.5
cd ppp-2.5.5
./configure --prefix=/usr --sysconfdir=/etc
make
```

`pppoe.so` and `pppd` must come from the same build: the plug-in uses a variable of the patched `pppd`.

## Use

The Ethernet device needs an MTU of 1508, for the 8 bytes of PPPoE. With a VLAN, the device below it needs it too.

```sh
ip link set eth0 mtu 1508
ip link set eth0.500 mtu 1508
```

`/etc/ppp/peers/isp`:

```
plugin pppoe.so
nic-eth0.500
user "name@isp"
mtu 1500
mru 1500
send-mru
ignore-peer-mru
noauth
noaccomp
nopcomp
```

| Start with | When |
|---|---|
| `mtu 1500`, `mru 1500` | always. A server that follows RFC 4638 needs no more |
| and `send-mru` | the session has 1492, and the server may want the MRU by name |
| and `ignore-peer-mru` | the server still says 1492, but you know that 1500 bytes pass |

The log shows what the server gave:

```
PADS: Max-Payload: 1500
LCP: MRU 1500, peer MRU 1492
```

### Before you use `ignore-peer-mru`

- It goes against RFC 4638 and RFC 1661 on purpose: pppd sends more than the server said it takes. If the way does not carry it, large packets
  are lost without a message. Test it, and remove the option if pages hang.
- It changes only what **you send**. What the server sends stays at its own size, on Unifi 1492.
- Keep IPv6 at 1492 when the server sends no more than that, for example with `sysctl net.ipv6.conf.ppp0.mtu=1492` in `ip-up` and a TCP MSS of 1432 for the
  devices behind the router. The `sysctl` line is not tested here.

## Half-bridge

In a half-bridge the ONT or modem holds the PPPoE session, and the router behind it gets the public address by DHCP. The router then needs to
know the sizes of a session that it does not see. Two patches are for that:

- `0002` gives the negotiated MRU to `ip-up`. The kernel does not tell it. With `0003` it is the value that the server accepted.
- `0001` puts PPPoE into a static pppd, for a device with little flash.

```sh
#!/bin/sh
# ip-up: interface, tty, speed, local address, remote address
{ echo "PPP=$1"; echo "IP=$4"; echo "GW=$5"; echo "MTU=$(cat /sys/class/net/$1/mtu)"; echo "MRU=$MRU"; } >/var/run/session
```

[pppoe-half-bridge](https://github.com/PururinCollective/pppoe-half-bridge) has the DHCP side, and Nijika Luna uses it together with these patches.

### PPPoE inside pppd

Configure with `--disable-plugins` and `-DNIJIKA_PPPOE`, build the four files of the plug-in with another name for `plugin_init`, and link them in:

```sh
./configure --disable-plugins --without-openssl --without-pcap --without-pam \
	--disable-eaptls --disable-peap --disable-microsoft-extensions CFLAGS="-O2 -DNIJIKA_PPPOE"
for f in plugin discovery if common; do
	gcc -O2 -DHAVE_CONFIG_H -DPLUGIN -DSYSCONFDIR='"/etc"' \
		-Dplugin_init=nijika_pppoe_init -Dpppd_version=nijika_pppoe_version \
		-I. -Ipppd/plugins/pppoe -c -o pppoe_$f.o pppd/plugins/pppoe/$f.c
	o="$o $PWD/pppoe_$f.o"
done
make -C pppd pppd LIBS="$o -lcrypt"
```

This leaves PAP and CHAP with MD5 for the login. For a static program add `LDFLAGS=-all-static` to `make`. `LDFLAGS=-static` is not enough with a
toolchain that has shared libraries too: libtool takes it for itself. uClibc-ng has no `utmp.h`, `lastlog.h` and `getauxval()`: add `-I` with the path of
[compat/uclibc-ng](compat/uclibc-ng). The options file then has `nic-eth0.500` without the `plugin` line.

## Tests

```sh
sudo tests/run.sh ppp-2.5.5.tar.gz
```

It builds upstream, the plug-in and the built-in variant, and runs each against a small PPPoE server on a TAP device ([tests/session.py](tests/session.py)). One
case does what the server of Unifi does. Without root it tests only the builds.

| Tested | How |
|---|---|
| ppp 2.5.5, x86-64, glibc: 3 builds, 20 sessions | `tests/run.sh`, 2026-12-31, kernel 7.0. Built without OpenSSL, PAM, pcap and the Microsoft extensions |
| ppp 2.5.5, MIPS, uClibc-ng, static, 0001 to 0003 | in Nijika Luna on a real Unifi line |

Not tested: other versions of ppp, OpenWrt, a Huawei vBRAS in a lab.

## Contributing, license

[AGENTS.md](AGENTS.md) has the rules for changes, for people and for AI agents. Reports from other ISPs are welcome: the two log lines above, the MTU of `ppp0`, and the
first three bytes of the server's MAC address.

Each patch has the license of the files that it changes, the rest is GPL-2.0-only. Origin and authors: [NOTICE](NOTICE).
