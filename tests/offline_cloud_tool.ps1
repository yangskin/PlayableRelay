# Network isolation for the released interpreter on a disposable hosted Windows runner.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Archive, [Parameter(Mandatory)][string]$InstallerDirectory)
$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows') {
    throw 'Run this test on a disposable GitHub-hosted Windows runner.'
}
$zip = (Get-Item -LiteralPath $Archive).FullName
$expected = (Get-Content -Raw -LiteralPath ($zip + '.sha256')).Trim().Split(' ')[0]
if ((Get-FileHash -LiteralPath $zip).Hash -ine $expected) { throw 'Release digest mismatch.' }
$id = [guid]::NewGuid().ToString('N')
$root = Join-Path $env:RUNNER_TEMP ('offline-tool-' + $id)
$release = Join-Path $root 'release'
$runtime = Join-Path $root 'runtime'
Expand-Archive -LiteralPath $zip -DestinationPath $release
$relay = Join-Path $release 'relay.cmd'
$lock = (Get-Content -Raw (Join-Path $release 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive
& $relay tool-python -Offline -Destination $runtime -InstallerDirectory $InstallerDirectory
if ($LASTEXITCODE) { throw 'Could not install the locked interpreter from offline materials.' }
$python = Join-Path $runtime 'python.exe'
if ((Get-FileHash -LiteralPath $python).Hash -ine $lock.executable_sha256) { throw 'Unexpected interpreter.' }
$probe = Join-Path $root 'connect.py'
[IO.File]::WriteAllText($probe, @'
import socket
import sys

try:
    with socket.create_connection((sys.argv[1], 443), timeout=5):
        print("connected")
except (TimeoutError, OSError) as exc:
    print("denied" if isinstance(exc, TimeoutError) or exc.winerror == 10013 else str(exc))
'@)
$ip = ([Net.Dns]::GetHostAddresses(([uri]$lock.url).Host) | Where-Object AddressFamily -eq InterNetwork | Select-Object -First 1).IPAddressToString
function Test-ConnectionState([string]$Expected) {
    $observed = & $python -I $probe $ip
    if ($LASTEXITCODE -or $observed -cne $Expected) { throw "Network control expected $Expected, got $observed." }
}
Test-ConnectionState 'connected'
$rule = New-NetFirewallRule -Name ('RelayOfflineTool-' + $id) -DisplayName ('Relay offline tool ' + $id) -Direction Outbound -Program $python -Profile Any -Action Block
try {
    Test-ConnectionState 'denied'
    $output = & $relay tool-python -Offline -Destination $runtime -InstallerDirectory $InstallerDirectory
    if ($LASTEXITCODE -or !(($output -join ' ') -match 'PLAYABLERELAY_OFFLINE_TOOL_OK')) { throw 'Offline tool probe failed inside the network boundary.' }
    Test-ConnectionState 'denied'
} finally {
    Remove-NetFirewallRule -Name $rule.Name
}
Test-ConnectionState 'connected'
Write-Output "CLOUD_OFFLINE_TOOL_OK version=$($lock.version) release=$expected connected,denied,tool-passed,denied,connected"
