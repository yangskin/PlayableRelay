# Bootstrap the dependency-free uv tool using only Windows PowerShell 5.1.
[CmdletBinding()]
param([switch]$Offline, [switch]$PlanOnly, [string]$InstallerDirectory,
      [string]$Project, [string]$EngineRoot)
$ErrorActionPreference = 'Stop'
$tool = Join-Path $PSScriptRoot 'agent-setup.py'
$root = Split-Path -Parent $PSScriptRoot

function Test-RelayPublisher($Exe, [string[]]$Publishers) {
    $signature = Get-AuthenticodeSignature -LiteralPath $Exe
    if ($signature.Status -ne 'Valid') { return $false }
    $signer = $signature.SignerCertificate.GetNameInfo(
        [Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false)
    return $signer -in $Publishers
}

function Test-RelayNativeFile($Exe) {
    # Skip zero-length App Execution Aliases (notably the Store python.exe stub).
    return ($Exe -and [IO.File]::Exists($Exe) -and (Get-Item -LiteralPath $Exe).Length -gt 0)
}

function Find-RelayAgentPython($Lock) {
    $managed = Join-Path $env:LOCALAPPDATA ("PlayableRelay/runtimes/python-" + $Lock.version + "/python.exe")
    $candidates = @($managed)
    $candidates += @(Get-Command -Name python.exe,python3.exe -All -CommandType Application -ErrorAction SilentlyContinue | ForEach-Object Source)
    foreach ($hive in 'HKCU:\SOFTWARE\Python\PythonCore', 'HKLM:\SOFTWARE\Python\PythonCore') {
        foreach ($key in (Get-ChildItem -LiteralPath $hive -ErrorAction SilentlyContinue)) {
            $item = Get-ItemProperty -LiteralPath (Join-Path $key.PSPath 'InstallPath') -ErrorAction SilentlyContinue
            if ($item.ExecutablePath) { $candidates += $item.ExecutablePath }
        }
    }
    foreach ($exe in ($candidates | Select-Object -Unique)) {
        if (!(Test-RelayNativeFile $exe)) { continue }
        if ((Get-FileHash -LiteralPath $exe).Hash -ne $Lock.executable_sha256 -and
            !(Test-RelayPublisher $exe @('Python Software Foundation'))) { continue }
        $probe = & $exe -I -B $tool '--probe-runtime'
        if ($LASTEXITCODE -eq 0 -and $probe -match '^AGENT_PYTHON_OK (\S+)$') {
            return [pscustomobject]@{ Action = 'reuse'; Version = $Matches[1]; Exe = $exe }
        }
    }
    return [pscustomobject]@{ Action = 'prepare'; Version = $Lock.version; Exe = $managed }
}

function Install-RelayAgentUv($Lock, $Target) {
    $cache = $InstallerDirectory
    if (!$cache) { $cache = Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
    $archive = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath((Join-Path $cache $Lock.filename))
    if (![IO.File]::Exists($archive)) {
        if ($Offline) { throw "Missing offline file: $archive. Obtain $($Lock.url) and verify SHA256 $($Lock.sha256)." }
        & (Join-Path $PSScriptRoot 'fetch-release.ps1') -Uri $Lock.url -Sha256 $Lock.sha256 -Destination $archive | Out-Host
    }
    if ((Get-FileHash -LiteralPath $archive).Hash -ne $Lock.sha256) { throw "SHA256 mismatch: $archive" }
    $dest = [IO.Path]::GetDirectoryName($Target)
    $parent = [IO.Path]::GetDirectoryName($dest)
    $stage = Join-Path $parent ('.relay-uv-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($stage) | Out-Null
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [IO.Compression.ZipFile]::OpenRead($archive)
        try {
            $entry = $zip.GetEntry('uv.exe')
            if (!$entry) { throw "Missing uv.exe in $archive" }
            $stagedExe = Join-Path $stage 'uv.exe'
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $stagedExe)
        } finally { $zip.Dispose() }
        if ((Get-FileHash -LiteralPath $stagedExe).Hash -ne $Lock.executable_sha256) { throw "SHA256 mismatch: uv.exe in $archive" }
        try { [IO.Directory]::Move($stage, $dest) }
        catch [IO.IOException] {
            if (![IO.File]::Exists($Target) -or (Get-FileHash -LiteralPath $Target).Hash -ne $Lock.executable_sha256) { throw }
        }
    } finally {
        if ([IO.Directory]::Exists($stage) -and [IO.Directory]::GetParent([IO.Path]::GetFullPath($stage)).FullName -eq $parent) {
            [IO.Directory]::Delete($stage, $true)
        }
    }
    Write-Host "UV_READY executable=$Target"
    return $Target
}

function Find-RelayAgentUv($Lock) {
    $managed = Join-Path $env:LOCALAPPDATA ("PlayableRelay/runtimes/uv-" + $Lock.version + "/uv.exe")
    if ([IO.File]::Exists($managed)) {
        if ((Get-FileHash -LiteralPath $managed).Hash -ne $lock.executable_sha256) { throw "SHA256 mismatch: $managed" }
        return [pscustomobject]@{ Action = 'reuse'; Version = $Lock.version; Exe = $managed }
    }
    foreach ($candidate in (Get-Command -Name uv.exe -All -CommandType Application -ErrorAction SilentlyContinue)) {
        $exe = $candidate.Source
        if (!(Test-RelayNativeFile $exe)) { continue }
        if ((Get-FileHash -LiteralPath $exe).Hash -ne $lock.executable_sha256 -and
            !(Test-RelayPublisher $exe @('Astral Software, Inc.','Astral Software Inc.','OpenAI OpCo, LLC'))) { continue }
        $version = & $exe --version
        if ($LASTEXITCODE -ne 0 -or $version -notmatch '^uv (\d+\.\d+\.\S+)') { continue }
        $detected = $Matches[1]
        $usage = (& $exe run --help) -join ' '
        $missing = @(@('--no-config','--offline','--no-python-downloads','--no-project','--no-cache') |
            Where-Object { !$usage.Contains($_) })
        if ($LASTEXITCODE -or $missing.Count) { continue }
        return [pscustomobject]@{ Action = 'reuse'; Version = $detected; Exe = $exe }
    }
    return [pscustomobject]@{ Action = 'prepare'; Version = $Lock.version; Exe = $managed }
}

try {
    $uvLock = Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'uv.lock.json') | ConvertFrom-Json
    $pyLock = (Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'tool-python.lock.json') | ConvertFrom-Json).standalone_archive
    $uv = Find-RelayAgentUv $uvLock
    $python = Find-RelayAgentPython $pyLock
    $options = @()
    if ($Offline) { $options += '--offline' }
    foreach ($item in @(@('installer-directory',$InstallerDirectory),@('engine-root',$EngineRoot),@('project',$Project))) {
        if ($item[1]) { $options += "--$($item[0])=$($item[1])" }
    }
    if ($PlanOnly) {
        Write-Output "UV_PLAN $($uv.Action) version=$($uv.Version) executable=$($uv.Exe)"
        Write-Output "PYTHON_PLAN $($python.Action) version=$($python.Version) executable=$($python.Exe)"
        $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
        $planArgs = @('setup','-PlanOnly','-WithLocalService')
        foreach ($name in 'InstallerDirectory','EngineRoot','Project') {
            if ($PSBoundParameters[$name]) { $planArgs += @("-$name",$PSBoundParameters[$name]) }
        }
        if ($Offline) { $planArgs += '-Offline' }
        & $ps -NoLogo -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'scripts/deploy.ps1') @planArgs
        exit $LASTEXITCODE
    }
    if ($uv.Action -eq 'reuse') { Write-Host "UV_REUSED executable=$($uv.Exe)" }
    else { $null = Install-RelayAgentUv $uvLock $uv.Exe }
    if ($python.Action -eq 'reuse') { Write-Host "PYTHON_REUSED executable=$($python.Exe)" }
    else { & (Join-Path $PSScriptRoot 'prepare-tool-python.ps1') -Offline:$Offline -InstallerDirectory $InstallerDirectory | Out-Host }
    & $uv.Exe run --offline --no-project --no-config --no-python-downloads --no-cache --python $python.Exe -- $python.Exe -I -B $tool @options
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine("ERROR " + $_.Exception.Message)
    exit 1
}
