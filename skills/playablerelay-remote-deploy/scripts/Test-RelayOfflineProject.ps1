# Windows PowerShell 5.1. Verify released tool and editor scripts from local materials.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Project,
    [Parameter(Mandatory)][string]$InstallerDirectory,
    [Parameter(Mandatory)][string]$EvidenceDirectory,
    [ValidateSet('Disconnected','Rehearsal')][string]$Mode = 'Disconnected'
)
$ErrorActionPreference = 'Stop'
$attempt = Join-Path $EvidenceDirectory ('offline-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($attempt)
$result = [ordered]@{schema=1; status='failed'; mode=$Mode; stage='inputs'; network=@(); errorCode=$null}
function Check-Network([string]$stage) {
    $adapters = @([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object {
        $_.NetworkInterfaceType -ne 'Loopback' -and $_.OperationalStatus -eq 'Up'
    })
    $result.network += [ordered]@{stage=$stage;upNonLoopback=$adapters.Count;utc=[DateTime]::UtcNow.ToString('o')}
    if ($Mode -eq 'Disconnected' -and $adapters.Count) {
        $result.errorCode = 'network_connected'
        throw 'A non-loopback interface is up. Use a disconnected test machine or Rehearsal to exercise the probes online.'
    }
}
function Read-Mcp([string]$tool,[string]$label,$request) {
    $inputFile = Join-Path $attempt ($label + '-request.json')
    [IO.File]::WriteAllText($inputFile, ($request | ConvertTo-Json -Depth 6))
    try {
        $ErrorActionPreference = 'Continue'
        $output = & $relay editor-mcp -Project $descriptor -Name $tool -ArgsFile $inputFile 2>(Join-Path $attempt ($label + '-stderr.txt'))
    } finally { $ErrorActionPreference = 'Stop' }
    if ($LASTEXITCODE) { throw "Project MCP call failed at $label. Inspect the stderr file." }
    $raw = $output -join [Environment]::NewLine
    [IO.File]::WriteAllText((Join-Path $attempt ($label + '.json')), $raw)
    return $raw | ConvertFrom-Json
}
try {
    Check-Network 'start'
    $descriptor = (Get-Item -LiteralPath $Project).FullName
    if ([IO.Path]::GetExtension($descriptor) -ine '.uproject') { throw 'Supply the configured .uproject file.' }
    $runtime = Join-Path (Split-Path $descriptor -Parent) '.playablerelay/runtime'
    $relay = (Get-Item -LiteralPath (Join-Path $runtime 'relay.cmd')).FullName
    $manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $runtime 'release-manifest.json') | ConvertFrom-Json
    $result.release = $manifest.version
    & $relay verify > (Join-Path $attempt 'verify.log')
    if ($LASTEXITCODE) { throw 'The project runtime did not pass its file manifest verification.' }
    $toolLock = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $runtime 'offline/tool-python.lock.json') | ConvertFrom-Json
    $editorLock = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $runtime 'offline/editor-python.lock.json') | ConvertFrom-Json
    $result.stage = 'missing-material'
    $empty = Join-Path $attempt 'empty'
    [void][IO.Directory]::CreateDirectory($empty)
    $target = Join-Path $attempt 'tool'
    $missingLog = Join-Path $attempt 'missing.log'
    try {
        $ErrorActionPreference = 'Continue'
        & $relay tool-python -Offline -Destination $target -InstallerDirectory $empty *> $missingLog
    } finally { $ErrorActionPreference = 'Stop' }
    if (!$LASTEXITCODE -or !(Select-String -LiteralPath $missingLog -SimpleMatch $toolLock.standalone_archive.filename -Quiet)) {
        throw 'The missing-material check did not name the locked archive.'
    }
    $result.missingMaterial = $toolLock.standalone_archive.filename
    Check-Network 'tool'
    $result.stage = 'tool'
    $toolOutput = & $relay tool-python -Offline -Destination $target -InstallerDirectory $InstallerDirectory
    if ($LASTEXITCODE -or !(($toolOutput -join ' ') -match 'PLAYABLERELAY_OFFLINE_TOOL_OK python=([0-9.]+)')) { throw 'Offline tool Python probe failed.' }
    $result.toolPython = $Matches[1]
    $result.toolArchiveSha256 = $toolLock.standalone_archive.sha256
    $result.stage = 'editor'
    Check-Network 'editor'
    $action = 'project.snapshot_asset_state'
    $schema = Read-Mcp 'ue_actions_schema' 'schema' @{action_id=$action}
    if (!$schema.success -or $schema.id -cne $action) { throw 'Expected project-bound snapshot action is unavailable.' }
    $reply = Read-Mcp 'ue_actions_run' 'snapshot' @{action_id=$action;params=@{map='/Game/Maps/RelayStart';include_lights=$true}}
    $receipt = $reply.receipt
    if (!$reply.success -or $receipt.status -ne 'passed' -or $receipt.project -ine $descriptor -or !$receipt.runId) { throw 'Saved-map probe returned no matching project receipt.' }
    $observed = $receipt.result
    $editorMinors = @($editorLock.python_minor)
    if ($editorLock.PSObject.Properties['compatible_python_minors']) { $editorMinors += $editorLock.compatible_python_minors }
    if (!$observed.editor_python -or !$observed.engine_version -or
        ($observed.editor_python -replace '^([0-9]+\.[0-9]+)\..+$','$1') -notin $editorMinors -or !$observed.engine_version.StartsWith($editorLock.engine_minor + '.')) {
        throw 'Editor interpreter or engine did not match the release lock.'
    }
    $result.action = $action
    $result.run = $receipt.runId
    $result.engine = $observed.engine_version
    $result.editorPython = $observed.editor_python
    $result.receiptSha256 = (Get-FileHash -LiteralPath $receipt.report -Algorithm SHA256).Hash.ToLowerInvariant()
    Check-Network 'finish'
    $result.stage = 'complete'
    $result.status = if ($Mode -eq 'Disconnected') { 'passed' } else { 'rehearsed' }
} catch {
    if (!$result.errorCode) { $result.errorCode='offline_probe_failed' }
    $result.detail=$_.Exception.Message
}
$json = $result | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText((Join-Path $attempt 'result.json'),$json)
Write-Output $json
if ($result.status -eq 'failed') { exit 1 }
exit 0
