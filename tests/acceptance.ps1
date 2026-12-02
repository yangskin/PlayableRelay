# End-to-end release test. Leaves the two independent projects and evidence on disk.
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Archive,
    [string] $EngineRoot = $env:UE_5_9_ROOT,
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
function Run-EditorScript([string] $Folder, [string] $Script, [string] $Marker, [string] $Name) {
    $log = Join-Path $work ($Name + '.log')
    $project = Join-Path $Folder $descriptor
    $options = @(('"' + $project + '"'), ('-ExecutePythonScript="' + $Script.Replace('\','/') + '"'),
        ('-abslog="' + $log + '"'), '-EnablePlugins=PythonScriptPlugin', '-unattended', '-nosplash', '-nullrhi',
        '-NoAnalytics', '-NoEpicPortal', '-DisableHttp', '-NoLiveCoding')
    $child = Start-Process -FilePath $engine.CmdEditor -ArgumentList $options -WindowStyle Hidden -PassThru
    if (!$child.WaitForExit(600000)) { $child.Kill(); throw "UE timed out: $log" }
    if ($child.ExitCode -ne 0 -or !(Select-String -Quiet -SimpleMatch -LiteralPath $log -Pattern $Marker)) {
        throw "UE script did not report $Marker (exit $($child.ExitCode)): $log"
    }
}
function Set-Fixture([string] $Folder, [string] $Mode) {
    $saved = [IO.Directory]::CreateDirectory((Join-Path $Folder 'Saved'))
    [IO.File]::WriteAllText((Join-Path $saved.FullName 'relay-acceptance-fixture'), $Mode)
    Run-EditorScript $Folder (Join-Path $PSScriptRoot 'editor_fixture.py') "RELAY_ACCEPTANCE_EDIT_OK $Mode" ('edit-' + $Mode + '-' + ([IO.Path]::GetFileName($Folder)))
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
    Run-Relay (@('build','-Project',$game) + $ueArgs)
}
Record 'offline Python in tool and editor' {
    $runner = Join-Path $engine.Root 'Engine/Binaries/ThirdParty/Python3/Win64/python.exe'
    $driver = Join-Path $PSScriptRoot 'offline_probe.py'
    $previousProbe = $env:RELAY_TEST_PROBE
    try {
        $env:RELAY_TEST_PROBE = Join-Path $package 'offline/check_runtime.py'
        $line = (& $runner -I $driver) -join ' '
        if ($LASTEXITCODE -ne 0 -or $line -notmatch 'PLAYABLERELAY_OFFLINE_TOOL_OK' -or $line -notmatch 'PLAYABLERELAY_SOCKET_DENIED_OK') { throw "Offline tool check failed: $line" }
        $report.toolPython = $line
        $env:RELAY_TEST_PROBE = Join-Path $package 'offline/check_editor.py'
        Run-EditorScript $game $driver 'PLAYABLERELAY_SOCKET_DENIED_OK probe=check_editor.py' 'offline-editor'
        if (!(Select-String -Quiet -SimpleMatch -LiteralPath (Join-Path $work 'offline-editor.log') -Pattern 'PLAYABLERELAY_OFFLINE_EDITOR_OK')) {
            throw 'Missing editor Python runtime evidence.'
        }
    } finally { $env:RELAY_TEST_PROBE = $previousProbe }
    Run-EditorScript $game (Join-Path $package 'tools/verify_map.py') 'PLAYABLERELAY_MAP_OK' 'default-map'
}
Record 'PIE from the released seed' {
    Run-Relay (@('test','-Project',$game,'-ReportDir',(Join-Path $work 'first-pie')) + $ueArgs)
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
    foreach ($file in @($mapPath,$materialPath)) {
        $copy = Get-FileHash -LiteralPath (Join-Path $clone $file)
        if ($copy.Hash -ne (Get-FileHash -LiteralPath (Join-Path $game $file)).Hash) { throw "Recovery bytes differ: $file" }
    }
    # Text files follow the user's Git line-ending rules in each checkout.
    $code = 'Source/RelaySeed/Private/RelaySeed.cpp'
    if ((Run-Git $clone @('hash-object','--',$code)) -ne (Run-Git $game @('rev-parse',('HEAD:' + $code)))) { throw 'Recovered module source differs from the saved blob.' }
    Run-Relay @('attach','-Project',$clone)
    Run-Relay (@('build','-Project',$clone) + $ueArgs)
    Set-Fixture $clone 'inspect'
    Run-Relay (@('test','-Project',$clone,'-ReportDir',(Join-Path $work 'restored-pie')) + $ueArgs)
}
Write-Output "ACCEPTANCE_OK report=$(Join-Path $work 'acceptance.json')"
