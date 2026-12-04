# PlayableRelay public installer. Windows PowerShell 5.1. SPDX-License-Identifier: MIT
[CmdletBinding()]
param(
    [ValidateSet('Deploy','Plan','Verify','Install')][string]$Mode = 'Deploy',
    [ValidateSet('WindowsAgent','Codex','ClaudeCode','Copilot')][string]$Client = 'WindowsAgent',
    [string]$ProjectDirectory = (Join-Path $env:USERPROFILE 'Unreal Projects\MyFirstUE'),
    [string]$SddSpace = 'Design/SDD',
    [string]$EngineRoot,
    [string]$Archive,
    [string]$SkillsRoot
)
$ErrorActionPreference = 'Stop'
# Agent processes can pass a PowerShell 7 module path to Windows PowerShell 5.1.
$nativeModules = Join-Path $PSHOME 'Modules'
if ($nativeModules -notin ($env:PSModulePath -split ';')) {
    $env:PSModulePath = $nativeModules + ';' + $env:PSModulePath
}
$digest = 'd1ade5e69a1f4e9ff155253db514cdafc93de2cd31f1e8437bc68751bd24ba59'
$url = 'https://github.com/yangskin/PlayableRelay/releases/download/v0.2.0.dev16/playablerelay-client-catalog-1.0.2.zip'
$stage = $null
$code = 'INSTALL_FAILED'
$recovery = 'Check directory access and retry with the same project path.'
function Get-InstallerDigest([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose(); $stream.Dispose() }
}
try {
    if (!$SkillsRoot) {
        $SkillsRoot = switch ($Client) {
            Codex { Join-Path $env:USERPROFILE '.agents/skills' }
            ClaudeCode { Join-Path $env:USERPROFILE '.claude/skills' }
            Copilot { Join-Path $env:USERPROFILE '.copilot/skills' }
            WindowsAgent { Join-Path $env:LOCALAPPDATA 'PlayableRelay/client-skills/1.0.2' }
        }
    }
    $root = [IO.Directory]::CreateDirectory($SkillsRoot).FullName
    $destination = Join-Path $root 'playablerelay-start'
    $entry = Join-Path $destination 'scripts/start-project.ps1'
    $stage = Join-Path $root ('.relay-install-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($stage)
    if (!$Archive) {
        $code = 'DOWNLOAD_FAILED'
        $recovery = "Retry the public release URL or provide its downloaded ZIP with -Archive: $url"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $Archive = Join-Path $stage 'client.zip'
        $web = New-Object Net.WebClient
        try { $web.DownloadFile($url, $Archive) } finally { $web.Dispose() }
    } else {
        $localArchive = (Get-Item -LiteralPath $Archive).FullName
        $Archive = Join-Path $stage 'client.zip'
        [IO.File]::Copy($localArchive, $Archive)
    }
    $code = 'HASH_MISMATCH'
    $recovery = "Obtain the original client ZIP from $url and retry."
    if ((Get-InstallerDigest $Archive) -cne $digest) {
        throw 'Client ZIP does not match the published SHA-256.'
    }
    $code = 'INSTALL_FAILED'
    $recovery = 'Check the skill directory permissions and retry.'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $unpacked = Join-Path $stage 'catalog'
    [IO.Compression.ZipFile]::ExtractToDirectory($Archive, $unpacked)
    $source = Join-Path $unpacked 'plugins/playablerelay/skills/playablerelay-start'
    $installStatus = 'installed'
    try { [IO.Directory]::Move($source, $destination) } catch [IO.IOException] {
        if (!(Test-Path -LiteralPath $destination)) { throw }
        $code = 'SKILL_CONFLICT'
        $recovery = 'Preserve the existing skill. Use a separate -SkillsRoot or reconcile it before retrying.'
        $existing = Get-Item -LiteralPath $destination -Force
        if (!$existing.PSIsContainer -or ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Existing skill location is not an ordinary directory.'
        }
        $files = @(Get-ChildItem -LiteralPath $source -File -Recurse -Force)
        $installed = @(Get-ChildItem -LiteralPath $destination -Recurse -Force)
        if (@($installed | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count -or
            @($installed | Where-Object { !$_.PSIsContainer }).Count -ne $files.Count) {
            throw 'Existing skill has different contents.'
        }
        foreach ($file in $files) {
            $target = Join-Path $destination $file.FullName.Substring($source.Length + 1)
            if (![IO.File]::Exists($target) -or
                (Get-InstallerDigest $target) -cne (Get-InstallerDigest $file.FullName)) {
                throw 'Existing skill differs from the released version.'
            }
        }
        $installStatus = 'reused'
    }
    $skill = Join-Path $destination 'SKILL.md'
    if ($Mode -eq 'Install') {
        [ordered]@{status=$installStatus;version='1.0.2';skillPath=$skill;sha256=$digest} | ConvertTo-Json
        exit 0
    }
    $code = 'DEPLOYMENT_FAILED'
    $recovery = 'Inspect the returned stage and its log. Resume with the same project and SDD paths.'
    $actions = switch ($Mode) {
        Plan { 'plan-project' }
        Verify { 'verify-project' }
        Deploy { 'plan-project'; 'provision-project'; 'verify-project' }
    }
    $logs = Join-Path $env:LOCALAPPDATA ('PlayableRelay/logs/onboarding-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($logs)
    $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    foreach ($action in $actions) {
        $receipt = Join-Path $logs ($action + '.json')
        $arguments = @('-Action',$action,'-ProjectDirectory',$ProjectDirectory,'-SddSpace',$SddSpace,'-ReportPath',$receipt)
        if ($EngineRoot) { $arguments += @('-EngineRoot',$EngineRoot) }
        $output = & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $entry @arguments
        $exitCode = $LASTEXITCODE
        if (![IO.File]::Exists($receipt)) {
            if ($exitCode -ne 0 -and $output) { $output; exit $exitCode }
            throw "Missing $action receipt."
        }
        $result = [IO.File]::ReadAllText($receipt) | ConvertFrom-Json
        if ($exitCode -eq 0) {
            $expected = switch ($action) {
                'plan-project' { 'planned','provision-project' }
                'provision-project' { 'ready','verify-project' }
                'verify-project' { 'ready',$null }
            }
            if ($result.action -cne $action -or $result.status -cne $expected[0] -or $result.nextAction -cne $expected[1]) {
                throw "Unexpected outcome in $receipt."
            }
        }
        if ($exitCode -ne 0 -or $action -eq @($actions)[-1]) {
            $result | Add-Member -NotePropertyName receiptPath -NotePropertyValue $receipt
            $result | Add-Member -NotePropertyName skillPath -NotePropertyValue $skill
            $result | ConvertTo-Json -Depth 10
            exit $exitCode
        }
    }
} catch {
    [ordered]@{status='error';code=$code;message=$_.Exception.Message;recovery=$recovery} | ConvertTo-Json
    exit 1
} finally {
    if ($stage -and [IO.Directory]::Exists($stage)) {
        $path = [IO.Path]::GetFullPath($stage)
        if ([IO.Path]::GetDirectoryName($path) -ieq $root -and
            [IO.Path]::GetFileName($path) -match '^\.relay-install-[a-f0-9]{32}$' -and
            !([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)) {
            Remove-Item -LiteralPath $path -Recurse -Force
        }
    }
}
