# Windows PowerShell 5.1 entry point for an installed skill or the source checkout.
[CmdletBinding()]
param([switch] $PlanOnly, [switch] $Offline, [string] $InstallerDirectory)
$ErrorActionPreference = 'Stop'
$skill = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $skill 'assets/runtime'
if (!(Test-Path -LiteralPath (Join-Path $runtime 'release-manifest.json') -PathType Leaf)) {
    $checkout = Split-Path -Parent (Split-Path -Parent $skill)
    if (!(Test-Path -LiteralPath (Join-Path $checkout 'tools/package.py') -PathType Leaf)) {
        throw 'The initialization skill is incomplete. Extract the full playablerelay-init ZIP, including assets/runtime.'
    }
    $runtime = $checkout
}
$windowsPS = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$arguments = @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $runtime 'scripts/deploy.ps1'),'agent-setup')
if ($PlanOnly) { $arguments += '-PlanOnly' }
if ($Offline) { $arguments += '-Offline' }
if ($InstallerDirectory) { $arguments += @('-InstallerDirectory',$InstallerDirectory) }
& $windowsPS @arguments
exit $LASTEXITCODE
