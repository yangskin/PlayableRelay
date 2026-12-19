# Check the released command in two independent Windows checkouts. Optional UE
# coverage uses the restored, hand-tuned disposable game from acceptance.ps1.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Archive, [string]$TunedFixture, [string]$EngineRoot, [string]$ClientNote, [string]$InstallerDirectory)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$zip = (Get-Item -LiteralPath $Archive).FullName
$digest = (Get-FileHash -LiteralPath $zip).Hash.ToLowerInvariant()
if ($digest -ne ([IO.File]::ReadAllText($zip + '.sha256').Trim().Split(' ')[0])) { throw 'Bad release digest.' }
if ([bool]$EngineRoot -ne [bool]$TunedFixture) { throw 'Pass both -EngineRoot and -TunedFixture for the real editor check.' }
$work = Join-Path ([IO.Path]::GetTempPath()) ('RelayHandoff-' + [guid]::NewGuid().ToString('N').Substring(0,12))
for ($dir = [IO.Directory]::GetParent($work); $dir; $dir = $dir.Parent) {
    foreach ($marker in '.git','.svn','.p4config','p4config.txt') {
        if (Test-Path -LiteralPath (Join-Path $dir.FullName $marker)) { throw "Choose an unversioned temp directory: $dir" }
    }
}
$release = Join-Path $work 'release'
$first = Join-Path $work 'First game'
$second = Join-Path $work 'Next client'
Expand-Archive -LiteralPath $zip -DestinationPath $release
$cmd = Join-Path $release 'relay.cmd'
function Run-Relay([string[]]$Arguments, [string]$ExpectError) {
    $ErrorActionPreference = 'Continue'
    $lines = @(& $cmd @Arguments 2>&1 | ForEach-Object { "$_" })
    if ($ExpectError) {
        if (!$LASTEXITCODE -or !($lines -match $ExpectError)) { throw "Expected $ExpectError. Got: $lines" }
    } elseif ($LASTEXITCODE) { throw "relay.cmd $($Arguments[0]) failed: $lines" }
    else { $lines }
}
function Run-Git([string[]]$Arguments) {
    $output = & git.exe @Arguments
    if ($LASTEXITCODE) { throw "git $($Arguments[0]) failed." }
    $output
}
function Configure-Clone([string]$Game) {
    $descriptor = Join-Path $Game 'RelaySeed.uproject'
    & (Join-Path $release 'scripts/dev-mcp.ps1') -Action Configure -Project $descriptor -EngineRoot $EngineRoot -Offline -InstallerDirectory $InstallerDirectory | Out-Host
    if ($LASTEXITCODE) { throw 'Could not configure the project MCP runtime for this checkout.' }
}
function Read-Cube([string]$Game) {
    Run-Relay @('build','-Project',$Game,'-EngineRoot',$EngineRoot) | Out-Host
    $lookup = Run-Relay @('find-object','-Project',$Game,'-EngineRoot',$EngineRoot,'-Name','RelayCube')
    $line = @($lookup -match '^OBJECT_LOOKUP status=found .* report=')
    if ($line.Count -ne 1) { throw "Expected a resolved cube: $lookup" }
    $file = $line[0] -replace '^.* report=',''
    $result = [IO.File]::ReadAllText($file) | ConvertFrom-Json
    $cube = $result.matches[0]
    $cm = $cube.positionCm
    if ($cm.Count -ne 3 -or $cm[0] -ne 0 -or $cm[1] -ne 65 -or $cm[2] -ne 65 -or
        $cube.materials -notcontains '/Game/RelayEdits/CubeColor.CubeColor') {
        throw "Expected the retained placement and material in $file"
    }
    return $file
}
$report = [ordered]@{ release = $digest; workspace = $work }
if ($TunedFixture) {
    Run-Git @('clone','--no-local','--',(Get-Item -LiteralPath $TunedFixture).FullName,$first)
    Run-Git @('-C',$first,'lfs','pull')
    Configure-Clone $first
    # acceptance.ps1 saves the tuned assets. Provision's managed runtime and
    # plugin must also be in the handoff baseline before cloning that game.
    $setupFiles = Join-Path $work 'setup-files.json'
    [IO.File]::WriteAllText($setupFiles,'[".gitignore",".playablerelay/runtime","Plugins/UEEditorMCP"]')
    Run-Relay @('save','-Project',$first,'-PathsFile',$setupFiles,'-Message','Prepare the bound MCP runtime for handoff') | Out-Host
    $material = 'Content/RelayEdits/CubeColor.uasset'
    $report.materialSha256 = (Get-FileHash -LiteralPath (Join-Path $first $material)).Hash
    $report.editorBefore = Read-Cube $first
} else { Run-Relay @('create','-PrepareOnly','-Destination',$first) | Out-Host }
$map = if ($TunedFixture) { 'Content/Maps/RelayStart.umap' } else { 'Content/Maps/L_Empty.umap' }
$mapDigest = (Get-FileHash -LiteralPath (Join-Path $first $map)).Hash
$task = -join @([char]0x673a,[char]0x5173)
$relative = ".playablerelay/memory/$task.md"
$folder = Join-Path $first '.playablerelay/memory'
$source = Join-Path $work 'draft note.md'
$argsRead = @('handoff','-Project',$first,'-Name',$task)
if ((Run-Relay @('handoff','-Project',$first)) -cne 'HANDOFF tasks=0' -or
    (Run-Relay $argsRead) -cne "HANDOFF task=$task revision=none" -or (Test-Path -LiteralPath $folder)) {
    throw 'An empty task read must be side-effect free.'
}
$body = "# $task`nDecision: retain the saved cube position.`nTried: actor label alone was ambiguous.`nEvidence: inspect the saved map.`nNext: verify from the second checkout."
if ($ClientNote) {
    $body = [IO.File]::ReadAllText((Get-Item -LiteralPath $ClientNote).FullName).Replace("`r`n","`n").TrimEnd()
    $report.inputNote = (Get-FileHash -LiteralPath $ClientNote).Hash
}
[IO.File]::WriteAllText($source,$body)
$revision = (Get-FileHash -LiteralPath $source).Hash.ToLowerInvariant()
$argsWrite = $argsRead + @('-NoteFile',$source,'-Revision','none')
$saved = Run-Relay $argsWrite
if ($saved -cne "HANDOFF task=$task revision=$revision saved" -or (Run-Relay $argsWrite) -notmatch ' unchanged$') { throw 'Write or retry failed.' }
$body += "`nKeep the current material."
[IO.File]::WriteAllText($source,$body)
Run-Relay $argsWrite 'Handoff conflict'
$argsWrite[-1] = $revision
$lock = [IO.File]::Open((Join-Path $folder "$task.lock"),'CreateNew','ReadWrite','None')
try { Run-Relay $argsWrite 'Cannot lock task' }
finally { $lock.Dispose(); [IO.File]::Delete((Join-Path $folder "$task.lock")) }
if ((Get-FileHash -LiteralPath (Join-Path $first $relative)).Hash -ine $revision) { throw 'Rejected write changed the saved note.' }
$next = (Get-FileHash -LiteralPath $source).Hash.ToLowerInvariant()
if ((Run-Relay $argsWrite) -cne "HANDOFF task=$task revision=$next saved") { throw 'Valid edit failed.' }
Run-Relay @('handoff','-Project',$first,'-Name','../other','-NoteFile',$source,'-Revision','none') 'Invalid task name'
Run-Relay @('handoff','-Project',$first,'-Name','NUL') 'Invalid task name'
[IO.File]::WriteAllBytes($source,[byte[]](0xff,0xff))
Run-Relay @('handoff','-Project',$first,'-Name','bad','-NoteFile',$source,'-Revision','none') 'UTF|encoding|byte'
$listed = @(Run-Relay @('handoff','-Project',$first))
if ($listed.Count -ne 2 -or $listed[0] -ne 'HANDOFF tasks=1' -or $listed[1] -cne $task) { throw "Unexpected task list: $listed" }
[IO.File]::WriteAllText($source,'Separate task')
Run-Relay @('handoff','-Project',$first,'-Name','Lighting notes','-NoteFile',$source,'-Revision','none') | Out-Host
Run-Relay @('save','-Project',$first,'-Files',$relative,'-Message','Pass the cube task to the next client') | Out-Host
Run-Git @('clone','--no-local','--',$first,$second)
Run-Git @('-C',$second,'lfs','pull')
$lines = @(Run-Relay @('handoff','-Project',$second,'-Name',$task))
if ($lines[0] -cne "HANDOFF task=$task revision=$next" -or ($lines[1..($lines.Count-1)] -join "`n") -cne $body) {
    throw 'The new client could not recover the exact revision and Unicode task note.'
}
if ((Run-Relay @('handoff','-Project',$second,'-Name','Lighting notes')) -cne 'HANDOFF task=Lighting notes revision=none') {
    throw 'Saving one task included an unrelated task.'
}
if ($TunedFixture) {
    Configure-Clone $second
    $report.editorAfter = Read-Cube $second
    if ((Get-FileHash -LiteralPath (Join-Path $second $material)).Hash -ne $report.materialSha256) {
        throw 'The assigned material changed during the handoff.'
    }
}
if ($mapDigest -ne (Get-FileHash -LiteralPath (Join-Path $second $map)).Hash -or (Run-Git @('-C',$second,'status','--porcelain'))) {
    throw 'The receiving project differs from the saved handoff.'
}
$report.revision = $next
$report.mapSha256 = $mapDigest
$report.checkout = Run-Git @('-C',$second,'rev-parse','HEAD')
$report.result = 'passed'
$resultPath = Join-Path $work 'handoff.json'
[IO.File]::WriteAllText($resultPath,($report | ConvertTo-Json))
Write-Output "HANDOFF_OK report=$resultPath"
