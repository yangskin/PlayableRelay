[CmdletBinding()]
param([Parameter(Mandatory)][string]$VerifyReport,[Parameter(Mandatory)][string]$EvidenceDirectory)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$root=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
[void][IO.Directory]::CreateDirectory($root)
$attempt=Join-Path $root ('restore-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($attempt)
$clone=Join-Path ([IO.Path]::GetTempPath()) ('relay-clone-'+[guid]::NewGuid().ToString('N'))
$summary=[ordered]@{status='failed';commit=$null;mapSha256=$null;byteLength=$null;skills=@();evidence=$attempt;cloneDirectory=$clone}
$code=1
$oldPath=$env:Path
$oldModules=$env:PSModulePath
$env:PSModulePath=(Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/Modules')
$oldSmudge=$env:GIT_LFS_SKIP_SMUDGE
$oldPrompt=$env:GIT_TERMINAL_PROMPT
$oldInteractive=$env:GCM_INTERACTIVE
try {
    $inputReport=Get-Content -LiteralPath $VerifyReport -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($inputReport.schema -ne 1 -or $inputReport.action -ne 'verify-project' -or $inputReport.checks.gitService -ne 'passed' -or $inputReport.checks.project -ne 'passed') { throw 'VerifyReport must be a verify-project report with passed project and gitService checks.' }
    if ($inputReport.gitRevision -notmatch '^[0-9a-f]{40}$') { throw 'VerifyReport has no valid Git commit.' }
    $project=(Get-Item -LiteralPath $inputReport.projectDirectory -ErrorAction Stop).FullName
    $runtime=Join-Path $project '.playablerelay/runtime'
    $relay=Join-Path $runtime 'relay.cmd'
    if (!(Test-Path -LiteralPath $relay -PathType Leaf)) { throw 'Project runtime is missing.' }
    $ErrorActionPreference='Continue'
    $lines=@(& $relay verify 2>&1 | ForEach-Object { "$_" }); $result=$LASTEXITCODE
    $ErrorActionPreference='Stop'
    [IO.File]::WriteAllLines((Join-Path $attempt 'source-runtime-verify.log'),[string[]]$lines)
    if ($result) { throw 'Project runtime verification failed; see source-runtime-verify.log.' }
    . (Join-Path $runtime 'scripts/git-tools.ps1')
    . (Join-Path $runtime 'scripts/gitea.ps1')
    Enable-RelayGitPath
    $env:GIT_TERMINAL_PROMPT='0'; $env:GCM_INTERACTIVE='Never'
    function Git([string[]]$arguments,[string]$directory,[switch]$Authenticated) {
        $ErrorActionPreference='Continue'
        $prefix=if ($Authenticated) { @(Get-RelayGiteaGitArguments) } else { @() }
        $lines=@(& git.exe @prefix -C $directory @arguments 2>&1 | ForEach-Object { "$_" })
        $result=$LASTEXITCODE
        if ($result) { throw "Git $($arguments[0]) failed with exit $result. Check the local Git service and retry." }
        return $lines
    }
    $remote=@(Git @('remote','get-url','relay') $project)[-1]
    if ($remote -cne $inputReport.gitRemote -or $remote -cnotmatch '^http://127\.0\.0\.1:\d+/[a-z0-9-]+/[a-z0-9-]+\.git$') { throw 'Repository must match the verified loopback Gitea remote.' }
    $state=Get-RelayGiteaState
    $uri=[uri]$remote
    if (!$state.Running -or $state.Port -ne $uri.Port) { throw 'The verified local Gitea instance is not running; start it using the project runtime and retry.' }
    $head=@(Git @('rev-parse','HEAD') $project)[-1]
    if ($head -cne $inputReport.gitRevision) { throw 'Project HEAD changed since verification; run verify-project again.' }
    $env:GIT_LFS_SKIP_SMUDGE='1'
    $null=Git @('clone','--',$remote,$clone) $attempt -Authenticated
    $env:GIT_LFS_SKIP_SMUDGE=$null
    $commit=@(Git @('rev-parse','HEAD') $clone)[-1]
    if ($commit -cne $head) { throw 'Cloned HEAD differs from the verified commit.' }
    $map=if (Test-Path -LiteralPath (Join-Path $project 'Content/Maps/L_Empty.umap')) {
        'Content/Maps/L_Empty.umap'
    } else { 'Content/Maps/RelayStart.umap' }
    $pointer=@(Git @('show',("HEAD:"+$map)) $clone) -join [Environment]::NewLine
    if ($pointer -notmatch '(?m)^oid sha256:([0-9a-f]{64})\r?$') { throw 'HEAD map is not a SHA-256 Git LFS pointer.' }
    $sha=$Matches[1]
    if ($pointer -notmatch '(?m)^size ([0-9]+)\r?$') { throw 'HEAD map LFS pointer has no size.' }
    $length=[int64]$Matches[1]
    $mapPath=Join-Path $clone $map
    if ([IO.File]::ReadAllText($mapPath) -notmatch [regex]::Escape("oid sha256:$sha")) { throw 'Clone did not begin with the expected LFS pointer.' }
    $null=Git @('lfs','pull','origin') $clone -Authenticated
    $null=Git @('lfs','fsck') $clone
    if ((Get-Item -LiteralPath $mapPath).Length -ne $length -or (Get-FileHash -LiteralPath $mapPath -Algorithm SHA256).Hash -ine $sha) { throw 'Restored map bytes differ from the HEAD LFS pointer.' }
    $names=@('unreal-blueprint','unreal-cpp','unreal-editor','unreal-material','unreal-niagara','unreal-python','unreal-sdd','unreal-validation')
    if (Test-Path -LiteralPath (Join-Path $project '.playablerelay/runtime/skills/unreal-gameplay/SKILL.md')) {
        $names += 'unreal-gameplay'
    }
    if (Test-Path -LiteralPath (Join-Path $project '.playablerelay/runtime/skills/unreal-ui-assembly/SKILL.md')) {
        $names += 'unreal-ui-assembly'
        $widget='Content/UI/WBP_RelayStatus.uasset'
        if (Test-Path -LiteralPath (Join-Path $project $widget)) {
            $record=@(Git @('show',("HEAD:"+$widget)) $clone) -join [Environment]::NewLine
            if ($record -notmatch '(?m)^oid sha256:([0-9a-f]{64})\r?$') { throw 'Expected a Git LFS pointer for the status WBP.' }
            $summary.widgetSha256=$Matches[1]
            if ((Get-FileHash -LiteralPath (Join-Path $clone $widget)).Hash -ine $summary.widgetSha256) { throw 'Restored WBP digest mismatch.' }
        }
    }
    foreach($name in $names) {
        if (!(Test-Path -LiteralPath (Join-Path $clone ".agents/skills/$name/SKILL.md") -PathType Leaf)) { throw "Cloned project is missing skill: $name" }
    }
    $ErrorActionPreference='Continue'
    $lines=@(& (Join-Path $clone '.playablerelay/runtime/relay.cmd') verify 2>&1 | ForEach-Object { "$_" }); $result=$LASTEXITCODE
    $ErrorActionPreference='Stop'
    [IO.File]::WriteAllLines((Join-Path $attempt 'clone-runtime-verify.log'),[string[]]$lines)
    if ($result) { throw 'Cloned project runtime verification failed; see clone-runtime-verify.log.' }
    $summary.status='passed'; $summary.commit=$commit; $summary.mapSha256=$sha; $summary.byteLength=$length; $summary.skills=$names
    $code=0
} catch {
    $summary.error=$_.Exception.Message
    $summary.retry='Correct the reported issue and rerun with the same VerifyReport; if HEAD changed, run verify-project first.'
} finally {
    $env:PSModulePath=$oldModules; $env:Path=$oldPath; $env:GIT_LFS_SKIP_SMUDGE=$oldSmudge; $env:GIT_TERMINAL_PROMPT=$oldPrompt; $env:GCM_INTERACTIVE=$oldInteractive
    $json=$summary | ConvertTo-Json -Depth 6
    [IO.File]::WriteAllText((Join-Path $attempt 'summary.json'),$json,[Text.UTF8Encoding]::new($false))
    [Console]::WriteLine($json)
}
exit $code
