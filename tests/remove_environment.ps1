$ErrorActionPreference = 'Stop'
$test = Join-Path ([IO.Path]::GetTempPath()) ('relay-remove-test-' + [guid]::NewGuid().ToString('N'))
$release = Join-Path $test 'release'
$project = Join-Path $test 'project'
$oldLocal = $env:LOCALAPPDATA
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
try {
    New-Item -ItemType Directory -Force -Path (Join-Path $release 'scripts'),(Join-Path $release 'offline'),(Join-Path $project '.playablerelay\runtime\tools'),(Join-Path $project '.playablerelay\memory'),(Join-Path $project '.git'),(Join-Path $test 'local') | Out-Null
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '..\scripts\remove-environment.ps1') -Destination (Join-Path $release 'scripts\remove-environment.ps1')
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot '..\offline\dev-mcp.lock.json') -Destination (Join-Path $release 'offline\dev-mcp.lock.json')
    $script = Join-Path $release 'scripts\remove-environment.ps1'
    $file = Join-Path $project '.playablerelay\runtime\tools\managed.txt'
    [IO.File]::WriteAllText($file,'generated')
    [IO.File]::WriteAllText((Join-Path $project '.playablerelay\memory\notes.txt'),'memory')
    [IO.File]::WriteAllText((Join-Path $project '.git\config'),'repo')
    [IO.File]::WriteAllText((Join-Path $project 'GameBrief.md'),'creator')
    $hash=(Get-FileHash -LiteralPath $file).Hash.ToLowerInvariant()
    $manifest = '{"files":{"tools/managed.txt":"' + $hash + '"}}'
    [IO.File]::WriteAllText((Join-Path $release 'release-manifest.json'),$manifest)
    [IO.File]::WriteAllText((Join-Path $project '.playablerelay\runtime\release-manifest.json'),$manifest)
    $env:LOCALAPPDATA = Join-Path $test 'local'
    function Invoke-Removal([string[]]$Extra) {
        $output = & $ps -NoProfile -ExecutionPolicy Bypass -File $script @Extra
        $code = $LASTEXITCODE
        return @{code=$code; data=($output | ConvertFrom-Json)}
    }
    $plan=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
    if ($plan.code -ne 0 -or $plan.data.status -ne 'planned' -or $plan.data.candidates.Count -ne 1) { throw "Plan failed: $($plan.data | ConvertTo-Json -Depth 10)" }
    $bad=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$project,'-PlanSha256',('0'*64))
    if ($bad.code -eq 0 -or !(Test-Path -LiteralPath $file)) { throw 'Digest mismatch did not preserve files.' }
    [IO.File]::WriteAllText($file,'changed')
    $stale=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$project,'-PlanSha256',$plan.data.planSha256)
    if ($stale.code -eq 0 -or !(Test-Path -LiteralPath $file)) { throw 'Changed content was not preserved.' }
    [IO.File]::WriteAllText($file,'generated')
    $outside = Join-Path $test 'outside'
    New-Item -ItemType Directory -Path $outside | Out-Null
    [IO.File]::WriteAllText((Join-Path $outside 'keep.txt'),'outside')
    $link = Join-Path $project '.playablerelay\runtime\linked'
    try { New-Item -ItemType Junction -Path $link -Target $outside -ErrorAction Stop | Out-Null }
    catch { Write-Output 'LINK_TEST_SKIPPED' }
    if ([IO.Directory]::Exists($link)) {
        $linkedPlan=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
        if ($linkedPlan.code -eq 0 -or !(Test-Path -LiteralPath (Join-Path $outside 'keep.txt'))) { throw 'Linked path was not rejected.' }
        [IO.Directory]::Delete($link,$false)
    }
    $plan=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
    $collision=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$project,'-PlanSha256',$plan.data.planSha256,'-ReportPath',$file)
    if ($collision.code -eq 0 -or [IO.File]::ReadAllText($file) -ne 'generated') { throw 'Report path collision did not preserve the managed file.' }
    $apply=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$project,'-PlanSha256',$plan.data.planSha256)
    if ($apply.code -ne 0 -or $apply.data.status -ne 'completed' -or $apply.data.deletedBytes -le 0 -or (Test-Path -LiteralPath $file)) { throw "Apply failed: $($apply.data | ConvertTo-Json -Depth 10)" }
    foreach ($keep in @('.git\config','.playablerelay\memory\notes.txt','GameBrief.md')) { if (!(Test-Path -LiteralPath (Join-Path $project $keep))) { throw "Lost user data: $keep" } }
    $cache=Join-Path $project '.playablerelay\mcp\python-packages'
    New-Item -ItemType Directory -Force -Path $cache | Out-Null
    [IO.File]::WriteAllText((Join-Path $cache 'module.py'),'generated dependency')
    $legacy=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
    if ($legacy.data.candidates.Count -ne 0) { throw 'Unrecorded legacy cache was offered for removal.' }
    $record=Invoke-Removal @('-Action','record-new-cache','-ProjectDirectory',$project,'-OwnedPath',$cache)
    if ($record.code -ne 0 -or $record.data.status -ne 'recorded') { throw 'Fresh cache record failed.' }
    New-Item -ItemType Directory -Path (Join-Path $cache '__pycache__') | Out-Null
    [IO.File]::WriteAllText((Join-Path $cache '__pycache__\module.pyc'),'generated later')
    [IO.File]::WriteAllText((Join-Path $cache 'creator.txt'),'preserve')
    $plan2=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
    if ($plan2.data.candidates.Count -ne 1) { throw 'Recorded cache not offered for removal.' }
    if (@($plan2.data.retained | Where-Object reason -eq 'unrecorded_or_changed_file').Count -ne 2) { throw 'Added files not identified for preservation.' }
    [IO.File]::WriteAllText((Join-Path $cache 'late.txt'),'late')
    $late=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$project,'-PlanSha256',$plan2.data.planSha256)
    if ($late.code -eq 0 -or !(Test-Path -LiteralPath (Join-Path $cache 'module.py'))) { throw 'Addition after planning did not invalidate the plan.' }
    Remove-Item -LiteralPath (Join-Path $cache 'late.txt')
    $plan2=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
    $busy=Start-Process -FilePath $ps -ArgumentList @('-NoProfile','-Command',('Start-Sleep -Seconds 20; # ' + $cache)) -WindowStyle Hidden -PassThru
    try {
        $busyPlan=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
        if ($busyPlan.data.candidates.Count -ne 0 -or @($busyPlan.data.retained | Where-Object reason -eq 'in_use').Count -ne 1) { throw 'Busy cache was not retained.' }
    } finally { Stop-Process -Id $busy.Id -ErrorAction SilentlyContinue }
    $apply2=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$project,'-PlanSha256',$plan2.data.planSha256)
    if ($apply2.code -ne 0 -or (Test-Path -LiteralPath (Join-Path $cache 'module.py')) -or !(Test-Path -LiteralPath (Join-Path $cache 'creator.txt')) -or !(Test-Path -LiteralPath (Join-Path $cache '__pycache__\module.pyc'))) { throw 'Recorded cache selective removal failed.' }
    $lock=Get-Content -Raw -LiteralPath (Join-Path $release 'offline\dev-mcp.lock.json') | ConvertFrom-Json
    $source=Join-Path $project ('.playablerelay\mcp\editor-' + $lock.editor.revision)
    New-Item -ItemType Directory -Force -Path $source | Out-Null
    [IO.File]::WriteAllText((Join-Path $source 'changed.txt'),'original')
    [IO.File]::WriteAllText((Join-Path $source 'clean.txt'),'generated')
    $null=Invoke-Removal @('-Action','record-new-cache','-ProjectDirectory',$project,'-OwnedPath',$source)
    [IO.File]::WriteAllText((Join-Path $source 'changed.txt'),'creator edit')
    $plan3=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$project)
    $apply3=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$project,'-PlanSha256',$plan3.data.planSha256)
    if ($apply3.code -ne 0 -or (Test-Path -LiteralPath (Join-Path $source 'clean.txt')) -or !(Test-Path -LiteralPath (Join-Path $source 'changed.txt')) -or !(Test-Path -LiteralPath (Join-Path $source '.relay-removal-ownership.json'))) { throw 'Changed managed file or ownership record was not preserved.' }
    $compiled=Join-Path $test 'compiled'
    $bound=Join-Path $compiled 'Source/RelaySeed'
    $uht=Join-Path $compiled 'Intermediate/Build/Win64/RelaySeedEditor'
    $products=Join-Path $compiled 'Intermediate/Build/Win64/x64/RelaySeedEditor/Development/UnrealEd'
    foreach ($dir in @($bound,$uht,$products,(Join-Path $compiled '.playablerelay'))) { [void][IO.Directory]::CreateDirectory($dir) }
    [IO.File]::WriteAllText((Join-Path $compiled 'RelaySeed.uproject'),'{}')
    [IO.File]::WriteAllText((Join-Path $compiled '.playablerelay/project.json'),(@{schema=1;id=[guid]::NewGuid().ToString('N')}|ConvertTo-Json))
    [IO.File]::WriteAllText((Join-Path $uht 'RelaySeedEditor.uhtmanifest'),(@{TargetName='RelaySeedEditor';Modules=@(@{Name='RelaySeed';BaseDirectory=$bound})}|ConvertTo-Json -Depth 4))
    [IO.File]::WriteAllText((Join-Path $compiled '.gitignore'),"Intermediate/")
    foreach ($name in 'generated.pch','tracked.obj','note.txt') { [IO.File]::WriteAllText((Join-Path $products $name),'fixture') }
    & git -C $compiled init --quiet
    if ($LASTEXITCODE) { throw 'Failed to initialize compiler fixture repository.' }
    & git -C $compiled add -f -- 'Intermediate/Build/Win64/x64/RelaySeedEditor/Development/UnrealEd/tracked.obj'
    if ($LASTEXITCODE) { throw 'Failed to mark the tracked fixture.' }
    $compiledPlan=Invoke-Removal @('-Action','plan-remove-environment','-ProjectDirectory',$compiled)
    if ($compiledPlan.data.plannedBytes -ne 7 -or $compiledPlan.data.candidates[0].kind -ne 'ignored_compiler_output') { throw 'Compiler plan did not identify only the ignored precompiled header.' }
    $compiledResult=Invoke-Removal @('-Action','remove-environment','-ProjectDirectory',$compiled,'-PlanSha256',$compiledPlan.data.planSha256)
    if ($compiledResult.data.deletedBytes -ne 7 -or (Test-Path (Join-Path $products 'generated.pch'))) { throw 'Ignored precompiled header was not removed.' }
    foreach ($name in 'tracked.obj','note.txt') { if (!(Test-Path (Join-Path $products $name))) { throw "Lost preserved file $name." } }
    Write-Output 'REMOVE_ENVIRONMENT_OK'
} finally {
    $env:LOCALAPPDATA = $oldLocal
    if ([IO.Directory]::Exists($test) -and [IO.Path]::GetDirectoryName($test).TrimEnd('\') -eq [IO.Path]::GetTempPath().TrimEnd('\')) { Remove-Item -LiteralPath $test -Force -Recurse }
}
exit 0
