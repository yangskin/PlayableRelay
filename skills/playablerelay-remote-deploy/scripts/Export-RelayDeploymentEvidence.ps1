# Windows PowerShell 5.1. Export an allowlisted, portable acceptance summary.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$ProvisionReport,
    [Parameter(Mandatory=$true)][string]$VerifyReport,
    [Parameter(Mandatory=$true)][string]$EvidenceDirectory,
    [string]$CandidateArchive,
    [string]$ExpectedSha256,
    [string]$IncidentReport
)
$ErrorActionPreference = 'Stop'
$env:PSModulePath = (Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/Modules') + ';' + $env:PSModulePath
$issues = New-Object 'System.Collections.Generic.List[string]'
$checksAllowed = @('environment','project','sdd','skills','memory','gitService','build','editorMcp','playtest')
$stagesAllowed = @('inputs','package','environment','project','sdd','skills','configure-mcp','memory','git-service','build','editor-mcp','playtest','complete')
$statesAllowed = @('ready','failed','running','restart-required','engine-required','sdd-sync-required','planned')
$checksValues = @('passed','client-readback','connector-readback-required','failed','not-run')
$examples = @{
    'none' = @{ test='PlayableRelay.Seed.Play'; assertions=@() }
    'snake-3d' = @{ test='PlayableRelay.Snake3D.Play'; assertions=@(
        'Reverse input rejected before start','First food scored and snake grew','Five food items scored and grew the snake',
        'Body collision ended the game','Q input moved the snake on Z','Moving reverse input was rejected',
        'Wall collision ended the game','R restored the initial snake and food','E input moved the snake down') }
    'drawbridge' = @{ test='PlayableRelay.Drawbridge.Play'; assertions=@(
        'Same real movement crossed with invisible but colliding deck: visual defect reproduced',
        'Same player input crossed visible collidable bridge',
        'A and B phases, retry, actual movement and visual comparison passed') }
}

function Read-InputReport([string]$path, [string]$label) {
    try {
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw 'missing' }
        $data = Get-Content -LiteralPath $path -Encoding UTF8 -Raw | ConvertFrom-Json -ErrorAction Stop
        if (!$data -or $data -is [array] -or $data -is [string]) { throw 'not an object' }
        return $data
    } catch { $issues.Add("${label}_unreadable") | Out-Null; return $null }
}
function Known([object]$value, [string[]]$allowed) {
    $s = [string]$value
    if ($s -cin $allowed) { return $s }
    return 'unknown'
}
function DiagnosticCategory($data) {
    $reason = [string]$data.error + ' ' + [string]$data.detail
    if ($reason -match '(?i)access.denied|unauthorized|permission') { return 'access-denied' }
    if ($reason -match '(?i)pathnotfound|path.not.found|could not find.*path') { return 'path-not-found' }
    if ($reason -match '(?i)timeout|timed.out') { return 'timeout' }
    if ($reason -match '(?i)sha256|hash.mismatch') { return 'integrity-check' }
    return 'other-or-unspecified'
}
function Summary($data, [string]$expectedAction) {
    $summary = [ordered]@{ action = $expectedAction; status = 'unknown'; stage = 'unknown'; checks = [ordered]@{} }
    if (!$data) { return $summary }
    if ([string]$data.action -cne $expectedAction -or [string]$data.schema -ne '1') { $issues.Add("${expectedAction}_schema") | Out-Null }
    $summary.status = Known $data.status $statesAllowed
    $summary.stage = Known $data.stage $stagesAllowed
    if ($data.error -or $data.detail) { $summary.diagnosticCategory = DiagnosticCategory $data }
    if ($summary.status -ne 'ready' -or $summary.stage -ne 'complete') { $issues.Add("${expectedAction}_not_ready") | Out-Null }
    foreach ($name in $checksAllowed) {
        $value = $data.checks.$name
        if ($null -ne $value) {
            $safe = Known $value $checksValues
            $summary.checks[$name] = $safe
            if ($safe -notin @('passed','client-readback')) { $issues.Add("${expectedAction}_${name}_not_passed") | Out-Null }
        } elseif ($summary.status -eq 'ready') { $issues.Add("${expectedAction}_${name}_missing") | Out-Null }
    }
    if ($data.release -match '^\d+\.\d+\.\d+(?:[.-][A-Za-z0-9.-]+)?$') { $summary.release = [string]$data.release }
    if ($data.engine -match '^\d+\.\d+(?:\.\d+)?$') { $summary.engine = [string]$data.engine }
    if ($data.example -cin $examples.Keys) { $summary.example = [string]$data.example } else { $issues.Add("${expectedAction}_unknown_example") | Out-Null }
    return $summary
}
function Resolve-ReferencedFile([string]$value, [string]$reportFile) {
    if (!$value) { throw 'missing referenced file' }
    if ([IO.Path]::IsPathRooted($value)) { return (Get-Item -LiteralPath $value -ErrorAction Stop).FullName }
    return (Get-Item -LiteralPath (Join-Path (Split-Path -Parent ([IO.Path]::GetFullPath($reportFile))) $value) -ErrorAction Stop).FullName
}

try {
    $destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
    [IO.Directory]::CreateDirectory($destination) | Out-Null
    $item = Get-Item -LiteralPath $destination -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Evidence directory is a link.' }
    $attempt = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [guid]::NewGuid().ToString('N')
    $stage = Join-Path $destination ('.evidence-' + $attempt)
    [IO.Directory]::CreateDirectory($stage) | Out-Null
    $zipPath = Join-Path $destination ('relay-deployment-evidence-' + $attempt + '.zip')
    $summaryPath = Join-Path $stage 'summary.json'
    $provisionPath = Join-Path $stage 'provision.json'
    $verifyPath = Join-Path $stage 'verify.json'
    $automationOutput = Join-Path $stage 'automation.json'
    $pngPath = Join-Path $stage 'PIE.png'
    $provision = Read-InputReport $ProvisionReport 'provision_report'
    $verify = Read-InputReport $VerifyReport 'verify_report'
    $summary = [ordered]@{ schema = 1; createdUtc = [DateTime]::UtcNow.ToString('o'); status = 'failed';
        provision = (Summary $provision 'provision-project'); verify = (Summary $verify 'verify-project');
        automation = [ordered]@{ status='unavailable'; tests=@(); assertions=@() }; screenshot = [ordered]@{status='unavailable'};
        candidate = [ordered]@{status='not-supplied'}; incident = [ordered]@{status='not-supplied'} }
    if ($provision) { $summary.provision.sourceSha256 = (Get-FileHash -LiteralPath $ProvisionReport -Algorithm SHA256).Hash.ToLowerInvariant() }
    if ($verify) { $summary.verify.sourceSha256 = (Get-FileHash -LiteralPath $VerifyReport -Algorithm SHA256).Hash.ToLowerInvariant() }
    if ($provision -and $verify) {
        if ($summary.provision.example -ne $summary.verify.example) { $issues.Add('example_mismatch') | Out-Null }
        if (!$summary.provision.release -or !$summary.verify.release -or $summary.provision.release -ne $summary.verify.release) { $issues.Add('release_mismatch_or_missing') | Out-Null }
        if (!$provision.projectDirectory -or !$verify.projectDirectory -or
            ![string]::Equals([string]$provision.projectDirectory,[string]$verify.projectDirectory,[StringComparison]::OrdinalIgnoreCase)) { $issues.Add('project_mismatch_or_missing') | Out-Null }
        if (!$summary.provision.engine -or !$summary.verify.engine -or $summary.provision.engine -ne $summary.verify.engine) { $issues.Add('engine_mismatch_or_missing') | Out-Null }
    }
    if ($CandidateArchive -or $ExpectedSha256) {
        $summary.candidate.status = 'invalid'
        if (!$CandidateArchive -or $ExpectedSha256 -notmatch '^[0-9a-fA-F]{64}$' -or !(Test-Path -LiteralPath $CandidateArchive -PathType Leaf)) {
            $issues.Add('candidate_missing_or_invalid_sha256') | Out-Null
        } else {
            $digest = (Get-FileHash -LiteralPath $CandidateArchive -Algorithm SHA256).Hash.ToLowerInvariant()
            $summary.candidate.sha256 = $digest
            if ($digest -ne $ExpectedSha256.ToLowerInvariant()) { $issues.Add('candidate_sha256_mismatch') | Out-Null }
            else { $summary.candidate.status = 'verified' }
        }
    }
    if ($IncidentReport) {
        $incidentData = Read-InputReport $IncidentReport 'incident_report'
        if ($incidentData) {
            $category = Known $incidentData.category @('netfxsdk-missing','vs-installer-exit-87','powershell-get-filehash-module','engine-required','archive-hash-mismatch','editor-port-in-use','playtest-registration-reader-missing','unknown','no-incident')
            $summary.incident = [ordered]@{ status = (Known $incidentData.status $statesAllowed); stage = (Known $incidentData.stage $stagesAllowed); diagnosticCategory = $category; details = 'retained on source machine' }
        }
    }
    if ($verify -and $verify.playtest) {
        try {
            $automationPath = Resolve-ReferencedFile $verify.playtest.report $VerifyReport
            $automation = Read-InputReport $automationPath 'automation_report'
            if (!$automation) { throw 'invalid automation' }
            $example = $examples[[string]$summary.verify.example]
            $expectedTest = $example.test
            $matching = @($automation.tests | Where-Object { $_.fullTestPath -ceq $expectedTest })
            if (!$expectedTest -or $matching.Count -ne 1 -or $matching[0].state -cne 'Success' -or
                [int]$automation.failed -ne 0 -or [int]$automation.notRun -ne 0 -or [int]$automation.inProcess -ne 0 -or
                [int]$automation.succeeded -lt 1 -or [int]$matching[0].errors -ne 0 -or
                [string]$verify.playtest.test -cne $expectedTest) { throw 'automation did not pass' }
            $observed = @($matching[0].entries | Where-Object { $_.event.type -ceq 'Info' } | ForEach-Object { [string]$_.event.message })
            $safeAssertions = @($example.assertions | Where-Object { $_ -cin $observed })
            if ($safeAssertions.Count -ne $example.assertions.Count) { throw 'gameplay assertion evidence incomplete' }
            $summary.automation = [ordered]@{ status='passed'; tests=@([ordered]@{name=$expectedTest;state='Success';errors=[int]$matching[0].errors;warnings=[int]$matching[0].warnings}); assertions=$safeAssertions }
            $summary.automation.sourceSha256 = (Get-FileHash -LiteralPath $automationPath -Algorithm SHA256).Hash.ToLowerInvariant()
        } catch { $issues.Add('automation_invalid_or_failed') | Out-Null }
        try {
            $inputPng = Resolve-ReferencedFile $verify.playtest.screenshot $VerifyReport
            if ((Get-Item -LiteralPath $inputPng).Length -gt 100MB) { throw 'PNG exceeds size limit' }
            $bytes = [IO.File]::ReadAllBytes($inputPng)
            if ($bytes.Length -lt 33 -or [BitConverter]::ToString($bytes,0,8) -ne '89-50-4E-47-0D-0A-1A-0A' -or
                [Text.Encoding]::ASCII.GetString($bytes,12,4) -ne 'IHDR') { throw 'bad PNG signature' }
            Add-Type -AssemblyName System.Drawing
            $stream = New-Object IO.MemoryStream(,$bytes)
            try {
                $image = [Drawing.Image]::FromStream($stream, $true, $true)
                try {
                    if ($image.RawFormat.Guid -ne [Drawing.Imaging.ImageFormat]::Png.Guid -or $image.Width -lt 1 -or $image.Height -lt 1 -or $image.Width -gt 16384 -or $image.Height -gt 16384) { throw 'bad PNG dimensions' }
                    $width=$image.Width; $height=$image.Height
                    $bitmap = New-Object Drawing.Bitmap($image)
                    try { $bitmap.Save($pngPath, [Drawing.Imaging.ImageFormat]::Png) } finally { $bitmap.Dispose() }
                    $summary.screenshot = [ordered]@{status='passed';file='PIE.png';width=$width;height=$height;sourceSha256=(Get-FileHash -LiteralPath $inputPng -Algorithm SHA256).Hash.ToLowerInvariant()}
                } finally { $image.Dispose() }
            } finally { $stream.Dispose() }
        } catch { $issues.Add('screenshot_invalid_or_missing') | Out-Null }
    } else { $issues.Add('playtest_evidence_missing') | Out-Null }
    $summary.issues = @($issues.ToArray() | Select-Object -Unique)
    if (!$summary.issues.Count) { $summary.status = 'passed' }
    $summary.format = 'allowlisted summaries; source report contents and paths retained on source machine'
    [IO.File]::WriteAllText($provisionPath, ($summary.provision | ConvertTo-Json -Depth 12), (New-Object Text.UTF8Encoding($false)))
    [IO.File]::WriteAllText($verifyPath, ($summary.verify | ConvertTo-Json -Depth 12), (New-Object Text.UTF8Encoding($false)))
    [IO.File]::WriteAllText($automationOutput, ($summary.automation | ConvertTo-Json -Depth 12), (New-Object Text.UTF8Encoding($false)))
    [IO.File]::WriteAllText($summaryPath, ($summary | ConvertTo-Json -Depth 12), (New-Object Text.UTF8Encoding($false)))
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::CreateFromDirectory($stage, $zipPath, [IO.Compression.CompressionLevel]::Optimal, $false)
    $digest=(Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $length=(Get-Item -LiteralPath $zipPath).Length
    Write-Output "EVIDENCE_ARCHIVE path=$zipPath bytes=$length sha256=$digest status=$($summary.status)"
    Write-Output "AUTOMATION status=$($summary.automation.status) tests=$(@($summary.automation.tests).Count) assertions=$(@($summary.automation.assertions).Count)"
    if ($summary.issues.Count) { Write-Output ('EVIDENCE_ISSUES ' + ($summary.issues -join ',')) }
    Remove-Item -LiteralPath $summaryPath -Force
    Remove-Item -LiteralPath $provisionPath,$verifyPath,$automationOutput -Force
    if (Test-Path -LiteralPath $pngPath) { Remove-Item -LiteralPath $pngPath -Force }
    [IO.Directory]::Delete($stage)
    if ($summary.status -ne 'passed') { exit 1 }
    exit 0
} catch { [Console]::Error.WriteLine('EVIDENCE_EXPORT_ERROR: unable to create evidence archive.'); exit 1 }
