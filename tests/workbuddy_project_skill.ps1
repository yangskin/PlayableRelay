[CmdletBinding()]
param([Parameter(Mandatory)][string]$SkillArchive)
$ErrorActionPreference='Stop'
$repo=Split-Path -Parent $PSScriptRoot
$script=Join-Path $repo 'skills/playablerelay-remote-deploy/scripts/Install-RelayWorkBuddyProjectSkill.ps1'
$ps=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$archive=(Resolve-Path -LiteralPath $SkillArchive).Path
$hash=(Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
$fixture=Join-Path ([IO.Path]::GetTempPath()) ('RelayWorkBuddy-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($fixture)
$oldPath=$env:Path
$env:Path=Join-Path $env:SystemRoot 'System32'
function Run-Install([string]$workspace,[string]$zip,[string]$digest) {
    $old=$ErrorActionPreference; $ErrorActionPreference='Continue'
    try { $out=@(& $ps -NoProfile -ExecutionPolicy Bypass -File $script -WorkspaceDirectory $workspace -SkillArchive $zip -ExpectedSha256 $digest 2>&1); $exit=$LASTEXITCODE }
    finally { $ErrorActionPreference=$old }
    $json=@($out | Where-Object { "$_" -match '^\{' } | Select-Object -Last 1)
    if ($json.Count -ne 1) { throw "Installer did not return JSON: $out" }
    return [pscustomobject]@{Code=$exit; Data=("$($json[0])" | ConvertFrom-Json)}
}
function Assert-That($condition,[string]$message) { if (!$condition) { throw $message } }
try {
    $workspace=Join-Path $fixture 'Workspace'; [void][IO.Directory]::CreateDirectory($workspace)
    $first=Run-Install $workspace $archive $hash
    Assert-That ($first.Code -eq 0 -and $first.Data.status -eq 'installed' -and $first.Data.clientDiscovery -eq 'not-verified' -and $first.Data.playtest -eq 'not-verified') ('First installation failed or misreported discovery: '+($first.Data | ConvertTo-Json -Compress))
    $skill=Join-Path $workspace '.codebuddy/skills/playablerelay-init/SKILL.md'
    Assert-That (Test-Path -LiteralPath $skill -PathType Leaf) 'Expected project Skill was not installed.'
    $again=Run-Install $workspace $archive $hash
    Assert-That ($again.Code -eq 0 -and $again.Data.status -eq 'reused') 'Identical retry was not reused.'
    [IO.File]::AppendAllText($skill,"`nlocal customization`n")
    $before=(Get-FileHash -LiteralPath $skill).Hash
    $conflict=Run-Install $workspace $archive $hash
    Assert-That ($conflict.Code -eq 2 -and $conflict.Data.status -eq 'conflict' -and $conflict.Data.errorCode -eq 'existing_skill_differs') 'Modified Skill must be a structured conflict.'
    Assert-That ((Get-FileHash -LiteralPath $skill).Hash -eq $before) 'Modified Skill was overwritten.'
    $invalidWorkspace=Join-Path $fixture 'BadDigest'; [void][IO.Directory]::CreateDirectory($invalidWorkspace)
    $bad=Run-Install $invalidWorkspace $archive ('0'*64)
    Assert-That ($bad.Code -ne 0 -and $bad.Data.status -eq 'failed' -and !(Test-Path (Join-Path $invalidWorkspace '.codebuddy'))) 'Digest mismatch changed the workspace.'
    $occupied=Join-Path $fixture 'Occupied'; $occupiedSkill=Join-Path $occupied '.codebuddy/skills/playablerelay-init'
    [void][IO.Directory]::CreateDirectory($occupiedSkill); [IO.File]::WriteAllText((Join-Path $occupiedSkill 'SKILL.md'),'creator content')
    $conflict=Run-Install $occupied $archive $hash
    Assert-That ($conflict.Code -eq 2 -and $conflict.Data.status -eq 'conflict' -and [IO.File]::ReadAllText((Join-Path $occupiedSkill 'SKILL.md')) -eq 'creator content') 'Existing different Skill was not preserved.'
    $game=Join-Path $fixture 'Game'; [void][IO.Directory]::CreateDirectory($game)
    $descriptor=Join-Path $game 'Game.uproject'; $userFile=Join-Path $game 'creator.txt'
    [IO.File]::WriteAllText($descriptor,'{"FileVersion":3}'); [IO.File]::WriteAllText($userFile,'creator content')
    $descriptorHash=(Get-FileHash -LiteralPath $descriptor).Hash; $userHash=(Get-FileHash -LiteralPath $userFile).Hash
    $gameFirst=Run-Install $game $archive $hash; $gameAgain=Run-Install $game $archive $hash
    Assert-That ($gameFirst.Code -eq 0 -and $gameFirst.Data.status -eq 'installed' -and $gameAgain.Code -eq 0 -and $gameAgain.Data.status -eq 'reused') 'Existing project workspace could not install and reuse Skill.'
    Assert-That ((Get-FileHash -LiteralPath $descriptor).Hash -eq $descriptorHash -and (Get-FileHash -LiteralPath $userFile).Hash -eq $userHash) 'Project or creator files changed.'
    $broken=Join-Path $fixture 'broken.zip'; [IO.File]::WriteAllText($broken,'not a ZIP')
    $bad=Run-Install $invalidWorkspace $broken (Get-FileHash -LiteralPath $broken -Algorithm SHA256).Hash
    Assert-That ($bad.Code -ne 0 -and $bad.Data.status -eq 'failed' -and !(Test-Path (Join-Path $invalidWorkspace '.codebuddy/skills/playablerelay-init'))) 'Invalid archive unexpectedly installed a Skill.'
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $unsafe=Join-Path $fixture 'unsafe.zip'
    $stream=[IO.File]::Open($unsafe,[IO.FileMode]::CreateNew)
    $zip=[IO.Compression.ZipArchive]::new($stream,[IO.Compression.ZipArchiveMode]::Create,$false)
    try { [void]$zip.CreateEntry('../escape.txt') } finally { $zip.Dispose(); $stream.Dispose() }
    $bad=Run-Install $invalidWorkspace $unsafe (Get-FileHash -LiteralPath $unsafe -Algorithm SHA256).Hash
    Assert-That ($bad.Code -ne 0 -and $bad.Data.errorCode -eq 'archive_invalid' -and !(Test-Path (Join-Path $invalidWorkspace '.codebuddy/skills/playablerelay-init')) -and !(Test-Path (Join-Path $fixture 'escape.txt'))) 'Traversal archive was not rejected.'
    Write-Output 'WORKBUDDY_PROJECT_SKILL_OK new retry customization digest existing-project-preserved invalid-zip traversal'
} finally {
    $env:Path=$oldPath
    $resolved=[IO.Path]::GetFullPath($fixture)
    if ([IO.Path]::GetDirectoryName($resolved) -eq [IO.Path]::GetTempPath().TrimEnd('\','/') -and [IO.Path]::GetFileName($resolved) -match '^RelayWorkBuddy-[a-f0-9]{32}$') {
        for ($attempt=0; $attempt -lt 15; $attempt++) {
            try { Remove-Item -LiteralPath $resolved -Recurse -Force -ErrorAction Stop; break }
            catch {
                $sharing=$false
                for ($cause=$_.Exception; $cause; $cause=$cause.InnerException) { if (($cause.HResult -band 0xffff) -eq 32) { $sharing=$true; break } }
                if (!$sharing -or $attempt -eq 14) { throw }
                Start-Sleep -Seconds 1
            }
        }
    }
}
exit 0
