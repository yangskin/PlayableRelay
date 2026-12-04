# Loaded after the client has verified and extracted the pinned runtime.
function Test-ClientBoundRemote([string]$Project, [string]$Runtime) {
    if (!(Test-Path -LiteralPath (Join-Path $Project '.git'))) { return $false }
    . (Join-Path $Runtime 'scripts/git-tools.ps1')
    Enable-RelayGitPath -Refresh
    if (!(Get-Command git.exe -ErrorAction SilentlyContinue)) { return $false }
    $null = & git.exe -C $Project config --local --get remote.relay.url 2>$null
    return $LASTEXITCODE -eq 0
}

function Confirm-ClientGitService([string]$Project, [string]$Runtime, [string]$RemoteName='relay') {
    . (Join-Path $Runtime 'scripts/git-tools.ps1')
    . (Join-Path $Runtime 'scripts/gitea.ps1')
    . (Join-Path $Runtime 'scripts/package.ps1')
    $result = [ordered]@{status='failed'; outcome='unavailable'; code='gitea_instance_invalid'; attempts=0
        log=(Join-Path (Get-RelayGiteaRoot) 'logs'); recovery='Inspect the managed instance and restore its original metadata from backup.'}
    $lock = $null
    $previousPath = $env:Path
    try {
        $projectState = Read-RelayJson (Get-RelayChildPath $Project '.playablerelay/project.json')
        if ($projectState.schema -ne 1 -or $projectState.id -cnotmatch '^[a-f0-9]{32}$') { throw 'Missing or invalid project registration.' }
        $repo = 'game-' + $projectState.id.Substring(0,16)
        $owner = Get-RelayGiteaOwner $repo
        Enable-RelayGitPath -Refresh
        $remote = & git.exe -C $Project remote get-url --all $RemoteName 2>$null
        if ($LASTEXITCODE -or @($remote).Count -ne 1) { throw 'Cannot read the registered relay remote.' }
        $state = Get-RelayGiteaState
        if (!$state.Exists) { throw 'The registered Gitea instance metadata is missing.' }
        $result.code='gitea_instance_busy'
        $result.recovery='Retry this action after the concurrent managed operation finishes.'
        $deadline = [datetime]::UtcNow.AddSeconds(30)
        do {
            try { $lock = Enter-RelayGiteaLock $state.Root }
            catch {
                if ([datetime]::UtcNow -ge $deadline) { throw }
                Start-Sleep -Milliseconds 300
            }
        } until ($lock)
        $state = Get-RelayGiteaState
        $expected = "$($state.Url)/$owner/$repo.git"
        $result.code='gitea_remote_mismatch'
        $result.recovery='Compare the project registration and relay remote with the original backup.'
        $push = & git.exe -C $Project remote get-url --push --all $RemoteName 2>$null
        if (!$state.Exists -or $remote -cne $expected -or $LASTEXITCODE -or @($push).Count -ne 1 -or $push -cne $expected) {
            throw 'The project remote differs from the registered private repository.'
        }
        $result.code='gitea_port_conflict'
        $result.recovery='Identify the owner of the registered port. Retry when the original port becomes available.'
        if ($state.Occupied) { throw "Another process owns the registered loopback port $($state.Port)." }
        $result.code='gitea_storage_incomplete'
        $result.recovery='Inspect the reported managed files and recover missing files from the original backup.'
        foreach ($relative in 'app.ini','data/gitea.db','bin/gitea.exe',"credentials/$owner.dpapi","data/repositories/$owner/$repo.git/HEAD") {
            $file = Get-RelayChildPath $state.Root $relative
            if (![IO.File]::Exists($file) -or (Get-Item -LiteralPath $file).Length -eq 0) { throw "Managed file missing or empty: $relative" }
        }
        $healthy=$false
        if ($state.Running) {
            try { $healthy = (Invoke-RelayGiteaApi $state '/api/healthz').status -eq 'pass' } catch { }
        }
        if ($healthy) { $result.outcome='healthy' }
        else {
            $result.code='gitea_config_mismatch'
            $result.recovery='Compare the instance configuration with its original loopback and SQLite settings.'
            $required=@{'database.DB_TYPE'='sqlite3'; 'database.PATH'='data/gitea.db'; 'repository.ROOT'='data/repositories'
                'server.HTTP_ADDR'='127.0.0.1'; 'server.HTTP_PORT'=[string]$state.Port; 'server.PROTOCOL'='http'}
            $section=''
            $seen=@{}
            foreach ($line in [IO.File]::ReadLines((Join-Path $state.Root 'app.ini'))) {
                if ($line -match '^\s*\[([^\]]+)\]') { $section=$Matches[1] }
                elseif ($line -match '^\s*([A-Z_]+)\s*=\s*(.*?)\s*$') {
                    $key=$section+'.'+$Matches[1]
                    if ($required.ContainsKey($key)) {
                        if ($seen.ContainsKey($key) -or $Matches[2] -cne $required[$key]) { throw "Unexpected managed setting: $key" }
                        $seen[$key]=$true
                    }
                }
            }
            if ($seen.Count -ne $required.Count) { throw 'Missing managed server or storage configuration.' }
            $result.code='gitea_health_failed'
            $result.recovery='Inspect the managed Gitea log, correct the reported startup failure and retry.'
            $result.attempts=1
            $package = Read-RelayJson (Join-Path $Runtime 'offline/gitea.lock.json')
            $gitExec = & git.exe --exec-path
            if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve Git for the managed service.' }
            $gitRoot = [IO.Path]::GetFullPath((Join-Path $gitExec '../../..'))
            Add-RelayGitProcessPath (Join-Path $gitRoot 'usr/bin')
            $started = Start-RelayGitea $state $package '' -Offline
            $result.outcome = if ($state.ProcessActive) { 'waited-for-service' } else { 'restarted' }
            $state = $started
        }
        $result.status='available'
        $result.pid=$state.Pid
        $result.remote=$expected
        $result.code=$null
        $result.recovery=$null
    } catch { $result.message=$_.Exception.Message }
    finally {
        if ($lock) { $lock.Dispose() }
        $env:Path=$previousPath
    }
    [pscustomobject]$result
}

function Write-ClientReceipt($Result, [string]$ReportPath, [string]$Runtime) {
    . (Join-Path $Runtime 'scripts/package.ps1')
    $Result=[pscustomobject]$Result
    if (!$ReportPath) {
        $ReportPath=Join-Path $env:LOCALAPPDATA ("PlayableRelay/logs/client-" + $Result.action + "-" + [guid]::NewGuid().ToString('N') + ".json")
    }
    $file=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReportPath)
    $Result | Add-Member -NotePropertyName clientReceiptPath -NotePropertyValue $file
    Write-RelayJson $file $Result
    [Console]::WriteLine(($Result | ConvertTo-Json -Depth 10))
}

function Clear-ClientReadyReceipt([string]$Project, [string]$Runtime) {
    . (Join-Path $Runtime 'scripts/package.ps1')
    $root=(Get-Item -LiteralPath $Project).FullName.TrimEnd('\')
    $sha=[Security.Cryptography.SHA256]::Create()
    try { $key=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($root.ToUpperInvariant()))).Replace('-','') }
    finally { $sha.Dispose() }
    # Use the runtime's project mutex when invalidating a previous verification.
    $mutex=[Threading.Mutex]::new($false,('Local\PlayableRelay-Project-' + $key))
    try {
        try { $owned=$mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $owned=$true }
        if ($owned) {
            try {
                $marker=Get-RelayChildPath $root 'Saved/PlayableRelay/environment-ready.json'
                if ([IO.File]::Exists($marker)) { [IO.File]::Delete($marker) }
            }
            finally { $mutex.ReleaseMutex() }
        }
    } finally { $mutex.Dispose() }
}
