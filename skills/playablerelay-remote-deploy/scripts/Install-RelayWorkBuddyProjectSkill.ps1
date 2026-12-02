[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$WorkspaceDirectory,
    [Parameter(Mandatory)][string]$SkillArchive,
    [Parameter(Mandatory)][string]$ExpectedSha256
)
$ErrorActionPreference='Stop'
$env:PSModulePath=(Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/Modules')+';'+$env:PSModulePath
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
. (Join-Path $PSScriptRoot 'Expand-RelayVerifiedInitSkill.ps1')
$result=[ordered]@{schema=1;status='failed';stage='inputs';errorCode=$null;clientDiscovery='not-verified';playtest='not-verified'}
$code=1; $stage=$null
function Assert-PlainDirectory([string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        $item=Get-Item -LiteralPath $Path -Force
        if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Directory is not a plain directory: $Path" }
    }
}
function Get-TreeSnapshot([string]$Root) {
    $map=@{}; $stack=New-Object 'System.Collections.Generic.Stack[string]'; $stack.Push($Root)
    while ($stack.Count) {
        $directory=$stack.Pop()
        foreach($item in @(Get-ChildItem -LiteralPath $directory -Force)) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Existing Skill contains a link: $($item.FullName)" }
            $relative=$item.FullName.Substring($Root.Length).TrimStart('\','/').Replace('\','/')
            if ($item.PSIsContainer) { $map[$relative+'/']='directory'; $stack.Push($item.FullName) }
            else { $map[$relative]=(Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash }
        }
    }
    return $map
}
try {
    $workspace=(Get-Item -LiteralPath $WorkspaceDirectory -ErrorAction Stop).FullName
    for ($ancestor=[IO.DirectoryInfo]$workspace; $ancestor; $ancestor=$ancestor.Parent) {
        Assert-PlainDirectory $ancestor.FullName
    }
    $result.stage='archive'
    if ($ExpectedSha256 -notmatch '^[a-fA-F0-9]{64}$' -or (Get-FileHash -LiteralPath $SkillArchive -Algorithm SHA256).Hash -ine $ExpectedSha256) { throw 'Skill archive SHA-256 mismatch or invalid expected digest.' }
    $codebuddy=Join-Path $workspace '.codebuddy'; $skills=Join-Path $codebuddy 'skills'
    Assert-PlainDirectory $codebuddy; Assert-PlainDirectory $skills
    $target=Join-Path $skills 'playablerelay-init'
    $result.stage='archive'
    # Extraction stays on the workspace volume so the final directory rename is atomic.
    [void][IO.Directory]::CreateDirectory($skills)
    $stage=Join-Path $skills ('.r-'+[guid]::NewGuid().ToString('N').Substring(0,12))
    $verified=Expand-RelayVerifiedInitSkill -SkillArchive $SkillArchive -ExpectedSha256 $ExpectedSha256 -Destination $stage
    $result.sha256=$verified.Sha256; $result.stage='verify'
    $ErrorActionPreference='Continue'
    $verifyOutput=@(& $verified.Relay verify 2>&1 | ForEach-Object { "$_" })
    $verifyCode=$LASTEXITCODE
    $ErrorActionPreference='Stop'
    if ($verifyCode -ne 0) { throw "Packaged runtime verification failed (exit $verifyCode)." }
    $result.stage='install'
    if (Test-Path -LiteralPath $target) {
        $same=$false
        try {
            Assert-PlainDirectory $target
            $expected=Get-TreeSnapshot $verified.Skill
            $actual=Get-TreeSnapshot $target
            $same=$expected.Count -eq $actual.Count
            if ($same) { foreach($key in $expected.Keys) { if (!$actual.ContainsKey($key) -or $expected[$key] -ne $actual[$key]) { $same=$false; break } } }
        } catch { $same=$false }
        if (!$same) { $result.status='conflict'; $result.errorCode='existing_skill_differs'; $result.recovery='Preserve and reconcile the existing Skill, then retry.'; $code=2 }
        else { $result.status='reused'; $result.skillPath=$target; $code=0 }
    } else {
        # Directory.Move is same-volume and fails if a concurrent destination exists.
        [IO.Directory]::Move($verified.Skill, $target)
        $result.status='installed'; $result.skillPath=$target; $code=0
    }
} catch {
    if ($result.stage -eq 'install' -and $target -and (Test-Path -LiteralPath $target)) { $result.status='conflict'; $result.errorCode='existing_skill_differs'; $code=2 }
    if (!$result.errorCode) { $result.errorCode=if ($result.stage -eq 'archive') {'archive_invalid'} elseif ($result.stage -eq 'verify') {'package_invalid'} elseif ($result.stage -eq 'install') {'install_failed'} else {'workspace_invalid'} }
    $result.error=$_.Exception.Message
    $result.recovery='Correct the reported issue and retry; existing Skill files have not been replaced.'
} finally {
    if ($stage -and (Test-Path -LiteralPath $stage)) {
        $resolved=[IO.Path]::GetFullPath($stage)
        if ([IO.Path]::GetDirectoryName($resolved) -eq [IO.Path]::GetFullPath($skills) -and [IO.Path]::GetFileName($resolved) -match '^\.r-[a-f0-9]{12}$') {
            try { Remove-Item -LiteralPath $resolved -Recurse -Force -ErrorAction Stop } catch { $result.status='failed'; $result.errorCode='cleanup_failed'; $result.error=$_.Exception.Message; $code=1 }
        }
    }
    $result.exitCode=$code
    [Console]::WriteLine(($result | ConvertTo-Json -Depth 5 -Compress))
}
exit $code
