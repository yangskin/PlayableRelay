[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Archive)
$ErrorActionPreference = 'Stop'
$archivePath = (Resolve-Path -LiteralPath $Archive).Path
$base = Join-Path ([IO.Path]::GetTempPath()) ('playablerelay-project-api-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($base)
Expand-Archive -LiteralPath $archivePath -DestinationPath (Join-Path $base 'skill')
$skill = Join-Path $base 'skill/playablerelay-init'
$entry = Join-Path $skill 'scripts/initialize.ps1'
$project = Join-Path $base 'Game'
$sdd = Join-Path $base 'Specifications'
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$results = New-Object System.Collections.ArrayList
function Assert-That($condition, [string]$message) { if (!$condition) { throw $message } }
function Invoke-Api([string]$label, [string]$action, [string]$target, [string]$space, [string]$example) {
    $report = Join-Path $base ($label + '.json')
    $extra = @()
    if ($example) {
        $extra = @('-Example',$example)
        if ($label -ne 'creator-sample') { $extra += '-ValidationFixture' }
    }
    $output = @(& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action $action -ProjectDirectory $target -SddSpace $space -ReportPath $report @extra 2>&1)
    $code = $LASTEXITCODE
    Assert-That (Test-Path -LiteralPath $report) "$label produced no JSON report: $output"
    $json = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
    [void]$results.Add([ordered]@{case=$label; exitCode=$code; report=$json; output=($output -join "`n")})
    return [pscustomobject]@{code=$code; json=$json}
}
try {
    Assert-That (Test-Path -LiteralPath (Join-Path $skill 'SKILL.md')) 'Missing packaged skill instructions.'
    Assert-That (Test-Path -LiteralPath (Join-Path $skill 'assets/runtime/docs/project-api.md') -PathType Leaf) 'Missing packaged project API documentation.'
    $plan = Invoke-Api 'plan' 'plan-project' $project $sdd
    Assert-That ($plan.code -eq 0 -and $plan.json.status -eq 'planned' -and $plan.json.nextAction -eq 'provision-project') 'Plan does not direct provisioning.'
    Assert-That ($plan.json.projectDirectory -eq $project -and $plan.json.sddSpace -eq $sdd -and $plan.json.sddMode -eq 'directory') 'Plan changed the confirmed locations.'
    Assert-That (!(Test-Path -LiteralPath $project) -and !(Test-Path -LiteralPath $sdd)) 'Planning changed the confirmed locations.'
    Assert-That ($plan.json.example -eq 'none') 'Generic plan unexpectedly selected a game.'
    $premature = Invoke-Api 'creator-sample' 'plan-project' $project $sdd 'snake-3d'
    Assert-That ($premature.code -ne 0 -and $premature.json.error -match 'neutral environment') 'Creator onboarding selected a game before design review.'
    $snake = Invoke-Api 'snake-plan' 'plan-project' $project $sdd 'snake-3d'
    Assert-That ($snake.code -eq 0 -and $snake.json.example -eq 'snake-3d') 'Snake plan lost the requested game.'
    $bridge = Invoke-Api 'bridge-plan' 'plan-project' $project $sdd 'drawbridge'
    Assert-That ($bridge.code -eq 0 -and $bridge.json.example -eq 'drawbridge') 'Drawbridge plan lost the requested game.'
    $root = [IO.Path]::GetPathRoot($base).Replace('\','/')
    $invalid = Invoke-Api 'volume-root' 'plan-project' $root $sdd
    Assert-That ($invalid.code -ne 0 -and $invalid.json.status -eq 'failed' -and $invalid.json.stage -eq 'inputs') 'Volume root was not rejected.'
    $existing = Join-Path $base 'Existing'
    [void][IO.Directory]::CreateDirectory($existing)
    $file = Join-Path $existing 'user.txt'
    [IO.File]::WriteAllText($file, 'creator content')
    $before = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
    $protected = Invoke-Api 'existing-files' 'plan-project' $existing $sdd
    Assert-That ($protected.code -ne 0 -and $protected.json.error -match 'inspect and attach') 'Existing project was not rejected with a recovery path.'
    Assert-That ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $before -and @(Get-ChildItem -LiteralPath $existing -Force).Count -eq 1) 'Existing user files changed.'
    Assert-That ($protected.json.problem.code -eq 'project_directory_in_use' -and !$protected.json.problem.retryable) 'Existing directory needs an actionable non-retryable error.'
    $missing = Invoke-Api 'verify-before-provision' 'verify-project' $project $sdd
    Assert-That ($missing.code -ne 0 -and $missing.json.status -eq 'failed' -and $missing.json.error -match 'provision-project' -and $missing.json.nextAction -eq 'provision-project') 'Missing project does not explain how to proceed.'
    $hasher = [Security.Cryptography.SHA256]::Create()
    try { $key = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($project.ToUpperInvariant()))).Replace('-','') } finally { $hasher.Dispose() }
    $mutex = [Threading.Mutex]::new($false, ('Local\PlayableRelay-Project-' + $key))
    try {
        Assert-That ($mutex.WaitOne(0)) 'Could not set up concurrent-operation fixture.'
        $locked = Invoke-Api 'interrupted-concurrent' 'provision-project' $project $sdd
        Assert-That ($locked.code -ne 0 -and $locked.json.status -eq 'failed' -and $locked.json.nextAction -eq 'provision-project' -and $locked.json.error -match 'Another project operation') 'Concurrent operation did not provide a retry action.'
        Assert-That ($locked.json.problem.code -eq 'project_busy' -and $locked.json.problem.retryable) 'A busy project should permit a later retry.'
    } finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
    $retry = Invoke-Api 'retry-plan' 'plan-project' $project $sdd
    Assert-That ($retry.code -eq 0 -and $retry.json.status -eq 'planned') 'Plan failed after lock release.'
    $summary = [ordered]@{archive=$archivePath; archiveSha256=(Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash; dialogue=@('User requests a clickable game with replay.','Agent asks for project and local SDD locations.','User confirms temporary Game and Specifications directories.'); cases=@($results); notes=@('The concurrent-operation failure reports nextAction=provision-project; retry after the other operation ends.','No system or UE provisioning was invoked; engine-required and restart-required outcomes were not exercised.')}
    $summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $base 'evidence.json') -Encoding UTF8
    Write-Host "PROJECT_API_PASSED evidence=$base\evidence.json"
} catch {
    $results | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $base 'partial-evidence.json') -Encoding UTF8
    Write-Error "Project API regression failed. Evidence: $base. $($_.Exception.Message)"
    exit 1
}
