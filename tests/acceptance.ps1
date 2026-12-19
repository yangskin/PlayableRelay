# Maintenance acceptance using fixed fixtures in disposable projects. Leaves evidence on disk.
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Archive,
    [string] $EngineRoot = $env:UE_5_9_ROOT,
    [Parameter(Mandatory)] [string] $InstallerDirectory,
    [string] $OutputDirectory,
    [switch] $ResumeRecovery
)
$ErrorActionPreference = 'Stop'
$zip = (Get-Item -LiteralPath $Archive).FullName
$sidecar = (Get-Content -Raw -LiteralPath ($zip + '.sha256')).Trim().Split(' ')[0]
$hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
if ($hash -ine $sidecar) { throw "Archive SHA256 mismatch: $zip" }
if ($ResumeRecovery -and !$OutputDirectory) { throw 'Select the existing acceptance directory with -OutputDirectory.' }
if (!$OutputDirectory) { $OutputDirectory = Join-Path ([IO.Path]::GetTempPath()) ('PlayableRelay-acceptance-' + [guid]::NewGuid().ToString('N').Substring(0,8)) }
$work = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
if (!$ResumeRecovery -and (Test-Path -LiteralPath $work)) { throw "Use a new output directory: $work" }
for ($ancestor = [IO.Directory]::GetParent($work); $ancestor; $ancestor = $ancestor.Parent) {
    foreach ($marker in '.git','.svn','.p4config','p4config.txt') {
        if (Test-Path -LiteralPath (Join-Path $ancestor.FullName $marker)) {
            throw "The first-save fixture needs a directory outside an existing version-control workspace: $($ancestor.FullName)"
        }
    }
}
$package = Join-Path $work 'release'
$game = Join-Path $work 'First Game'
$clone = Join-Path $work 'Restored Game'
$descriptor = 'RelaySeed.uproject'
$mapPath = 'Content/Maps/RelayStart.umap'
$materialPath = 'Content/RelayEdits/CubeColor.uasset'
$report = [ordered]@{ zip = $zip; sha256 = $hash; workspace = $work; stages = [ordered]@{} }
if ($ResumeRecovery) {
    $previous = Get-Content -Raw -LiteralPath (Join-Path $work 'acceptance.json') | ConvertFrom-Json
    if ($previous.sha256 -ine $hash -or $previous.workspace -ne $work -or
        $previous.stages.'repeat attach with uncommitted creator edits' -ne 'passed') {
        throw 'Expected this exact release and successful source-project acceptance before retrying the independent checkout.'
    }
    foreach ($field in $previous.PSObject.Properties) {
        if ($field.Name -ne 'stages') { $report[$field.Name] = $field.Value }
    }
    foreach ($stage in $previous.stages.PSObject.Properties) { $report.stages[$stage.Name] = $stage.Value }
    if (Test-Path -LiteralPath $clone) { $clone = Join-Path $work ('Restored Game ' + [guid]::NewGuid().ToString('N').Substring(0,8)) }
}
[IO.Directory]::CreateDirectory($work) | Out-Null
Write-Output "ACCEPTANCE_DIR=$work"

function Run-Relay([string[]] $Arguments) {
    & (Join-Path $package 'relay.cmd') @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "relay.cmd $($Arguments[0]) exited $LASTEXITCODE" }
}
function Run-Git([string] $Directory, [string[]] $Arguments) {
    $result = & git -C $Directory @Arguments
    if ($LASTEXITCODE -ne 0) { throw "git $($Arguments[0]) exited $LASTEXITCODE" }
    return $result
}
function Record([string] $Name, [scriptblock] $Body) {
    if ($ResumeRecovery -and $Name -ne 'recover independent checkout with LFS bodies') {
        if ($report.stages[$Name] -ne 'passed') { throw "Required stage has not passed: $Name" }
        return
    }
    Write-Output "RUN $Name"
    $report.stages[$Name] = 'started'
    try {
        & $Body
        $report.stages[$Name] = 'passed'
        Write-Output "PASS $Name"
    } catch {
        $report.stages[$Name] = "failed: $($_.Exception.Message)"
        throw
    } finally {
        [IO.File]::WriteAllText((Join-Path $work 'acceptance.json'), ($report | ConvertTo-Json -Depth 6))
    }
}
function Install-Fixture([string] $Folder) {
    $resolved = (Get-Item -LiteralPath $Folder).FullName
    if ((Split-Path -Parent $resolved) -ne $work -or (Split-Path -Leaf $resolved) -notmatch '^(First Game|Restored Game( [0-9a-f]{8})?)$') { throw 'Fixture project must be a disposable acceptance project.' }
    $source = Join-Path $resolved 'Source/RelaySeed/Private/SeedPlayTest.cpp'
    $build = Join-Path $resolved 'Source/RelaySeed/RelaySeed.Build.cs'
    $text = [IO.File]::ReadAllText($source)
    $anchor = '    if (!AutomationOpenMap(Map)) { return false; }'
    if (($text.Split(@($anchor), [StringSplitOptions]::None).Count -ne 2) -or $text.Contains('RelayAcceptanceFixed')) { throw 'Unexpected test source; refuse fixture injection.' }
    $include = '#include "Misc/AutomationTest.h"'
    if ($text.Split(@($include), [StringSplitOptions]::None).Count -ne 2) { throw 'Unexpected test include anchor.' }
    $text = $text.Replace($include, ($include + "`n#include `"IPythonScriptPlugin.h`""))
    $hook = @'
    IPythonScriptPlugin* Python = IPythonScriptPlugin::Get();
    if (!TestTrue(TEXT("Fixed acceptance Python plugin available"), Python != nullptr)) { return false; }
    if (!TestTrue(TEXT("Fixed acceptance fixture passed"), Python->ExecPythonCommand(TEXT("import unreal; exec(open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + '/RelayAcceptanceFixed/hook.py', encoding='utf-8-sig').read())")))) { return false; }
'@
    # Compile the exact example delivered to the project. Never inject creator-edited text.
    $reference = 'skills/unreal-gameplay/references/round-switch.md'
    $installed = Join-Path $resolved ".agents/$reference"
    if ((Get-FileHash -LiteralPath $installed).Hash -ne (Get-FileHash -LiteralPath (Join-Path $package $reference)).Hash) {
        throw 'Installed gameplay example differs from the verified release.'
    }
    $blocks = [regex]::Matches([IO.File]::ReadAllText($installed), '(?ms)^```cpp\r?\n(.+?)^```\r?$')
    if ($blocks.Count -ne 1) { throw 'Expected one C++ example in the gameplay skill.' }
    $example = $blocks[0].Groups[1].Value
    $checks = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'gameplay_switch.inl'))
    $declaration = 'IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRelaySeedPlayTest,'
    if (!$text.Contains($declaration)) { throw 'Unexpected gameplay fixture anchor.' }
    $text = $text.Replace($declaration, ($example + "`n" + $checks + "`n" + $declaration))
    $hook += "`n    if (!CheckRoundSwitch(*this)) { return false; }"
    [IO.File]::WriteAllText($source, $text.Replace($anchor, ($hook + "`n" + $anchor)))
    $buildText = [IO.File]::ReadAllText($build)
    $buildAnchor = '"UnrealEd", "ImageCore", "RHI"'
    if ($buildText.Split(@($buildAnchor), [StringSplitOptions]::None).Count -ne 2) { throw 'Unexpected Build.cs anchor.' }
    [IO.File]::WriteAllText($build, $buildText.Replace($buildAnchor, '"UnrealEd", "ImageCore", "RHI", "PythonScriptPlugin"'))
    $projectFile = Join-Path $resolved $descriptor
    $projectJson = Get-Content -Raw -Encoding UTF8 $projectFile | ConvertFrom-Json
    if (@($projectJson.Plugins | Where-Object Name -eq 'PythonScriptPlugin').Count) { throw 'Existing PythonScriptPlugin declaration requires manual inspection.' }
    $projectJson.Plugins = @($projectJson.Plugins) + @([pscustomobject]@{Name='PythonScriptPlugin';Enabled=$true;TargetAllowList=@('Editor')})
    [IO.File]::WriteAllText($projectFile, ($projectJson | ConvertTo-Json -Depth 20))
    $fixed = Join-Path $resolved 'Saved/RelayAcceptanceFixed'
    if (Test-Path -LiteralPath $fixed) { throw 'Fixture directory already exists.' }
    [IO.Directory]::CreateDirectory($fixed) | Out-Null
    Copy-Item (Join-Path $PSScriptRoot 'acceptance_editor_hook.py') (Join-Path $fixed 'hook.py')
    Copy-Item (Join-Path $PSScriptRoot 'editor_fixture.py') (Join-Path $fixed 'editor_fixture.py')
    Copy-Item (Join-Path $PSScriptRoot 'offline_probe.py') (Join-Path $fixed 'offline_probe.py')
    Copy-Item (Join-Path $package 'offline/check_editor.py') (Join-Path $fixed 'check_editor.py')
    Copy-Item (Join-Path $package 'offline/check_runtime.py') (Join-Path $fixed 'check_runtime.py')
    Copy-Item (Join-Path $package 'offline/editor-python.lock.json') (Join-Path $fixed 'editor-python.lock.json')
    Copy-Item (Join-Path $PSScriptRoot 'fixtures/collect/verify_map.py') (Join-Path $fixed 'verify_map.py')
}
function Run-Fixture([string] $Folder, [ValidateSet('none','offline','map','red','blue','inspect')][string] $Mode, [string] $Name) {
    $fixed = Join-Path $Folder 'Saved/RelayAcceptanceFixed'
    $runId = [guid]::NewGuid().ToString('N')
    [IO.File]::WriteAllText((Join-Path $fixed 'run-id.txt'), $runId)
    [IO.File]::WriteAllText((Join-Path $fixed 'request.json'), (@{runId=$runId;mode=$Mode} | ConvertTo-Json -Compress))
    $receipt = Join-Path $fixed 'receipt.json'
    if (Test-Path -LiteralPath $receipt) { Remove-Item -LiteralPath $receipt }
    $version = (Get-Content -Raw -LiteralPath (Join-Path $package 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive.version
    $python = Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
    $argsFile = Join-Path $fixed 'mcp-request.json'
    [IO.File]::WriteAllText($argsFile, (@{EngineRoot=$engine.Root;ReportDir=(Join-Path $work $Name)} | ConvertTo-Json -Compress))
    & $python -I (Join-Path $package 'tools/ue_mcp_client.py') --project (Join-Path $Folder $descriptor) --workflow test --args-file $argsFile | Out-Host
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $receipt)) { throw "Fixed fixture $Mode failed; inspect $work/$Name" }
    $result = Get-Content -Raw -Encoding UTF8 $receipt | ConvertFrom-Json
    if ($result.runId -ne $runId -or $result.mode -ne $Mode -or $result.status -ne 'passed') { throw 'Fixture receipt did not match this invocation.' }
    if ($Mode -in @('offline','map','none')) {
        $logs = @(Get-ChildItem -LiteralPath (Join-Path $work $Name) -Filter automation.log -Recurse -File)
        $markers = switch ($Mode) {
            'offline' { 'PLAYABLERELAY_SOCKET_DENIED_OK probe=check_editor.py'; 'PLAYABLERELAY_OFFLINE_EDITOR_OK' }
            'map' { 'PLAYABLERELAY_MAP_OK' }
            'none' { 'PLAYABLERELAY_GAMEPLAY_SWITCH_OK' }
        }
        if ($logs.Count -ne 1) { throw 'Expected one automation log for the fixture.' }
        foreach ($marker in $markers) { if (!(Select-String -Quiet -SimpleMatch -LiteralPath $logs[0].FullName -Pattern $marker)) { throw "Missing fixture evidence $marker" } }
    }
}
function Build-Fixture([string] $Folder) {
    $version = (Get-Content -Raw -LiteralPath (Join-Path $package 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive.version
    $python = Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
    $argsFile = Join-Path $Folder 'Saved/RelayAcceptanceFixed/mcp-request.json'
    [IO.File]::WriteAllText($argsFile, (@{EngineRoot=$engine.Root} | ConvertTo-Json -Compress))
    & $python -I (Join-Path $package 'tools/ue_mcp_client.py') --project (Join-Path $Folder $descriptor) --workflow build --args-file $argsFile | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'MCP project.build failed.' }
}
function Set-Fixture([string] $Folder, [string] $Mode) {
    Run-Fixture $Folder $Mode ('edit-' + $Mode + '-' + ([IO.Path]::GetFileName($Folder)))
}

Record 'verify and create first save' {
    Expand-Archive -LiteralPath $zip -DestinationPath $package
    Run-Relay @('verify')
    $options = @()
    if ($EngineRoot) { $options = @('-EngineRoot',$EngineRoot) }
    Run-Relay (@('create','-Destination',$game) + $options)
    Run-Git $game @('rev-parse','--verify','HEAD')
    if (Run-Git $game @('status','--porcelain')) { throw 'First save left changes outside its commit.' }
}
. (Join-Path $package 'scripts/engine.ps1')
$engine = Get-RelayEngine -EngineRoot $EngineRoot -Project (Join-Path $game $descriptor)
$report.engine = $engine.Version
$report.engineRoot = $engine.Root
$ueArgs = @('-EngineRoot',$engine.Root)
Record 'toolchain and C++ Editor target' {
    Run-Relay (@('doctor','-Project',$game) + $ueArgs)
    & (Join-Path $package 'scripts/dev-mcp.ps1') -Action Configure -Project (Join-Path $game $descriptor) -Offline -InstallerDirectory $InstallerDirectory
    if ($LASTEXITCODE -ne 0) { throw 'Configure project MCP failed before the Editor build.' }
    # The material, input, MVVM and history tests require a populated, disposable map.
    # Stage those test assets only after asserting the untouched creator baseline.
    $content = @(Get-ChildItem -LiteralPath "$game/Content" -File -Recurse | Where-Object Extension -in '.umap','.uasset')
    if ($content.Count -ne 1 -or $content[0].Name -ne 'L_Empty.umap') { throw 'Expected a blank workspace.' }
    $fixture = Join-Path $PSScriptRoot 'fixtures/collect'
    foreach ($folder in 'Source','Content','Design') {
        Copy-Item -Path "$fixture/$folder/*" -Destination "$game/$folder" -Recurse -Force
    }
    Copy-Item -LiteralPath "$package/examples/snake-3d/$mapPath" -Destination "$game/$mapPath"
    Copy-Item -LiteralPath "$package/examples/snake-3d/Config/DefaultEngine.ini" -Destination "$game/Config/DefaultEngine.ini" -Force
    $definition = Get-Content "$game/$descriptor" -Raw | ConvertFrom-Json
    $definition.Plugins += [pscustomobject]@{Name='RelayChecks';Enabled=$false}
    [IO.File]::WriteAllText("$game/$descriptor",($definition | ConvertTo-Json -Depth 12))
    Run-Git $game @('add','--','Content','Source','Config/DefaultEngine.ini','Design/ObjectNames.json',$descriptor)
    Run-Git $game @('-c','user.name=LocalQA','-c','user.email=qa@localhost','commit','-m','Install the isolated collection fixture')
    Install-Fixture $game
    Build-Fixture $game
}
Record 'compile database for a bound project C++ source' {
    $source = 'Source/RelaySeed/Private/RelaySeed.cpp'
    $paramsFile = Join-Path $work 'cpp-database-request.json'
    $projectFile = Join-Path $game $descriptor
    $relay = Join-Path $package 'relay.cmd'
    [IO.File]::WriteAllText($paramsFile, (@{action_id='project.generate_cpp_database'} | ConvertTo-Json))
    $schema = & $relay editor-mcp -Project $projectFile -Name ue_actions_schema -ArgsFile $paramsFile | Out-String | ConvertFrom-Json
    if (!$schema.success) { throw 'The bound project did not expose the C++ database action.' }
    foreach ($case in @(@{file='../outside.cpp';valid=$false}, @{file=$source;valid=$true})) {
        $request = @{action_id='project.generate_cpp_database';params=@{EngineRoot=$engine.Root;SourceFile=$case.file}}
        [IO.File]::WriteAllText($paramsFile, ($request | ConvertTo-Json -Depth 3))
        $result = & $relay editor-mcp -Project $projectFile -Name ue_actions_run -ArgsFile $paramsFile | Out-String | ConvertFrom-Json
        if (!$case.valid) {
            if ($result.success -or $result.error -ne 'cpp_database_failed') { throw 'Out-of-project C++ source was not rejected by the bound workflow.' }
            continue
        }
        if (!$result.success -or $result.receipt.status -ne 'ready' -or !(Test-Path -LiteralPath $result.receipt.database -PathType Leaf)) { throw "Missing C++ database receipt. $($result.message) $($result.stdout)" }
        if (!(Test-Path -LiteralPath $result.receipt.clangd -PathType Leaf)) { throw 'Missing clangd in the C++ database receipt.' }
        $rows = Get-Content -LiteralPath $result.receipt.database -Raw -Encoding UTF8 | ConvertFrom-Json
        $expectedFile = [IO.Path]::GetFullPath((Join-Path $game $source))
        if (!@($rows | Where-Object { [IO.Path]::GetFullPath($_.file) -ieq $expectedFile }).Count) { throw 'Could not independently find the source in the generated database.' }
        $report.cppDatabase = $result.receipt
    }
}
Record 'offline Python in tool and editor' {
    $version = (Get-Content -Raw -LiteralPath (Join-Path $package 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive.version
    $runner = Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
    $driver = Join-Path $PSScriptRoot 'offline_probe.py'
    $previousProbe = $env:RELAY_TEST_PROBE
    try {
        $env:RELAY_TEST_PROBE = Join-Path $package 'offline/check_runtime.py'
        $line = (& $runner -I $driver) -join ' '
        if ($LASTEXITCODE -ne 0 -or $line -notmatch 'PLAYABLERELAY_OFFLINE_TOOL_OK' -or $line -notmatch 'PLAYABLERELAY_SOCKET_DENIED_OK') { throw "Offline tool check failed: $line" }
        $report.toolPython = $line
        Run-Fixture $game 'offline' 'offline-editor'
    } finally { $env:RELAY_TEST_PROBE = $previousProbe }
    Run-Fixture $game 'map' 'default-map'
}
Record 'PIE from the isolated collection fixture' {
    Run-Fixture $game 'none' 'first-pie'
}
Record 'separate material history and hand-tuned placement' {
    $list = Join-Path $work 'save-files.json'
    [IO.File]::WriteAllText($list, (ConvertTo-Json -InputObject @($mapPath,$materialPath)))
    Set-Fixture $game 'red'
    Run-Relay @('save','-Project',$game,'-PathsFile',$list,'-Message','Red cube')
    $red = Run-Git $game @('rev-parse','HEAD')
    Set-Fixture $game 'blue'
    Run-Relay @('save','-Project',$game,'-PathsFile',$list,'-Message','Move cube and change tint')
    $placement = (Get-FileHash -LiteralPath (Join-Path $game $mapPath)).Hash
    Run-Relay @('restore','-Project',$game,'-Revision',$red,'-Files',$materialPath)
    if ($placement -ne (Get-FileHash -LiteralPath (Join-Path $game $mapPath)).Hash) { throw 'Material restore changed the level.' }
    $report.redRevision = $red
    $report.restoredRevision = Run-Git $game @('rev-parse','HEAD')
}
Record 'repeat attach with uncommitted creator edits' {
    $rules = Join-Path $game 'AGENTS.md'
    [IO.File]::AppendAllText($rules, "`nKeep the creator's project naming.")
    $originalRules = (Get-FileHash -LiteralPath $rules).Hash
    Run-Relay @('inspect','-Project',$game)
    Run-Relay @('attach','-Project',$game)
    Run-Relay @('attach','-Project',$game)
    if ($originalRules -ne (Get-FileHash -LiteralPath $rules).Hash) { throw 'Existing AGENTS.md changed.' }
    if ($report.restoredRevision -ne (Run-Git $game @('rev-parse','HEAD'))) { throw 'Repeat attach committed the creator edit.' }
    Set-Fixture $game 'inspect'
}
Record 'recover independent checkout with LFS bodies' {
    $report.recoveryDirectory = $clone
    if ((Run-Git $game @('rev-parse','HEAD')) -ne $report.restoredRevision) { throw 'Saved source revision changed before recovery.' }
    Run-Git $work @('clone','--no-local','--',$game,$clone)
    Run-Git $clone @('lfs','pull')
    $verifyFiles = @($mapPath,$materialPath)
    foreach ($name in 'unreal-gameplay','unreal-cpp') {
        $verifyFiles += @(Get-ChildItem -LiteralPath (Join-Path $game ".agents/skills/$name") -Recurse -File |
            ForEach-Object { $_.FullName.Substring($game.Length + 1) })
    }
    if (Test-Path -LiteralPath (Join-Path $game 'Content/UI/WBP_RelayStatus.uasset')) {
        $verifyFiles += 'Content/UI/WBP_RelayStatus.uasset'
        $verifyFiles += @(Get-ChildItem -LiteralPath (Join-Path $game '.agents/skills/unreal-ui-assembly') -Recurse -File |
            ForEach-Object { $_.FullName.Substring($game.Length + 1) })
    }
    foreach ($file in $verifyFiles) {
        $copy = Get-FileHash -LiteralPath (Join-Path $clone $file)
        if ($copy.Hash -ne (Get-FileHash -LiteralPath (Join-Path $game $file)).Hash) { throw "Recovery bytes differ: $file" }
    }
    # Text files follow the user's Git line-ending rules in each checkout.
    $code = 'Source/RelaySeed/Private/RelaySeed.cpp'
    if ((Run-Git $clone @('hash-object','--',$code)) -ne (Run-Git $game @('rev-parse',('HEAD:' + $code)))) { throw 'Recovered module source differs from the saved blob.' }
    Run-Relay @('attach','-Project',$clone)
    & (Join-Path $package 'scripts/dev-mcp.ps1') -Action Configure -Project (Join-Path $clone $descriptor) -Offline -InstallerDirectory $InstallerDirectory
    if ($LASTEXITCODE -ne 0) { throw 'Configure restored project MCP failed before the Editor build.' }
    Install-Fixture $clone
    Build-Fixture $clone
    Set-Fixture $clone 'inspect'
    Run-Fixture $clone 'none' 'restored-pie'
}
Write-Output "ACCEPTANCE_OK report=$(Join-Path $work 'acceptance.json')"
