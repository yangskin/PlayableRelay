# Runs inside a disposable Windows Server Core container with read-only test inputs.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Archive,[Parameter(Mandatory)][string]$Evidence,
    [string]$PublicInstaller,[string]$CatalogArchive)
$ErrorActionPreference='Stop'
$tools=@('git.exe','git-lfs.exe','cl.exe','uv.exe','python.exe','gitea.exe','vswhere.exe')
$existing=@(Get-Command -Name $tools -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object Source)
$footprints=@(
    (Join-Path $env:ProgramFiles 'Git'),
    (Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'),
    (Join-Path ${env:ProgramFiles(x86)} 'Windows Kits/10/Include'),
    (Join-Path $env:LOCALAPPDATA 'PlayableRelay')
) | Where-Object {Test-Path -LiteralPath $_}
@{os=[Environment]::OSVersion.VersionString;tools=$existing;footprints=@($footprints);archive=(Get-FileHash $Archive).Hash} |
    ConvertTo-Json | Set-Content (Join-Path $Evidence 'before.json')
if ($existing.Count -or @($footprints).Count) {throw 'The container already contains development dependencies.'}
$client='C:\relay-test\client'
Expand-Archive -LiteralPath $Archive -DestinationPath $client
if ($CatalogArchive) {
    # Require a cold first plan from the skill alone, including on pre-XZ Windows.
    $pin=Get-Content (Join-Path $client 'playablerelay-start/init-release.json') -Raw | ConvertFrom-Json
    if ((Test-Path (Join-Path $client "playablerelay-start/$($pin.archive)")) -or
        (Test-Path (Join-Path $env:LOCALAPPDATA "PlayableRelay/downloads/$($pin.archive)"))) {
        throw 'Unexpected cached or side-by-side ZIP before first plan.'
    }
    $env:PLAYABLERELAY_OFFLINE='1'
}
$entry=Join-Path $client 'playablerelay-start/scripts/start-project.ps1'
$game='C:\relay-test\Game'
$ps=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
foreach($action in 'plan-project','provision-project'){
    $receipt=Join-Path $Evidence ($action+'.json')
    if ($PublicInstaller -and $action -eq 'provision-project') {
        $env:PLAYABLERELAY_OFFLINE=$null
        # For a candidate, the launcher verifies the mounted catalog against its embedded digest.
        # The default published run acquires the catalog anonymously inside the container.
        $catalogArgs = @()
        if ($CatalogArchive) { $catalogArgs = @('-Archive', $CatalogArchive) }
        $output = & $ps -NoProfile -ExecutionPolicy Bypass -File $PublicInstaller -Mode Deploy -ProjectDirectory $game @catalogArgs
        $code = $LASTEXITCODE
        $output | Set-Content -LiteralPath $receipt -Encoding UTF8
    } else {
        & $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action $action -ProjectDirectory $game -SddSpace 'Design/SDD' -ReportPath $receipt
        $code=$LASTEXITCODE
    }
    $result=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
    if ($action -eq 'plan-project') {
        if ($code -ne 0 -or $result.status -ne 'planned' -or (Test-Path $game)){throw 'First plan failed or created project files.'}
    } else {
        if ($result.log -and (Test-Path $result.log)) {Copy-Item -LiteralPath $result.log -Destination (Join-Path $Evidence 'provision.log')}
        if ($code -ne 2 -or $result.status -ne 'engine-required' -or $result.problem.code -ne 'engine_required'){
            throw "Cold provisioning stopped at $($result.stage) with $($result.status): $($result.error)"
        }
        foreach ($check in 'environment','project','sdd','skills','memory','gitService') {
            if ($result.checks.$check -ne 'passed') {throw "Missing cold dependency or project check: $check"}
        }
    }
}
# Exercise real automatic installation even on newer hosts that ship an XZ-capable tar.
# Use a disposable copy of the reader. Never move or patch the Windows executable.
$scripts = Split-Path $entry -Parent
$skill = Split-Path $scripts -Parent
$pin = Get-Content (Join-Path $skill 'init-release.json') -Raw | ConvertFrom-Json
$reader = Join-Path $scripts 'no-tar.ps1'
$original = [IO.File]::ReadAllText((Join-Path $scripts 'acquire.ps1'))
if (!$original.Contains('System32/tar.exe')) { throw 'Check the system tar fixture.' }
[IO.File]::WriteAllText($reader, $original.Replace('System32/tar.exe','System32/no-reader.exe'))
$env:LOCALAPPDATA = 'C:\relay-test\xz-profile'
$env:PLAYABLERELAY_OFFLINE = $null
$exe = Join-Path $env:LOCALAPPDATA 'PlayableRelay/runtimes/xz-5.8.5/xz.exe'
foreach ($attempt in 'install','reuse') {
    if ($attempt -eq 'reuse') { $env:PLAYABLERELAY_OFFLINE = '1' }
    $parent = "C:\relay-test\xz-$attempt"
    & $ps -NoProfile -ExecutionPolicy Bypass -File $reader -Archive (Join-Path $skill 'assets/init.tar.xz') -Destination "$parent\i" -InstallXz
    if ($LASTEXITCODE -or (Get-FileHash "$parent\xz-init.zip").Hash -ine $pin.sha256) { throw "XZ $attempt did not restore the original init ZIP." }
    $current = Get-Item -LiteralPath $exe
    if ($attempt -eq 'reuse' -and $current.LastWriteTimeUtc -ne $installed) { throw 'XZ was reinstalled.' }
    $installed = $current.LastWriteTimeUtc
}
Write-Output "XZ_AUTO_INSTALL_AND_REUSE_OK sha256=$((Get-FileHash $exe).Hash)"
Write-Output 'CLEAN_WINDOWS_SCAFFOLD_OK'
