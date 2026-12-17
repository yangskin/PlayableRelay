# Exercise engine selection without a launcher, registry changes or system installs.
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts/engine.ps1')
. (Join-Path (Split-Path -Parent $PSScriptRoot) 'scripts/package.ps1')

$scratch = Join-Path ([IO.Path]::GetTempPath()) ('PlayableRelay-engine-' + [guid]::NewGuid().ToString('N'))
$engineRoot = Join-Path $scratch 'Test Engine'
$projectDir = Join-Path $engineRoot 'My Project'
$projectFile = Join-Path $projectDir 'Sample.uproject'
$versionFile = Join-Path $engineRoot 'Engine/Build/Build.version'
$editorFile = Join-Path $engineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
$previousAppData = $env:LOCALAPPDATA
[IO.Directory]::CreateDirectory($projectDir) | Out-Null
try {
    foreach ($file in @($versionFile, $editorFile)) {
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file)) | Out-Null
    }
    [IO.File]::WriteAllText($editorFile, '')
    [IO.File]::WriteAllText($versionFile, '{"MajorVersion":5,"MinorVersion":9,"PatchVersion":0}')
    [IO.File]::WriteAllText($projectFile, '{"FileVersion":3,"EngineAssociation":""}')
    $resolved = Get-RelayEngine -Project $projectFile
    if ($resolved.Root -ne $engineRoot) { throw 'Engine root was not inferred from the source tree.' }

    [IO.File]::WriteAllText($projectFile, '{"FileVersion":3,"EngineAssociation":"5.9"}')
    $resolved = Get-RelayEngine -EngineRoot $engineRoot -Project $projectFile
    if ($resolved.Editor -ne $editorFile) { throw 'An explicit engine root must select its editor.' }
    [IO.File]::WriteAllText($projectFile, '{"FileVersion":3,"EngineAssociation":"5.8"}')
    $rejected = $false
    try { $null = Get-RelayEngine -EngineRoot $engineRoot -Project $projectFile }
    catch { if ($_.Exception.Message -notmatch '5\.8') { throw }; $rejected = $true }
    if (!$rejected) { throw 'A different project engine association was silently accepted.' }

    [IO.File]::WriteAllText($projectFile, '{"FileVersion":3,"EngineAssociation":"5.9"}')
    [IO.File]::WriteAllText($versionFile, '{"MajorVersion":5,"MinorVersion":7,"PatchVersion":4}')
    $rejected = $false
    try { $null = Get-RelayEngine -EngineRoot $engineRoot -Project $projectFile }
    catch { if ($_.Exception.Message -notmatch 'Missing UE 5\.9 editor') { throw }; $rejected = $true }
    if (!$rejected) { throw 'An incompatible engine binary was silently accepted.' }
    Write-Output 'ENGINE_SELECTION_OK source-tree, explicit root, incompatible descriptor and binaries'

    # Synthetic inventory only. Never run an installer or touch a real VS installation.
    & {
        $env:LOCALAPPDATA = $scratch
        $profilePath = Join-Path (Split-Path -Parent $PSScriptRoot) 'offline/toolchain-ue5.9-win64.v1.json'
        $fake = [pscustomobject]@{
            Profile = Get-Content -LiteralPath $profilePath -Raw | ConvertFrom-Json
            Clang = $null; MinimumClang = [version]'19.0.0'
            Instances = @(); Compilers = @(); SDKs = @(); NetFxSdk = 'fixture'; WindowsBuild = 22631; WindowsType = 'Client'
        }
        if ((Get-RelayClangMinimum $fake.Profile ([version]'14.38.33130')) -ne [version]'18.1.8' -or
            (Get-RelayClangMinimum $fake.Profile ([version]'14.44.35230')) -ne [version]'19.0.0') {
            throw 'Incorrect UE minimum Clang version for MSVC.'
        }
        $bin = [IO.Directory]::CreateDirectory((Join-Path $scratch 'llvm/bin')).FullName
        [IO.File]::WriteAllText((Join-Path $bin 'clang-cl.exe'),'not a compiler')
        if (Find-RelayClang @((Split-Path $bin -Parent)) $fake.MinimumClang) { throw 'Incomplete LLVM accepted.' }
        [IO.File]::WriteAllText((Join-Path $bin 'clangd.exe'),'not a language server')
        if (Find-RelayClang @((Split-Path $bin -Parent)) $fake.MinimumClang) { throw 'Malformed LLVM binaries accepted.' }
        function Get-RelayToolchain { param($Engine); $fake }
        $calls = [System.Collections.Generic.List[object]]::new()
        $simulate = @{ Interrupt = $true; Elevated = $false; Exit = 3010; CancelUac = $false }
        function Test-RelayElevated { $simulate.Elevated }
        function Invoke-WebRequest {
            param([switch]$UseBasicParsing,$Uri,$OutFile,$ErrorAction)
            $calls.Add($Uri)
            [IO.File]::WriteAllText($OutFile,'temporary installer fixture')
            if ($simulate.Interrupt) { throw 'download interrupted' }
        }
        function Get-AuthenticodeSignature {
            param($LiteralPath)
            [pscustomobject]@{Status='Valid';SignerCertificate=@{Subject='O=Microsoft Corporation, C=US'}}
        }
        function Start-Process {
            param($FilePath,$ArgumentList,$Verb,$WindowStyle,[switch]$PassThru,[switch]$Wait,$ErrorAction)
            if ($WindowStyle -ne 'Hidden' -or !$PassThru -or !$Wait) { throw 'Installer must wait without a visible wizard.' }
            $calls.Add([pscustomobject]@{Args=($ArgumentList -join ' '); Verb=$Verb; File=$FilePath})
            if ($simulate.CancelUac) { throw [ComponentModel.Win32Exception]::new(1223) }
            [pscustomobject]@{ExitCode=$simulate.Exit}
        }

        $reason = ''
        try { Write-RelayDoctor -Engine $null -Project $null | Out-Null } catch { $reason = $_.Exception.Message }
        if ($reason -notmatch 'C\+\+ x64 compiler' -or $reason -notmatch 'Windows SDK x64') { throw "Incomplete missing-component diagnosis: $reason" }
        foreach ($os in @(@(19045,'Client','2022'),@(22631,'Client','2026'),@(20348,'Server','2026'))) {
            $fake.WindowsBuild = $os[0]
            $fake.WindowsType = $os[1]
            $plan = (Install-RelayToolchain -Engine $null -Project $null -PlanOnly) -join ' '
            if ($plan -notmatch "BuildTools-$($os[2])" -or $plan -notmatch 'mode=quiet restart=deferred' -or
                !$plan.Contains($fake.Profile.CompilerComponent) -or !$plan.Contains($fake.Profile.SdkComponent) -or
                !$plan.Contains($fake.Profile.ClangComponent)) {
                throw "Incorrect fresh install plan for build $($os[0]): $plan"
            }
        }
        if ($calls.Count) { throw 'Read-only planning contacted the installer.' }
        $fake.WindowsBuild = 19045
        $fake.WindowsType = 'Client'
        $reason = ''
        try { Install-RelayToolchain -Engine $null | Out-Null } catch { $reason = $_.Exception.Message }
        if ($reason -notlike 'download interrupted*Log:*' -or $calls.Count -ne 1) { throw 'Unexpected interrupted setup handling.' }
        $simulate.Interrupt = $false
        $rows = @(Install-RelayToolchain -Engine $null)
        $ownedPath=[IO.Path]::Combine($env:ProgramFiles,'PlayableRelay','BuildTools')
        $expectedPath=if (Test-Path -LiteralPath $ownedPath) { '' } else { ' --installPath "'+$ownedPath+'"' }
        if ($rows[-1] -notlike 'RESTART_REQUIRED*' -or $calls.Count -ne 3 -or
            $calls[0] -ne $fake.Profile.BuildTools2022Installer -or $calls[2].Verb -ne 'RunAs' -or
            $calls[2].Args -ne "--wait$expectedPath --quiet --norestart --add $($fake.Profile.CompilerComponent) --add $($fake.Profile.SdkComponent) --add $($fake.Profile.ClangComponent)") {
            throw 'Retry did not select the expected components and restart status.'
        }
        $fake.Instances = @([pscustomobject]@{installationVersion='18.1';installationPath='C:\Licensed VS';productId='Microsoft.VisualStudio.Product.Professional'})
        $fake.SDKs = @('10.0.26100.0')
        $fake.Compilers = @('14.44.35230')
        $plan = (Install-RelayToolchain -PlanOnly) -join ' '
        if (!$plan.Contains("components=$($fake.Profile.ClangComponent) source=") -or $calls.Count -ne 3) {
            throw "Expected Clang-only repair without side effects: $plan"
        }
        $simulate.Exit = 0
        $reason = ''
        try { Install-RelayToolchain | Out-Null } catch { $reason = $_.Exception.Message }
        if ($reason -notmatch 'Clang x64' -or $calls.Count -ne 4 -or
            $calls[3].Args -ne ('modify --installPath "C:\Licensed VS" --quiet --norestart --add ' + $fake.Profile.ClangComponent)) {
            throw "Incomplete Clang installation returned success or modified unrelated components: $reason"
        }
        $simulate.Exit = 3010
        $fake.Clang = [pscustomobject]@{Version='19.1.5'; Compiler='fixture'; Server='fixture'}
        $fake.Compilers = @()
        $plan = (Install-RelayToolchain -PlanOnly) -join ' '
        if (!$plan.Contains('modify=C:\Licensed VS') -or !$plan.Contains($fake.Profile.CompilerComponent) -or $plan.Contains($fake.Profile.SdkComponent)) {
            throw "Existing SDK and licensed VS were not reused: $plan"
        }
        $fake.Compilers = @('14.44.35230')
        $fake.SDKs = @()
        $plan = (Install-RelayToolchain -PlanOnly) -join ' '
        if (!$plan.Contains($fake.Profile.SdkComponent) -or $plan.Contains($fake.Profile.CompilerComponent)) { throw "Incorrect SDK-only plan: $plan" }
        $fake.SDKs = @('10.0.26100.0')
        $fake.NetFxSdk = $null
        $plan = (Install-RelayToolchain -PlanOnly) -join ' '
        if (!$plan.Contains($fake.Profile.NetFxSdkComponent) -or $plan.Contains($fake.Profile.CompilerComponent) -or $plan.Contains($fake.Profile.SdkComponent)) { throw "Incorrect NETFXSDK-only plan: $plan" }
        $reason = ''
        try { Write-RelayDoctor -Engine $null -Project $null | Out-Null } catch { $reason = $_.Exception.Message }
        if ($reason -notmatch 'NETFXSDK') { throw "Missing NETFXSDK diagnosis: $reason" }
        $fake.NetFxSdk = 'fixture'
        if ((Install-RelayToolchain) -ne 'TOOLCHAIN_REUSED' -or $calls.Count -ne 4) { throw 'Rerun attempted to reinstall a working toolchain.' }
        if ((Install-RelayToolchain -Offline -InstallerDirectory $scratch) -ne 'TOOLCHAIN_REUSED') { throw 'Healthy offline installation requested a layout.' }
        $fake.SDKs = @()
        $plan = (Install-RelayToolchain -Offline -InstallerDirectory $scratch -PlanOnly) -join ' '
        if (!$plan.Contains('LAYOUT_REQUIRED') -or !$plan.Contains('vs_professional.exe')) { throw "Missing layout details: $plan" }
        $reason = ''
        try { Install-RelayToolchain -Offline -InstallerDirectory $scratch | Out-Null } catch { $reason = $_.Exception.Message }
        if (!$reason.Contains('Missing offline VS layout files') -or $calls.Count -ne 4) { throw 'Missing layout should stop before download or execution.' }
        $layoutDir = [IO.Directory]::CreateDirectory((Join-Path $scratch 'vs-layout')).FullName
        foreach ($file in @('vs_professional.exe','ChannelManifest.json','Catalog.json')) { [IO.File]::WriteAllText((Join-Path $layoutDir $file),'test fixture') }
        $layoutJson = Join-Path $layoutDir 'Layout.json'
        [IO.File]::WriteAllText($layoutJson,'{"productId":"Microsoft.VisualStudio.Product.Professional","channelId":"VisualStudio.17.Release"}')
        $plan = (Install-RelayToolchain -Offline -InstallerDirectory $scratch -PlanOnly) -join ' '
        if (!$plan.Contains('Supply a matching layout')) { throw "Incompatible layout accepted: $plan" }
        [IO.File]::WriteAllText($layoutJson,'{"productId":"Microsoft.VisualStudio.Product.Professional","channelId":"VisualStudio.18.Stable"}')
        $simulate.Elevated = $true
        $rows = @(Install-RelayToolchain -Offline -InstallerDirectory $scratch)
        if ($rows[-1] -notlike 'RESTART_REQUIRED*' -or $calls.Count -ne 5 -or
            $calls[4].Verb -or $calls[4].Args -ne ('modify --installPath "C:\Licensed VS" --wait --noWeb --quiet --norestart --add ' + $fake.Profile.SdkComponent)) {
            throw 'Offline modify did not use the layout bootstrapper, --noWeb and the missing SDK.'
        }
        $fake.Instances = @()
        $fake.Compilers = @()
        $installedClang = $fake.Clang
        $fake.Clang = $null
        $fake.WindowsBuild = 19045
        [IO.File]::WriteAllText((Join-Path $layoutDir 'vs_community.exe'),'test fixture')
        [IO.File]::WriteAllText($layoutJson,'{"productId":"Microsoft.VisualStudio.Product.Community","channelId":"VisualStudio.17.Release"}')
        $rows = @(Install-RelayToolchain -Offline -InstallerDirectory $scratch)
        if ($rows[-1] -notlike 'RESTART_REQUIRED*' -or $calls[5].File -notlike '*vs_community.exe' -or
            $calls[5].Args -notlike "*--noWeb --quiet --norestart*--add $($fake.Profile.ClangComponent)") {
            throw 'Explicitly supplied Community layout could not provision a clean offline machine.'
        }
        $fake.Clang = $installedClang
        $simulate.Elevated = $false
        $simulate.CancelUac = $true
        $reason = ''
        try { Install-RelayToolchain -Offline -InstallerDirectory $scratch | Out-Null } catch { $reason = $_.Exception.Message }
        if ($calls.Count -ne 7 -or $calls[6].Verb -ne 'RunAs' -or $reason -notmatch 'canceled \(1223\).*Log: (.+)$' -or
            (Get-Content -LiteralPath $Matches[1] -Raw) -notmatch 'elevationRequested=True') { throw "Canceled UAC was not recorded once: $reason" }
        $simulate.CancelUac = $false
        $simulate.Exit = 1618
        $reason = ''
        try { Install-RelayToolchain -Offline -InstallerDirectory $scratch | Out-Null } catch { $reason = $_.Exception.Message }
        if ($reason -notmatch 'busy.*1618.*Log: (.+)$' -or (Get-Content -LiteralPath $Matches[1] -Raw) -notmatch 'exitCode=1618') {
            throw 'Retryable installer collision was not recorded.'
        }
        $fake.Instances = @([pscustomobject]@{installationVersion='18.1';installationPath='C:\Licensed VS';productId='Microsoft.VisualStudio.Product.Professional'})
        $fake.Compilers = @('14.44.35230'); $fake.SDKs = @('10.0.26100.0'); $fake.NetFxSdk = $null
        $simulate.Elevated = $true; $simulate.Exit = 3010
        $before = $calls.Count
        $rows = @(Install-RelayToolchain -Engine $null)
        if ($rows[-1] -notlike 'RESTART_REQUIRED*' -or $calls.Count -ne ($before + 1) -or $calls[$before].Args -notlike "*--add $($fake.Profile.NetFxSdkComponent)" -or $calls[$before].Args -like "*--add $($fake.Profile.SdkComponent)*") { throw 'NETFXSDK-only installation did not request precisely the missing component.' }
        $fake.NetFxSdk = 'fixture'
        if ((Install-RelayToolchain -Engine $null) -ne 'TOOLCHAIN_REUSED') { throw 'NETFXSDK retry did not reuse the repaired installation.' }
    }
    Write-Output 'TOOLCHAIN_SETUP_OK quiet Build Tools, OS-specific plans, component reuse, offline IDE layout, UAC, retry and reboot logs'
} finally {
    $env:LOCALAPPDATA = $previousAppData
    $resolved = [IO.Path]::GetFullPath($scratch)
    if ([IO.Path]::GetDirectoryName($resolved) -eq [IO.Path]::GetTempPath().TrimEnd('\','/') -and
        [IO.Path]::GetFileName($resolved) -match '^PlayableRelay-engine-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
