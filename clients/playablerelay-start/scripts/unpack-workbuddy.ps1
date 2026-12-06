# start-project.ps1 supplies a fresh destination under its per-action scratch directory.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Archive,
    [Parameter(Mandatory=$true)][string]$Destination
)
$ErrorActionPreference = 'Stop'
$code = 'INVALID_MANIFEST'
try {
    $skill = Split-Path $PSScriptRoot -Parent
    $pack = Get-Content -LiteralPath (Join-Path $skill 'release.json') -Raw | ConvertFrom-Json
    $manifest = Join-Path $skill 'init-release.json'
    $pin = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
    if ($pack.version -cne $pin.version -or $pack.sha256 -cnotmatch '^[0-9a-f]{64}$') {
        throw 'Reinstall the matching PlayableRelay skill and initialization files.'
    }
    $code = 'HASH_MISMATCH'
    if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ine $pack.sha256) {
        throw 'The bundled WorkBuddy archive is damaged. Reinstall the original skill ZIP.'
    }
    $code = 'ARCHIVE_READER_UNAVAILABLE'
    $tar = Join-Path $env:SystemRoot 'System32/tar.exe'
    $zip = Join-Path $env:LOCALAPPDATA ('PlayableRelay/downloads/' + $pin.archive)
    if (![IO.File]::Exists($zip) -or (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ine $pin.sha256) {
        $parent = Split-Path $Destination -Parent
        [IO.Directory]::CreateDirectory($parent) | Out-Null
        $recovery = "Windows tar.exe with XZ support is required. Alternatively, place the original $($pin.archive) with SHA-256 $($pin.sha256) at $zip and retry."
        if (![IO.File]::Exists($tar)) { throw $recovery }
        $zip = Join-Path $parent 'init.zip'
        try { & $tar -xf $Archive -C $parent init.zip 2> (Join-Path $parent 'tar.log') }
        catch { throw $recovery }
        if ($LASTEXITCODE -ne 0 -or ![IO.File]::Exists($zip)) { throw $recovery }
    }
    # The shared extractor rechecks the original release SHA-256 before extracting any script.
    $ps = Join-Path $PSHOME 'powershell.exe'
    & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'extract-init.ps1') -Archive $zip -Manifest $manifest -Destination $Destination
    exit $LASTEXITCODE
} catch {
    [ordered]@{status='error'; code=$code; message=$_.Exception.Message} | ConvertTo-Json -Compress
    exit 1
}
