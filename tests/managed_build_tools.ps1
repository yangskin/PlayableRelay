# Isolate the owner receipt and replace Microsoft system operations with recording fakes.
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../scripts/managed-build-tools.ps1')
$fixture=Join-Path ([IO.Path]::GetTempPath()) ('relay-vs-removal-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($fixture)
$receipt=Join-Path $fixture 'receipt.json'
$path=Join-Path $fixture 'dedicated'
$script:current=[pscustomobject]@{instanceId='test-instance';installationVersion='18.0.123';installationPath=$path;isComplete=$true;productId='Microsoft.VisualStudio.Product.BuildTools'}
$script:selected='selectionA'; $script:busy=$false; $script:calls=0
function Get-RelayBuildToolsReceiptPath { return $script:receipt }
function Get-RelayDedicatedBuildToolsPath { return $script:path }
function Get-RelayDedicatedBuildToolsInstance { return $script:current }
function Get-RelayBuildToolsSelection($Instance) { return $script:selected }
function Get-RelayVisualStudioBinary([string]$Name) { return (Join-Path $fixture $Name) }
function Test-RelayElevated { return $false }
function Get-Process { param($Name,$ErrorAction) if ($script:busy) { return 'fixture-process' } }
function Write-RelayJson($Target,$Object) { [IO.File]::WriteAllText($Target,($Object | ConvertTo-Json)) }
function Start-Process {
    param($FilePath,$ArgumentList,$WorkingDirectory,$WindowStyle,$Wait,$PassThru,$Verb)
    if ($FilePath -ne (Join-Path $fixture 'setup.exe') -or $ArgumentList[0] -ne 'uninstall' -or
        $ArgumentList[2] -ne ('"'+$path+'"') -or '--norestart' -notin $ArgumentList -or $Verb -ne 'RunAs') {
        throw 'Incorrect isolated Microsoft uninstall request.'
    }
    $script:calls++; $script:current=$null
    return @{ExitCode=0}
}
try {
    if ((Get-RelayBuildToolsRemovalPlan).reason -ne 'no_owned_instance') { throw 'Shared installation was offered.' }
    Save-RelayDedicatedBuildTools
    $plan=Get-RelayBuildToolsRemovalPlan
    if ($plan.status -ne 'planned' -or $plan.planSha256.Length -ne 64) { throw 'No removal plan.' }
    $script:selected='modified'
    if ((Get-RelayBuildToolsRemovalPlan).reason -ne 'component_selection_changed') { throw 'Changed component selection accepted.' }
    $script:selected='selectionA'; $script:busy=$true
    if ((Get-RelayBuildToolsRemovalPlan).reason -ne 'build_or_editor_active') { throw 'Busy toolchain accepted.' }
    $script:busy=$false
    foreach ($inputCase in @(@($plan.planSha256,$false),@(('0'*64),$true))) {
        if ((Invoke-RelayBuildToolsRemoval 'remove-build-tools' $inputCase[0] $inputCase[1]).status -ne 'failed' -or $script:calls) { throw 'Unexpected removal.' }
    }
    if ((Invoke-RelayBuildToolsRemoval 'remove-build-tools' $plan.planSha256 $true).status -ne 'completed' -or $script:calls -ne 1) { throw 'Dedicated removal failed.' }
    if ((Invoke-RelayBuildToolsRemoval 'remove-build-tools' $plan.planSha256 $true).reason -ne 'instance_absent' -or $script:calls -ne 1) { throw 'Retry invoked installer.' }
    Write-Output 'DEDICATED_BUILD_TOOLS_FIXTURE_OK'
} finally { [IO.File]::Delete($receipt); [IO.Directory]::Delete($fixture,$false) }
exit 0
