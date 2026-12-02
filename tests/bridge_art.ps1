[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$EngineRoot,
      [string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if (!(Test-Path -LiteralPath $editor -PathType Leaf)) { throw "Missing UE editor: $editor" }
if (!$OutputDirectory) { $OutputDirectory = Join-Path ([IO.Path]::GetTempPath()) ('RelayBridgeArt-' + [guid]::NewGuid().ToString('N')) }
$projectDir = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $projectDir) { if (@(Get-ChildItem -LiteralPath $projectDir -Force).Count) { throw 'Choose a new or empty independent fixture directory.' } }
New-Item -ItemType Directory -Force -Path (Join-Path $projectDir 'Art/Exports') | Out-Null
$descriptor = Join-Path $projectDir 'BridgeArtFixture.uproject'
$project = '{"FileVersion":3,"EngineAssociation":"5.9","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}'
[IO.File]::WriteAllText($descriptor,$project,(New-Object Text.UTF8Encoding($false)))
Copy-Item -Path (Join-Path $repo 'examples/drawbridge/Art/Exports/*.fbx') -Destination (Join-Path $projectDir 'Art/Exports') -ErrorAction Stop
$script = Join-Path $repo 'examples/drawbridge/Tools/Art/ue_import_reimport.py'
$log = Join-Path $projectDir 'Art/unreal.log'
$env:RELAY_BRIDGE_PROJECT = $projectDir
try {
    & $editor $descriptor '-run=pythonscript' "-script=$script" '-unattended' '-nop4' '-nosplash' '-nullrhi' "-abslog=$log"
    $code = $LASTEXITCODE
} finally { Remove-Item Env:RELAY_BRIDGE_PROJECT -ErrorAction SilentlyContinue }
$report = Join-Path $projectDir 'Art/acceptance.json'
if (!(Test-Path -LiteralPath $report)) { throw "Editor produced no report; exit=$code log=$log" }
$result = Get-Content -Raw -Encoding UTF8 -LiteralPath $report | ConvertFrom-Json
if ($code -or $result.status -ne 'passed') { throw "Art acceptance failed; report=$report log=$log exit=$code" }
Write-Output "BRIDGE_ART_UE_OK project=$descriptor report=$report log=$log"
