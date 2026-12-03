[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Project,
    [Parameter(Mandatory)][string]$EngineRoot,
    [string]$EvidenceDirectory,
    [ValidateSet("V1","V2")][string]$Variant
)
$ErrorActionPreference='Stop'
$descriptor=(Get-Item -LiteralPath $Project).FullName
$engine=(Get-Item -LiteralPath $EngineRoot).FullName
$editor=Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$build=Join-Path $engine 'Engine/Build/BatchFiles/Build.bat'
if (!(Test-Path -LiteralPath $editor -PathType Leaf) -or !(Test-Path -LiteralPath $build -PathType Leaf)) { throw 'Missing UE editor or build entry.' }
if (!$EvidenceDirectory) { $EvidenceDirectory=Join-Path ([IO.Path]::GetTempPath()) ('RelayDrawbridge-evidence-'+[guid]::NewGuid().ToString('N')) }
$evidence=[IO.Directory]::CreateDirectory($EvidenceDirectory).FullName
if (@(Get-ChildItem -LiteralPath $evidence -Force).Count) { throw 'Evidence directory must be empty.' }
$buildLog=Join-Path $evidence 'build.log'
$ErrorActionPreference='Continue'
$lines=@(& $build RelaySeedEditor Win64 Development "-Project=$descriptor" -WaitMutex -NoHotReload 2>&1 | ForEach-Object { "$_" })
$buildCode=$LASTEXITCODE
$ErrorActionPreference='Stop'
[IO.File]::WriteAllLines($buildLog,[string[]]$lines)
if ($buildCode) { throw "Editor build failed; inspect $buildLog." }
$log=Join-Path $evidence 'automation.log'
$png=Join-Path $evidence 'PIE.png'
$argsUE=@('"' + $descriptor + '"','-RenderOffscreen','-unattended','-nosplash','-nosound','-NoLiveCoding',
    '-ExecCmds="Automation RunTests PlayableRelay.Drawbridge.Play"','-TestExit="Automation Test Queue Empty"',
    ('-ReportExportPath="' + $evidence + '"'),('-abslog="' + $log + '"'),('-RelayScreenshot="' + $png + '"'))
if ($Variant) { $argsUE+=("-RelayBridgeVariant=" + $Variant) }
$process=Start-Process -FilePath $editor -ArgumentList $argsUE -WindowStyle Hidden -PassThru
if (!$process.WaitForExit(900000)) { $process.Kill(); throw "PIE timed out; inspect $log." }
$report=Join-Path $evidence 'index.json'
$broken=Join-Path $evidence 'PIE.broken.png'
if ($process.ExitCode -ne 0 -or !(Test-Path -LiteralPath $report)) { throw "Editor exited $($process.ExitCode); inspect $log." }
$summary=Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
$test=@($summary.tests | Where-Object fullTestPath -eq 'PlayableRelay.Drawbridge.Play')
if ($test.Count -ne 1 -or $test[0].state -ne 'Success' -or $summary.failed -ne 0 -or
    !(Test-Path -LiteralPath $png -PathType Leaf) -or !(Test-Path -LiteralPath $broken -PathType Leaf)) {
    throw "Drawbridge PIE failed or screenshots are missing; inspect $report and $log."
}
Write-Output "DRAWBRIDGE_PLAY_VERIFIED report=$report screenshot=$png broken=$broken"
