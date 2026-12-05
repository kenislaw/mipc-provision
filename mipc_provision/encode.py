"""Query-string encoder for the camera ccm_* GET API.

The lab call that the camera accepted used http.client, so a dot encoded
as %2E stays %2E. urllib rewrites that sequence.
"""

ESCAPE = set("\x00\t\n\r\"\\' #%&+-_/:;=?@")


def enc_val(text, dot="%2E"):
    out = []
    for ch in str(text):
        if ch == ".":
            out.append(dot)
            continue
        o = ord(ch)
        if o < 128:
            out.append(f"%{o:02X}" if ch in ESCAPE else ch)
        else:
            for b in ch.encode("utf-8"):
                out.append(f"%{b:02X}")
    return "".join(out)


def enc(obj, prefix="", key_dot="%2E"):
    if isinstance(obj, list):
        body = f"{prefix}__x_countz_={len(obj)}"
        for i, item in enumerate(obj):
            name = prefix if i == 0 else f"{prefix}_{i}"
            if isinstance(item, (dict, list)):
                extra = "" if isinstance(item, list) else f"{name}=1&"
                body += "&" + extra + enc(item, name, key_dot)
            else:
                body += "&" + name + "=" + enc_val(item)
        return body
    parts = []
    for key, val in obj.items():
        if val is None:
            continue
        name = "d" + key if prefix == "" else prefix + "_" + key
        if isinstance(val, (dict, list)):
            head = "" if isinstance(val, list) else f"{name}=1&"
            parts.append(head + enc(val, name, key_dot))
        else:
            dot = key_dot if key == "key" else "%2E"
            parts.append(name + "=" + enc_val(val, dot))
    return "&".join(p for p in parts if p)


def net_set_message(nid, sn, ssid, key):
    """Body shape from the vendor setWifiToIpc call. No auth_mod field."""
    return {
        "sess": {"nid": nid, "sn": sn},
        "info": {
            "ifs": {
                "token": "ra0",
                "enabled": 1,
                "phy": {"conf": {"mode": "wificlient"}},
                "wifi_client": {"conf": {"enabled": 1, "ssid": ssid, "key": key}},
            },
            "dns": {"conf": {"mode": "dhcp"}},
        },
        "lang": "en",
    }
