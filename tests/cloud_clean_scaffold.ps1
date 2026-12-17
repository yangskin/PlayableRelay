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
    # The candidate release URL does not exist yet. Exercise the same pinned
    # offline fallback on Server Core. Published runs use only the skill ZIP.
    $pin=Get-Content (Join-Path $client 'playablerelay-start/init-release.json') -Raw | ConvertFrom-Json
    $zip=Join-Path (Split-Path $Archive -Parent) $pin.archive
    if ((Get-FileHash $zip).Hash -ine $pin.sha256) { throw 'Wrong offline initialization ZIP' }
    Copy-Item -LiteralPath $zip -Destination (Join-Path $client 'playablerelay-start')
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
Write-Output 'CLEAN_WINDOWS_SCAFFOLD_OK'
