# Run the transfer inside the invocation that brought up the registered Gitea.
function Invoke-ClientProjectTransfer([string]$Project, [string]$Runtime, [string]$Action,
    [string[]]$Files, [string]$Message, [switch]$EditorSaved, [string]$Destination) {
    . (Join-Path $Runtime 'scripts/history.ps1')
    . (Join-Path $Runtime 'scripts/git-tools.ps1')
    . (Join-Path $Runtime 'scripts/gitea.ps1')
    . (Join-Path $Runtime 'scripts/package.ps1')
    $result = [ordered]@{schema=1; action=$Action; status='failed'; stage='project'; projectDirectory=$Project
        gitServiceRecovery=$null; transferAttempts=0; problem=$null}
    $previousPrompt=$env:GIT_TERMINAL_PROMPT
    $previousGcm=$env:GCM_INTERACTIVE
    $previousLang=$env:LC_ALL
    try {
        $env:GIT_TERMINAL_PROMPT='0'
        $env:GCM_INTERACTIVE='Never'
        $env:LC_ALL='C'
        Enable-RelayGitPath -Refresh
        $Project=Get-RelayProjectDirectory $Project
        $owner=Get-RelayVcs $Project
        if ($owner.Kind -ne 'Git' -or $owner.Root -ine $Project) { throw 'Select the registered Git project root.' }
        $result.projectDirectory=$Project
        $registration=Read-RelayJson (Get-RelayChildPath $Project '.playablerelay/project.json')
        if ($registration.schema -ne 1 -or $registration.id -cnotmatch '^[a-f0-9]{32}$') { throw 'Missing or invalid project registration.' }
        if ($Action -in 'save-project-changes','save-and-push') {
            $result.stage='save'
            $scope=@(Get-RelayFileScope $Project $Files)
            Assert-RelayEditorSaved $Project -EditorSaved:$EditorSaved
        }
        Use-RelayHistoryLock $Project {
            $branchRef=(Invoke-RelayGit $Project @('symbolic-ref','HEAD')).Lines[-1]
            $branch=$branchRef.Substring('refs/heads/'.Length)
            $result.branch=$branch
            $result.localBefore=(Invoke-RelayGit $Project @('rev-parse','HEAD')).Lines[-1]
            $outgoing=$result.localBefore
            if ($Action -in 'save-project-changes','save-and-push') {
                $null=Invoke-RelayCheckpoint $Project $scope "$Message [saved]"
                $outgoing=(Invoke-RelayGit $Project @('rev-parse','HEAD')).Lines[-1]
                $result.savedRevision=$outgoing
                $result.localAfter=$outgoing
                $result.saveOutcome=if ($outgoing -ceq $result.localBefore) { 'unchanged' } else { 'committed' }
                if ($Action -eq 'save-project-changes') { $result.status='saved'; $result.stage='complete'; return }
            }
            $result.stage='upstream'
            $remote=(Invoke-RelayGit $Project @('config','--get',"branch.$branch.remote") -AllowFailure).Lines
            if (!$remote) {
                $names=(Invoke-RelayGit $Project @('remote')).Lines
                $remote=if ('relay' -cin $names) { 'relay' } else { 'origin' }
            }
            if (@($remote).Count -ne 1 -or $remote -notmatch '^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$') { throw 'Invalid or ambiguous upstream remote.' }
            $remote=[string]$remote
            $refs=@((Invoke-RelayGit $Project @('config','--get-all',"branch.$branch.merge") -AllowFailure).Lines)
            $ref=if (!$refs.Count) { $branchRef } elseif ($refs.Count -eq 1) { $refs[0] } else { throw 'Branch has multiple upstreams.' }
            if (!$ref.StartsWith('refs/heads/') -or (Invoke-RelayGit $Project @('check-ref-format',$ref) -AllowFailure).Code) {
                throw 'Expected a valid upstream branch.'
            }
            $result.remoteName=$remote
            $result.remoteRef=$ref
            $tracking='refs/remotes/'+$remote+'/'+$ref.Substring('refs/heads/'.Length)
            if ($Action -eq 'clone-project') {
                $result.stage='destination'
                $target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
                if (Test-Path -LiteralPath $target) { throw 'Choose a new checkout path. The destination already exists.' }
                $parent=[IO.DirectoryInfo][IO.Path]::GetDirectoryName($target)
                if (!$parent.Exists) { throw 'Choose an existing parent directory for the new checkout.' }
                for ($ancestor=$parent; $ancestor; $ancestor=$ancestor.Parent) {
                    if (Test-Path -LiteralPath (Join-Path $ancestor.FullName '.git')) { throw 'Choose a checkout path outside an existing repository.' }
                }
                $result.destination=$target
                $stage=Join-Path $parent.FullName ('.relay-clone-'+[guid]::NewGuid().ToString('N'))
                $result.stagingDirectory=$stage
            }
            do {
                $result.stage='git-service'
                $service=Confirm-ClientGitService $Project $Runtime $remote
                $result.gitServiceRecovery=$service
                if ($service.status -ne 'available') {
                    $result.problem=@{code=$service.code; recovery=$service.recovery; log=$service.log}
                    throw $service.message
                }
                $result.transferAttempts++
                $lfs=$service.remote+'/info/lfs'
                $auth=@(Get-RelayGiteaGitArguments) + @('-c',"lfs.url=$lfs",'-c',"lfs.pushurl=$lfs",
                    '-c',"remote.$remote.lfsurl=$lfs",'-c',"remote.$remote.lfspushurl=$lfs")
                $result.stage='transfer'
                try {
                    if ($Action -eq 'clone-project') {
                        if (!(Test-Path -LiteralPath $stage)) {
                            $null=Invoke-RelayGit $Project ($auth+@('clone','--no-local','--no-checkout','--origin','relay',
                                '--branch',$ref.Substring('refs/heads/'.Length),'--',$service.remote,$stage))
                        }
                        if ((Invoke-RelayGit $stage @('remote','get-url','relay')).Lines[-1] -cne $service.remote) { throw 'Unexpected staged checkout remote.' }
                        $result.remoteRevision=(Invoke-RelayGit $stage @('rev-parse','HEAD')).Lines[-1]
                        $null=Invoke-RelayGit $stage @('lfs','install','--local')
                        $null=Invoke-RelayGit $stage ($auth+@('lfs','fetch','relay',$result.remoteRevision))
                        $null=Invoke-RelayGit $stage ($auth+@('restore','--source=HEAD','--staged','--worktree','--','.'))
                        $null=Invoke-RelayGit $stage ($auth+@('lfs','checkout'))
                        $copy=Read-RelayJson (Get-RelayChildPath $stage '.playablerelay/project.json')
                        if ($copy.id -cne $registration.id) { throw 'The checked-out project registration differs from the source.' }
                    } elseif ($Action -ne 'pull-project') {
                        $null=Invoke-RelayGit $Project ($auth+@('lfs','push',$remote,$outgoing))
                        $null=Invoke-RelayGit $Project ($auth+@('push','--no-follow-tags','--recurse-submodules=no',
                            '--',$remote,($outgoing+':'+$ref)))
                        $tip=(Invoke-RelayGit $Project ($auth+@('ls-remote','--exit-code','--refs','--',$remote,$ref))).Lines
                        if (@($tip).Count -ne 1) { throw 'Expected exactly one online upstream branch tip.' }
                        $result.remoteRevision=([string]$tip -split '\s+')[0]
                        if ($result.remoteRevision -cne $outgoing) { throw 'Remote tip changed before push readback.' }
                    } else {
                        $null=Invoke-RelayGit $Project ($auth+@('fetch','--no-tags','--no-prune','--no-recurse-submodules',
                            '--',$remote,($ref+':'+$tracking)))
                        $result.remoteRevision=(Invoke-RelayGit $Project @('rev-parse','--verify',$tracking)).Lines[-1]
                        $null=Invoke-RelayGit $Project ($auth+@('lfs','fetch',$remote,$result.remoteRevision))
                    }
                    break
                } catch {
                    if ($result.transferAttempts -ne 1 -or $_.Exception.Message -notmatch 'Failed to connect|Could not connect|Connection (was )?reset|Empty reply from server|connection refused') { throw }
                    $result.firstTransferError=$_.Exception.Message
                }
            } while ($result.transferAttempts -lt 2)
            $result.stage='readback'
            if ($Action -eq 'clone-project') {
                [IO.Directory]::Move($stage,$target)
                $result.Remove('stagingDirectory')
                $result.localAfter=$result.remoteRevision
                $result.status='cloned'
                $result.stage='complete'
                return
            }
            if ((Invoke-RelayGit $Project @('symbolic-ref','HEAD')).Lines[-1] -cne $branchRef -or
                (Invoke-RelayGit $Project @('rev-parse','HEAD')).Lines[-1] -cne $outgoing) {
                throw 'The checkout changed during transfer. Inspect both branch tips before retrying.'
            }
            if ($Action -eq 'pull-project') {
                $result.stage='fast-forward'
                $null=Invoke-RelayGit $Project ($auth+@('-c','submodule.recurse=false','merge','--ff-only','--no-autostash',
                    '--no-overwrite-ignore','--',$result.remoteRevision))
            }
            $result.localAfter=(Invoke-RelayGit $Project @('rev-parse','HEAD')).Lines[-1]
            $result.status=if ($Action -eq 'pull-project') { 'pulled' } else { 'pushed' }
            $result.stage='complete'
        }
    } catch {
        $result.error=$_.Exception.Message
        if (!$result.problem) {
            $result.problem=switch ($result.stage) {
                'destination' { @{code='git_clone_destination'; recovery='Choose a new directory under an existing parent outside other repositories. Use pull-project in an existing checkout.'} }
                'save' { @{code='git_save_failed'; recovery='Inspect the selected paths, editor state and staged changes, then retry the scoped save.'} }
                'fast-forward' { @{code='git_fast_forward_blocked'; recovery='Inspect local edits and both branch tips. Preserve conflicting files and commits before reconciliation.'} }
                'transfer' { @{code='git_transfer_failed'; recovery='Inspect the Git diagnostic and upstream branch. A rejected push keeps the local commit.'} }
                default { @{code='git_project_state'; recovery='Inspect the project root, current branch and upstream configuration.'} }
            }
        }
    } finally {
        $env:GIT_TERMINAL_PROMPT=$previousPrompt
        $env:GCM_INTERACTIVE=$previousGcm
        $env:LC_ALL=$previousLang
    }
    [pscustomobject]$result
}
