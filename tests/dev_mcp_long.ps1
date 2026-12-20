[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Archive,
      [Parameter(Mandatory=$true)][string]$InstallerDirectory)
$ErrorActionPreference = 'Stop'
$base = Join-Path ([IO.Path]::GetTempPath()) ('relay-mcp-long-' + [guid]::NewGuid().ToString('N'))
$release = Join-Path $base 'release'
New-Item -ItemType Directory -Force -Path $release | Out-Null
Expand-Archive -LiteralPath $Archive -DestinationPath $release
$scripts = @(Get-ChildItem -LiteralPath $release -Filter dev-mcp.ps1 -Recurse | Where-Object { $_.Directory.Name -eq 'scripts' })
if ($scripts.Count -ne 1) { throw 'Expected exactly one packaged dev-mcp.ps1.' }
$package = Split-Path -Parent $scripts[0].Directory.FullName
$projectDir = Join-Path $base 'Documents/Unreal Projects/Creative Workspaces/A Realistic Creator Project Folder/Long Path Regression Scenario/Nested Game Project/MCP Runtime Validation'
while ($projectDir.Length -lt 235) {
    $remaining = 235 - $projectDir.Length
    $projectDir = Join-Path $projectDir ('p' * [Math]::Min(48, [Math]::Max(1, $remaining - 1)))
}
if ($projectDir.Length -gt 245) { throw 'The temporary root is too long for this 235-character project-directory regression.' }
New-Item -ItemType Directory -Force -Path $projectDir | Out-Null
$project = Join-Path $projectDir 'Fixture.uproject'
[IO.File]::WriteAllText($project, '{"FileVersion":3,"EngineAssociation":"5.9"}')
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
for ($i = 0; $i -lt 2; $i++) {
    & $ps -NoProfile -ExecutionPolicy Bypass -File $scripts[0].FullName -Action Configure -Project $project -Offline -InstallerDirectory $InstallerDirectory
    if ($LASTEXITCODE) { throw 'Long-path Configure failed.' }
}
$out = & $ps -NoProfile -ExecutionPolicy Bypass -File $scripts[0].FullName -Action VerifyMemory -Project $project
if ($LASTEXITCODE -or !($out -match '^MEMORY_MCP_DECISION_ROUNDTRIP_OK id=')) { throw 'Long-path Memory verification failed.' }
$lock = Get-Content -Raw -Encoding UTF8 (Join-Path $package 'offline/tool-python.lock.json') | ConvertFrom-Json
$python = Join-Path $env:LOCALAPPDATA ('PlayableRelay/runtimes/python-' + $lock.standalone_archive.version + '/python.exe')
$mcp = Join-Path $projectDir '.playablerelay/mcp'
function Extended($p) { if ($p.StartsWith('\\')) { return '\\?\UNC\' + $p.Substring(2) }; return '\\?\' + $p }
$deps = Extended (Join-Path $mcp 'python-packages')
$launcher = Extended (Join-Path $mcp 'launcher.py')
$result = & $python (Join-Path $package 'tools/dev_mcp_verify.py') $deps $launcher 'unused' 'unused' $python $project 'containment'
if ($LASTEXITCODE -or !($result -match '^LONG_PATH_CONTAINMENT_OK')) { throw 'Long-path containment validation failed.' }
$schemaRequest = Join-Path $base 'schema.json'
$memoryRequest = Join-Path $base 'memory.json'
foreach ($action in @('project.build', 'project.capture_editor_viewport', 'project.check_game_start', 'editor.checkpoint_packages')) {
    [IO.File]::WriteAllText($schemaRequest, ('{"action_id":"' + $action + '"}'))
    $schema = (& (Join-Path $package 'relay.cmd') editor-mcp -Project $project -Name ue_actions_schema -ArgsFile $schemaRequest | Select-Object -Last 1) | ConvertFrom-Json
    if ($LASTEXITCODE -or !$schema.success -or $schema.id -ne $action) { throw "Long-path CLI schema failed: $action" }
}
$memoryClient=Join-Path $package 'tools/task_memory.py'
$marker='RelayLongPath'+[guid]::NewGuid().ToString('N')
[IO.File]::WriteAllText($memoryRequest,(@{operation='record';record_kind='decision';scope='project_shared';distill=$false;content_markdown=$marker} | ConvertTo-Json -Compress))
$written=(& $python -I $memoryClient --project $project --tool memory_write --args-file $memoryRequest | Select-Object -Last 1) | ConvertFrom-Json
if ($LASTEXITCODE -or !$written.ok -or !$written.id) { throw 'Long-path Memory client write failed.' }
[IO.File]::WriteAllText($memoryRequest,(@{operation='search_records';query=$marker} | ConvertTo-Json -Compress))
$memory=(& $python -I $memoryClient --project $project --tool memory_read --args-file $memoryRequest | Select-Object -Last 1) | ConvertFrom-Json
if ($LASTEXITCODE -or !$memory.ok -or $written.id -notin $memory.results.id) { throw 'Long-path Memory client readback failed.' }
& $python (Join-Path $PSScriptRoot 'dev_mcp_installed_workflow_long.py') $project
if ($LASTEXITCODE) { throw 'Long-path workflow negative checks failed.' }
Write-Output 'LONG_PATH_CLI_SCHEMA_AND_MEMORY_OK'
Write-Output "DEV_MCP_LONG_OK project_length=$($projectDir.Length) $($out | Where-Object { $_ -match '^MEMORY_MCP_DECISION_ROUNDTRIP_OK' })"
Write-Output "DEV_MCP_LONG_EVIDENCE directory=$base"
