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
# python.exe must sit outside this user's profile, and this user must
# not be able to write the file or its folder. A warning is not enough.

$ErrorActionPreference = "Stop"

function Invoke-CamWifiScan {
    . (Join-Path $PSScriptRoot "wifi-scan-guard.ps1")
    $found = Get-Command $Python -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $found) {
        throw "Refusing SYSTEM task: python.exe was not found."
    }
    $pythonExe = [string]$found.Source
    Assert-PythonNotUserWritable -Exe $pythonExe
    $work = Join-Path $env:ProgramFiles (
        "mipc-provision-scan-" + [guid]::NewGuid().ToString("N")
    )
    $taskName = "CamWifiScan"
    try {
        New-Item -ItemType Directory -Path $work | Out-Null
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
        $utf8 = [System.Text.UTF8Encoding]::new($false)
        [System.IO.File]::WriteAllText($params, ($settings | ConvertTo-Json), $utf8)

        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
        $action = New-ScheduledTaskAction -Execute $pythonExe -Argument "`"$script`" `"$params`"" -WorkingDirectory $work
        $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
        Register-ScheduledTask -TaskName $taskName -Action $action -Principal $principal -Force | Out-Null
        Write-Output "task_created"
        Start-ScheduledTask -TaskName $taskName
        # Wait for the task itself, not a fixed time: the folder must
        # outlive Python, and an early exit writes no result file.
        $deadline = (Get-Date).AddSeconds(600)
        do {
            Start-Sleep -Seconds 2
            $state = (Get-ScheduledTask -TaskName $taskName).State
        } while ($state -in @("Running", "Queued") -and (Get-Date) -lt $deadline)
        if ($state -in @("Running", "Queued")) {
            Stop-ScheduledTask -TaskName $taskName
            Write-Output "task_stopped_after_600s"
            $stopBy = (Get-Date).AddSeconds(30)
            do {
                Start-Sleep -Seconds 1
                $state = (Get-ScheduledTask -TaskName $taskName).State
            } while (
                $state -in @("Running", "Queued") -and
                (Get-Date) -lt $stopBy
            )
        }
        $info = Get-ScheduledTaskInfo -TaskName $taskName
        Write-Output ("task_result " + $info.LastTaskResult)
        if (Test-Path -LiteralPath $out) { Get-Content -LiteralPath $out }
    } finally {
        $left = $null
        try {
            $task = Get-ScheduledTask -TaskName $taskName -ErrorAction Stop
            $left = $task.State
        } catch {
            $left = $null
        }
        if ($left -in @("Running", "Queued")) {
            Write-Output "task_still_running"
        } else {
            Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
            Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
            Write-Output "task_deleted"
        }
    }
}

# Dot-sourcing defines the function and does not start the task.
if ($MyInvocation.InvocationName -ne '.') {
    Invoke-CamWifiScan
}
