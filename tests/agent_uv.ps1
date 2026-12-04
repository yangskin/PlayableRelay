# Run using official uv + Python archives in -InstallerDirectory. No system installs.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$InstallerDirectory, [string]$PackageRoot, [string]$ExternalPython)
$ErrorActionPreference = 'Stop'
if (!$PackageRoot) { $PackageRoot = Split-Path -Parent $PSScriptRoot }
$PackageRoot = (Resolve-Path -LiteralPath $PackageRoot).Path
$materials = (Resolve-Path -LiteralPath $InstallerDirectory).Path
if ($ExternalPython) { $ExternalPython = (Resolve-Path -LiteralPath $ExternalPython).Path }
$parent = [IO.Path]::GetTempPath().TrimEnd('\')
$temp = Join-Path $parent ('RelayAgentUv-' + [guid]::NewGuid().ToString('N'))
$pkg = Join-Path $temp 'Release & Skill'
$user = Join-Path $temp 'private user'
$caller = Join-Path $temp 'empty caller'
$powershell = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$localBefore = $env:LOCALAPPDATA
$pathBefore = $env:Path
$receiptBefore = $env:RELAY_TEST_RECEIPT
$statusBefore = $env:RELAY_TEST_EXIT
$receipts = Join-Path $temp 'result.json'
[IO.Directory]::CreateDirectory($caller) | Out-Null
[IO.Directory]::CreateDirectory((Join-Path $pkg 'scripts')) | Out-Null
Copy-Item -LiteralPath (Join-Path $PackageRoot 'offline') -Destination $pkg -Recurse
Copy-Item -LiteralPath (Join-Path $PackageRoot 'scripts/remove-environment.ps1') -Destination (Join-Path $pkg 'scripts')
$stub = @'
param([string]$Action, [switch]$PlanOnly, [switch]$Offline, [switch]$WithLocalService,
      [string]$Project, [string]$EngineRoot, [string]$InstallerDirectory)
$record = @{ action=$Action; offline=$Offline.IsPresent; plan=$PlanOnly.IsPresent; gitea=$WithLocalService.IsPresent
    project=$Project; engine=$EngineRoot; cache=$InstallerDirectory; cwd=(Get-Location).Path }
[IO.File]::WriteAllText($env:RELAY_TEST_RECEIPT, (ConvertTo-Json $record))
exit ([int]$env:RELAY_TEST_EXIT)
'@
[IO.File]::WriteAllText((Join-Path $pkg 'scripts/deploy.ps1'),$stub)
$entry = Join-Path $pkg 'offline/agent-setup.ps1'
function Check($Ok, $Label) { if (!$Ok) { throw "FAIL $Label" } }
Push-Location -LiteralPath $caller
try {
    $env:RELAY_TEST_RECEIPT = $receipts
    $env:RELAY_TEST_EXIT = '0'
    $env:LOCALAPPDATA = $user
    $unusable = Join-Path $temp 'unusable PATH'
    [IO.Directory]::CreateDirectory($unusable) | Out-Null
    [IO.File]::WriteAllText((Join-Path $unusable 'uv.exe'), 'not an executable')
    [IO.File]::WriteAllBytes((Join-Path $unusable 'python.exe'), [byte[]]@())
    $env:Path = "$unusable;$env:SystemRoot\System32;$env:SystemRoot"
    $argsPS = @('-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',$entry)
    $plan = & $powershell @argsPS -PlanOnly -Offline -InstallerDirectory $materials
    $plan | Out-Host
    Check ($LASTEXITCODE -eq 0 -and !(Test-Path -LiteralPath $user)) 'clean plan creates no runtime'
    $uvLock = Get-Content -Raw -LiteralPath (Join-Path $pkg 'offline/uv.lock.json') | ConvertFrom-Json
    $pyLock = (Get-Content -Raw -LiteralPath (Join-Path $pkg 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive
    Check (($plan -like "UV_PLAN prepare version=$($uvLock.version) *") -and
        (($plan -like "PYTHON_PLAN prepare version=$($pyLock.version) *") -or ($plan -match '^PYTHON_PLAN reuse version=3\.\d+\.\d+ '))) 'plan reports uv and Python states with versions'
    $record = ConvertFrom-Json ([IO.File]::ReadAllText($receipts))
    Check ($record.action -eq 'setup' -and $record.gitea -and $record.plan -and $record.offline) 'plan forwards Gitea and offline options'
    $missing = Join-Path $temp 'missing cache'
    $ErrorActionPreference = 'Continue'
    $errors = & $powershell @argsPS -Offline -InstallerDirectory $missing 2>&1
    $ErrorActionPreference = 'Stop'
    Check ($LASTEXITCODE -ne 0 -and "$errors" -like '*uv-x86_64-pc-windows-msvc.zip*') 'missing offline archive named'
    [IO.Directory]::CreateDirectory($missing) | Out-Null
    $badZip = Join-Path $missing 'uv-x86_64-pc-windows-msvc.zip'
    [IO.File]::WriteAllText($badZip, 'corrupt cached archive')
    $ErrorActionPreference = 'Continue'
    $errors = & $powershell @argsPS -Offline -InstallerDirectory $missing 2>&1
    $ErrorActionPreference = 'Stop'
    Check ($LASTEXITCODE -ne 0 -and "$errors" -like '*SHA256 mismatch*') 'bad archive refused before extraction'
    [IO.File]::Delete($badZip)
    $env:RELAY_TEST_EXIT = '3010'
    $dummy = Join-Path $caller 'Project & 100% valid'
    $logs = & $powershell @argsPS -Offline -InstallerDirectory $materials -Project $dummy -EngineRoot $dummy
    $logs | Out-Host
    Check ($LASTEXITCODE -eq 3010 -and ($logs -match '^UV_READY ') -and ($logs -match '^AGENT_SETUP ')) 'real uv and full-width exit code'
    $usedPython = ($logs | Where-Object { $_ -match '^PYTHON_(READY|REUSED) executable=' } | Select-Object -Last 1) -replace '^PYTHON_(READY|REUSED) executable=',''
    Check ([IO.File]::Exists($usedPython)) 'interpreter path reported'
    $record = ConvertFrom-Json ([IO.File]::ReadAllText($receipts))
    Check ($record.project -eq $dummy -and $record.engine -eq $dummy -and $record.cache -eq $materials -and
        $record.cwd -eq $caller -and $record.gitea -and !$record.plan -and $record.offline) 'absolute entry with metacharacters and caller cwd'
    $env:RELAY_TEST_EXIT = '37'
    $logs = & $powershell @argsPS -Offline -InstallerDirectory $missing
    Check ($LASTEXITCODE -eq 37 -and ($logs -match '^UV_REUSED ') -and ($logs -match '^AGENT_SETUP ')) 'cache-free reuse and child failure propagation'
    $uv = Get-ChildItem -LiteralPath (Join-Path $user 'PlayableRelay/runtimes') -Recurse -Filter 'uv.exe' -File | Select-Object -First 1
    $external = Join-Path $temp 'external tools with spaces'
    [IO.Directory]::CreateDirectory($external) | Out-Null
    [IO.File]::Copy($uv.FullName, (Join-Path $external 'uv.exe'))
    $env:LOCALAPPDATA = Join-Path $temp 'second user'
    if ($ExternalPython) { $usedPython = $ExternalPython }
    $env:Path = "$external;$([IO.Path]::GetDirectoryName($usedPython));$env:Path"
    $externalVersion = (& $usedPython -I -B (Join-Path $pkg 'offline/agent-setup.py') --probe-runtime) -replace '^AGENT_PYTHON_OK ',''
    $env:RELAY_TEST_EXIT = '0'
    $plan = & $powershell @argsPS -PlanOnly -Offline -InstallerDirectory $missing
    $plan | Out-Host
    Check ($LASTEXITCODE -eq 0 -and ($plan -like "UV_PLAN reuse version=$($uvLock.version) *") -and
        ($plan -contains "PYTHON_PLAN reuse version=$externalVersion executable=$usedPython") -and
        !(Test-Path -LiteralPath $env:LOCALAPPDATA)) 'external plan reports exact reused versions without writes'
    $env:RELAY_TEST_EXIT = '37'
    $logs = & $powershell @argsPS -Offline -InstallerDirectory $missing
    Check ($LASTEXITCODE -eq 37 -and ($logs -contains "UV_REUSED executable=$(Join-Path $external 'uv.exe')") -and
        ($logs -contains "PYTHON_REUSED executable=$usedPython")) 'external uv and Python with spaces reused without archives'
    Write-Output "PASS plan, missing boot archive, offline uv bootstrap, external uv/Python reuse, scope and child exit codes. $($logs -match '^AGENT_SETUP ')"
} finally {
    Pop-Location
    $env:Path = $pathBefore
    $env:LOCALAPPDATA = $localBefore
    $env:RELAY_TEST_RECEIPT = $receiptBefore
    $env:RELAY_TEST_EXIT = $statusBefore
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($temp)) -eq $parent -and
        [IO.Path]::GetFileName($temp) -like 'RelayAgentUv-*') {
        Remove-Item -LiteralPath $temp -Recurse -Force
    }
}
# The final test deliberately returns 37. Publish success to callers only after cleanup.
exit 0
