# Capture on 2026-12-05

Window 17:04:46 to 17:19:46 local. The camera address on the hotspot stayed present at every 30-second tick. `pktmon format` reported 18905 events and no events lost. The summary below is after stack copies are removed.

No DNS query. No HTTP `Host` header. No TCP SYN in the window. No packet from either remote host back to the camera. No ICMP echo reply.

| Peer | What left the camera | Amount |
| --- | --- | --- |
| Hotspot gateway `192.168.137.1` | ICMP echo request each way | 650 each way |
| `51.79.79.205` port 3001 | TCP, session already open | 13 pushes of 192 bytes (2496 bytes) and 89 empty ACKs |
| `162.254.149.210` port 3024 | TCP, session already open | 3 empty ACKs, plus 2 echo requests |

`51.79.79.205` reverse-resolves to `ns569061.ip-51-79-79.net`. That address is in `51.79.79.0/24`, AS16276, OVH. `162.254.149.210` reverse-resolves to `162-254-149-210.static.hvvc.us`, AS29802, Hivelocity.

After NAT, those packets used the PC Ethernet address. They did not use the ExpressVPN address.

2496 bytes of TCP payload in 15 minutes is not a video upload. The earlier guess that this session would show `mipcm.com` or `45.113.201.0/24` was not supported by this capture.
