# Supply the SHA-256 from the publisher alongside the ZIP.
[CmdletBinding()]
param([Parameter(Mandatory)] [Uri]$Uri, [Parameter(Mandatory)] [string]$Destination,
    [Parameter(Mandatory)] [ValidatePattern('^[a-fA-F0-9]{64}$')] [string]$Sha256, [switch]$PrivateGitHubAsset)
$ErrorActionPreference = 'Stop'
function Get-ReleaseHash($Path) {
    $stream = [IO.File]::OpenRead($Path)
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($algorithm.ComputeHash($stream)).Replace('-', '') }
    finally { $algorithm.Dispose(); $stream.Dispose() }
}
if ($Uri.Scheme -ne 'https' -and !($Uri.Scheme -eq 'http' -and $Uri.IsLoopback)) {
    throw 'Use an HTTPS release URL (HTTP localhost is supported for testing).'
}
$dest = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest)) | Out-Null
$partial = $dest + '.' + $Sha256.ToLowerInvariant() + '.partial'
$lockPath = $partial + '.lock'
$lock = New-Object IO.FileStream($lockPath, [IO.FileMode]::OpenOrCreate,
    [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 4096, [IO.FileOptions]::DeleteOnClose)
try {
    if ([IO.File]::Exists($dest)) {
        if ((Get-ReleaseHash $dest) -eq $Sha256) { Write-Output "VERIFIED file=$dest"; return }
        throw "Destination already exists with a different digest: $dest. Choose a new ZIP path."
    }
    $offset = 0L
    if ([IO.File]::Exists($partial)) {
        if ((Get-ReleaseHash $partial) -eq $Sha256) {
            [IO.File]::Move($partial, $dest)
            Write-Output "VERIFIED file=$dest"
            return
        }
        $offset = (Get-Item -LiteralPath $partial).Length
    }
    $current = $Uri
    try {
        for ($redirect=0; $redirect -le 6; $redirect++) {
            if ($current.UserInfo -or ($current.Scheme -ne 'https' -and !($Uri.IsLoopback -and $current.IsLoopback -and $current.Scheme -eq 'http'))) { throw 'Unsafe download redirect.' }
            $request = [Net.HttpWebRequest]::Create($current)
            $request.AllowAutoRedirect = $false
            if ($offset) { $request.AddRange([long]$offset) }
            if ($PrivateGitHubAsset -and $redirect -eq 0) {
                if ($current.Host -ne 'api.github.com' -or $current.AbsolutePath -notmatch '^/repos/yangskin/PlayableRelay/releases/assets/[0-9]+$' -or !$current.IsDefaultPort) { throw 'Invalid private asset endpoint.' }
                $request.Headers['Authorization']='Bearer '+$env:PLAYABLERELAY_GITHUB_TOKEN
                $request.UserAgent='PlayableRelay-bootstrap'
                $request.Accept='application/octet-stream'
            }
            $response = $request.GetResponse()
            if ([int]$response.StatusCode -lt 300) { break }
            try {
                if ($redirect -eq 6 -or !$response.Headers['Location']) { throw 'Invalid download redirect.' }
                $current = [Uri]::new($current, $response.Headers['Location'])
            } finally { $response.Dispose() }
        }
    }
    catch [Net.WebException] {
        $errorResponse = $_.Exception.Response
        if ($errorResponse -and [int]$errorResponse.StatusCode -eq 416 -and $offset) {
            $errorResponse.Close()
            [IO.File]::Delete($partial)
            throw 'Server rejected the saved byte range. Run the same command to start a fresh transfer.'
        }
        throw "Download interrupted. Run the same command to resume. $($_.Exception.Message)"
    }
    try {
        $mode = [IO.FileMode]::Create
        if ([int]$response.StatusCode -eq 206) {
            if ($response.Headers['Content-Range'] -notmatch "^bytes $offset-[0-9]+/[0-9]+$") {
                throw 'Unexpected byte range. The saved partial file has been preserved.'
            }
            $mode = [IO.FileMode]::Append
        }
        $output = [IO.File]::Open($partial, $mode, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try {
            $start = $output.Position
            $response.GetResponseStream().CopyTo($output)
            if ($response.ContentLength -ge 0 -and $output.Position - $start -ne $response.ContentLength) {
                throw 'Incomplete transfer.'
            }
        } catch { throw "Download interrupted. Run the same command to resume. $($_.Exception.Message)" }
        finally { $output.Dispose() }
    } finally { $response.Dispose() }
    if ((Get-ReleaseHash $partial) -ne $Sha256) {
        [IO.File]::Delete($partial)
        throw 'Downloaded ZIP SHA256 mismatch. Recheck the expected digest and URL, then retry.'
    }
    [IO.File]::Move($partial, $dest)
    Write-Output "VERIFIED file=$dest"
} finally { $lock.Dispose() }
