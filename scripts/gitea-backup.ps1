# Snapshot a stopped instance. Restore is published only into a new instance directory.
function ConvertTo-RelaySnapshotPath([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    if ($full.StartsWith('\\?\')) { return $full }
    if ($full.StartsWith('\\')) { return '\\?\UNC\' + $full.Substring(2) }
    return '\\?\' + $full
}

function Copy-RelayGiteaTree([string]$Source,[string]$Target,[string]$Relative,$Hashes) {
    $folder = [IO.DirectoryInfo]::new($Source)
    if ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked backup path: $Source" }
    [IO.Directory]::CreateDirectory($Target) | Out-Null
    foreach ($item in $folder.EnumerateFileSystemInfos()) {
        $name = $Relative + $item.Name
        $copy = [IO.Path]::Combine($Target,$item.Name)
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked backup path: $name" }
        if ($item.Attributes -band [IO.FileAttributes]::Directory) {
            Copy-RelayGiteaTree $item.FullName $copy ($name + '/') $Hashes
        } else {
            [IO.File]::Copy($item.FullName,$copy)
            $stream = [IO.File]::OpenRead($copy)
            $sha = [Security.Cryptography.SHA256]::Create()
            try { $Hashes[$name] = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') }
            finally { $sha.Dispose(); $stream.Dispose() }
        }
    }
}

function Invoke-RelayGiteaSnapshot {
    param([ValidateSet('backup','restore')]$Action,[string]$Directory,[switch]$PlanOnly)
    $instance = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'PlayableRelay/gitea'))
    $snapshot = [IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Directory)).TrimEnd('\')
    if (($snapshot+'\').StartsWith($instance+'\',[StringComparison]::OrdinalIgnoreCase) -or
        ($instance+'\').StartsWith($snapshot+'\',[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Choose a snapshot directory outside the instance tree.'
    }
    if ($PlanOnly) { Write-Output "GITEA_SNAPSHOT_PLAN action=$Action instance=$instance snapshot=$snapshot"; return }
    $lock = Enter-RelayGiteaLock -Root $instance
    $stage = $null
    try {
        if ($Action -eq 'backup') {
            $state = Get-RelayGiteaState
            if (!$state.Exists -or $state.ProcessActive) { throw 'A coherent backup requires an existing stopped instance. Run git-service -ServiceAction stop first.' }
            $target = $snapshot
            $source = $instance
        } else {
            $target = $instance
            $source = Join-Path $snapshot 'payload'
            $manifest = [IO.File]::ReadAllText((ConvertTo-RelaySnapshotPath ([IO.Path]::Combine($snapshot,'snapshot.json')))) | ConvertFrom-Json
            if ($manifest.schema -ne 1 -or !$manifest.files) { throw 'Invalid Gitea snapshot manifest.' }
        }
        $targetIO = ConvertTo-RelaySnapshotPath $target
        if ([IO.Directory]::Exists($targetIO) -or [IO.File]::Exists($targetIO)) { throw "Destination already exists: $target. An empty destination path is required." }
        $parent = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($targetIO)).FullName
        $stage = [IO.Path]::Combine($parent,('.relay-snapshot-' + [guid]::NewGuid().ToString('N')))
        $payload = if ($Action -eq 'backup') { [IO.Path]::Combine($stage,'payload') } else { $stage }
        $hashes = @{}
        Copy-RelayGiteaTree (ConvertTo-RelaySnapshotPath $source) $payload '' $hashes
        if (!$hashes.ContainsKey('app.ini') -or !$hashes.ContainsKey('instance.json')) { throw 'Snapshot is missing its Gitea configuration or instance record.' }
        if ($Action -eq 'backup') {
            $receipt = @{schema=1;sourceRoot=$instance;createdUtc=[DateTime]::UtcNow.ToString('o');files=$hashes}
            [IO.File]::WriteAllText([IO.Path]::Combine($stage,'snapshot.json'),($receipt | ConvertTo-Json -Depth 4))
        } else {
            $expected = @($manifest.files.PSObject.Properties)
            if ($expected.Count -ne $hashes.Count) { throw 'Snapshot file count mismatch.' }
            foreach ($file in $expected) {
                if ($hashes[$file.Name] -ne $file.Value) { throw "Snapshot checksum mismatch: $($file.Name)" }
            }
            if ($manifest.sourceRoot -and $manifest.sourceRoot -ne $instance) {
                $ini = [IO.Path]::Combine($payload,'app.ini')
                $config = [IO.File]::ReadAllText($ini)
                # Gitea caches this absolute path even when launched with --work-path.
                $config = [regex]::Replace($config,'(?im)^WORK_PATH\s*=.*(?:\r?\n|$)','')
                [IO.File]::WriteAllText($ini,$config)
                [IO.File]::WriteAllText([IO.Path]::Combine($payload,'.restore-hooks-pending'),'')
            }
        }
        [IO.Directory]::Move($stage,$targetIO)
        Write-Output "GITEA_SNAPSHOT_READY action=$Action files=$($hashes.Count) path=$target"
    } finally {
        try {
            if ($stage -and [IO.Directory]::Exists($stage) -and [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($stage)) -eq $parent -and
                [IO.Path]::GetFileName($stage) -match '^\.relay-snapshot-[a-f0-9]{32}$') {
                foreach ($file in [IO.DirectoryInfo]::new($stage).EnumerateFiles('*','AllDirectories')) {
                    if ($file.IsReadOnly) { $file.IsReadOnly = $false }
                }
                [IO.Directory]::Delete($stage,$true)
            }
        } finally { $lock.Dispose() }
    }
}
