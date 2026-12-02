[CmdletBinding(DefaultParameterSetName='Describe')]
param(
    [Parameter(Mandatory,Position=0)][ValidateSet('Describe','ReadChunk','JoinChunks')][string]$Action,
    [string]$Archive,
    [int]$Index,
    [string]$ChunkDirectory,
    [string]$OutputArchive,
    [string]$ExpectedSha256,
    [long]$ExpectedBytes=-1
)
$ErrorActionPreference='Stop'
$chunkSize=6000
switch ($Action) {
    'Describe' {
        if (!$Archive) { throw 'Describe requires -Archive.' }
        $file=Get-Item -LiteralPath $Archive
        if ($file.PSIsContainer) { throw 'Archive must be a file.' }
        $count=[long][Math]::Ceiling($file.Length / [double]$chunkSize)
        [pscustomobject]@{bytes=$file.Length;sha256=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant();chunkCount=$count;chunkSize=$chunkSize} | ConvertTo-Json -Compress
    }
    'ReadChunk' {
        if (!$Archive -or $Index -lt 1) { throw 'ReadChunk requires -Archive and a positive 1-based -Index.' }
        $file=Get-Item -LiteralPath $Archive
        if ($file.PSIsContainer) { throw 'Archive must be a file.' }
        $count=[long][Math]::Ceiling($file.Length / [double]$chunkSize)
        if ($Index -gt $count) { throw 'Chunk index exceeds archive length.' }
        $stream=[IO.File]::Open($file.FullName,'Open','Read','Read')
        try {
            $null=$stream.Seek(([long]($Index-1)*$chunkSize),[IO.SeekOrigin]::Begin)
            $size=[int][Math]::Min($chunkSize,$file.Length-$stream.Position)
            $data=New-Object byte[] $size
            $read=0
            while ($read -lt $size) {
                $n=$stream.Read($data,$read,$size-$read)
                if (!$n) { throw 'Archive changed while reading.' }
                $read+=$n
            }
            [Console]::WriteLine("RELAY_EVIDENCE_CHUNK $Index/$count $([Convert]::ToBase64String($data))")
        } finally { $stream.Dispose() }
    }
    'JoinChunks' {
        if (!$ChunkDirectory -or !$OutputArchive -or $ExpectedSha256 -notmatch '^[a-fA-F0-9]{64}$' -or $ExpectedBytes -lt 1) { throw 'JoinChunks requires -ChunkDirectory, -OutputArchive, -ExpectedSha256 and positive -ExpectedBytes.' }
        $folder=(Get-Item -LiteralPath $ChunkDirectory)
        if (!$folder.PSIsContainer) { throw 'ChunkDirectory must be a directory.' }
        $files=@(Get-ChildItem -LiteralPath $folder.FullName -Filter '*.txt' -File)
        $count=[int][Math]::Ceiling($ExpectedBytes/[double]$chunkSize)
        if ($files.Count -ne $count) { throw "Expected $count chunk files, found $($files.Count)." }
        $chunks=@{}
        $format=$null
        foreach ($file in $files) {
            $text=[IO.File]::ReadAllText($file.FullName).TrimEnd([char[]]@([char]13,[char]10))
            if ($text -notmatch '^(RELAY_EVIDENCE_CHUNK |RELAY_SNAKE_EVIDENCE_)([1-9][0-9]*)/([1-9][0-9]*) ([A-Za-z0-9+/]+={0,2})$') { throw "Invalid chunk line: $($file.Name)" }
            $marker=$Matches[1]; $number=[int]$Matches[2]; $total=[int]$Matches[3]; $encoded=$Matches[4]
            if ($format -and $format -cne $marker) { throw "Mixed chunk protocols." }; $format=$marker
            if ($total -ne $count -or $number -gt $count -or $chunks.ContainsKey($number)) { throw "Duplicate, out-of-range or mixed chunk: $($file.Name)" }
            try { $data=[Convert]::FromBase64String($encoded) } catch { throw "Invalid base64 in $($file.Name)." }
            $expectedSize=if ($number -eq $count) { [int]($ExpectedBytes-([long]($count-1)*$chunkSize)) } else { $chunkSize }
            if ($data.Length -ne $expectedSize -or $data.Length -gt $chunkSize -or [Convert]::ToBase64String($data) -cne $encoded) { throw "Invalid chunk size or encoding: $($file.Name)" }
            $chunks[$number]=$file.FullName
        }
        $target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputArchive)
        $parent=[IO.Path]::GetDirectoryName($target)
        if (!(Test-Path -LiteralPath $parent -PathType Container)) { throw 'Output archive parent directory does not exist.' }
        $temp=Join-Path $parent ('.relay-evidence-'+[guid]::NewGuid().ToString('N')+'.tmp')
        try {
            $stream=[IO.File]::Open($temp,'CreateNew','Write','None')
            try {
                for ($i=1; $i -le $count; $i++) {
                    if (!$chunks.ContainsKey($i)) { throw "Missing chunk $i." }
                    $line=[IO.File]::ReadAllText($chunks[$i]).TrimEnd([char[]]@([char]13,[char]10))
                    if ($line -notmatch "^$([regex]::Escape($format))$i/$count ([A-Za-z0-9+/]+={0,2})$") { throw "Chunk $i changed during joining." }
                    $data=[Convert]::FromBase64String($Matches[1])
                    $stream.Write($data,0,$data.Length)
                }
            } finally { $stream.Dispose() }
            $actual=(Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash
            if ((Get-Item -LiteralPath $temp).Length -ne $ExpectedBytes -or $actual -ine $ExpectedSha256) { throw 'Joined archive size or SHA-256 mismatch.' }
            if ([IO.File]::Exists($target)) {
                if ((Get-Item -LiteralPath $target).Length -ne $ExpectedBytes -or (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ine $actual) { throw 'Output archive exists with different contents.' }
            } else { [IO.File]::Move($temp,$target) }
            [pscustomobject]@{archive=$target;bytes=$ExpectedBytes;sha256=$actual.ToLowerInvariant();chunkCount=$count} | ConvertTo-Json -Compress
        } finally { if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) } }
    }
}
