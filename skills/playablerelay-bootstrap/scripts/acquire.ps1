[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Destination,
    [string]$Archive,
    [string]$Uri,
    [string]$Manifest
)
$ErrorActionPreference = 'Stop'
if (-not $Manifest) { $Manifest = Join-Path (Split-Path $PSScriptRoot -Parent) 'release.json' }
$stage = $null
$code = 'ACQUISITION_FAILED'
try {
    if ($Archive -and $Uri) { $code = 'INVALID_ARGUMENT'; throw 'Specify either Archive or Uri.' }
    $release = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
    if ($release.schema -ne 1 -or $release.sha256 -notmatch '^[0-9a-fA-F]{64}$') { $code = 'INVALID_MANIFEST'; throw 'Invalid release manifest.' }
    $dest = [IO.Path]::GetFullPath($Destination).TrimEnd('\')
    $parent = Split-Path $dest -Parent
    if (-not $parent -or $dest -eq $parent) { $code = 'INVALID_ARGUMENT'; throw 'Destination must be a dedicated directory.' }
    [IO.Directory]::CreateDirectory($parent) | Out-Null
    $stage = Join-Path $parent ('.pr-' + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($stage) | Out-Null
    $zip = Join-Path $stage 'init.zip'
    if ($Archive) { Copy-Item -LiteralPath $Archive -Destination $zip }
    else {
        $usePrivateApi=(!$Uri -and $env:PLAYABLERELAY_GITHUB_TOKEN)
        if (-not $Uri) { $Uri = $release.uri }
        $parsed = $null
        if (-not [System.Uri]::TryCreate($Uri, [UriKind]::Absolute, [ref]$parsed) -or $parsed.Scheme -ne 'https' -or $parsed.UserInfo) { $code = 'INVALID_ARGUMENT'; throw 'The download URI must be HTTPS without embedded credentials.' }
        $code = 'DOWNLOAD_FAILED'
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            if ($usePrivateApi) {
                if ($release.version -notmatch '^[A-Za-z0-9.]+$' -or $release.archive -cne ('playablerelay-init-'+$release.version+'.zip')) {
                    throw 'Invalid pinned version or asset name.'
                }
                $api='https://api.github.com/repos/yangskin/PlayableRelay/releases'
                $headers=@{Authorization=('Bearer '+$env:PLAYABLERELAY_GITHUB_TOKEN);Accept='application/vnd.github+json'}
                $tag=Invoke-RestMethod -UseBasicParsing -UserAgent 'PlayableRelay-bootstrap' -Uri ($api+'/tags/v'+$release.version) -Headers $headers -MaximumRedirection 0
                $releaseAssets=@($tag.assets | Where-Object { $_.name -ceq $release.archive })
                if ($releaseAssets.Count -ne 1 -or [string]$releaseAssets[0].id -notmatch '^[0-9]+$') { throw 'Pinned release asset is unavailable.' }
                $privateAsset=$api+'/assets/'+$releaseAssets[0].id+'?download='+[guid]::NewGuid().ToString('N')
                $parsed=[uri]$privateAsset
            }
            for ($redirect = 0; $redirect -lt 6; $redirect++) {
                if ($parsed.Scheme -ne 'https' -or $parsed.UserInfo) { throw 'Unsafe redirect.' }
                $request = [Net.HttpWebRequest]::Create($parsed)
                $request.AllowAutoRedirect = $false
                $request.UserAgent = 'PlayableRelay-bootstrap'
                if ($usePrivateApi -and $parsed.AbsoluteUri -ceq $privateAsset) {
                    $request.Headers['Authorization']='Bearer '+$env:PLAYABLERELAY_GITHUB_TOKEN
                    $request.Accept='application/octet-stream'
                }
                $response = $request.GetResponse()
                try {
                    $statusCode = [int]$response.StatusCode
                    if ($statusCode -ge 300 -and $statusCode -lt 400) {
                        $location = $response.Headers['Location']
                        if (-not $location) { throw 'Redirect has no location.' }
                        $parsed = New-Object System.Uri($parsed, $location)
                        continue
                    }
                    $inputStream = $response.GetResponseStream()
                    $outputStream = [IO.File]::Create($zip)
                    try { $inputStream.CopyTo($outputStream) } finally { $outputStream.Dispose(); $inputStream.Dispose() }
                    break
                } finally { $response.Dispose() }
            }
            if (-not (Test-Path -LiteralPath $zip -PathType Leaf)) { throw 'Too many redirects.' }
        } catch {
            if ($_.Exception.Response) { $httpStatus=[int]$_.Exception.Response.StatusCode }
            throw 'Download failed. Check access to the pinned release or provide an authorized HTTPS mirror or local archive.'
        }
    }
    $code = 'HASH_MISMATCH'
    $stream = [IO.File]::OpenRead($zip)
    try { $sha = [Security.Cryptography.SHA256]::Create(); try { $actual = ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-', '').ToLowerInvariant() } finally { $sha.Dispose() } } finally { $stream.Dispose() }
    if ($actual -ne $release.sha256.ToLowerInvariant()) { throw 'Archive SHA-256 does not match the pinned digest.' }
    $code = 'INVALID_ARCHIVE'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $unpacked = Join-Path $stage 's'
    [IO.Directory]::CreateDirectory($unpacked) | Out-Null
    $z = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
        foreach ($entry in $z.Entries) {
            $name = $entry.FullName
            if ($name -notmatch '^playablerelay-init/' -or $name -match '(^|/)\.\.?(/|$)|\\|:') { throw 'Unexpected archive member path.' }
            $relative = $name.Substring('playablerelay-init/'.Length)
            if (!$relative) { continue }
            $target = [IO.Path]::GetFullPath((Join-Path $unpacked $relative))
            if (-not $target.StartsWith($unpacked + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Archive member escapes staging directory.' }
            if ($name.EndsWith('/')) { [IO.Directory]::CreateDirectory($target) | Out-Null; continue }
            [IO.Directory]::CreateDirectory((Split-Path $target -Parent)) | Out-Null
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $false)
        }
    } finally { $z.Dispose() }
    $source = $unpacked
    if (-not (Test-Path -LiteralPath (Join-Path $source 'SKILL.md') -PathType Leaf)) { throw 'Archive lacks init SKILL.md.' }
    $code = 'DESTINATION_CONFLICT'
    $status = 'installed'
    if (Test-Path -LiteralPath $dest) {
        if (-not (Test-Path -LiteralPath $dest -PathType Container)) { throw 'Destination already exists and is not a directory.' }
        $files = @(Get-ChildItem -LiteralPath $source -Recurse -File)
        $existing = @(Get-ChildItem -LiteralPath $dest -Recurse -File)
        if ($files.Count -ne $existing.Count) { throw 'Destination differs from the verified archive.' }
        foreach ($file in $files) {
            $other = Join-Path $dest $file.FullName.Substring($source.Length + 1)
            if (-not (Test-Path -LiteralPath $other -PathType Leaf)) { throw 'Destination differs from the verified archive.' }
            $a = [IO.File]::ReadAllBytes($file.FullName); $b = [IO.File]::ReadAllBytes($other)
            if ($a.Length -ne $b.Length -or -not [Linq.Enumerable]::SequenceEqual([byte[]]$a, [byte[]]$b)) { throw 'Destination differs from the verified archive.' }
        }
        $status = 'reused'
    } else { [IO.Directory]::Move($source, $dest) }
    [ordered]@{status=$status; version=$release.version; sha256=$actual; skillPath=(Join-Path $dest 'SKILL.md')} | ConvertTo-Json -Compress
} catch {
    $failure=[ordered]@{status='error';code=$code;message=$_.Exception.Message}
    if ($httpStatus) { $failure.httpStatus=$httpStatus }
    $failure | ConvertTo-Json -Compress
    exit 1
} finally {
    if ($stage -and [IO.Directory]::Exists($stage)) {
        $absoluteStage=[IO.Path]::GetFullPath($stage)
        if ([IO.Path]::GetDirectoryName($absoluteStage) -ieq $parent -and
            [IO.Path]::GetFileName($absoluteStage) -match '^\.pr-[a-f0-9]{32}$' -and
            !([IO.File]::GetAttributes($absoluteStage) -band [IO.FileAttributes]::ReparsePoint)) {
            Remove-Item -LiteralPath $absoluteStage -Recurse -Force
        }
    }
}
