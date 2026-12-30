# Test case: Telekom Malaysia Unifi

Measured on one Unifi line, December 2026, with the pppd of these patches in
[Nijika Luna](https://github.com/Anime4000/nijika-luna) on a GPON stick (HSGQ M110). The full notes are in
[docs/isp/unifi.md](https://github.com/Anime4000/nijika-luna/blob/main/docs/isp/unifi.md) there.

## Network

| Part | Vendor | Source |
|---|---|---|
| OLT of the tested line | Nokia | measured |
| OLTs of TM | FiberHome, ZTE, Nokia (ALCL), Huawei | report of Anime4000 |
| PPPoE server, ISP cloud, VXLAN, VRRP | Huawei | report of Anime4000 |
| PPPoE server of a TM line in 2018 | MAC address `04:25:C5`, which the IEEE lists for Huawei | a router log in [this thread](https://forum.lowyat.net/topic/4668291) |

The behaviour below is that of the PPPoE server. It does not depend on the vendor of the OLT.

## What the server does

| Item | Result |
|---|---|
| PPP-Max-Payload | 1500 in PADO and in PADS |
| Our MRU | 1500 is accepted, when it is sent as an option (`send-mru`) |
| Its own MRU | 1492. So upstream pppd has an MTU of 1492 |
| LCP echo | 64 to 512 bytes are answered. 1000 bytes and more are not, **1492 bytes neither** |
| IPv4 up, 1493 to 1500 bytes | passes: 20 of 20 pings answered for each size |
| IPv4 down, more than 1492 bytes | comes in two pieces, the first with 1492 bytes. DF is removed |
| With `send-mru ignore-peer-mru` | the session has MTU 1500. The way down stays as above |

## What follows

- **No answer to a large LCP echo does not mean that large frames are lost.** RouterOS takes it so and goes to 1480. A script that tests
  the MTU this way must first test if the server answers an echo of 1492 bytes at all.
- A ping of 1500 bytes with DF proves nothing here, because DF is removed on the way.
- With MTU 1500, TCP takes an MSS of 1460, and each full packet down comes as two pieces. An MSS of 1452 avoids that.
- **IPv6 must stay at 1492.** A router may not split IPv6. With an MSS of 1440, 12 of 14 first TLS connections were slow or failed. With 1432 set by the
  program it was 3 of 14, and with 1432 set by the unit 0 of 14.
