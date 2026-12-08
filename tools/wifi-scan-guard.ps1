# Refuse a python.exe this user can replace. SYSTEM would run it.
# A directory this user can write is enough for a planted DLL.

function Assert-PythonNotUserWritable {
    param([Parameter(Mandatory = $true)][string]$Exe)
    if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) {
        throw "Refusing SYSTEM task: python.exe was not found at $Exe."
    }
    $profile = [string]$env:USERPROFILE
    if ($profile) {
        $prefix = $profile.TrimEnd('\') + '\'
        if ($Exe.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw "Refusing SYSTEM task: $Exe is under this user's profile."
        }
    }
    $writable = $false
    try {
        $stream = [System.IO.File]::Open(
            $Exe,
            [System.IO.FileMode]::Open,
            [System.IO.FileAccess]::Write,
            [System.IO.FileShare]::ReadWrite)
        try { $writable = $true } finally { $stream.Dispose() }
    } catch {
        $writable = $false
    }
    if ($writable) {
        throw "Refusing SYSTEM task: this user can write $Exe."
    }
    $folder = Split-Path -Parent $Exe
    $probe = Join-Path $folder (
        ".mipc-write-probe-" + [guid]::NewGuid().ToString("N")
    )
    $created = $false
    try {
        $stream = [System.IO.File]::Open(
            $probe,
            [System.IO.FileMode]::CreateNew,
            [System.IO.FileAccess]::Write,
            [System.IO.FileShare]::None)
        try { $created = $true } finally { $stream.Dispose() }
    } catch {
        $created = $false
    } finally {
        if ($created) {
            Remove-Item -LiteralPath $probe -Force -ErrorAction SilentlyContinue
        }
    }
    if ($created) {
        throw "Refusing SYSTEM task: this user can create a file in $folder."
    }
}
