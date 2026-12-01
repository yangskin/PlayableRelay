# Windows PowerShell 5.1. Tool installation is independent of the project and UE.
function Get-RelayGitLock {
    $path = Join-Path (Split-Path -Parent $PSScriptRoot) 'offline/toolchain-git.lock.json'
    return (ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($path)))
}

function Add-RelayGitProcessPath([string]$Folder, [switch]$First) {
    $current = [string]$env:Path
    if (!$Folder -or ![IO.Directory]::Exists($Folder)) { return }
    if ($First) {
        $rest = @($current.Split(';') | Where-Object { $_ -and $_ -ine $Folder })
        $env:Path = (@($Folder) + $rest) -join ';'
    } elseif ($Folder -notin $current.Split(';')) { $env:Path = ($current.TrimEnd(';') + ';' + $Folder).TrimStart(';') }
}

function Enable-RelayGitPath {
    param([switch]$Refresh)
    if ($Refresh) {
        foreach ($scope in 'User','Machine') {
            $persisted = [Environment]::GetEnvironmentVariable('Path', $scope)
            foreach ($part in ([string]$persisted).Split(';')) {
                Add-RelayGitProcessPath ([Environment]::ExpandEnvironmentVariables($part.Trim('"')))
            }
        }
    }
    if (!(Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue)) {
        foreach ($key in 'HKCU:\SOFTWARE\GitForWindows','HKLM:\SOFTWARE\GitForWindows') {
            $installed = Get-ItemProperty -LiteralPath $key -Name InstallPath -ErrorAction SilentlyContinue
            if ($installed.InstallPath) { Add-RelayGitProcessPath (Join-Path $installed.InstallPath 'cmd') }
        }
        foreach ($folder in @((Join-Path $env:LOCALAPPDATA 'Programs/Git/cmd'), (Join-Path $env:ProgramFiles 'Git/cmd'))) {
            if ([IO.File]::Exists((Join-Path $folder 'git.exe'))) { Add-RelayGitProcessPath $folder }
        }
    }
    $portable = Join-Path $env:LOCALAPPDATA 'PlayableRelay/tools/git-lfs'
    if ([IO.File]::Exists((Join-Path $portable 'git-lfs.exe'))) { Add-RelayGitProcessPath $portable }
}

function Get-RelayGitVersionLine($Executable, [string[]]$Arguments, $Pattern) {
    # Windows PowerShell wraps native stderr in ErrorRecord when redirected.
    $ErrorActionPreference = 'Continue'
    $output = @(& $Executable @Arguments 2>$null)
    if ($LASTEXITCODE -eq 0) {
        foreach ($line in $output) {
            if ($line -match $Pattern) { return $Matches[1] }
        }
    }
    return $null
}

function Get-RelayGitTools {
    Enable-RelayGitPath
    $git = Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $gitVersion = $null
    $lfsVersion = $null
    if ($git) {
        $gitVersion = Get-RelayGitVersionLine $git.Source @('--version') '^git version ([0-9]\S*)'
        if ($gitVersion) {
            $lfsVersion = Get-RelayGitVersionLine $git.Source @('-C',$env:SystemRoot,'lfs','version') '^git-lfs/([0-9]\S*)'
        }
    }
    $missing = @()
    $plan = @()
    if (!$gitVersion -or !$lfsVersion) { $lock = Get-RelayGitLock }
    if (!$gitVersion) {
        $missing += 'git'
        $plan += "Install Git for Windows $($lock.git.version) silently in the current user's Programs\Git directory from $($lock.git.url) or offline file $($lock.git.file). Recheck the bundled Git LFS."
    }
    if (!$lfsVersion) {
        $missing += 'git-lfs'
        $plan += "If Git LFS is still missing, install user-local Git LFS $($lock.lfs.version) from $($lock.lfs.url) or offline file $($lock.lfs.file)."
    }
    [pscustomobject]@{
        Ready = [bool]($gitVersion -and $lfsVersion)
        RestartRequired = $false
        Git = if ($gitVersion) { $git.Source } else { $null }
        GitVersion = $gitVersion
        Lfs = if ($lfsVersion) { 'git lfs' } else { $null }
        LfsVersion = $lfsVersion
        Missing = $missing
        Plan = $plan
    }
}

function Get-RelayGitDistribution($Component, $Directory, [switch]$Offline) {
    $path = Join-Path $Directory $Component.file
    if (![IO.File]::Exists($path)) {
        if ($Offline) { throw "Missing offline installer: $path. Copy it from $($Component.url) and retry." }
        Write-Host "DOWNLOAD $($Component.url)"
        $fetcher = Join-Path (Split-Path -Parent $PSScriptRoot) 'offline/fetch-release.ps1'
        & $fetcher -Uri $Component.url -Destination $path -Sha256 $Component.sha256 | Out-Host
    }
    $digest = (Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash
    if ($digest -ne $Component.sha256) { throw "SHA256 mismatch: $path. Replace this file from $($Component.url) and retry." }
    return [IO.Path]::GetFullPath($path)
}

function Install-RelayPortableLfs($Archive, $Version) {
    $parent = Join-Path $env:LOCALAPPDATA 'PlayableRelay/tools'
    $dest = Join-Path $parent 'git-lfs'
    if ([IO.Directory]::Exists($dest)) {
        throw "An existing portable installation at $dest is unusable. Inspect it and retry."
    }
    [IO.Directory]::CreateDirectory($parent) | Out-Null
    $stage = Join-Path $parent ('.git-lfs-' + [guid]::NewGuid().ToString('N'))
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($Archive, $stage)
        $payload = Join-Path $stage ('git-lfs-' + $Version)
        if (![IO.File]::Exists((Join-Path $payload 'git-lfs.exe'))) { throw "Missing git-lfs.exe in $Archive." }
        if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($payload)) -ne $stage) { throw 'Invalid Git LFS package path.' }
        [IO.Directory]::Move($payload, $dest)
    } finally {
        if ([IO.Directory]::Exists($stage) -and [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($stage)) -eq $parent) {
            Remove-Item -LiteralPath $stage -Recurse -Force
        }
    }
}

function Install-RelayGitTools {
    [CmdletBinding()]
    param([switch]$PlanOnly, [switch]$Offline, [string]$InstallerDirectory)
    $state = Get-RelayGitTools
    if ($state.Ready -or $PlanOnly) { return $state }
    $arch = $env:PROCESSOR_ARCHITEW6432
    if (!$arch) { $arch = $env:PROCESSOR_ARCHITECTURE }
    if ($arch -ne 'AMD64') { throw "This release bundles Windows x64 installer metadata. Detected $arch." }
    if (!$InstallerDirectory) { $InstallerDirectory = Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
    $cache = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($InstallerDirectory)
    $lock = Get-RelayGitLock
    $local = [IO.Directory]::CreateDirectory((Join-Path $env:LOCALAPPDATA 'PlayableRelay')).FullName
    try {
        $lease = [IO.FileStream]::new((Join-Path $local 'git-setup.lock'), [IO.FileMode]::OpenOrCreate,
            [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 4096, [IO.FileOptions]::DeleteOnClose)
    } catch { throw "Cannot lock Git setup under $local. Let an active setup finish, then rerun setup. $($_.Exception.Message)" }
    try {
        $state = Get-RelayGitTools
        if (!$state.Git) {
            $installer = Get-RelayGitDistribution $lock.git $cache -Offline:$Offline
            $target = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Programs/Git'))
            $logs = [IO.Directory]::CreateDirectory((Join-Path $local 'logs')).FullName
            $log = Join-Path $logs ('git-setup-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8) + '.log')
            # Start-Process joins ArgumentList into one Windows command line.
            # Keep Inno's two path values quoted when a user profile contains spaces.
            $arguments = @('/CURRENTUSER','/VERYSILENT','/SUPPRESSMSGBOXES','/SP-','/NORESTART',
                '/NOCLOSEAPPLICATIONS','/NORESTARTAPPLICATIONS','/RESTARTEXITCODE=3010','/COMPONENTS=gitlfs',
                '/o:PathOption=Cmd',('/DIR="' + $target + '"'),('/LOG="' + $log + '"'))
            Write-Host "INSTALL Git for Windows $($lock.git.version) scope=current-user directory=$target log=$log"
            try {
                $process = Start-Process -FilePath $installer -ArgumentList $arguments -WorkingDirectory $env:SystemRoot -WindowStyle Hidden -Wait -PassThru -ErrorAction Stop
            } catch {
                $reason = $_.Exception.Message
                if (![IO.File]::Exists($log)) { [IO.File]::WriteAllText($log, "Could not start $installer. $reason") }
                throw "Could not start Git setup. See $log. $reason"
            }
            if (![IO.File]::Exists($log)) {
                [IO.File]::WriteAllText($log, "Git installer exited $($process.ExitCode) before writing its native log. Installer: $installer")
            }
            if ($process.ExitCode -in 3010,1641) {
                $state.RestartRequired = $true
                $state.Ready = $false
                Write-Host "RESTART_REQUIRED Save your work, restart Windows, then rerun setup. log=$log"
                return $state
            }
            if ($process.ExitCode -ne 0) { throw "Git setup exited with code $($process.ExitCode). See $log and rerun setup." }
            $bin = Join-Path $target 'cmd'
            if (![IO.File]::Exists((Join-Path $bin 'git.exe'))) { throw "Git setup finished without writing $bin\git.exe. See $log and rerun setup." }
            Add-RelayGitProcessPath $bin -First
            $state = Get-RelayGitTools
            if (!$state.Git) { throw "Git setup finished but git --version failed. See $log and rerun setup." }
        }
        if (!$state.Lfs) {
            $archive = Get-RelayGitDistribution $lock.lfs $cache -Offline:$Offline
            Install-RelayPortableLfs $archive $lock.lfs.version
            Enable-RelayGitPath
            $state = Get-RelayGitTools
            if (!$state.Ready) { throw 'Git LFS was extracted but git lfs version failed. Check the selected Git installation and retry.' }
        }
    } finally { $lease.Dispose() }
    return $state
}
