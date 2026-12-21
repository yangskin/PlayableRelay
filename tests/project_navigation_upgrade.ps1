# Exercise an existing stock game through both releases' public entry points.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$PreviousArchive,[Parameter(Mandatory)][string]$Archive)
$ErrorActionPreference='Stop'
$work=Join-Path ([IO.Path]::GetTempPath()) ('PlayableRelay-nav-'+[guid]::NewGuid().ToString('N').Substring(0,8))
$old=Join-Path $work 'previous'
$candidate=Join-Path $work 'candidate'
$game=Join-Path $work 'game'
Expand-Archive -LiteralPath $PreviousArchive -DestinationPath $old
Expand-Archive -LiteralPath $Archive -DestinationPath $candidate
& (Join-Path $old 'relay.cmd') create -PrepareOnly -Destination $game | Out-Null
if ($LASTEXITCODE) { throw 'Could not prepare the released game fixture.' }
function Git([string[]]$Arguments) {
    $lines=& git.exe -C $game @Arguments
    if ($LASTEXITCODE) { throw "git $($Arguments[0]) failed." }
    $lines
}
$rules=Join-Path $game 'AGENTS.md'
$hadBuddy=Test-Path (Join-Path $game 'CODEBUDDY.md')
$original=[IO.File]::ReadAllBytes($rules)
[IO.File]::AppendAllText($rules,"A staged creator rule")
$null=Git @('add','--','AGENTS.md')
$staged=Git @('rev-parse',':AGENTS.md')
$baseline=Git @('rev-parse','HEAD')
[IO.File]::WriteAllBytes($rules,$original)
$arguments=@('update','-Project',(Join-Path $game 'RelaySeed.uproject'),'-Capability','unreal-skills')
$candidateEntry=Join-Path $candidate 'relay.cmd'
$ErrorActionPreference='Continue'
$attempt=@(& $candidateEntry @arguments 2>&1)
$rejected=$LASTEXITCODE
$ErrorActionPreference='Stop'
if (!$rejected -or ($attempt -join ' ') -notmatch 'staged changes' -or (Git @('rev-parse',':AGENTS.md')) -ne $staged -or
    (Git @('rev-parse','HEAD')) -ne $baseline -or $hadBuddy -ne (Test-Path (Join-Path $game 'CODEBUDDY.md'))) { throw 'Staged guide was not preserved.' }
$null=Git @('restore','--staged','--','AGENTS.md')
$bridge=Join-Path $game 'CLAUDE.md'
[IO.File]::WriteAllText($bridge,'Creator-owned instructions')
$bridgeState=Git @('status','--porcelain','--','CLAUDE.md')
& $candidateEntry @arguments | Out-Null
if ($LASTEXITCODE) { throw 'The stock guide upgrade failed.' }
if ((Get-FileHash $rules).Hash -ne (Get-FileHash (Join-Path $candidate 'seed/AGENTS.md')).Hash) { throw 'Stock root guide did not upgrade.' }
if ([IO.File]::ReadAllText($bridge) -cne 'Creator-owned instructions' -or
    (Git @('status','--porcelain','--','CLAUDE.md')) -cne $bridgeState) { throw 'Customized client instructions changed ownership.' }
$paths=@(Git @('ls-files','--','CODEBUDDY.md','.github/copilot-instructions.md','.agents/skills/unreal-project-sync'))
foreach ($expected in 'CODEBUDDY.md','.github/copilot-instructions.md','.agents/skills/unreal-project-sync/SKILL.md',
    '.agents/skills/unreal-project-sync/references/restore.md','.agents/skills/unreal-project-sync/scripts/sync-project.ps1') {
    if ($expected -cnotin $paths) { throw "Missing managed guide or project skill in Git: $expected" }
}
$naming='.agents/skills/unreal-asset-naming'
if (![IO.File]::ReadAllText($rules).Contains("$naming/SKILL.md") -or
    @(Git @('ls-files','--',"$naming/SKILL.md","$naming/scripts/check_asset_name.py")).Count -ne 2) { throw 'Missing asset naming guide or checker.' }
$upgraded=Git @('rev-parse','HEAD')
& $candidateEntry @arguments | Out-Null
if ($LASTEXITCODE -or (Git @('rev-parse','HEAD')) -ne $upgraded) { throw 'Repeated upgrade changed history.' }
[IO.File]::AppendAllText($rules,"A custom naming convention")
$custom=(Get-FileHash $rules).Hash
& $candidateEntry @arguments | Out-Null
if ($LASTEXITCODE -or (Get-FileHash $rules).Hash -ne $custom -or (Git @('rev-parse','HEAD')) -ne $upgraded) { throw 'Customized root guide changed.' }
Write-Output "PROJECT_NAVIGATION_UPGRADE_OK baseline=$baseline updated=$upgraded"
