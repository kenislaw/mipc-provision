param(
    [Parameter(Mandatory = $true)][string]$CameraApSsid,
    [Parameter(Mandatory = $true)][string]$LocationSid,
    [string]$WifiIface = "Wi-Fi 2",
    [string]$HomeProfile = "",
    [string]$Python = "python"
)

$ErrorActionPreference = "Continue"
$script = Join-Path $PSScriptRoot "wifi_scan_system.py"
$out = Join-Path $env:TEMP "mipc-wifi-scan.txt"
$runner = Join-Path $env:TEMP "mipc-wifi-scan-run.cmd"
$lines = @(
    "@echo off",
    "set CAMERA_AP_SSID=$CameraApSsid",
    "set LOCATION_SID=$LocationSid",
    "set WIFI_IFACE=$WifiIface",
    "set SCAN_OUT=$out"
)
if ($HomeProfile) { $lines += "set HOME_PROFILE=$HomeProfile" }
$lines += "`"$Python`" `"$script`""
Set-Content -LiteralPath $runner -Value ($lines -join "`r`n") -Encoding ascii
if (Test-Path $out) { Remove-Item $out -Force }
schtasks /Delete /TN CamWifiScan /F 2>$null | Out-Null
try {
    $create = schtasks /Create /TN CamWifiScan /TR $runner /SC ONCE /ST 00:00 /RU SYSTEM /RL HIGHEST /F 2>&1 | Out-String
    Write-Output ("create " + $create.Trim())
    schtasks /Run /TN CamWifiScan | Out-Null
    $deadline = (Get-Date).AddSeconds(200)
    do {
        Start-Sleep -Seconds 2
        if (Test-Path $out) {
            $t = Get-Content -LiteralPath $out -Raw
            if ($t -match "(?m)^done\s*$") { break }
        }
    } while ((Get-Date) -lt $deadline)
} finally {
    schtasks /Delete /TN CamWifiScan /F 2>$null | Out-Null
    Remove-Item -LiteralPath $runner -Force -ErrorAction SilentlyContinue
    Write-Output "task_deleted"
}
if (Test-Path $out) { Get-Content -LiteralPath $out }
