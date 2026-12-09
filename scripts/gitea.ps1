# Dot-source for the relay entry points. Its installed copy also implements Git's credential protocol.
param([string] $CredentialOperation)

function Get-RelayGiteaRoot { Join-Path $env:LOCALAPPDATA 'PlayableRelay/gitea' }

function Enter-RelayGiteaLock([string] $Root) {
    $parent = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Root)).FullName
    $file = Join-Path $parent '.gitea.lock'
    try { return [IO.File]::Open($file, 'OpenOrCreate', 'ReadWrite', 'None') }
    catch [IO.IOException] { throw 'Another PlayableRelay Gitea operation is in progress. Retry when it finishes.' }
}

function Get-RelayGiteaListener([int] $Port) {
    if (!$Port) { return 0 }
    # netstat includes the owning PID and works on a non-elevated Windows account.
    $pattern = '^\s*TCP\s+(127\.0\.0\.1|0\.0\.0\.0|\[::\]):' + $Port + '\s+\S+:0\s+\S+\s+(\d+)\s*$'
    foreach ($line in (& "$env:SystemRoot/System32/netstat.exe" -ano -p tcp)) {
        if ($line -match $pattern) { return [int]$Matches[2] }
    }
    return 0
}

function Get-RelayGiteaState {
    $root = Get-RelayGiteaRoot
    $file = Join-Path $root 'instance.json'
    $exists = [IO.File]::Exists($file)
    $portNumber = 0
    if ($exists) {
        $instance = [IO.File]::ReadAllText($file) | ConvertFrom-Json
        $portNumber = [int]$instance.port
        if ($instance.schema -ne 1 -or $portNumber -lt 1 -or $portNumber -gt 65535) { throw "Invalid Gitea instance metadata: $file" }
    }
    $owner = Get-RelayGiteaListener $portNumber
    $exe = Join-Path $root 'bin/gitea.exe'
    $process = if ($owner) { Get-Process -Id $owner -ErrorAction SilentlyContinue }
    $ours = [bool]($process -and $process.Path -eq $exe)
    # A starting or shutting-down server can have the database open before or
    # after its listener exists. A snapshot also needs to exclude that interval.
    $active = $ours
    if ($exists -and !$ours) {
        $active = [bool](Get-Process -Name gitea -ErrorAction SilentlyContinue | Where-Object Path -eq $exe | Select-Object -First 1)
    }
    [pscustomobject]@{
        Root = $root; Port = $portNumber; Exists = $exists; Running = $ours; ProcessActive = $active
        Occupied = [bool]($owner -and !$ours); Pid = if ($ours) { $owner } else { 0 }
        Url = "http://127.0.0.1:$portNumber"; Exe = $exe
    }
}

function Set-RelayGiteaText([string] $Path, [string] $Text) {
    $stage = $Path + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try {
        [IO.File]::WriteAllText($stage, $Text, [Text.UTF8Encoding]::new($false))
        if ([IO.File]::Exists($Path)) { [IO.File]::Replace($stage, $Path, [NullString]::Value) }
        else { [IO.File]::Move($stage, $Path) }
    } finally { if ([IO.File]::Exists($stage)) { [IO.File]::Delete($stage) } }
}

function Get-RelayGiteaOwner([string] $Name) {
    if ($Name -cnotmatch '^[a-z0-9][a-z0-9_-]{0,62}$') { throw 'Pass a lowercase repository name of 1-63 letters, numbers, underscores or hyphens.' }
    $hash = [Security.Cryptography.SHA256]::Create()
    try { return 'relay-' + [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($Name))).Replace('-','').Substring(0,20).ToLowerInvariant() }
    finally { $hash.Dispose() }
}

function Get-RelayGiteaGitArguments {
    $state = Get-RelayGiteaState
    if (!$state.Exists) { throw 'Run Gitea setup first.' }
    $ps = "$env:SystemRoot/System32/WindowsPowerShell/v1.0/powershell.exe".Replace('\','/')
    $helper = (Join-Path $state.Root 'bin/credential.ps1').Replace('\','/')
    # Git runs ! helpers through its shell. Quote the executable and script paths.
    $quoteApostrophe = "'" + '"' + "'" + '"' + "'"
    $command = "!'" + $ps.Replace("'", $quoteApostrophe) + "' -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File '" + $helper.Replace("'", $quoteApostrophe) + "'"
    @('-c','credential.helper=','-c','credential.useHttpPath=true','-c',"credential.helper=$command",
      '-c',"http.$($state.Url)/.proxy=",'-c','http.followRedirects=false')
}

function Read-RelayGiteaToken([string] $Path) {
    $secure = ConvertTo-SecureString ([IO.File]::ReadAllText($Path))
    try { return [Net.NetworkCredential]::new('', $secure).Password } finally { $secure.Dispose() }
}

function Invoke-RelayGiteaCredential([string] $Operation) {
    # No stdout except Git's requested fields. Never emit input or a token in diagnostics.
    if ($Operation -ne 'get') { return }
    $fields = @{}
    while ($line = [Console]::ReadLine()) {
        $pair = $line -split '=', 2
        if ($pair.Count -eq 2) { $fields[$pair[0]] = $pair[1] }
    }
    if ($fields.protocol -cne 'http' -or $fields.host -notmatch '^127\.0\.0\.1:\d+$' -or
        $fields.path -cnotmatch '^(relay-[a-f0-9]{20})/([a-z0-9][a-z0-9_-]{0,62})\.git(?:/info/lfs(?:/.*)?)?$') { return }
    $owner = $Matches[1]
    $name = $Matches[2]
    if ($owner -ne (Get-RelayGiteaOwner $name)) { return }
    $state = Get-RelayGiteaState
    if (!$state.Running -or $fields.host -ne "127.0.0.1:$($state.Port)") { return }
    $path = Join-Path $state.Root "credentials/$owner.dpapi"
    if (![IO.File]::Exists($path)) { return }
    [Console]::WriteLine("username=$owner")
    [Console]::WriteLine('password=' + (Read-RelayGiteaToken $path))
    [Console]::WriteLine()
}

function Invoke-RelayGiteaCli($State, [string[]] $Command) {
    $ErrorActionPreference = 'Continue'
    $config = Join-Path $State.Root 'app.ini'
    Push-Location -LiteralPath $State.Root
    try {
        $lines = @(& $State.Exe --work-path $State.Root --config $config @Command 2>$null)
        if ($LASTEXITCODE -ne 0) { throw "Gitea CLI '$($Command[0]) $($Command[1])' exited $LASTEXITCODE. See the instance logs." }
        $lines
    } finally { Pop-Location }
}

function Invoke-RelayGiteaApi($State, [string] $Path, [string] $Token, $Body) {
    $request = [Net.HttpWebRequest]::Create($State.Url + $Path)
    $request.AllowAutoRedirect = $false
    $request.Proxy = $null
    $request.Timeout = if ($null -ne $Body) { 120000 } else { 10000 }
    if ($Token) { $request.Headers['Authorization'] = 'token ' + $Token }
    if ($null -ne $Body) {
        $request.Method = 'POST'
        $bytes = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Compress))
        $request.ContentType = 'application/json'
        $request.ContentLength = $bytes.Length
        $stream = $request.GetRequestStream()
        try { $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
    }
    try { $response = $request.GetResponse() }
    catch [Net.WebException] {
        $response = $_.Exception.Response
        if (!$response) { throw }
        $code = [int]$response.StatusCode
        $response.Close()
        if ($code -eq 404) { return $null }
        throw "Gitea API $Path returned HTTP $code."
    }
    try {
        $reader = [IO.StreamReader]::new($response.GetResponseStream())
        try { return ($reader.ReadToEnd() | ConvertFrom-Json) } finally { $reader.Dispose() }
    } finally { $response.Close() }
}

function Install-RelayGiteaFiles($State, $Package, [string] $InstallerDirectory, [switch] $Offline) {
    $bin = [IO.Directory]::CreateDirectory((Join-Path $State.Root 'bin')).FullName
    if (![IO.File]::Exists($State.Exe)) {
        if (!$InstallerDirectory) { $InstallerDirectory = Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
        $archive = Join-Path $InstallerDirectory $Package.file
        if (![IO.File]::Exists($archive)) {
            if ($Offline) { throw "Missing offline Gitea file: $archive" }
            $fetch = Join-Path (Split-Path -Parent $PSScriptRoot) 'offline/fetch-release.ps1'
            & $fetch -Uri $Package.url -Destination $archive -Sha256 $Package.sha256 | Out-Host
        }
        $stage = Join-Path $bin ([guid]::NewGuid().ToString('N') + '.partial')
        try {
            [IO.File]::Copy($archive, $stage)
            if ((Get-FileHash -LiteralPath $stage).Hash -ne $Package.sha256) { throw "Gitea SHA256 mismatch: $archive" }
            [IO.File]::Move($stage, $State.Exe)
        } finally { if ([IO.File]::Exists($stage)) { [IO.File]::Delete($stage) } }
    } elseif ((Get-FileHash -LiteralPath $State.Exe).Hash -ne $Package.sha256) {
        throw "Installed Gitea does not match the release SHA256: $($State.Exe)"
    }
    $helper = Join-Path $bin 'credential.ps1'
    $script = Join-Path $PSScriptRoot 'gitea.ps1'
    if (![IO.File]::Exists($helper) -or (Get-FileHash -LiteralPath $helper).Hash -ne (Get-FileHash -LiteralPath $script).Hash) {
        Set-RelayGiteaText $helper ([IO.File]::ReadAllText($script))
    }
}

function Start-RelayGiteaProcess($State, [string] $Config) {
    # PowerShell 5.1 can leave its parent's Git/agent pipes open in a long-lived
    # child even with redirected stdio. Start the user process with zero inherited handles.
    if (!('PlayableRelay.GiteaProcess' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;
namespace PlayableRelay {
    public static class GiteaProcess {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct StartupInfo {
            public int cb;
            public string reserved, desktop, title;
            public int x, y, xSize, ySize, xCount, yCount, fillAttribute, flags;
            public short showWindow, reservedSize;
            public IntPtr reserved2, stdin, stdout, stderr;
        }
        [StructLayout(LayoutKind.Sequential)]
        struct ProcessInfo { public IntPtr process, thread; public int processId, threadId; }
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern bool CreateProcessW(string application, StringBuilder commandLine, IntPtr processSecurity,
            IntPtr threadSecurity, bool inheritHandles, int flags, IntPtr environment, string directory,
            ref StartupInfo startup, out ProcessInfo info);
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
        public static int Start(string exe, string root, string config) {
            var startup = new StartupInfo { cb = Marshal.SizeOf(typeof(StartupInfo)) };
            var command = new StringBuilder("\"" + exe + "\" --work-path \"" + root + "\" --config \"" + config + "\" web");
            ProcessInfo info;
            const int CreateNoWindow = 0x08000000;
            if (!CreateProcessW(exe, command, IntPtr.Zero, IntPtr.Zero, false, CreateNoWindow,
                    IntPtr.Zero, root, ref startup, out info)) throw new Win32Exception();
            CloseHandle(info.thread);
            CloseHandle(info.process);
            return info.processId;
        }
    }
}
'@
    }
    $childId = [PlayableRelay.GiteaProcess]::Start($State.Exe, $State.Root, $Config)
    Get-Process -Id $childId -ErrorAction Stop
}

function Start-RelayGitea($State, $Package, [string] $InstallerDirectory, [switch] $Offline) {
    if ($State.Occupied) { throw "Gitea port $($State.Port) belongs to another process. Its service and data were preserved." }
    Install-RelayGiteaFiles $State $Package $InstallerDirectory -Offline:$Offline
    if ($State.Running) {
        try {
            if ((Invoke-RelayGiteaApi $State '/api/healthz').status -eq 'pass') { return $State }
        } catch { Write-Verbose 'The owned listener is up. Waiting for database readiness.' }
    }
    foreach ($folder in 'data','logs','credentials') { [IO.Directory]::CreateDirectory((Join-Path $State.Root $folder)) | Out-Null }
    $config = Join-Path $State.Root 'app.ini'
    if (![IO.File]::Exists($config)) {
        $settings = @"
APP_NAME = PlayableRelay
RUN_MODE = prod
[database]
DB_TYPE = sqlite3
PATH = data/gitea.db
SQLITE_JOURNAL_MODE = WAL
[server]
PROTOCOL = http
DOMAIN = 127.0.0.1
HTTP_ADDR = 127.0.0.1
HTTP_PORT = $($State.Port)
ROOT_URL = $($State.Url)/
APP_DATA_PATH = data
DISABLE_SSH = true
SSH_ROOT_PATH = data/ssh
SSH_CREATE_AUTHORIZED_KEYS_FILE = false
LFS_START_SERVER = true
OFFLINE_MODE = true
[repository]
ROOT = data/repositories
DEFAULT_PRIVATE = private
DEFAULT_BRANCH = main
SCRIPT_TYPE = sh
[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = true
[security]
INSTALL_LOCK = true
DISABLE_GIT_HOOKS = true
[actions]
ENABLED = false
[log]
MODE = file
ROOT_PATH = logs
LEVEL = Warn
"@
        Set-RelayGiteaText $config $settings
    } elseif (!$State.ProcessActive) {
        # Upgrade this package's loopback-only configuration on the next cold start.
        # Preserve explicitly configured SSH paths and authorized-keys settings.
        $settings = [IO.File]::ReadAllText($config)
        $server = [regex]::Match($settings, '(?ims)^\[server\][^\r\n]*\r?\n(.*?)(?=^\[|\z)')
        if ($settings -match '(?im)^APP_NAME\s*=\s*PlayableRelay\s*$' -and
            $server.Success -and $server.Groups[1].Value -match '(?im)^DISABLE_SSH\s*=\s*true\s*$' -and
            $server.Groups[1].Value -notmatch '(?im)^SSH_(ROOT_PATH|CREATE_AUTHORIZED_KEYS_FILE)\s*=') {
            $settings = $settings.Insert($server.Groups[1].Index,"SSH_ROOT_PATH = data/ssh`nSSH_CREATE_AUTHORIZED_KEYS_FILE = false`n")
            Set-RelayGiteaText $config $settings
        }
    }
    $logs = Join-Path $State.Root 'logs'
    $process = Get-Process -Name gitea -ErrorAction SilentlyContinue | Where-Object Path -eq $State.Exe | Select-Object -First 1
    if (!$process) {
        $process = Start-RelayGiteaProcess $State $config
    }
    # A cold start of the SQLite-backed instance took over five minutes on a busy host.
    $deadline = [datetime]::UtcNow.AddMinutes(10)
    do {
        if ($process.HasExited) { throw "Gitea exited $($process.ExitCode). See $logs" }
        Start-Sleep -Milliseconds 350
        $current = Get-RelayGiteaState
        if ($current.Running -and $current.Pid -eq $process.Id) {
            try { $health = Invoke-RelayGiteaApi $current '/api/healthz' } catch { continue }
            if ($health.status -eq 'pass') { return $current }
        }
    } while ([datetime]::UtcNow -lt $deadline)
    throw "Gitea readiness timed out on loopback port $($State.Port), pid $($process.Id). Inspect $logs and retry the same setup."
}

function New-RelayGiteaRepository($State, [string] $Name) {
    $owner = Get-RelayGiteaOwner $Name
    $path = Join-Path $State.Root "credentials/$owner.dpapi"
    if (![IO.File]::Exists($path)) {
        $users = @(Invoke-RelayGiteaCli $State @('admin','user','list'))
        # Reserve the first account for local administration. Its random password is discarded.
        foreach ($account in @('relay-maintainer',$owner)) {
            if (!($users -match ('^\s*\d+\s+' + [regex]::Escape($account) + '\s'))) {
                $argsUser = @('admin','user','create','--username',$account,'--email',"$account@localhost.invalid",'--random-password','--random-password-length','48','--must-change-password=false')
                if ($account -eq 'relay-maintainer') { $argsUser += '--admin' }
                $null = Invoke-RelayGiteaCli $State $argsUser
            }
        }
        $output = @(Invoke-RelayGiteaCli $State @('admin','user','generate-access-token','--username',$owner,'--token-name',('relay-' + [guid]::NewGuid().ToString('N')),'--scopes','write:user,write:repository','--raw'))
        $token = $output | Where-Object { $_ -cmatch '^[a-zA-Z0-9_-]{32,128}$' } | Select-Object -Last 1
        if (!$token) { throw 'Gitea did not return a repository token.' }
        $secret = ConvertTo-SecureString $token -AsPlainText -Force
        try { Set-RelayGiteaText $path (ConvertFrom-SecureString $secret) } finally { $secret.Dispose() }
    } else { $token = Read-RelayGiteaToken $path }
    $repo = Invoke-RelayGiteaApi $State "/api/v1/repos/$owner/$Name" $token
    if (!$repo) {
        $repo = Invoke-RelayGiteaApi $State '/api/v1/user/repos' $token @{name=$Name; private=$true; auto_init=$false; default_branch='main'}
    }
    $url = "$($State.Url)/$owner/$Name.git"
    if (!$repo.private -or $repo.full_name -cne "$owner/$Name" -or $repo.clone_url -cne $url) { throw 'Existing repository does not match the requested private repository.' }
    Write-Output "GITEA_REPOSITORY url=$url"
}

function Invoke-RelayGitea {
    [CmdletBinding()]
    param([ValidateSet('setup','status','stop','repository')][string] $Action = 'status',
          [string] $InstallerDirectory, [switch] $Offline, [switch] $PlanOnly, [string] $Name,
          [ValidateRange(0,65535)][int] $Port = 0, [int] $ExpectedPid)
    $ErrorActionPreference = 'Stop'
    if ($Action -eq 'repository') { $null = Get-RelayGiteaOwner $Name }
    $state = Get-RelayGiteaState
    if ($Action -eq 'status') {
        Write-Output "GITEA_STATUS running=$($state.Running.ToString().ToLowerInvariant()) exists=$($state.Exists) url=$($state.Url) pid=$($state.Pid) occupied=$($state.Occupied) processActive=$($state.ProcessActive) root=$($state.Root)"
        return
    }
    $package = [IO.File]::ReadAllText((Join-Path (Split-Path -Parent $PSScriptRoot) 'offline/gitea.lock.json')) | ConvertFrom-Json
    if ($PlanOnly) {
        Write-Output "GITEA_PLAN action=$Action version=$($package.version) userRoot=$($state.Root) bind=127.0.0.1 file=$($package.file) source=$($package.url)"
        return
    }
    $lock = Enter-RelayGiteaLock $state.Root
    $previousPath = $env:Path
    try {
        $state = Get-RelayGiteaState
        if ($Port -and $state.Exists -and $Port -ne $state.Port) { throw "This user's Gitea instance is configured on port $($state.Port)." }
        if ($Action -eq 'stop') {
            if ($ExpectedPid -and $ExpectedPid -ne $state.Pid) { throw 'stale_plan: Gitea process changed.' }
            if ($state.ProcessActive -and !$state.Running) {
                throw 'Gitea is starting or shutting down. Retry stop when the current transition finishes.'
            }
            if ($state.Running) {
                $process = Get-Process -Id $state.Pid
                $null = Invoke-RelayGiteaCli $state @('manager','shutdown')
                if (!$process.WaitForExit(20000)) { throw "Gitea is still stopping. Inspect $($state.Root)/logs." }
            }
            Write-Output 'GITEA_STOPPED'
            return
        }
        $git = Get-Command git.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1
        $execPath = & $git.Source --exec-path
        $gitRoot = [IO.Path]::GetFullPath((Join-Path $execPath '../../..'))
        foreach ($bin in @((Join-Path $gitRoot 'bin'),(Join-Path $gitRoot 'usr/bin'))) {
            if ([IO.File]::Exists((Join-Path $bin 'sh.exe'))) { $env:Path += ";$bin"; break }
        }
        if (!$state.Exists) {
            if ([IO.Directory]::Exists($state.Root) -and @(Get-ChildItem -LiteralPath $state.Root -Force).Count) {
                throw "Gitea destination is not an empty managed instance: $($state.Root)"
            }
            if (!$Port) { $Port = 3000; if (Get-RelayGiteaListener $Port) { $Port = 0 } }
            $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $Port)
            try { $listener.Start(); $Port = $listener.LocalEndpoint.Port } finally { $listener.Stop() }
            [IO.Directory]::CreateDirectory($state.Root) | Out-Null
            Set-RelayGiteaText (Join-Path $state.Root 'instance.json') (@{schema=1;port=$Port;version=$package.version} | ConvertTo-Json)
            $state = Get-RelayGiteaState
        }
        $state = Start-RelayGitea $state $package $InstallerDirectory -Offline:$Offline
        $pending = Join-Path $state.Root '.restore-hooks-pending'
        if ([IO.File]::Exists($pending)) {
            $null = Invoke-RelayGiteaCli $state @('admin','regenerate','hooks')
            [IO.File]::Delete($pending)
        }
        if ($Action -eq 'repository') { New-RelayGiteaRepository $state $Name }
        else { Write-Output "GITEA_READY url=$($state.Url) pid=$($state.Pid) root=$($state.Root)" }
    } finally { $env:Path = $previousPath; $lock.Dispose() }
}

if ($MyInvocation.InvocationName -ne '.' -and $CredentialOperation) {
    # Git can be launched from pwsh 7. Its PSModulePath may point Windows
    # PowerShell 5.1 at incompatible editions of the DPAPI cmdlets.
    $env:PSModulePath = Join-Path $PSHOME 'Modules'
    try { Invoke-RelayGiteaCredential $CredentialOperation } catch { exit 1 }
}
