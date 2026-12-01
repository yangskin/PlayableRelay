# Exercise an existing creator project through the public Windows entry point.
[CmdletBinding()]
param([Parameter(Mandatory)] [string] $Archive)
$ErrorActionPreference = 'Stop'
$work = Join-Path ([IO.Path]::GetTempPath()) ('PlayableRelay-onboarding-' + [guid]::NewGuid().ToString('N').Substring(0,8))
$bundle = Join-Path $work 'release'
$project = Join-Path $work 'Existing game'
[IO.Directory]::CreateDirectory($project) | Out-Null
Expand-Archive -LiteralPath $Archive -DestinationPath $bundle
$entry = Join-Path $bundle 'relay.cmd'
$file = Join-Path $project 'Creator.uproject'
$rules = Join-Path $project 'AGENTS.md'
$config = Join-Path $project 'Config/DefaultGame.ini'
$map = Join-Path $project 'Content/Maps/RelayStart.umap'
foreach ($parent in @([IO.Path]::GetDirectoryName($config),[IO.Path]::GetDirectoryName($map))) {
    [IO.Directory]::CreateDirectory($parent) | Out-Null
}
[IO.File]::WriteAllText($file,'{"FileVersion":3,"EngineAssociation":"5.8","Plugins":[]}')
[IO.File]::WriteAllText($rules,'The creator names this level First Room.')
[IO.File]::WriteAllText($config,"[Creator]`nPlacement=65`n")
[IO.File]::Copy((Join-Path $bundle 'seed/Content/Maps/RelayStart.umap'),$map)
$original = @{}
foreach ($name in @($file,$rules,$config,$map)) { $original[$name] = (Get-FileHash -LiteralPath $name).Hash }
function Git([string[]] $Arguments) {
    $output = & git.exe -C $project @Arguments
    if ($LASTEXITCODE) { throw "git $($Arguments[0]) failed" }
    return $output
}
function Relay([string[]] $Arguments, [string] $ExpectedFailure) {
    $ErrorActionPreference = 'Continue'
    $result = (& $entry @Arguments 2>&1 | Out-String)
    $code = $LASTEXITCODE
    Write-Output $result.Trim()
    if ($ExpectedFailure) {
        if (!$code -or $result -notmatch $ExpectedFailure) { throw "Expected failure: $ExpectedFailure" }
    } elseif ($code) { throw "relay.cmd $($Arguments[0]) failed ($code)" }
}
$priorPath = $env:Path
try {
    $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
    Relay @('verify')
    . (Join-Path $bundle 'scripts/git-tools.ps1')
    $discovered = Get-RelayGitTools
    if (!$discovered.Git) { Relay @('attach','-Project',$file) 'Install Git' }
    else { Write-Output "Registered Git is reusable outside PATH: $($discovered.Git). The missing-tool fixture runs in environment.ps1." }
    if ((Test-Path -LiteralPath (Join-Path $project '.git')) -or (Test-Path -LiteralPath (Join-Path $project '.playablerelay'))) {
        throw 'Missing prerequisites must leave the existing project intact.'
    }
} finally { $env:Path = $priorPath }
Relay @('inspect','-Project',$file)
Relay @('attach','-Project',$file,'-Capability','deploy-skill')
$originalRevision = Git @('rev-list','--max-parents=0','HEAD')
if ((Git @('show',($originalRevision + ':AGENTS.md'))) -ne 'The creator names this level First Room.') { throw 'Missing original project rules in first revision.' }
if ((Git @('ls-tree','--name-only',$originalRevision)) -contains '.playablerelay') { throw 'Original save contains deployment changes.' }
foreach ($name in $original.Keys) { if ((Get-FileHash -LiteralPath $name).Hash -ne $original[$name]) { throw "Existing creator file changed: $name" } }
$skill = Join-Path $project '.playablerelay/skills/playablerelay-deploy/SKILL.md'
[IO.File]::AppendAllText($skill,"`nKeep my custom build settings.")
Relay @('plan-update','-Project',$file)
Relay @('update','-Project',$file) 'local changes'
# A local hook can reject the post-install commit after files are already in place.
$hooks = [IO.Directory]::CreateDirectory((Join-Path $work 'temporary-hooks')).FullName
$hook = Join-Path $hooks 'pre-commit'
[IO.File]::WriteAllText($hook,"#!/bin/sh`nexit 7`n")
Git @('config','--local','core.hooksPath',$hooks)
Relay @('update','-Project',$file,'-Capability','offline-tools') 'failed'
[IO.File]::Delete($hook)
Relay @('update','-Project',$file,'-Capability','offline-tools')
$status = @(Git @('status','--porcelain'))
if ($status.Count -ne 1 -or $status[0] -notmatch 'SKILL\.md$') { throw "Unexpected unsaved files: $status" }
if ((Git @('show','HEAD:.playablerelay/skills/playablerelay-deploy/SKILL.md')) -match 'Keep my custom build settings') { throw 'Selective update committed a different capability.' }
$tip = Git @('rev-parse','HEAD')
Relay @('attach','-Project',$file,'-Capability','offline-tools')
if ((Git @('rev-parse','HEAD')) -ne $tip) { throw 'Repeat attach created another save.' }
Write-Output "ONBOARDING_OK baseline=$originalRevision project=$project"
