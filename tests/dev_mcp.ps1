[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Archive,
      [Parameter(Mandatory=$true)][string]$InstallerDirectory,
      [string]$EngineRoot)
$ErrorActionPreference = 'Stop'
$base = Join-Path ([IO.Path]::GetTempPath()) ('relay-dev-mcp-test-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $base | Out-Null
try {
    $unpacked = Join-Path $base 'release'
    Expand-Archive -LiteralPath $Archive -DestinationPath $unpacked
    $script = @(Get-ChildItem -LiteralPath $unpacked -Filter dev-mcp.ps1 -Recurse | Where-Object { $_.Directory.Name -eq 'scripts' })
    if ($script.Count -ne 1) { throw 'Expected one packaged dev-mcp.ps1.' }
    $projectDir = Join-Path $base 'project'
    New-Item -ItemType Directory -Force -Path (Join-Path $projectDir '.codex') | Out-Null
    $project = Join-Path $projectDir 'Fixture.uproject'
    [IO.File]::WriteAllText($project, '{"FileVersion":3}')
    [IO.File]::WriteAllText((Join-Path $projectDir '.codex/config.toml'), "model = `"fixture-model`"`n")
    $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    for ($i = 0; $i -lt 2; $i++) {
        & $ps -NoProfile -ExecutionPolicy Bypass -File $script[0].FullName -Action Configure -Project $project -Offline -InstallerDirectory $InstallerDirectory
        if ($LASTEXITCODE) { throw 'Configure failed.' }
    }
    $config = Get-Content -Raw -LiteralPath (Join-Path $projectDir '.codex/config.toml')
    if (!$config.Contains('model = "fixture-model"') -or ([regex]::Matches($config, '# BEGIN PlayableRelay MCP')).Count -ne 1) { throw 'Existing configuration was not preserved or managed block was duplicated.' }
    $ids = @()
    for ($i = 0; $i -lt 2; $i++) {
        $output = & $ps -NoProfile -ExecutionPolicy Bypass -File $script[0].FullName -Action VerifyMemory -Project $project
        if ($LASTEXITCODE -or !($output -match '^MEMORY_MCP_DECISION_ROUNDTRIP_OK id=')) { throw 'Memory verification failed.' }
        $ids += @($output | Where-Object { $_ -match '^MEMORY_MCP_DECISION_ROUNDTRIP_OK id=' })[0]
    }
    if ($ids[0] -ne $ids[1]) { throw 'Repeated verification created another decision.' }
    if (!(Test-Path -LiteralPath (Join-Path $projectDir 'memory-bank'))) { throw 'Project memory-bank is missing.' }
    Write-Output "DEV_MCP_MEMORY_TEST_OK $($ids[0])"
    if ($EngineRoot) { Write-Output 'Use a built, populated UE project with dev-mcp.ps1 -Action Verify for the editor integration test.' }
} finally {
    if (Test-Path -LiteralPath $base) { Remove-Item -LiteralPath $base -Recurse -Force }
}
