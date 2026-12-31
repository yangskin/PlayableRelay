[CmdletBinding()]
param([Parameter(Mandatory)][string]$Archive,[Parameter(Mandatory)][string]$InstallerDirectory,[string]$EvidencePath)
$ErrorActionPreference='Stop'
$zip=(Get-Item -LiteralPath $Archive).FullName
$installers=(Get-Item -LiteralPath $InstallerDirectory).FullName
$expected=(Get-Content -LiteralPath ($zip+'.sha256') -Raw).Trim().Split(' ')[0]
if ((Get-FileHash -LiteralPath $zip).Hash -ine $expected) { throw 'Skill ZIP checksum mismatch.' }
$base=Join-Path ([IO.Path]::GetTempPath()) ('PlayableRelay-bootstrap-'+[guid]::NewGuid().ToString('N'))
$skill=Join-Path $base 'bundle/playablerelay-init'
$profile=Join-Path $base 'profile'
$game=Join-Path $base 'game'
$sdd=Join-Path $base 'specifications'
$clone=Join-Path $base 'clone'
$entry=Join-Path $skill 'scripts/initialize.ps1'
$runtime=Join-Path $skill 'assets/runtime'
$ps=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$vars=@{}; foreach($name in 'LOCALAPPDATA','GIT_CONFIG_GLOBAL','GIT_TERMINAL_PROMPT','GCM_INTERACTIVE','GIT_LFS_SKIP_SMUDGE','NO_PROXY','UE_5_9_ROOT','Path') { $vars[$name]=[Environment]::GetEnvironmentVariable($name) }
$report=[ordered]@{archive=$zip;sha256=$expected;fixture=$base;steps=[ordered]@{}}
function Assert-That($value,[string]$message) { if (!$value) { throw $message } }
function Git([string[]]$argsGit,[string]$dir=$base,[switch]$Auth) {
    $ErrorActionPreference='Continue'
    $prefix=if($Auth) { @(Get-RelayGiteaGitArguments) } else { @() }
    $lines=@(& git.exe @prefix -C $dir @argsGit 2>&1 | ForEach-Object { "$_" })
    if($LASTEXITCODE) { throw "Git $($argsGit[0]) failed: $($lines -join ' ')" }
    return $lines
}
function Provision([string]$name) {
    $path=Join-Path $base ($name+'.json')
    $ErrorActionPreference='Continue'
    $options=@()
    if ($name -eq 'resume') { $options=@('-BuildMode','serial') }
    $output=@(& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action provision-project -ProjectDirectory $game -SddSpace $sdd -EngineRoot (Join-Path $base 'missing-engine') -Offline -InstallerDirectory $installers -ReportPath $path @options 2>&1 | ForEach-Object { "$_" })
    $code=$LASTEXITCODE
    Assert-That (Test-Path -LiteralPath $path) "Missing $name JSON: $($output -join ' ')"
    $json=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
    $report[$name]=$json
    $expectedMode=if ($name -eq 'resume') { 'serial' } else { 'force' }
    Assert-That ($json.buildMode -eq $expectedMode) "Lost build mode at $name"
    Assert-That ($code -eq 2 -and $json.status -eq 'engine-required' -and $json.stage -eq 'build' -and $json.nextAction -eq 'provision-project') "$name did not reach engine-required: $($output -join ' ')"
    foreach($check in 'environment','project','sdd','skills','memory','gitService') { Assert-That ($json.checks.$check -eq 'passed') "$name missing check $check" }
    Assert-That ([bool]$json.memoryRecordId) 'Missing real memory record ID.'
    Assert-That ($json.problem.code -eq 'engine_required' -and $json.problem.recovery) 'Missing actionable engine diagnostic.'
    Assert-That (($json.taskMemory.backend -eq 'local-memory-mcp') -and $json.taskMemory.task -and $json.taskMemory.recordId) 'Missing independent local task-memory readback.'
    Assert-That ($json.taskMemory.remoteTaskSync -eq 'not-tested') 'Local readiness must report the remote verification state independently.'
    return $json
}
try {
    [void][IO.Directory]::CreateDirectory($base)
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $base 'bundle')
    [void][IO.Directory]::CreateDirectory($profile)
    $env:LOCALAPPDATA=$profile; $env:GIT_CONFIG_GLOBAL=Join-Path $base 'gitconfig'; $env:GIT_TERMINAL_PROMPT='0'; $env:GCM_INTERACTIVE='Never'; $env:GIT_LFS_SKIP_SMUDGE=$null; $env:NO_PROXY='127.0.0.1,localhost'; $env:UE_5_9_ROOT=Join-Path $base 'missing-engine'
    . (Join-Path $runtime 'scripts/git-tools.ps1')
    . (Join-Path $runtime 'scripts/gitea.ps1')
    Enable-RelayGitPath
    Push-Location -LiteralPath $base
    try {
        $first=Provision 'first'
        Assert-That (Test-Path -LiteralPath $first.specification -PathType Leaf) 'Missing SDD specification.'
        $tasks=Join-Path (Split-Path -Parent $first.specification) 'tasks.md'
        Assert-That (Test-Path -LiteralPath $tasks -PathType Leaf) 'Missing SDD acceptance tasks.'
        Assert-That (!(Select-String -LiteralPath $tasks -SimpleMatch '[ ]')) 'Setup checklist leaked into development.'
        $bindingReport=Join-Path $base 'bound-plan.json'
        & $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project -ProjectDirectory $game -ReportPath $bindingReport | Out-Null
        $plan=Get-Content -Raw -LiteralPath $bindingReport | ConvertFrom-Json
        Assert-That ($LASTEXITCODE -eq 0 -and $plan.sddSpace -eq $sdd) 'Registered plan lost the original SDD binding.'
        & $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project -ProjectDirectory $game -SddSpace (Split-Path -Parent $tasks) -ReportPath $bindingReport | Out-Null
        $conflict=Get-Content -Raw -LiteralPath $bindingReport | ConvertFrom-Json
        Assert-That ($LASTEXITCODE -eq 1 -and $conflict.problem.code -eq 'sdd_binding_conflict') 'Wrong SDD root was accepted.'
        $expectedSkills = 'unreal-blueprint','unreal-cpp','unreal-editor','unreal-fab','unreal-material','unreal-niagara','unreal-python','unreal-sdd','unreal-validation','unreal-asset-reimport','unreal-memory','unreal-visual-review','unreal-project-sync','unreal-model-generation','unreal-asset-naming'
        $expectedSkills += 'unreal-ui-assembly','unreal-gameplay','unreal-audio-generation'
        foreach($name in $expectedSkills) { Assert-That (Test-Path -LiteralPath (Join-Path $game ".agents/skills/$name/SKILL.md") -PathType Leaf) "Missing $name" }
        $descriptor = Get-Content -Raw -LiteralPath (Get-ChildItem -LiteralPath $game -Filter '*.uproject').FullName | ConvertFrom-Json
        foreach ($name in 'ModelViewViewModel','EnhancedInput') {
            $plugin = @($descriptor.Plugins | Where-Object Name -eq $name)
            Assert-That ($plugin.Count -eq 1 -and $plugin[0].Enabled -eq $true -and !$plugin[0].TargetAllowList) "Missing runtime plugin $name"
        }
        $memoryHits=@(Get-ChildItem -LiteralPath (Join-Path $game 'memory-bank') -File -Recurse | Select-String -SimpleMatch $first.memoryRecordId)
        Assert-That ($memoryHits.Count -gt 0) 'Memory ID not found in saved records.'
        $personalJournal = 'memory-bank/archive/record-packs/journal/personal-fixture/week/record.md'
        $localFiles = @($personalJournal,'memory-bank/activeContext/test-user.md','MCP/Memory/local/shared_memory.json',
            'MCP/Memory/user_config.local.json','MCP/Memory/shared_memory.local.json','MCP/Memory/llm_config.local.json')
        $localFiles += '.agents/skills/unreal-audio-generation/config.local.json'
        $ignored = @(Git (@('check-ignore','--')+$localFiles) $game)
        Assert-That ($ignored.Count -eq $localFiles.Count) 'Memory credentials, identity and personal records should stay in this checkout.'
        $remote=@(Git @('remote','get-url','relay') $game)[-1]
        Assert-That ($remote -match '^http://127\.0\.0\.1:\d+/[^/]+/[^/]+\.git$') 'Remote is not loopback.'
        $head=@(Git @('rev-parse','HEAD') $game)[-1]
        Assert-That ($head -eq $first.gitRevision) 'Reported revision differs from local HEAD.'
        $env:GIT_LFS_SKIP_SMUDGE='1'
        try { $null=Git @('clone','-c','core.autocrlf=true','--',$remote,$clone) $base -Auth } finally { $env:GIT_LFS_SKIP_SMUDGE=$null }
        $map='Content/Maps/L_Empty.umap'
        $seed=Join-Path $runtime ('seed/'+$map)
        $assets=@(Get-ChildItem -LiteralPath "$game/Content" -File -Recurse | Where-Object Extension -in '.umap','.uasset')
        Assert-That ($assets.Count -eq 1 -and $assets[0].Name -eq 'L_Empty.umap') 'Unexpected sample content.'
        Assert-That (!(Test-Path -LiteralPath "$game/Content/UI/WBP_RelayStatus.uasset")) 'Unexpected default UI.'
        Assert-That (!(Select-String -LiteralPath $tasks -Pattern 'cube|restart|click to win')) 'Unexpected sample design tasks.'
        Assert-That (!(Select-String -LiteralPath "$game/Config/DefaultEngine.ini" -Pattern 'GlobalDefaultGameMode|RelaySample|CoreRedirects')) 'Unexpected sample logic.'

        $expectedMap=(Get-FileHash -LiteralPath $seed).Hash
        Assert-That ([IO.File]::ReadAllText((Join-Path $clone $map)) -match "oid sha256:$expectedMap") 'Clone did not contain expected LFS pointer.'
        $null=Git @('lfs','pull','origin') $clone -Auth
        Assert-That ((Get-FileHash -LiteralPath (Join-Path $clone $map)).Hash -eq $expectedMap) 'LFS map bytes differ from package.'
        $null=Git @('lfs','fsck') $clone
        foreach($name in $expectedSkills) { Assert-That (Test-Path -LiteralPath (Join-Path $clone ".agents/skills/$name/SKILL.md") -PathType Leaf) "Clone missing $name" }
        $skillPaths = $expectedSkills | ForEach-Object { Join-Path $game ".agents/skills/$_" }
        foreach ($file in Get-ChildItem -LiteralPath $skillPaths -Recurse -File) {
            $relative=$file.FullName.Substring($game.Length + 1)
            Assert-That ((Get-FileHash -LiteralPath (Join-Path $clone $relative)).Hash -eq (Get-FileHash -LiteralPath $file.FullName).Hash) "Managed file changed during checkout: $relative"
        }
        $verifyOutput=@(& (Join-Path $clone '.playablerelay/runtime/relay.cmd') verify 2>&1)
        Assert-That ($LASTEXITCODE -eq 0) "Clone runtime verify failed: $verifyOutput"
        $tracked=@(Git @('ls-files') $clone)
        foreach($private in '.codex/config.toml','opencode.json','Saved/PlayableRelay/workspace.local.json') { Assert-That ($private -notin $tracked -and !(Test-Path -LiteralPath (Join-Path $clone $private))) "Private local file was committed: $private" }
        Assert-That (!@($tracked | Where-Object { $_ -match '^\.playablerelay/mcp/|^\.ai-memory/' }).Count) 'Private MCP state was committed.'
        $marker="`nUser-edited acceptance marker $([guid]::NewGuid().ToString('N'))`n"
        [IO.File]::AppendAllText($tasks,$marker)
        $hash=(Get-FileHash -LiteralPath $tasks).Hash
        $document=Join-Path $game '.playablerelay/runtime/docs/project-api.md'
        $original=[IO.File]::ReadAllBytes($document)
        $stale=Join-Path $game 'Saved/PlayableRelay/environment-ready.json'
        try {
            [IO.File]::AppendAllText($document,"Tampered in the disposable fixture.")
            [IO.File]::WriteAllText($stale,'{"status":"ready"}')
            $failedPath=Join-Path $base 'modified-payload.json'
            & $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action verify-project -ProjectDirectory $game -ReportPath $failedPath | Out-Null
            $code=$LASTEXITCODE
            $failed=Get-Content -LiteralPath $failedPath -Raw | ConvertFrom-Json
            Assert-That ($code -eq 1 -and $failed.status -eq 'failed' -and $failed.stage -eq 'project' -and $failed.error -like '*SHA256 mismatch: docs/project-api.md*') 'Modified runtime file with the original manifest passed verification.'
            Assert-That (!(Test-Path -LiteralPath $stale)) 'A stale ready receipt survived failed verification.'
        } finally { [IO.File]::WriteAllBytes($document,$original) }
        $second=Provision 'resume'
        Assert-That ((Get-FileHash -LiteralPath $tasks).Hash -eq $hash) 'Resume changed the user-edited SDD file.'
        Assert-That ((@(Git @('remote','get-url','relay') $game)[-1]) -eq $remote) 'Resume changed repository.'
        $rules=[IO.File]::ReadAllText((Join-Path $clone 'AGENTS.md'))
        foreach ($name in $expectedSkills) {
            Assert-That ($rules.Contains(".agents/skills/$name/SKILL.md")) "Root guide missing route to $name"
        }
        foreach ($bridge in 'CODEBUDDY.md','CLAUDE.md','.github/copilot-instructions.md') {
            Assert-That ([IO.File]::ReadAllText((Join-Path $clone $bridge)).Contains('AGENTS.md')) "Missing root guide reference in $bridge"
        }
        $null=Git @('pull','--ff-only','origin','main') $clone -Auth
        $parent=@(Git @('rev-parse','HEAD') $clone)[-1]
        $branch='project-local-sync-check'
        $null=Git @('switch','-c',$branch) $clone
        $null=Git @('config',"branch.$branch.remote",'origin') $clone
        $null=Git @('config',"branch.$branch.merge","refs/heads/$branch") $clone
        $selected=@('Design/First change.md','Design/Second change.md')
        foreach ($path in $selected) { [IO.File]::WriteAllText((Join-Path $clone $path),$path) }
        [IO.File]::WriteAllText((Join-Path $clone 'unrelated.txt'),'outside scope')
        $scopeFile=Join-Path $base 'scope.json'
        [IO.File]::WriteAllText($scopeFile,($selected | ConvertTo-Json))
        $null=& (Join-Path $runtime 'relay.cmd') git-service -ServiceAction stop
        Assert-That (!$LASTEXITCODE -and !(Get-RelayGiteaState).Running) 'QA service was not stopped'
        $sync=Join-Path $clone '.agents/skills/unreal-project-sync/scripts/sync-project.ps1'
        $beforePreview=@(Git @('status','--porcelain') $clone)
        $preview=& $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $sync -Action preview | ConvertFrom-Json
        Assert-That (!$LASTEXITCODE -and $preview.status -eq 'preview' -and $preview.gitLfsAvailable -and $preview.changeCount -ge 2) 'Local sync preview missing changes'
        Assert-That (($beforePreview -join "`n") -ceq (@(Git @('status','--porcelain') $clone) -join "`n")) 'Preview changed working tree or staging'
        $receipt=& $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $sync -Action save-and-push -PathsFile $scopeFile -Message 'Save the two design changes' | ConvertFrom-Json
        Assert-That (!$LASTEXITCODE -and $receipt.status -eq 'pushed' -and $receipt.gitServiceRecovery.outcome -eq 'restarted') 'Project-local cold transfer failed'
        $bareTip=(@(Git @('ls-remote','origin',"refs/heads/$branch") $clone -Auth)[-1] -split '\s+')[0]
        Assert-That ($bareTip -eq $receipt.remoteRevision -and $bareTip -eq $receipt.savedRevision -and $parent -eq (@(Git @('rev-parse','HEAD^') $clone)[-1])) 'Saved revision or parent differs'
        Assert-That (((@(Git @('ls-remote','origin','refs/heads/main') $clone -Auth)[-1] -split '\s+')[0]) -eq $parent) 'Changed the baseline of the shared test fixture'
        Assert-That (!(Compare-Object $selected @(Git @('diff-tree','--no-commit-id','--name-only','-r','HEAD') $clone))) 'Snapshot contains unexpected files'
        $report.projectSync=$receipt
        $report.steps=[ordered]@{sdd='passed';skills='passed';memory='passed';cloneLfs='passed';runtimeVerify='passed';privateFiles='passed';modifiedPayload='passed';resume='passed'}
        $report.passed=$true
    } finally { Pop-Location }
} catch { $report.passed=$false; $report.failure=$_.Exception.Message; throw }
finally {
    try {
        $root=Join-Path $profile 'PlayableRelay/gitea'
        if ($env:LOCALAPPDATA -ceq $profile -and (Test-Path -LiteralPath $root -PathType Container)) {
            try {
                $deadline = [datetime]::UtcNow.AddMinutes(2)
                do {
                    $instance = Get-RelayGiteaState
                    if (!$instance.ProcessActive -or $instance.Running) { break }
                    Start-Sleep -Seconds 2
                } while ([datetime]::UtcNow -lt $deadline)
                $stop=@(& (Join-Path $runtime 'relay.cmd') git-service -ServiceAction stop 2>&1)
                if ($LASTEXITCODE) { throw "Failed to stop isolated Gitea: $stop" }
                $report.stopped=$true
            } catch {
                $report.stopError=$_.Exception.Message
                if ($report.passed) { $report.passed=$false; throw }
            }
        }
    } finally {
        foreach($name in $vars.Keys) { [Environment]::SetEnvironmentVariable($name,$vars[$name]) }
        [IO.File]::WriteAllText((Join-Path $base 'evidence.json'),($report | ConvertTo-Json -Depth 10))
        if ($EvidencePath) { [IO.File]::Copy((Join-Path $base 'evidence.json'),$EvidencePath,$true) }
        Write-Host "PROJECT_BOOTSTRAP_EVIDENCE=$base\evidence.json"
    }
}
