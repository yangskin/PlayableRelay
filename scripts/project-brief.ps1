# Serialize creative decisions with provisioning for the same workspace.
[CmdletBinding()]
param([string]$Action, [string]$ProjectDirectory, [string]$BriefSha256,
    [string]$CreatorStatement, [string]$ArgsFile, [string]$ReportPath)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
. (Join-Path $PSScriptRoot 'package.ps1')
$runtime=Split-Path -Parent $PSScriptRoot
$mutex=$null
$locked=$false
$temporary=$null
$code=1
$errorCode='invalid_request'
$recovery='Use a registered project directory and the arguments documented for this action.'
try {
    if (!$ProjectDirectory) { throw 'Supply -ProjectDirectory.' }
    $project=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ProjectDirectory)).TrimEnd('\','/')
    $ready=Join-Path $project 'Saved/PlayableRelay/environment-ready.json'
    $errorCode='environment_required'
    $recovery='Check the registered workspace and run verify-project -ProjectDirectory with its bound SDD space.'
    if (![IO.File]::Exists($ready)) { throw 'This checkout needs a successful environment verification.' }
    $hasher=[Security.Cryptography.SHA256]::Create()
    try { $key=[BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($project.ToUpperInvariant()))).Replace('-','') }
    finally { $hasher.Dispose() }
    $mutex=[Threading.Mutex]::new($false,('Local\PlayableRelay-Project-'+$key))
    try { $locked=$mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked=$true }
    if (!$locked) {
        $errorCode='project_busy'; $recovery='Retry after the current workspace operation finishes.'
        throw 'Another project operation is active.'
    }
    $version=(Read-RelayJson (Join-Path $runtime 'offline/tool-python.lock.json')).standalone_archive.version
    $python=Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
    if (![IO.File]::Exists($python)) { throw 'Managed Python is unavailable.' }
    $errorCode='invalid_request'
    $recovery='Supply either a UTF-8 request file or named fields matching the selected action.'
    if ($ArgsFile) {
        if ($BriefSha256 -or $CreatorStatement) { throw 'An args file cannot be combined with inline approval fields.' }
        $request=(Get-Item -LiteralPath $ArgsFile).FullName
    } else {
        $temporary=[IO.Path]::GetTempFileName()
        $data=[ordered]@{schema=1;action=$Action}
        if ($BriefSha256) { $data.briefSha256=$BriefSha256 }
        if ($CreatorStatement) { $data.creatorStatement=$CreatorStatement }
        [IO.File]::WriteAllText($temporary,($data | ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
        $request=$temporary
    }
    $output=@(& $python -I (Join-Path $runtime 'tools/project_brief.py') --project $project --action $Action --request $request)
    $code=$LASTEXITCODE
    $result=($output -join "`n") | ConvertFrom-Json
} catch {
    $result=[ordered]@{schema=1;action=$Action;status='failed';problem=@{code=$errorCode;message=$_.Exception.Message;retryable=($errorCode -eq 'project_busy');recovery=$recovery}}
    $code=1
} finally {
    if ($temporary) { [IO.File]::Delete($temporary) }
    if ($locked) { $mutex.ReleaseMutex() }
    if ($mutex) { $mutex.Dispose() }
}
if ($ReportPath) { Write-RelayJson $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReportPath) $result }
[Console]::WriteLine(($result | ConvertTo-Json -Depth 8))
exit $code
