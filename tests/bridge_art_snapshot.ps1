[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$EngineRoot,
      [Parameter(Mandatory=$true)][string]$SourceProjectDirectory,
      [string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if (!(Test-Path -LiteralPath $editor -PathType Leaf)) { throw 'Missing Unreal editor.' }
if (!$OutputDirectory) { $OutputDirectory = Join-Path ([IO.Path]::GetTempPath()) ('RelayBridgeSnapshot-' + [guid]::NewGuid().ToString('N')) }
$dir = [IO.Path]::GetFullPath($OutputDirectory)
if ((Test-Path -LiteralPath $dir) -and @(Get-ChildItem -LiteralPath $dir -Force).Count) { throw 'Choose a new or empty second fixture.' }
New-Item -ItemType Directory -Force -Path (Join-Path $dir 'Content/Bridge/Art') | Out-Null
$source = Join-Path $SourceProjectDirectory 'Content/Bridge/Art'
if (!(Test-Path -LiteralPath $source -PathType Container)) { throw 'Missing source fixture assets.' }
Copy-Item -Path (Join-Path $source '*') -Destination (Join-Path $dir 'Content/Bridge/Art') -Recurse
$project = Join-Path $dir 'SnapshotFixture.uproject'
[IO.File]::WriteAllText($project,'{"FileVersion":3,"EngineAssociation":"5.9","Plugins":[{"Name":"PythonScriptPlugin","Enabled":true},{"Name":"EditorScriptingUtilities","Enabled":true}]}')
$output = Join-Path $dir 'snapshot.json'
$config = [ordered]@{output=$output;map='/Game/Bridge/Art/ArtFixture';assets=@('/Game/Bridge/Art/SM_Deck','/Game/Bridge/Art/SM_Deck_V1','/Game/Bridge/Art/SM_Deck_V2','/Game/Bridge/Art/SK_Deck','/Game/Bridge/Art/AN_Deck');actors=@('ArtFixture_Deck');include_lights=$true;animation_samples=@(@{asset='/Game/Bridge/Art/AN_Deck';bone='Hinge';time=1.2})}
$configFile = Join-Path $dir 'snapshot-config.json'
[IO.File]::WriteAllText($configFile,($config | ConvertTo-Json -Depth 8),(New-Object Text.UTF8Encoding($false)))
$script = Join-Path $repo 'skills/unreal-asset-reimport/scripts/snapshot_assets.py'
$env:UNREAL_ASSET_SNAPSHOT_CONFIG = $configFile
try {
    & $editor $project '-run=pythonscript' "-script=$script" '-unattended' '-nop4' '-nosplash' '-nullrhi' "-abslog=$dir/snapshot.log"
    $code = $LASTEXITCODE
} finally { Remove-Item Env:UNREAL_ASSET_SNAPSHOT_CONFIG -ErrorAction SilentlyContinue }
if (!(Test-Path -LiteralPath $output)) { throw "Missing second-project snapshot: $dir" }
$result = Get-Content -Raw -Encoding UTF8 $output | ConvertFrom-Json
if ($code -or $result.status -ne 'passed') { throw "Snapshot failed: $output" }
if (@($result.assets).Count -ne 5 -or @($result.actors).Count -ne 1 -or @($result.lights).Count -lt 1) { throw 'Snapshot omitted requested assets, actor or light.' }
$actor = @($result.actors)[0]
if ([math]::Abs([double]$actor.location[0]-123) -gt 0.01 -or [math]::Abs([double]$actor.location[1]-456) -gt 0.01 -or [math]::Abs([double]$actor.location[2]-78) -gt 0.01) { throw 'Snapshot actor location differs.' }
$mesh = @($result.assets | Where-Object class -eq 'StaticMesh')[0]
$sk = @($result.assets | Where-Object class -eq 'SkeletalMesh')[0]
$anim = @($result.assets | Where-Object class -eq 'AnimSequence')[0]
$alternate = @($result.assets | Where-Object requested -eq '/Game/Bridge/Art/SM_Deck_V2')[0]
if ([math]::Abs([double]$mesh.bounds.max[0]-600) -gt 0.1 -or $mesh.materials[0] -ne '/Game/Bridge/Art/M_DeckWood.M_DeckWood' -or $mesh.collision_mode -notmatch 'CTF_USE_COMPLEX_AS_SIMPLE') { throw 'Snapshot mesh geometry or creator tuning differs.' }
if ($sk.skeleton -ne '/Game/Bridge/Art/SK_Deck_Skeleton.SK_Deck_Skeleton' -or $sk.materials[0] -ne '/Game/Bridge/Art/M_DeckWood.M_DeckWood' -or $sk.materials[1] -ne '/Game/Bridge/Art/M_DeckIron.M_DeckIron' -or $anim.skeleton -ne $sk.skeleton -or @($anim.samples).Count -ne 1 -or [math]::Abs([double]$anim.samples[0].rotation[1]+0.382) -gt 0.03) { throw 'Snapshot animation, skeletal materials or skeleton differs.' }
if ($alternate.materials[0] -ne '/Game/Bridge/Art/M_DeckStone.M_DeckStone' -or $alternate.materials[1] -ne '/Game/Bridge/Art/M_DeckBrass.M_DeckBrass') { throw 'Alternate materials did not survive reload.' }
$light = @($result.lights)[0]
if (@($actor.components)[0].mesh -ne '/Game/Bridge/Art/SM_Deck.SM_Deck' -or [double]$light.intensity -le 0) { throw 'Snapshot instance or lighting differs.' }
Write-Output "BRIDGE_ART_SNAPSHOT_OK project=$project report=$output"
