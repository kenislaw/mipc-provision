param(
    [Parameter(Mandatory = $true)][string]$CameraIp,
    [string]$MacPrefix = "",
    [int]$Minutes = 15,
    [string]$Python = "python",
    [string]$OutDir = "",
    [switch]$KeepCapture
)

$ErrorActionPreference = "Continue"
if (-not $OutDir) { $OutDir = Join-Path $env:TEMP "mipc-traffic" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$log = Join-Path $OutDir "cam-traffic-log.txt"
$etl = Join-Path $OutDir "cam-pktmon.etl"
$txt = Join-Path $OutDir "cam-pktmon.txt"
$sum = Join-Path $OutDir "cam-traffic-summary.txt"
$root = Split-Path $PSScriptRoot -Parent

Set-Content -LiteralPath $log -Value ("start " + (Get-Date).ToString("o")) -Encoding ascii
function L([string]$s) { Add-Content -LiteralPath $log -Value $s -Encoding ascii }

& pktmon.exe filter remove | Out-Null
$add = & pktmon.exe filter add cam -i $CameraIp 2>&1 | Out-String
$code = $LASTEXITCODE
L ("filter exit=$code " + $add.Trim())
if ($code -ne 0) {
    L "filter_failed"
    exit 1
}
if (Test-Path $etl) { Remove-Item $etl -Force }
$start = & pktmon.exe start -c -f $etl --pkt-size 256 2>&1 | Out-String
L ("start " + $start.Trim())
if ($start -match "denied|error|failed") {
    L "capture_failed"
    & pktmon.exe filter remove | Out-Null
    exit 1
}

$ticks = [Math]::Max(1, $Minutes * 2)
try {
    for ($i = 1; $i -le $ticks; $i++) {
        Start-Sleep -Seconds 30
        if ($MacPrefix) {
            $hit = @(Get-NetNeighbor -ErrorAction SilentlyContinue |
                Where-Object { $_.LinkLayerAddress -like ($MacPrefix + "*") })
        } else {
            $hit = @(Get-NetNeighbor -ErrorAction SilentlyContinue |
                Where-Object { $_.IPAddress -eq $CameraIp })
        }
        if ($hit) {
            L ("tick $i " + (($hit | ForEach-Object { "$($_.IPAddress) $($_.State)" }) -join ","))
        } else {
            L "tick $i camera_absent"
        }
    }
} finally {
    $stop = & pktmon.exe stop 2>&1 | Out-String
    L ("stop " + $stop.Trim())
    & pktmon.exe filter remove | Out-Null
}

$fmt = & pktmon.exe format $etl -o $txt 2>&1 | Out-String
L ("format " + $fmt.Trim())
$env:PYTHONPATH = $root
& $Python -m mipc_provision.pktmon_summary $CameraIp $txt $sum
if ($LASTEXITCODE -ne 0) {
    L "summary_failed"
    exit 1
}
L "summary_written"
if (-not $KeepCapture) {
    Remove-Item -LiteralPath $etl, $txt -Force -ErrorAction SilentlyContinue
    L "capture_deleted"
}
L "done"
