[CmdletBinding()]
param(
    [ValidateSet('All','Recovery','Ownership','Guards')][string] $Group='All',
    [string] $PackageRoot
)
$ErrorActionPreference = 'Stop'
if (!$PackageRoot) { $PackageRoot = Split-Path -Parent $PSScriptRoot }
. (Join-Path $PackageRoot 'scripts/history.ps1')

function Assert-Equal($actual,$expected,[string] $label) {
    if ("$actual" -cne "$expected") { throw "$label expected '$expected', got '$actual'" }
}
function Expect-Failure([scriptblock] $Action,[string] $pattern) {
    try { & $Action | Out-Null } catch {
        if ($_.Exception.Message -match $pattern) { return }
        throw
    }
    throw "Expected failure matching $pattern"
}
function New-Fixture([string] $name) {
    $dir = Join-Path $scratch $name
    $null = [IO.Directory]::CreateDirectory($dir)
    [IO.File]::WriteAllText((Join-Path $dir 'Game.uproject'),'{}')
    return $dir
}
function Git-Line([string] $dir,[string[]] $arguments) {
    ((Invoke-RelayGit $dir $arguments).Lines -join "`n")
}
function Write-Sample([string] $file, [int] $seedValue) {
    $data = New-Object byte[] 40960
    [Random]::new($seedValue).NextBytes($data)
    [IO.File]::WriteAllBytes($file,$data)
}
function Test-Recovery {
    $dir = New-Fixture 'Game (local)'
    $map = Join-Path $dir 'Room.umap'
    $material = Join-Path $dir 'Cube Color.uasset'
    Write-Sample $map 1
    Write-Sample $material 2
    $color1 = (Get-FileHash -LiteralPath $material).Hash
    [IO.File]::WriteAllText((Join-Path $dir 'Game.cpp'),'code one')
    $null = [IO.Directory]::CreateDirectory((Join-Path $dir 'Saved'))
    [IO.File]::WriteAllText((Join-Path $dir 'Saved/local.log'),'editor cache')
    Initialize-RelayHistory $dir -EditorSaved
    $base = Git-Line $dir @('rev-parse','HEAD')
    if (!(Git-Line $dir @('log','-1','--format=%s')).EndsWith(' [saved]')) { throw 'Ordinary save must keep the saved marker.' }
    Assert-Equal (Git-Line $dir @('branch','--show-current')) main 'personal main branch'
    Assert-Equal (Git-Line $dir @('ls-files','Saved/local.log')) '' 'ignored cache'
    if ((Git-Line $dir @('show','HEAD:Cube Color.uasset')) -notmatch 'oid sha256:') { throw 'Git did not store LFS pointer' }
    Initialize-RelayHistory $dir -EditorSaved
    Assert-Equal (Git-Line $dir @('rev-parse','HEAD')) $base 'idempotent baseline'
    Write-Sample $map 3
    Write-Sample $material 4
    $position = (Get-FileHash -LiteralPath $map).Hash
    $color2 = (Get-FileHash -LiteralPath $material).Hash
    if ('Playtested' -notin (Get-Command Save-RelayHistory).Parameters['PlayerTested'].Aliases) { throw 'Legacy playtest switch missing.' }
    Save-RelayHistory $dir -Files 'Room.umap','Cube Color.uasset' -Message 'Move cube and change color' -PlayerTested -EditorSaved
    Assert-Equal (Git-Line $dir @('log','-1','--format=%s')) 'Move cube and change color [playtested]' 'player-confirmed revision'
    $edited = Git-Line $dir @('rev-parse','HEAD')
    [IO.File]::WriteAllText((Join-Path $dir 'Game.cpp'),'work in progress')
    Restore-RelayHistory $dir -Revision $base -Files 'Cube Color.uasset' -EditorSaved
    Assert-Equal (Get-FileHash -LiteralPath $material).Hash $color1 'restore material bytes'
    Assert-Equal (Get-FileHash -LiteralPath $map).Hash $position 'retain world transform asset'
    Assert-Equal ([IO.File]::ReadAllText((Join-Path $dir 'Game.cpp'))) 'work in progress' 'retain unrelated edit'
    $null = Invoke-RelayGit $dir @('merge-base','--is-ancestor',$edited,'HEAD')
    # An independent clone must have the binaries in its LFS store and working tree.
    $clone = Join-Path $scratch 'Fresh clone'
    $null = Invoke-RelayNative git @('clone','--no-local','--',$dir,$clone)
    Assert-Equal (Get-FileHash -LiteralPath (Join-Path $clone 'Cube Color.uasset')).Hash $color1 'clone actual material'
    Assert-Equal (Get-FileHash -LiteralPath (Join-Path $clone 'Room.umap')).Hash $position 'clone actual map'
    [IO.File]::WriteAllText((Join-Path $dir 'keep me.txt'),'before full restore')
    Restore-RelayHistory $dir -Revision $edited -WholeProject -EditorSaved
    Assert-Equal (Get-FileHash -LiteralPath $material).Hash $color2 'whole restore material'
    Assert-Equal ([IO.File]::ReadAllText((Join-Path $dir 'Game.cpp'))) 'code one' 'whole restore code'
    Assert-Equal (Git-Line $dir @('show','HEAD~1:keep me.txt')) 'before full restore' 'save untracked work before full restore'
    Assert-Equal (Git-Line $dir @('status','--porcelain')) '' 'clean final worktree'
    'PASS Recovery'
}
function Test-Ownership {
    $dir = New-Fixture 'Parent repo/Game'
    $parent = Split-Path -Parent $dir
    $null = Invoke-RelayGit $parent @('init','-b','trunk','.')
    $sibling = Join-Path $parent 'unrelated.txt'
    [IO.File]::WriteAllText($sibling,'staged in parent')
    $null = Invoke-RelayGit $parent @('add','unrelated.txt')
    [IO.File]::WriteAllText($sibling,'also has unstaged edits')
    $owner = Get-RelayVcs $dir
    Assert-Equal $owner.Kind Git 'parent owner'
    Assert-Equal $owner.Root $parent 'parent root'
    Initialize-RelayHistory $dir -EditorSaved
    Assert-Equal (Test-Path -LiteralPath (Join-Path $dir '.git')) False 'nested Git avoided'
    Assert-Equal (Git-Line $parent @('ls-tree','--name-only','HEAD')) Game 'scoped baseline'
    Assert-Equal (Git-Line $parent @('show',':unrelated.txt')) 'staged in parent' 'parent index preserved'
    Assert-Equal (Git-Line $parent @('branch','--show-current')) trunk 'existing branch preserved'
    $ignored = New-Fixture 'Parent repo/dist/Ignored Game'
    [IO.File]::AppendAllText((Join-Path $parent '.git/info/exclude'),"`n/dist/`n")
    $beforeIgnored = Git-Line $parent @('rev-parse','HEAD')
    Expect-Failure { Initialize-RelayHistory (Join-Path $ignored 'Game.uproject') -EditorSaved } 'descriptor excluded by Git rules'
    Assert-Equal (Git-Line $parent @('rev-parse','HEAD')) $beforeIgnored 'ignored project fails before checkpoint'
    Assert-Equal (Test-Path -LiteralPath (Join-Path $ignored '.git')) False 'ignored project keeps parent ownership'
    $foreign = New-Fixture 'Legacy/Game'
    $legacy = Split-Path -Parent $foreign
    $null = [IO.Directory]::CreateDirectory((Join-Path $legacy '.svn'))
    Assert-Equal (Get-RelayVcs $foreign).Kind SVN 'parent SVN marker'
    Expect-Failure { Initialize-RelayHistory $foreign -EditorSaved } 'svn'
    Assert-Equal (Test-Path -LiteralPath (Join-Path $foreign '.git')) False 'unavailable SVN preserved'
    [IO.File]::WriteAllText((Join-Path $legacy '.p4config'),'P4CLIENT=fixture')
    Expect-Failure { Get-RelayVcs $foreign } 'overlapping'
    $p4 = New-Fixture 'Perforce/Game'
    [IO.File]::WriteAllText((Join-Path (Split-Path -Parent $p4) '.p4config'),'P4CLIENT=fixture')
    Assert-Equal (Get-RelayVcs $p4).Kind Perforce 'Perforce scope'
    if ((Get-Command svnadmin -ErrorAction SilentlyContinue) -and (Get-Command svn -ErrorAction SilentlyContinue)) {
        $svnRepo = Join-Path $scratch 'svn-repository'
        $svnCheckout = Join-Path $scratch 'svn-working-copy'
        $null = Invoke-RelayNative svnadmin @('create',$svnRepo)
        $svnUrl = ([Uri]$svnRepo).AbsoluteUri
        $null = Invoke-RelayNative svn @('checkout',$svnUrl,$svnCheckout)
        $svnProject = Join-Path $svnCheckout 'Game.uproject'
        [IO.File]::WriteAllText($svnProject,'{}')
        $null = Invoke-RelayNative svn @('add',$svnProject)
        $null = Invoke-RelayNative svn @('commit','-m','fixture',$svnCheckout)
        $null = Invoke-RelayNative svn @('update',$svnCheckout)
        Assert-Equal (Initialize-RelayHistory $svnProject -EditorSaved) 'BASELINE vcs=SVN revision=1' 'clean SVN version'
        [IO.File]::WriteAllText($svnProject,'edited')
        Expect-Failure { Initialize-RelayHistory $svnProject -EditorSaved } 'SVN has local changes'
        Assert-Equal ([IO.File]::ReadAllText($svnProject)) edited 'SVN pending work preserved'
    }
    'PASS Ownership'
}
function Test-Guards {
    $dir = New-Fixture 'Guard'
    $config = Join-Path $dir '.gitignore'
    [IO.File]::WriteAllText($config,".local`n")
    Initialize-RelayHistory $dir -EditorSaved
    Assert-Equal (Git-Line $dir @('show','HEAD~1:.gitignore')) '.local' 'original rules recoverable'
    foreach ($path in '../elsewhere','.git/config','/absolute','Game*.cpp') {
        Expect-Failure { Save-RelayHistory $dir -Files $path -Message 'invalid' -EditorSaved } 'literal path'
    }
    $project = Join-Path $dir 'Game.uproject'
    [IO.File]::WriteAllText($project,'version staged')
    $null = Invoke-RelayGit $dir @('add','Game.uproject')
    [IO.File]::WriteAllText($project,'version on disk')
    Expect-Failure { Save-RelayHistory $dir -Files 'Game.uproject' -Message 'partial' -EditorSaved } 'partially staged'
    Assert-Equal (Git-Line $dir @('show',':Game.uproject')) 'version staged' 'partial stage preserved'
    Assert-Equal ([IO.File]::ReadAllText($project)) 'version on disk' 'working state preserved'
    Expect-Failure { Restore-RelayHistory $dir -Revision HEAD -EditorSaved } 'either'
    $null = Invoke-RelayGit $dir @('restore','--staged','--worktree','--','Game.uproject')
    $art = Join-Path $dir 'missing.uasset'
    Write-Sample $art 11
    Save-RelayHistory $dir -Files 'missing.uasset' -Message 'asset v1' -EditorSaved
    $first = Git-Line $dir @('rev-parse','HEAD')
    $oid = (Get-FileHash -LiteralPath $art).Hash.ToLowerInvariant()
    Write-Sample $art 12
    $changed = (Get-FileHash -LiteralPath $art).Hash
    Save-RelayHistory $dir -Files 'missing.uasset' -Message 'asset v2' -EditorSaved
    $object = Join-Path $dir (".git/lfs/objects/" + $oid.Substring(0,2) + "/" + $oid.Substring(2,2) + "/" + $oid)
    [IO.File]::Delete($object)
    Expect-Failure { Restore-RelayHistory $dir -Revision $first -Files 'missing.uasset' -EditorSaved } 'LFS body missing'
    Assert-Equal (Get-FileHash -LiteralPath $art).Hash $changed 'data survives missing LFS object'
    'PASS Guards'
}
$tmpRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
$testName = 'playablerelay-history-' + [guid]::NewGuid().ToString('N')
$scratch = Join-Path $tmpRoot $testName
$null = [IO.Directory]::CreateDirectory($scratch)
try {
    if ($Group -in 'All','Ownership') { Test-Ownership }
    if ($Group -in 'All','Recovery') { Test-Recovery }
    if ($Group -in 'All','Guards') { Test-Guards }
} finally {
    $absolute = (Resolve-Path -LiteralPath $scratch).ProviderPath
    if ($absolute -ieq [IO.Path]::Combine($tmpRoot,$testName) -and [IO.Path]::GetDirectoryName($absolute) -ieq $tmpRoot) {
        Remove-Item -LiteralPath $absolute -Recurse -Force
    }
}
