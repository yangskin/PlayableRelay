# Only the dedicated Build Tools instance created by this installer is eligible.
function Get-RelayDedicatedBuildToolsPath {
    return [IO.Path]::Combine($env:ProgramFiles,'PlayableRelay','BuildTools')
}
function Get-RelayBuildToolsReceiptPath {
    return (Join-Path $env:LOCALAPPDATA 'PlayableRelay/ownership/dedicated-build-tools.json')
}
function Get-RelayVisualStudioBinary([string]$Name) {
    $file=Join-Path ${env:ProgramFiles(x86)} ("Microsoft Visual Studio/Installer/"+$Name)
    $signature=Get-AuthenticodeSignature -LiteralPath $file
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '(?:^|,\s*)O=Microsoft Corporation(?:,|$)') {
        throw "Cannot verify the Microsoft publisher for $Name."
    }
    return $file
}
function Get-RelayDedicatedBuildToolsInstance {
    $vswhere=Get-RelayVisualStudioBinary 'vswhere.exe'
    $json=(& $vswhere -all -products Microsoft.VisualStudio.Product.BuildTools -format json | Out-String)
    if ($LASTEXITCODE) { throw 'Visual Studio instance discovery failed.' }
    $dedicated=Get-RelayDedicatedBuildToolsPath
    $match=@(($json | ConvertFrom-Json) | Where-Object { $_ -and $_.installationPath -ieq $dedicated })
    if ($match.Count -gt 1) { throw 'Multiple registered instances use the dedicated path.' }
    if ($match.Count -eq 1) { return $match[0] }
}
function Get-RelayBuildToolsDigest([string]$Text) {
    $sha=[Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text)))).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
function Get-RelayBuildToolsSelection($Instance) {
    $setup=Get-RelayVisualStudioBinary 'setup.exe'
    $target=Join-Path ([IO.Path]::GetTempPath()) ('relay-selection-'+[guid]::NewGuid().ToString('N')+'.vsconfig')
    try {
        $argsExport=@('export','--installPath',('"'+$Instance.installationPath+'"'),'--config',('"'+$target+'"'))
        $proc=Start-Process -FilePath $setup -ArgumentList $argsExport -WorkingDirectory $env:SystemRoot -WindowStyle Hidden -Wait -PassThru
        if ($proc.ExitCode -or ![IO.File]::Exists($target)) { throw 'Microsoft Installer could not export the installation configuration.' }
        $selection=Get-Content -Raw -Encoding UTF8 -LiteralPath $target | ConvertFrom-Json
        if (!@($selection.components | Where-Object { $_ }).Count) { throw 'The exported component selection is empty.' }
        # VS Installer may return the same component list in a different order.
        $selection.components=@($selection.components | Sort-Object)
        return (Get-RelayBuildToolsDigest ($selection | ConvertTo-Json -Depth 12 -Compress))
    } finally { [IO.File]::Delete($target) }
}
function Save-RelayDedicatedBuildTools {
    $instance=Get-RelayDedicatedBuildToolsInstance
    if (!$instance -or !$instance.isComplete -or !$instance.instanceId) { throw 'Dedicated Build Tools installation could not be identified.' }
    $receipt=[ordered]@{schema=1;instanceId=$instance.instanceId;productId=$instance.productId;installationPath=$instance.installationPath;
        installationVersion=$instance.installationVersion;selectionSha256=(Get-RelayBuildToolsSelection $instance)}
    Write-RelayJson (Get-RelayBuildToolsReceiptPath) $receipt
}
function Set-RelayPendingBuildTools {
    $pending=(Get-RelayBuildToolsReceiptPath)+'.pending'
    Write-RelayJson $pending @{schema=1;path=(Get-RelayDedicatedBuildToolsPath);product='Microsoft.VisualStudio.Product.BuildTools';requiresRestart=$true}
}
function Complete-RelayPendingBuildTools {
    $pending=(Get-RelayBuildToolsReceiptPath)+'.pending'
    if (![IO.File]::Exists($pending)) { return }
    $request=[IO.File]::ReadAllText($pending) | ConvertFrom-Json
    if ($request.schema -ne 1 -or $request.path -ine (Get-RelayDedicatedBuildToolsPath) -or
        $request.product -cne 'Microsoft.VisualStudio.Product.BuildTools' -or ![IO.Directory]::Exists($request.path)) { return }
    try { Save-RelayDedicatedBuildTools; [IO.File]::Delete($pending) }
    catch { Write-Output "TOOLCHAIN_OWNERSHIP_UNVERIFIED automaticRemoval=unavailable detail=$($_.Exception.Message)" }
}
function Get-RelayBuildToolsRemovalPlan {
    $path=Get-RelayDedicatedBuildToolsPath
    $receiptPath=Get-RelayBuildToolsReceiptPath
    $plan=[ordered]@{schema=1;status='retained';path=$path;sharedImpact='Other projects using this instance may need the compiler installed again.'}
    if (![IO.File]::Exists($receiptPath)) { $plan.reason='no_owned_instance'; return $plan }
    $receipt=Get-Content -Raw -Encoding UTF8 -LiteralPath $receiptPath | ConvertFrom-Json
    $instance=Get-RelayDedicatedBuildToolsInstance
    if (!$instance) { $plan.reason='instance_absent'; return $plan }
    if ($receipt.schema -ne 1 -or $receipt.productId -cne 'Microsoft.VisualStudio.Product.BuildTools' -or
        $receipt.installationPath -ine $path -or $receipt.instanceId -cne $instance.instanceId -or
        $receipt.productId -cne $instance.productId -or $receipt.installationVersion -cne $instance.installationVersion -or !$instance.isComplete) {
        $plan.reason='instance_changed'; return $plan
    }
    if (@(Get-Process -Name 'devenv','MSBuild','cl','link','UnrealBuildTool','UnrealEditor','ServiceHub.RoslynCodeAnalysisService' -ErrorAction SilentlyContinue).Count) {
        $plan.reason='build_or_editor_active'; return $plan
    }
    $selection=Get-RelayBuildToolsSelection $instance
    if ($selection -cne $receipt.selectionSha256) { $plan.reason='component_selection_changed'; return $plan }
    $plan.status='planned'; $plan.productId=$instance.productId; $plan.instanceId=$instance.instanceId
    $plan.installationVersion=$instance.installationVersion; $plan.selectionSha256=$selection
    $plan.planSha256=Get-RelayBuildToolsDigest ($plan | ConvertTo-Json -Depth 8 -Compress)
    return $plan
}
function Invoke-RelayBuildToolsRemoval([string]$Action,[string]$Digest,[bool]$AcceptSharedImpact) {
    $plan=Get-RelayBuildToolsRemovalPlan
    if ($Action -eq 'plan-remove-build-tools' -or $plan.reason -eq 'instance_absent') { return $plan }
    if ($plan.status -ne 'planned' -or !$AcceptSharedImpact -or !$Digest -or $Digest -ine $plan.planSha256) {
        return [ordered]@{status='failed';problem=@{code='build_tools_removal_not_approved';reason=$plan.reason;recovery='Review a fresh plan for the owned instance and confirm its shared impact.'}}
    }
    $setup=Get-RelayVisualStudioBinary 'setup.exe'
    $start=@{FilePath=$setup;ArgumentList=@('uninstall','--installPath',('"'+$plan.path+'"'),'--quiet','--norestart');
        WorkingDirectory=$env:SystemRoot;WindowStyle='Hidden';Wait=$true;PassThru=$true}
    if (!(Test-RelayElevated)) { $start.Verb='RunAs' }
    $proc=Start-Process @start
    if ($proc.ExitCode -in 3010,1641) { $plan.status='restart-required'; return $plan }
    if ($proc.ExitCode -or (Get-RelayDedicatedBuildToolsInstance)) { throw "Microsoft Installer did not remove the instance (exit $($proc.ExitCode))." }
    $plan.status='completed'
    return $plan
}
