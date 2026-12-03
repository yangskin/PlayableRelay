# Exercise the field exporter without provisioning a machine. A real UE report can be supplied.
[CmdletBinding()]
param(
    [string]$AutomationReport,
    [string]$Screenshot,
    [string]$Exporter
)
$ErrorActionPreference = 'Stop'
if (!$Screenshot) { $Screenshot = Join-Path $PSScriptRoot '../docs/validation/drawbridge/dev13-registered-pie.png' }
if (!$Exporter) { $Exporter = Join-Path $PSScriptRoot '../skills/playablerelay-remote-deploy/scripts/Export-RelayDeploymentEvidence.ps1' }
$work = Join-Path ([IO.Path]::GetTempPath()) ('RelayExport-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($work)
if (!$AutomationReport) {
    $fixture = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../docs/validation/dev13-registered-pie.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $events = @($fixture.gameplayMessages | ForEach-Object { @{event=@{type='Info';message=$_}} })
    $report = @{ succeeded=$fixture.passed; failed=$fixture.failed; notRun=0; inProcess=0;
        tests=@(@{fullTestPath=$fixture.test;state=$fixture.state;errors=0;warnings=0;entries=$events}) }
    $AutomationReport = Join-Path $work 'automation-fixture.json'
    [IO.File]::WriteAllText($AutomationReport, ($report | ConvertTo-Json -Depth 8))
}
$automation = Get-Content -LiteralPath $AutomationReport -Raw -Encoding UTF8 | ConvertFrom-Json
$imagePath = (Get-Item -LiteralPath $Screenshot).FullName
$positive = (Get-Item -LiteralPath $AutomationReport).FullName
$testName = 'PlayableRelay.Drawbridge.Play'
$bridgeTest = @($automation.tests | Where-Object fullTestPath -ceq $testName)
if ($bridgeTest.Count -ne 1) { throw 'Supply a report containing one drawbridge automation test.' }
$bridgeTest[0].entries = @($bridgeTest[0].entries | Where-Object { $_.event.message -cne 'Same player input crossed visible collidable bridge' })
$negative = Join-Path $work 'missing-visible-crossing.json'
[IO.File]::WriteAllText($negative, ($automation | ConvertTo-Json -Depth 32))
$checks = @{}
foreach ($name in 'environment','project','sdd','skills','memory','gitService','build','editorMcp','playtest') {
    $checks[$name] = 'passed'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$ps51 = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
foreach ($matched in $true,$false) {
    $source = if ($matched) { $positive } else { $negative }
    $out = Join-Path $work ('export-' + $matched)
    $metadata = @{ schema=1; projectDirectory=$work; release='0.2.0.dev13'; engine='5.9.0'; status='ready'; stage='complete'; example='drawbridge'; checks=$checks;
        playtest=@{test=$testName; report=$source; screenshot=$imagePath} }
    foreach ($action in 'provision-project','verify-project') {
        $metadata.action = $action
        [IO.File]::WriteAllText((Join-Path $work ($action + '.json')), ($metadata | ConvertTo-Json -Depth 8))
    }
    $log = & $ps51 -NoProfile -File $Exporter -ProvisionReport (Join-Path $work 'provision-project.json') -VerifyReport (Join-Path $work 'verify-project.json') -EvidenceDirectory $out
    $code = $LASTEXITCODE
    $archives = @(Get-ChildItem -LiteralPath $out -Filter '*.zip' -File)
    if ($archives.Count -ne 1) { throw "Missing evidence archive: $log" }
    $zip = [IO.Compression.ZipFile]::OpenRead($archives[0].FullName)
    try {
        $reader = New-Object IO.StreamReader($zip.GetEntry('summary.json').Open())
        try { $summary = $reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
    } finally { $zip.Dispose() }
    if ($matched) {
        if ($code -ne 0 -or $summary.status -ne 'passed' -or $summary.automation.tests[0].name -cne $testName -or $summary.automation.assertions.Count -ne 3) {
            throw "Failed to export successful drawbridge automation: $log"
        }
    } elseif ($code -ne 1 -or $summary.status -ne 'failed' -or 'automation_invalid_or_failed' -notin $summary.issues) {
        throw 'The exporter accepted a drawbridge report missing the visible crossing assertion.'
    }
}
Write-Output 'DRAWBRIDGE_EVIDENCE_EXPORT_OK positive=1 missing_assertion=1'
exit 0
