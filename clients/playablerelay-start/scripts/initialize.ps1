# WorkBuddy environment-only entry. Use start-project.ps1 for project actions.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('agent-setup')][string]$Action,
    [switch]$PlanOnly, [switch]$Offline, [string]$InstallerDirectory, [string]$EngineRoot
)
$ErrorActionPreference = 'Stop'
$env:PSModulePath = (Join-Path $PSHOME 'Modules') + ';' + $env:PSModulePath
$temp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
$scratch = Join-Path $temp ('pr-' + [guid]::NewGuid().ToString('N'))
$dest = Join-Path $scratch 'i'
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$payload = Join-Path (Split-Path $PSScriptRoot -Parent) 'assets/init.tar.xz'
try {
    $options = @()
    if ($Offline) { $options += '-Offline' }
    if (!$PlanOnly) { $options += '-InstallXz' }
    if ($InstallerDirectory) { $options += @('-InstallerDirectory',$InstallerDirectory) }
    $receipt = & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'acquire.ps1') -Archive $payload -Destination $dest @options
    if ($LASTEXITCODE) { $receipt; exit $LASTEXITCODE }
    $options = @('-Action',$Action)
    if ($PlanOnly) { $options += '-PlanOnly' }
    if ($Offline) { $options += '-Offline' }
    if ($InstallerDirectory) { $options += @('-InstallerDirectory',$InstallerDirectory) }
    if ($EngineRoot) { $options += @('-EngineRoot',$EngineRoot) }
    & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $dest 'scripts/initialize.ps1') @options
    exit $LASTEXITCODE
} finally {
    $path = [IO.Path]::GetFullPath($scratch)
    if ([IO.Directory]::Exists($path) -and [IO.Path]::GetDirectoryName($path) -ieq $temp -and
        [IO.Path]::GetFileName($path) -match '^pr-[0-9a-f]{32}$' -and
        !([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)) {
        Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction Continue
    }
}
