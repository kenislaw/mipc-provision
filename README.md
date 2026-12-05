# mipc-provision

How one indoor MIPC camera was moved onto a Windows mobile hotspot, and how 15 minutes of its traffic was counted.

The viewer is a separate repository: [mipc-local](https://github.com/kenislaw/mipc-local).

This repository has no Wi-Fi passphrase, no camera serial, no account password, and no packet capture. The capture files hold payload bytes. `tools/cam-traffic.ps1` deletes them after it writes the summary.

## Layout

- `METHODOLOGY.md` is the procedure and the dead ends.
- `RESULTS.md` is the 15-minute capture from 2026-12-05.
- `mipc_provision/encode.py` builds the `ccm_net_set` query the camera accepted.
- `mipc_provision/pktmon_summary.py` counts packets after stack copies are removed.
- `tools/ccm_net_set.py` sends that query. Credentials come from the environment.
- `tools/cam-traffic.ps1` is the elevated pktmon run.
- `tools/wifi_scan_system.py` joins the camera's open setup network. It turns location consent on for the scan and turns it off again.

## Checks

```
python -m unittest discover -s tests -v
```

The checks use fixture text. They do not join Wi-Fi and they do not contact a camera.

## Send a network setting

Install [mipc-camera-client](https://github.com/pan-maruda/mipc-camera-client-python) first. Then set `CAM_HOST`, `CAM_USER`, `CAM_PASS`, `WIFI_SSID`, and `WIFI_KEY` and run:

```
python tools/ccm_net_set.py
```

`CAM_HOST` has to be a private address you can already reach, usually the camera's own setup address `192.168.188.254`.

## Count traffic

Run an elevated PowerShell. `pktmon` returns access denied without it.

```
powershell -NoProfile -ExecutionPolicy Bypass -File tools\cam-traffic.ps1 -CameraIp 192.168.137.15 -Minutes 15 -Python C:\Python314\python.exe
```

Pass `-MacPrefix` with the start of the camera MAC if you want each tick to require that neighbor. Pass `-KeepCapture` only when you still need the etl file. Delete it when you are done.
