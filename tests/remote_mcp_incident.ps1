# Classify only a dependency publication failure from this attempt.
$ErrorActionPreference = 'Stop'
$entry = Join-Path (Split-Path $PSScriptRoot -Parent) 'skills/playablerelay-remote-deploy/scripts/Get-RelayDeploymentIncident.ps1'
$root = Join-Path ([IO.Path]::GetTempPath()) ('RelayFieldIncident-' + [guid]::NewGuid().ToString('N'))
$profileRoot = Join-Path $root 'profile'
$logs = [IO.Directory]::CreateDirectory((Join-Path $profileRoot 'PlayableRelay/logs')).FullName
$log = Join-Path $logs ('project-' + [guid]::NewGuid().ToString('N') + '.log')
$reportPath = Join-Path $root 'deployment.json'
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$savedProfile = $env:LOCALAPPDATA

function Test-Classification([string]$Stage, [string]$LogText, [string]$Expected) {
    [IO.File]::WriteAllText($log, $LogText)
    $report = @{schema=1; action='provision-project'; stage=$Stage; status='failed';
        error='Unable to publish MCP dependencies.'; log=$log; nextAction='provision-project'}
    [IO.File]::WriteAllText($reportPath, ($report | ConvertTo-Json))
    $output = & $ps -NoProfile -ExecutionPolicy Bypass -File $entry -DeploymentReport $reportPath -EvidenceDirectory $root
    if ($LASTEXITCODE -ne 0) { throw 'Classifier failed.' }
    $resultPath = ($output | Select-Object -Last 1) -replace '^INCIDENT_REPORT path=', ''
    $result = Get-Content -LiteralPath $resultPath -Raw | ConvertFrom-Json
    if ($result.category -cne $Expected) { throw "Expected $Expected, received $($result.category)." }
    if ($Expected -ne 'unknown' -and (!$result.recovery -or $result.evidence.sessionLogSha256 -ine (Get-FileHash -LiteralPath $log).Hash)) {
        throw 'Missing recovery or session log digest.'
    }
}

try {
    $env:LOCALAPPDATA = $profileRoot
    $denied = "PermissionError: [WinError 5] Access is denied: 'C:\QA\tmp' -> 'C:\QA\python-packages'"
    Test-Classification 'configure-mcp' $denied 'mcp-dependency-publish-access-denied'
    Test-Classification 'configure-mcp' ($denied.Replace('python-packages','other')) 'unknown'
    Test-Classification 'configure-mcp' 'Unable to publish MCP dependencies.' 'unknown'
    Test-Classification 'editor-mcp' $denied 'unknown'
    Write-Output 'REMOTE_MCP_INCIDENT_OK'
} finally {
    $env:LOCALAPPDATA = $savedProfile
    $resolved = (Resolve-Path -LiteralPath $root).Path
    if ([IO.Path]::GetDirectoryName($resolved) -ieq [IO.Path]::GetTempPath().TrimEnd('\') -and
        [IO.Path]::GetFileName($resolved) -match '^RelayFieldIncident-[0-9a-f]{32}$') {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
