# Test the project automation host with a simulated UE report, without an editor process.
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts/engine.ps1')
$parent = [IO.Path]::GetTempPath()
$testRoot = Join-Path $parent ('RelayNamedTest-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($testRoot)
$descriptor = Join-Path $testRoot 'Game.uproject'
[IO.File]::WriteAllText($descriptor, '{}')
$engine = @{CmdEditor='simulated-editor'}
function Start-Process($FilePath, $ArgumentList, $WindowStyle, [switch]$PassThru) {
    if ($FilePath -ne $engine.CmdEditor) { throw 'Unexpected binary.' }
    $script:seenArguments = $ArgumentList
    $run = (@($ArgumentList -like '-ReportExportPath=*')[0] -replace '^-ReportExportPath="|"$','')
    if ($script:simulateCrash) {
        $script:crashFolder=$run
        [IO.File]::WriteAllText((Join-Path $run 'automation.log'),'Assertion failed: IsProcessing() == false [File:MassEntityManager.cpp]')
        $process=[pscustomobject]@{ExitCode=3}
        $process | Add-Member ScriptMethod WaitForExit { param($milliseconds) return $true }
        return $process
    }
    $result = @{fullTestPath=$script:reportedName;state='Success';duration=60.5}
    [IO.File]::WriteAllText((Join-Path $run 'index.json'), (@{failed=0;tests=@($result)} | ConvertTo-Json -Depth 5))
    if ($script:withImage) { [IO.File]::WriteAllBytes((Join-Path $run 'PIE.png'),[byte[]](1..10)) }
    $process = [pscustomobject]@{ExitCode=0}
    $process | Add-Member ScriptMethod WaitForExit { param($milliseconds) return $true }
    return $process
}
try {
    $script:reportedName = 'PlayableRelay.Seed.Win'
    $output = @(Invoke-RelayAutomation -Engine $engine -Project $descriptor -TestName $reportedName)
    $receipt = $output[-1] | ConvertFrom-Json
    if ($receipt.test -ne $reportedName -or $receipt.durationSeconds -ne 60.5 -or $null -ne $receipt.screenshot -or
        '-ExecCmds="Automation RunTests ^PlayableRelay.Seed.Win$"' -notin $seenArguments) { throw 'Named test receipt or selector mismatch.' }
    foreach ($invalid in 'PlayableRelay.Seed.Win+Other', "Bad.Name`n", '*', 'OnlyOneSegment') {
        try { Invoke-RelayAutomation -Engine $engine -Project $descriptor -TestName $invalid; throw 'Accepted an invalid selector.' }
        catch { if ($_.Exception.Message -notlike 'TestName must*') { throw } }
    }
    $script:reportedName = 'Different.Test'
    $script:simulateCrash=$true
    try { Invoke-RelayAutomation -Engine $engine -Project $descriptor -TestName 'Fixture.Crash'; throw 'Expected an interrupted automation report.' }
    catch { if ($_.Exception.Message -notlike 'UE Automation exited 3*') { throw } }
    $failure=Get-Content -LiteralPath (Join-Path $crashFolder 'failure.json') -Raw | ConvertFrom-Json
    if ($failure.error -ne 'mass_entity_processing_assertion' -or $failure.test -ne 'Fixture.Crash' -or $failure.exitCode -ne 3) { throw 'Missing original engine failure evidence.' }
    $script:simulateCrash=$false
    try { Invoke-RelayAutomation -Engine $engine -Project $descriptor -TestName 'PlayableRelay.Seed.Win'; throw 'Accepted wrong test.' }
    catch { if ($_.Exception.Message -notlike 'Expected exactly one successful*') { throw } }
    $script:reportedName = 'PlayableRelay.Seed.Play'
    try { Invoke-RelayAutomation -Engine $engine -Project $descriptor; throw 'Accepted a missing preset screenshot.' }
    catch { if ($_.Exception.Message -notlike 'Expected a rendered screenshot*') { throw } }
    $script:withImage = $true
    $legacy = @(Invoke-RelayAutomation -Engine $engine -Project $descriptor)
    if ($legacy[-1] -notlike 'PLAY_VERIFIED*') { throw 'Preset test regressed.' }
    'NAMED_AUTOMATION_HOST_OK'
} finally {
    $actual = (Resolve-Path -LiteralPath $testRoot).Path
    if ([IO.Path]::GetFullPath($testRoot) -ceq $actual -and [IO.Path]::GetDirectoryName($actual) -eq $parent.TrimEnd('\')) {
        Remove-Item -LiteralPath $actual -Recurse -Force
    }
}
