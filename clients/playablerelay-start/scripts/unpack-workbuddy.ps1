# start-project.ps1 supplies a fresh destination under its per-action scratch directory.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Archive,
    [Parameter(Mandatory=$true)][string]$Destination,
    [switch]$Offline,
    [switch]$InstallXz,
    [string]$InstallerDirectory
)
$ErrorActionPreference = 'Stop'
$code = 'INVALID_MANIFEST'
try {
    $skill = Split-Path $PSScriptRoot -Parent
    $pack = Get-Content -LiteralPath (Join-Path $skill 'release.json') -Raw | ConvertFrom-Json
    $manifest = Join-Path $skill 'init-release.json'
    $pin = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
    if ($pack.version -cne $pin.version -or $pack.sha256 -cnotmatch '^[0-9a-f]{64}$' -or
        $pin.version -cnotmatch '^[0-9a-z.]+$' -or $pin.archive -cne "playablerelay-init-$($pin.version).zip") {
        throw 'Reinstall the matching PlayableRelay skill and initialization files.'
    }
    $code = 'HASH_MISMATCH'
    if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ine $pack.sha256) {
        throw 'The bundled WorkBuddy archive is damaged. Reinstall the original skill ZIP.'
    }
    $code = 'ARCHIVE_READER_UNAVAILABLE'
    $source = $null
    $tar = Join-Path $env:SystemRoot 'System32/tar.exe'
    $zip = Join-Path $env:LOCALAPPDATA ('PlayableRelay/downloads/' + $pin.archive)
    if (![IO.File]::Exists($zip) -or (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ine $pin.sha256) {
        $parent = Split-Path $Destination -Parent
        [IO.Directory]::CreateDirectory($parent) | Out-Null
        $recovery = "Windows tar.exe with XZ support is required. Alternatively, place the original $($pin.archive) with SHA-256 $($pin.sha256) at $zip and retry."
        $zip = Join-Path $parent 'init.zip'
        $read = $false
        if ([IO.File]::Exists($tar)) {
            try {
                & $tar -xf $Archive -C $parent init.zip 2> (Join-Path $parent 'tar.log')
                $read = $LASTEXITCODE -eq 0 -and [IO.File]::Exists($zip)
            } catch { $read = $false }
        }
        if (!$read) {
            $magic = Get-Content -LiteralPath $Archive -Encoding Byte -TotalCount 6
            if ([BitConverter]::ToString([byte[]]$magic) -ne 'FD-37-7A-58-5A-00') { throw $recovery }
            try {
                $xz = & (Join-Path $PSScriptRoot 'install-xz.ps1') -ReuseOnly:(!$InstallXz) -Offline:$Offline -InstallerDirectory $InstallerDirectory
                if ($xz) {
                    # Never pipe binary data through Windows PowerShell or extract paths from the tar.
                    [IO.File]::Copy($Archive, (Join-Path $parent 'payload.tar.xz'))
                    $start = [Diagnostics.ProcessStartInfo]::new($xz, '-dk --memlimit-decompress=128MiB payload.tar.xz')
                    $start.WorkingDirectory = $parent
                    $start.UseShellExecute = $false
                    $start.CreateNoWindow = $true
                    $start.EnvironmentVariables.Remove('XZ_OPT')
                    $start.EnvironmentVariables.Remove('XZ_DEFAULTS')
                    $p = [Diagnostics.Process]::Start($start)
                    try {
                        $p.WaitForExit()
                        if ($p.ExitCode) { throw "xz.exe exit $($p.ExitCode)" }
                    } finally { $p.Dispose() }
                    $bytes = [IO.File]::ReadAllBytes((Join-Path $parent 'payload.tar'))
                    $size = [Convert]::ToInt32([Text.Encoding]::ASCII.GetString($bytes,124,11),8)
                    if ([Text.Encoding]::ASCII.GetString($bytes,0,8) -cne 'init.zip' -or $size -le 0 -or $size -gt $bytes.Length-512) { throw $recovery }
                    $zip = Join-Path $parent 'xz-init.zip'
                    $stream = [IO.File]::Open($zip, [IO.FileMode]::CreateNew)
                    try { $stream.Write($bytes,512,$size) } finally { $stream.Dispose() }
                    $read = $true
                }
            } catch {
                $recovery = "XZ Utils: $($_.Exception.Message) $recovery"
            }
        }
        if (!$read) {
            # Decode the pinned single-member payload locally on older Windows builds.
            # Keep the ZIP recovery path for hosts that restrict Add-Type.
            $reader = Join-Path $PSScriptRoot 'RelayInitReader.cs'
            if ([IO.File]::Exists($reader)) {
                try {
                    Add-Type -TypeDefinition ([IO.File]::ReadAllText($reader)) -Language CSharp -ErrorAction Stop
                    $zip = Join-Path $parent 'decoded-init.zip'
                    [RelayInitReader]::Extract($Archive, $zip)
                    $read = $true
                } catch {
                    $recovery = "Built-in archive reader failed: $($_.Exception.Message) $recovery"
                }
            }
        }
        if (!$read) {
            $zip = Join-Path $skill $pin.archive
            if (![IO.File]::Exists($zip)) {
                $uri = "https://github.com/yangskin/PlayableRelay/releases/download/v$($pin.version)/$($pin.archive)"
                if ($Offline -or $env:PLAYABLERELAY_OFFLINE -eq '1' -or $pin.uri -cne $uri) { throw $recovery }
                $source = @('-Uri', $uri)
            }
        }
    }
    # The shared extractor rechecks the original release SHA-256 before extracting any script.
    $ps = Join-Path $PSHOME 'powershell.exe'
    if (!$source) { $source = @('-Archive', $zip) }
    & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'extract-init.ps1') @source -Manifest $manifest -Destination $Destination
    exit $LASTEXITCODE
} catch {
    [ordered]@{status='error'; code=$code; message=$_.Exception.Message} | ConvertTo-Json -Compress
    exit 1
}
