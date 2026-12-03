# Exercise a real previous release and its successor through their public Windows entry points.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$BaseArchive, [Parameter(Mandatory)][string]$Archive,
      [string]$EvidenceDirectory)
$ErrorActionPreference = 'Stop'
$work = Join-Path ([IO.Path]::GetTempPath()) ('RelayCapability-' + [guid]::NewGuid().ToString('N').Substring(0,10))
[void][IO.Directory]::CreateDirectory($work)
if (!$EvidenceDirectory) { $EvidenceDirectory = $work }
[void][IO.Directory]::CreateDirectory($EvidenceDirectory)
function Unpack-Verified($file,$folder) {
    $path = (Resolve-Path -LiteralPath $file).Path
    $hash = (Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant()
    $expected = ([IO.File]::ReadAllText($path + '.sha256').Trim() -split '\s+')[0]
    if ($expected -ne $hash) { throw "Archive hash mismatch: $path" }
    Expand-Archive -LiteralPath $path -DestinationPath $folder
    return $hash
}
function Invoke-RelayChecked($entry, [string[]]$Arguments) {
    $lines = @(& $entry @Arguments)
    if ($LASTEXITCODE) { throw "Relay exited $LASTEXITCODE at $($Arguments[0]): $($lines -join ' ')" }
    return $lines
}
$old = Join-Path $work 'previous'
$new = Join-Path $work 'next'
$before = Unpack-Verified $BaseArchive $old
$after = Unpack-Verified $Archive $new
$game = Join-Path $work 'Customized Game'
$null = Invoke-RelayChecked (Join-Path $old 'relay.cmd') @('create','-PrepareOnly','-Destination',$game)
$cmd = Join-Path $new 'relay.cmd'
$map = Join-Path $game 'Content/Maps/RelayStart.umap'
$material = Join-Path $game '.agents/skills/unreal-material/SKILL.md'
$helperRoot = Join-Path $game '.agents/skills/unreal-asset-reimport/scripts'
$candidateScripts = Join-Path $new 'skills/unreal-asset-reimport/scripts'
$expected = @{}
$original = @{}
foreach ($file in (Get-ChildItem -LiteralPath $candidateScripts -Filter '*.py' -File)) {
    $expected[$file.Name] = (Get-FileHash -LiteralPath $file.FullName).Hash
    $target = Join-Path $helperRoot $file.Name
    if (Test-Path -LiteralPath $target) { $original[$file.Name] = (Get-FileHash -LiteralPath $target).Hash }
}
$additions = @($expected.Keys | Where-Object { !$original.ContainsKey($_) })
if (!$additions.Count) { throw 'Select a previous release that lacks at least one candidate helper.' }
[IO.File]::AppendAllText($material, "`nUse the existing artist's material slots and painted metal finish.`n")
$mapHash = (Get-FileHash -LiteralPath $map).Hash
$materialHash = (Get-FileHash -LiteralPath $material).Hash
$plan = Invoke-RelayChecked $cmd @('plan-update','-Project',$game,'-Capability','asset-reimport')
foreach ($name in $additions) {
    if (!($plan -match ('PLAN add asset-reimport .+' + [regex]::Escape($name)))) { throw "Missing upgrade plan for $name." }
}
$null = Invoke-RelayChecked $cmd @('update','-Project',$game,'-Capability','asset-reimport')
foreach ($name in $expected.Keys) {
    if ((Get-FileHash -LiteralPath (Join-Path $helperRoot $name)).Hash -ne $expected[$name]) { throw "Installed helper differs: $name" }
}
$null = Invoke-RelayChecked $cmd @('rollback','-Project',$game)
foreach ($name in $additions) {
    if (Test-Path -LiteralPath (Join-Path $helperRoot $name)) { throw "Rollback left the new helper behind: $name" }
}
foreach ($name in $original.Keys) {
    if ((Get-FileHash -LiteralPath (Join-Path $helperRoot $name)).Hash -ne $original[$name]) { throw "Rollback changed the existing helper: $name" }
}
if ((Get-FileHash -LiteralPath $material).Hash -ne $materialHash -or (Get-FileHash -LiteralPath $map).Hash -ne $mapHash) {
    throw 'Selective update or rollback changed the existing customization or map.'
}
$null = Invoke-RelayChecked $cmd @('update','-Project',$game,'-Capability','asset-reimport')
& git -C $game lfs fsck
if ($LASTEXITCODE) { throw 'LFS integrity check failed.' }
foreach ($name in $expected.Keys) {
    if ((Get-FileHash -LiteralPath (Join-Path $helperRoot $name)).Hash -ne $expected[$name]) { throw "Reapplied helper differs: $name" }
}
$result = [ordered]@{status='passed';baseArchive=$before;candidateArchive=$after;capability='asset-reimport';addedHelpers=$additions;customizationSha256=$materialHash;mapSha256=$mapHash;rollback=$true;reapply=$true}
$report = Join-Path $EvidenceDirectory 'asset-upgrade.json'
[IO.File]::WriteAllText($report, ($result | ConvertTo-Json))
Write-Output "ASSET_UPGRADE_OK report=$report"
