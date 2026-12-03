# Windows PowerShell 5.1: classify only evidence from this deployment attempt.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$DeploymentReport,
    [Parameter(Mandatory=$true)][string]$EvidenceDirectory
)
$ErrorActionPreference = 'Stop'
$env:PSModulePath = (Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/Modules') + ';' + $env:PSModulePath
function Safe-Value($value, [string[]]$allowed) {
    if ([string]$value -cin $allowed) { return [string]$value }
    return 'unknown'
}
function Read-LocalText($path) {
    if (!$path -or !(Test-Path -LiteralPath $path -PathType Leaf)) { return $null }
    $item = Get-Item -LiteralPath $path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint -or $item.Length -gt 50MB) { return $null }
    return [IO.File]::ReadAllText($item.FullName)
}
function Hash-Text([string]$value) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($value))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
function Test-NoLinkInProject([string]$root, [string]$relative) {
    $path = $root
    $rootItem = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
    if (!$rootItem -or ($rootItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) { return $false }
    foreach ($part in $relative.Split('/')) {
        $path = Join-Path $path $part
        $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { return $false }
    }
    return $true
}
try {
    $reportPath = (Get-Item -LiteralPath $DeploymentReport -ErrorAction Stop).FullName
    $reportText = Read-LocalText $reportPath
    if ($null -eq $reportText) { throw 'Unreadable deployment report.' }
    $report = $reportText | ConvertFrom-Json -ErrorAction Stop
    if (!$report -or $report -is [array] -or [string]$report.schema -ne '1' -or $report.action -cnotin @('plan-project','provision-project','verify-project')) { throw 'Invalid deployment report.' }
    $stage = Safe-Value $report.stage @('inputs','package','environment','project','sdd','skills','configure-mcp','memory','git-service','build','editor-mcp','playtest','complete')
    $status = Safe-Value $report.status @('ready','failed','running','restart-required','engine-required','sdd-sync-required','planned')
    $nextAction = Safe-Value $report.nextAction @('plan-project','provision-project','verify-project')
    $result = [ordered]@{ schema=1; action='deployment-incident'; category='unknown'; stage=$stage; status=$status; nextAction=$nextAction;
        evidence=[ordered]@{deploymentReportSha256=(Get-FileHash -LiteralPath $reportPath -Algorithm SHA256).Hash.ToLowerInvariant()}; signatures=@();
        note='Sanitized classification; original reports and logs remain on the source machine.' }
    $text = [string]$report.error + "`n" + [string]$report.detail
    $sessionLog = $null
    if ($status -notin @('ready','planned') -and $report.log) {
      try {
        $sessionPath = [IO.Path]::GetFullPath([string]$report.log)
        $sessionParent = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'PlayableRelay/logs'))
        if ([IO.Path]::GetDirectoryName($sessionPath) -ieq $sessionParent -and
            [IO.Path]::GetFileName($sessionPath) -match '^project-[0-9a-f]{32}\.log$' -and
            (Test-NoLinkInProject $env:LOCALAPPDATA ('PlayableRelay/logs/' + [IO.Path]::GetFileName($sessionPath)))) {
            $sessionLog = Read-LocalText $sessionPath
        }
        if ($null -ne $sessionLog) {
            $result.evidence.sessionLogSha256 = (Get-FileHash -LiteralPath $report.log -Algorithm SHA256).Hash.ToLowerInvariant()
        }
      } catch { $sessionLog = $null }
    }
    $buildLog = $null
    if ($stage -eq 'build' -and $null -ne $sessionLog -and $report.projectDirectory) {
      try {
        $projectRoot = [IO.Path]::GetFullPath([string]$report.projectDirectory).TrimEnd('\','/')
        $lines = @($sessionLog -split '\r?\n' | Where-Object { $_ -match '^BUILDING project=.+? selector=.+? log=.+$' })
        if ($lines.Count) {
            $line = $lines[-1]
            if ($line -match '^BUILDING project=(.+?) selector=.+? log=(.+)$') {
                $descriptor = [IO.Path]::GetFullPath($Matches[1])
                $reportedLog = [IO.Path]::GetFullPath($Matches[2])
                $logs = [IO.Path]::GetFullPath((Join-Path $projectRoot 'Saved/Logs'))
                $fileName = [IO.Path]::GetFileName($reportedLog)
                if ([IO.Path]::GetExtension($descriptor) -ieq '.uproject' -and
                    [IO.Path]::GetDirectoryName($descriptor) -ieq $projectRoot -and
                    [IO.Path]::GetDirectoryName($reportedLog) -ieq $logs -and
                    $fileName -match '^RelayBuild-[0-9a-f]{32}\.log$' -and
                    (Test-NoLinkInProject $projectRoot ('Saved/Logs/' + $fileName))) {
                    $buildLog = Read-LocalText $reportedLog
                    if ($null -ne $buildLog) {
                        $result.evidence.buildLogSha256 = (Get-FileHash -LiteralPath $reportedLog -Algorithm SHA256).Hash.ToLowerInvariant()
                        $result.evidence.buildLogSelection = 'last BUILDING line of this attempt, matching project and build log path'
                    }
                }
            }
        }
      } catch { $buildLog = $null }
    }
    if ($status -in @('ready','planned')) { $result.category='no-incident' }
    elseif ($status -eq 'engine-required') { $result.category='engine-required'; $result.signatures=@('deployment-status-engine-required') }
    elseif ($text -match '(?i)(sha256|hash).{0,80}(mismatch|does not match|differs)' -or $text -match '(?i)(mismatch|does not match).{0,80}(sha256|hash)') {
        $result.category='archive-hash-mismatch'; $result.signatures=@('hash-mismatch')
    } else {
        $candidate = $text
        if ($null -ne $sessionLog) { $candidate += "`n" + $sessionLog }
        if ($stage -eq 'editor-mcp' -and ($report.errorCode -ceq 'editor_port_in_use' -or $candidate -match '\beditor_port_in_use\b')) {
            $result.category='editor-port-in-use'; $result.signatures=@('editor_port_in_use')
            $result.recovery='Check the bound editor identity. For independent gameplay verification, call project.test from the target project and retain its new run ID.'
        } elseif ($stage -eq 'configure-mcp' -and $candidate -match 'Unable to publish MCP dependencies' -and
            $candidate -match '(?i)PermissionError:\s*\[WinError 5\][^\r\n]*->[^\r\n]*[\\/]python-packages[''"]') {
            $result.category='mcp-dependency-publish-access-denied'; $result.signatures=@('winerror-5-publishing-python-packages')
            $result.recovery='Retain this attempt. Wait for any active setup in this project to finish and retry provision-project in the same workspace. If the error recurs, inspect access to the managed dependency directory and its active handles.'
        } elseif ($stage -eq 'playtest' -and $candidate -match '(?is)\bRead-RelayJson\b.{0,180}(?:not recognized|not recognised|CommandNotFoundException)|(?:CommandNotFoundException|\u65e0\u6cd5\u5c06).{0,180}\bRead-RelayJson\b') {
            $result.category='playtest-registration-reader-missing'; $result.signatures=@('missing-read-relayjson')
            $result.recovery='Verify the runtime version. Install the corrected project runtime from dev13 or a verified successor, then repeat project.test and check the new report.'
        } elseif ($stage -eq 'build' -and $null -ne $buildLog -and $buildLog -match '(?i)Could not find NetFxSDK install dir; this will prevent SwarmInterface from installing') {
            $result.category='netfxsdk-missing'; $result.signatures=@('ubt-netfxsdk-install-dir-missing')
        } elseif ($stage -eq 'build' -and $text -match '(?i)Could not find NetFxSDK install dir; this will prevent SwarmInterface from installing') {
            $result.category='netfxsdk-missing'; $result.signatures=@('report-netfxsdk-install-dir-missing')
        } elseif ($stage -eq 'environment' -and $candidate -match '(?is)Get-FileHash.{0,240}(not recognized|not recognised|could not autoload|not loaded|could not be loaded|module.*not found|cannot find)|(?:not recognized|not recognised|could not autoload).{0,240}Get-FileHash') {
            $result.category='powershell-get-filehash-module'; $result.signatures=@('get-filehash-module-unavailable')
        } elseif ($stage -eq 'environment') {
            $exits = [regex]::Matches($candidate, '(?i)VisualStudioInstallerExit\s*[=:]\s*(\d+)')
            if ($exits.Count -and $exits[$exits.Count-1].Groups[1].Value -eq '87') { $result.category='vs-installer-exit-87'; $result.signatures=@('visual-studio-installer-exit-87') }
        }
    }
    $result.signatureSha256 = Hash-Text (($result.category + '|' + ($result.signatures -join '|')))
    $destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
    [IO.Directory]::CreateDirectory($destination) | Out-Null
    if ((Get-Item -LiteralPath $destination -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked evidence directory.' }
    $attempt = Join-Path $destination ('incident-' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($attempt) | Out-Null
    $out = Join-Path $attempt 'incident.json'
    $json = $result | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($out,$json,(New-Object Text.UTF8Encoding($false)))
    Write-Output $json
    Write-Output "INCIDENT_REPORT path=$out"
    exit 0
} catch { [Console]::Error.WriteLine('INCIDENT_ERROR: invalid report or unable to save diagnosis.'); exit 1 }
