"""Send one ccm_net_set that switches the camera to a Wi-Fi client.

Reads the target from the environment. Prints status and the ret object.
Does not print the passphrase.

    set CAM_HOST, CAM_USER, CAM_PASS, WIFI_SSID, WIFI_KEY
    python tools/ccm_net_set.py
"""

import http.client
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mipc_provision.encode import enc, net_set_message


def raw_get(host, path):
    conn = http.client.HTTPConnection(host, timeout=8)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", "replace")
        return resp.status, body
    finally:
        conn.close()


def login(host, user, password):
    from mipc_camera_client import MipcCameraClient

    client = MipcCameraClient(host)
    orig = client._r.request

    def req(*args, **kwargs):
        kwargs.setdefault("timeout", 8)
        return orig(*args, **kwargs)

    client._r.request = req
    client.login(user, password)
    return client


def ret_text(body, secret):
    safe = body.replace(secret, "<key>") if secret else body
    i = safe.find("ret")
    chunk = safe[i:i + 160] if i >= 0 else safe[:160]
    return chunk.replace("\n", " ")


def main():
    names = ("CAM_HOST", "CAM_USER", "CAM_PASS", "WIFI_SSID", "WIFI_KEY")
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        print("missing " + ",".join(missing), file=sys.stderr)
        return 2
    host = os.environ["CAM_HOST"]
    secret = os.environ["WIFI_KEY"]
    client = login(host, os.environ["CAM_USER"], os.environ["CAM_PASS"])
    msg = net_set_message(
        client.nid(),
        client.get_device_sn(),
        os.environ["WIFI_SSID"],
        secret,
    )
    status, body = raw_get(host, "/ccm/ccm_net_set.js?" + enc(msg))
    print(status, ret_text(body, secret))
    return 0 if status == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
