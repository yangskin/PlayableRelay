[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('help','check','create','inspect','attach','doctor','setup','probe','install-toolchain','build','build-status','play',
                 'test','package-playtest','find-object','handoff','history','save','restore','plan-update','update','rollback','verify','tool-python','prepare-offline','agent-setup','git-service',
                 'plan-project','provision-project','verify-project','review-brief','confirm-brief','start-implementation','sop-validate','sop-run','sop-status','mcp-status','task-begin','task-resume','task-read','compare-evidence','task-checkpoint','task-record','task-finish','task-memory','discover-editor-tools',
                 'record-actor-properties','compare-actor-properties','plan-remove-environment','remove-environment','plan-remove-build-tools','remove-build-tools',
                 'plan-mcp-runtime','update-mcp-runtime','rollback-mcp-runtime',
                 'prepare-media-tools','editor-mcp','capture-gameplay','capture-editor-viewport','import-mesh','render-asset-preview','set-asset-thumbnail','export-asset-thumbnail')]
    [string] $Action = 'doctor',
    [string] $Destination,
    [string] $ProjectDirectory,
    [switch] $ValidationFixture,
    [string] $BriefSha256,
    [string] $CreatorStatement,
    [ValidateSet('Project','UserTools')][string] $Scope='Project',
    [string] $PlanSha256,
    [string] $ReferenceDirectory,
    [string] $ReferenceManifestSha256,
    [switch] $AcceptSharedImpact,
    [switch] $IncludeDownloads, [switch] $StopGitService,
    [ValidateSet('none','snake-3d','drawbridge')][string] $Example,
    [string] $SddSpace,
    [string] $SddReceipt,
    [string] $ReportPath,
    [ValidateSet('local','fab-public')][string] $Probe,
    [string] $Project,
    [string] $EngineRoot = $env:UE_5_9_ROOT,
    [string] $Target,
    [ValidateSet('auto','force','serial')][string] $BuildMode,
    [ValidateSet('off','clangd')][string] $CppPreflight,
    [switch] $Details,
    [switch] $Async,
    [ValidatePattern('^[a-f0-9]{32}$')][string] $OperationId,
    [ValidateRange(0,55)][int] $WaitSeconds=0,
    [string] $EnvironmentChange,
    [string] $Map,
    [string] $ReportDir,
    [string] $TestName,
    [string[]] $Files,
    [string] $PathsFile,
    [string] $Message,
    [string] $Revision,
    [string] $ControlsFile,
    [string] $SopFile,
    [ValidateSet('memory_read','memory_write','memory_task_sync')][string] $MemoryTool,
    [string] $ArgsFile,
    [Nullable[int]] $DurationSeconds,
    [Nullable[int]] $FrameRate,
    [ValidateSet('deploy-skill','offline-tools','unreal-skills','asset-reimport')]
    [string[]] $Capability,
    [switch] $WholeProject,
    [switch] $PrepareOnly,
    [switch] $PlanOnly,
    [switch] $Offline,
    [string] $InstallerDirectory,
    [switch] $WithLocalService,
    [switch] $WithMediaTools,
    [ValidateSet('setup','status','stop','repository','backup','restore')][string] $ServiceAction = 'status',
    [string] $Name,
    [string] $NoteFile,
    [ValidateRange(1,65535)][int] $Port,
    [string] $BackupDirectory,
    [switch] $EditorSaved,
    [Alias('Playtested')][switch] $PlayerTested
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
# A desktop agent can launch Windows PowerShell with a PowerShell 7 module path.
# Put this process's bundled modules first before loading commands such as Get-FileHash.
$nativeModules = [IO.Path]::Combine($PSHOME,'Modules')
if (($env:PSModulePath -split ';')[0] -ine $nativeModules) {
    $env:PSModulePath = $nativeModules + ';' + $env:PSModulePath
}
$packageRoot = Split-Path -Parent $PSScriptRoot

function Resolve-RelayProject([string] $Path) {
    if (!$Path) { throw 'Pass -Project with a .uproject file or its directory.' }
    $item = Get-Item -LiteralPath $Path
    if ($item.PSIsContainer) {
        $projects = @(Get-ChildItem -LiteralPath $item.FullName -Filter *.uproject -File)
        if ($projects.Count -ne 1) { throw "Found $($projects.Count) project descriptors in $Path. Specify one .uproject file." }
        $item = $projects[0]
    }
    if ($item.Extension -ne '.uproject') { throw "Expected a .uproject file: $Path" }
    return $item.FullName
}

function Write-RelayInventory([string] $Descriptor) {
    $descriptorData = Get-Content -Encoding UTF8 -Raw -LiteralPath $Descriptor | ConvertFrom-Json
    $root = Split-Path -Parent $Descriptor
    $vcs = Get-RelayVcs -Project $Descriptor
    $rules = @(Get-ChildItem -LiteralPath $root -Force -File | Where-Object Name -in 'AGENTS.md','CLAUDE.md','.cursorrules')
    $assets = @(Get-ChildItem -LiteralPath (Join-Path $root 'Content') -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object Extension -in '.uasset','.umap')
    $plugins = @(Get-ChildItem -LiteralPath (Join-Path $root 'Plugins') -Filter *.uplugin -Recurse -File -ErrorAction SilentlyContinue)
    Write-Output "PROJECT path=$Descriptor engine=$($descriptorData.EngineAssociation)"
    Write-Output "VCS kind=$($vcs.Kind) root=$($vcs.Root)"
    Write-Output "EXISTING rules=$($rules.Name -join ',') plugins=$($plugins.BaseName -join ',') descriptorPlugins=$($descriptorData.Plugins.Name -join ',') assets=$($assets.Count)"
}

function New-RelaySeed([string] $Path, [hashtable] $Selection) {
    if (!$Path) { throw 'Pass -Destination with a new project directory.' }
    $output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
    if (Test-Path -LiteralPath $output) { throw "Destination already exists: $output. Use inspect and attach for an existing project." }
    $module = if ($Name) { $Name } else { 'RelaySeed' }
    if ($module -cnotmatch '^[A-Za-z][A-Za-z0-9_]*$') { throw 'Choose a C++ module identifier for -Name.' }
    $parent = [IO.Directory]::GetParent($output).FullName
    [IO.Directory]::CreateDirectory($parent) | Out-Null
    $stage = Join-Path $parent ('.playablerelay-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($stage) | Out-Null
    try {
        $seed = Join-Path $packageRoot 'seed'
        $names = @(Get-Content -Encoding UTF8 -LiteralPath (Join-Path $packageRoot 'seed-files.txt')) + 'AGENTS.md'
        foreach ($name in ($names | Select-Object -Unique)) {
            $file = Join-Path $stage ($name.Replace('RelaySeed',$module))
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file)) | Out-Null
            Copy-RelaySeedFile (Join-Path $seed $name) $file $name $module
        }
        $record=@{schema=1;id=[guid]::NewGuid().ToString('N');projectFile=($module+'.uproject');seeded=$true;example='none';TestName='PlayableRelay.Seed.Play'}
        Write-RelayJson (Join-Path $stage '.playablerelay/project.json') $record
        Install-RelayCapabilities -PackageRoot $packageRoot -ProjectRoot $stage @Selection | Out-Host
        [IO.Directory]::Move($stage, $output)
    } finally {
        if ([IO.Directory]::Exists($stage) -and [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($stage)) -eq $parent) {
            [IO.Directory]::Delete($stage, $true)
        }
    }
    $descriptor = Join-Path $output ($module+'.uproject')
    Write-Output "CREATED project=$descriptor"
    try {
        Initialize-RelayHistory -Project $descriptor
    } catch {
        throw "Project files are ready at $descriptor. $($_.Exception.Message) To finish the first save, run attach -Project with this path."
    }
}

function Get-RelaySelectedFiles {
    if ($PathsFile -and $Files) { throw 'Choose -Files or -PathsFile for the selection.' }
    if ($PathsFile) {
        $list = Get-Content -Encoding UTF8 -Raw -LiteralPath $PathsFile | ConvertFrom-Json
        foreach ($entry in $list) {
            if ($entry -isnot [string] -or !$entry.Trim()) { throw 'Expected a JSON list of relative file paths in -PathsFile.' }
            $entry
        }
    } else { $Files }
}

function Write-RelayGitStatus($State) {
    if ($State.GitVersion) { Write-Output "GIT $($State.GitVersion)" } else { Write-Output 'GIT missing' }
    if ($State.LfsVersion) { Write-Output "LFS $($State.LfsVersion)" } else { Write-Output 'LFS missing' }
}

function Invoke-RelayEnvironment($Engine, [string] $Descriptor) {
    $gitTools = Get-RelayGitTools
    Write-RelayGitStatus $gitTools
    $native = @{ Engine = $Engine; Project = $Descriptor }
    $installOptions = @{}
    if ($Offline) { $installOptions.Offline = $true }
    if ($InstallerDirectory) { $installOptions.InstallerDirectory = $InstallerDirectory }
    if ($Action -eq 'doctor') {
        $issues = @()
        if (!$gitTools.Ready) { $issues += 'Git for Windows / Git LFS' }
        try { Write-RelayDoctor @native } catch { $issues += $_.Exception.Message }
        if ($issues.Count) { throw ("Environment incomplete. Run setup -PlanOnly, then setup. " + ($issues -join ' | ')) }
        Write-Output 'ENVIRONMENT_READY Git, LFS, MSVC, Windows SDK, NETFXSDK, Clang x64 and clangd detected. Run probe to verify the tools.'
        return
    }
    if ($Action -eq 'probe') { Invoke-RelayToolchainProbe -Engine $Engine; return }
    if ($Action -eq 'install-toolchain') { Install-RelayToolchain @native @installOptions -PlanOnly:$PlanOnly; return }
    if ($PlanOnly) {
        foreach ($step in $gitTools.Plan) { Write-Output "GIT_PLAN $step" }
        if ($WithLocalService) { Invoke-RelayGitea -Action setup -PlanOnly @installOptions }
        Install-RelayToolchain @native @installOptions -PlanOnly
        Write-Output 'PLAN_ONLY Installers were not started.'
        return
    }
    if (!$gitTools.Ready) {
        $gitTools = Install-RelayGitTools @installOptions
        if ($gitTools.RestartRequired) { Write-Output 'RESTART_REQUIRED Rerun setup after restarting Windows.'; return }
        if (!$gitTools.Ready) { throw 'Git or Git LFS is still unavailable. Review the installer output and rerun setup.' }
        Write-RelayGitStatus $gitTools
    } else { Write-Output 'GIT_REUSED' }
    if ($WithLocalService) { Invoke-RelayGitea -Action setup @installOptions }
    $messages = @(Install-RelayToolchain @native @installOptions)
    $messages | Write-Output
    if ($messages -match '^RESTART_REQUIRED') { return }
    Invoke-RelayToolchainProbe -Engine $Engine
    Write-Output 'SETUP_READY Git/LFS and native Windows C++ toolchain ready.'
}

try {
    if ($Action -eq 'help') {
        Write-Output 'relay.cmd plan-project | provision-project | verify-project -ProjectDirectory DIR -SddSpace PATH_OR_URL [-EngineRoot DIR] [-ReportPath JSON] [-BuildMode serial]'
        Write-Output 'relay.cmd review-brief -ProjectDirectory DIR [-ReportPath JSON] (optional, read only)'
        Write-Output 'Legacy confirm-brief and start-implementation are read-only aliases.'
        Write-Output 'relay.cmd plan-remove-environment | remove-environment -Scope Project|UserTools [-ProjectDirectory DIR] [-PlanSha256 SHA256] [-ReportPath JSON]'
        Write-Output 'relay.cmd plan-remove-build-tools | remove-build-tools [-PlanSha256 SHA256 -AcceptSharedImpact] [-ReportPath JSON]'
        Write-Output 'relay.cmd package-playtest -Project FILE -Revision GIT_REV -Destination NEW.zip [-ControlsFile PROJECT_RELATIVE_MD] [-Map /Game/Maps/Level]'
        Write-Output 'relay.cmd sop-validate -SopFile FILE.lisp | sop-run -Project FILE -Name TASK [-SopFile FILE.lisp] | sop-status -Project FILE -Name TASK'
        Write-Output 'relay.cmd record-actor-properties -Project FILE -Name TASK -ArgsFile REQUEST.json | compare-actor-properties -Project FILE -Name TASK'
        Write-Output 'relay.cmd mcp-status|task-begin|task-resume|task-read|compare-evidence|task-checkpoint|task-record|task-finish -Project FILE [-ArgsFile REQUEST.json]'
        Write-Output 'relay.cmd task-memory -Project FILE -MemoryTool memory_read|memory_write|memory_task_sync -ArgsFile REQUEST.json'
        Write-Output 'relay.cmd discover-editor-tools -Project FILE [-EngineRoot DIR] [-ReportPath JSON] [-Probe local|fab-public]'
        Write-Output 'relay.cmd prepare-media-tools [-Offline -InstallerDirectory DIR]'
        Write-Output 'relay.cmd editor-mcp -Project FILE [-Name MCP_TOOL] [-ArgsFile REQUEST.json]'
        Write-Output 'relay.cmd capture-gameplay -Project FILE [-DurationSeconds N] [-FrameRate N] [-ReportDir DIR]'
        Write-Output 'relay.cmd capture-editor-viewport -Project FILE [-Map /Game/Maps/NAME] [-ReportDir DIR]'
        Write-Output 'relay.cmd import-mesh | render-asset-preview | set-asset-thumbnail | export-asset-thumbnail -Project FILE -ArgsFile REQUEST.json [-ReportDir DIR]'
        Write-Output 'relay.cmd doctor | setup [-PlanOnly] | probe | install-toolchain [-PlanOnly]'
        Write-Output 'relay.cmd agent-setup [-PlanOnly] [-Offline] [-InstallerDirectory DIR]'
        Write-Output 'relay.cmd git-service -ServiceAction setup|status|stop|repository [-Name REPO] [-Port PORT]'
        Write-Output 'relay.cmd git-service -ServiceAction backup|restore -BackupDirectory DIR'
        Write-Output 'relay.cmd tool-python [-Offline] [-InstallerDirectory DIR] [-Destination DIR]'
        Write-Output 'relay.cmd prepare-offline -InstallerDirectory DIR [-WithMediaTools]'
        Write-Output 'relay.cmd verify | create -PrepareOnly -Destination DIR'
        Write-Output 'relay.cmd check | create -Destination DIR | build | play | test -Project FILE (requires UE)'
        Write-Output 'relay.cmd inspect | attach -Project FILE'
        Write-Output 'relay.cmd find-object -Project FILE -Name NAME [-Map /Game/Maps/Level] [-ReportDir DIR]'
        Write-Output 'relay.cmd handoff -Project FILE [-Name TASK [-NoteFile UTF8_MARKDOWN -Revision HASH_OR_none]]'
        Write-Output 'relay.cmd history | save | restore | plan-update | update | rollback -Project FILE'
        Write-Output 'relay.cmd plan-mcp-runtime | update-mcp-runtime | rollback-mcp-runtime -Project FILE'
        Write-Output 'See README.md for arguments and the deployment Skill for the onboarding sequence.'
        exit 0
    }
    if ($Action -in 'plan-project','provision-project','verify-project') {
        if ($Project -and $Action -eq 'verify-project') {
            $descriptor = Get-Item -LiteralPath $Project -ErrorAction Stop
            if ($descriptor.PSIsContainer -or $descriptor.Extension -ine '.uproject') { throw 'Select a .uproject file.' }
            if ($ProjectDirectory -and (Get-Item -LiteralPath $ProjectDirectory).FullName -ne $descriptor.DirectoryName) {
                throw 'Project and ProjectDirectory disagree.'
            }
            $ProjectDirectory = $descriptor.DirectoryName
        }
        $workspaceArgs = @{ Action=$Action; ProjectDirectory=$ProjectDirectory; SddSpace=$SddSpace }
        if ($Project -and $Action -eq 'verify-project') { $workspaceArgs.ExpectedDescriptor=$descriptor.FullName }
        foreach ($key in 'ReportPath','EngineRoot','InstallerDirectory','Offline','SddReceipt','Example','ValidationFixture','BuildMode') {
            if ($PSBoundParameters.ContainsKey($key)) { $workspaceArgs[$key] = $PSBoundParameters[$key] }
        }
        & (Join-Path $PSScriptRoot 'project-workspace.ps1') @workspaceArgs
        exit $LASTEXITCODE
    }
    if ($Action -in 'review-brief','confirm-brief','start-implementation') {
        $projectArgs=@{Action=$Action;ProjectDirectory=$ProjectDirectory;BriefSha256=$BriefSha256;CreatorStatement=$CreatorStatement;ArgsFile=$ArgsFile;ReportPath=$ReportPath}
        & (Join-Path $PSScriptRoot 'project-brief.ps1') @projectArgs
        exit $LASTEXITCODE
    }
    if ($Action -in 'plan-remove-environment','remove-environment') {
        $removeArgs=@{Action=$Action;Scope=$Scope;IncludeDownloads=$IncludeDownloads;StopGitService=$StopGitService}
        foreach ($key in 'ProjectDirectory','PlanSha256','ReportPath','ReferenceDirectory','ReferenceManifestSha256') {
            if ($PSBoundParameters.ContainsKey($key)) { $removeArgs[$key]=$PSBoundParameters[$key] }
        }
        & (Join-Path $PSScriptRoot 'remove-environment.ps1') @removeArgs
        exit $LASTEXITCODE
    }
    if ($Action -in 'plan-mcp-runtime','update-mcp-runtime','rollback-mcp-runtime') {
        $descriptor = Resolve-RelayProject $Project
        $version = (Get-Content -Raw -Encoding UTF8 (Join-Path $packageRoot 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive.version
        $python = Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
        if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Run agent-setup to prepare tool Python, then retry.' }
        $operation = $Action.Split('-')[0]
        $cacheArgs = @()
        if ($InstallerDirectory) { $cacheArgs = @('--cache', $InstallerDirectory) }
        & $python -I (Join-Path $packageRoot 'tools/mcp_runtime_upgrade.py') @cacheArgs --project $descriptor --package $packageRoot --action $operation
        exit $LASTEXITCODE
    }
    if ($Action -in 'build','build-status','play','test','find-object','package-playtest','discover-editor-tools') {
        $descriptor = Resolve-RelayProject $Project
        $version = (Get-Content -Raw -Encoding UTF8 (Join-Path $packageRoot 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive.version
        $python = Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
        if (!(Test-Path -LiteralPath $python -PathType Leaf)) {
            [Console]::WriteLine('{"status":"failed","errorCode":"tool_python_missing","recovery":"Run agent-setup and configure project MCP, then retry."}')
            exit 2
        }
        $allowed = @{
            'build-status'=@()
            'build'=@('EngineRoot','Target','BuildMode','CppPreflight','EnvironmentChange'); 'play'=@('EngineRoot','Map'); 'test'=@('EngineRoot','ReportDir','TestName');
            'find-object'=@('EngineRoot','Name','Map','ReportDir');
            'package-playtest'=@('EngineRoot','Revision','Destination','ControlsFile','Map');
            'discover-editor-tools'=@('EngineRoot','ReportPath','Probe')
        }
        $request = @{}
        if ($Action -eq 'build' -and $Async) { $request.Execution='background' }
        if ($Action -eq 'build-status') {
            $request.waitSeconds=$WaitSeconds
            if ($Details) { $request.details=$true }
            if ($OperationId) { $request.operationId=$OperationId }
        }
        foreach ($key in $allowed[$Action]) { if ($PSBoundParameters.ContainsKey($key) -and $PSBoundParameters[$key]) { $request[$key]=[string]$PSBoundParameters[$key] } }
        $requestFile = Join-Path ([IO.Path]::GetTempPath()) ('relay-mcp-' + [guid]::NewGuid().ToString('N') + '.json')
        try {
            [IO.File]::WriteAllText($requestFile, ($request | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
            & $python -I (Join-Path $packageRoot 'tools/ue_mcp_client.py') --project $descriptor --workflow $Action --args-file $requestFile
            $code=$LASTEXITCODE
        } finally { Remove-Item -LiteralPath $requestFile -Force -ErrorAction SilentlyContinue }
        exit $code
    }
    if ($Action -in 'prepare-media-tools','editor-mcp','capture-gameplay','capture-editor-viewport','import-mesh','render-asset-preview','set-asset-thumbnail','export-asset-thumbnail') {
        . (Join-Path $PSScriptRoot 'visuals.ps1')
        Invoke-RelayVisualAction
        exit $LASTEXITCODE
    }
    if ($PrepareOnly -and $Action -ne 'create') { throw '-PrepareOnly applies to create. Use verify to check the package without an engine.' }
    if ($PlanOnly -and $Action -notin 'setup','install-toolchain','agent-setup','git-service') { throw '-PlanOnly applies only to environment provisioning.' }
    if ($InstallerDirectory -and $Action -notin 'setup','install-toolchain','tool-python','prepare-offline','agent-setup','git-service') { throw 'Installer directory applies only to environment provisioning.' }
    if ($Offline -and $Action -notin 'setup','install-toolchain','tool-python','agent-setup','git-service') { throw '-Offline applies only to environment provisioning.' }
    if ($WithLocalService -and $Action -ne 'setup') { throw '-WithLocalService applies to setup.' }
    if ($NoteFile -and $Action -ne 'handoff') { throw '-NoteFile applies only to handoff.' }
    . (Join-Path $PSScriptRoot 'package.ps1')
    . (Join-Path $PSScriptRoot 'history.ps1')
    . (Join-Path $PSScriptRoot 'engine.ps1')
    . (Join-Path $PSScriptRoot 'git-tools.ps1')
    . (Join-Path $PSScriptRoot 'gitea.ps1')
    if ($Action -in 'plan-remove-build-tools','remove-build-tools') {
        . (Join-Path $PSScriptRoot 'managed-build-tools.ps1')
        try { $result=Invoke-RelayBuildToolsRemoval $Action $PlanSha256 $AcceptSharedImpact.IsPresent }
        catch { $result=[ordered]@{status='failed';problem=@{code='build_tools_installer_error';detail=$_.Exception.Message;recovery='Inspect Microsoft Installer and replan after the active operation ends.'}} }
        if ($ReportPath) { Write-RelayJson ([IO.Path]::GetFullPath($ReportPath)) $result }
        Write-Output ($result | ConvertTo-Json -Depth 8)
        if ($result.status -eq 'failed') { exit 1 }
        if ($result.status -eq 'restart-required') { exit 2 }
        exit 0
    }
    if ($Action -in 'sop-validate','sop-run','sop-status','mcp-status','task-begin','task-resume','task-read','compare-evidence','task-checkpoint','task-record','task-finish','task-memory','record-actor-properties','compare-actor-properties') {
        $version = (Read-RelayJson (Join-Path $packageRoot 'offline/tool-python.lock.json')).standalone_archive.version
        $toolPython = Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
        if (![IO.File]::Exists($toolPython)) {
            [Console]::WriteLine('{"status":"failed","errorCode":"tool_python_missing","nextAction":"agent-setup","recovery":"Run agent-setup, then retry the same operation."}')
            exit 2
        }
        if ($Action -in 'record-actor-properties','compare-actor-properties') {
            if (!$Name -or !$Project) {
                [Console]::WriteLine('{"status":"failed","errorCode":"actor_handoff_inputs_missing","recovery":"Supply -Project and -Name for the actor handoff."}')
                exit 2
            }
            $mode = if ($Action -eq 'record-actor-properties') { 'record' } else { 'compare' }
            $arguments = @($mode,'--project',(Resolve-RelayProject $Project),'--task',$Name)
            if ($ArgsFile) { $arguments += @('--request',$ArgsFile) }
            & $toolPython -I (Join-Path $packageRoot 'tools/ue_actor_handoff.py') @arguments
        } elseif ($Action -in ('mcp-status','task-begin','task-resume','task-read','compare-evidence','task-checkpoint','task-record','task-finish')) {
            $arguments = @($Action, '--project', (Resolve-RelayProject $Project))
            if ($ArgsFile) { $arguments += @('--args-file', $ArgsFile) }
            & $toolPython -I (Join-Path $packageRoot 'tools/mcp_tasks.py') @arguments
        } elseif ($Action -eq 'task-memory') {
            $descriptor = Resolve-RelayProject $Project
            if (!$MemoryTool -or !$ArgsFile) { throw 'Supply -MemoryTool and -ArgsFile for task-memory.' }
            & $toolPython -I (Join-Path $packageRoot 'tools/task_memory.py') --project $descriptor --tool $MemoryTool --args-file $ArgsFile
        } else {
            $arguments = @($Action.Substring(4))
            if ($Action -ne 'sop-validate') { $arguments += @('--project',(Resolve-RelayProject $Project),'--task',$Name) }
            if ($SopFile) { $arguments += @('--file',$SopFile) }
            & $toolPython -I (Join-Path $packageRoot 'tools/run_sop.py') @arguments
        }
        exit $LASTEXITCODE
    }
    if ($Action -in 'agent-setup','git-service') {
        $null = Test-RelayPackage -PackageRoot $packageRoot
        $options = @{ Offline=$Offline; PlanOnly=$PlanOnly }
        if ($InstallerDirectory) { $options.InstallerDirectory = $InstallerDirectory }
        if ($Action -eq 'agent-setup') {
            if ($Project) { $options.Project = $Project }
            if ($PSBoundParameters.ContainsKey('EngineRoot')) { $options.EngineRoot = $EngineRoot }
            & (Join-Path $packageRoot 'offline/agent-setup.ps1') @options
            exit $LASTEXITCODE
        }
        Enable-RelayGitPath
        if ($ServiceAction -in 'backup','restore') {
            if (!$BackupDirectory) { throw 'Pass -BackupDirectory with the snapshot directory.' }
            . (Join-Path $PSScriptRoot 'gitea-backup.ps1')
            Invoke-RelayGiteaSnapshot -Action $ServiceAction -Directory $BackupDirectory -PlanOnly:$PlanOnly
            exit 0
        }
        if ($Name) { $options.Name = $Name }
        if ($PSBoundParameters.ContainsKey('Port')) { $options.Port = $Port }
        Invoke-RelayGitea -Action $ServiceAction @options
        exit 0
    }
    Enable-RelayGitPath
    $selection = @{}
    if ($Capability) { $selection.Capability = $Capability }
    $engineArgs = @{}
    if ($EngineRoot) { $engineArgs.EngineRoot = $EngineRoot }
    $environmentActions = @('doctor','setup','probe','install-toolchain')
    if (($Action -notin $environmentActions -and $Action -notin 'check','create','verify','tool-python','prepare-offline') -or $Project) {
        $descriptor = Resolve-RelayProject $Project
        $root = Split-Path -Parent $descriptor
        $engineArgs.Project = $descriptor
    }
    if ($Action -in 'check','create','verify','attach','plan-update','update','setup','install-toolchain','tool-python','prepare-offline') {
        $null = Test-RelayPackage -PackageRoot $packageRoot
    }
    if ($Action -in $environmentActions) {
        # A standalone bootstrap uses the shipped profile, even if UE_5_9_ROOT is set.
        $engine = $null
        if ($PSBoundParameters.ContainsKey('EngineRoot')) {
            $engine = Get-RelayEngine @engineArgs
        } elseif ($Project) {
            try { $engine = Get-RelayEngine @engineArgs }
            catch { Write-Output "PROFILE_FALLBACK Using packaged Windows toolchain requirements. $($_.Exception.Message)" }
        }
        Invoke-RelayEnvironment $engine $descriptor
        exit 0
    }
    switch ($Action) {
        'handoff' {
            [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
            . (Join-Path $PSScriptRoot 'handoff.ps1')
            Invoke-RelayHandoff -ProjectRoot $root -Name $Name -NoteFile $NoteFile -Revision $Revision
            break
        }
        'verify' { Write-Output 'VERIFIED package files and seed'; break }
        'prepare-offline' {
            if (!$InstallerDirectory) { throw 'Pass -InstallerDirectory with the directory to hold the offline files.' }
            & (Join-Path $packageRoot 'offline/prepare-installers.ps1') -InstallerDirectory $InstallerDirectory -WithMediaTools:$WithMediaTools
            break
        }
        'tool-python' {
            & (Join-Path $packageRoot 'offline/prepare-tool-python.ps1') -Destination $Destination -InstallerDirectory $InstallerDirectory -Offline:$Offline
            break
        }
        { $_ -in 'check','create' } {
            if ($PrepareOnly) {
                Write-Output 'PREPARE_ONLY creating project files and their first save. Run doctor when ready to compile.'
            } else {
                $engine = Get-RelayEngine @engineArgs
                Write-Output "READY editor=$($engine.Editor)"
            }
            if ($Action -eq 'create') { New-RelaySeed $Destination $selection }
            break
        }
        { $_ -in 'inspect','attach','plan-update','update' } {
            if ($Action -eq 'attach' -and $PSBoundParameters.ContainsKey('TestName') -and
                ($TestName.Length -gt 200 -or $TestName -cnotmatch '\A[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\z')) {
                throw 'TestName must be one fully qualified dotted automation identifier.'
            }
            Write-RelayInventory $descriptor
            $changes = @(Get-RelayUpdatePlan -PackageRoot $packageRoot -ProjectRoot $root @selection)
            foreach ($change in $changes) { Write-Output "PLAN $($change.Status) $($change.Capability) $($change.Path)" }
            $rulesPath = Get-RelayChildPath $root 'AGENTS.md'
            $needRules = !(Test-Path -LiteralPath $rulesPath)
            $includeNavigation = [bool]@($changes | Where-Object Capability -eq 'unreal-skills').Count
            $navigation = @()
            if ($includeNavigation) {
                foreach ($name in 'CODEBUDDY.md','CLAUDE.md','.github/copilot-instructions.md') {
                    if (![IO.File]::Exists((Get-RelayChildPath $root $name))) { $navigation += $name }
                }
                # Only the unmodified previous stock guide is ours to replace. Git checkouts
                # can apply CRLF. Leave all other existing instruction files in their owner's hands.
                if (!$needRules) {
                    $prior = [IO.File]::ReadAllText($rulesPath).Replace("`r`n","`n")
                    $sha = [Security.Cryptography.SHA256]::Create()
                    try { $digest = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($prior))).Replace('-','') }
                    finally { $sha.Dispose() }
                    $stockGuides = @(
                        '0500b86b3c97c08ffdbe13c556006aec56b54ee7dab30b366230b98e842b61aa',
                        '7a612b22854d1d18d1ce9465286f9c1a96937db07f2a6871aecfc2fbc813c10b',
                        '2729995ebee6950f41eb28fce2a4ad57af46616802d2a418e4f9af9fb893bf83',
                        'ce2c26cdf0ba6d1c7964a520cd49b826107ec80f8125d45af6a3602430480fad',
                        'a39f7aa797082019a742370a1c0d2a10f6b03756d9a9ed590e6240ee24e14d84',
                        '5408bb2fee02d36b96e141d7adfd6355a5c7d18ff0d44a8e6b2b57add8559bdf',
                        'fce7cfa92b15c08d0590bb8056ceabb583b06df71f82f4cad4d4e8f8ab173b63',
                        'e74197353d7fad00e1b231b0896599984e835f01dacce925436c8827fcaf4ee0',
                        '69ec5d91598a8c9659e18fb14757e96d03f2ba9488dddbdf1679b753d9a8156c',
                        '366f19a28b9e622c18c18d756b01108ed17c6e4ae33c44646c7b6ec2ceb84e1e',
                        '2d8b9150dbfb75653e159f3678128ec3539fa741b11e3f77cc2b9e332632bd2d',
                        'aea5a2fd919e00414f55e5965740f45354c54853a7fbdd4aefd1d0fdc40a372c',
                        '151b0ee6270afe9eddc611b53670970749950ab7737bee0e183161a3661082bf',
                        'e2a71d99f648d83dfefa135028cc7b4cbbe20acf15c74e990229d805345d7b4c',
                        '1dfe85228a88da7d676ae9d9a4011c24bf136165c70c9e88310de534a034a0b6',
                        'e12d72205eebb7401744ec66fae45ab3c59bd87302c78a1d39d59e50edac2d7b'
                    )
                    if ($digest -in $stockGuides) { $navigation += 'AGENTS.md' }
                }
            }
            if ($needRules -and ($includeNavigation -or $Action -in 'inspect','attach')) { $navigation += 'AGENTS.md' }
            foreach ($name in $navigation) { Write-Output "PLAN install project guide $name" }
            if ($Action -in 'inspect','plan-update') { break }
            $pending = Test-Path -LiteralPath (Join-Path $root '.playablerelay/state/pending.json')
            $installed = Test-Path -LiteralPath (Join-Path $root '.playablerelay/state/installed.json')
            if (!$pending -and @($changes | Where-Object Status -eq 'conflict').Count) {
                throw 'Selected capabilities have local changes. Review PLAN and choose an unaffected -Capability or reconcile the edited file.'
            }
            if ($Action -eq 'update' -and !$installed -and !$pending) { throw 'Use attach for initial setup so the existing project is saved first.' }
            $owner = Get-RelayVcs -Project $descriptor
            $newBaseline = !$installed -and !$pending
            if ($owner.Kind -eq 'None') { $newBaseline = $true }
            if ($owner.Kind -eq 'Git') {
                foreach ($name in $navigation) {
                    if ((Invoke-RelayGit $root @('diff','--cached','--quiet','--',$name) -AllowFailure).Code) {
                        throw "A project guide has staged changes. Preserve the staged edit before upgrading $name."
                    }
                }
                $descriptorSaved = Invoke-RelayGit $root @('ls-files','--error-unmatch','--',[IO.Path]::GetFileName($descriptor)) -AllowFailure
                if ($descriptorSaved.Code -or (Test-Path -LiteralPath (Join-Path $root '.git/playablerelay-bootstrap'))) { $newBaseline = $true }
            }
            if ($newBaseline) {
                Initialize-RelayHistory -Project $descriptor -EditorSaved:$EditorSaved
            }
            Install-RelayCapabilities -PackageRoot $packageRoot -ProjectRoot $root @selection
            foreach ($name in $navigation) {
                $target = Get-RelayChildPath $root $name
                $source = Get-RelayChildPath $packageRoot ("seed/" + $name)
                if ($name -eq 'AGENTS.md' -and !$needRules) {
                    Set-RelayAtomicFile $target { param($temp) [IO.File]::Copy($source, $temp) }
                } else {
                    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
                    [IO.File]::Copy($source, $target)
                }
            }
            $registration=Get-RelayChildPath $root '.playablerelay/project.json'
            $newRegistration = $Action -eq 'attach' -and !(Test-Path -LiteralPath $registration)
            if ($newRegistration) {
                $record=@{schema=1;id=[guid]::NewGuid().ToString('N');projectFile=[IO.Path]::GetFileName($descriptor);attached=$true;seeded=$true;TestName=$TestName}
                Write-RelayJson $registration $record
            } elseif ($Action -eq 'attach') {
                $record=Read-RelayJson $registration
                if ($record.schema -ne 1 -or $record.id -notmatch '^[a-f0-9]{32}$') { throw 'Unrecognized project registration.' }
                $filename=[IO.Path]::GetFileName($descriptor)
                $changed=$false
                if ($record.projectFile -and $record.projectFile -ine $filename) {
                    if (Test-Path -LiteralPath (Get-RelayChildPath $root $record.projectFile)) { throw 'Another descriptor is already registered in this directory.' }
                    $record.projectFile=$filename
                    $changed=$true
                }
                if ($PSBoundParameters.ContainsKey('TestName') -and $record.TestName -cne $TestName) {
                    $record | Add-Member -MemberType NoteProperty -Name TestName -Value $TestName -Force
                    $changed=$true
                }
                if ($changed) { Write-RelayJson $registration $record }
            }
            if ($newBaseline) { $owner = Get-RelayVcs -Project $descriptor }
            if ($owner.Kind -eq 'Git') {
                # A previous attempt may have installed all files but failed to commit.
                # The plan contains only the chosen capabilities; preserve edits to others.
                $saveFiles = @($changes.Path) + $navigation + @('.playablerelay/state/installed.json','.playablerelay/state/blobs')
                if ($includeNavigation) {
                    foreach ($name in 'AGENTS.md','CLAUDE.md','CODEBUDDY.md','.github/copilot-instructions.md') {
                        $guide = Get-RelayChildPath $root $name
                        if ((Get-RelayFileDigest $guide) -eq (Get-RelayFileDigest (Get-RelayChildPath $packageRoot ("seed/" + $name))) -and
                            !(Invoke-RelayGit $root @('diff','--cached','--quiet','--',$name) -AllowFailure).Code) { $saveFiles += $name }
                    }
                    $saveFiles = @($saveFiles | Select-Object -Unique)
                }
                if ($Action -eq 'attach' -and (Test-Path -LiteralPath $rulesPath -PathType Leaf) -and
                    (Get-RelayFileDigest $rulesPath) -eq (Get-RelayFileDigest (Join-Path $packageRoot 'seed/AGENTS.md'))) {
                    $knownRule = Invoke-RelayGit $root @('ls-files','--error-unmatch','--','AGENTS.md') -AllowFailure
                    if ($needRules -or $knownRule.Code) { $saveFiles += 'AGENTS.md' }
                }
                if ($newRegistration) { $saveFiles += '.playablerelay/project.json' }
                $status = Invoke-RelayGit $root (@('status','--porcelain','--') + $saveFiles)
                if ($status.Lines.Count) {
                    Save-RelayHistory -Project $descriptor -Files $saveFiles -Message 'Prepare PlayableRelay capabilities' -EditorSaved:$EditorSaved
                }
            } elseif ($newBaseline -or $pending -or ($needRules -and $Action -eq 'attach') -or @($changes | Where-Object Status -ne 'current').Count) {
                Write-Output "SAVE_PENDING use the existing $($owner.Kind) workflow for the managed files."
            }
            Write-Output "READY project=$descriptor"
            break
        }
        'rollback' {
            if (!(Test-Path -LiteralPath (Join-Path $root '.playablerelay/state') -PathType Container)) { throw 'No installed capabilities to roll back.' }
            Undo-RelayUpdate -ProjectRoot $root
            break
        }
        'history' { Show-RelayHistory -Project $descriptor; break }
        'save' {
            $paths = @(Get-RelaySelectedFiles)
            if (!$paths.Count -or !$Message) { throw 'Save needs -Message and -Files (or -PathsFile).' }
            Save-RelayHistory -Project $descriptor -Files $paths -Message $Message -EditorSaved:$EditorSaved -PlayerTested:$PlayerTested
            break
        }
        'restore' {
            $paths = @(Get-RelaySelectedFiles)
            if (!$Revision -or ((!$paths.Count) -eq (!$WholeProject))) { throw 'Restore needs -Revision and exactly one of -Files/-PathsFile or -WholeProject.' }
            $restoreScope = @{}
            if ($WholeProject) { $restoreScope.WholeProject = $true } else { $restoreScope.Files = $paths }
            Restore-RelayHistory -Project $descriptor -Revision $Revision -EditorSaved:$EditorSaved @restoreScope
            break
        }
        default {
            throw "Unsupported action: $Action"
        }
    }
} catch {
    [Console]::Error.WriteLine('ERROR ' + $_.Exception.Message)
    exit 1
}
