"""Launcher refuses a python.exe this user can change.

These tests load the guard only. They do not start the scheduled task
and they do not join a network.
"""

import os
import shutil
import stat
import subprocess
import unittest
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[1] / "tools"
_GUARD = _TOOLS / "wifi-scan-guard.ps1"
_LAUNCH = _TOOLS / "wifi-scan-launch.ps1"
_OUTSIDE = Path(r"D:\Temp")


def _run(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            script,
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _guard(exe: Path) -> subprocess.CompletedProcess[str]:
    script = (
        "$ErrorActionPreference = 'Stop'; "
        f". '{_GUARD}'; "
        f"Assert-PythonNotUserWritable -Exe '{exe}'"
    )
    return _run(script)


class LaunchGuardTests(unittest.TestCase):
    def test_profile_python_is_refused(self) -> None:
        # The temp directory is under the user profile on this PC.
        root = Path(os.environ["TEMP"]) / "mipc-prov-profile-py"
        root.mkdir(parents=True, exist_ok=True)
        exe = root / "python.exe"
        exe.write_bytes(b"")
        try:
            got = _guard(exe)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        text = (got.stdout + got.stderr).lower()
        self.assertNotEqual(got.returncode, 0)
        self.assertIn("profile", text)
        self.assertNotIn("task_created", text)

    def test_writable_python_outside_profile_is_refused(self) -> None:
        root = _OUTSIDE / "mipc-prov-pyprobe"
        root.mkdir(parents=True, exist_ok=True)
        exe = root / "python.exe"
        exe.write_bytes(b"")
        try:
            got = _guard(exe)
            left = list(root.glob(".mipc-write-probe-*"))
        finally:
            shutil.rmtree(root, ignore_errors=True)
        text = got.stdout + got.stderr
        self.assertNotEqual(got.returncode, 0)
        self.assertIn("can write", text.lower())
        self.assertEqual(left, [])

    def test_writable_folder_is_refused(self) -> None:
        root = _OUTSIDE / "mipc-prov-pyprobe-ro"
        root.mkdir(parents=True, exist_ok=True)
        exe = root / "python.exe"
        exe.write_bytes(b"")
        exe.chmod(stat.S_IREAD)
        try:
            got = _guard(exe)
            left = list(root.glob(".mipc-write-probe-*"))
        finally:
            exe.chmod(stat.S_IWRITE)
            shutil.rmtree(root, ignore_errors=True)
        text = (got.stdout + got.stderr).lower()
        self.assertNotEqual(got.returncode, 0)
        self.assertIn("create a file", text)
        self.assertEqual(left, [])

    def test_launcher_parses_and_does_not_run(self) -> None:
        script = (
            "$errors = $null; $tokens = $null; "
            "$ast = [System.Management.Automation.Language.Parser]::"
            "ParseFile("
            f"'{_LAUNCH}', [ref]$tokens, [ref]$errors); "
            "if ($errors -and $errors.Count) { "
            "throw ($errors | Out-String) }; "
            "Write-Output 'parsed'"
        )
        got = _run(script)
        self.assertEqual(got.returncode, 0, got.stderr)
        self.assertIn("parsed", got.stdout)
        text = _LAUNCH.read_text(encoding="utf-8")
        self.assertLess(
            text.index("Assert-PythonNotUserWritable"),
            text.index("Register-ScheduledTask"),
        )
        self.assertLess(
            text.index("Stop-ScheduledTask"),
            text.index("AddSeconds(30)"),
        )
        self.assertLess(
            text.index("AddSeconds(30)"),
            text.index("Remove-Item"),
        )
        self.assertIn("InvocationName -ne '.'", text)
        self.assertNotIn("task_created", got.stdout)


if __name__ == "__main__":
    unittest.main()
