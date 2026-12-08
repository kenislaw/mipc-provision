import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "tools" / "wifi_scan_system.py"
_SPEC = importlib.util.spec_from_file_location(
    "wifi_scan_system",
    _PATH,
)
_LOADER = None if _SPEC is None else _SPEC.loader
if _SPEC is None or _LOADER is None:
    raise RuntimeError("cannot load wifi_scan_system")
scan = importlib.util.module_from_spec(_SPEC)
_LOADER.exec_module(scan)


class SettingsTests(unittest.TestCase):
    def test_json_file_wins_over_environment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scan.json"
            data = {
                "CAMERA_AP_SSID": 'cam "&<x>',
                "LOCATION_SID": "S-1-5-21-1",
            }
            body = json.dumps(data).encode("utf-8")
            path.write_bytes(b"\xef\xbb\xbf" + body)
            got = scan.settings(
                ["x", str(path)],
                {"CAMERA_AP_SSID": "env"},
            )
        self.assertEqual(got["CAMERA_AP_SSID"], 'cam "&<x>')
        self.assertEqual(got["LOCATION_SID"], "S-1-5-21-1")

    def test_environment_without_a_file(self) -> None:
        got = scan.settings(["x"], {"CAMERA_AP_SSID": "env"})
        self.assertEqual(got["CAMERA_AP_SSID"], "env")

    def test_ssid_is_escaped_for_the_profile(self) -> None:
        name = 'cam "&<x>'
        xml = scan.wlan_profile(name)
        self.assertIn("&amp;&lt;x&gt;", xml)
        self.assertNotIn("<x>", xml)
        self.assertIn(name.encode().hex().upper(), xml)
        self.assertIn("<authentication>open</authentication>", xml)


class ScanChoiceTests(unittest.TestCase):
    def test_one_open_match_is_the_candidate(self) -> None:
        text = "\n".join([
            "SSID 1 : lab-open",
            "    Authentication          : Open",
            "SSID 2 : lab-wpa",
            "    Authentication          : WPA2-Personal",
        ])
        nets = scan.parse(text)
        got = scan.open_candidates(nets, "lab-open")
        self.assertEqual([net.name for net in got], ["lab-open"])

    def test_two_open_matches_stay_two(self) -> None:
        text = "\n".join([
            "SSID 1 : lab-open",
            "    Authentication          : Open",
            "SSID 2 : lab-open",
            "    Authentication          : Open",
        ])
        nets = scan.parse(text)
        self.assertEqual(len(scan.open_candidates(nets, "lab-open")), 2)

    def test_wpa_is_not_a_candidate(self) -> None:
        text = "\n".join([
            "SSID 1 : lab-open",
            "    Authentication          : WPA2-Personal",
        ])
        nets = scan.parse(text)
        self.assertEqual(scan.open_candidates(nets, "lab-open"), [])


class RestoreTests(unittest.TestCase):
    def test_system_exit_is_a_failed_restore(self) -> None:
        lines: list[str] = []

        def boom() -> object:
            raise SystemExit("location update rowcount=0")

        self.assertIs(scan.finish_location(lines, boom), False)
        self.assertIn("restore_failed SystemExit", lines)
        self.assertFalse(any(line.startswith("set2=") for line in lines))

    def test_exception_is_a_failed_restore(self) -> None:
        lines: list[str] = []

        def boom() -> object:
            raise RuntimeError("no")

        self.assertIs(scan.finish_location(lines, boom), False)
        self.assertIn("restore_failed RuntimeError", lines)

    def test_keyboard_interrupt_is_not_caught(self) -> None:
        def boom() -> object:
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            scan.finish_location([], boom)

    def test_restore_logs_the_value(self) -> None:
        lines: list[str] = []

        def ok() -> object:
            return 2

        self.assertIs(scan.finish_location(lines, ok), True)
        self.assertEqual(lines, ["set2=2"])


if __name__ == "__main__":
    unittest.main()
