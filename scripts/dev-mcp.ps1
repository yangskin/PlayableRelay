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
. (Join-Path $PSScriptRoot 'history.ps1')
$lock = Get-Content -Raw -Encoding UTF8 (Join-Path $root 'offline/dev-mcp.lock.json') | ConvertFrom-Json
$projectFile = (Resolve-Path -LiteralPath $Project).Path
if (-not $projectFile.EndsWith('.uproject', [StringComparison]::OrdinalIgnoreCase)) { throw 'Project must be a .uproject file.' }
$projectDir = Split-Path -Parent $projectFile
if ((Get-Item -LiteralPath $projectDir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Linked project directory requires inspection: $projectDir" }
$projectFile = Get-RelayChildPath $projectDir ([IO.Path]::GetFileName($projectFile))
$projectDescriptor = Get-Content -Raw -Encoding UTF8 -LiteralPath $projectFile | ConvertFrom-Json
if (@($projectDescriptor.Plugins | Where-Object { $_.Name -eq 'UEEditorMCP' -and $_.Enabled -eq $false }).Count) { throw 'This project explicitly disables UEEditorMCP. Preserve that setting and enable it deliberately before retrying.' }
function Convert-RelayExtended([string]$Path) {
    if ($Path.StartsWith('\\?\')) { return $Path }
    if ($Path.StartsWith('\\')) { return '\\?\UNC\' + $Path.Substring(2) }
    return '\\?\' + $Path
}
if ($Action -eq 'Configure') { Add-RelayMcpGitRules $projectDir }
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


if ($Action -eq 'Configure') {
    $runtime = Get-RelayChildPath $projectDir '.playablerelay/runtime'
    & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') check $projectDir '.playablerelay/runtime'
    if ($LASTEXITCODE) { throw 'Unsafe project runtime path.' }
    if (Test-Path -LiteralPath (Join-Path $root 'release-manifest.json') -PathType Leaf) {
        $null = Test-RelayPackage $root
    } else { throw 'A verified release package is required to install or verify the project runtime.' }
    if ([IO.Directory]::Exists((Convert-RelayExtended $runtime))) {
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') runtime-verify $runtime $root
        if ($LASTEXITCODE) { throw 'Project runtime verification failed; preserve changes and use the managed update workflow.' }
    } else {
        $stageRelative = '.playablerelay/runtime-' + [guid]::NewGuid().ToString('N') + '.tmp'
        $stage = Get-RelayChildPath $projectDir $stageRelative
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') check $projectDir $stageRelative
        if ($LASTEXITCODE) { throw 'Unsafe runtime staging path.' }
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') runtime-copy $root $stage
        if ($LASTEXITCODE) { throw "Runtime staging failed; the incomplete stage is preserved at $stage" }
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') check $projectDir '.playablerelay/runtime'
        if ($LASTEXITCODE) { throw 'Unsafe project runtime path.' }
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') move $stage $runtime
        if ($LASTEXITCODE) { throw "Runtime publish failed; the stage is preserved at $stage" }
    }
}

$local = Get-RelayChildPath $projectDir '.playablerelay/mcp'

$generation = $null
$active = Get-RelayChildPath $projectDir '.playablerelay/mcp/generation.json'
if ([IO.File]::Exists($active)) {
    $generation=(Read-RelayJson $active).generation
    if ($generation -cnotmatch '^[a-f0-9]{64}$') { throw 'Invalid managed MCP generation.' }
}
function Get-McpChild([string]$Relative) {
    if ($generation -and $Relative -match '^(?:editor-|memory-|python-packages(?:/|$))') {
        $Relative = "generations/$generation/$Relative"
    }
    $relativePath = '.playablerelay/mcp/' + $Relative
    $path = Get-RelayChildPath $projectDir $relativePath
    & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') check $projectDir $relativePath
    if ($LASTEXITCODE -ne 0) { throw "Unsafe MCP path: $path" }
    return Convert-RelayExtended $path
}
function Move-McpAside([string]$Relative) {
    $source = Get-McpChild $Relative
    $aside = Get-McpChild ($Relative + '.incomplete-' + [guid]::NewGuid().ToString('N'))
    & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') move $source $aside
    if ($LASTEXITCODE -ne 0) { throw 'Unable to preserve incomplete MCP cache.' }
    Write-Host "MCP_INCOMPLETE_PRESERVED path=$aside"
}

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
            & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') extract $archive $stage $name | Out-Host
            if ($LASTEXITCODE -ne 0) { throw "Unable to extract verified $name source archive." }
            & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') move $stage $destination
            if ($LASTEXITCODE -ne 0) { throw 'Unable to publish extracted MCP sources.' }
            [IO.File]::WriteAllText((Get-McpChild ($destinationName + '/.relay-complete')), $entry.revision)
            & (Join-Path $PSScriptRoot 'remove-environment.ps1') -Action record-new-cache -ProjectDirectory $projectDir -OwnedPath (Join-Path $local $destinationName) | Out-Host
            if ($LASTEXITCODE) { throw "Failed to record removal inventory for $destinationName." }
        } finally { }
    }
    return $destination
}

if ($Action -eq 'VerifyMemory') {
    $memory = Get-McpChild ('memory-' + $lock.memory.revision)
    $editor = Get-McpChild ('editor-' + $lock.editor.revision + '/Python')
    $deps = Get-McpChild 'python-packages'
    $launcher = Get-McpChild 'launcher.py'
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
    foreach ($path in $memory,$editor,$deps,$launcher) { if (!(Test-Path -LiteralPath $path)) { throw "Run Configure first; missing $path" } }
    & $python (Join-Path $root 'tools/dev_mcp_verify.py') $deps $launcher $memory $editor $python $projectFile 'memory'
    if ($LASTEXITCODE -ne 0) { throw 'Memory MCP functional verification failed.' }
    $previousEngineRoot = $env:RELAY_VERIFY_ENGINE_ROOT
    try {
        $env:RELAY_VERIFY_ENGINE_ROOT = $EngineRoot
        & $python (Join-Path $root 'tools/dev_mcp_verify.py') $deps $launcher $memory $editor $python $projectFile 'editor-session'
        if ($LASTEXITCODE -ne 0) { throw 'Editor MCP functional verification failed.' }
    } finally {
        $env:RELAY_VERIFY_ENGINE_ROOT = $previousEngineRoot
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
        & $uv pip install --no-config --no-index --find-links (Get-McpChild ('memory-' + $lock.memory.revision + '/vendor')) --python $python --target $stage "mcp==$($lock.mcp_version)"
        if ($LASTEXITCODE -ne 0) { throw 'Offline MCP dependency installation failed.' }
        [IO.File]::WriteAllText(([IO.Path]::Combine($stage, '.relay-complete')), $lock.memory.revision)
        if (Test-Path -LiteralPath $deps) { Move-McpAside 'python-packages' }
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') move $stage $deps
        if ($LASTEXITCODE -ne 0) { throw 'Unable to publish MCP dependencies.' }
        & (Join-Path $PSScriptRoot 'remove-environment.ps1') -Action record-new-cache -ProjectDirectory $projectDir -OwnedPath (Join-Path $local 'python-packages') | Out-Host
        if ($LASTEXITCODE) { throw 'Failed to record the MCP dependency removal inventory.' }
    } finally { }
}
$plugin = Get-RelayChildPath $projectDir 'Plugins/UEEditorMCP'
$null = & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') check $projectDir 'Plugins/UEEditorMCP/.playablerelay-revision'
if ($LASTEXITCODE -ne 0) { throw 'Unsafe UEEditorMCP plugin path.' }
$marker = Convert-RelayExtended (Get-RelayChildPath $projectDir 'Plugins/UEEditorMCP/.playablerelay-revision')
$legacyRevision = '12f8327f3fb9efc54ab99758f80febd055ae4069'
$legacyMarker = $legacyRevision + ':ue59-compat-1'
$priorPluginRevision = $lock.editor.revision + ':ue59-support'
$portV1 = $lock.editor.revision + ':project-port-v1'
$portV2 = $lock.editor.revision + ':project-port-v2'
$portV3 = $lock.editor.revision + ':project-port-v3'
$pluginRevision = $lock.editor.revision + ':project-port-v4'
$installedRevision = ''
if (Test-Path -LiteralPath $plugin) {
    if (Test-Path -LiteralPath $marker) { $installedRevision = (Get-Content -Raw -LiteralPath $marker).Trim() }
    if ($installedRevision -notin $legacyMarker,$priorPluginRevision,$portV1,$portV2,$portV3,$pluginRevision) { throw "Existing UEEditorMCP plugin belongs to the project. Preserve it and reconcile with the 5.9 support version: $plugin" }
}
if ($installedRevision -ne $pluginRevision) {
    $pluginParent = Split-Path -Parent $plugin
    New-Item -ItemType Directory -Force -Path $pluginParent | Out-Null
    $stagePlugin = Get-McpChild ('.relay-plugin-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $stagePlugin | Out-Null
    & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') plugin $editor $stagePlugin $pluginRevision | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'UEEditorMCP compatibility preparation failed.' }
    if ($installedRevision -eq $legacyMarker) {
        $cache = $InstallerDirectory
        if (!$cache) { $cache=Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
        $previousArchive=Join-Path $cache "UEEditorMCP-$legacyRevision.zip"
        if (!(Test-Path -LiteralPath $previousArchive)) {
            if ($Offline) { throw "Supply the prior pinned source archive to verify local plugin ownership: $previousArchive" }
            & (Join-Path $root 'offline/fetch-release.ps1') -Uri "https://codeload.github.com/yangskin/UEEditorMCP/zip/$legacyRevision" -Sha256 'f229dede7506d98a9eb66fe35daa0344999ba42ef7e390193857e22555e18257' -Destination $previousArchive | Out-Host
        }
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') upgrade-legacy $previousArchive $plugin $stagePlugin $local
    } elseif ($installedRevision -in $priorPluginRevision,$portV1,$portV2,$portV3) {
        $cache = if ($InstallerDirectory) { $InstallerDirectory } else { Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') upgrade-legacy (Join-Path $cache $lock.editor.filename) $plugin $stagePlugin $local $installedRevision $lock.editor.sha256
    } else {
        & $python -I (Join-Path $root 'tools/dev_mcp_sources.py') move $stagePlugin $plugin
    }
    if ($LASTEXITCODE -ne 0) { throw 'Unable to publish UEEditorMCP plugin.' }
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
$memoryRoot = $projectDir
if ($projectDir.Length -ge 150) {
    if ($projectDir.StartsWith('\\')) { $memoryRoot = '\\?\UNC\' + $projectDir.Substring(2) }
    else { $memoryRoot = '\\?\' + $projectDir }
}
$projectArg = TomlString $memoryRoot
$memoryPath = TomlString $memory
$editorPython = Get-McpChild ('editor-' + $lock.editor.revision + '/Python')
$editorPath = TomlString $editorPython
$depsArg = TomlString $deps
$launcher = Get-McpChild 'launcher.py'
Copy-Item -LiteralPath (Join-Path $root 'tools/dev_mcp_launcher.py') -Destination $launcher -Force
Copy-Item -LiteralPath (Join-Path $root 'tools/task_memory_identity.py') -Destination (Get-McpChild 'task_memory_identity.py') -Force
Copy-Item -LiteralPath (Join-Path $root 'tools/ue_project_state.py') -Destination (Get-McpChild 'ue_project_state.py') -Force
Copy-Item -LiteralPath (Join-Path $root 'tools/ue_build_worker.py') -Destination (Get-McpChild 'ue_build_worker.py') -Force
Copy-Item -LiteralPath (Join-Path $root 'tools/ue_cpp_preflight.py') -Destination (Get-McpChild 'ue_cpp_preflight.py') -Force
Copy-Item -LiteralPath (Join-Path $root 'tools/ue_mcp_workflows.py') -Destination (Get-McpChild 'ue_mcp_workflows.py') -Force
Copy-Item -LiteralPath (Join-Path $root 'tools/ue_asset_contract.py') -Destination (Get-McpChild 'ue_asset_contract.py') -Force
Copy-Item -LiteralPath (Join-Path $root 'tools/ue_native_mcp.py') -Destination (Get-McpChild 'ue_native_mcp.py') -Force
$descriptorArg = TomlString $projectFile
$launcherArg = TomlString $launcher
$block = @"

# BEGIN PlayableRelay MCP
[mcp_servers.project-memory-mcp]
command = $p
args = [$launcherArg, $memoryPath, $depsArg, "servers.memory_server", "--root", $projectArg]
[mcp_servers.project-memory-mcp.env]
PYTHONUTF8 = "1"
MEMORY_MCP_NO_AUTO_REPAIR = "1"
MEMORY_MCP_NO_FALLBACK_SERVER = "1"
[mcp_servers.ue-editor-mcp]
command = $p
args = [$launcherArg, $editorPath, $depsArg, "ue_editor_mcp.server_unified"]
[mcp_servers.ue-editor-mcp.env]
PYTHONUTF8 = "1"
UE_MCP_PROJECT = $descriptorArg
# END PlayableRelay MCP
"@
[IO.File]::WriteAllText($config, $existing + $block + "`n", (New-Object Text.UTF8Encoding($false)))
$stdio = [ordered]@{mcpServers=[ordered]@{
    'ue-editor-mcp'=[ordered]@{command=$python;args=@($launcher,$editorPython,$deps,'ue_editor_mcp.server_unified');env=[ordered]@{UE_MCP_PROJECT=$projectFile;PYTHONUTF8='1'}}
    'project-memory-mcp'=[ordered]@{command=$python;args=@($launcher,$memory,$deps,'servers.memory_server','--root',$memoryRoot);env=[ordered]@{PYTHONUTF8='1';MEMORY_MCP_NO_AUTO_REPAIR='1';MEMORY_MCP_NO_FALLBACK_SERVER='1'}}
}}
[IO.File]::WriteAllText((Get-McpChild 'stdio.json'),($stdio | ConvertTo-Json -Depth 8),[Text.UTF8Encoding]::new($false))
foreach ($relative in '.mcp.json','.cursor/mcp.json','.codebuddy/mcp.json') {
    $client = Get-RelayChildPath $projectDir $relative
    $markerPath = if ($relative -eq '.mcp.json') { Get-McpChild 'claude-project.sha256' } else { Get-McpChild ($relative.Replace('/','-') + '.sha256') }
    if ((Test-Path -LiteralPath $client) -and (!(Test-Path -LiteralPath $markerPath) -or (Get-RelayFileDigest $client) -ine [IO.File]::ReadAllText($markerPath))) { continue }
    Set-RelayAtomicFile $client { param($temp) [IO.File]::WriteAllText($temp,($stdio | ConvertTo-Json -Depth 8)) }
    [IO.File]::WriteAllText($markerPath,(Get-RelayFileDigest $client))
}
$openCode = [ordered]@{
    '$schema' = 'https://opencode.ai/config.json'
    mcp = [ordered]@{ servers = [ordered]@{
        'project-memory-mcp' = [ordered]@{ type = 'local'; command = @($python,$launcher,$memory,$deps,'servers.memory_server','--root',$memoryRoot); environment = [ordered]@{ PYTHONUTF8 = '1'; MEMORY_MCP_NO_AUTO_REPAIR = '1' } }
        'ue-editor-mcp' = [ordered]@{ type = 'local'; command = @($python,$launcher,$editorPython,$deps,'ue_editor_mcp.server_unified'); environment = [ordered]@{ PYTHONUTF8 = '1'; UE_MCP_PROJECT = $projectFile } }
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
