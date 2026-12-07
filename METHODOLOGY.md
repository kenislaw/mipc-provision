# Methodology

Goal: see the camera from this PC without a vendor account, then record where it sends traffic for 15 minutes.

The camera is a 2019 indoor MIPC unit. It speaks HTTP on port 80. The server banner is `MWS 0.01`. Login and the network calls go to `http://<camera>/ccm/<message>.js`. The Python library is `mipc-camera-client` 0.1.3. This repo does not vendor that library.

## Setup network

Two short presses open a listen window. The camera says aloud when that window closes (`failed to receive`) and when a payload was accepted but association failed (`failed to connect to router`). A 10-second hold is a factory reset. Do not use that for a listen window.

While the setup radio is up, the SSID is `ipc` plus the serial in lowercase. Authentication is Open. The gateway is `192.168.188.254`, not `.1`. A client on that network gets some other address in `192.168.188.0/24`. The unit does not use 5 GHz.

On this PC the built-in Intel AX211 does not receive 2.4 GHz reliably. Scans for the setup SSID used the USB Realtek 8812AU (`Wi-Fi 2`). `netsh wlan show networks` returns networks only when location consent is on and the caller is elevated. Connecting a profile that already exists does not need location consent. The scan tool therefore turns the per-user location value to allow, restarts `camsvc` and `WlanSvc`, scans, joins only an Open SSID that matches `CAMERA_AP_SSID` exactly, and in `finally` sets location back to deny. Leave it at deny. The scheduled task runs as SYSTEM because a non-admin shell cannot change that consent database, and the task is deleted after the run. `tools/wifi-scan-launch.ps1` copies the script into a new folder under Program Files, which only administrators can write, and passes the settings there as JSON. SYSTEM runs nothing from the user's `%TEMP%` or the checkout, and the folder is removed afterwards.

## Putting the camera on a hotspot

The house 2.4 GHz network was visible to the camera at low quality. A clean `ccm_net_set` returned HTTP 200 and the camera still never showed up on that LAN. The camera was not moved closer.

Neither radio on this PC can host from `netsh wlan start hostednetwork` or from a scripted `StartTetheringAsync` call. Intel reports hosted network not supported. The Realtek Wi-Fi Direct virtual adapter is a phantom device and does not enable. One scripted tether call returned success and was Off again within a few seconds, with no `192.168.137.0/24` address.

The path that stayed up was the Windows Settings mobile hotspot, started by hand, on 2.4 GHz, sharing Ethernet. The PC side is `192.168.137.1` on the mobile-hotspot adapter. The camera took a DHCP address in that subnet and answered HTTP.

The message that switches the camera is the vendor `setWifiToIpc` body:

- `ifs.token` = `ra0`
- `phy.conf.mode` = `wificlient`
- `wifi_client.conf` = enabled, SSID, key
- `dns.conf.mode` = `dhcp`

Do not add `auth_mod` or `encrypt_mod`. A call that guessed `WPA2PSK` and `AES` dropped the HTTP session. An empty `ret` object (`code`, `sub`, `reason`, and `desc` all empty strings) means the camera accepted the call.

The key is a query parameter. Encode a dot in that field as `%2E` and send the GET with `http.client`. A library that normalizes percent-encoding will not send the same bytes. Space is in the escape set, so it is sent as `%20`. The SSID that joined the hotspot had no spaces.

`ccm_net_get` does not return the stored key. A non-empty key comes back as six asterisks. An empty key comes back with length 0. Six asterisks are not evidence that the stored key is six characters. Confirmed by writing an empty key, a two-character key, and a longer key.

## Traffic count

The hotspot shares the PC's Ethernet, so the camera has a default route to the internet. ExpressVPN was up on the PC at the same time. NAT hides the camera's destination from `Get-NetTCPConnection` on the host. The capture has to be on the path where the packet still has the camera's address.

`pktmon` needs an elevated token. The filter is one IPv4 address, the camera. `pktmon start -c` records every stack component, `--pkt-size 256`. Every 30 seconds the run logs whether that neighbor is still present. After 15 minutes it stops, removes the filter, and formats the etl to text.

The text file is UTF-16. Each packet is repeated once per component. On this machine a single frame was written up to 15 times, usually well under 5 milliseconds apart. A counter over raw lines, or over `OriginalSize` plus a 1 millisecond bucket, double-counts. The summary in this repo keeps one ICMP probe per `(src, dst, type, id, seq)` and one TCP packet per identity inside a 5 millisecond window. Identity is the 4-tuple plus flags, sequence, acknowledgement, and payload length. The published script deletes the etl and the formatted text after the summary. Those files contain payload bytes. The summary does not.

What the first parser got wrong, and the checks now lock:

- Opening the formatted file as UTF-8 finds no camera address, because of the UTF-16 nulls.
- A regex for `SrcIP=` matches nothing. This pktmon build prints tcpdump lines (`ip.port > ip.port`).
- Two stack copies of one 192-byte push must count as one packet.

## What was not done

The factory password was left as printed on the camera. The hotspot was left running. The camera's default route was not removed. Those are separate steps.
