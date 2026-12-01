# Provision the locked standalone interpreter without changing system Python or PATH.
[CmdletBinding()]
param([string] $Destination, [string] $InstallerDirectory, [switch] $Offline)
$ErrorActionPreference = 'Stop'
$lock = Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'tool-python.lock.json') | ConvertFrom-Json
$runtime = $lock.standalone_archive
if (!$Destination) { $Destination = Join-Path $env:LOCALAPPDATA ("PlayableRelay/runtimes/python-" + $runtime.version) }
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
$markerName = '.playablerelay-python-sha256'
$marker = Join-Path $target $markerName
$probe = Join-Path $PSScriptRoot 'check_runtime.py'
function Test-ToolPython([string] $Folder) {
    $exe = Join-Path $Folder 'python.exe'
    $result = & $exe -I $probe
    if ($LASTEXITCODE -or !($result -match 'PLAYABLERELAY_OFFLINE_TOOL_OK')) { throw "The runtime did not pass its tool probe: $exe" }
    Write-Output $result
}
if (Test-Path -LiteralPath $target) {
    if (!(Test-Path -LiteralPath $marker -PathType Leaf) -or (Get-Content -Raw -LiteralPath $marker).Trim() -ne $runtime.sha256) {
        throw "Existing directory is not a PlayableRelay runtime of this version: $target. Choose another -Destination."
    }
    Test-ToolPython $target
    Write-Output "PYTHON_REUSED executable=$(Join-Path $target 'python.exe')"
    return
}
if (!$InstallerDirectory) { $InstallerDirectory = Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
$archive = Join-Path $InstallerDirectory $runtime.filename
if (!(Test-Path -LiteralPath $archive -PathType Leaf)) {
    if ($Offline) { throw "Missing offline file: $archive. Obtain $($runtime.url) and verify SHA256 $($runtime.sha256)." }
    & (Join-Path $PSScriptRoot 'fetch-release.ps1') -Uri $runtime.url -Sha256 $runtime.sha256 -Destination $archive
}
if ((Get-FileHash -LiteralPath $archive).Hash -ine $runtime.sha256) { throw "SHA256 mismatch: $archive" }
$parent = [IO.Directory]::GetParent($target).FullName
$staging = Join-Path $parent ('.relay-python-' + [guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($staging) | Out-Null
try {
    Expand-Archive -LiteralPath $archive -DestinationPath $staging
    Test-ToolPython $staging
    [IO.File]::WriteAllText((Join-Path $staging $markerName), $runtime.sha256)
    try { [IO.Directory]::Move($staging, $target) }
    catch [IO.IOException] {
        if (![IO.File]::Exists($marker) -or [IO.File]::ReadAllText($marker).Trim() -ne $runtime.sha256) { throw }
        Test-ToolPython $target
    }
} finally {
    if ([IO.Directory]::Exists($staging) -and [IO.Directory]::GetParent([IO.Path]::GetFullPath($staging)).FullName -eq $parent) {
        [IO.Directory]::Delete($staging, $true)
    }
}
Write-Output "PYTHON_READY executable=$(Join-Path $target 'python.exe')"
