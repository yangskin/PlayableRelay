[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('build','play','test','find-object','package-playtest','discover-editor-tools','open-editor')][string]$Action,
    [Parameter(Mandatory=$true)][string]$Project,
    [Parameter(Mandatory=$true)][string]$RequestPath
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$packageRoot = Split-Path -Parent $PSScriptRoot
try {
    $request = Get-Content -LiteralPath $RequestPath -Encoding UTF8 -Raw | ConvertFrom-Json
    if (!$request -or $request -isnot [pscustomobject]) { throw 'Expected a JSON object.' }
    $allowed = @{
        'build'=@('EngineRoot','Target'); 'play'=@('EngineRoot','Map');
        'test'=@('EngineRoot','ReportDir'); 'find-object'=@('EngineRoot','Name','Map','ReportDir');
        'package-playtest'=@('EngineRoot','Revision','Destination','ControlsFile','Map');
        'discover-editor-tools'=@('EngineRoot','ReportPath'); 'open-editor'=@('EngineRoot','Mode')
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
                        throw "Editor module BuildId mismatch. Engine=$engineBuildId module=$moduleBuildId file=$moduleFile. Choose the matching UE installation or rebuild this project and its plugins with the selected engine; inspect Engine/Build/Build.version as well."
                    }
                }
            }
            $listeners = @(Get-NetTCPConnection -State Listen -LocalPort 55558 -ErrorAction SilentlyContinue)
            if ($listeners.Count) {
                $owners = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
                if ($owners.Count -ne 1) { throw 'Editor MCP port has multiple owners; inspect the existing session.' }
                $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($owners[0])"
                $quotedDescriptor = '"' + $descriptor + '"'
                if (!$owner -or $owner.Name -notmatch '^UnrealEditor(-Cmd)?\.exe$' -or !$owner.CommandLine -or $owner.CommandLine.IndexOf($quotedDescriptor,[StringComparison]::OrdinalIgnoreCase) -lt 0) {
                    throw 'Editor MCP port belongs to another process or project; preserve it and use the correct existing session.'
                }
                [ordered]@{status='reused';pid=[int]$owner.ProcessId;project=$descriptor;port=55558} | ConvertTo-Json -Compress
                break
            }
            $editorArgs = @('"' + $descriptor + '"','-NoLiveCoding')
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
                $found = @(Get-NetTCPConnection -State Listen -LocalPort 55558 -ErrorAction SilentlyContinue)
                if ($found.Count) {
                    $owners = @($found | Select-Object -ExpandProperty OwningProcess -Unique)
                    if ($owners.Count -ne 1) { throw 'Editor MCP port has multiple owners; inspect the existing session.' }
                    $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($owners[0])"
                    $quotedDescriptor = '"' + $descriptor + '"'
                    if (!$owner -or $owner.Name -notmatch '^UnrealEditor(-Cmd)?\.exe$' -or !$owner.CommandLine -or
                        $owner.CommandLine.IndexOf($quotedDescriptor,[StringComparison]::OrdinalIgnoreCase) -lt 0 -or
                        $owner.CreationDate -lt $launchTime.AddSeconds(-2)) {
                        throw 'Editor MCP port was claimed by another process; preserve it and inspect the current session.'
                    }
                    [ordered]@{status='started';pid=[int]$owner.ProcessId;project=$descriptor;port=55558;mode=$mode} | ConvertTo-Json -Compress
                    break
                }
                Start-Sleep -Seconds 1
            }
            if (!$found.Count) { throw "Editor did not open its MCP port within 180 seconds. Inspect the project Saved/Logs directory and confirm the selected engine's Build.version and module BuildId." }
        }
        'build' { if ($params.Target) { $argsUE.Target=$params.Target }; Invoke-RelayBuild @argsUE }
        'play' { if ($params.Map) { $argsUE.Map=$params.Map }; Invoke-RelayPlay @argsUE }
        'test' { if ($params.ReportDir) { $argsUE.ReportDir=$params.ReportDir }; Invoke-RelayAutomation @argsUE }
        'find-object' { Invoke-RelayObjectLookup @argsUE -Name $params.Name -Map $params.Map -ReportDir $params.ReportDir }
        'discover-editor-tools' {
            $report = $params.ReportPath
            if (!$report) { $report=Join-Path (Split-Path -Parent $descriptor) 'Saved/PlayableRelay/native-editor-tools.json' }
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($report)))
            $python=Join-Path $engine.Root 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
            & $python -I (Join-Path $packageRoot 'tools/ue_list_editor_tools.py') --project $descriptor --engine $engine.Root --report $report
            exit $LASTEXITCODE
        }
        'package-playtest' {
            if (!$params.Revision -or !$params.Destination) { throw 'Supply Revision and Destination.' }
            $packArgs=@('--project',$descriptor,'--engine',$engine.Root,'--revision',$params.Revision,'--destination',$params.Destination)
            if ($params.ControlsFile) { $packArgs+=@('--controls',$params.ControlsFile) }
            if ($params.Map) { $packArgs+=@('--map',$params.Map) }
            $python=Join-Path $engine.Root 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
            & $python -I (Join-Path $packageRoot 'tools/ue_package_playtest.py') @packArgs
            exit $LASTEXITCODE
        }
    }
    exit 0
} catch {
    [Console]::Error.WriteLine('ERROR ' + $_.Exception.Message)
    exit 1
}
