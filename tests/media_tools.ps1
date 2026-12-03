# Verify first install and reuse from the pinned offline ZIP under a disposable user profile.
[CmdletBinding()]
param([Parameter(Mandatory)][string] $PackageRoot, [Parameter(Mandatory)][string] $InstallerDirectory)
$ErrorActionPreference = 'Stop'
$relay = Join-Path (Get-Item -LiteralPath $PackageRoot).FullName 'relay.cmd'
$installers = (Get-Item -LiteralPath $InstallerDirectory).FullName
$profileRoot = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ("Relay Media " + [guid]::NewGuid().ToString('N')))).FullName
$env:LOCALAPPDATA = $profileRoot
$missing = (& $relay prepare-media-tools -Offline -InstallerDirectory (Join-Path $profileRoot 'empty')) | ConvertFrom-Json
if ($LASTEXITCODE -eq 0 -or $missing.error -ne 'media_tools_unavailable') { throw 'Missing offline ZIP must return a structured failure.' }
$ready = (& $relay prepare-media-tools -Offline -InstallerDirectory $installers) | ConvertFrom-Json
if ($LASTEXITCODE -or $ready.status -ne 'ready') { throw 'Media installation failed.' }
foreach ($exe in $ready.ffmpeg,$ready.ffprobe) {
    if (!$exe.StartsWith($profileRoot + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) { throw 'Expected an isolated installation.' }
    $null = & $exe -version
    if ($LASTEXITCODE) { throw 'Installed media tool failed to execute.' }
}
$second = (& $relay prepare-media-tools -Offline -InstallerDirectory (Join-Path $profileRoot 'empty')) | ConvertFrom-Json
if ($LASTEXITCODE -or $second.ffmpeg -ne $ready.ffmpeg) { throw 'Offline reuse failed.' }
[IO.File]::WriteAllText($ready.ffprobe, 'test damage to this isolated installation')
$changed = (& $relay prepare-media-tools -Offline -InstallerDirectory (Join-Path $profileRoot 'empty')) | ConvertFrom-Json
if ($LASTEXITCODE -eq 0 -or $changed.error -ne 'media_tools_unavailable') { throw 'Unexpected executable bytes were accepted.' }
$repaired = (& $relay prepare-media-tools -Offline -InstallerDirectory $installers) | ConvertFrom-Json
if ($LASTEXITCODE -or $repaired.status -ne 'ready') { throw 'Could not repair from the verified offline archive.' }
$null = & $repaired.ffprobe -version
if ($LASTEXITCODE) { throw 'Repaired probe failed to run.' }
Write-Output 'MEDIA_TOOLS_OK: offline missing, first install, both executables, cached reuse, tamper detection and repair'
