[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$BaseArchive,
      [Parameter(Mandatory=$true)][string]$Archive,
      [Parameter(Mandatory=$true)][string]$EvidenceDirectory)
$ErrorActionPreference = 'Stop'
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('RelayMcpUpgrade-' + [guid]::NewGuid().ToString('N').Substring(0,8))
$base = Join-Path $scratch 'base'
$next = Join-Path $scratch 'candidate'
$game = Join-Path $scratch 'Creator Game'
$project = Join-Path $game 'RelaySeed.uproject'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
if (Test-Path -LiteralPath $out) { throw 'Choose a new evidence directory.' }
[void][IO.Directory]::CreateDirectory($out)
Expand-Archive -LiteralPath $BaseArchive -DestinationPath $base
Expand-Archive -LiteralPath $Archive -DestinationPath $next
function Check($condition, $message) { if (!$condition) { throw $message } }
function Relay($entry, [string[]]$arguments) {
    $text = @(& $entry @arguments)
    Check ($LASTEXITCODE -eq 0) ("Relay $($arguments[0]) failed: $($text -join ' ')")
    return (($text -join "`n") | ConvertFrom-Json)
}
& (Join-Path $base 'relay.cmd') create -PrepareOnly -Destination $game | Out-Null
Check ($LASTEXITCODE -eq 0) 'Old package could not create a fixture.'
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$configArgs = @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"' + (Join-Path $base 'scripts/dev-mcp.ps1') + '"'),
    '-Action','Configure','-Project',('"' + $project + '"'))
$configured = Start-Process -FilePath $ps -ArgumentList $configArgs -WindowStyle Hidden -PassThru -Wait `
    -RedirectStandardOutput (Join-Path $out 'configure.log') -RedirectStandardError (Join-Path $out 'configure-stderr.log')
Check ($configured.ExitCode -eq 0) 'Old project MCP configure failed.'
$config = Join-Path $game '.codex/config.toml'
$configHash = (Get-FileHash $config).Hash.ToLowerInvariant()
$map = Join-Path $game 'Content/Maps/RelayStart.umap'
$mapHash = (Get-FileHash $map).Hash.ToLowerInvariant()
$extra = Join-Path $game '.playablerelay/runtime/creator-extra.txt'
[IO.File]::WriteAllText($extra, 'creator-owned runtime extra')
$extraHash = (Get-FileHash $extra).Hash.ToLowerInvariant()
$python = Join-Path $env:LOCALAPPDATA 'PlayableRelay/runtimes/python-3.11.9/python.exe'
$schemaArgs = Join-Path $out 'schema-request.json'
function Read-Schema([string]$Action) {
    [IO.File]::WriteAllText($schemaArgs, (@{action_id=$Action} | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
    $client = Join-Path $game '.playablerelay/runtime/tools/ue_mcp_client.py'
    $oldPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { $text = @(& $python -I $client --project $project --tool ue_actions_schema --args-file $schemaArgs 2>&1); $exit=$LASTEXITCODE }
    finally { $ErrorActionPreference = $oldPreference }
    $json = @($text | Where-Object { $_ -is [string] -and $_.StartsWith('{') } | Select-Object -Last 1)
    Check ($json.Count -eq 1) 'No JSON from actual MCP schema.'
    $r = $json[0] | ConvertFrom-Json
    return $r
}
function Has-NewSchema {
    $build=Read-Schema 'project.build'
    Check ($build.success -and $build.id -eq 'project.build') 'The MCP server did not provide the stable build schema.'
    $reimport=Read-Schema 'project.reimport_static_mesh'
    $snapshot=Read-Schema 'project.snapshot_asset_state'
    if (!$reimport.success -and !$snapshot.success) { return $false }
    Check ($reimport.success -and $snapshot.success) 'Only one of the two new actions is present.'
    $required=@($reimport.input_schema.required)
    Check (@('source_fbx','destination','map','actors' | Where-Object { $_ -notin $required }).Count -eq 0) 'Reimport required fields missing.'
    Check ($reimport.input_schema.properties.source_fbx.type -eq 'string' -and $reimport.input_schema.properties.actors.type -eq 'array') 'Reimport field types differ.'
    Check ($snapshot.input_schema.properties.assets.type -eq 'array' -and $snapshot.input_schema.properties.include_lights.type -eq 'boolean') 'Snapshot field types differ.'
    return $true
}
$before = Has-NewSchema
Check (!$before) 'Old project unexpectedly already exposes the new asset schemas.'
$entry = Join-Path $next 'relay.cmd'
$plan = Relay $entry @('plan-mcp-runtime','-Project',$project)
Check ($plan.status -eq 'planned' -and $plan.changes.Count -gt 0) 'No runtime changes planned.'
$updated = Relay $entry @('update-mcp-runtime','-Project',$project)
Check ($updated.status -eq 'updated' -and (Has-NewSchema)) 'Updated schema missing.'
$invalidArgs=Join-Path $out 'invalid-request.json'
[IO.File]::WriteAllText($invalidArgs, '{"action_id":"project.snapshot_asset_state","params":{"assets":[]}}', [Text.UTF8Encoding]::new($false))
$invalidClient=Join-Path $game '.playablerelay/runtime/tools/ue_mcp_client.py'
$oldPreference=$ErrorActionPreference
$ErrorActionPreference='Continue'
try { $lines=@(& $python -I $invalidClient --project $project --tool ue_actions_run --args-file $invalidArgs 2>&1); $invalidExit=$LASTEXITCODE }
finally { $ErrorActionPreference=$oldPreference }
$invalidLine=@($lines | Where-Object { $_ -is [string] -and $_.StartsWith('{') } | Select-Object -Last 1)
Check ($invalidLine.Count -eq 1) 'Invalid request returned no JSON.'
$invalid=$invalidLine[0] | ConvertFrom-Json
Check ($invalidExit -ne 0 -and $invalid.error -eq 'invalid_asset_request') 'Invalid asset request did not reach the named handler.'
$rolled = Relay $entry @('rollback-mcp-runtime','-Project',$project)
Check ($rolled.status -eq 'rolled-back' -and !(Has-NewSchema)) 'Old schema did not return after rollback.'
$reapplied = Relay $entry @('update-mcp-runtime','-Project',$project)
Check ($reapplied.status -eq 'updated' -and (Has-NewSchema)) 'Reapplied schema missing.'
Check ((Get-FileHash $config).Hash.ToLowerInvariant() -eq $configHash) 'Client configuration changed.'
Check ((Get-FileHash $map).Hash.ToLowerInvariant() -eq $mapHash) 'User map changed.'
Check ((Get-FileHash $extra).Hash.ToLowerInvariant() -eq $extraHash) 'Extra runtime file changed.'
$result = [ordered]@{status='passed';baseSha256=(Get-FileHash $BaseArchive).Hash.ToLowerInvariant();
    candidateSha256=(Get-FileHash $Archive).Hash.ToLowerInvariant();schemaBefore=$before;schemaAfter=$true;
    schemaAfterRollback=$false;schemaAfterReapply=$true;configSha256=$configHash;mapSha256=$mapHash;
    extraSha256=$extraHash;planChanges=$plan.changes.Count;updated=$updated.status;rollback=$rolled.status;reapply=$reapplied.status;
    stableBuildSchema=$true;invalidRequestError=$invalid.error}
[IO.File]::WriteAllText((Join-Path $out 'summary.json'),($result | ConvertTo-Json -Depth 6),[Text.UTF8Encoding]::new($false))
Write-Output "MCP_RUNTIME_SCHEMA_UPGRADE_OK $out"
