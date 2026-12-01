# Exercise exactly the artifact an agent receives, outside a checkout and without a tool PATH.
[CmdletBinding()]
param([Parameter(Mandatory)][string] $Archive)
$ErrorActionPreference = 'Stop'
$zip = (Get-Item -LiteralPath $Archive).FullName
$expected = (Get-Content -LiteralPath ($zip + '.sha256') -Raw).Trim().Split(' ')[0]
if ((Get-FileHash -LiteralPath $zip).Hash -ne $expected) { throw 'Skill archive checksum mismatch.' }
$temp = [IO.DirectoryInfo][IO.Path]::GetTempPath()
$work = $temp.CreateSubdirectory('PlayableRelay-init-' + [guid]::NewGuid().ToString('N')).FullName
$initialPath = $env:Path
$initialModules = $env:PSModulePath
$initialLocal = $env:LOCALAPPDATA
Push-Location -LiteralPath $work
try {
    Expand-Archive -LiteralPath $zip -DestinationPath 'installed skills'
    $skill = Join-Path $work 'installed skills/playablerelay-init'
    $instruction = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $skill 'SKILL.md')
    if ($instruction -notmatch 'name: playablerelay-init' -or $instruction -notmatch 'scripts/initialize.ps1') { throw 'Skill entry point missing.' }
    $env:LOCALAPPDATA = [IO.Directory]::CreateDirectory((Join-Path $work 'clean profile')).FullName
    $env:Path = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"
    if (Get-Command uv.exe,python.exe,git.exe -ErrorAction SilentlyContinue) { throw 'Cold PATH still contains a development tool.' }
    $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $env:PSModulePath = Join-Path $work 'host modules'
    $result = (& $ps -NoProfile -ExecutionPolicy Bypass -File (Join-Path $skill 'scripts/initialize.ps1') -PlanOnly | Out-String)
    if ($LASTEXITCODE -or $result -notmatch '(?m)^PLAN_ONLY' -or $result -notmatch '(?m)^GITEA_PLAN' -or
        $result -notmatch '(?m)^PYTHON_PLAN (prepare|reuse)' -or $result -notmatch '(?m)^UV_PLAN (prepare|reuse)') {
        throw "Standalone skill did not plan Git hosting/toolchain setup. $result"
    }
    if (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA 'PlayableRelay')) { throw 'A read-only plan created runtime or service state.' }
    Write-Output "INIT_SKILL_OK digest=$expected coldPath=true planOnly=true"
} finally {
    $env:Path = $initialPath
    $env:PSModulePath = $initialModules
    $env:LOCALAPPDATA = $initialLocal
    Pop-Location
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($work)) -eq $temp.FullName.TrimEnd('\') -and
        [IO.Path]::GetFileName($work) -match '^PlayableRelay-init-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $work -Recurse -Force
    }
}
