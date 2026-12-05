"""Join an open camera setup AP from a SYSTEM scheduled task.

Windows 11 scan needs location consent and elevation. Connecting a profile
that is already known does not. This process sets location on, scans one
interface, joins only the SSID in CAMERA_AP_SSID when that network is Open,
then sets location back off.

Environment:
    CAMERA_AP_SSID   exact SSID, one candidate
    LOCATION_SID     user SID whose UserGlobal location row is updated
    WIFI_IFACE       default: Wi-Fi 2
    HOME_PROFILE     optional profile to reconnect when the join fails
    SCAN_OUT         default: %TEMP%\\mipc-wifi-scan.txt
"""

import os
import re
import sqlite3
import subprocess
import time
from datetime import datetime
from pathlib import Path

DB = r"C:\ProgramData\Microsoft\Windows\CapabilityAccessManager\CapabilityConsentStorage.db"


def log(lines, text):
    lines.append(text)


def set_loc(sid, value):
    con = sqlite3.connect(DB, timeout=10)
    cur = con.cursor()
    cur.execute(
        "UPDATE UserGlobal SET Value=? WHERE Capability='location' AND User=?",
        (value, sid),
    )
    if cur.rowcount != 1:
        con.close()
        raise SystemExit("location update rowcount=%s" % cur.rowcount)
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    after = cur.execute(
        "SELECT Value FROM UserGlobal WHERE Capability='location' AND User=?",
        (sid,),
    ).fetchone()
    con.close()
    return after[0]


def svc(action, name):
    subprocess.run(["net.exe", action, name], capture_output=True, text=True, timeout=50)


def parse(text):
    nets = []
    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        match = re.match(r"SSID\s+\d+\s+:\s*(.*)$", line)
        if match:
            if cur:
                nets.append(cur)
            cur = {"name": match.group(1).strip(), "auth": ""}
            continue
        if cur and line.startswith("Authentication"):
            cur["auth"] = line.split(":", 1)[-1].strip()
    if cur:
        nets.append(cur)
    return nets


def camera_ip(iface):
    script = (
        "(Get-NetIPAddress -InterfaceAlias '%s' -AddressFamily IPv4 | "
        "Where-Object { $_.IPAddress -like '192.168.188.*' -and "
        "$_.IPAddress -ne '192.168.188.254' }).IPAddress" % iface.replace("'", "")
    )
    ip = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", script],
        capture_output=True, text=True, timeout=20,
    )
    return (ip.stdout or "").strip()


def main():
    ssid = os.environ.get("CAMERA_AP_SSID", "")
    sid = os.environ.get("LOCATION_SID", "")
    if not ssid or not sid:
        raise SystemExit("set CAMERA_AP_SSID and LOCATION_SID")
    iface = os.environ.get("WIFI_IFACE", "Wi-Fi 2")
    home = os.environ.get("HOME_PROFILE", "")
    out = Path(os.environ.get("SCAN_OUT", str(Path(os.environ.get("TEMP", ".")) / "mipc-wifi-scan.txt")))
    xml = out.with_suffix(".xml")
    lines = [datetime.now().astimezone().isoformat()]
    joined = False
    try:
        log(lines, "set1=%s" % set_loc(sid, 1))
        svc("stop", "camsvc")
        svc("start", "camsvc")
        svc("stop", "WlanSvc")
        svc("start", "WlanSvc")
        time.sleep(3)
        found = None
        deadline = time.time() + 75
        attempt = 0
        while time.time() < deadline:
            attempt += 1
            scan = subprocess.run(
                ["netsh.exe", "wlan", "show", "networks", "mode=bssid", "interface=%s" % iface],
                capture_output=True, text=True, timeout=40,
            )
            nets = parse((scan.stdout or "") + (scan.stderr or ""))
            cands = [n for n in nets if n["name"] == ssid and "open" in n["auth"].lower()]
            log(lines, "try=%s ssids=%s candidates=%s" % (attempt, len(nets), len(cands)))
            if len(cands) == 1:
                found = cands[0]
                break
            time.sleep(3)
        if found:
            name = found["name"]
            xml.write_text(
                """<?xml version="1.0"?>
<WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">
  <name>%s</name>
  <SSIDConfig><SSID><hex>%s</hex><name>%s</name></SSID></SSIDConfig>
  <connectionType>ESS</connectionType>
  <connectionMode>manual</connectionMode>
  <MSM><security><authEncryption>
    <authentication>open</authentication>
    <encryption>none</encryption>
    <useOneX>false</useOneX>
  </authEncryption></security></MSM>
</WLANProfile>
""" % (name, name.encode().hex().upper(), name),
                encoding="ascii",
            )
            subprocess.run(
                ["netsh.exe", "wlan", "add", "profile", "filename=%s" % xml, "interface=%s" % iface, "user=all"],
                capture_output=True, text=True, timeout=20,
            )
            xml.unlink(missing_ok=True)
            addr = ""
            for attempt_join in range(4):
                subprocess.run(
                    ["netsh.exe", "wlan", "disconnect", "interface=%s" % iface],
                    capture_output=True, text=True, timeout=20,
                )
                time.sleep(1)
                subprocess.run(
                    ["netsh.exe", "wlan", "connect", "name=%s" % name, "interface=%s" % iface],
                    capture_output=True, text=True, timeout=20,
                )
                for _ in range(8):
                    time.sleep(2)
                    addr = camera_ip(iface)
                    if addr.startswith("192.168.188."):
                        break
                if addr.startswith("192.168.188."):
                    break
            joined = addr.startswith("192.168.188.")
            log(lines, "joined=%s ip=%s" % (joined, addr))
    finally:
        try:
            log(lines, "set2=%s" % set_loc(sid, 2))
        except Exception as exc:
            log(lines, "restore_failed %s" % type(exc).__name__)
        svc("stop", "camsvc")
        svc("start", "camsvc")
        xml.unlink(missing_ok=True)
        if not joined and home:
            subprocess.run(
                ["netsh.exe", "wlan", "connect", "name=%s" % home, "interface=%s" % iface],
                capture_output=True, text=True,
            )
            log(lines, "restore_home")
        log(lines, "done")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
