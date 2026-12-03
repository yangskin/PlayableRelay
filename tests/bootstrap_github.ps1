# Live, read-only fixture for the default private GitHub acquisition path.
$ErrorActionPreference='Stop'
if (!$env:PLAYABLERELAY_GITHUB_TOKEN) { throw 'Provide a repository read credential through the process environment.' }
$dir=Join-Path ([IO.Path]::GetTempPath()) ('relay-github-bootstrap-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($dir)
$name='playablerelay-init-0.2.0.dev13.zip'
$digest='ab9867379960553747ce4fa8556eae1c00bb9d0b43a0930c2ff3d139a35f68b1'
$pin=@{schema=1;version='0.2.0.dev13';archive=$name;sha256=$digest;uri=('https://github.com/yangskin/PlayableRelay/releases/download/v0.2.0.dev13/'+$name)}
$manifest=Join-Path $dir 'release.json'
[IO.File]::WriteAllText($manifest,($pin|ConvertTo-Json -Compress))
$entry=Join-Path $PSScriptRoot '../skills/playablerelay-bootstrap/scripts/acquire.ps1'
$ps=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$result=(& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Manifest $manifest -Destination (Join-Path $dir 'init'))|ConvertFrom-Json
if ($LASTEXITCODE -or $result.status -ne 'installed' -or $result.sha256 -cne $digest -or !(Test-Path -LiteralPath $result.skillPath)) {
    throw ("Private acquisition failed: "+($result|ConvertTo-Json -Compress))
}
Write-Output "PRIVATE_GITHUB_ACQUISITION_OK version=$($result.version) sha256=$digest"
exit 0
