param([Parameter(Mandatory=$true)][string]$Archive, [Parameter(Mandatory=$true)][string]$InitArchive)
$ErrorActionPreference = 'Stop'
$Archive = (Resolve-Path $Archive).Path
$InitArchive = (Resolve-Path $InitArchive).Path
$root = Join-Path ([IO.Path]::GetTempPath()) ('relay-bootstrap-test-' + [guid]::NewGuid().ToString('N'))
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$oldPath = $env:PATH
try {
    [IO.Directory]::CreateDirectory($root) | Out-Null
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($Archive, $root)
    $entry = Join-Path $root 'playablerelay-bootstrap\scripts\acquire.ps1'
    $dest = Join-Path $root 'installed'
    $env:PATH = Join-Path $env:SystemRoot 'System32'
    function Run-Acquire([string[]]$arguments, [string]$expected, [int]$expectedExit) {
        $out = & $ps -NoProfile -ExecutionPolicy Bypass -File $entry @arguments
        $exit = $LASTEXITCODE
        $result = $out | ConvertFrom-Json
        if ($exit -ne $expectedExit -or ($result.status -ne $expected -and $result.code -ne $expected)) { throw "Expected $expected/$expectedExit; got $out ($exit)" }
        return $result
    }
    $installedEntry = $entry
    $entry = Join-Path (Split-Path $PSScriptRoot -Parent) 'skills\playablerelay-bootstrap\scripts\acquire.ps1'
    Run-Acquire @('-Destination', (Join-Path $root 'source-installed'), '-Archive', $InitArchive, '-Manifest', (Join-Path $root 'playablerelay-bootstrap\release.json')) 'installed' 0 | Out-Null
    $entry = $installedEntry
    $first = Run-Acquire @('-Destination', $dest, '-Archive', $InitArchive) 'installed' 0
    if (-not (Test-Path -LiteralPath $first.skillPath)) { throw 'Installed skill missing.' }
    Run-Acquire @('-Destination', $dest, '-Archive', $InitArchive) 'reused' 0 | Out-Null
    $bad = Join-Path $root 'bad.zip'
    [IO.File]::WriteAllBytes($bad, [byte[]](1,2,3))
    Run-Acquire @('-Destination', (Join-Path $root 'bad-dest'), '-Archive', $bad) 'HASH_MISMATCH' 1 | Out-Null
    if (Test-Path (Join-Path $root 'bad-dest')) { throw 'Hash mismatch created destination.' }
    Add-Content -LiteralPath $first.skillPath -Value 'local change'
    Run-Acquire @('-Destination', $dest, '-Archive', $InitArchive) 'DESTINATION_CONFLICT' 1 | Out-Null
    Run-Acquire @('-Destination', (Join-Path $root 'web-dest'), '-Uri', 'https://127.0.0.1:1/missing.zip') 'DOWNLOAD_FAILED' 1 | Out-Null
    Run-Acquire @('-Destination', (Join-Path $root 'plain-dest'), '-Uri', 'http://example.com/a.zip') 'INVALID_ARGUMENT' 1 | Out-Null
    [ordered]@{status='passed'; checks=@('restricted-path','source-entry','install','reuse','hash-mismatch','destination-conflict','private-access-failure','https-required')} | ConvertTo-Json -Compress
} finally {
    $env:PATH = $oldPath
    if (Test-Path $root) { Remove-Item -LiteralPath $root -Recurse -Force }
}
exit 0
