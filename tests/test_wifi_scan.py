import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "wifi_scan_system.py"
_SPEC = importlib.util.spec_from_file_location("wifi_scan_system", _PATH)
scan = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(scan)


class SettingsTests(unittest.TestCase):
    def test_json_file_wins_over_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scan.json"
            data = {"CAMERA_AP_SSID": 'cam "&<x>', "LOCATION_SID": "S-1-5-21-1"}
            path.write_bytes(b"\xef\xbb\xbf" + json.dumps(data).encode("utf-8"))
            got = scan.settings(["x", str(path)], {"CAMERA_AP_SSID": "env"})
        self.assertEqual(got["CAMERA_AP_SSID"], 'cam "&<x>')
        self.assertEqual(got["LOCATION_SID"], "S-1-5-21-1")

    def test_environment_without_a_file(self):
        got = scan.settings(["x"], {"CAMERA_AP_SSID": "env"})
        self.assertEqual(got["CAMERA_AP_SSID"], "env")

    def test_ssid_is_escaped_for_the_profile(self):
        source = _PATH.read_text(encoding="utf-8")
        self.assertIn("escape(name), name.encode().hex().upper(), escape(name)", source)
        self.assertEqual(scan.escape("a<b&c>"), "a&lt;b&amp;c&gt;")


if __name__ == "__main__":
    unittest.main()
