# Shared ZIP validation for the independent init Skill. Windows PowerShell 5.1.
function Expand-RelayVerifiedInitSkill {
    param(
        [Parameter(Mandatory)][string]$SkillArchive,
        [Parameter(Mandatory)][string]$ExpectedSha256,
        [Parameter(Mandatory)][string]$Destination
    )
    if ($ExpectedSha256 -notmatch '^[a-fA-F0-9]{64}$') { throw 'ExpectedSha256 must be a SHA-256 hex digest.' }
    $zip=(Get-Item -LiteralPath $SkillArchive -ErrorAction Stop).FullName
    $hash=(Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
    if ($hash -ine $ExpectedSha256) { throw 'Skill archive SHA-256 mismatch.' }
    if (Test-Path -LiteralPath $Destination) { throw 'Extraction destination already exists.' }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $dest=[IO.Path]::GetFullPath($Destination)
    $prefix=$dest.TrimEnd('\','/')+'\'
    $seen=New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    $archive=[IO.Compression.ZipFile]::OpenRead($zip)
    try {
        foreach($member in $archive.Entries) {
            $name=$member.FullName.Replace('/','\')
            if (!$name -or $name.StartsWith('\') -or $name -match '(^|\\)\.\.?($|\\)' -or $name -match '[:*?"<>|]') { throw "Unsafe ZIP member: $name" }
            if ($name -notmatch '^playablerelay-init(\\|$)') { throw "Unexpected Skill ZIP root: $name" }
            $full=[IO.Path]::GetFullPath((Join-Path $dest $name))
            if (!$full.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) { throw "ZIP member escapes destination: $name" }
            if (!$seen.Add($full)) { throw "Duplicate ZIP member: $name" }
            $mode=($member.ExternalAttributes -shr 16) -band 0xF000
            if ($mode -eq 0xA000) { throw "ZIP symbolic link is not allowed: $name" }
        }
    } finally { $archive.Dispose() }
    Expand-Archive -LiteralPath $zip -DestinationPath $dest
    $skill=Join-Path $dest 'playablerelay-init'
    $entry=Join-Path $skill 'scripts/initialize.ps1'
    $relay=Join-Path $skill 'assets/runtime/relay.cmd'
    if (!(Test-Path -LiteralPath (Join-Path $skill 'SKILL.md') -PathType Leaf) -or
        !(Test-Path -LiteralPath $entry -PathType Leaf) -or !(Test-Path -LiteralPath $relay -PathType Leaf)) {
        throw 'Skill ZIP is missing its instructions, initialization entry or runtime.'
    }
    return [pscustomobject]@{Sha256=$hash; Skill=$skill; Entry=$entry; Relay=$relay; Destination=$dest}
}
