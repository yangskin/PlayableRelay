[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('plan-remove-environment','remove-environment','record-new-cache')][string]$Action,
    [ValidateSet('Project','UserTools')][string]$Scope = 'Project',
    [string]$ProjectDirectory,
    [string]$PlanSha256,
    [string]$ReportPath,
    [string]$OwnedPath,
    [switch]$IncludeDownloads, [switch]$StopGitService,
    [string]$ReferenceDirectory,
    [string]$ReferenceManifestSha256
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$nativeModules = Join-Path $PSHOME 'Modules'
$env:PSModulePath = $nativeModules + ';' + $env:PSModulePath

function Get-HashText([string]$Text) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text)))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
function Get-RemovalIOPath([string]$Path) {
    $absolute=[IO.Path]::GetFullPath($Path)
    if ($absolute.StartsWith('\\?\')) { return $absolute }
    if ($absolute.StartsWith('\\')) { return '\\?\UNC\'+$absolute.Substring(2) }
    return '\\?\'+$absolute
}
function Assert-NoLinks([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    $part = $full
    while ($part) {
        $io=Get-RemovalIOPath $part
        if ([IO.File]::Exists($io) -or [IO.Directory]::Exists($io)) {
            if (([IO.File]::GetAttributes($io) -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw "Reparse point rejected: $part" }
        }
        $parent = [IO.Path]::GetDirectoryName($part)
        if (!$parent -or $parent -eq $part) { break }
        $part = $parent
    }
}
function Get-Tree([string]$Base) {
    Assert-NoLinks $Base
    $items = New-Object System.Collections.Generic.List[object]
    $pending = New-Object System.Collections.Generic.Stack[string]
    $pending.Push($Base)
    while ($pending.Count) {
        $dir = $pending.Pop()
        Assert-NoLinks $dir
        $directory=[IO.DirectoryInfo]::new((Get-RemovalIOPath $dir))
        foreach ($item in $directory.EnumerateFileSystemInfos()) {
            $child=[IO.Path]::Combine($dir,$item.Name)
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse point rejected: $child" }
            if ($item.Attributes -band [IO.FileAttributes]::Directory) { $pending.Push($child) }
            else {
                $relative = $child.Substring($Base.Length).TrimStart('\','/')
                $items.Add([ordered]@{relative=$relative;bytes=[long]$item.Length;createdTicks=$item.CreationTimeUtc.Ticks;modifiedTicks=$item.LastWriteTimeUtc.Ticks;sha256=(Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()})
            }
        }
    }
    return @($items | Sort-Object relative)
}
function Test-ProcessUse([string]$Path) {
    # Fail closed if process command lines cannot be inspected.
    $processes = @(Get-CimInstance Win32_Process -ErrorAction Stop)
    foreach ($process in $processes) {
        if (($process.ExecutablePath -and $process.ExecutablePath.StartsWith($Path + '\',[StringComparison]::OrdinalIgnoreCase)) -or
            ($process.CommandLine -and $process.CommandLine.IndexOf($Path,[StringComparison]::OrdinalIgnoreCase) -ge 0)) { return $true }
    }
    return $false
}
function Remove-EmptyTree([string]$Directory) {
    Assert-NoLinks $Directory
    $info=[IO.DirectoryInfo]::new((Get-RemovalIOPath $Directory))
    foreach ($item in $info.EnumerateFileSystemInfos()) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Reparse point rejected: $($item.FullName)" }
        if ($item.Attributes -band [IO.FileAttributes]::Directory) { Remove-EmptyTree ([IO.Path]::Combine($Directory,$item.Name)) }
    }
    Assert-NoLinks $Directory
    if (!@($info.EnumerateFileSystemInfos()).Count) { $info.Delete($false) }
}
function Add-Candidate([string]$Path, [string]$Kind, [hashtable]$Expected, [bool]$Partial = $false, $Inventory) {
    if (![IO.Directory]::Exists((Get-RemovalIOPath $Path))) { return }
    $path = [IO.Path]::GetFullPath($Path).TrimEnd('\')
    $tree = if ($null -eq $Inventory) { @(Get-Tree $path) } else { $Inventory }
    $tree = @($tree)
    if (!$Partial -and $tree.Count -ne $Expected.Count) { $script:retained.Add([ordered]@{path=$path;reason='unverified_extra_or_missing_files'}); return }
    $selected = New-Object System.Collections.Generic.List[object]
    $mismatch = $false
    $seen = @{}
    foreach ($entry in $tree) {
        $key = $entry.relative.Replace('\','/')
        $seen[$key]=$true
        if (!$Expected.ContainsKey($key) -or $Expected[$key] -ine $entry.sha256) {
            if (!$Partial) { $script:retained.Add([ordered]@{path=$path;reason='ownership_or_content_mismatch'}); return }
            $script:retained.Add([ordered]@{path=(Join-Path $path $entry.relative);reason='unrecorded_or_changed_file'})
            if ($Expected.ContainsKey($key)) { $mismatch = $true }
            continue
        }
        $selected.Add($entry)
    }
    if ($Partial) {
        foreach ($key in $Expected.Keys) { if (!$seen.ContainsKey($key)) { $mismatch=$true; break } }
        if ($mismatch) { $selected = [Collections.Generic.List[object]]@($selected | Where-Object { $_.relative -ne '.relay-removal-ownership.json' }) }
    }
    if (!$selected.Count) { return }
    if (Test-ProcessUse $path) { $script:retained.Add([ordered]@{path=$path;reason='in_use'}); return }
    $sum = [long]0; foreach ($entry in $selected) { $sum += $entry.bytes }
    # Keep ownership manifests until their payload has been processed.
    $ordered=@($selected.ToArray() | Sort-Object @{Expression={ [int]($_.relative -in 'release-manifest.json','.relay-removal-ownership.json') }},relative)
    $script:candidates.Add([ordered]@{path=$path;kind=$Kind;bytes=$sum;files=$ordered;observedFiles=$tree})
}
function Get-RecordPaths {
    $paths = @()
    if ($ProjectDirectory) {
        $project = [IO.Path]::GetFullPath($ProjectDirectory).TrimEnd('\')
        $lock = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'offline\dev-mcp.lock.json') | ConvertFrom-Json
        $base = Join-Path $project '.playablerelay\mcp'
        $paths += (Join-Path $base ('memory-' + $lock.memory.revision))
        $paths += (Join-Path $base ('editor-' + $lock.editor.revision))
        $paths += (Join-Path $base 'python-packages')
    }
    if ($Scope -eq 'UserTools') {
        $py = (Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'offline\tool-python.lock.json') | ConvertFrom-Json).standalone_archive
        $paths += (Join-Path $env:LOCALAPPDATA ('PlayableRelay\runtimes\python-' + $py.version))
    }
    return @($paths | ForEach-Object { [IO.Path]::GetFullPath($_).TrimEnd('\') })
}
function Add-RecordedCandidate([string]$Path) {
    if (![IO.Directory]::Exists((Get-RemovalIOPath $Path))) { return }
    Assert-NoLinks $Path
    $marker = Join-Path $Path '.relay-removal-ownership.json'
    $markerIO=Get-RemovalIOPath $marker
    if (![IO.File]::Exists($markerIO)) { $script:retained.Add([ordered]@{path=$Path;reason='ownership_record_unavailable'}); return }
    Assert-NoLinks $marker
    $record = [IO.File]::ReadAllText($markerIO) | ConvertFrom-Json
    if ($record.schema -ne 1 -or $record.path -ine $Path -or !$record.files) { throw "Invalid ownership record: $marker" }
    $expected = @{}
    foreach ($entry in $record.files) {
        if ($entry.relative -notmatch '^[^:]+$' -or $entry.relative -match '(^|[\\/])\.\.([\\/]|$)' -or $entry.sha256 -notmatch '^[a-f0-9]{64}$') { throw "Invalid ownership entry: $marker" }
        $expected[$entry.relative.Replace('\','/')] = $entry.sha256
    }
    $expected['.relay-removal-ownership.json'] = (Get-FileHash -LiteralPath $markerIO -Algorithm SHA256).Hash
    Add-Candidate $Path 'recorded_cache' $expected $true
}
function Add-CompilerCache([string]$ProjectRoot) {
    $registration=Join-Path $ProjectRoot '.playablerelay/project.json'
    if (!(Test-Path -LiteralPath $registration -PathType Leaf)) { return }
    Assert-NoLinks $registration
    $state=Get-Content -Raw -Encoding UTF8 -LiteralPath $registration | ConvertFrom-Json
    if ($state.id -notmatch '^[0-9a-f]{32}$' -or $state.schema -ne 1) { return }
    $descriptors=@(Get-ChildItem -LiteralPath $ProjectRoot -Filter '*.uproject' -File | Where-Object { !$state.projectFile -or $_.Name -eq $state.projectFile })
    if ($descriptors.Count -ne 1) { return }
    Assert-NoLinks $descriptors[0].FullName
    $moduleNames=@()
    $targets=@()
    $buildDir=Join-Path $ProjectRoot 'Intermediate/Build/Win64'
    foreach ($targetDir in @(Get-ChildItem -LiteralPath $buildDir -Directory -ErrorAction SilentlyContinue)) {
        if ($targetDir.Name -notmatch '^[A-Za-z_][A-Za-z0-9_]*Editor$') { continue }
        $manifest=Join-Path $targetDir.FullName ($targetDir.Name + '.uhtmanifest')
        if (!(Test-Path -LiteralPath $manifest -PathType Leaf)) { continue }
        Assert-NoLinks $manifest
        $build=Get-Content -Raw -LiteralPath $manifest -Encoding UTF8 | ConvertFrom-Json
        if ($build.TargetName -ne $targetDir.Name) { continue }
        foreach ($module in $build.Modules) {
            if ($module.Name -notmatch '^[A-Za-z_][A-Za-z0-9_]*$') { continue }
            $source=Join-Path $ProjectRoot ('Source/' + $module.Name)
            if ($module.BaseDirectory -ine $source -or !(Test-Path -LiteralPath $source -PathType Container)) { continue }
            $targets+=$targetDir.Name
            $moduleNames+=$module.Name
        }
    }
    if (!$targets.Count) { return }
    $targetPattern='^(?:x64/)?(?:' + (($targets + 'UnrealEditor') -join '|') + ')/(?:Development|DebugGame|Debug|Shipping)/.+\.(?:pch|obj|pdb|lib|exp|ilk)$'
    $symbols=@($moduleNames + 'UEEditorMCP' | ForEach-Object { "UnrealEditor-$_.pdb" })
    $git=Get-Command git.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (!$git) {
        $script:retained.Add([ordered]@{path=(Join-Path $ProjectRoot 'Intermediate/Build');reason='git_required_to_identify_ignored_build_outputs'})
        return
    }
    $toplevel=(& $git.Source -C $ProjectRoot rev-parse --show-toplevel)
    if ($LASTEXITCODE -or [IO.Path]::GetFullPath($toplevel) -ine $ProjectRoot) { return }
    foreach ($relative in 'Intermediate/Build/Win64','Plugins/UEEditorMCP/Intermediate/Build/Win64','Binaries/Win64','Plugins/UEEditorMCP/Binaries/Win64') {
        $dir=Join-Path $ProjectRoot $relative
        if (![IO.Directory]::Exists((Get-RemovalIOPath $dir))) { continue }
        $ignored=@(& $git.Source -c core.quotePath=false -C $ProjectRoot ls-files --others --ignored --exclude-standard -- $relative)
        if ($LASTEXITCODE) { throw 'Could not establish Git ownership of compiler outputs.' }
        $approved=@{}
        foreach ($name in $ignored) {
            if (!$name.StartsWith($relative+'/')) { continue }
            $leaf=$name.Substring($relative.Length+1)
            if ($relative -like '*Intermediate/*') {
                if ($leaf -notmatch $targetPattern) { continue }
            } elseif ($leaf -notin $symbols) { continue }
            $approved[$leaf]=$true
        }
        if (!$approved.Count) { continue }
        $tree=@(Get-Tree $dir)
        $expected=@{}
        foreach ($entry in $tree) {
            $key=$entry.relative.Replace('\','/')
            if ($approved.ContainsKey($key)) { $expected[$key]=$entry.sha256 }
        }
        Add-Candidate $dir 'ignored_compiler_output' $expected $true $tree
    }
}
function Get-Plan {
    if ($Scope -eq 'UserTools' -and $ProjectDirectory) { throw 'UserTools is a per-user scope. Omit -ProjectDirectory or plan the project separately.' }
    if ($ReferenceManifestSha256 -and !$ReferenceDirectory) { throw 'Supply the directory containing the verified reference manifest.' }
    $script:candidates = New-Object System.Collections.Generic.List[object]
    $script:retained = New-Object System.Collections.Generic.List[object]
    $project = $null
    if ($ProjectDirectory) {
        $project = [IO.Path]::GetFullPath($ProjectDirectory).TrimEnd('\')
        if (![IO.Directory]::Exists((Get-RemovalIOPath $project))) { throw "Project directory does not exist: $project" }
        Assert-NoLinks $project
        $openEditors=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {
            $_.CommandLine -and $_.CommandLine.Replace('/','\').IndexOf(($project+'\'),[StringComparison]::OrdinalIgnoreCase) -ge 0
        })
        if ($openEditors.Count) { throw 'project_editor_active: save your work and close the bound editor through the project MCP, then replan.' }
        Add-CompilerCache $project
        $runtime = Join-Path $project '.playablerelay\runtime'
        $referenceRoot = $root
        if ($ReferenceDirectory) {
            if ($ReferenceManifestSha256 -notmatch '^[a-fA-F0-9]{64}$') { throw 'ReferenceDirectory requires an independently verified ReferenceManifestSha256.' }
            $referenceRoot = [IO.Path]::GetFullPath($ReferenceDirectory)
        }
        $reference = Join-Path $referenceRoot 'release-manifest.json'
        if ([IO.Path]::GetFullPath($referenceRoot).TrimEnd('\') -ieq [IO.Path]::GetFullPath($runtime).TrimEnd('\')) {
            throw 'Run removal from a separate verified release or standalone initialization Skill.'
        }
        if ([IO.Directory]::Exists((Get-RemovalIOPath $runtime)) -and [IO.File]::Exists((Get-RemovalIOPath $reference))) {
            Assert-NoLinks $reference
            $referenceIO=Get-RemovalIOPath $reference
            $referenceHash=(Get-FileHash -LiteralPath $referenceIO -Algorithm SHA256).Hash
            if ($ReferenceDirectory -and $referenceHash -ine $ReferenceManifestSha256) { throw 'Reference manifest SHA-256 mismatch.' }
            $manifest = [IO.File]::ReadAllText($referenceIO) | ConvertFrom-Json
            $expected = @{}
            foreach ($prop in $manifest.files.PSObject.Properties) {
                if ($prop.Name -notmatch '^[A-Za-z0-9_.\-/]+$' -or $prop.Name -match '(^|/)\.\.(/|$)') { throw 'Invalid release manifest path.' }
                $expected[$prop.Name] = [string]$prop.Value
            }
            $expected['release-manifest.json'] = $referenceHash
            $embedded=Get-RemovalIOPath ([IO.Path]::Combine($runtime,'release-manifest.json'))
            if ([IO.File]::Exists($embedded) -and (Get-FileHash -LiteralPath $embedded).Hash -ieq $referenceHash) {
                Add-Candidate $runtime 'project_runtime' $expected $true
            } else { $script:retained.Add([ordered]@{path=$runtime;reason='matching_release_reference_required'}) }
        } elseif ([IO.Directory]::Exists((Get-RemovalIOPath $runtime))) { $script:retained.Add([ordered]@{path=$runtime;reason='release_manifest_unavailable'}) }
    }
    if ($Scope -eq 'Project' -and !$project) { throw 'Project scope requires -ProjectDirectory.' }
    if ($Scope -eq 'UserTools') {
        $base = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'PlayableRelay'))
        Assert-NoLinks $base
        $uv = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'offline\uv.lock.json') | ConvertFrom-Json
        Add-Candidate (Join-Path $base ("runtimes\uv-" + $uv.version)) 'shared_uv' @{ 'uv.exe'=[string]$uv.executable_sha256 }
        $media = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'offline\media-tools.lock.json') | ConvertFrom-Json
        Add-Candidate (Join-Path $base ("media\" + $media.sha256)) 'shared_media' @{ 'ffmpeg.exe'=[string]$media.executables.'ffmpeg.exe'; 'ffprobe.exe'=[string]$media.executables.'ffprobe.exe' }
        if ($IncludeDownloads) {
            $mcpLock=Get-Content -Raw -LiteralPath (Join-Path $root 'offline/dev-mcp.lock.json') | ConvertFrom-Json
            $toolLock=(Get-Content -Raw -LiteralPath (Join-Path $root 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive
            $serviceLock=Get-Content -Raw -LiteralPath (Join-Path $root 'offline/gitea.lock.json') | ConvertFrom-Json
            $gitLock=Get-Content -Raw -LiteralPath (Join-Path $root 'offline/toolchain-git.lock.json') | ConvertFrom-Json
            $expected=@{}
            foreach ($entry in @($uv,$media,$mcpLock.editor,$mcpLock.memory,$toolLock,$serviceLock,$gitLock.git,$gitLock.lfs)) {
                $name=if ($entry.filename) { $entry.filename } else { $entry.file }
                if ($name) { $expected[$name]=$entry.sha256 }
            }
            Add-Candidate (Join-Path $base 'downloads') 'verified_downloads' $expected $true
            $mediaDownloads=@{}
            $mediaDownloads[$media.file]=$media.sha256
            Add-Candidate (Join-Path $base 'media/downloads') 'verified_downloads' $mediaDownloads $true
        }
        if ($StopGitService) {
            . (Join-Path $PSScriptRoot 'gitea.ps1')
            $service=Get-RelayGiteaState
            if ($service.ProcessActive -and !$service.Running) { throw 'Managed Gitea is transitioning. Retry when it is ready.' }
            $servicePid=[int]$service.Pid
        }
        $script:retained.Add([ordered]@{path=(Join-Path $base 'gitea');reason='private_repositories_and_service_data_retained'})
    }
    foreach ($cache in @(Get-RecordPaths)) { Add-RecordedCandidate $cache }
    $script:retained.Add([ordered]@{path='system';reason='shared_git_compilers_visual_studio_and_unreal_retained'})
    return [ordered]@{scope=$Scope;projectDirectory=$project;stopGitService=[bool]$StopGitService;servicePid=[int]$servicePid;includeDownloads=[bool]$IncludeDownloads;sharedImpact=($Scope -eq 'UserTools');candidates=@($script:candidates.ToArray());retained=@($script:retained.ToArray())}
}
function Assert-ReportSafe([string]$Report) {
    Assert-NoLinks $Report
    $protected = @($root, (Join-Path $env:LOCALAPPDATA 'PlayableRelay'))
    if ($ProjectDirectory) { $protected += (Join-Path ([IO.Path]::GetFullPath($ProjectDirectory)) '.playablerelay') }
    if ($ReferenceDirectory) { $protected += [IO.Path]::GetFullPath($ReferenceDirectory) }
    foreach ($base in $protected) {
        $full = [IO.Path]::GetFullPath($base).TrimEnd('\')
        if ($Report.Equals($full,[StringComparison]::OrdinalIgnoreCase) -or $Report.StartsWith($full + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Report path is inside a managed or reference directory.' }
    }
}
function Write-Result($Result) {
    $json = $Result | ConvertTo-Json -Depth 20
    if ($ReportPath) {
        $report = [IO.Path]::GetFullPath($ReportPath)
        Assert-ReportSafe $report
        foreach ($candidate in $Result.candidates) { if ($report.StartsWith($candidate.path + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Report path cannot be inside a removal candidate.' } }
        [IO.File]::WriteAllText($report, $json, (New-Object Text.UTF8Encoding $false))
    }
    Write-Output $json
}
try {
    if ($Action -eq 'record-new-cache') {
        # The installer must call this only for a freshly created, exclusively managed directory,
        # before making it available to users. Never enroll a reused or legacy directory.
        if (!$OwnedPath) { throw 'record-new-cache requires -OwnedPath.' }
        $path = [IO.Path]::GetFullPath($OwnedPath).TrimEnd('\')
        if ($path -notin @(Get-RecordPaths)) { throw 'Cache is outside the fixed managed paths.' }
        if (![IO.Directory]::Exists((Get-RemovalIOPath $path))) { throw 'New cache directory does not exist.' }
        $marker = Join-Path $path '.relay-removal-ownership.json'
        $markerIO=Get-RemovalIOPath $marker
        if ([IO.File]::Exists($markerIO)) { throw 'Ownership record already exists.' }
        $files = @(Get-Tree $path)
        if (!$files.Count) { throw 'Empty cache cannot be enrolled.' }
        $record = [ordered]@{schema=1;path=$path;files=$files} | ConvertTo-Json -Depth 20
        $stream = [IO.File]::Open($markerIO,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try { $bytes=[Text.Encoding]::UTF8.GetBytes($record); $stream.Write($bytes,0,$bytes.Length) } finally { $stream.Dispose() }
        Write-Output ([ordered]@{status='recorded';path=$path;files=$files.Count} | ConvertTo-Json)
        exit 0
    }
    if (($IncludeDownloads -or $StopGitService) -and $Scope -ne 'UserTools') { throw 'Shared tool options require UserTools scope.' }
    $plan = Get-Plan
    if ($ReportPath) { Assert-ReportSafe ([IO.Path]::GetFullPath($ReportPath)) }
    $digest = Get-HashText ($plan | ConvertTo-Json -Depth 20 -Compress)
    $plannedBytes=[long]0; foreach ($candidate in $plan.candidates) { $plannedBytes += $candidate.bytes }
    $targets=@(foreach ($item in $plan.candidates) { [ordered]@{path=$item.path;kind=$item.kind;bytes=$item.bytes;fileCount=$item.files.Count} })
    $result = [ordered]@{schema=1;status='planned';planSha256=$digest;scope=$plan.scope;projectDirectory=$plan.projectDirectory;sharedImpact=$plan.sharedImpact;stopGitService=$plan.stopGitService;servicePid=$plan.servicePid;includeDownloads=$plan.includeDownloads;plannedBytes=$plannedBytes;candidates=$targets;retained=$plan.retained;deletedBytes=[long]0;deletedFiles=0;errors=@()}
    if ($Action -eq 'remove-environment') {
        if (!$PlanSha256 -or $PlanSha256 -notmatch '^[a-fA-F0-9]{64}$' -or $PlanSha256 -ine $digest) { throw 'stale_plan: plan digest missing or changed; request a new plan.' }
        $result.status = 'completed'
        if ($plan.servicePid) {
            . (Join-Path $PSScriptRoot 'gitea.ps1')
            Invoke-RelayGitea -Action stop -ExpectedPid $plan.servicePid | Out-Null
        }
        if ($Scope -eq 'Project' -and $plan.candidates.Count) {
            $registration=Join-Path $plan.projectDirectory '.playablerelay/project.json'
            $receipt=Join-Path $plan.projectDirectory 'Saved/PlayableRelay/environment-ready.json'
            if ([IO.File]::Exists((Get-RemovalIOPath $registration)) -and [IO.File]::Exists((Get-RemovalIOPath $receipt))) {
                Assert-NoLinks $receipt
                $registered=[IO.File]::ReadAllText((Get-RemovalIOPath $registration)) | ConvertFrom-Json
                $verified=[IO.File]::ReadAllText((Get-RemovalIOPath $receipt)) | ConvertFrom-Json
                if ($registered.id -and $verified.projectId -eq $registered.id -and $verified.status -eq 'ready') {
                    [IO.File]::Delete((Get-RemovalIOPath $receipt))
                }
            }
        }
        foreach ($candidate in $plan.candidates) {
            try {
                # Recheck the complete inventory immediately before touching this candidate.
                $now = @(Get-Tree $candidate.path)
                if ((Get-HashText ($now | ConvertTo-Json -Depth 20 -Compress)) -ne (Get-HashText ($candidate.observedFiles | ConvertTo-Json -Depth 20 -Compress)) -or (Test-ProcessUse $candidate.path)) { throw 'candidate_changed_or_in_use' }
                foreach ($file in $candidate.files) {
                    $target = [IO.Path]::GetFullPath((Join-Path $candidate.path $file.relative))
                    if (!$target.StartsWith($candidate.path + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'path_outside_candidate' }
                    Assert-NoLinks $target
                    $targetIO=Get-RemovalIOPath $target
                    $current = [IO.FileInfo]::new($targetIO)
                    if ($current.CreationTimeUtc.Ticks -ne $file.createdTicks -or $current.LastWriteTimeUtc.Ticks -ne $file.modifiedTicks -or $current.Length -ne $file.bytes) { throw 'file_changed' }
                    if ((Get-FileHash -LiteralPath $targetIO -Algorithm SHA256).Hash -ine $file.sha256) { throw 'file_changed' }
                    [IO.File]::Delete($targetIO)
                    $result.deletedBytes += $file.bytes
                    $result.deletedFiles++
                }
                # Empty directories only; never recursively delete unknown content.
                Remove-EmptyTree $candidate.path
            } catch { $result.status='partial'; $result.errors += [ordered]@{path=$candidate.path;message=$_.Exception.Message;recovery='Inspect remaining files and rerun plan; no unverified content was intentionally removed.'} }
        }
    }
    Write-Result $result
    if ($result.status -eq 'partial') { exit 1 }
} catch {
    $message=$_.Exception.Message
    $code=if ($message -like 'stale_plan:*') { 'stale_plan' } else { 'removal_failed' }
    $failure=[ordered]@{status='failed';error=$code;message=$message;scope=$Scope;projectDirectory=$ProjectDirectory;recovery='Inspect the reported path and create a new plan.'}
    $json=$failure | ConvertTo-Json -Depth 8
    if ($ReportPath) { try { $report=[IO.Path]::GetFullPath($ReportPath); Assert-ReportSafe $report; if ($plan) { foreach ($candidate in $plan.candidates) { if ($report.StartsWith($candidate.path + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Report path is inside a candidate.' } } }; [IO.File]::WriteAllText($report,$json,(New-Object Text.UTF8Encoding $false)) } catch { $failure['reportError']=$_.Exception.Message } }
    Write-Output ($failure | ConvertTo-Json -Depth 8)
    exit 1
}
