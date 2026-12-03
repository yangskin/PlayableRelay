# Compare installed Epic template packages with a game's saved files. No editor or writes.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$EngineRoot,
    [Parameter(Mandatory)][string]$Project
)
$ErrorActionPreference = 'Stop'
try {
    $descriptor = Get-Item -LiteralPath $Project
    if ($descriptor.Extension -ine '.uproject') { throw 'Expected a .uproject file.' }
    $version = Get-Content -LiteralPath (Join-Path $EngineRoot 'Engine/Build/Build.version') -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($version.MajorVersion -ne 5 -or $version.MinorVersion -ne 9) { throw 'Expected the UE 5.9 installation used to build this project.' }
    $content = Join-Path $descriptor.DirectoryName 'Content/Variant_Platforming'
    $families = [ordered]@{
        blueprint = 'Templates/TemplateResources/Standard/Variant_Platforming/Content'
        cpp = 'Templates/TP_ThirdPerson/Content/Variant_Platforming'
    }
    $files = @('Lvl_Platforming.umap','Blueprints/BP_PlatformingCharacter.uasset','Blueprints/BP_PlatformingGameMode.uasset')
    $matches = @()
    foreach ($name in $files) {
        $dest = Join-Path $content $name
        $projectHash = $null
        if (Test-Path -LiteralPath $dest -PathType Leaf) { $projectHash = (Get-FileHash -LiteralPath $dest).Hash.ToLowerInvariant() }
        $sources = [ordered]@{}
        $same = @()
        foreach ($family in $families.Keys) {
            $src = Join-Path (Join-Path $EngineRoot $families[$family]) $name
            if (Test-Path -LiteralPath $src -PathType Leaf) {
                $sources[$family] = (Get-FileHash -LiteralPath $src).Hash.ToLowerInvariant()
                if ($projectHash -eq $sources[$family]) { $same += $family }
            }
        }
        $matches += [ordered]@{file=$name; projectSha256=$projectHash; installedSha256=$sources; matches=$same}
    }
    $complete = @($families.Keys | Where-Object {
        $family = $_
        @($matches | Where-Object { $family -in $_.matches }).Count -eq $files.Count
    })
    $status = if ($complete.Count) { 'matching_files' } else { 'no_exact_baseline' }
    [ordered]@{schema=1; status=$status; changelist=$version.Changelist; families=$complete; files=$matches;
        scope='Installed and on-disk asset bytes only. Check the loaded map and possessed pawn in the same PIE session.'
        recovery='For a renamed or edited asset, inspect the original Git/LFS revision and the runtime asset reference.'} | ConvertTo-Json -Depth 6
    if (!$complete.Count) { exit 2 }
} catch {
    [ordered]@{schema=1; status='failed'; errorCode='template_origin_inputs'; detail=$_.Exception.Message;
        recovery='Pass the project descriptor and the matching local UE 5.9 engine root.'} | ConvertTo-Json
    exit 1
}
exit 0
