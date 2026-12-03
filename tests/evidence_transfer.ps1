# Regression for the observed chat history per-item limit and truncated archives.
$ErrorActionPreference = 'Stop'
$tool = Join-Path (Split-Path -Parent $PSScriptRoot) 'skills/playablerelay-remote-deploy/scripts/Transfer-RelayEvidence.ps1'
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$dir = Join-Path ([IO.Path]::GetTempPath()) ('RelayEvidence-' + [guid]::NewGuid().ToString('N'))
$parts = [IO.Directory]::CreateDirectory((Join-Path $dir 'parts')).FullName
$source = Join-Path $dir 'source.bin'
$restored = Join-Path $dir 'joined.bin'
$bytes = New-Object byte[] 13001
[Random]::new(17).NextBytes($bytes)
[IO.File]::WriteAllBytes($source,$bytes)
$digest = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
$action = @('-NoProfile','-ExecutionPolicy','Bypass','-File',$tool)
$join = @('-Action','JoinChunks','-ChunkDirectory',$parts,'-OutputArchive',$restored,'-ExpectedBytes',$bytes.Length,'-ExpectedSha256',$digest)
for ($i = 1; $i -le 3; $i++) {
    $line = & $ps @action -Action ReadChunk -Archive $source -Index $i
    if ($LASTEXITCODE -or $line.Length -gt 8100) { throw 'Chunk exceeded the per-item transfer budget.' }
    [IO.File]::WriteAllText((Join-Path $parts "$i.txt"),$line)
    if ($i -eq 2) {
        $ErrorActionPreference = 'Continue'
        try { & $ps @action @join 2>&1 | Out-Null; $incompleteCode = $LASTEXITCODE }
        finally { $ErrorActionPreference = 'Stop' }
        if (!$incompleteCode -or (Test-Path -LiteralPath $restored)) { throw 'An incomplete transfer produced a target.' }
    }
}
& $ps @action @join
if ($LASTEXITCODE -or (Get-FileHash -LiteralPath $restored).Hash -ne $digest) { throw 'Reassembled bytes differ from source.' }
Write-Output 'EVIDENCE_TRANSFER_OK three records, incomplete transfer rejected, complete transfer verified'
