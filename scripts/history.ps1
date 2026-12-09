# Project-local version control. Loaded by deploy.ps1 under Windows PowerShell 5.1.
function Get-RelayProjectDirectory {
    param([Parameter(Mandatory)][string] $Project)
    $item = Get-Item -LiteralPath $Project -Force -ErrorAction Stop
    if ($item.PSIsContainer) { return $item.FullName }
    if ($item.Extension -ine '.uproject') { throw "Expected a .uproject or project directory: $Project" }
    return $item.DirectoryName
}

function Invoke-RelayNative {
    param([string] $Program, [string[]] $Arguments, [switch] $AllowFailure)
    $ErrorActionPreference = 'Continue' # Windows PowerShell wraps native stderr.
    $previousEncoding = [Console]::OutputEncoding
    try {
        [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
        $errors = [Collections.Generic.List[string]]::new()
        $lines = @(& $Program @Arguments 2>&1 | ForEach-Object {
            if ($_ -is [Management.Automation.ErrorRecord]) { $errors.Add($_.ToString()) }
            else { "$_" }
        })
        $code = $LASTEXITCODE
    } finally { [Console]::OutputEncoding = $previousEncoding }
    if ($code -ne 0 -and !$AllowFailure) { throw "$Program $($Arguments[0]) failed ($code): $((@($lines) + $errors.ToArray()) -join ' ')" }
    [pscustomobject]@{ Code = $code; Lines = $lines; Errors = $errors.ToArray() }
}

function Invoke-RelayGit {
    param([string] $Directory, [string[]] $Arguments, [switch] $AllowFailure)
    Invoke-RelayNative git (@('-C', $Directory, '--literal-pathspecs', '-c', 'core.quotepath=false') + $Arguments) -AllowFailure:$AllowFailure
}

function Test-RelayGitIgnored {
    param([string] $Directory, [string] $Relative)
    # check-ignore rejects the global literal pathspec flag. It takes one
    # pathname here. A diagnostic (128) is distinct from "not ignored" (1).
    $result = Invoke-RelayNative git @('-C',$Directory,'check-ignore','-q','--',("./" + $Relative)) -AllowFailure
    if ($result.Code -gt 1) { throw "Could not inspect Git ignore rules for $Relative. $($result.Errors -join ' ')" }
    return ($result.Code -eq 0)
}

function Get-RelayVcs {
    param([Parameter(Mandatory)][string] $Project)
    $dir = Get-RelayProjectDirectory $Project
    # An inherited override could direct a save at a different repository or index.
    foreach ($name in 'GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_COMMON_DIR','GIT_OBJECT_DIRECTORY') {
        if ([Environment]::GetEnvironmentVariable($name)) { throw "Clear $name before checking the project owner." }
    }
    $configNames = @('.p4config', 'p4config.txt')
    $p4Available = Get-Command p4 -CommandType Application -ErrorAction SilentlyContinue
    $p4Config = $env:P4CONFIG
    if ($p4Available -and !$p4Config) {
        $setting = (Invoke-RelayNative p4 @('set','-q','P4CONFIG') -AllowFailure).Lines -join ''
        if ($setting -match '^P4CONFIG=(.+?)(?: \(.*\))?$') { $p4Config = $Matches[1] }
    }
    if ($p4Config -and $p4Config -notmatch '[/\\:]') { $configNames += $p4Config }
    $owners = @{}
    for ($ancestor = [IO.DirectoryInfo]$dir; $null -ne $ancestor; $ancestor = $ancestor.Parent) {
        foreach ($entry in @{ Git='.git'; SVN='.svn'; Perforce=$configNames }.GetEnumerator()) {
            foreach ($marker in $entry.Value) {
                if (!$owners.ContainsKey($entry.Key) -and (Test-Path -LiteralPath (Join-Path $ancestor.FullName $marker))) {
                    $owners[$entry.Key] = $ancestor.FullName
                }
            }
        }
    }
    $globalP4 = $env:P4CLIENT -or $env:P4PORT
    if ($p4Available -and !$globalP4) {
        $globalP4 = ((Invoke-RelayNative p4 @('set','-q','P4CLIENT') -AllowFailure).Lines -join '') -match '^P4CLIENT='
        if (!$globalP4) { $globalP4 = ((Invoke-RelayNative p4 @('set','-q','P4PORT') -AllowFailure).Lines -join '') -match '^P4PORT=' }
    }
    if ($globalP4 -and !$owners.ContainsKey('Perforce')) {
        if (!$p4Available) { throw 'P4CLIENT/P4PORT is configured. Install p4 and verify p4 where for this project before writing.' }
        $mapping = Invoke-RelayNative p4 @('-d',$dir,'-v','net.maxwait=5','-ztag','where',(Join-Path $dir '...')) -AllowFailure
        $response = (@($mapping.Lines) + $mapping.Errors) -join "`n"
        if ($mapping.Code -eq 0 -and $response -match '(?m)^\.\.\. depotFile ' -and $response -notmatch '(?m)^\.\.\. unmap ') {
            $owners.Perforce = $dir
        } elseif ($response -notmatch 'not in client view|not under client') {
            throw "Perforce ownership unresolved. Verify p4 where in the project: $response"
        }
    }
    if ($owners.Count -gt 1) { throw "Found overlapping version-control scopes ($($owners.Keys -join ', ')). Choose the project owner before writing." }
    if ($owners.Count -eq 0) { return [pscustomobject]@{ Kind='None'; Root=$dir } }
    $kind = @($owners.Keys)[0]
    if ($kind -eq 'Git') {
        if (!(Get-Command git -CommandType Application -ErrorAction SilentlyContinue)) { throw 'Git working copy found. Install Git for Windows and rerun.' }
        $actual = (Invoke-RelayGit $dir @('rev-parse','--show-toplevel')).Lines[-1]
        if ([IO.Path]::GetFullPath($actual) -ine $owners.Git) { throw "Git reported another root: $actual. Check repository ownership." }
    }
    [pscustomobject]@{ Kind=$kind; Root=$owners[$kind] }
}

function Assert-RelayEditorSaved {
    param([string] $Directory, [switch] $EditorSaved)
    if ($EditorSaved) { return }
    if (Get-Process -Name 'UnrealEditor*' -ErrorAction SilentlyContinue) {
        $editors = @(Get-CimInstance Win32_Process -Filter "Name LIKE 'UnrealEditor%.exe'" -ErrorAction Stop)
        foreach ($editor in $editors) {
            # A session started from the project browser may omit the project path.
            if (!$editor.CommandLine -or $editor.CommandLine -notmatch '(?i)\.uproject' -or
                $editor.CommandLine.Replace('/','\').IndexOf($Directory.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) -ge 0 -or
                $editor.CommandLine -notmatch '(?i)([a-z]:[\\/]|\\\\)[^"]*?\.uproject') {
                throw 'Unreal Editor may have unsaved project packages. Save All in the editor, then rerun with -EditorSaved, or close that editor.'
            }
        }
    }
}

function Get-RelayFileScope {
    param([string] $Directory, [string[]] $Files)
    if (!$Files) { throw 'Specify project-relative files or directories.' }
    foreach ($file in $Files) {
        if ([string]::IsNullOrWhiteSpace($file) -or [IO.Path]::IsPathRooted($file) -or
            $file -match '(^|[\\/])(\.\.?|\.git)([\\/]|$)|[:*?"<>|\x00-\x1f]|[ .]([\\/]|$)') {
            throw "Expected a literal path within the project: $file"
        }
        $normalized = $file.Replace('\','/').TrimEnd('/')
        $path = $Directory
        foreach ($part in $normalized.Split('/')) {
            if (!$part) { throw "Empty path component in $file." }
            $path = Join-Path $path $part
            if ((Test-Path -LiteralPath $path) -and ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Path crosses a link: $file"
            }
        }
        $normalized
    }
}

function Use-RelayHistoryLock {
    param([string] $Directory, [scriptblock] $Body)
    $gitDir = (Invoke-RelayGit $Directory @('rev-parse','--absolute-git-dir')).Lines[-1]
    $lockPath = Join-Path $gitDir 'playablerelay-history.lock'
    try {
        $lease = [IO.FileStream]::new($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite,
            [IO.FileShare]::None, 4096, [IO.FileOptions]::DeleteOnClose)
    } catch { throw "Another history operation is active, or the Git directory is read-only: $lockPath" }
    try {
        $branch = Invoke-RelayGit $Directory @('symbolic-ref','-q','--short','HEAD') -AllowFailure
        if ($branch.Code) { throw 'Detached HEAD. Select the project branch before saving.' }
        foreach ($state in 'MERGE_HEAD','CHERRY_PICK_HEAD','REVERT_HEAD','rebase-merge','rebase-apply','sequencer','BISECT_LOG') {
            if (Test-Path -LiteralPath (Join-Path $gitDir $state)) { throw "Finish the Git operation ($state) before saving." }
        }
        & $Body
    } finally { $lease.Dispose() }
}

function Invoke-RelayCheckpoint {
    param([string] $Directory, [string[]] $Scope, [string] $Message)
    if ([string]::IsNullOrWhiteSpace($Message)) { throw 'Give the save a descriptive -Message.' }
    $status = (Invoke-RelayGit $Directory (@('status','--porcelain','--untracked-files=all','--') + $Scope)).Lines
    if (!$status.Count) { Write-Output 'UNCHANGED no project changes in scope'; return }
    $staged = (Invoke-RelayGit $Directory (@('diff','--cached','--relative','--name-only','--no-renames','--') + $Scope)).Lines
    $dirty = (Invoke-RelayGit $Directory (@('diff','--relative','--name-only','--no-renames','--') + $Scope)).Lines
    if (@($staged | Where-Object { $_ -in $dirty }).Count) { throw 'Partially staged files in the selected scope. Finish staging them or narrow the scope.' }
    $new = (Invoke-RelayGit $Directory (@('ls-files','--others','--exclude-standard','--') + $Scope)).Lines
    foreach ($candidate in (@($dirty) + @($new) + @($staged) | Sort-Object -Unique)) {
        if (!$candidate) { continue }
        # Also protect descendants selected through a directory or whole-project operation.
        $null = Get-RelayFileScope $Directory @($candidate)
        $path = Join-Path $Directory $candidate
        if ($candidate -match '\.(umap|uasset)$' -and (Test-Path -LiteralPath $path -PathType Leaf) -and
            (Get-Item -LiteralPath $path).Length -lt 1024 -and [IO.File]::ReadAllText($path).StartsWith('version https://git-lfs.github.com/spec/v1')) {
            throw "Missing asset body: $candidate. Run git lfs pull before saving."
        }
    }
    # A path-limited commit leaves unrelated index entries alone. Teach Git about
    # previously untracked files with intent-to-add, without staging their bytes.
    $pathList = $null
    try {
        if ($new.Count) {
            $pathList = [IO.Path]::GetTempFileName()
            [IO.File]::WriteAllText($pathList, (($new -join [char]0) + [char]0), (New-Object Text.UTF8Encoding($false)))
            $null = Invoke-RelayGit $Directory @('add','--intent-to-add',"--pathspec-from-file=$pathList",'--pathspec-file-nul')
        }
        $identity = @()
        if ((Invoke-RelayGit $Directory @('var','GIT_AUTHOR_IDENT') -AllowFailure).Code -ne 0) {
            $identity = @('-c','user.name=PlayableRelay','-c','user.email=playablerelay@localhost')
        }
        $null = Invoke-RelayGit $Directory ($identity + @('commit','--only','-m',$Message,'--') + $Scope)
    } catch {
        if ($pathList) {
            $null = Invoke-RelayGit $Directory @('rm','--cached','--quiet','--ignore-unmatch',"--pathspec-from-file=$pathList",'--pathspec-file-nul') -AllowFailure
        }
        throw
    } finally { if ($pathList) { [IO.File]::Delete($pathList) } }
    $revision = (Invoke-RelayGit $Directory @('rev-parse','HEAD')).Lines[-1]
    Write-Output "SAVED revision=$revision message=$Message"
}

function Add-RelayMcpGitRules([string] $ProjectDirectory) {
    Add-RelayRules (Join-Path $ProjectDirectory '.gitignore') @(
        '/.playablerelay/mcp/', '/.playablerelay/runtime/**/__pycache__/', '/.codex/config.toml',
        '/.ai-memory/', '/.ai-context/current-task/', '/opencode.json', '/.mcp.json',
        '/.cursor/mcp.json', '/.codebuddy/mcp.json',
        '/memory-bank/activeContext/', '/memory-bank/archive/record-packs/journal/personal-*/',
        '/MCP/Memory/local/', '/MCP/Memory/user_config.local.json',
        '/MCP/Memory/shared_memory.local.json', '/MCP/Memory/llm_config.local.json'
    )
}

function Add-RelayRules {
    param([string] $Path, [string[]] $Rules)
    if (!$Rules) { return }
    # Windows PowerShell 5.1's .NET calls need extended-length paths even
    # when the project itself is shorter than MAX_PATH: the atomic temp name
    # can push an otherwise valid Git rules path beyond that limit.
    $Path = [IO.Path]::GetFullPath($Path)
    if (!$Path.StartsWith('\\?\')) {
        if ($Path.StartsWith('\\')) { $Path = '\\?\UNC\' + $Path.Substring(2) }
        else { $Path = '\\?\' + $Path }
    }
    $exists = [IO.File]::Exists($Path)
    if ($exists -and ([IO.File]::GetAttributes($Path) -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Cannot edit linked Git rules: $Path"
    }
    $existing = if ($exists) { [IO.File]::ReadAllText($Path) } else { '' }
    $missing = @($Rules | Where-Object { $_ -cnotin ($existing -split '\r?\n') })
    if ($missing.Count) {
        # Existing project patterns retain precedence. Publish the replacement
        # atomically so an interrupted initialization can retry it.
        $temp = $Path + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
        try {
            [IO.File]::WriteAllText($temp, ($missing -join "`n") + "`n" + $existing, (New-Object Text.UTF8Encoding($false)))
            if ($exists) { [IO.File]::Replace($temp,$Path,[NullString]::Value) }
            else { [IO.File]::Move($temp,$Path) }
        } finally { if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) } }
    }
}

function Confirm-RelayForeignBaseline {
    param($Owner, [string] $Directory, [string] $Project)
    if ($Owner.Kind -eq 'SVN') {
        if (!(Get-Command svn -CommandType Application -ErrorAction SilentlyContinue)) { throw 'SVN working copy found. Install the SVN command-line client and rerun.' }
        $revision = (Invoke-RelayNative svn @('info','--show-item','revision','--',$Directory)).Lines[-1]
        $changes = (Invoke-RelayNative svn @('status','--ignore-externals','--',$Directory)).Lines
        if ($changes.Count) { throw 'SVN has local changes. Save the project with its existing SVN workflow, then rerun from a clean working copy.' }
        if (Get-Command svnversion -CommandType Application -ErrorAction SilentlyContinue) {
            $revision = (Invoke-RelayNative svnversion @($Directory)).Lines[-1]
            if ($revision -notmatch '^\d+$') {
                throw "SVN working copy is mixed, switched or sparse ($revision). Record that layout or sync a single revision before deployment."
            }
        }
        Write-Output "BASELINE vcs=SVN revision=$revision"
        return
    }
    if (!(Get-Command p4 -CommandType Application -ErrorAction SilentlyContinue)) { throw 'Perforce workspace found. Install p4, select the existing workspace and run p4 where on the project.' }
    $spec = Join-Path $Directory '...'
    $p4 = @('-d',$Directory,'-v','net.maxwait=5')
    $mapping = (Invoke-RelayNative p4 ($p4 + @('-ztag','where',$spec))).Lines -join "`n"
    if ($mapping -notmatch '(?m)^\.\.\. depotFile ' -or $mapping -match '(?m)^\.\.\. unmap ') { throw 'Perforce mapping is ambiguous. Verify p4 where for the project.' }
    $opened = (Invoke-RelayNative p4 ($p4 + @('opened',$spec))).Lines
    $pending = (Invoke-RelayNative p4 ($p4 + @('reconcile','-n',$spec))).Lines
    if (@($opened | Where-Object { $_ -notmatch 'not opened on this client' }).Count -or
        @($pending | Where-Object { $_ -notmatch 'no file\(s\) to reconcile' }).Count) {
        throw 'Perforce has pending changes. Preserve them in the existing workspace with a named changelist/shelf and reconcile the working copy before deployment.'
    }
    $have = (Invoke-RelayNative p4 ($p4 + @('changes','-m','1',"$spec#have"))).Lines
    if (!$have.Count -or $have[0] -notmatch '^Change \d+') { throw 'No synced Perforce baseline found. Sync the project and retry.' }
    Write-Output "BASELINE vcs=Perforce $($have[0])"
}

function Initialize-RelayHistory {
    param([Parameter(Mandatory)][string] $Project, [switch] $EditorSaved)
    $dir = Get-RelayProjectDirectory $Project
    Assert-RelayEditorSaved $dir -EditorSaved:$EditorSaved
    $owner = Get-RelayVcs $dir
    if ($owner.Kind -in 'SVN','Perforce') { Confirm-RelayForeignBaseline $owner $dir $Project; return }
    $marker = Join-Path $dir '.git/playablerelay-bootstrap'
    if ($owner.Kind -eq 'None') {
        if (!(Get-Command git -CommandType Application -ErrorAction SilentlyContinue)) { throw 'Install Git for Windows with Git LFS from https://gitforwindows.org/ and rerun.' }
        $null = Invoke-RelayGit $dir @('lfs','version')
        $null = Invoke-RelayGit $dir @('init','-b','main','--','.')
        [IO.File]::WriteAllText($marker,'Resume project baseline')
    }
    Use-RelayHistoryLock $dir {
        if (Test-Path -LiteralPath $marker) {
            $null = Invoke-RelayGit $dir @('lfs','install','--local')
            $attributeRules = @()
            foreach ($ext in 'uasset','umap') {
                $filter = (Invoke-RelayGit $dir @('check-attr','filter','--',"probe.$ext")).Lines[-1]
                if ($filter -match ': filter: unspecified$') { $attributeRules += "*.$ext filter=lfs diff=lfs merge=lfs -text" }
                elseif ($filter -notmatch ': filter: lfs$') { throw "Existing .$ext filter conflicts with Git LFS. Resolve .gitattributes and rerun." }
            }
            $originals = @('.gitignore','.gitattributes' | Where-Object { Test-Path -LiteralPath (Join-Path $dir $_) })
            if ($originals.Count -and (Invoke-RelayGit $dir @('rev-parse','--verify','HEAD') -AllowFailure).Code -ne 0) {
                Invoke-RelayCheckpoint $dir $originals 'Preserve original project Git rules'
            }
            Add-RelayRules (Join-Path $dir '.gitignore') @('**/Binaries/','**/DerivedDataCache/','**/Intermediate/','**/Saved/','**/.vs/')
            Add-RelayRules (Join-Path $dir '.gitattributes') $attributeRules
        }
        $required = if ([IO.File]::Exists($Project)) { @([IO.Path]::GetFileName($Project)) }
            else { @(Get-ChildItem -LiteralPath $dir -Filter *.uproject -File | ForEach-Object Name) }
        foreach ($descriptor in $required) {
            if (Test-RelayGitIgnored $dir $descriptor) {
                throw "Project descriptor excluded by Git rules: $descriptor. Choose a tracked location or review the owning repository's ignore rules."
            }
        }
        Invoke-RelayCheckpoint $dir @('.') 'Project baseline before PlayableRelay changes [saved]'
        foreach ($descriptor in $required) {
            $entry = Invoke-RelayGit $dir @('ls-tree','HEAD','--',$descriptor) -AllowFailure
            if ($entry.Code -ne 0 -or !$entry.Lines.Count) {
                throw "Git HEAD does not contain $descriptor. Check repository scope before deploying."
            }
        }
        if (Test-Path -LiteralPath $marker) { [IO.File]::Delete($marker) }
    }
}

function Save-RelayHistory {
    param([Parameter(Mandatory)][string] $Project, [string[]] $Files, [string] $Message, [switch] $EditorSaved,
          [Alias('Playtested')][switch] $PlayerTested)
    $dir = Get-RelayProjectDirectory $Project
    $owner = Get-RelayVcs $dir
    if ($owner.Kind -ne 'Git') { throw "Project owner is $($owner.Kind). Use its existing save workflow, or initialize an unmanaged project." }
    $scope = @(Get-RelayFileScope $dir $Files)
    if ([string]::IsNullOrWhiteSpace($Message)) { throw 'Give the save a descriptive -Message.' }
    Assert-RelayEditorSaved $dir -EditorSaved:$EditorSaved
    $evidence = if ($PlayerTested) { 'playtested' } else { 'saved' }
    Use-RelayHistoryLock $dir { Invoke-RelayCheckpoint $dir $scope "$Message [$evidence]" }
}

function Show-RelayHistory {
    param([Parameter(Mandatory)][string] $Project)
    $dir = Get-RelayProjectDirectory $Project
    $owner = Get-RelayVcs $dir
    if ($owner.Kind -ne 'Git') { throw "Project owner is $($owner.Kind). Inspect its native history." }
    (Invoke-RelayGit $dir @('log','-50','--date=iso-local','--pretty=format:%h %ad %s','--','.')).Lines
}

function Test-RelayRestoreAssets {
    param([string] $Directory, [string] $Commit, [string[]] $Scope)
    $listing = (Invoke-RelayGit $Directory (@('ls-tree','-r','-l',$Commit,'--') + $Scope)).Lines
    $tracked = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($current in (Invoke-RelayGit $Directory (@('ls-files','--cached','--') + $Scope)).Lines) {
        $null = Get-RelayFileScope $Directory @($current)
        $null = $tracked.Add($current)
    }
    $media = $null
    foreach ($line in $listing) {
        if ($line -notmatch '^\d+ blob ([a-f0-9]+)\s+(\d+)\t(.+)$') { continue }
        $blob, $size, $name = $Matches[1], [long]$Matches[2], $Matches[3]
        $null = Get-RelayFileScope $Directory @($name)
        $destination = Join-Path $Directory $name
        if (Test-Path -LiteralPath $destination -PathType Container) { throw "A directory occupies the target file path: $name" }
        if (!$tracked.Contains($name) -and (Test-Path -LiteralPath $destination -PathType Leaf) -and
            (Test-RelayGitIgnored $Directory $name)) {
            throw "An ignored local file occupies the restore path: $name. Move or preserve it first."
        }
        if ($size -gt 1024 -or $size -lt 100) { continue }
        $body = (Invoke-RelayGit $Directory @('cat-file','blob',$blob)).Lines
        if (!$body.Count -or $body[0] -ne 'version https://git-lfs.github.com/spec/v1') { continue }
        $oidLine = $body | Where-Object { $_ -match '^oid sha256:[a-f0-9]{64}$' } | Select-Object -First 1
        if (!$oidLine) { throw "Invalid LFS pointer for $name at $Commit" }
        $oid = $oidLine.Substring(11)
        if (!$media) {
            $envLine = (Invoke-RelayGit $Directory @('lfs','env')).Lines | Where-Object { $_ -like 'LocalMediaDir=*' } | Select-Object -First 1
            if (!$envLine) { throw 'Git LFS media directory unavailable. Install Git LFS and retry.' }
            $media = $envLine.Substring(14)
        }
        $object = Join-Path $media ($oid.Substring(0,2) + '/' + $oid.Substring(2,2) + '/' + $oid)
        if (!(Test-Path -LiteralPath $object -PathType Leaf) -or (Get-FileHash -LiteralPath $object -Algorithm SHA256).Hash -ine $oid) {
            throw "LFS body missing or damaged for $name at $Commit. Fetch LFS objects for this revision, then retry."
        }
        [pscustomobject]@{ Name=$name; Hash=$oid; Object=$object }
    }
}

function Restore-RelayHistory {
    param([Parameter(Mandatory)][string] $Project, [string] $Revision, [string[]] $Files, [switch] $WholeProject, [switch] $EditorSaved)
    $dir = Get-RelayProjectDirectory $Project
    $owner = Get-RelayVcs $dir
    if ($owner.Kind -ne 'Git') { throw "Project owner is $($owner.Kind). Use its native recovery workflow." }
    if (!$Revision -or (($Files.Count -gt 0) -eq [bool]$WholeProject)) { throw 'Select -Revision and either -Files or the explicitly confirmed -WholeProject.' }
    $scope = if ($WholeProject) { @('.') } else { @(Get-RelayFileScope $dir $Files) }
    Assert-RelayEditorSaved $dir -EditorSaved:$EditorSaved
    Use-RelayHistoryLock $dir {
        $commit = (Invoke-RelayGit $dir @('rev-parse','--verify','--end-of-options',"$Revision^{commit}")).Lines[-1]
        $assets = @(Test-RelayRestoreAssets $dir $commit $scope)
        Invoke-RelayCheckpoint $dir $scope 'Before restoring selected project files [saved]'
        $null = Invoke-RelayGit $dir (@('restore',"--source=$commit",'--staged','--worktree','--') + $scope)
        foreach ($asset in $assets) {
            $path = Join-Path $dir $asset.Name
            if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ine $asset.Hash) {
                # Restore real bytes even when a user has set GIT_LFS_SKIP_SMUDGE.
                [IO.File]::Copy($asset.Object,$path,$true)
            }
        }
        Invoke-RelayCheckpoint $dir $scope "Restore from $commit [saved]"
        Write-Output "RESTORED source=$commit"
    }
}
