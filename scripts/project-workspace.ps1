# Public, noninteractive workspace API. Legacy environment actions stay in deploy.ps1.
[CmdletBinding()]
param([ValidateSet('plan-project','provision-project','verify-project')][string]$Action,
    [ValidateSet('none','snake-3d')][string]$Example,
    [string]$ProjectDirectory, [string]$SddSpace, [string]$EngineRoot,
    [string]$InstallerDirectory, [switch]$Offline, [string]$ReportPath, [string]$SddReceipt)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$runtime = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot 'package.ps1')
. (Join-Path $PSScriptRoot 'history.ps1')
. (Join-Path $PSScriptRoot 'git-tools.ps1')
. (Join-Path $PSScriptRoot 'gitea.ps1')
. (Join-Path $PSScriptRoot 'engine.ps1')
$report = [ordered]@{schema=1; action=$Action; status='failed'; stage='inputs'; checks=[ordered]@{}}
$exitCode = 1
$lock = $null
$hasLock = $false

function Invoke-WorkspaceStep([string]$Script, [string[]]$Arguments) {
    $winPS = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $ErrorActionPreference = 'Continue'
    if ($ReportPath) {
        $progressPath=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReportPath)
        $progress=[ordered]@{}
        foreach ($field in $report.Keys) { $progress[$field]=$report[$field] }
        $progress.status='running'
        Write-RelayJson $progressPath $progress
    }
    $writer=[IO.StreamWriter]::new($logFile,$true,[Text.UTF8Encoding]::new($false))
    try {
        $writer.AutoFlush=$true
        $writer.WriteLine(("[{0:u}] {1}" -f (Get-Date),$report.stage))
        $lines = @(& $winPS -NoLogo -NoProfile -ExecutionPolicy Bypass -File $Script @Arguments 2>&1 | ForEach-Object {
            $line="$_"
            $writer.WriteLine($line)
            $line
        })
        $code = $LASTEXITCODE
    } finally { $writer.Dispose() }
    if ($code) { throw "Step $($report.stage) exited $code. $($lines | Select-Object -Last 3)" }
    return $lines
}
function Get-WorkspacePath([string]$Path) {
    $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
    if ($full -eq [IO.Path]::GetPathRoot($full)) { throw 'Choose a project or specifications folder below the volume root.' }
    return [IO.Path]::GetFullPath($full).TrimEnd('\','/')
}
function Write-NewWorkspaceFile([string]$Path,[string]$Content) {
    if ([IO.File]::Exists($Path)) { return }
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path)) | Out-Null
    $stream = [IO.File]::Open($Path,'CreateNew','Write','None')
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($Content)
        $stream.Write($bytes,0,$bytes.Length)
    } finally { $stream.Dispose() }
}
function Install-WorkspaceRuntime($Release) {
    $to = Get-RelayChildPath $projectRoot '.playablerelay/runtime'
    if ([IO.Directory]::Exists($to)) {
        if ((Test-RelayPackage $to).version -ne $Release.version) { throw 'Use the project runtime for this existing workspace.' }
        return
    }
    $temp = Get-RelayChildPath $projectRoot ('.playablerelay/runtime-' + [guid]::NewGuid().ToString('N') + '.tmp')
    try {
        foreach ($name in (@($Release.files.PSObject.Properties.Name) + 'release-manifest.json')) {
            $target = Get-RelayChildPath $temp $name
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
            [IO.File]::Copy((Get-RelayChildPath $runtime $name),$target)
        }
        $null = Test-RelayPackage $temp
        [IO.Directory]::Move($temp,$to)
    } finally {
        if ([IO.Directory]::Exists($temp) -and [IO.Path]::GetDirectoryName($temp) -eq [IO.Path]::GetDirectoryName($to)) {
            [IO.Directory]::Delete($temp,$true)
        }
    }
}
function Get-WorkspaceGit([string[]]$Arguments) {
    $result = Invoke-RelayGit $projectRoot $Arguments
    return $result.Lines
}
try {
    if (!$ProjectDirectory -or !$SddSpace) { throw 'Supply both -ProjectDirectory and -SddSpace from the creator.' }
    $projectRoot = Get-WorkspacePath $ProjectDirectory
    $report.projectDirectory = $projectRoot
    $localSdd = $true
    if ($SddSpace -match '^[a-z][a-z0-9+.-]*://') {
        $url = [uri]$SddSpace
        if ($url.Scheme -notin 'https','page' -or !$url.Host -or $url.UserInfo) { throw 'Use a local SDD directory, page:// reference or HTTPS space address.' }
        $localSdd = $false
        $sddRoot = Join-Path $projectRoot 'Design/SDD'
    } else {
        $sddRoot = if ([IO.Path]::IsPathRooted($SddSpace)) { Get-WorkspacePath $SddSpace } else { Get-WorkspacePath (Join-Path $projectRoot $SddSpace) }
        if ([IO.File]::Exists($sddRoot)) { throw 'The SDD location must be a directory.' }
    }
    $report.sddSpace = if ($localSdd) { $sddRoot } else { $SddSpace }
    $report.sddMode = if ($localSdd) { 'directory' } else { 'linked-space' }
    $statePath = Get-RelayChildPath $projectRoot '.playablerelay/project.json'
    $descriptor = Join-Path $projectRoot 'RelaySeed.uproject'
    $state = if ([IO.File]::Exists($statePath)) { Read-RelayJson $statePath }
    if ($state -and ($state.schema -ne 1 -or $state.id -notmatch '^[a-f0-9]{32}$')) { throw 'Unrecognized project registration.' }
    $registeredExample = if ($state.example) { $state.example } else { 'none' }
    if ($registeredExample -notin 'none','snake-3d') { throw 'Unknown registered project example.' }
    if ($Example -and $state -and $registeredExample -ne $Example) { throw 'This workspace already has a different example. Choose a new game directory.' }
    if (!$Example) { $Example = $registeredExample }
    $report.example = $Example
    if (!$state -and (Test-Path -LiteralPath $projectRoot) -and
        (!([IO.Directory]::Exists($projectRoot)) -or @(Get-ChildItem -LiteralPath $projectRoot -Force).Count)) {
        throw 'Choose a new or empty project directory. Use inspect and attach for existing creator projects.'
    }
    for ($parent=[IO.Directory]::GetParent($projectRoot); $parent; $parent=$parent.Parent) {
        foreach ($marker in '.git','.svn','.p4config','p4config.txt') {
            if (Test-Path -LiteralPath (Join-Path $parent.FullName $marker)) { throw 'Choose a standalone game directory outside the parent version-control workspace.' }
        }
    }
    $localSettings = Get-RelayChildPath $projectRoot 'Saved/PlayableRelay/workspace.local.json'
    if ([IO.File]::Exists($localSettings)) {
        $prior = Read-RelayJson $localSettings
        if ($prior.sddSpace -ne $report.sddSpace) { throw 'This checkout is already bound to a different SDD space. Use its original space to resume.' }
    }
    $report.stages = @('environment','project','sdd','skills','configure-mcp','memory','git-service','build','editor-mcp','playtest')
    if ($Action -eq 'plan-project') {
        $report.status='planned'; $report.nextAction='provision-project'; $exitCode=0
        return
    }
    $report.stage='package'
    $release = Test-RelayPackage $runtime
    if ($release.version -eq 'source') { throw 'Use the extracted release or the standalone Skill with assets/runtime for project provisioning.' }
    $report.release = $release.version
    if ($Action -eq 'verify-project' -and !$state) {
        $report.nextAction='provision-project'
        throw 'Run provision-project before verifying this directory.'
    }
    $hasher = [Security.Cryptography.SHA256]::Create()
    try { $key = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($projectRoot.ToUpperInvariant()))).Replace('-','') }
    finally { $hasher.Dispose() }
    $lock = [Threading.Mutex]::new($false,('Local\PlayableRelay-Project-' + $key))
    try { $hasLock = $lock.WaitOne(0) } catch [Threading.AbandonedMutexException] { $hasLock = $true }
    if (!$hasLock) { throw 'Another project operation is active in this directory.' }
    $workLogDir = [IO.Directory]::CreateDirectory((Join-Path $env:LOCALAPPDATA 'PlayableRelay/logs')).FullName
    $logFile = Join-Path $workLogDir ('project-' + [guid]::NewGuid().ToString('N') + '.log')
    $report.log = $logFile
    $deploy = Join-Path $PSScriptRoot 'deploy.ps1'
    $mcp = Join-Path $PSScriptRoot 'dev-mcp.ps1'
    $installArgs = @()
    if ($Offline) { $installArgs += '-Offline' }
    if ($InstallerDirectory) { $installArgs += @('-InstallerDirectory',$InstallerDirectory) }
    $report.stage='environment'
    if ($Action -eq 'provision-project') {
        $setup = Invoke-WorkspaceStep $deploy (@('agent-setup') + $installArgs)
        if ($setup -match '^RESTART_REQUIRED') {
            $report.status='restart-required'; $report.nextAction='provision-project'; $exitCode=2; return
        }
        if (!($setup -match '^SETUP_READY')) { throw 'Environment setup returned without the native compiler verification.' }
    } else { $null = Invoke-WorkspaceStep $deploy @('probe') }
    $report.checks.environment='passed'
    Enable-RelayGitPath
    $report.stage='project'
    if ($Action -eq 'provision-project') {
        if (!$state) {
            [void][IO.Directory]::CreateDirectory($projectRoot)
            if (@(Get-ChildItem -LiteralPath $projectRoot -Force).Count) { throw 'Project directory changed after planning.' }
            $state=[pscustomobject]@{schema=1;id=[guid]::NewGuid().ToString('N');seeded=$false;example=$Example}
            Write-RelayJson $statePath $state
        }
        if (!$state.seeded) {
            $exampleFiles = @()
            if ($Example -ne 'none') { $exampleFiles = [IO.File]::ReadAllLines((Join-Path $runtime "examples/$Example/files.txt")) }
            $names = @([IO.File]::ReadAllLines((Join-Path $runtime 'seed-files.txt'))) + 'AGENTS.md' + $exampleFiles
            foreach ($name in ($names | Select-Object -Unique)) {
                $target=Get-RelayChildPath $projectRoot $name
                if (![IO.File]::Exists($target)) {
                    $source = if ($name -in $exampleFiles) { "examples/$Example/$name" } else { "seed/$name" }
                    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
                    Set-RelayAtomicFile $target {param($temp) [IO.File]::Copy((Get-RelayChildPath $runtime $source),$temp)}
                }
            }
            $state.seeded=$true
            Write-RelayJson $statePath $state
        }
        $selectedEngine = if ($EngineRoot) { Get-WorkspacePath $EngineRoot } elseif ($prior) { $prior.engineRoot }
        Write-RelayJson $localSettings @{sddSpace=$report.sddSpace;engineRoot=$selectedEngine}
        Add-RelayRules (Join-Path $projectRoot '.gitignore') @('/.playablerelay/mcp/','/.codex/config.toml','/.ai-memory/','/opencode.json')
        $null=Invoke-WorkspaceStep $deploy @('attach','-Project',$descriptor)
        Install-WorkspaceRuntime $release
    }
    if (!(Test-Path -LiteralPath $descriptor -PathType Leaf)) { throw 'Missing project descriptor.' }
    $report.checks.project='passed'
    $repoName='game-'+$state.id.Substring(0,16)
    $report.stage='sdd'
    $specFolder=Get-RelayChildPath $sddRoot $repoName
    $spec=Join-Path $specFolder 'spec.md'
    $tasks=Join-Path $specFolder 'tasks.md'
    if ($Action -eq 'provision-project') {
        Write-NewWorkspaceFile $spec ([IO.File]::ReadAllText((Join-Path $projectRoot 'Design/Gameplay.md')))
        $taskContent = if ($Example -eq 'none') {
            "# Acceptance`n`n- [ ] Click the cube to win in PIE.`n- [ ] Press R to replay and verify the target returns.`n"
        } else { [IO.File]::ReadAllText((Join-Path $runtime "examples/$Example/tasks.md")) }
        Write-NewWorkspaceFile $tasks $taskContent
        $binding = if (!$localSdd) { $SddSpace } elseif ($specFolder.StartsWith(($projectRoot+'\'),[StringComparison]::OrdinalIgnoreCase)) {
            $specFolder.Substring($projectRoot.Length+1).Replace('\','/')
        } else { 'See Saved/PlayableRelay/workspace.local.json on this device' }
        Write-NewWorkspaceFile (Get-RelayChildPath $projectRoot 'Design/SddSpace.md') ("# SDD`n`nWorkspace: $binding`nProject key: $repoName`n")
    }
    foreach ($f in $spec,$tasks) { if (!([IO.File]::Exists($f)) -or !(Get-Item -LiteralPath $f).Length) { throw "Missing SDD document: $f" } }
    $report.specification=$spec
    $report.acceptanceTasks=$tasks
    $report.checks.sdd='passed'
    if (!$localSdd) {
        $report.checks.sdd='connector-readback-required'
        $savedReceipt=Get-RelayChildPath $projectRoot 'Saved/PlayableRelay/sdd-readback.json'
        $receiptFile=if ($SddReceipt) { (Get-Item -LiteralPath $SddReceipt).FullName } else { $savedReceipt }
        if ([IO.File]::Exists($receiptFile)) {
            $receipt=Read-RelayJson $receiptFile
            if ($receipt.space -ceq $SddSpace -and $receipt.specSha256 -eq (Get-RelayFileDigest $spec) -and
                $receipt.tasksSha256 -eq (Get-RelayFileDigest $tasks) -and
                $receipt.specUrl -match '^(https|page)://' -and $receipt.tasksUrl -match '^(https|page)://') {
                $report.checks.sdd='client-readback'
                if ($SddReceipt) { Write-RelayJson $savedReceipt $receipt }
            } elseif ($SddReceipt) { throw 'The supplied SDD readback receipt does not match this space and the two documents.' }
        }
    }
    $report.stage='skills'
    foreach ($src in (Get-RelayCapabilityMap)['unreal-skills']) {
        $skill = Get-RelayChildPath $projectRoot (Get-RelayManagedRelative $src)
        if (![IO.File]::Exists($skill)) { throw "Missing project skill: $src" }
    }
    $report.checks.skills='passed'
    if ($Action -eq 'provision-project') {
        $report.stage='configure-mcp'
        $null=Invoke-WorkspaceStep $mcp (@('-Action','Configure','-Project',$descriptor) + $installArgs)
    }
    $report.stage='memory'
    $memoryResult=Invoke-WorkspaceStep $mcp @('-Action','VerifyMemory','-Project',$descriptor)
    $decision=@($memoryResult | Where-Object { $_ -match '^MEMORY_MCP_DECISION_ROUNDTRIP_OK id=' })
    if ($decision.Count -ne 1) { throw 'Memory failed cross-process readback.' }
    $report.memoryRecordId=$decision[0].Substring('MEMORY_MCP_DECISION_ROUNDTRIP_OK id='.Length).Trim()
    $report.checks.memory='passed'
    $report.stage='git-service'
    $gitAuth=@(Get-RelayGiteaGitArguments)
    if ($Action -eq 'provision-project') {
        $repoOutput=Invoke-WorkspaceStep $deploy @('git-service','-ServiceAction','repository','-Name',$repoName)
        $remoteLine=@($repoOutput | Where-Object { $_ -match '^GITEA_REPOSITORY url=http://127\.0\.0\.1:' })
        if ($remoteLine.Count -ne 1) { throw 'Local Git service returned no private repository.' }
        $remote=$remoteLine[0].Substring('GITEA_REPOSITORY url='.Length)
        $names=@(Get-WorkspaceGit @('remote'))
        if ('relay' -in $names) {
            if ((Get-WorkspaceGit @('remote','get-url','relay')) -ne $remote) { throw 'Existing relay remote belongs to a different repository.' }
        } else { $null=Get-WorkspaceGit @('remote','add','relay',$remote) }
        $helper=@($gitAuth | Where-Object {$_ -like 'credential.helper=!*'})[0].Substring('credential.helper='.Length)
        $scope="credential.$remote"
        # Windows PowerShell 5.1 drops a bare empty argument to a native command.
        $null=Get-WorkspaceGit @('config','--local','--replace-all',"$scope.helper",'""')
        $null=Get-WorkspaceGit @('config','--local','--add',"$scope.helper",$helper)
        $null=Get-WorkspaceGit @('config','--local',"$scope.useHttpPath",'true')
        $null=Get-WorkspaceGit @('config','--local',('http.'+([uri]$remote).GetLeftPart('Authority')+'/.proxy'),'""')
        $files=@('.playablerelay/project.json','.playablerelay/runtime','Design/SddSpace.md','Plugins/UEEditorMCP','.gitignore')
        if (Test-Path -LiteralPath (Join-Path $projectRoot 'memory-bank') -PathType Container) { $files+='memory-bank' }
        if ($specFolder.StartsWith(($projectRoot+'\'),[StringComparison]::OrdinalIgnoreCase)) { $files+=$specFolder.Substring($projectRoot.Length+1).Replace('\','/') }
        $published=Invoke-RelayGit $projectRoot @('cat-file','-e','HEAD:Plugins/UEEditorMCP/.playablerelay-revision') -AllowFailure
        if ($published.Code) {
            $null=Save-RelayHistory -Project $descriptor -Files $files -Message 'Prepare development skills, specifications and editor tools'
        }
        $null=Get-WorkspaceGit (@($gitAuth)+@('push','--set-upstream','relay','HEAD'))
    }
    $url=Get-WorkspaceGit @('remote','get-url','relay')
    if ($url -notmatch '^http://127\.0\.0\.1:\d+/[a-z0-9-]+/[a-z0-9-]+\.git$') { throw 'Expected the project-specific loopback repository.' }
    $head=Get-WorkspaceGit @('rev-parse','HEAD')
    $branch=Get-WorkspaceGit @('symbolic-ref','HEAD')
    $tip=Get-WorkspaceGit (@($gitAuth)+@('ls-remote','--exit-code','relay',$branch))
    if (($tip -split '\s+')[0] -ne $head) { throw 'The private Git remote differs from the local branch.' }
    $null=Get-WorkspaceGit @('lfs','fsck')
    $report.gitRevision=$head
    $report.gitRemote=$url
    $report.checks.gitService='passed'
    $report.stage='build'
    $engineArgs=@{Project=$descriptor}
    if ($EngineRoot) { $engineArgs.EngineRoot=$EngineRoot }
    elseif ($prior -and $prior.engineRoot) { $engineArgs.EngineRoot=$prior.engineRoot }
    try { $engine=Get-RelayEngine @engineArgs } catch {
        $report.status='engine-required'; $report.detail=$_.Exception.Message; $report.nextAction='provision-project'; $exitCode=2; return
    }
    $report.engine=$engine.Version
    $argsUE=@('-Project',$descriptor,'-EngineRoot',$engine.Root)
    $null=Invoke-WorkspaceStep $deploy (@('build')+$argsUE)
    $report.checks.build='passed'
    $report.stage='editor-mcp'
    $verifiedMcp=Invoke-WorkspaceStep $mcp (@('-Action','Verify')+$argsUE)
    if (!($verifiedMcp -match '^UE_MCP_ACTOR_QUERY_OK ')) { throw 'The live editor returned no verified actor query.' }
    $report.checks.editorMcp='passed'
    $report.stage='playtest'
    $play=Invoke-WorkspaceStep $deploy (@('test')+$argsUE)
    $marker=@($play | Where-Object { $_ -match '^PLAY_VERIFIED report=' })
    if ($marker.Count -ne 1 -or $marker[0] -notmatch '^PLAY_VERIFIED report=(.+?) screenshot=(.+)$') { throw 'Missing PIE report and screenshot.' }
    $report.playtest=[ordered]@{report=$Matches[1];screenshot=$Matches[2]}
    $playSummary = Read-RelayJson $report.playtest.report
    $report.playtest.test = @($playSummary.tests | Where-Object state -eq 'Success')[0].fullTestPath
    $report.checks.playtest='passed'
    if ($report.checks.sdd -eq 'connector-readback-required') {
        $report.stage='sdd'; $report.status='sdd-sync-required'; $report.nextAction='verify-project'; $exitCode=2; return
    }
    $report.stage='complete'; $report.status='ready'; $exitCode=0
} catch { $report.error=$_.Exception.Message; if (!$report.nextAction) { $report.nextAction=$Action } }
finally {
    if ($hasLock) { $lock.ReleaseMutex() }
    if ($lock) { $lock.Dispose() }
    $json=ConvertTo-Json $report -Depth 6
    if ($ReportPath) {
        $out=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReportPath)
        Set-RelayAtomicFile $out {param($tmp) [IO.File]::WriteAllText($tmp,$json)}
    }
    [Console]::WriteLine($json)
    exit $exitCode
}
