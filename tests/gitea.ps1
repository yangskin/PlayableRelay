# Windows PowerShell 5.1 end-to-end release test. Uses a private, temporary
# Gitea instance and a loopback HTTP remote; requires Git for Windows and LFS.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $Archive,
    [Parameter(Mandatory)][string] $InstallerDirectory,
    [string] $EvidenceDirectory
)
$ErrorActionPreference = 'Stop'
# The runner may set a BOM-emitting UTF-8 encoding. Git requires the first stdin field to start with protocol=.
$OutputEncoding = [Text.UTF8Encoding]::new($false)
$zip = (Get-Item -LiteralPath $Archive).FullName
$installerDir = (Get-Item -LiteralPath $InstallerDirectory).FullName
$hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
$expected = (Get-Content -LiteralPath ($zip + '.sha256') -Raw).Trim().Split(' ')[0]
if ($hash -ine $expected) { throw 'Release archive digest mismatch.' }
$tmp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
$id = [guid]::NewGuid().ToString('N')
$fixture = Join-Path $tmp ("PlayableRelay-gitea-test-" + $id)
$bundle = Join-Path $fixture 'release'
$game = Join-Path $fixture 'Original game'
$clone = Join-Path $fixture 'Independent clone'
$profile = Join-Path $fixture 'Isolated user'
$instanceRoot = Join-Path $profile 'PlayableRelay/gitea'
$entry = Join-Path $bundle 'relay.cmd'
if (!$EvidenceDirectory) { $EvidenceDirectory = Join-Path $tmp ("PlayableRelay-gitea-evidence-" + $id) }
$evidence = [IO.Directory]::CreateDirectory($EvidenceDirectory).FullName
$reportPath = Join-Path $evidence ("gitea-" + $id.Substring(0,8) + ".json")
$report = [ordered]@{ package=$zip; sha256=$hash; steps=[ordered]@{} }
$originalEnv = @{}
foreach ($name in 'LOCALAPPDATA','GIT_CONFIG_GLOBAL','GIT_TERMINAL_PROMPT','GCM_INTERACTIVE','GIT_LFS_SKIP_SMUDGE','NO_PROXY','UE_5_8_ROOT') {
    $originalEnv[$name] = [Environment]::GetEnvironmentVariable($name)
}

function Call-Relay([string[]] $Arguments, [string] $ExpectedFailure) {
    $ErrorActionPreference = 'Continue'
    $result = @(& $entry @Arguments 2>&1 | ForEach-Object { "$_" })
    $code = $LASTEXITCODE
    $output = $result -join "`n"
    if ($ExpectedFailure) {
        if (!$code -or $output -notmatch $ExpectedFailure) { throw "Expected release command to fail with '$ExpectedFailure' (exit $code). $output" }
    } elseif ($code) { throw "relay.cmd $($Arguments[0]) exited $code. $output" }
    $output
}
function Call-Service([string] $Action, [string[]] $Options=@(), [string] $ExpectedFailure) {
    Call-Relay (@('git-service','-ServiceAction',$Action) + $Options) -ExpectedFailure $ExpectedFailure
}
function Call-Git([string[]] $Arguments, [string] $Directory=$fixture, [switch] $Authenticated) {
    $ErrorActionPreference = 'Continue'
    $prefix = if ($Authenticated) { @(Get-RelayGiteaGitArguments) } else { @() }
    $result = @(& git.exe @prefix -C $Directory @Arguments 2>&1 | ForEach-Object { "$_" })
    if ($LASTEXITCODE) { throw "git $($Arguments[0]) exited $LASTEXITCODE. $($result -join ' ')" }
    $result
}
function Run-Step([string] $Name,[scriptblock] $Body) {
    & $Body
    $report.steps[$Name] = 'passed'
    Write-Output "PASS $Name"
}
function Get-RepoUri([string] $Text) {
    if ($Text -notmatch '(?m)^GITEA_REPOSITORY\b[^\r\n]*?\burl=(http://[^\s]+)') { throw "Repository command did not return a clone URL. $Text" }
    $uri = [Uri]$Matches[1]
    if ($uri.Host -ne '127.0.0.1' -or $uri.Port -ne $port -or $uri.UserInfo -or !$uri.AbsolutePath.EndsWith('/seed-archive.git')) {
        throw 'Unexpected remote host, port, credentials or repository name in clone URL.'
    }
    return $uri
}
function Request-RepoApi([Uri] $Uri, [string] $Authorization) {
    $request = [Net.HttpWebRequest]::Create($Uri)
    $request.Proxy = $null
    $request.AllowAutoRedirect = $false
    $request.Timeout = 10000
    if ($Authorization) { $request.Headers['Authorization'] = $Authorization }
    try { $response = $request.GetResponse() }
    catch [Net.WebException] {
        $response = $_.Exception.Response
        if (!$response) { throw }
    }
    try {
        $reader = [IO.StreamReader]::new($response.GetResponseStream())
        try { return [pscustomobject]@{ Code=[int]$response.StatusCode; Text=$reader.ReadToEnd() } }
        finally { $reader.Dispose() }
    } finally { $response.Close() }
}

$canStop = $false
$repoName = 'seed-archive'
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
$listener.Start()
try { $port = $listener.LocalEndpoint.Port } finally { $listener.Stop() }
$options = @('-Offline','-InstallerDirectory',$installerDir,'-Port',"$port")
$report.port = $port
$report.evidence = $reportPath
Write-Output "GITEA_EVIDENCE=$reportPath"
try {
    $null = [IO.Directory]::CreateDirectory($profile)
    $env:LOCALAPPDATA = $profile
    $env:UE_5_8_ROOT = Join-Path $fixture 'missing-engine'
    $env:GIT_CONFIG_GLOBAL = Join-Path $fixture 'gitconfig'
    $env:GIT_TERMINAL_PROMPT = '0'
    $env:GCM_INTERACTIVE = 'Never'
    $env:GIT_LFS_SKIP_SMUDGE = $null
    $env:NO_PROXY = '127.0.0.1,localhost'
    Expand-Archive -LiteralPath $zip -DestinationPath $bundle
    . (Join-Path $bundle 'scripts/gitea.ps1')
    $null = Call-Git @('lfs','install','--skip-repo')
    $canStop = $true
    Run-Step 'Start isolated loopback service from extracted release' {
        $setup = Call-Service 'setup' $options
        if ($setup -notmatch '(?m)^GITEA_READY\b' -or !(Test-Path -LiteralPath $instanceRoot -PathType Container)) { throw "Service is not ready in the isolated profile. $setup" }
        $status = Call-Service 'status'
        if ($status -notmatch '(?im)^GITEA_STATUS\b[^\r\n]*running=true\b') { throw "Unexpected service status. $status" }
    }
    $remote = Get-RepoUri (Call-Service 'repository' @('-Name',$repoName))
    $report.remote = $remote.AbsoluteUri
    $repoPath = $remote.AbsolutePath.TrimStart('/')
    $api = [Uri]("http://127.0.0.1:$port/api/v1/repos/" + $repoPath.Substring(0,$repoPath.Length-4))
    Run-Step 'Verify private repository through the API and reject anonymous access' {
        $anonymous = Request-RepoApi $api
        if ($anonymous.Code -notin 401,403,404) { throw "Anonymous repository API returned $($anonymous.Code)." }
        $report.anonymousHttpStatus = $anonymous.Code
        $credentialArgs = @(Get-RelayGiteaGitArguments)
        $inputFields = "protocol=http`nhost=127.0.0.1:$port`npath=$repoPath`n`n"
        $credential = @($inputFields | & git.exe @credentialArgs credential fill)
        $secret = $credential | Where-Object { $_ -like 'password=*' } | Select-Object -First 1
        if ($LASTEXITCODE -or !$secret) { throw 'The repository-specific credential helper did not return a credential.' }
        try {
            $authenticated = Request-RepoApi $api ('token ' + $secret.Substring(9))
            if ($authenticated.Code -ne 200 -or ($authenticated.Text | ConvertFrom-Json).private -ne $true) {
                throw "Authenticated repository API did not confirm a private repository (HTTP $($authenticated.Code))."
            }
        } finally { $credential=$null; $secret=$null }
    }
    $mapRel = 'Content/Maps/RelayStart.umap'
    $seed = Get-Item -LiteralPath (Join-Path $bundle ("seed/" + $mapRel))
    $mapHash = (Get-FileHash -LiteralPath $seed.FullName).Hash
    $manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $bundle 'release-manifest.json') | ConvertFrom-Json
    if ($manifest.files.("seed/" + $mapRel) -ine $mapHash) { throw 'Released map differs from its manifest.' }
    $report.mapBytes = $seed.Length
    $report.mapSHA256 = $mapHash
    Run-Step 'Push seeded map to private HTTP remote using Git LFS' {
        $null = Call-Relay @('create','-PrepareOnly','-Destination',$game)
        $report.revision = @(Call-Git @('rev-parse','HEAD') $game)[-1]
        $pointer = (Call-Git @('show',("HEAD:" + $mapRel)) $game) -join "`n"
        if ($pointer -notmatch "oid sha256:$mapHash" -or $pointer -notmatch "size $($seed.Length)") { throw 'Seed commit does not contain the intended LFS pointer.' }
        $null = Call-Git @('remote','add','local-gitea',$remote.AbsoluteUri) $game
        $null = Call-Git @('push','local-gitea','HEAD:refs/heads/main') $game -Authenticated
        $refs = (Call-Git @('ls-remote',$remote.AbsoluteUri,'refs/heads/main') $fixture -Authenticated) -join "`n"
        if ($refs -notmatch $report.revision) { throw 'Gitea main does not contain the pushed commit.' }
    }
    $snapshot = Join-Path $fixture 'Offline snapshot'
    Run-Step 'Reuse and stop the same instance' {
        $null = Call-Service 'setup' $options
        $second = Get-RepoUri (Call-Service 'repository' @('-Name',$repoName))
        if ($second.AbsoluteUri -cne $remote.AbsoluteUri) { throw 'Repeated repository creation selected a different remote.' }
        $null = Call-Service 'backup' @('-BackupDirectory',$snapshot) 'stopped instance'
        if (Test-Path -LiteralPath $snapshot) { throw 'Live backup published an incomplete snapshot.' }
        $stopped = Call-Service 'stop'
        if ($stopped -notmatch '(?m)^GITEA_STOPPED\b') { throw "Unexpected stop result. $stopped" }
        $status = Call-Service 'status'
        if ($status -notmatch '(?im)^GITEA_STATUS\b[^\r\n]*running=false\b') { throw "Stopped instance still running. $status" }
    }
    Run-Step 'Back up a stopped instance and restore into an empty path' {
        $backup = Call-Service 'backup' @('-BackupDirectory',$snapshot)
        if ($backup -notmatch '(?m)^GITEA_SNAPSHOT_READY action=backup\b') { throw "Backup did not complete. $backup" }
        $receipt = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $snapshot 'snapshot.json') | ConvertFrom-Json
        $report.snapshotFiles = @($receipt.files.PSObject.Properties).Count
        $null = Call-Service 'restore' @('-BackupDirectory',$snapshot) 'exist'
        $src = (Resolve-Path -LiteralPath $instanceRoot).ProviderPath
        $dest = [IO.Path]::GetFullPath((Join-Path $fixture 'Original stopped instance'))
        $testRoot = (Resolve-Path -LiteralPath $fixture).ProviderPath
        if ($src -ine [IO.Path]::Combine($testRoot,'Isolated user','PlayableRelay','gitea') -or
            [IO.Path]::GetDirectoryName($dest) -ine $testRoot -or (Test-Path -LiteralPath $dest)) { throw 'Unexpected paths for moving the stopped fixture.' }
        [IO.Directory]::Move($src,$dest)
        $snapshotConfig = Join-Path $snapshot 'payload/app.ini'
        $originalConfig = [IO.File]::ReadAllBytes($snapshotConfig)
        try {
            [IO.File]::AppendAllText($snapshotConfig,"# simulated incomplete backup")
            $null = Call-Service 'restore' @('-BackupDirectory',$snapshot) 'checksum mismatch'
            if ([IO.Directory]::Exists($instanceRoot)) { throw 'Corrupt snapshot published a partial instance.' }
        } finally { [IO.File]::WriteAllBytes($snapshotConfig,$originalConfig) }
        $restored = Call-Service 'restore' @('-BackupDirectory',$snapshot)
        if ($restored -notmatch '(?m)^GITEA_SNAPSHOT_READY action=restore\b') { throw "Restore did not complete. $restored" }
        $ready = Call-Service 'setup' $options
        if ($ready -notmatch '(?m)^GITEA_READY\b') { throw "Could not restart the instance. $ready" }
    }
    Run-Step 'Clone independently and download the original LFS bytes after restart' {
        # Fetch the Git tree first, then require the restarted server to supply
        # the LFS object over HTTP. No local remote or shared LFS store is used.
        $env:GIT_LFS_SKIP_SMUDGE = '1'
        try { $null = Call-Git @('clone','--branch','main','--',$remote.AbsoluteUri,$clone) $fixture -Authenticated }
        finally { $env:GIT_LFS_SKIP_SMUDGE = $null }
        $file = Join-Path $clone $mapRel
        if ([IO.File]::ReadAllText($file) -notmatch "oid sha256:$mapHash") { throw 'Clone did not start from the expected LFS pointer.' }
        $null = Call-Git @('lfs','pull','origin') $clone -Authenticated
        if ((Get-Item -LiteralPath $file).Length -ne $seed.Length -or (Get-FileHash -LiteralPath $file).Hash -ine $mapHash) { throw 'Recovered map body differs from the release.' }
        $null = Call-Git @('lfs','fsck') $clone
        $tip = @(Call-Git @('rev-parse','HEAD') $clone)[-1]
        if ($tip -cne $report.revision) { throw 'Independent clone has the wrong revision.' }
    }
    $report.passed = $true
} catch {
    $report.passed = $false
    $report.failure = $_.Exception.Message
    throw
} finally {
    try {
        # Only ask the module to stop an instance in this test's own profile.
        if ($canStop -and $env:LOCALAPPDATA -ceq $profile -and (Test-Path -LiteralPath $instanceRoot -PathType Container)) {
            $null = Call-Service 'stop'
            $state = Call-Service 'status'
            if ($state -notmatch '(?im)^GITEA_STATUS\b[^\r\n]*running=false\b') { throw 'Temporary service did not stop.' }
            $report.stopped = $true
        }
        if (Test-Path -LiteralPath $fixture) {
            $resolved = (Resolve-Path -LiteralPath $fixture).ProviderPath
            if ($resolved -ine [IO.Path]::Combine($tmp,("PlayableRelay-gitea-test-" + $id)) -or [IO.Path]::GetDirectoryName($resolved) -ine $tmp) { throw 'Unexpected test cleanup directory.' }
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
    } catch {
        $report.passed = $false
        $report.cleanupError = $_.Exception.Message
        throw
    } finally {
        foreach ($name in $originalEnv.Keys) { [Environment]::SetEnvironmentVariable($name,$originalEnv[$name]) }
        [IO.File]::WriteAllText($reportPath,($report | ConvertTo-Json -Depth 5))
    }
}
Write-Output "GITEA_OK report=$reportPath"
