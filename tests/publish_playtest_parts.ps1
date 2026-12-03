#requires -Version 7.3
# Maintainer transport for the isolated Windows workflow. ZIPs stay in an existing private draft.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[\w.-]+/[\w.-]+$')][string] $Repository,
    [Parameter(Mandatory)][long] $DraftReleaseId,
    [Parameter(Mandatory)][string] $Archive,
    [Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string] $ExpectedSha256,
    [Parameter(Mandatory)][string] $ReceiptPath,
    [ValidateRange(1,256)][int] $NewPartMiB
)
$ErrorActionPreference = 'Stop'
if (!$env:GH_TOKEN) { throw 'Set GH_TOKEN for the private QA repository.' }
$file = Get-Item -LiteralPath $Archive
if ($file.Extension -ine '.zip' -or (Get-FileHash $file.FullName).Hash -ine $ExpectedSha256) { throw 'Unexpected ZIP or SHA-256.' }
$api = "https://api.github.com/repos/$Repository"
$headers = @{ Authorization="Bearer $env:GH_TOKEN"; Accept='application/vnd.github+json' }
$repo = Invoke-RestMethod -Headers $headers -Uri $api -TimeoutSec 45
$release = Invoke-RestMethod -Headers $headers -Uri "$api/releases/$DraftReleaseId" -TimeoutSec 45
if (!$repo.private -or !$repo.permissions.push -or !$release.draft) { throw 'Select a writable private repository and a draft release.' }
$known = @{}
for ($page=1; ; $page++) {
    $assets = @(Invoke-RestMethod -Headers $headers -Uri "$api/releases/$DraftReleaseId/assets?per_page=100&page=$page" -TimeoutSec 45 | ForEach-Object { $_ })
    foreach ($asset in $assets) {
        if ($asset.state -eq 'uploaded' -and $asset.digest -and $asset.name -like 'ue59-part-*') { $known[$asset.digest] = $asset }
    }
    if ($assets.Count -lt 100) { break }
}
$unit = [long][Math]::Max(4, [Math]::Ceiling($file.Length / 128 / 1MB)) * 1MB
$newPartLimit = if ($PSBoundParameters.ContainsKey('NewPartMiB')) { [long]$NewPartMiB * 1MB } else { $unit }
$plan = [Collections.Generic.List[object]]::new()
$source = $file.OpenRead()
try {
    for ($offset=0L; $offset -lt $file.Length; $offset+=$unit) {
        $parent = [byte[]]::new([int][Math]::Min($unit,$file.Length-$offset))
        $source.ReadExactly($parent,0,$parent.Length)
        $sha = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($parent)).ToLowerInvariant()
        $size = if ($known.ContainsKey("sha256:$sha")) { $parent.Length } else { [int][Math]::Min([long]$parent.Length,$newPartLimit) }
        for ($start=0; $start -lt $parent.Length; $start+=$size) {
            $length = [Math]::Min($size,$parent.Length-$start)
            $plan.Add([pscustomobject]@{index=$plan.Count; offset=$offset+$start; size=$length})
        }
    }
} finally { $source.Dispose() }
$count = $plan.Count
if ($count -lt 1 -or $count -gt 128) { throw "The selected part size needs $count parts. Choose a larger NewPartMiB to stay within 128." }
$stop = [Threading.CancellationTokenSource]::new()
$parts = $plan | ForEach-Object -ThrottleLimit 4 -Parallel {
    $ErrorActionPreference = 'Stop'
    $stopSignal = $using:stop
    if ($stopSignal.IsCancellationRequested) { return }
    $i = $_.index
    $entry = $using:file
    $offset = $_.offset
    $bytes = [byte[]]::new($_.size)
    $source = [IO.File]::OpenRead($entry.FullName)
    try { $source.Position = $offset; $source.ReadExactly($bytes,0,$bytes.Length) } finally { $source.Dispose() }
    $sha = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant()
    $digest = 'sha256:'+$sha
    $existing = $using:known
    $remote = $existing[$digest]
    for ($attempt=1; !$remote -and $attempt -le 2; $attempt++) {
        $name = "ue59-part-$sha-" + [guid]::NewGuid().ToString('N').Substring(0,8)
        $url = "https://uploads.github.com/repos/$using:Repository/releases/$using:DraftReleaseId/assets?name=$name"
        try {
            $remote = Invoke-RestMethod -Uri $url -Headers $using:headers -Method Post -ContentType 'application/octet-stream' -Body $bytes -TimeoutSec 300
        } catch {
            $code = if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode } else { 0 }
            if ($attempt -eq 2 -or ($code -ne 0 -and $code -notin 408,429,500,502,503,504)) {
                $stopSignal.Cancel()
                Write-Warning "Part $i at byte $offset ($($bytes.Length) bytes) was not verified. HTTP $code, $($_.Exception.GetBaseException().GetType().Name)."
                return
            }
            Start-Sleep -Seconds 2
        }
    }
    if ($remote.state -ne 'uploaded' -or $remote.size -ne $bytes.Length -or $remote.digest -ne $digest) {
        throw "Private release part $i disagrees with the local bytes."
    }
    Write-Host ("Verified part {0}/{1}" -f ($i+1),$using:count)
    [pscustomobject]@{ index=$i; id=$remote.id; size=$bytes.Length; sha256=$sha }
}
$ordered = @($parts | Sort-Object index)
if ($ordered.Count -ne $count -or ($ordered.size | Measure-Object -Sum).Sum -ne $file.Length) { throw 'Incomplete upload. Rerun to reuse verified parts.' }
if ((Get-FileHash -LiteralPath $file.FullName).Hash -ine $ExpectedSha256) { throw 'Source archive changed during transfer.' }
$report = [ordered]@{ draftReleaseId=$DraftReleaseId; sha256=$ExpectedSha256.ToLowerInvariant(); bytes=$file.Length
    playtest_asset_id=[string]$ordered[0].id; additional_asset_ids=(@($ordered | Select-Object -Skip 1).id -join ','); parts=$ordered }
$receipt = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReceiptPath)
[IO.File]::WriteAllText($receipt,($report | ConvertTo-Json -Depth 5),[Text.UTF8Encoding]::new($false))
Write-Host "PLAYTEST_PARTS_VERIFIED receipt=$receipt"
