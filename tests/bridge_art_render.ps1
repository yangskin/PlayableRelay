[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$EngineRoot,[string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if (!(Test-Path -LiteralPath $editor -PathType Leaf)) { throw 'Missing Unreal editor.' }
if (!$OutputDirectory) { $OutputDirectory = Join-Path ([IO.Path]::GetTempPath()) ('RelayBridgeRender-' + [guid]::NewGuid().ToString('N')) }
$dir = [IO.Path]::GetFullPath($OutputDirectory)
if ((Test-Path -LiteralPath $dir) -and @(Get-ChildItem -LiteralPath $dir -Force).Count) { throw 'Choose a new or empty fixture.' }
New-Item -ItemType Directory -Force -Path (Join-Path $dir 'Content/Bridge/Art'),(Join-Path $dir 'Content/Python'),(Join-Path $dir 'Evidence') | Out-Null
Copy-Item -Path (Join-Path $repo 'examples/drawbridge/Content/Bridge/Art/*.uasset') -Destination (Join-Path $dir 'Content/Bridge/Art')
Copy-Item -LiteralPath (Join-Path $repo 'examples/drawbridge/Tools/Art/test_bridge_visual.py') -Destination (Join-Path $dir 'Content/Python/test_bridge_visual.py')
$project = Join-Path $dir 'BridgeVisualFixture.uproject'
[IO.File]::WriteAllText($project,'{"FileVersion":3,"EngineAssociation":"5.9","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"PythonAutomationTest","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}')
$evidence = Join-Path $dir 'Evidence'
$env:RELAY_BRIDGE_RENDER_OUTPUT = $evidence
try {
    & $editor $project '-RenderOffscreen' '-unattended' '-nop4' '-nosplash' '-nosound' '-NoLiveCoding' '-ExecCmds=Automation RunTests Editor.Python.BridgeVisualFixture.test_bridge_visual' '-TestExit=Automation Test Queue Empty' "-ReportExportPath=$evidence" "-abslog=$evidence/unreal.log"
    $code = $LASTEXITCODE
} finally { Remove-Item Env:RELAY_BRIDGE_RENDER_OUTPUT -ErrorAction SilentlyContinue }
$index = Join-Path $evidence 'index.json'
$comparison = Join-Path $evidence 'ue-visual-comparison.json'
if ($code -or !(Test-Path -LiteralPath $index) -or !(Test-Path -LiteralPath $comparison)) { throw "UE visual comparison failed; evidence=$evidence exit=$code" }
$test = Get-Content -Raw -Encoding UTF8 $index | ConvertFrom-Json
$visual = Get-Content -Raw -Encoding UTF8 $comparison | ConvertFrom-Json
if ($test.failed -ne 0 -or @($test.tests | Where-Object { $_.fullTestPath -eq 'Editor.Python.BridgeVisualFixture.test_bridge_visual' -and $_.state -eq 'Success' }).Count -ne 1 -or $visual.status -ne 'passed') { throw "UE visual automation did not pass: $evidence" }
foreach ($name in 'ue-preview-v1.png','ue-preview-v2.png') {
    $file = Join-Path $evidence $name
    if (!(Test-Path -LiteralPath $file) -or (Get-Item -LiteralPath $file).Length -lt 1000) { throw "Missing UE screenshot: $file" }
}
Add-Type -AssemblyName System.Drawing
$first = New-Object Drawing.Bitmap((Join-Path $evidence 'ue-preview-v1.png'))
$second = New-Object Drawing.Bitmap((Join-Path $evidence 'ue-preview-v2.png'))
try {
    if ($first.Width -ne 1280 -or $first.Height -ne 720 -or $second.Width -ne $first.Width -or $second.Height -ne $first.Height) { throw 'Unexpected rendered image dimensions.' }
    $different = 0; $samples = 0
    for ($y=0; $y -lt $first.Height; $y+=8) { for ($x=0; $x -lt $first.Width; $x+=8) {
        $a=$first.GetPixel($x,$y); $b=$second.GetPixel($x,$y)
        if (([math]::Abs([int]$a.R-[int]$b.R)+[math]::Abs([int]$a.G-[int]$b.G)+[math]::Abs([int]$a.B-[int]$b.B)) -gt 30) { $different++ }
        $samples++
    } }
    if ($different -lt ($samples * 0.02)) { throw 'The rendered images do not show a meaningful material difference.' }
    $validation = [ordered]@{status='passed';width=$first.Width;height=$first.Height;sampleStep=8;sampleCount=$samples;differentSamples=$different;
        v1Sha256=(Get-FileHash -LiteralPath (Join-Path $evidence 'ue-preview-v1.png')).Hash.ToLowerInvariant();
        v2Sha256=(Get-FileHash -LiteralPath (Join-Path $evidence 'ue-preview-v2.png')).Hash.ToLowerInvariant()}
    [IO.File]::WriteAllText((Join-Path $evidence 'ue-image-validation.json'),($validation | ConvertTo-Json),(New-Object Text.UTF8Encoding($false)))
} finally { $first.Dispose(); $second.Dispose() }
Write-Output "BRIDGE_ART_RENDER_OK evidence=$evidence"
