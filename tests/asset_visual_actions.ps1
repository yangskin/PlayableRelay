# Exercise the public release entry points against a newly built UE 5.9 project.
[CmdletBinding()]
param([Parameter(Mandatory)][string] $Archive, [Parameter(Mandatory)][string] $EngineRoot,
      [Parameter(Mandatory)][string] $EvidenceDirectory, [string] $InstallerDirectory, [switch] $Offline,
      [string] $EditorGate, [string] $PreparedFixture)
$ErrorActionPreference = 'Stop'
$zip = (Get-Item -LiteralPath $Archive).FullName
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
if (Test-Path -LiteralPath $out) { throw 'Choose a new evidence directory.' }
[void][IO.Directory]::CreateDirectory($out)
$scratch = Join-Path ([IO.Path]::GetTempPath()) ("Relay Visual Test " + [guid]::NewGuid().ToString('N').Substring(0,8))
$runtime = Join-Path $scratch 'release'
Expand-Archive -LiteralPath $zip -DestinationPath $runtime
$relay = Join-Path $runtime 'relay.cmd'
$game = Join-Path $scratch 'sample project'
$project = Join-Path $game 'RelaySeed.uproject'
if ($PreparedFixture) {
    $project = (Get-Item -LiteralPath $PreparedFixture -ErrorAction Stop).FullName
    $game = Split-Path -Parent $project
    if ([IO.Path]::GetExtension($project) -ine '.uproject' -or
        !(Test-Path -LiteralPath (Join-Path $game 'Saved/PlayableRelay/environment-ready.json') -PathType Leaf) -or
        (Test-Path -LiteralPath (Join-Path $game 'Content/VisualProof'))) {
        throw 'Select an initialized disposable fixture with an unused /Game/VisualProof folder.'
    }
    $installed = Join-Path $game '.playablerelay/runtime/release-manifest.json'
    if ((Get-FileHash -LiteralPath $installed).Hash -ne (Get-FileHash -LiteralPath (Join-Path $runtime 'release-manifest.json')).Hash) {
        throw 'The prepared fixture must use the runtime from the specified release ZIP.'
    }
}
$steps = [ordered]@{}

function Check($Condition,[string] $Message) { if (!$Condition) { throw $Message } }
function Invoke-Editor([string] $ActionId, [hashtable] $Params, [bool] $AllowFailure=$false) {
    $file=Join-Path $out ('mcp-'+[guid]::NewGuid().ToString('N')+'.json')
    [IO.File]::WriteAllText($file,(@{action_id=$ActionId;params=$Params} | ConvertTo-Json -Depth 6))
    $text = (& $relay editor-mcp -Project $project -Name ue_actions_run -ArgsFile $file) -join "`n"
    [IO.File]::WriteAllText(($file + '.response.json'), $text, [Text.UTF8Encoding]::new($false))
    $response = $text | ConvertFrom-Json
    if (!$AllowFailure) { Check ($LASTEXITCODE -eq 0 -and $response.success) "UEEditorMCP $ActionId failed: $($response.error); inspect $file.response.json" }
    return $response
}
function Start-TestEditor {
    $response=Invoke-Editor 'project.open_editor' @{EngineRoot=$EngineRoot;Mode='offscreen'} $true
    $pendingPid = 0
    if (!$response.success -and $response.error -eq 'editor_start_pending' -and $response.pid) {
        $pendingPid = [int]$response.pid
        $deadline = [DateTime]::UtcNow.AddMinutes(4)
        do {
            Start-Sleep -Seconds 10
            $owned = Get-CimInstance Win32_Process -Filter "ProcessId=$pendingPid" -ErrorAction SilentlyContinue
            Check ($owned -and $owned.Name -match '^UnrealEditor(-Cmd)?\.exe$' -and $owned.CommandLine -and
                   $owned.CommandLine.IndexOf(('"' + $project + '"'), [StringComparison]::OrdinalIgnoreCase) -ge 0) 'Pending Editor identity changed or process exited; inspect the saved host receipt.'
            $response=Invoke-Editor 'project.open_editor' @{EngineRoot=$EngineRoot;Mode='offscreen'} $true
            $samePending = ($response.error -eq 'editor_start_pending' -and [int]$response.pid -eq $pendingPid) -or $response.error -eq 'editor_open_in_progress'
        } while (!$response.success -and $samePending -and [DateTime]::UtcNow -lt $deadline)
    }
    Check $response.success "Editor startup failed or remains pending: $($response.error). Review its saved host receipt and logs."
    $started=$response.stdout | ConvertFrom-Json
    Check ($started.status -eq 'started' -or ($pendingPid -and $started.status -eq 'reused' -and [int]$started.pid -eq $pendingPid)) 'Expected a new isolated editor process or the same pending process.'
    $identity=Invoke-Editor 'editor.get_project_identity' @{}
    Check ($identity.pid -eq $started.pid) 'MCP is bound to a different process.'
    return $started.pid
}
function Close-TestEditor([int] $OwnedPid) {
    $null=Invoke-Editor 'editor.request_shutdown' @{force=$false;expected_pid=$OwnedPid}
    $deadline=[DateTime]::UtcNow.AddSeconds(45)
    while ((Get-Process -Id $OwnedPid -ErrorAction SilentlyContinue) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 250 }
    Check (!(Get-Process -Id $OwnedPid -ErrorAction SilentlyContinue)) 'Editor remained open after requesting a clean shutdown.'
}
function Run-Asset([string]$Label,[string]$Action,[hashtable]$Request,[string]$ExpectedError='') {
    $requestPath = Join-Path $out "$Label.request.json"
    [IO.File]::WriteAllText($requestPath, ($Request | ConvertTo-Json))
    $lines = @(& $relay $Action -Project $project -EngineRoot $EngineRoot -ArgsFile $requestPath -ReportDir (Join-Path $out 'runs'))
    $exit = $LASTEXITCODE
    $data = ($lines -join [Environment]::NewLine) | ConvertFrom-Json
    if ($ExpectedError) { Check ($exit -ne 0 -and $data.status -eq 'failed' -and $data.error -eq $ExpectedError) "$Label error: $lines" }
    else { Check ($exit -eq 0 -and $data.status -eq 'passed' -and $data.editorResult.success) "$Label failed: $lines" }
    Check ((Get-FileHash -LiteralPath $data.editorLog).Hash -ieq $data.logSha256) "$Label editor log missing or changed"
    $steps[$Label] = [ordered]@{status=$data.status;runId=$data.runId;error=$data.error;editorLogSha256=$data.logSha256}
    return $data
}
if (!$PreparedFixture) {
    & $relay create -PrepareOnly -Destination $game *> (Join-Path $out 'create.log')
    Check ($LASTEXITCODE -eq 0) 'Release project creation failed; inspect create.log.'
    $privateRuntime = Join-Path $game '.playablerelay/runtime'
    Expand-Archive -LiteralPath $zip -DestinationPath $privateRuntime
    $configArgs = @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + (Join-Path $runtime 'scripts/dev-mcp.ps1') + '"'),
        '-Action','Configure','-Project',('"' + $project + '"'))
    if ($Offline) { $configArgs += '-Offline' }
    if ($InstallerDirectory) { $configArgs += @('-InstallerDirectory',('"' + $InstallerDirectory + '"')) }
    $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $configured = Start-Process -FilePath $ps -ArgumentList $configArgs -WindowStyle Hidden -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $out 'config.log') -RedirectStandardError (Join-Path $out 'config-stderr.log')
    Check ($configured.ExitCode -eq 0) 'MCP configuration failed; inspect config.log and config-stderr.log.'
    & $relay build -Project $project -EngineRoot $EngineRoot *> (Join-Path $out 'build.log')
    Check ($LASTEXITCODE -eq 0) 'Release Editor build failed; inspect build.log.'
}
if ($EditorGate) {
    $deadline = [DateTime]::UtcNow.AddMinutes(30)
    while (!(Test-Path -LiteralPath $EditorGate -PathType Leaf) -and [DateTime]::UtcNow -lt $deadline) { Start-Sleep -Seconds 1 }
    Check (Test-Path -LiteralPath $EditorGate -PathType Leaf) 'Editor gate timed out; another test may still own port 55558.'
}
$firstPid = Start-TestEditor
$inputFbx = Join-Path $runtime 'examples/drawbridge/Art/Exports/deck-v1-static.fbx'
$importRequest = @{input=$inputFbx;destination='/Game/VisualProof';name='SM_Deck'}
$asset = '/Game/VisualProof/SM_Deck'
$imported = Run-Asset 'import' 'import-mesh' $importRequest
Check ($imported.editorResult.triangles -gt 0) 'Import produced no triangles.'
$null = Run-Asset 'existing' 'import-mesh' $importRequest 'ASSET_EXISTS'
$preview = Run-Asset 'preview' 'render-asset-preview' @{asset=$asset;size=256;output='preview.png'}
Add-Type -AssemblyName System.Drawing
$bitmap = [Drawing.Bitmap]::new((Join-Path $out 'preview.png'))
try {
    $colors = [Collections.Generic.HashSet[int]]::new()
    for ($y=0;$y -lt $bitmap.Height;$y+=3) { for ($x=0;$x -lt $bitmap.Width;$x+=3) { [void]$colors.Add($bitmap.GetPixel($x,$y).ToArgb()) } }
    Check ($bitmap.Width -eq 256 -and $bitmap.Height -eq 256 -and $colors.Count -gt 6) 'Mesh preview lacks visible detail.'
} finally { $bitmap.Dispose() }
$image = [Drawing.Bitmap]::new(64,64)
$canvas = [Drawing.Graphics]::FromImage($image)
try {
    $canvas.Clear([Drawing.Color]::Navy)
    $canvas.FillRectangle([Drawing.Brushes]::Gold,8,8,18,46)
    $canvas.FillRectangle([Drawing.Brushes]::Tomato,30,24,26,16)
    $image.Save((Join-Path $out 'custom.png'),[Drawing.Imaging.ImageFormat]::Png)
} finally { $canvas.Dispose(); $image.Dispose() }
$set = Run-Asset 'set' 'set-asset-thumbnail' @{asset=$asset;input='custom.png'}
Check ($set.editorResult.saved) 'Thumbnail did not save.'
$uasset = Join-Path $game 'Content/VisualProof/SM_Deck.uasset'
$before = (Get-FileHash -LiteralPath $uasset).Hash
$saved = Run-Asset 'read' 'export-asset-thumbnail' @{asset=$asset;output='saved.png'}
Close-TestEditor $firstPid
$secondPid = Start-TestEditor
Check ($firstPid -ne $secondPid) 'Expected another editor process.'
$again = Run-Asset 'reopen' 'export-asset-thumbnail' @{asset=$asset;output='reopened.png'}
Check ($saved.imageSha256 -eq $again.imageSha256) 'Reopened image changed.'
Check ((Get-FileHash -LiteralPath $uasset).Hash -eq $before) 'Read-only export modified the mesh package.'
$source = [Drawing.Bitmap]::new((Join-Path $out 'custom.png'))
$savedImage = [Drawing.Bitmap]::new((Join-Path $out 'reopened.png'))
try {
    Check ($savedImage.Width -eq 64 -and $savedImage.Height -eq 64) 'Unexpected custom thumbnail dimensions.'
    $sum = 0L
    for ($y=0;$y -lt 64;$y++) { for ($x=0;$x -lt 64;$x++) {
        $p=$source.GetPixel($x,$y); $q=$savedImage.GetPixel($x,$y)
        $sum += [Math]::Abs([int]$p.R-[int]$q.R) + [Math]::Abs([int]$p.G-[int]$q.G) + [Math]::Abs([int]$p.B-[int]$q.B)
    }}
    $meanError = $sum / (64*64*3)
    Check ($meanError -lt 12) 'Reopened custom thumbnail differs materially from its input.'
} finally { $source.Dispose(); $savedImage.Dispose() }
$null = Run-Asset 'missing' 'export-asset-thumbnail' @{asset='/Game/VisualProof/Missing'} 'ASSET_NOT_FOUND'
$node = Get-Command node.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1
$nodeOutput = Join-Path $out 'node-live.json'
$nodeErrors = Join-Path $out 'node-live-stderr.log'
$nodeArgs = @('"' + (Join-Path $PSScriptRoot 'editor_stdio_client.mjs') + '"','"' + $project + '"','--live')
$nodeProcess = Start-Process -FilePath $node.Source -ArgumentList $nodeArgs -WindowStyle Hidden -Wait -PassThru `
    -RedirectStandardOutput $nodeOutput -RedirectStandardError $nodeErrors
Check ($nodeProcess.ExitCode -eq 0) 'Independent Node MCP client failed; inspect node-live-stderr.log.'
$nodeResult = Get-Content -LiteralPath $nodeOutput -Encoding UTF8 -Raw | ConvertFrom-Json
$steps.nodeClient = $nodeResult
$viewport = Invoke-Editor 'project.capture_editor_viewport' @{reportDir=(Join-Path $out 'viewport')}
$steps.viewport = $viewport.receipt
$gameplay = Invoke-Editor 'project.capture_gameplay' @{reportDir=(Join-Path $out 'gameplay');duration=2;frameRate=5}
$steps.gameplay = $gameplay.receipt
Close-TestEditor $secondPid
$summary = [ordered]@{status='passed';packageSha256=(Get-FileHash $zip).Hash.ToLowerInvariant();steps=$steps;
    triangles=$imported.editorResult.triangles;previewSha256=$preview.imageSha256;previewColors=$colors.Count;
    reopenedSha256=$again.imageSha256;meanRGBError=$meanError;readOnlyAssetSha256=$before.ToLowerInvariant()}
[IO.File]::WriteAllText((Join-Path $out 'summary.json'),($summary | ConvertTo-Json -Depth 5))
Write-Output "ASSET_VISUAL_ACTIONS_OK $out"
