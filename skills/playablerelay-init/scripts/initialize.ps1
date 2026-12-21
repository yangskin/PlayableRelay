# Windows PowerShell 5.1 entry point for an installed skill or the source checkout.
[CmdletBinding()]
param([switch] $PlanOnly, [switch] $Offline, [string] $InstallerDirectory,
    [ValidateSet('plan-project','provision-project','verify-project','agent-setup','review-brief','confirm-brief','start-implementation','plan-remove-environment','remove-environment','plan-remove-build-tools','remove-build-tools')][string]$Action,
    [ValidateSet('none','snake-3d','drawbridge')][string]$Example,
    [string]$ProjectDirectory, [string]$SddSpace, [string]$ReportPath, [string]$EngineRoot, [string]$SddReceipt,
    [ValidateSet('force','serial')][string]$BuildMode,
    [switch]$ValidationFixture, [string]$BriefSha256, [string]$CreatorStatement, [string]$ArgsFile,
    [ValidateSet('Project','UserTools')][string]$Scope, [string]$PlanSha256,
    [string]$ReferenceDirectory,[string]$ReferenceManifestSha256,[switch]$AcceptSharedImpact,[switch]$IncludeDownloads,[switch]$StopGitService)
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
if (!$Action) {
    $Action = if ($ProjectDirectory -or $SddSpace) { if ($PlanOnly) { 'plan-project' } else { 'provision-project' } } else { 'agent-setup' }
}
if ($PlanOnly -and $Action -notin 'plan-project','agent-setup') { throw 'For a read-only project plan use -Action plan-project.' }
$arguments = @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $runtime 'scripts/deploy.ps1'),$Action)
foreach ($key in 'ProjectDirectory','SddSpace','ReportPath','EngineRoot','SddReceipt','BuildMode','Example','BriefSha256','CreatorStatement','ArgsFile','Scope','PlanSha256','ReferenceDirectory','ReferenceManifestSha256') {
    if ($PSBoundParameters[$key]) { $arguments += @("-$key",$PSBoundParameters[$key]) }
}
if ($PlanOnly -and $Action -eq 'agent-setup') { $arguments += '-PlanOnly' }
if ($Offline) { $arguments += '-Offline' }
if ($ValidationFixture) { $arguments += '-ValidationFixture' }
if ($IncludeDownloads) { $arguments += '-IncludeDownloads' }
if ($StopGitService) { $arguments += '-StopGitService' }
if ($AcceptSharedImpact) { $arguments += '-AcceptSharedImpact' }
if ($InstallerDirectory) { $arguments += @('-InstallerDirectory',$InstallerDirectory) }
& $windowsPS @arguments
exit $LASTEXITCODE
