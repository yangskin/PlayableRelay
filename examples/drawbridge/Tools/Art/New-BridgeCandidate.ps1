# Windows PowerShell 5.1. All actions are local and preserve existing candidates.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('placeholder','existing','generated')][string]$Action,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [string]$BlenderExe,
    [string]$Brief,
    [string]$ReferenceImage,
    [string]$ExistingDirectory
)
$ErrorActionPreference = 'Stop'
function Check-NoLinks([string]$path) {
    $full = [IO.Path]::GetFullPath($path)
    $root = [IO.Path]::GetPathRoot($full)
    $current = $root
    foreach ($part in $full.Substring($root.Length).Split(@('\','/'),[StringSplitOptions]::RemoveEmptyEntries)) {
        $current = Join-Path $current $part
        $item = Get-Item -LiteralPath $current -Force -ErrorAction SilentlyContinue
        if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Linked path requires inspection: $current" }
    }
    return $full
}
try {
    $target = Check-NoLinks $OutputDirectory
    if (Test-Path -LiteralPath $target) { throw 'OutputDirectory already exists; choose a new candidate directory.' }
    if ($Action -eq 'existing') {
        if (!$ExistingDirectory -or $ReferenceImage -or $Brief) { throw 'existing requires ExistingDirectory only.' }
        $existing = Check-NoLinks $ExistingDirectory
        if (!(Test-Path -LiteralPath (Join-Path $existing 'Drawbridge_Source.blend') -PathType Leaf)) { throw 'ExistingDirectory lacks Drawbridge_Source.blend.' }
    } else {
        if ($ExistingDirectory) { throw 'ExistingDirectory is only valid for existing.' }
        if (!$BlenderExe -or !(Test-Path -LiteralPath $BlenderExe -PathType Leaf)) { throw 'Supply an installed BlenderExe.' }
        if ($Action -eq 'placeholder' -and ($Brief -or $ReferenceImage)) { throw 'placeholder takes no brief or reference image.' }
        if ($Action -eq 'generated' -and !$Brief -and !$ReferenceImage) { throw 'generated needs a supported description or a local reference image.' }
        if ($Brief -and $Brief.Length -gt 500) { throw 'Brief must contain at most 500 characters.' }
        if ($ReferenceImage) {
            $ReferenceImage = Check-NoLinks $ReferenceImage
            $image = Get-Item -LiteralPath $ReferenceImage -ErrorAction Stop
            if ($image.PSIsContainer -or $image.Length -gt 100MB -or $image.Extension.ToLowerInvariant() -notin '.png','.jpg','.jpeg') { throw 'ReferenceImage must be a local PNG or JPEG no larger than 100 MB.' }
        }
    }
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    if ($Action -eq 'existing') {
        $allowed = @('Drawbridge_Source.blend','source-manifest.json','Exports/deck-v1.glb','Exports/deck-v2.glb',
            'Exports/deck-v1-static.fbx','Exports/deck-v2-static.fbx','Exports/deck-v1-skeletal.fbx',
            'Exports/deck-v2-skeletal.fbx','Exports/deck-action.fbx','Exports/deck-action-v2.fbx')
        foreach ($relative in $allowed) {
            $from = Check-NoLinks (Join-Path $existing $relative)
            if (!(Test-Path -LiteralPath $from -PathType Leaf)) { throw "Existing candidate lacks required file: $relative" }
            $to = Join-Path $target $relative
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to)) | Out-Null
            [IO.File]::Copy($from,$to)
        }
        $origin = (Get-FileHash -LiteralPath (Join-Path $existing 'Drawbridge_Source.blend') -Algorithm SHA256).Hash.ToLowerInvariant()
    } else {
        $config = [ordered]@{action=$Action;brief=$Brief;reference_image=$ReferenceImage}
        $configPath = Join-Path $target 'candidate-input.local.json'
        [IO.File]::WriteAllText($configPath,($config | ConvertTo-Json),(New-Object Text.UTF8Encoding($false)))
        $env:RELAY_BRIDGE_CANDIDATE_CONFIG = $configPath
        try {
            & $BlenderExe -b --factory-startup -t 2 --python-exit-code 1 --python (Join-Path $PSScriptRoot 'make_bridge.py') -- $target | Out-Host
            if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath (Join-Path $target 'Drawbridge_Source.blend'))) { throw 'Blender candidate generation failed; inspect the preserved output directory.' }
        } finally { Remove-Item Env:RELAY_BRIDGE_CANDIDATE_CONFIG -ErrorAction SilentlyContinue }
        $origin = $null
    }
    $summary = [ordered]@{schema=1;action=$Action;status='created';network='none';source='Drawbridge_Source.blend';
        sourceSha256=(Get-FileHash -LiteralPath (Join-Path $target 'Drawbridge_Source.blend') -Algorithm SHA256).Hash.ToLowerInvariant();
        existingSourceSha256=$origin;referenceSha256=$(if ($ReferenceImage) {(Get-FileHash -LiteralPath $ReferenceImage -Algorithm SHA256).Hash.ToLowerInvariant()} else {$null})}
    [IO.File]::WriteAllText((Join-Path $target 'candidate-result.json'),($summary | ConvertTo-Json),(New-Object Text.UTF8Encoding($false)))
    Write-Output "BRIDGE_CANDIDATE_READY action=$Action directory=$target sourceSha256=$($summary.sourceSha256)"
} catch { [Console]::Error.WriteLine('BRIDGE_CANDIDATE_ERROR: ' + $_.Exception.Message); exit 1 }
