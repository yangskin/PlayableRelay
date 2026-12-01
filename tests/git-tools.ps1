# Windows PowerShell 5.1. Optional -InstallerDirectory checks official offline files.
[CmdletBinding()]
param([string]$InstallerDirectory, [string]$PackageRoot, [string]$GitOnlyDirectory)
$ErrorActionPreference = 'Stop'
if (!$PackageRoot) { $PackageRoot = Split-Path -Parent $PSScriptRoot }
if ($InstallerDirectory) { $InstallerDirectory = (Get-Item -LiteralPath $InstallerDirectory).FullName }
if ($GitOnlyDirectory) { $GitOnlyDirectory = (Get-Item -LiteralPath $GitOnlyDirectory).FullName }
. (Join-Path $PackageRoot 'scripts/git-tools.ps1')

function Assert-RelayGitToolTest($Condition, $Description) {
    if (!$Condition) { throw "FAIL: $Description" }
}
function Expect-RelayGitToolFailure([scriptblock]$Run, $Match) {
    try { & $Run | Out-Null } catch { if ($_.Exception.Message -like $Match) { return }; throw }
    throw "Expected error: $Match"
}

$initialPath = $env:Path
$initialLocal = $env:LOCALAPPDATA
$scratchBase = [IO.Path]::GetTempPath().TrimEnd('\')
$scratch = Join-Path $scratchBase ('PlayableRelay-GitTest-' + [guid]::NewGuid().ToString('N'))
$cfg = if ($env:GIT_CONFIG_GLOBAL) { $env:GIT_CONFIG_GLOBAL } else { Join-Path $env:USERPROFILE '.gitconfig' }
$beforeCfg = if ([IO.File]::Exists($cfg)) { (Get-FileHash -LiteralPath $cfg).Hash }
[IO.Directory]::CreateDirectory($scratch) | Out-Null
Push-Location -LiteralPath $scratch
try {
    $real = Get-RelayGitTools
    Assert-RelayGitToolTest ($real.Ready -and $real.GitVersion -and $real.LfsVersion) 'test host must have a working Git and Git LFS'
    $unused = Join-Path $scratch 'no-cache-needed'
    $reused = Install-RelayGitTools -Offline -InstallerDirectory $unused
    Assert-RelayGitToolTest ($reused.Ready -and $reused.Git -eq $real.Git -and !$reused.Plan.Count -and !(Test-Path $unused)) 'offline reuse without cache or installer'
    Write-Output "PASS reuse Git=$($real.GitVersion) LFS=$($real.LfsVersion)"
    $lock = Get-RelayGitLock
    # Exercise Start-Process and Windows argv parsing, without launching a real
    # installer. The fixture doubles as git.exe only inside the isolated profile.
    & {
        $originalProgramFiles = $env:ProgramFiles
        $oldExit = $env:RELAY_TEST_GIT_INSTALL_EXIT
        try {
            $env:LOCALAPPDATA = Join-Path $scratch 'User With Spaces'
            $env:ProgramFiles = Join-Path $scratch 'Empty Program Files'
            $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
            function Get-ItemProperty { param($LiteralPath,$Name,$ErrorAction) } # No host Git registrations.
            $cache = [IO.Directory]::CreateDirectory((Join-Path $scratch 'Old package download cache')).FullName
            $fixtureExe = Join-Path $cache $lock.git.file
            $compiler = @'
using System;
using System.IO;
using System.Linq;
using System.Reflection;
class Fixture {
    static int Main(string[] args) {
        string binary = Assembly.GetExecutingAssembly().Location;
        if (Path.GetFileName(binary).Equals("git.exe", StringComparison.OrdinalIgnoreCase)) {
            if (args.SequenceEqual(new[]{"--version"})) { Console.WriteLine("git version 2.56.1.fixture"); return 0; }
            if (args.Contains("lfs") && args.Contains("version")) { Console.WriteLine("git-lfs/3.8.1 (fixture)"); return 0; }
            return 1;
        }
        string log = args.Single(s => s.StartsWith("/LOG=")).Substring(5);
        string destination = args.Single(s => s.StartsWith("/DIR=")).Substring(5);
        File.WriteAllLines(log,args);
        int code = Int32.Parse(Environment.GetEnvironmentVariable("RELAY_TEST_GIT_INSTALL_EXIT"));
        if (code == 0) {
            string bin = Directory.CreateDirectory(Path.Combine(destination,"cmd")).FullName;
            File.Copy(binary,Path.Combine(bin,"git.exe"),true);
        }
        return code;
    }
}
'@
            Add-Type -TypeDefinition $compiler -OutputAssembly $fixtureExe -OutputType ConsoleApplication
            $fixtureLock = [pscustomobject]@{
                git=[pscustomobject]@{version=$lock.git.version;file=$lock.git.file;url=$lock.git.url;sha256=(Get-FileHash -LiteralPath $fixtureExe).Hash}
                lfs=$lock.lfs
            }
            function Get-RelayGitLock { $fixtureLock }
            [IO.File]::WriteAllText((Join-Path $cache 'Git-older-64-bit.exe'),'old package')
            $env:RELAY_TEST_GIT_INSTALL_EXIT = '5'
            Expect-RelayGitToolFailure { Install-RelayGitTools -Offline -InstallerDirectory $cache } '*code 5*git-setup-*.log*'
            $env:RELAY_TEST_GIT_INSTALL_EXIT = '3010'
            $restart = Install-RelayGitTools -Offline -InstallerDirectory $cache
            Assert-RelayGitToolTest ($restart.RestartRequired -and !$restart.Ready) 'preserve restart outcome for retry'
            $env:RELAY_TEST_GIT_INSTALL_EXIT = '0'
            $installed = Install-RelayGitTools -Offline -InstallerDirectory $cache
            $target = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'Programs/Git'))
            Assert-RelayGitToolTest ($installed.Ready -and $installed.Git -ieq (Join-Path $target 'cmd/git.exe')) 'new per-user Git and bundled LFS'
            $logs = @(Get-ChildItem -LiteralPath (Join-Path $env:LOCALAPPDATA 'PlayableRelay/logs') -Filter 'git-setup-*.log')
            Assert-RelayGitToolTest ($logs.Count -eq 3) 'one distinct native log per failed, restart and successful attempt'
            foreach ($logFile in $logs) {
                $argv = [IO.File]::ReadAllLines($logFile.FullName)
                foreach ($arg in '/CURRENTUSER','/VERYSILENT','/SUPPRESSMSGBOXES','/SP-','/NORESTART','/RESTARTEXITCODE=3010','/COMPONENTS=gitlfs','/o:PathOption=Cmd',"/DIR=$target","/LOG=$($logFile.FullName)") {
                    Assert-RelayGitToolTest ($argv -ccontains $arg) "delivered installer argument: $arg"
                }
            }
            # Emulate a fresh shell before Windows has broadcast the PATH change.
            $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
            $again = Install-RelayGitTools -Offline -InstallerDirectory $unused
            Assert-RelayGitToolTest ($again.Ready -and $again.Git -eq $installed.Git -and !(Test-Path -LiteralPath $unused)) 'fresh shell reuses the installed Git without media'
            Write-Output 'PASS native fixture verified silent current-user argv, paths with spaces, cached installer, failure logs, restart and fresh-shell reuse'
        } finally {
            $env:ProgramFiles=$originalProgramFiles
            $env:RELAY_TEST_GIT_INSTALL_EXIT=$oldExit
            $env:Path=$initialPath
            $env:LOCALAPPDATA=$initialLocal
        }
    }
    if ($GitOnlyDirectory) {
        if (!$InstallerDirectory) { throw '-GitOnlyDirectory requires -InstallerDirectory containing the offline Git LFS ZIP.' }
        $env:LOCALAPPDATA = Join-Path $scratch 'isolated-git-user'
        $env:Path = "$GitOnlyDirectory;$env:SystemRoot\System32;$env:SystemRoot"
        $isolated = Get-RelayGitTools
        Assert-RelayGitToolTest ($isolated.Git -and !$isolated.Ready -and $isolated.Missing.Count -eq 1 -and $isolated.Missing[0] -eq 'git-lfs') 'real Git-only fixture'
        $installed = Install-RelayGitTools -Offline -InstallerDirectory $InstallerDirectory
        Assert-RelayGitToolTest ($installed.Ready -and $installed.Git -eq $isolated.Git -and $installed.LfsVersion -eq $lock.lfs.version) 'real Git uses the installed standalone LFS'
        Assert-RelayGitToolTest ((Install-RelayGitTools -Offline -InstallerDirectory $unused).Ready) 'repeated setup now works without installation media'
        $env:Path = $initialPath
        $env:LOCALAPPDATA = $initialLocal
        Write-Output "PASS real Git-only installation Git=$($installed.GitVersion) LFS=$($installed.LfsVersion)"
    }
    if ($InstallerDirectory) {
        $null = Get-RelayGitDistribution $lock.git $InstallerDirectory -Offline
        $archive = Get-RelayGitDistribution $lock.lfs $InstallerDirectory -Offline
        $env:LOCALAPPDATA = Join-Path $scratch 'user'
        Install-RelayPortableLfs $archive $lock.lfs.version
        Enable-RelayGitPath
        $expected = Join-Path $env:LOCALAPPDATA 'PlayableRelay/tools/git-lfs'
        $actualVersion = & (Join-Path $expected 'git-lfs.exe') version
        Assert-RelayGitToolTest ($actualVersion -like "git-lfs/$($lock.lfs.version) *" -and $expected -in $env:Path.Split(';')) 'offline installation of the real LFS executable and process PATH refresh'
        Write-Output "PASS verified official installers and extracted Git LFS $($lock.lfs.version)"
    }

    # Mask machine registry discovery and the shell PATH in this scope only.
    & {
        function Enable-RelayGitPath { param([switch]$Refresh) }
        $env:LOCALAPPDATA = Join-Path $scratch 'missing-user'
        $env:Path = $scratch
        $empty = Install-RelayGitTools -PlanOnly
        Assert-RelayGitToolTest (!$empty.Ready -and !$empty.RestartRequired -and $empty.Missing -contains 'git' -and $empty.Missing -contains 'git-lfs' -and $empty.Plan.Count -eq 2) 'clean machine plan'
        Expect-RelayGitToolFailure { Install-RelayGitTools -Offline -InstallerDirectory $scratch } "*Missing offline installer*$($lock.git.file)*"
        [IO.File]::WriteAllText((Join-Path $scratch $lock.git.file), 'wrong bytes')
        Expect-RelayGitToolFailure { Install-RelayGitTools -Offline -InstallerDirectory $scratch } '*SHA256 mismatch*'
        if ($InstallerDirectory) {
            function Start-Process { [pscustomobject]@{ ExitCode = 3010 } }
            $restart = Install-RelayGitTools -Offline -InstallerDirectory $InstallerDirectory
            Assert-RelayGitToolTest ($restart.RestartRequired -and !$restart.Ready) 'installer restart result is distinguishable'
        }
    }
    $env:Path = $initialPath
    # Use the installed Git and simulate the absence of its optional subcommand.
    & {
        $versionProbe = (Get-Item -Path function:Get-RelayGitVersionLine).ScriptBlock
        function Get-RelayGitVersionLine($Executable, $Arguments, $Pattern) {
            if ($Arguments -contains 'lfs') { return $null }
            return (& $versionProbe $Executable $Arguments $Pattern)
        }
        $gitOnly = Install-RelayGitTools -PlanOnly
        Assert-RelayGitToolTest ($gitOnly.Git -eq $real.Git -and !$gitOnly.Ready -and $gitOnly.Missing.Count -eq 1 -and $gitOnly.Missing[0] -eq 'git-lfs') 'selective LFS-only plan'
        Expect-RelayGitToolFailure { Install-RelayGitTools -Offline -InstallerDirectory $scratch } "*Missing offline installer*$($lock.lfs.file)*"
    }
    $afterCfg = if ([IO.File]::Exists($cfg)) { (Get-FileHash -LiteralPath $cfg).Hash }
    Assert-RelayGitToolTest ($beforeCfg -eq $afterCfg) 'user Git config preserved'
    Write-Output 'PASS empty directory, missing and corrupt installers, LFS-only plan, global Git config preserved'
} finally {
    Pop-Location
    $env:Path = $initialPath
    $env:LOCALAPPDATA = $initialLocal
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($scratch)) -eq $scratchBase -and
        [IO.Path]::GetFileName($scratch) -like 'PlayableRelay-GitTest-*') {
        Remove-Item -LiteralPath $scratch -Recurse -Force
    }
}
