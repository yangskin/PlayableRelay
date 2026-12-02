[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$EngineRoot,[string]$OutputDirectory)
$tool = Join-Path (Split-Path -Parent $PSScriptRoot) 'examples/drawbridge/Tools/Art/Invoke-BridgeVisualCheck.ps1'
& $tool -EngineRoot $EngineRoot -OutputDirectory $OutputDirectory
