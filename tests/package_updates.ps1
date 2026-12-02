# Run with a freshly built ZIP. No package manager, editor, or network needed.
[CmdletBinding()]
param([Parameter(Mandatory)] [string]$Archive)
$ErrorActionPreference = 'Stop'
$scratchBase = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$scratch = Join-Path $scratchBase ('PlayableRelayUpdateTest-' + [guid]::NewGuid().ToString('N'))
$pkg = Join-Path $scratch 'release'
$project = Join-Path $scratch 'project'
[IO.Directory]::CreateDirectory($project) | Out-Null

function Assert-RelayTest($Ok, $Message) {
    if (!$Ok) { throw "FAIL: $Message" }
}
function Expect-RelayFailure([scriptblock]$Run, $Match) {
    try { & $Run | Out-Null } catch {
        if ($_.Exception.Message -like $Match) { return }
        throw
    }
    throw "Expected failure: $Match"
}

try {
    Expand-Archive -LiteralPath $Archive -DestinationPath $pkg
    . (Join-Path $pkg 'scripts/package.ps1')
    $manifestPath = Join-Path $pkg 'release-manifest.json'
    $first = Test-RelayPackage $pkg
    $savedManifest = [IO.File]::ReadAllBytes($manifestPath)
    [IO.File]::Delete($manifestPath)
    Expect-RelayFailure { Test-RelayPackage $pkg } '*Missing offline file: release-manifest.json*'
    [IO.File]::WriteAllBytes($manifestPath, $savedManifest)
    $seedPath = Join-Path $pkg 'seed/Content/Maps/RelayStart.umap'
    $savedMap = [IO.File]::ReadAllBytes($seedPath)
    [IO.File]::WriteAllText($seedPath, 'version https://git-lfs.github.com/spec/v1')
    Expect-RelayFailure { Test-RelayPackage $pkg } '*Invalid UE package*git lfs pull*'
    [IO.File]::WriteAllBytes($seedPath, $savedMap)
    $rules = Join-Path $project 'AGENTS.md'
    $asset = Join-Path $project 'handmade.umap'
    [IO.File]::WriteAllText($rules, 'my rules')
    [IO.File]::WriteAllBytes($asset, [byte[]](1,2,3))
    $assetHash = Get-RelayFileDigest $asset
    $targetSkill = Join-Path $project '.playablerelay/skills/playablerelay-deploy/SKILL.md'
    $targetTool = Join-Path $project '.playablerelay/offline/check_runtime.py'
    $sourceTool = Join-Path $pkg 'offline/check_runtime.py'
    $sourceSkill = Join-Path $pkg 'skills/playablerelay-deploy/SKILL.md'
    $originalTool = [IO.File]::ReadAllBytes($sourceTool)
    [IO.File]::Delete($sourceTool)
    Expect-RelayFailure { Install-RelayCapabilities $pkg $project } '*Missing offline file: offline/check_runtime.py*'
    Assert-RelayTest (!(Test-Path -LiteralPath (Join-Path $project '.playablerelay'))) 'no project write before verification'
    [IO.File]::WriteAllText($sourceTool, 'bad checksum')
    Expect-RelayFailure { Install-RelayCapabilities $pkg $project } '*SHA256 mismatch: offline/check_runtime.py*'
    [IO.File]::WriteAllBytes($sourceTool, $originalTool)
    $plan = @(Get-RelayUpdatePlan $pkg $project)
    $managedSources = @((Get-RelayCapabilityMap).Values | ForEach-Object { $_ })
    Assert-RelayTest (@(Compare-Object $managedSources @($plan.Source)).Count -eq 0 -and
        @($plan | Where-Object Status -ne 'add').Count -eq 0) 'first plan includes every managed file exactly once'
    $assetScripts = @(Get-ChildItem (Join-Path $pkg 'skills/unreal-asset-reimport/scripts') -Filter '*.py' -File)
    foreach ($file in $assetScripts) {
        $source = 'skills/unreal-asset-reimport/scripts/' + $file.Name
        Assert-RelayTest (@($plan | Where-Object { $_.Capability -eq 'asset-reimport' -and $_.Source -eq $source }).Count -eq 1) "independent reimport capability includes $source"
    }
    Install-RelayCapabilities $pkg $project 'offline-tools' | Out-Null
    Assert-RelayTest (!(Test-Path -LiteralPath $targetSkill)) 'selective installation'
    Install-RelayCapabilities $pkg $project 'deploy-skill' | Out-Null
    $v1Tool = Get-RelayFileDigest $targetTool
    $v1Skill = Get-RelayFileDigest $targetSkill
    # Use a second version with two changed capabilities.
    [IO.File]::AppendAllText($sourceTool, ([Environment]::NewLine + '# v2'))
    [IO.File]::AppendAllText($sourceSkill, ([Environment]::NewLine + 'v2'))
    $first.version += '.test2'
    $first.files.'offline/check_runtime.py' = Get-RelayFileDigest $sourceTool
    $first.files.'skills/playablerelay-deploy/SKILL.md' = Get-RelayFileDigest $sourceSkill
    Write-RelayJson $manifestPath $first
    [IO.File]::AppendAllText($targetSkill, ' my local customization')
    Expect-RelayFailure { Install-RelayCapabilities $pkg $project } '*Local customization conflict*SKILL.md*'
    Assert-RelayTest ((Get-RelayFileDigest $targetTool) -eq $v1Tool) 'conflict protects entire selection'
    Install-RelayCapabilities $pkg $project 'offline-tools' | Out-Null
    Assert-RelayTest ([IO.File]::ReadAllText($targetSkill).EndsWith(' my local customization')) 'unselected customization retained'
    Install-RelayCapabilities $pkg $project 'offline-tools' | Out-Null
    Undo-RelayUpdate $project | Out-Null
    Assert-RelayTest ((Get-RelayFileDigest $targetTool) -eq $v1Tool) 'repeat install preserves rollback point'
    [IO.File]::Copy((Get-RelayBlobPath $project $v1Skill), $targetSkill, $true)
    # Interrupt immediately after the first real atomic file replacement.
    $realWriter = (Get-Item -Path function:Set-RelayAtomicFile).ScriptBlock
    function Set-RelayAtomicFile($Target, [scriptblock]$WriteTemp) {
        & $realWriter $Target $WriteTemp
        if ($Target -eq $targetSkill) { throw 'simulated power interruption' }
    }
    Expect-RelayFailure { Install-RelayCapabilities $pkg $project } '*simulated power interruption*'
    Set-Item -Path function:Set-RelayAtomicFile -Value $realWriter
    $pending = Join-Path $project '.playablerelay/state/pending.json'
    Assert-RelayTest ([IO.File]::Exists($pending)) 'partial update leaves journal'
    Assert-RelayTest ((Get-RelayFileDigest $targetSkill) -ne $v1Skill -and (Get-RelayFileDigest $targetTool) -eq $v1Tool) 'only first write landed'
    Install-RelayCapabilities $pkg $project | Out-Null
    Assert-RelayTest (![IO.File]::Exists($pending) -and (Get-RelayFileDigest $targetTool) -ne $v1Tool) 'resume finishes remaining writes'
    # Simulate a Windows project that applies core.autocrlf to its ordinary text files.
    $clone = Join-Path $scratch 'restored'
    & git -C $project init -q
    if ($LASTEXITCODE) { throw 'git init failed' }
    & git -C $project -c core.autocrlf=true add -- .
    if ($LASTEXITCODE) { throw 'git add failed' }
    & git -C $project -c user.name=RelayTest -c user.email=relay@test.invalid -c commit.gpgSign=false commit -qm 'test save'
    if ($LASTEXITCODE) { throw 'git commit failed' }
    & git -c core.autocrlf=true clone -q --no-local -- $project $clone
    if ($LASTEXITCODE) { throw 'git clone failed' }
    $clonePlan = @(Get-RelayUpdatePlan $pkg $clone | Where-Object Status -ne 'current')
    Assert-RelayTest ($clonePlan.Count -eq 0) 'clone preserves managed bytes'
    Undo-RelayUpdate $clone | Out-Null
    Assert-RelayTest ((Get-RelayFileDigest (Join-Path $clone '.playablerelay/offline/check_runtime.py')) -eq $v1Tool) 'clone rollback verifies blob hashes'
    [IO.File]::AppendAllText($targetTool, 'local change')
    Expect-RelayFailure { Undo-RelayUpdate $project } '*Local customization conflict*'
    [IO.File]::Copy($sourceTool, $targetTool, $true)
    Undo-RelayUpdate $project | Out-Null
    Assert-RelayTest ((Get-RelayFileDigest $targetSkill) -eq $v1Skill -and (Get-RelayFileDigest $targetTool) -eq $v1Tool) 'rollback restores both exact versions'
    Assert-RelayTest ((Get-RelayFileDigest $asset) -eq $assetHash -and [IO.File]::ReadAllText($rules) -eq 'my rules') 'user assets and rules retained'
    $fresh = Join-Path $scratch 'fresh'
    [IO.Directory]::CreateDirectory($fresh) | Out-Null
    Install-RelayCapabilities $pkg $fresh 'deploy-skill' | Out-Null
    Undo-RelayUpdate $fresh | Out-Null
    Assert-RelayTest (!(Test-Path -LiteralPath (Join-Path $fresh '.playablerelay/skills/playablerelay-deploy/SKILL.md'))) 'first install can roll back to no deployed capabilities'
    $damagedCache = Get-RelayBlobPath $fresh $first.files.'skills/playablerelay-deploy/SKILL.md'
    [IO.File]::WriteAllText($damagedCache, 'damaged cache')
    Install-RelayCapabilities $pkg $fresh 'deploy-skill' | Out-Null
    Assert-RelayTest ((Get-RelayFileDigest $damagedCache) -eq $first.files.'skills/playablerelay-deploy/SKILL.md') 'verified source repairs cached blob'
    Write-Output 'PASS package: verified inputs, selective update, customization conflict, interrupted transaction, resume and rollback'
} finally {
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($scratch)) -eq $scratchBase.TrimEnd('\') -and
        [IO.Path]::GetFileName($scratch) -like 'PlayableRelayUpdateTest-*') {
        Remove-Item -LiteralPath $scratch -Recurse -Force
    }
}
