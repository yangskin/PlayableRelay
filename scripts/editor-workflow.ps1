[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('build','play','test','find-object','package-playtest','discover-editor-tools','open-editor','generate-cpp-database','prepare-cpp-index','asset-workflow','install-platforming-template-assets','install-template-assets')][string]$Action,
    [Parameter(Mandatory=$true)][string]$Project,
    [Parameter(Mandatory=$true)][string]$RequestPath
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$packageRoot = Split-Path -Parent $PSScriptRoot
function Get-RelayWorkflowPython {
    $lock = Get-Content -LiteralPath (Join-Path $packageRoot 'offline/tool-python.lock.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $exe = Join-Path $env:LOCALAPPDATA ("PlayableRelay/runtimes/python-" + $lock.standalone_archive.version + "/python.exe")
    if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'Managed tool Python missing. Run agent-setup and retry.' }
    return $exe
}
$projectLock = $null
$ownsProjectLock = $false
$openError = 'editor_open_failed'
$openPid = $null
function Get-OpeningProjectEditor([string] $ProjectFile) {
    $argument = '(?:^|\s)"?(?:-Project="?)?' + [Regex]::Escape($ProjectFile) + '"?(?=\s|$)'
    Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" |
        Where-Object { $_.CommandLine -and $_.CommandLine.Replace('/','\') -match $argument }
}
try {
    $request = Get-Content -LiteralPath $RequestPath -Encoding UTF8 -Raw | ConvertFrom-Json
    if (!$request -or $request -isnot [pscustomobject]) { throw 'Expected a JSON object.' }
    if ($Action -in 'build','play','test','asset-workflow','open-editor','install-platforming-template-assets','install-template-assets') {
        $bound = (Get-Item -LiteralPath $Project -ErrorAction Stop).FullName.ToUpperInvariant()
        $hasher = [Security.Cryptography.SHA256]::Create()
        try { $key = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($bound))).Replace('-','') }
        finally { $hasher.Dispose() }
        $projectLock = [Threading.Mutex]::new($false,('Global\PlayableRelay-asset-' + $key))
        try { $ownsProjectLock = $projectLock.WaitOne(0) }
        catch [Threading.AbandonedMutexException] { $ownsProjectLock = $true }
        if (!$ownsProjectLock) {
            if ($Action -eq 'open-editor') {
                $openError = 'editor_open_in_progress'
                throw 'A bound project operation is in progress. Wait for its receipt and retry.'
            }
            [ordered]@{status='failed';error='asset_host_busy';retryable=$true;recovery='Wait for the active operation on this project, then retry.'} | ConvertTo-Json -Compress
            exit 1
        }
    }
    if ($Action -eq 'asset-workflow') {
        $descriptor = (Get-Item -LiteralPath $Project -ErrorAction Stop).FullName
        if ([IO.Path]::GetExtension($descriptor) -ine '.uproject') { throw 'Project must be a .uproject descriptor.' }
        . (Join-Path $PSScriptRoot 'engine.ps1')
        $editors = @(Get-OpeningProjectEditor $descriptor)
        $live = $editors.Count -eq 1 -and $editors[0].Name -ieq 'UnrealEditor.exe' -and $request._relay_action -in 'snapshot-asset-state','reimport-static-mesh'
        if ($editors.Count -and !$live) {
            [ordered]@{status='failed';error='editor_session_active';recovery='Save and safely close the bound project Editor, or wait for the active project operation, then retry.'} | ConvertTo-Json -Compress
            exit 1
        }
        $python = Get-RelayWorkflowPython
        $workerArgs = @('--project',$descriptor,'--request',$RequestPath)
        if ($live) { $workerArgs += '--live' }
        elseif ($request._relay_action -ne 'recover-asset-operation') {
            $engine = Get-RelayEngine -Project $descriptor -EngineRoot $request.EngineRoot
            $workerArgs += @('--editor',$engine.CmdEditor)
        }
        & $python -I (Join-Path $packageRoot 'tools/ue_asset_process.py') @workerArgs
        exit $LASTEXITCODE
    }
    $allowed = @{
        'build'=@('EngineRoot','Target','BuildMode'); 'play'=@('EngineRoot','Map');
        'generate-cpp-database'=@('EngineRoot','Target','SourceFile');
        'prepare-cpp-index'=@('EngineRoot','Target');
        'test'=@('EngineRoot','ReportDir','TestName'); 'find-object'=@('EngineRoot','Name','Map','ReportDir');
        'package-playtest'=@('EngineRoot','Revision','Destination','ControlsFile','Map');
        'discover-editor-tools'=@('EngineRoot','ReportPath','Probe'); 'open-editor'=@('EngineRoot','Mode','Map')
        'install-platforming-template-assets'=@('EngineRoot'); 'install-template-assets'=@('EngineRoot','Template')
    }
    $params = @{}
    foreach ($property in $request.PSObject.Properties) {
        if ($property.Name -cnotin $allowed[$Action] -or $property.Value -isnot [string]) { throw "Unexpected or invalid argument: $($property.Name)" }
        $params[$property.Name] = $property.Value
    }
    $descriptor = (Get-Item -LiteralPath $Project -ErrorAction Stop).FullName
    if ([IO.Path]::GetExtension($descriptor) -ine '.uproject') { throw 'Project must be a .uproject descriptor.' }
    . (Join-Path $PSScriptRoot 'engine.ps1')
    $engineArgs = @{Project=$descriptor}
    if ($params.EngineRoot) { $engineArgs.EngineRoot=$params.EngineRoot }
    $engine=Get-RelayEngine @engineArgs
    $argsUE=@{Engine=$engine;Project=$descriptor}
    switch ($Action) {
        { $_ -in 'install-platforming-template-assets','install-template-assets' } {
            $templateArgs=@()
            if ($Action -eq 'install-template-assets') {
                if (!$params.Template) { throw 'Template is required.' }; $templateArgs=@('--template',$params.Template)
            }
            $python = Get-RelayWorkflowPython
            & $python -I (Join-Path $packageRoot 'tools/ue_platforming_template.py') --project $descriptor --engine $engine.Root @templateArgs
            exit $LASTEXITCODE
        }
        'open-editor' {
            $mode = if ($params.Mode) { $params.Mode } else { 'window' }
            if ($mode -cnotin @('window','offscreen')) { throw 'Mode must be window or offscreen.' }
            $engineModules = Join-Path $engine.Root 'Engine/Binaries/Win64/UnrealEditor.modules'
            if (Test-Path -LiteralPath $engineModules -PathType Leaf) {
                $engineBuildId = (Get-Content -Raw -Encoding UTF8 $engineModules | ConvertFrom-Json).BuildId
                $moduleFiles = @(Join-Path (Split-Path -Parent $descriptor) 'Binaries/Win64/UnrealEditor.modules')
                $moduleFiles += Join-Path (Split-Path -Parent $descriptor) 'Plugins/UEEditorMCP/Binaries/Win64/UnrealEditor.modules'
                foreach ($moduleFile in $moduleFiles) {
                    if (!(Test-Path -LiteralPath $moduleFile -PathType Leaf)) { continue }
                    $moduleBuildId = (Get-Content -Raw -Encoding UTF8 $moduleFile | ConvertFrom-Json).BuildId
                    if ($engineBuildId -and $moduleBuildId -and $engineBuildId -ne $moduleBuildId) {
                        $openError = 'editor_build_id_mismatch'
                        throw "Editor module BuildId mismatch. Engine=$engineBuildId module=$moduleBuildId file=$moduleFile. Choose the matching UE installation or rebuild this project and its plugins with the selected engine; inspect Engine/Build/Build.version as well."
                    }
                }
            }
            $endpointFile = Join-Path (Split-Path -Parent $descriptor) '.playablerelay/mcp/editor-endpoint.json'
            function Get-ProjectListener {
                $marker = Join-Path (Split-Path -Parent $descriptor) 'Plugins/UEEditorMCP/.playablerelay-revision'
                if ((Test-Path -LiteralPath $marker) -and (Get-Content -Raw -LiteralPath $marker).Trim().EndsWith(':ue59-support')) {
                    $port = 55558 # Compatibility with the unmodified legacy plugin.
                    $expectedPid = 0
                } else {
                    if (!(Test-Path -LiteralPath $endpointFile)) { return }
                    $endpoint = Get-Content -Raw -LiteralPath $endpointFile -Encoding UTF8 | ConvertFrom-Json
                    $port = [int]$endpoint.port
                    $expectedPid = [int]$endpoint.pid
                    if ($expectedPid -lt 1 -or $port -lt 1 -or $port -gt 65535) { throw 'Invalid project editor endpoint.' }
                }
                foreach ($owner in @(Get-OpeningProjectEditor $descriptor)) {
                    if ($expectedPid -and $owner.ProcessId -ne $expectedPid) { continue }
                    if (Get-NetTCPConnection -State Listen -LocalAddress 127.0.0.1 -LocalPort $port -OwningProcess $owner.ProcessId -ErrorAction SilentlyContinue) {
                        return [ordered]@{pid=[int]$owner.ProcessId;project=$descriptor;port=$port}
                    }
                }
            }
            $active = Get-ProjectListener
            if ($active) {
                $active.status='reused'
                $active | ConvertTo-Json -Compress
                break
            }
            $starting = @(Get-OpeningProjectEditor $descriptor)
            if ($starting.Count) {
                if ($starting.Count -eq 1) { $openPid = [int]$starting[0].ProcessId }
                $openError = 'editor_start_pending'
                throw 'This project already has an editor process. Inspect Saved/Logs and retry project.open_editor when its MCP listener is ready.'
            }
            # Avoid a shared default Epic MCP port when two projects are open.
            # The native client checks the owning editor PID and project again at initialize.
            $reservation = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
            try {
                $reservation.Start()
                $nativePort = $reservation.LocalEndpoint.Port
            } finally { $reservation.Stop() }
            $editorArgs = @(('"' + $descriptor + '"'),'-NoLiveCoding','-ModelContextProtocolStartServer',"-ModelContextProtocolPort=$nativePort")
            if ($params.Map) {
                if ($params.Map -cnotmatch '^/Game/(?:\w+/)*\w+$') { throw 'Expected a saved /Game map.' }
                $editorArgs = @($editorArgs[0], $params.Map) + $editorArgs[1..($editorArgs.Count-1)]
            }
            if ($mode -eq 'offscreen') { $editorArgs += @('-RenderOffscreen','-unattended','-nosplash','-nosound') }
            if (![Environment]::UserInteractive) { throw 'No interactive Windows desktop is available; open the project in a signed-in desktop session and retry.' }
            $launchTime = [DateTime]::Now
            $shell = New-Object -ComObject Shell.Application
            $desktopHandle = 0
            $desktop = $shell.Windows().FindWindowSW(0, 0, 8, [ref]$desktopHandle, 1)
            if (!$desktop -or !$desktop.Document -or !$desktop.Document.Application) { throw 'Explorer desktop automation is unavailable; sign in to an interactive Windows desktop and retry.' }
            $windowStyle = if ($mode -eq 'offscreen') { 0 } else { 1 }
            $desktop.Document.Application.ShellExecute($engine.Editor, ($editorArgs -join ' '), (Split-Path -Parent $descriptor), 'open', $windowStyle)
            $deadline = [DateTime]::UtcNow.AddSeconds(180)
            $found = @()
            while ([DateTime]::UtcNow -lt $deadline) {
                $found = Get-ProjectListener
                if ($found) {
                    $found.status='started'
                    $found.mode=$mode
                    $found | ConvertTo-Json -Compress
                    break
                }
                Start-Sleep -Seconds 1
            }
            if (!$found) {
                $starting = @(Get-OpeningProjectEditor $descriptor)
                $openError = 'editor_listener_unavailable'
                if ($starting.Count -eq 1) { $openError = 'editor_start_pending'; $openPid = [int]$starting[0].ProcessId }
                throw 'The editor listener was not ready within 180 seconds. Inspect Saved/Logs and retry project.open_editor on the same project.'
            }
        }
        'build' {
            $held = @(Get-OpeningProjectEditor $descriptor)
            if ($held.Count) { throw "Bound editor active. Inspect PID $($held.ProcessId -join ',') before linking." }
            if ($params.Target) { $argsUE.Target=$params.Target }
            if ($params.ContainsKey('BuildMode')) {
                if ($params.BuildMode -cne 'serial') { throw 'Unexpected build mode.' }
                $argsUE.Serial = $true
            }
            Invoke-RelayBuild @argsUE }
        'generate-cpp-database' { New-RelayCppDatabase @argsUE -SourceFile $params.SourceFile -Target $params.Target }
        'prepare-cpp-index' { New-RelayCppDatabase @argsUE -ProjectIndex -Target $params.Target }
        'play' {
            if (@(Get-OpeningProjectEditor $descriptor).Count) { throw 'The bound project already has an editor. Check project.development_status.' }
            if ($params.Map) { $argsUE.Map=$params.Map }
            Invoke-RelayPlay @argsUE
        }
        'test' {
            if ($params.ReportDir) { $argsUE.ReportDir=$params.ReportDir }
            if ($params.ContainsKey('TestName')) { $argsUE.TestName=$params.TestName }
            Invoke-RelayAutomation @argsUE
        }
        'find-object' { Invoke-RelayObjectLookup @argsUE -Name $params.Name -Map $params.Map -ReportDir $params.ReportDir }
        'discover-editor-tools' {
            $report = $params.ReportPath
            if (!$report) { $report=Join-Path (Split-Path -Parent $descriptor) 'Saved/PlayableRelay/native-editor-tools.json' }
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($report)))
            $python = Get-RelayWorkflowPython
            $probeArgs = @()
            if ($params.ContainsKey('Probe')) {
                if ($params.Probe -cnotin 'local','fab-public') { throw 'Expected Probe local or fab-public.' }
                $probeArgs = @('--probe', $params.Probe)
            }
            & $python -I (Join-Path $packageRoot 'tools/ue_list_editor_tools.py') --project $descriptor --engine $engine.Root --report $report @probeArgs
            exit $LASTEXITCODE
        }
        'package-playtest' {
            if (!$params.Revision -or !$params.Destination) { throw 'Supply Revision and Destination.' }
            $packArgs=@('--project',$descriptor,'--engine',$engine.Root,'--revision',$params.Revision,'--destination',$params.Destination)
            if ($params.ControlsFile) { $packArgs+=@('--controls',$params.ControlsFile) }
            if ($params.Map) { $packArgs+=@('--map',$params.Map) }
            $python = Get-RelayWorkflowPython
            & $python -I (Join-Path $packageRoot 'tools/ue_package_playtest.py') @packArgs
            exit $LASTEXITCODE
        }
    }
    exit 0
} catch {
    if ($Action -eq 'test' -and $request.PSObject.Properties['TestName']) {
        [ordered]@{status='failed';error='named_test_failed';message=$_.Exception.Message;
            recovery='Inspect the run log and report, verify the exact TestName in the built project, and retry.'} | ConvertTo-Json -Compress
        exit 1
    }
    if ($Action -eq 'install-platforming-template-assets') {
        [ordered]@{status='failed';error='template_host_unavailable';message=$_.Exception.Message;
            recovery='Check the bound project and UE 5.9 installation. Retry the same named action.'} | ConvertTo-Json -Compress
        exit 1
    }
    if ($Action -eq 'asset-workflow') {
        [ordered]@{status='failed';error='asset_workflow_unavailable';message=$_.Exception.Message;
            recovery='Check the bound project and its UE 5.9 installation, then retry the same named asset action.'} | ConvertTo-Json -Compress
        exit 1
    }
    if ($Action -in 'generate-cpp-database','prepare-cpp-index') {
        [ordered]@{status='failed';error='cpp_database_failed';message=$_.Exception.Message;
            recovery='Check the project-relative .cpp path, Editor target, selected UE installation and the UBT log if present.'} | ConvertTo-Json -Compress
        exit 1
    }
    if ($Action -eq 'open-editor') {
        [ordered]@{status='failed';error=$openError;message=$_.Exception.Message;pid=$openPid;
            recovery='Check the project Saved/Logs and retry the same named action with its matching engine.'} | ConvertTo-Json -Compress
        exit 1
    }
    [Console]::Error.WriteLine('ERROR ' + $_.Exception.Message)
    exit 1
} finally {
    if ($ownsProjectLock) { $projectLock.ReleaseMutex() }
    if ($projectLock) { $projectLock.Dispose() }
}
