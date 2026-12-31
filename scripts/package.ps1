# Windows PowerShell 5.1. All state paths are relative to the selected project.
function Get-RelayCapabilityMap {
    $files = [ordered]@{
        'managed-state' = @('offline/managed.gitattributes')
        'deploy-skill' = @('skills/playablerelay-deploy/SKILL.md')
        'unreal-skills' = @('offline/skills.gitattributes') + @('blueprint','cpp','editor','fab','material','memory','niagara','python','sdd','validation','visual-review' |
            ForEach-Object { "skills/unreal-$_/SKILL.md" }) + @(
            'skills/unreal-asset-naming/references/locations.md',
            'skills/unreal-audio-generation/.gitignore', 'skills/unreal-audio-generation/SKILL.md',
            'skills/unreal-audio-generation/references/providers.md',
            'skills/unreal-audio-generation/references/production.md',
            'skills/unreal-audio-generation/references/unreal.md',
            'skills/unreal-audio-generation/scripts/audio.py',
            'skills/unreal-audio-generation/scripts/pcm.py',
            'skills/unreal-audio-generation/scripts/providers.py',
            'skills/unreal-blueprint/references/defaults.md',
            'skills/unreal-blueprint/references/graphs.md',
            'skills/unreal-blueprint/references/widgets.md',
            'skills/unreal-cpp/references/diagnostics.md',
            'skills/unreal-cpp/references/lifetime.md',
            'skills/unreal-cpp/references/navigation.md',
            'skills/unreal-cpp/references/reflection.md',
            'skills/unreal-editor/references/diagnostics.md',
            'skills/unreal-editor/references/levels.md',
            'skills/unreal-gameplay/references/actions.md',
            'skills/unreal-gameplay/references/first-game.md',
            'skills/unreal-gameplay/references/ownership.md',
            'skills/unreal-memory/references/protocol.md',
            'skills/unreal-model-generation/references/assetcustoms.md',
            'skills/unreal-model-generation/references/blender.md',
            'skills/unreal-model-generation/references/cloud.md',
            'skills/unreal-model-generation/references/conversion.md',
            'skills/unreal-project-sync/references/restore.md',
            'skills/unreal-ui-assembly/references/bindings.md',
            'skills/unreal-validation/references/play.md',
            'skills/unreal-gameplay/SKILL.md', 'skills/unreal-gameplay/references/round-switch.md',
            'skills/unreal-gameplay/references/network-and-abilities.md',
            'skills/unreal-ui-assembly/SKILL.md', 'skills/unreal-ui-assembly/references/reference-loop.md',
            'skills/unreal-ui-assembly/references/layout-and-input.md', 'skills/unreal-ui-assembly/scripts/verify_frames.py',
            'skills/unreal-ui-assembly/scripts/verify_textures.py',
            'skills/unreal-asset-naming/SKILL.md', 'skills/unreal-asset-naming/scripts/check_asset_name.py',
            'skills/unreal-model-generation/SKILL.md', 'skills/unreal-model-generation/scripts/generate.py',
            'skills/unreal-model-generation/scripts/prepare.py',
            'skills/unreal-model-generation/scripts/pipeline.py', 'skills/unreal-model-generation/scripts/blender_mcp.py',
            'skills/unreal-project-sync/SKILL.md', 'skills/unreal-project-sync/scripts/sync-project.ps1',
            'skills/unreal-project-sync/scripts/git-service.ps1', 'skills/unreal-project-sync/scripts/git-transfer.ps1')
        'asset-reimport' = @('skills/unreal-asset-reimport/.gitattributes', 'skills/unreal-asset-reimport/SKILL.md',
            'skills/unreal-asset-reimport/references/slots.md',
            'skills/unreal-asset-reimport/references/snapshot.md',
            'skills/unreal-asset-reimport/references/visuals.md',
            'skills/unreal-asset-reimport/scripts/assetcustoms.py',
            'skills/unreal-asset-reimport/scripts/snapshot_assets.py',
            'skills/unreal-asset-reimport/scripts/remap_imported_slots.py',
            'skills/unreal-asset-reimport/scripts/static_mesh_reimport.py',
            'skills/unreal-asset-reimport/scripts/animation_reimport.py')
        'offline-tools' = @('offline/check_runtime.py', 'offline/check_editor.py',
            'offline/tool-python.lock.json', 'offline/editor-python.lock.json')
    }
    return $files
}

function Get-RelayManagedRelative($Source) {
    if ($Source -eq 'offline/managed.gitattributes') { return '.playablerelay/.gitattributes' }
    if ($Source -eq 'offline/skills.gitattributes') { return '.agents/skills/.gitattributes' }
    if ($Source.StartsWith('skills/unreal-')) { return ('.agents/' + $Source) }
    return ('.playablerelay/' + $Source)
}

function Get-RelayChildPath($Root, [string]$Relative) {
    if (!$Relative -or $Relative.Contains('\') -or $Relative.Contains(':') -or
        $Relative.StartsWith('/') -or $Relative -match '(^|/)(\.{1,2}|)(/|$)') {
        throw "Invalid release path: $Relative"
    }
    $path = [IO.Path]::GetFullPath($Root)
    foreach ($component in $Relative.Split('/')) {
        if ($component -match '[<>|?*]' -or $component -match '[. ]$') {
            throw "Invalid path component: $component"
        }
        $path = Join-Path $path $component
        $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Linked path requires inspection: $path"
        }
    }
    return $path
}

function Get-RelayFileDigest($Path) {
    if ([IO.File]::Exists($Path)) {
        return (Get-FileHash -LiteralPath $Path -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
    }
    if (Test-Path -LiteralPath $Path) { throw "Expected file, found a directory: $Path" }
    return $null
}

function Read-RelayJson($Path) {
    return (ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($Path)) -ErrorAction Stop)
}

function Test-RelayPackage {
    param([Parameter(Mandatory)] [string]$PackageRoot)
    $manifest = Join-Path $PackageRoot 'release-manifest.json'
    $sources = @('relay.cmd', 'scripts/deploy.ps1', 'scripts/package.ps1', 'scripts/history.ps1', 'scripts/engine.ps1', 'seed-files.txt',
        'scripts/git-tools.ps1', 'scripts/gitea.ps1', 'scripts/gitea-backup.ps1', 'scripts/handoff.ps1',
        'scripts/project-workspace.ps1', 'scripts/dev-mcp.ps1', 'offline/dev-mcp.lock.json',
        'tools/dev_mcp_launcher.py','tools/dev_mcp_verify.py','tools/dev_mcp_sources.py','tools/task_memory.py','tools/mcp_tasks.py','tools/task_memory_identity.py',
        'tools/project_brief.py','scripts/project-brief.ps1',
        'scripts/remove-environment.ps1','scripts/managed-build-tools.ps1',
        'tools/run_sop.py','tools/sop_definition.py','tools/ue_actor_handoff.py','workflows/windows-playtest.lisp',
        'tools/ue_inspect.py','workflows/editor-regression.lisp',
        'offline/toolchain-git.lock.json', 'offline/toolchain-ue5.9-win64.v1.json',
        'offline/prepare-tool-python.ps1', 'offline/agent-setup.ps1', 'offline/agent-setup.py',
        'offline/uv.lock.json', 'offline/gitea.lock.json',
        'seed/AGENTS.md', 'offline/fetch-release.ps1', 'tools/verify_map.py', 'tools/ue_find_object.py',
        'tools/ue_package_playtest.py', 'tools/ue_list_editor_tools.py', 'tools/ue_native_mcp.py', 'tools/ue_playtest_prerequisites.ps1',
        'scripts/visuals.ps1','tools/ue_asset_request.py','tools/ue_mcp_workflows.py','tools/ue_mcp_client.py','tools/project_mcp_session.py','scripts/editor-workflow.ps1',
        'tools/ue_asset_contract.py','tools/ue_asset_process.py','tools/ue_mcp_capture.py','tools/ue_project_state.py','tools/ue_game_entry.py','tools/ue_play_checks.py','tools/mcp_runtime_upgrade.py',
        'tools/ue_build_worker.py','tools/ue_cpp_preflight.py',
        'tools/ue_live_asset.inl','tools/ue_game_entry.inl','tools/ue_pie_observe.inl','tools/ue_pie_generation.inl','offline/prepare-media-tools.ps1','offline/media-tools.lock.json')
    foreach ($group in (Get-RelayCapabilityMap).Values) { $sources += $group }
    $seedList = Join-Path $PackageRoot 'seed-files.txt'
    if (![IO.File]::Exists($seedList)) { throw 'Missing offline file: seed-files.txt. Extract the complete release ZIP.' }
    $sources += @([IO.File]::ReadAllLines($seedList) | ForEach-Object { 'seed/' + $_ })
    foreach ($example in 'snake-3d','drawbridge') {
        $exampleRoot = "examples/$example/"
        $sources += @($exampleRoot + 'files.txt'; $exampleRoot + 'tasks.md')
        $exampleList = Get-RelayChildPath $PackageRoot ($exampleRoot + 'files.txt')
        $sources += @([IO.File]::ReadAllLines($exampleList) | ForEach-Object { $exampleRoot + $_ })
    }
    $mapPath = Get-RelayChildPath $PackageRoot 'seed/Content/Maps/L_Empty.umap'
    if (![IO.File]::Exists($mapPath)) { throw 'Missing offline file: seed/Content/Maps/L_Empty.umap' }
    $stream = [IO.File]::OpenRead($mapPath)
    try {
        $magic = New-Object byte[] 4
        if ($stream.Read($magic, 0, 4) -ne 4 -or [BitConverter]::ToString($magic) -ne 'C1-83-2A-9E') {
            throw 'Invalid UE package: seed/Content/Maps/L_Empty.umap. Extract the release ZIP or run git lfs pull in the source checkout.'
        }
    } finally { $stream.Dispose() }
    if (![IO.File]::Exists($manifest)) {
        if (!(Test-Path -LiteralPath (Join-Path $PackageRoot '.git')) -or
            !(Test-Path -LiteralPath (Join-Path $PackageRoot 'pyproject.toml') -PathType Leaf) -or
            !(Test-Path -LiteralPath (Join-Path $PackageRoot 'tools/package.py') -PathType Leaf)) {
            throw 'Missing offline file: release-manifest.json. Extract the complete release ZIP.'
        }
        $hashes = [ordered]@{}
        foreach ($name in $sources) {
            $hashes[$name] = Get-RelayFileDigest (Get-RelayChildPath $PackageRoot $name)
            if (!$hashes[$name]) { throw "Missing source file: $name" }
        }
        return [pscustomobject]@{ schema = 1; version = 'source'; files = [pscustomobject]$hashes }
    }
    $release = Read-RelayJson $manifest
    if ($release.schema -ne 1 -or $release.platform -ne 'win-amd64' -or !$release.version) {
        throw 'Unsupported release-manifest.json. Extract a complete Windows release.'
    }
    foreach ($name in $sources) {
        if (!$release.files.PSObject.Properties[$name]) { throw "Missing release manifest entry: $name" }
    }
    foreach ($file in $release.files.PSObject.Properties) {
        $path = Get-RelayChildPath $PackageRoot $file.Name
        $actual = Get-RelayFileDigest $path
        if (!$actual) { throw "Missing offline file: $($file.Name). Extract it from the verified ZIP." }
        if ($file.Value -notmatch '^[0-9a-f]{64}$' -or $actual -ne $file.Value) {
            throw "SHA256 mismatch: $($file.Name). Extract it from the verified ZIP."
        }
    }
    return $release
}

function Get-RelayInstalledState($ProjectRoot) {
    $path = Get-RelayChildPath $ProjectRoot '.playablerelay/state/installed.json'
    if ([IO.File]::Exists($path)) {
        $state = Read-RelayJson $path
        if ($state.schema -ne 1) { throw "Unsupported update state: $path" }
        return $state
    }
    return [pscustomobject]@{ schema = 1; files = [pscustomobject]@{}; undo = @() }
}

function Get-RelayUpdatePlan {
    param([Parameter(Mandatory)] [string]$PackageRoot, [Parameter(Mandatory)] [string]$ProjectRoot,
        [string[]]$Capability)
    $release = Test-RelayPackage $PackageRoot
    $state = Get-RelayInstalledState $ProjectRoot
    $map = Get-RelayCapabilityMap
    if (!$Capability) { $Capability = @($map.Keys) }
    $groups = @((@('managed-state') + $Capability) | ForEach-Object { $_.Split(',') } | ForEach-Object { $_.Trim() } | Select-Object -Unique)
    foreach ($group in $groups) {
        if (!$map.Contains($group)) { throw "Unknown capability '$group'. Choose: $($map.Keys -join ', ')." }
        foreach ($source in $map[$group]) {
            $relative = Get-RelayManagedRelative $source
            $actual = Get-RelayFileDigest (Get-RelayChildPath $ProjectRoot $relative)
            $installed = $state.files.PSObject.Properties[$relative]
            $expected = $release.files.PSObject.Properties[$source].Value
            $status = if (!$installed -and !$actual) { 'add' }
                elseif (!$installed -or $installed.Value -ne $actual) { 'conflict' }
                elseif ($actual -eq $expected) { 'current' } else { 'replace' }
            [pscustomobject]@{ Capability = $group; Path = $relative; Status = $status
                Source = $source; Before = $actual; After = $expected }
        }
    }
}

function Set-RelayAtomicFile($Target, [scriptblock]$WriteTemp) {
    $folder = [IO.Path]::GetDirectoryName($Target)
    [IO.Directory]::CreateDirectory($folder) | Out-Null
    $temp = Join-Path $folder ('.relay-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        & $WriteTemp $temp
        if ([IO.File]::Exists($Target)) {
            # Windows PowerShell maps a null string argument to an empty path.
            [IO.File]::Replace($temp, $Target, [System.Management.Automation.Language.NullString]::Value)
        } else { [IO.File]::Move($temp, $Target) }
    } finally { if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) } }
}

function Write-RelayJson($Target, $Object) {
    $json = ConvertTo-Json -InputObject $Object -Depth 12
    Set-RelayAtomicFile $Target { param($temp) [IO.File]::WriteAllText($temp, $json) }
}

function Get-RelayBlobPath($ProjectRoot, $Digest) {
    if ($Digest -notmatch '^[a-f0-9]{64}$') { throw "Invalid update object digest: $Digest" }
    return (Get-RelayChildPath $ProjectRoot ('.playablerelay/state/blobs/' + $Digest))
}

function Save-RelayBlob($ProjectRoot, $Source, $Digest) {
    $blob = Get-RelayBlobPath $ProjectRoot $Digest
    if ((Get-RelayFileDigest $blob) -eq $Digest) { return }
    # Rebuild a damaged cache entry only from bytes that reproduce its digest.
    Set-RelayAtomicFile $blob {
        param($temp)
        [IO.File]::Copy($Source, $temp)
        if ((Get-RelayFileDigest $temp) -ne $Digest) { throw "Source changed while updating: $Source. Run the plan again." }
    }
}

function Open-RelayUpdateLock($ProjectRoot) {
    if (![IO.Directory]::Exists($ProjectRoot)) { throw "Missing project directory: $ProjectRoot" }
    $path = Get-RelayChildPath $ProjectRoot '.playablerelay/state/update.lock'
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path)) | Out-Null
    try { return (New-Object IO.FileStream($path, [IO.FileMode]::OpenOrCreate,
        [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 4096, [IO.FileOptions]::DeleteOnClose)) }
    catch { throw "Cannot lock the project update state: $($_.Exception.Message)" }
}

function Get-RelayManagedTarget($ProjectRoot, $Relative) {
    foreach ($sources in (Get-RelayCapabilityMap).Values) {
        foreach ($source in $sources) {
            if ($Relative -ceq (Get-RelayManagedRelative $source)) { return (Get-RelayChildPath $ProjectRoot $Relative) }
        }
    }
    throw "Unrecognized managed file in the update journal: $Relative"
}

function Complete-RelayTransaction($ProjectRoot, $Journal) {
    if ($Journal.schema -ne 1) { throw 'Unsupported update journal. Inspect .playablerelay/state/pending.json.' }
    # Check all files and backups before touching the first target.
    foreach ($entry in $Journal.entries) {
        $target = Get-RelayManagedTarget $ProjectRoot $entry.Path
        $actual = Get-RelayFileDigest $target
        if ($actual -ne $entry.After -and $actual -ne $entry.Before) { throw "Local customization conflict: $($entry.Path)" }
        if ($entry.After) {
            $blob = Get-RelayBlobPath $ProjectRoot $entry.After
            if ((Get-RelayFileDigest $blob) -ne $entry.After) { throw "Damaged update object: $($entry.After)" }
        }
    }
    foreach ($entry in $Journal.entries) {
        $target = Get-RelayManagedTarget $ProjectRoot $entry.Path
        $actual = Get-RelayFileDigest $target
        if ($actual -eq $entry.After) { continue } # Already completed before an interruption.
        if ($actual -ne $entry.Before) { throw "Local customization conflict: $($entry.Path)" }
        if ($entry.After) {
            $blob = Get-RelayBlobPath $ProjectRoot $entry.After
            Set-RelayAtomicFile $target { param($temp) [IO.File]::Copy($blob, $temp) }
        } else { [IO.File]::Delete($target) }
    }
    Write-RelayJson (Get-RelayChildPath $ProjectRoot '.playablerelay/state/installed.json') $Journal.afterState
    [IO.File]::Delete((Get-RelayChildPath $ProjectRoot '.playablerelay/state/pending.json'))
}

function Install-RelayCapabilities {
    param([Parameter(Mandatory)] [string]$PackageRoot, [Parameter(Mandatory)] [string]$ProjectRoot,
        [string[]]$Capability)
    # Verify before taking the project lock or creating its state directory.
    $release = Test-RelayPackage $PackageRoot
    $lock = Open-RelayUpdateLock $ProjectRoot
    try {
        $pending = Get-RelayChildPath $ProjectRoot '.playablerelay/state/pending.json'
        if ([IO.File]::Exists($pending)) {
            $transaction = Read-RelayJson $pending
            Complete-RelayTransaction $ProjectRoot $transaction
            Write-Output "RESUMED operation=$($transaction.operation) release=$($transaction.version)"
        }
        $plan = @(Get-RelayUpdatePlan $PackageRoot $ProjectRoot $Capability)
        $conflicts = @($plan | Where-Object Status -eq 'conflict')
        if ($conflicts.Count) { throw "Local customization conflict: $($conflicts.Path -join ', '). Select a different capability or reconcile these files." }
        $changes = @($plan | Where-Object Status -ne 'current')
        if (!$changes.Count) { return "CURRENT release=$($release.version)" }
        $before = Get-RelayInstalledState $ProjectRoot
        $files = [ordered]@{}
        foreach ($prop in $before.files.PSObject.Properties) { $files[$prop.Name] = $prop.Value }
        $entries = @(foreach ($item in $changes) {
            if ($item.Before) { Save-RelayBlob $ProjectRoot (Get-RelayManagedTarget $ProjectRoot $item.Path) $item.Before }
            Save-RelayBlob $ProjectRoot (Get-RelayChildPath $PackageRoot $item.Source) $item.After
            $files[$item.Path] = $item.After
            [pscustomobject]@{ Path = $item.Path; Before = $item.Before; After = $item.After }
        })
        $after = [pscustomobject]@{ schema = 1; files = $files; undo = $entries }
        $journal = [pscustomobject]@{ schema = 1; operation = 'update'; version = $release.version
            beforeState = $before; afterState = $after; entries = $entries }
        Write-RelayJson $pending $journal
        Complete-RelayTransaction $ProjectRoot $journal
        return "UPDATED release=$($release.version) files=$($changes.Count)"
    } finally { $lock.Dispose() }
}

function Undo-RelayUpdate {
    param([Parameter(Mandatory)] [string]$ProjectRoot)
    $lock = Open-RelayUpdateLock $ProjectRoot
    try {
        $pending = Get-RelayChildPath $ProjectRoot '.playablerelay/state/pending.json'
        if ([IO.File]::Exists($pending)) {
            $inProgress = Read-RelayJson $pending
            if ($inProgress.operation -eq 'rollback') {
                Complete-RelayTransaction $ProjectRoot $inProgress
                return 'ROLLED_BACK resumed=yes'
            }
            $entries = @($inProgress.entries)
            $restored = $inProgress.beforeState
            $current = $inProgress.afterState
        } else {
            $current = Get-RelayInstalledState $ProjectRoot
            $entries = @($current.undo)
            if (!$entries.Count) { throw 'No update to roll back.' }
            $files = [ordered]@{}
            foreach ($prop in $current.files.PSObject.Properties) { $files[$prop.Name] = $prop.Value }
            foreach ($entry in $entries) {
                $actual = Get-RelayFileDigest (Get-RelayManagedTarget $ProjectRoot $entry.Path)
                if ($actual -ne $entry.After) { throw "Local customization conflict: $($entry.Path)" }
                if ($entry.Before) { $files[$entry.Path] = $entry.Before } else { $files.Remove($entry.Path) }
            }
            $restored = [pscustomobject]@{ schema = 1; files = $files; undo = @() }
        }
        $inverse = @(foreach ($entry in $entries) {
            [pscustomobject]@{ Path = $entry.Path; Before = $entry.After; After = $entry.Before }
        })
        $journal = [pscustomobject]@{ schema = 1; operation = 'rollback'; version = 'previous'
            beforeState = $current; afterState = $restored; entries = $inverse }
        Write-RelayJson $pending $journal
        Complete-RelayTransaction $ProjectRoot $journal
        return "ROLLED_BACK files=$($entries.Count)"
    } finally { $lock.Dispose() }
}


function Copy-RelaySeedFile([string]$From, [string]$Target, [string]$Name, [string]$Module) {
    Set-RelayAtomicFile $target {
        param($temp)
        if ($module -ne 'RelaySeed' -and [IO.Path]::GetExtension($name) -in '.ini','.cs','.cpp','.h','.uproject') {
            $content=[IO.File]::ReadAllText($from).Replace('RelaySeed',$module)
            [IO.File]::WriteAllText($temp,$content)
        } else { [IO.File]::Copy($from,$temp) }
    }
}
