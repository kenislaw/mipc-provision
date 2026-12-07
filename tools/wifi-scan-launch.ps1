param(
    [Parameter(Mandatory = $true)][string]$CameraApSsid,
    [Parameter(Mandatory = $true)][string]$LocationSid,
    [string]$WifiIface = "Wi-Fi 2",
    [string]$HomeProfile = "",
    [string]$Python = "python"
)

# The task runs as SYSTEM. Everything it runs or reads lives in a new
# folder under Program Files, which ordinary users cannot write, so no
# user process can swap the script or the settings before it starts.
# Settings travel as JSON, never pasted into a batch file.

$ErrorActionPreference = "Stop"
$pythonExe = (Get-Command $Python -CommandType Application | Select-Object -First 1).Source
if ($pythonExe -like "$env:USERPROFILE\*") {
    Write-Warning "SYSTEM will run $pythonExe, which this user can change. A Python installed for all users is safer."
}
$work = Join-Path $env:ProgramFiles ("mipc-provision-scan-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $work | Out-Null
$taskName = "CamWifiScan"
try {
    $script = Join-Path $work "wifi_scan_system.py"
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "wifi_scan_system.py") -Destination $script
    $out = Join-Path $work "scan.txt"
    $params = Join-Path $work "scan.json"
    $settings = [ordered]@{
        CAMERA_AP_SSID = $CameraApSsid
        LOCATION_SID   = $LocationSid
        WIFI_IFACE     = $WifiIface
        SCAN_OUT       = $out
    }
    if ($HomeProfile) { $settings.HOME_PROFILE = $HomeProfile }
    [System.IO.File]::WriteAllText($params, ($settings | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))

    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    $action = New-ScheduledTaskAction -Execute $pythonExe -Argument "`"$script`" `"$params`"" -WorkingDirectory $work
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName $taskName -Action $action -Principal $principal -Force | Out-Null
    Write-Output "task_created"
    Start-ScheduledTask -TaskName $taskName
    # Wait for the task itself, not a fixed time: the folder must outlive
    # Python, and an early exit writes no result file.
    $deadline = (Get-Date).AddSeconds(600)
    do {
        Start-Sleep -Seconds 2
        $state = (Get-ScheduledTask -TaskName $taskName).State
    } while ($state -in @("Running", "Queued") -and (Get-Date) -lt $deadline)
    if ($state -in @("Running", "Queued")) {
        Stop-ScheduledTask -TaskName $taskName
        Write-Output "task_stopped_after_600s"
    }
    $info = Get-ScheduledTaskInfo -TaskName $taskName
    Write-Output ("task_result " + $info.LastTaskResult)
    if (Test-Path -LiteralPath $out) { Get-Content -LiteralPath $out }
} finally {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
    Write-Output "task_deleted"
}
