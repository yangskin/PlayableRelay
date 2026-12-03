# Run the packaged B01 entry point in an isolated real UE 5.9 project.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Archive, [string]$EngineRoot)
$ErrorActionPreference = 'Stop'
$zip = (Get-Item -LiteralPath $Archive).FullName
$expected = (Get-Content -Raw -LiteralPath ($zip + '.sha256')).Trim().Split(' ')[0]
if ((Get-FileHash -LiteralPath $zip).Hash -ine $expected) { throw 'Bad release digest.' }
$work = [IO.Path]::Combine([IO.Path]::GetTempPath(),('RelayObjectLookup-' + [guid]::NewGuid().ToString('N').Substring(0,12)))
for ($parent=[IO.Directory]::GetParent($work); $parent; $parent=$parent.Parent) {
    foreach ($marker in '.git','.svn','.p4config','p4config.txt') {
        if (Test-Path -LiteralPath (Join-Path $parent.FullName $marker)) { throw "Choose an unversioned temp directory: $parent" }
    }
}
$release = Join-Path $work 'release'
$project = Join-Path $work 'Game with spaces'
$reports = Join-Path $work 'reports'
Expand-Archive -LiteralPath $zip -DestinationPath $release
$cmd = Join-Path $release 'relay.cmd'
$engine = if ($EngineRoot) { @('-EngineRoot',$EngineRoot) } else { @() }
function Find-ObjectInSeed([string]$Name, [string]$ExpectedStatus, [int]$Count) {
    $lines = & $cmd find-object -Project $project -Name $Name -Map '/Game/Maps/RelayStart' -ReportDir $reports @engine
    $marker = @($lines | Where-Object { $_ -like 'OBJECT_LOOKUP *' })
    if ($LASTEXITCODE -or $marker.Count -ne 1 -or $marker[0] -notmatch ' report=(.+)$') { throw "Lookup failed: $lines" }
    $data = [IO.File]::ReadAllText($Matches[1]) | ConvertFrom-Json
    if ($data.status -ne $ExpectedStatus -or @($data.matches).Count -ne $Count -or $data.map -ne '/Game/Maps/RelayStart') {
        throw "Unexpected result for $Name in $($Matches[1])"
    }
    return $data
}
& $cmd create -PrepareOnly -Destination $project
if ($LASTEXITCODE) { throw 'Seed creation failed.' }
& $cmd build -Project $project @engine
if ($LASTEXITCODE) { throw 'Editor target build failed.' }
$namesFile = Join-Path $project 'Design/ObjectNames.json'
$original = [IO.File]::ReadAllBytes($namesFile)
$names = [IO.File]::ReadAllText($namesFile) | ConvertFrom-Json
$cube = Find-ObjectInSeed $names.objects[0].aliases[0] 'found' 1
$actor = $cube.matches[0]
if ($actor.label -cne 'RelayCube' -or $actor.level -ne $cube.map -or $actor.meshes -notcontains '/Engine/BasicShapes/Cube.Cube' -or
    $actor.positionCm.Count -ne 3 -or $actor.materials.Count -lt 1) { throw 'Incomplete live instance/asset information.' }
try {
    foreach ($entry in $names.objects) { $entry.aliases += 'Shared test name' }
    [IO.File]::WriteAllText($namesFile,($names | ConvertTo-Json -Depth 5))
    $ambiguous = Find-ObjectInSeed 'Shared test name' 'ambiguous' 2
    if (($ambiguous.matches.instance | Select-Object -Unique).Count -ne 2) { throw 'Distinct candidates required.' }
} finally { [IO.File]::WriteAllBytes($namesFile,$original) }
$null = Find-ObjectInSeed 'Absent object' 'missing' 0
$same = Find-ObjectInSeed $actor.instance 'found' 1
if ($same.matches[0].instance -cne $actor.instance) { throw 'Could not disambiguate using the selected instance path.' }
$changed = & git.exe -C $project status --porcelain
if ($LASTEXITCODE -or $changed) { throw "Lookup modified project files: $changed" }
Write-Output "OBJECT_LOOKUP_OK release=$expected reports=$reports"
