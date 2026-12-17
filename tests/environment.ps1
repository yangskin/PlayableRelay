# Run the environment-only release workflow under ordinary Windows PowerShell.
[CmdletBinding(DefaultParameterSetName='Regression')]
param(
    [Parameter(Mandatory)][string] $Archive,
    [Parameter(Mandatory,ParameterSetName='FirstInstall')][switch] $Provision,
    [Parameter(Mandatory,ParameterSetName='FirstInstall')][string] $EvidenceDirectory,
    [Parameter(ParameterSetName='FirstInstall')][switch] $Offline,
    [Parameter(ParameterSetName='FirstInstall')][string] $InstallerDirectory
)
$ErrorActionPreference = 'Stop'
$archiveFile = (Get-Item -LiteralPath $Archive).FullName
$sha = (Get-FileHash -Algorithm SHA256 -LiteralPath $archiveFile).Hash
$sidecar = (Get-Content -LiteralPath ($archiveFile + '.sha256') -Raw).Trim().Split(' ')[0]
if ($sidecar -ine $sha) { throw "Archive hash disagrees with release sidecar: $archiveFile" }

$work = Join-Path ([IO.Path]::GetTempPath()) ('PlayableRelay-environment-' + [guid]::NewGuid().ToString('N').Substring(0,12))
$bundle = Join-Path $work 'extracted release'
$entry = Join-Path $bundle 'relay.cmd'
$game = Join-Path $work 'First local game'
$logDir = $work
if ($Provision) {
    # Each invocation has its own log, including the one interrupted by a restart.
    $evidenceRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
    $machineRuns = Join-Path (Join-Path $evidenceRoot $env:COMPUTERNAME) $sha
    $attempt = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [guid]::NewGuid().ToString('N').Substring(0,8)
    $logDir = [IO.Directory]::CreateDirectory((Join-Path $machineRuns $attempt)).FullName
}
$reportPath = Join-Path $logDir 'environment.json'
$report = [ordered]@{ archive=$archiveFile; sha256=$sha; workspace=$work; steps=[ordered]@{} }
$oldPath = $env:Path
$oldEngine = $env:UE_5_9_ROOT
$invalidEngine = Join-Path $work 'no engine installed'
$null = [IO.Directory]::CreateDirectory($work)
for ($parent = [IO.DirectoryInfo]$work; $parent; $parent = $parent.Parent) {
    foreach ($marker in '.git','.svn','.p4config','p4config.txt') {
        if (Test-Path -LiteralPath (Join-Path $parent.FullName $marker)) {
            throw "Use a temporary directory outside any versioned workspace: $($parent.FullName)"
        }
    }
}
Expand-Archive -LiteralPath $archiveFile -DestinationPath $bundle

function Run-Relay([string] $Name,[string[]] $Arguments) {
    $ErrorActionPreference = 'Continue'
    $log = Join-Path $logDir ($Name + '.log')
    $writer = [IO.StreamWriter]::new($log,$false,[Text.UTF8Encoding]::new($false))
    $writer.AutoFlush = $true
    try {
        $lines = @(& $entry @Arguments 2>&1 | ForEach-Object {
            $writer.WriteLine("$_")
            if ($Provision -and $Name -eq 'setup-install') { Write-Host "$_" }
            "$_"
        })
        $code = $LASTEXITCODE
    } finally { $writer.Dispose() }
    $report.steps[$Name] = [ordered]@{ exitCode=$code; log=$log }
    Write-Host "$Name exit=$code log=$log"
    [pscustomobject]@{ Code=$code; Text=($lines -join "`n") }
}
function Require-Exit($Result,[int] $Expected,[string] $Name) {
    if ($Result.Code -ne $Expected) { throw "$Name exited $($Result.Code), expected $Expected. $($Result.Text)" }
}
function Require-Output($Result,[string] $Pattern,[string] $Name) {
    if ($Result.Text -notmatch $Pattern) { throw "$Name missing '$Pattern'. $($Result.Text)" }
}
function Git([string[]] $Arguments) {
    $lines = @(& git.exe -C $game @Arguments)
    if ($LASTEXITCODE -ne 0) { throw "git $($Arguments[0]) exited $LASTEXITCODE" }
    $lines
}
function Get-InstallSnapshot {
    # Record the observable install state while the read-only plan is running.
    $apps = foreach ($root in 'HKLM:/SOFTWARE/Microsoft/Windows/CurrentVersion/Uninstall',
                              'HKLM:/SOFTWARE/WOW6432Node/Microsoft/Windows/CurrentVersion/Uninstall',
                              'HKCU:/SOFTWARE/Microsoft/Windows/CurrentVersion/Uninstall') {
        if (Test-Path -LiteralPath $root) {
            Get-ItemProperty -Path "$root/*" -ErrorAction SilentlyContinue |
                Where-Object { $_.DisplayName -match '^(Git|Microsoft Visual Studio|Visual Studio|Windows Software Development Kit|Windows SDK)' } |
                ForEach-Object { "$root/$($_.PSChildName) $($_.DisplayVersion)" }
        }
    }
    $configFiles = @(Join-Path $env:USERPROFILE '.gitconfig') + @(Join-Path $env:USERPROFILE '.config/git/config')
    if ($env:GIT_CONFIG_GLOBAL) { $configFiles += $env:GIT_CONFIG_GLOBAL }
    if ($env:XDG_CONFIG_HOME) { $configFiles += Join-Path $env:XDG_CONFIG_HOME 'git/config' }
    $configs = foreach ($file in $configFiles) {
        if (Test-Path -LiteralPath $file -PathType Leaf) { "$file $((Get-FileHash -LiteralPath $file).Hash)" }
        else { "$file absent" }
    }
    [ordered]@{
        apps=@($apps | Sort-Object)
        userPath=[Environment]::GetEnvironmentVariable('Path','User')
        machinePath=[Environment]::GetEnvironmentVariable('Path','Machine')
        gitConfigs=@($configs)
    } | ConvertTo-Json -Compress
}

Write-Output "ENVIRONMENT_DIR=$work"
try {
    $env:UE_5_9_ROOT = $invalidEngine
    try {
        $env:Path = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"
        if (Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue) { throw 'Isolated PATH still resolves Git.' }
        $before = Get-InstallSnapshot
        $missing = Run-Relay 'doctor-isolated-path' @('doctor')
        if ($missing.Text -match '(?im)^GIT \d') {
            # Workstations with a registered Git for Windows can recover the
            # real executable even with a blank PATH. Exercise discovery, then
            # simulate an unusable executable without editing the registry.
            $report.isolatedGit = 'Git discovered outside PATH. A failing executable exercises the missing/broken Git case.'
            $shim = [IO.Directory]::CreateDirectory((Join-Path $work 'unusable Git')).FullName
            [IO.File]::Copy((Join-Path $env:SystemRoot 'System32/where.exe'),(Join-Path $shim 'git.exe'))
            $env:Path = "$shim;$env:Path"
            $missing = Run-Relay 'doctor-unusable-git' @('doctor')
        } else { $report.isolatedGit = 'No usable Git with the isolated PATH.' }
        if ($missing.Code -eq 0) { throw 'doctor accepted a missing Git executable.' }
        Require-Output $missing '(?im)(git[^\r\n]*(missing|not found|unavailable)|missing[^\r\n]*git)' 'isolated doctor'
        Require-Output $missing '(?i)MSVC' 'isolated doctor'
        Require-Output $missing '(?i)SDK' 'isolated doctor'
        $plan = Run-Relay 'plan-missing' @('setup','-PlanOnly')
        Require-Exit $plan 0 'isolated setup plan'
        Require-Output $plan '(?m)^PLAN_ONLY\b' 'isolated setup plan'
        Require-Output $plan '(?i)git' 'isolated setup plan'
        if ((Get-InstallSnapshot) -cne $before) { throw 'Plan changed a Git config, registered tool installation or persistent PATH.' }
        if ((Test-Path -LiteralPath $game) -or (Test-Path -LiteralPath $invalidEngine)) { throw 'Plan created an engine or project folder.' }
        $report.readOnlyPlan = 'Persistent PATH, Git config hashes and registered Git/VS/SDK packages unchanged.'
    } finally { $env:Path = $oldPath }

    $doctor = Run-Relay 'doctor-local' @('doctor')
    foreach ($component in 'git','LFS','MSVC','SDK','CLANG','clangd') { Require-Output $doctor ([regex]::Escape($component)) 'local doctor' }
    $setupArgs = @('setup')
    if ($Offline) { $setupArgs += '-Offline' }
    if ($InstallerDirectory) { $setupArgs += @('-InstallerDirectory',$InstallerDirectory) }
    $localPlan = Run-Relay 'plan-local' ($setupArgs + '-PlanOnly')
    Require-Exit $localPlan 0 'local plan'
    Require-Output $localPlan '(?m)^PLAN_ONLY\b' 'local plan'
    if ($Provision) {
        $os = Get-CimInstance Win32_OperatingSystem
        $report.host = $env:COMPUTERNAME
        $report.windowsBuild = $os.BuildNumber
        $report.lastBootUtc = $os.LastBootUpTime.ToUniversalTime().ToString('o')
        $report.beforeSetup = [ordered]@{}
        foreach ($component in 'GIT','LFS','MSVC','SDK','CLANG') {
            $line = [regex]::Match($doctor.Text, "(?m)^$component[ \t]*([^\r\n]*)$")
            if (!$line.Success) { throw "Missing $component diagnostic before provisioning." }
            $value = $line.Groups[1].Value.Trim()
            if (!$value -or ($component -eq 'CLANG' -and $value -eq 'compiler= clangd=')) { $value = 'missing' }
            $report.beforeSetup[$component] = $value
        }
        $report.status = 'setup-starting'
        [IO.File]::WriteAllText($reportPath,($report | ConvertTo-Json -Depth 5))
        Write-Host "FIRST_INSTALL_REPORT=$reportPath"
    }
    if ($doctor.Code -eq 0 -or $Provision) {
        $setupName = 'setup-install'
        if ($doctor.Code -eq 0) {
            Require-Output $doctor '(?m)^ENVIRONMENT_READY\b' 'local doctor'
            $setupName = 'setup-reuse'
            $before = Get-InstallSnapshot
        }
        $setup = Run-Relay $setupName $setupArgs
        Require-Exit $setup 0 $setupName
        if ($Provision -and $setup.Text -match '(?m)^RESTART_REQUIRED\b') {
            $report.status = 'restart-required'
            Write-Output "RESTART_REQUIRED Rerun the same acceptance command after Windows restarts. report=$reportPath"
            exit 3010
        }
        if ($setupName -eq 'setup-reuse') {
            Require-Output $setup '(?m)^GIT_REUSED\b' $setupName
            Require-Output $setup '(?m)^TOOLCHAIN_REUSED\b' $setupName
            if ((Get-InstallSnapshot) -cne $before) { throw 'Setup on an already provisioned machine changed installations, PATH or global Git config.' }
        }
        Require-Output $setup '(?m)^TOOLCHAIN_VERIFIED\b.*compiled=true linked=true ran=true clang=[0-9.]+ clangd=true' 'native compile/link/run and Clang probes'
        Require-Output $setup '(?m)^SETUP_READY\b' $setupName
        if ($Provision) {
            $ready = Run-Relay 'doctor-after-setup' @('doctor')
            Require-Exit $ready 0 'doctor after setup'
            Require-Output $ready '(?m)^ENVIRONMENT_READY\b' 'doctor after setup'
        }
    } else {
        $report.steps['setup-reuse'] = [ordered]@{ skipped='Local doctor found missing prerequisites. Real installation is reserved for a clean Windows host.' }
    }

    # Setup runs in a child process. The independent Git assertions also need
    # to see a newly installed Git or user-local LFS when Git was already on PATH.
    . (Join-Path $bundle 'scripts/git-tools.ps1')
    Enable-RelayGitPath -Refresh
    if (!(Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue)) {
        throw 'The positive save/restore case needs Git for Windows and Git LFS. The missing-tool plan has been exercised.'
    }
    $report.git = (& git.exe --version | Out-String).Trim()
    $report.lfs = (& git.exe lfs version | Out-String).Trim()
    if ($LASTEXITCODE) { throw 'The positive save/restore case needs Git LFS.' }
    $create = Run-Relay 'create-without-engine' @('create','-PrepareOnly','-Destination',$game)
    Require-Exit $create 0 'prepare without engine'
    Require-Output $create '(?m)^PREPARE_ONLY\b' 'prepare without engine'
    $descriptor = Join-Path $game 'RelaySeed.uproject'
    $mapRelative = 'Content/Maps/RelayStart.umap'
    $map = Join-Path $game $mapRelative
    if (!(Test-Path -LiteralPath $descriptor -PathType Leaf)) { throw 'Prepared project descriptor missing.' }
    $report.firstRevision = Git @('rev-parse','--verify','HEAD')
    if ((Git @('branch','--show-current')) -ne 'main' -or (Git @('status','--porcelain'))) { throw 'Expected a clean local main branch.' }
    if ((Git @('ls-tree','--name-only','HEAD','--','RelaySeed.uproject')) -ne 'RelaySeed.uproject') { throw 'First local save lacks project descriptor.' }
    $mapHash = (Get-FileHash -LiteralPath $map).Hash
    $seedHash = (Get-FileHash -LiteralPath (Join-Path $bundle ('seed/' + $mapRelative))).Hash
    $pointer = (Git @('show',"HEAD:$mapRelative")) -join "`n"
    if ($mapHash -ne $seedHash -or $pointer -notmatch "oid sha256:$seedHash") { throw 'First local save must reference the exact seeded LFS map body.' }

    # Delete one asset in this disposable project. Restoring yesterday's map
    # should recover its LFS bytes while keeping today's unrelated config edit.
    $config = Join-Path $game 'Config/DefaultEngine.ini'
    [IO.File]::AppendAllText($config,"`n; independently edited during environment acceptance`n")
    $configHash = (Get-FileHash -LiteralPath $config).Hash
    [IO.File]::Delete($map)
    $save = Run-Relay 'save-map-deletion' @('save','-Project',$descriptor,'-Files',$mapRelative,'-Message','Remove starter map')
    Require-Exit $save 0 'save one deletion'
    $report.deletedRevision = Git @('rev-parse','HEAD')
    if ((Git @('ls-tree','--name-only','HEAD','--',$mapRelative)) -or $report.deletedRevision -eq $report.firstRevision) {
        throw 'Save did not record the map removal.'
    }
    $restore = Run-Relay 'restore-one-map' @('restore','-Project',$descriptor,'-Revision',$report.firstRevision,'-Files',$mapRelative)
    Require-Exit $restore 0 'restore one map'
    $report.restoredRevision = Git @('rev-parse','HEAD')
    if ($report.restoredRevision -eq $report.deletedRevision) { throw 'Restore did not produce a local revision.' }
    Git @('merge-base','--is-ancestor',$report.deletedRevision,'HEAD')
    if ((Get-FileHash -LiteralPath $map).Hash -ne $seedHash -or (Get-FileHash -LiteralPath $config).Hash -ne $configHash) {
        throw 'Restoring the selected map changed the wrong bytes.'
    }
    if ((Git @('status','--porcelain')) -cne ' M Config/DefaultEngine.ini') { throw 'Expected only the unrelated config edit to remain.' }
    $report.mapSHA256 = $seedHash
    $report.passed = $true
    if ($Provision) { $report.status = 'passed' }
    Write-Output "ENVIRONMENT_OK report=$reportPath"
} catch {
    $report.passed = $false
    if ($Provision) { $report.status = 'failed' }
    $report.failure = $_.Exception.Message
    throw
} finally {
    $env:Path = $oldPath
    $env:UE_5_9_ROOT = $oldEngine
    [IO.File]::WriteAllText($reportPath,($report | ConvertTo-Json -Depth 5))
}
