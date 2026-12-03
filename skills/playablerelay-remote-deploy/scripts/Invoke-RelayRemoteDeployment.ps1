[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$SkillArchive,
    [Parameter(Mandatory)][string]$ExpectedSha256,
    [Parameter(Mandatory)][string]$ProjectDirectory,
    [Parameter(Mandatory)][string]$SddSpace,
    [Parameter(Mandatory)][string]$EvidenceDirectory,
    [ValidateSet('none','snake-3d','drawbridge')][string]$Example,
    [string]$EngineRoot,
    [string]$InstallerDirectory,
    [string]$SddReceipt,
    [switch]$Offline,
    [switch]$ValidationFixture,
    [switch]$VerifyOnly
)
$ErrorActionPreference='Stop'
$nativeModules = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/Modules'
$env:PSModulePath = $nativeModules + ';' + $env:PSModulePath
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$evidenceRoot=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EvidenceDirectory)
[void][IO.Directory]::CreateDirectory($evidenceRoot)
$attempt=Join-Path $evidenceRoot ('attempt-'+[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')+'-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($attempt)
$summary=[ordered]@{schema=1;status='failed';stage='archive';nextAction='';exitCode=1;attemptDirectory=$attempt;provisionReport=$null;verifyReport=$null}
$code=1
try {
    . (Join-Path $PSScriptRoot 'Expand-RelayVerifiedInitSkill.ps1')
    $dest=Join-Path ([IO.Path]::GetTempPath()) ('RelayField-'+[guid]::NewGuid().ToString('N').Substring(0,12))
    $summary.extractedSkill=$dest
    $verified=Expand-RelayVerifiedInitSkill -SkillArchive $SkillArchive -ExpectedSha256 $ExpectedSha256 -Destination $dest
    $summary.sha256=$verified.Sha256
    $skill=$verified.Skill
    $entry=$verified.Entry
    $relay=$verified.Relay
    $summary.stage='package'
    $ErrorActionPreference='Continue'
    $packageOutput=@(& $relay verify 2>&1 | ForEach-Object { "$_" })
    $packageCode=$LASTEXITCODE
    $ErrorActionPreference='Stop'
    [IO.File]::WriteAllLines((Join-Path $attempt 'package-verify.log'),[string[]]$packageOutput)
    if ($packageCode) { throw "Packaged runtime verify failed with exit $packageCode. See package-verify.log." }
    $ps=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $common=@('-ProjectDirectory',$ProjectDirectory,'-SddSpace',$SddSpace)
    if ($PSBoundParameters.ContainsKey('Example')) { $common+=@('-Example',$Example) }
    if ($EngineRoot) { $common+=@('-EngineRoot',$EngineRoot) }
    if ($InstallerDirectory) { $common+=@('-InstallerDirectory',$InstallerDirectory) }
    if ($Offline) { $common+='-Offline' }
    if ($ValidationFixture) { $common+='-ValidationFixture' }
    function Invoke-Action([string]$action,[string]$label) {
        $path=Join-Path $attempt ($label+'.json')
        $ErrorActionPreference='Continue'
        $argsForAction=@($common)
        if ($action -eq 'verify-project' -and $SddReceipt) { $argsForAction+=@('-SddReceipt',$SddReceipt) }
        $lines=@(& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action $action @argsForAction -ReportPath $path 2>&1 | ForEach-Object { "$_" })
        $resultCode=$LASTEXITCODE
        [IO.File]::WriteAllLines((Join-Path $attempt ($label+'.log')),[string[]]$lines)
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "$action produced no report; see $label.log." }
        return [pscustomobject]@{path=$path;code=$resultCode;report=(Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json)}
    }
    function Apply-Result($result) {
        $summary.status=$result.report.status; $summary.stage=$result.report.stage; $summary.nextAction=$result.report.nextAction
        $script:code=if ($result.code -eq 0) { 0 } elseif ($result.code -eq 2) { 2 } else { 1 }
    }
    if (!$VerifyOnly) {
        $summary.stage='plan'
        $plan=Invoke-Action 'plan-project' 'plan'
        if ($plan.code -ne 0 -or $plan.report.status -ne 'planned') { Apply-Result $plan; throw "Project plan failed; see $($plan.path)." }
        $summary.stage='provision'
        $provision=Invoke-Action 'provision-project' 'provision'
        $summary.provisionReport=$provision.path
        Apply-Result $provision
    }
    if ($VerifyOnly -or $code -eq 0 -or ($provision.report.status -eq 'sdd-sync-required' -and $SddReceipt)) {
        $summary.stage='verify'
        $verified=Invoke-Action 'verify-project' 'verify'
        $summary.verifyReport=$verified.path
        Apply-Result $verified
    }
} catch {
    $summary.status='failed'
    $code=1
    $summary.error=$_.Exception.Message
    if (!$summary.nextAction) { $summary.nextAction=if ($VerifyOnly) { 'verify-project' } else { 'plan-project' } }
} finally {
    $summary.exitCode=$code
    $summary.retry='Correct the reported issue, then rerun this script with the same arguments; each attempt gets a new evidence directory.'
    $json=$summary | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText((Join-Path $attempt 'summary.json'),$json,[Text.UTF8Encoding]::new($false))
    [Console]::WriteLine($json)
}
exit $code
