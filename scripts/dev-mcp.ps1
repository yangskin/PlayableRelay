[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('Configure','Verify','VerifyMemory')][string]$Action,
    [Parameter(Mandatory=$true)][string]$Project,
    [string]$EngineRoot,
    [string]$InstallerDirectory,
    [switch]$Offline
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'package.ps1')
$lock = Get-Content -Raw -Encoding UTF8 (Join-Path $root 'offline/dev-mcp.lock.json') | ConvertFrom-Json
$projectFile = (Resolve-Path -LiteralPath $Project).Path
if (-not $projectFile.EndsWith('.uproject', [StringComparison]::OrdinalIgnoreCase)) { throw 'Project must be a .uproject file.' }
$projectDir = Split-Path -Parent $projectFile
if ((Get-Item -LiteralPath $projectDir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked project directory requires inspection: $projectDir" }
$projectFile = Get-RelayChildPath $projectDir ([IO.Path]::GetFileName($projectFile))
$projectDescriptor = Get-Content -Raw -Encoding UTF8 -LiteralPath $projectFile | ConvertFrom-Json
if (@($projectDescriptor.Plugins | Where-Object { $_.Name -eq 'UEEditorMCP' -and $_.Enabled -eq $false }).Count) { throw 'This project explicitly disables UEEditorMCP. Preserve that setting and enable it deliberately before retrying.' }
$local = Get-RelayChildPath $projectDir '.playablerelay/mcp'
function Get-McpChild([string]$Relative) { return Get-RelayChildPath $projectDir ('.playablerelay/mcp/' + $Relative) }
function Move-McpAside([string]$Relative) {
    $source = Get-McpChild $Relative
    $aside = Get-McpChild ($Relative + '.incomplete-' + [guid]::NewGuid().ToString('N'))
    Move-Item -LiteralPath $source -Destination $aside
    Write-Host "MCP_INCOMPLETE_PRESERVED path=$aside"
}
$uvLock = Get-Content -Raw -Encoding UTF8 (Join-Path $root 'offline/uv.lock.json') | ConvertFrom-Json
$pythonLock = (Get-Content -Raw -Encoding UTF8 (Join-Path $root 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive
$uv = Join-Path $env:LOCALAPPDATA ("PlayableRelay/runtimes/uv-$($uvLock.version)/uv.exe")
$python = Join-Path $env:LOCALAPPDATA ("PlayableRelay/runtimes/python-$($pythonLock.version)/python.exe")
if (!(Test-Path -LiteralPath $uv)) { $candidate = Get-Command uv.exe -CommandType Application -ErrorAction SilentlyContinue; if ($candidate) { $uv = $candidate.Source } }
if (!(Test-Path -LiteralPath $python) -and $Action -eq 'Configure') {
    & (Join-Path $root 'offline/prepare-tool-python.ps1') -Offline:$Offline -InstallerDirectory $InstallerDirectory | Out-Host
}
if (!(Test-Path -LiteralPath $python) -or ($Action -eq 'Configure' -and !(Test-Path -LiteralPath $uv))) { throw 'Run agent-setup first to prepare uv and tool Python, then rerun this command.' }
& $python -I -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 11) else 1)'
if ($LASTEXITCODE) { throw 'MCP runtime requires the Phase1 CPython 3.11 tool runtime; run agent-setup and retry.' }

function Get-Source($entry, $name) {
    $cache = $InstallerDirectory
    if (!$cache) { $cache = Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
    $archive = Join-Path $cache $entry.filename
    if (!(Test-Path -LiteralPath $archive)) {
        if ($Offline) { throw "Missing offline source archive: $archive" }
        & (Join-Path $root 'offline/fetch-release.ps1') -Uri $entry.url -Sha256 $entry.sha256 -Destination $archive | Out-Host
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $entry.sha256) { throw "Source archive SHA256 mismatch: $archive" }
    $destinationName = $name + '-' + $entry.revision
    $destination = Get-McpChild $destinationName
    $sourceMarker = Get-McpChild ($destinationName + '/.relay-complete')
    if ((Test-Path -LiteralPath $sourceMarker) -and (Get-Content -Raw -LiteralPath $sourceMarker).Trim() -ne $entry.revision) { throw "Unexpected source marker: $sourceMarker" }
    if (!(Test-Path -LiteralPath $sourceMarker)) {
        if (Test-Path -LiteralPath $destination) { Move-McpAside $destinationName }
        $stage = Get-McpChild ('.stage-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $stage | Out-Null
        try {
            Expand-Archive -LiteralPath $archive -DestinationPath $stage
            $source = @(Get-ChildItem -LiteralPath $stage -Directory)
            if ($source.Count -ne 1) { throw "Unexpected archive layout: $archive" }
            Move-Item -LiteralPath $source[0].FullName -Destination $destination
            [IO.File]::WriteAllText((Get-McpChild ($destinationName + '/.relay-complete')), $entry.revision)
        } finally { }
    }
    return $destination
}

if ($Action -eq 'VerifyMemory') {
    $memory = Get-McpChild ('memory-' + $lock.memory.revision)
    $editor = Get-McpChild ('editor-' + $lock.editor.revision + '/Python')
    $deps = Get-McpChild 'python-packages'
    $launcher = Get-McpChild 'launcher.py'
    $null = Get-RelayChildPath $projectDir '.codex/config.toml'
    foreach ($path in $memory,$editor,$deps,$launcher) { if (!(Test-Path -LiteralPath $path)) { throw "Run Configure first; missing $path" } }
    & $python (Join-Path $root 'tools/dev_mcp_verify.py') $deps $launcher $memory $editor $python $projectFile 'memory'
    if ($LASTEXITCODE -ne 0) { throw 'Memory MCP functional verification failed.' }
    return
}
if ($Action -eq 'Verify') {
    if (!$EngineRoot) { throw 'Verify requires -EngineRoot and an already built editor target.' }
    $exe = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
    if (!(Test-Path -LiteralPath $exe)) { throw "Missing UnrealEditor: $exe" }
    $memory = Get-McpChild ('memory-' + $lock.memory.revision)
    $editor = Get-McpChild ('editor-' + $lock.editor.revision + '/Python')
    $deps = Get-McpChild 'python-packages'
    $launcher = Get-McpChild 'launcher.py'
    $null = Get-RelayChildPath $projectDir '.codex/config.toml'
    foreach ($path in $memory,$editor,$deps,$launcher) { if (!(Test-Path -LiteralPath $path)) { throw "Run Configure first; missing $path" } }
    $listeners = @(Get-NetTCPConnection -LocalPort 55558 -State Listen -ErrorAction SilentlyContinue)
    if ($listeners.Count) { throw 'Port 55558 is already in use; close the other editor or verify later. No existing editor will be controlled.' }
    $process = Start-Process -FilePath $exe -ArgumentList @('"' + $projectFile + '"', '-NoSplash', '-NoSound', '-Unattended') -WindowStyle Hidden -PassThru
    try {
        $deadline = [DateTime]::UtcNow.AddMinutes(4)
        $ready = $false
        while ([DateTime]::UtcNow -lt $deadline) {
            $process.Refresh()
            if ($process.HasExited) { throw "Editor exited before MCP became ready: $($process.ExitCode)" }
            $listeners = @(Get-NetTCPConnection -LocalPort 55558 -State Listen -ErrorAction SilentlyContinue)
            if ($listeners.Count) {
                if (@($listeners | Where-Object { $_.OwningProcess -ne $process.Id }).Count) { throw 'Another process claimed MCP port 55558; refusing to control it.' }
                $ready = $true; break
            }
            Start-Sleep -Seconds 2
        }
        if (!$ready) { throw 'Editor MCP did not listen on port 55558 before the timeout.' }
        & $python (Join-Path $root 'tools/dev_mcp_verify.py') $deps $launcher $memory $editor $python $projectFile 'all'
        if ($LASTEXITCODE -ne 0) { throw 'MCP functional verification failed.' }
    } finally {
        $process.Refresh()
        if (!$process.HasExited) { Stop-Process -Id $process.Id -Force }
    }
    return
}
New-Item -ItemType Directory -Force -Path $local | Out-Null
$memory = Get-Source $lock.memory 'memory'
$editor = Get-Source $lock.editor 'editor'
$deps = Get-McpChild 'python-packages'
$depsMarker = Get-McpChild 'python-packages/.relay-complete'
if ((Test-Path -LiteralPath $depsMarker) -and (Get-Content -Raw -LiteralPath $depsMarker).Trim() -ne $lock.memory.revision) { throw "Unexpected dependency marker: $depsMarker" }
if (!(Test-Path -LiteralPath $depsMarker)) {
    $stage = Get-McpChild ('.deps-' + [guid]::NewGuid().ToString('N'))
    try {
        & $uv pip install --no-config --no-index --find-links (Join-Path $memory 'vendor') --python $python --target $stage "mcp==$($lock.mcp_version)"
        if ($LASTEXITCODE -ne 0) { throw 'Offline MCP dependency installation failed.' }
        [IO.File]::WriteAllText((Join-Path $stage '.relay-complete'), $lock.memory.revision)
        if (Test-Path -LiteralPath $deps) { Move-McpAside 'python-packages' }
        Move-Item -LiteralPath $stage -Destination $deps
    } finally { }
}
$plugin = Get-RelayChildPath $projectDir 'Plugins/UEEditorMCP'
$marker = Get-RelayChildPath $projectDir 'Plugins/UEEditorMCP/.playablerelay-revision'
$pluginRevision = $lock.editor.revision + ':ue59-compat-1'
if (Test-Path -LiteralPath $plugin) {
    if (!(Test-Path -LiteralPath $marker) -or (Get-Content -Raw -LiteralPath $marker).Trim() -ne $pluginRevision) { throw "Existing UEEditorMCP plugin is not managed by this release: $plugin" }
} else {
    $pluginParent = Split-Path -Parent $plugin
    New-Item -ItemType Directory -Force -Path $pluginParent | Out-Null
    $stagePlugin = Get-McpChild ('.relay-plugin-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $stagePlugin | Out-Null
    try {
    foreach ($item in 'Source','UEEditorMCP.uplugin','LICENSE') { Copy-Item -LiteralPath (Join-Path $editor $item) -Destination $stagePlugin -Recurse }
    # UE 5.8+ stores FJsonObject field names as shared strings. Convert the
    # key explicitly for the upstream API expecting FString.
    $graph = Join-Path $stagePlugin 'Source/UEEditorMCP/Private/Actions/GraphActions.cpp'
    $graphText = [IO.File]::ReadAllText($graph)
    $old = 'FMCPCommonUtils::FindPin(FuncNode, DefaultPair.Key, EGPD_Input)'
    if (!$graphText.Contains($old)) { throw 'UEEditorMCP compatibility patch did not match the locked source.' }
    $graphText = $graphText.Replace($old, 'FMCPCommonUtils::FindPin(FuncNode, FString(*DefaultPair.Key), EGPD_Input)')
    [IO.File]::WriteAllText($graph, $graphText, (New-Object Text.UTF8Encoding($false)))
    $material = Join-Path $stagePlugin 'Source/UEEditorMCP/Private/Actions/MaterialActions.cpp'
    $materialText = [IO.File]::ReadAllText($material)
    $oldMaterial = 'IsInvalidMaterialParameterName(Pair.Key)'
    if (!$materialText.Contains($oldMaterial)) { throw 'UEEditorMCP material compatibility patch did not match the locked source.' }
    $materialText = $materialText.Replace($oldMaterial, 'IsInvalidMaterialParameterName(FString(*Pair.Key))')
    $oldProperty = 'const FString& PropName = Pair.Key;'
    if (!$materialText.Contains($oldProperty)) { throw 'UEEditorMCP property compatibility patch did not match the locked source.' }
    $materialText = $materialText.Replace($oldProperty, 'const FString PropName(*Pair.Key);')
    [IO.File]::WriteAllText($material, $materialText, (New-Object Text.UTF8Encoding($false)))
    $node = Join-Path $stagePlugin 'Source/UEEditorMCP/Private/Actions/NodeActions.cpp'
    $nodeText = [IO.File]::ReadAllText($node)
    $nodePatches = @(
        @('const FString PinName = Pair.Key;', 'const FString PinName(*Pair.Key);'),
        @('FindPin(MakeStructNode, Pair.Key, EGPD_Input)', 'FindPin(MakeStructNode, FString(*Pair.Key), EGPD_Input)'),
        @('FindPin(AsyncNode, Pair.Key, EGPD_Input)', 'FindPin(AsyncNode, FString(*Pair.Key), EGPD_Input)'),
        @('FindPin(NewNode, PinPair.Key, EGPD_Input)', 'FindPin(NewNode, FString(*PinPair.Key), EGPD_Input)')
    )
    foreach ($change in $nodePatches) {
        if (!$nodeText.Contains($change[0])) { throw 'UEEditorMCP node compatibility patch did not match the locked source.' }
        $nodeText = $nodeText.Replace($change[0], $change[1])
    }
    [IO.File]::WriteAllText($node, $nodeText, (New-Object Text.UTF8Encoding($false)))
    $descriptor = Join-Path $stagePlugin 'UEEditorMCP.uplugin'
    $json = Get-Content -Raw -Encoding UTF8 -LiteralPath $descriptor | ConvertFrom-Json
    $json | Add-Member -NotePropertyName EnabledByDefault -NotePropertyValue $true -Force
    [IO.File]::WriteAllText($descriptor, ($json | ConvertTo-Json -Depth 20), (New-Object Text.UTF8Encoding($false)))
    [IO.File]::WriteAllText((Join-Path $stagePlugin '.playablerelay-revision'), $pluginRevision)
    Move-Item -LiteralPath $stagePlugin -Destination $plugin
    } finally { }
}
$config = Get-RelayChildPath $projectDir '.codex/config.toml'
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $config) | Out-Null
$existing = if (Test-Path -LiteralPath $config) { [IO.File]::ReadAllText($config) } else { '' }
$begin = '# BEGIN PlayableRelay MCP'
$end = '# END PlayableRelay MCP'
$pattern = '(?ms)^# BEGIN PlayableRelay MCP\r?\n.*?^# END PlayableRelay MCP\r?\n?'
if ($existing.Contains($begin) -xor $existing.Contains($end)) { throw "Incomplete managed block in $config" }
$existing = [regex]::Replace($existing, $pattern, '')
if ($existing -match '(?m)^\[mcp_servers\.(project-memory-mcp|ue-editor-mcp)(\.|\])') { throw "Existing MCP configuration requires manual reconciliation: $config" }
function TomlString($s) { return '"' + $s.Replace('\','\\').Replace('"','\"') + '"' }
$p = TomlString $python
$projectArg = TomlString $projectDir
$memoryPath = TomlString $memory
$editorPath = TomlString (Join-Path $editor 'Python')
$depsArg = TomlString $deps
$launcher = Get-McpChild 'launcher.py'
Copy-Item -LiteralPath (Join-Path $root 'tools/dev_mcp_launcher.py') -Destination $launcher -Force
$launcherArg = TomlString $launcher
$block = @"

# BEGIN PlayableRelay MCP
[mcp_servers.project-memory-mcp]
command = $p
args = [$launcherArg, $memoryPath, $depsArg, "servers.memory_server", "--root", $projectArg]
[mcp_servers.project-memory-mcp.env]
PYTHONUTF8 = "1"
MEMORY_MCP_NO_AUTO_REPAIR = "1"
[mcp_servers.ue-editor-mcp]
command = $p
args = [$launcherArg, $editorPath, $depsArg, "ue_editor_mcp.server_unified"]
[mcp_servers.ue-editor-mcp.env]
PYTHONUTF8 = "1"
# END PlayableRelay MCP
"@
[IO.File]::WriteAllText($config, $existing + $block + "`n", (New-Object Text.UTF8Encoding($false)))
$openCode = [ordered]@{
    '$schema' = 'https://opencode.ai/config.json'
    mcp = [ordered]@{ servers = [ordered]@{
        'project-memory-mcp' = [ordered]@{ type = 'local'; command = @($python,$launcher,$memory,$deps,'servers.memory_server','--root',$projectDir); environment = [ordered]@{ PYTHONUTF8 = '1'; MEMORY_MCP_NO_AUTO_REPAIR = '1' } }
        'ue-editor-mcp' = [ordered]@{ type = 'local'; command = @($python,$launcher,(Join-Path $editor 'Python'),$deps,'ue_editor_mcp.server_unified'); environment = [ordered]@{ PYTHONUTF8 = '1' } }
    } }
}
$openCodeText = $openCode | ConvertTo-Json -Depth 12
$export = Get-McpChild 'opencode.json'
[IO.File]::WriteAllText($export, $openCodeText + "`n", (New-Object Text.UTF8Encoding($false)))
$openCodeProject = Get-RelayChildPath $projectDir 'opencode.json'
$openCodeJsonc = Get-RelayChildPath $projectDir 'opencode.jsonc'
$openCodeMarker = Get-McpChild 'opencode-project.sha256'
$canWrite = !(Test-Path -LiteralPath $openCodeProject) -and !(Test-Path -LiteralPath $openCodeJsonc)
if ((Test-Path -LiteralPath $openCodeProject) -and (Test-Path -LiteralPath $openCodeMarker) -and !(Test-Path -LiteralPath $openCodeJsonc)) {
    $canWrite = ((Get-FileHash -LiteralPath $openCodeProject).Hash -eq (Get-Content -Raw -LiteralPath $openCodeMarker).Trim())
}
if ($canWrite) {
    [IO.File]::WriteAllText($openCodeProject, $openCodeText + "`n", (New-Object Text.UTF8Encoding($false)))
    [IO.File]::WriteAllText($openCodeMarker, (Get-FileHash -LiteralPath $openCodeProject).Hash)
    Write-Output "OPENCODE_CONFIGURED path=$openCodeProject"
} else { Write-Output "OPENCODE_EXPORT path=$export (existing project configuration preserved)" }
Write-Output "MCP_CONFIGURED project=$projectFile config=$config"
