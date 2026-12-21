# Windows PowerShell 5.1. UE 5.9 ships its own UBT, .NET and editor Python.
function Get-RelayEngine {
    param([string] $Project, [string] $EngineRoot)
    $association = '5.9'
    $sourceRoot = $null
    if ($Project) {
        $descriptor = Get-Item -LiteralPath $Project -ErrorAction Stop
        if ($descriptor.Extension -ne '.uproject') { throw "Expected a .uproject file: $Project" }
        $association = [string](Get-Content -LiteralPath $descriptor.FullName -Raw -Encoding UTF8 | ConvertFrom-Json).EngineAssociation
        if ($association -match '^\d+\.\d+$' -and $association -ne '5.9') {
            throw "Project selects UE $association. This release supports 5.9. Keep the existing project association."
        }
        if (!$association) {
            for ($ancestor = $descriptor.Directory; $ancestor; $ancestor = $ancestor.Parent) {
                if (Test-Path -LiteralPath (Join-Path $ancestor.FullName 'Engine/Build/Build.version')) {
                    $sourceRoot = $ancestor.FullName
                    break
                }
            }
        }
    }
    $registry = Get-Item -LiteralPath 'HKCU:/Software/Epic Games/Unreal Engine/Builds' -ErrorAction SilentlyContinue
    $registration = if ($registry -and $association) { $registry.GetValue($association) }
    $boundRoot = if ($association -ne '5.9') { if ($registration) { $registration } else { $sourceRoot } }
    if ($EngineRoot) {
        $EngineRoot = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EngineRoot)
        $roots = @($EngineRoot)
        if ($boundRoot -and [IO.Path]::GetFullPath($EngineRoot).TrimEnd('\','/') -ne [IO.Path]::GetFullPath($boundRoot).TrimEnd('\','/')) {
            throw "Explicit engine root differs from the project registration: $boundRoot"
        }
    } elseif ($association -ne '5.9') {
        if (!$boundRoot) { throw "Cannot resolve project EngineAssociation '$association'. Supply its matching -EngineRoot." }
        $roots = @($boundRoot)
    } elseif ($env:UE_5_9_ROOT) {
        $roots = @($env:UE_5_9_ROOT)
    } else {
        $roots = @()
        $manifest = Join-Path $env:ProgramData 'Epic/UnrealEngineLauncher/LauncherInstalled.dat'
        if (Test-Path -LiteralPath $manifest) {
            $catalog = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
            $roots += @($catalog.InstallationList | Where-Object AppName -eq 'UE_5.9' | ForEach-Object InstallLocation)
        }
        $roots += Join-Path $env:ProgramFiles 'Epic Games/UE_5.9'
        $roots += $registration
        if ($registry) { $roots += @($registry.GetValueNames() | ForEach-Object { $registry.GetValue($_) }) }
    }
    foreach ($candidate in $roots) {
        if (!$candidate) { continue }
        $root = [IO.Path]::GetFullPath($candidate)
        $buildVersion = Join-Path $root 'Engine/Build/Build.version'
        $editor = Join-Path $root 'Engine/Binaries/Win64/UnrealEditor.exe'
        if (!(Test-Path -LiteralPath $buildVersion -PathType Leaf) -or !(Test-Path -LiteralPath $editor -PathType Leaf)) { continue }
        $v = Get-Content -LiteralPath $buildVersion -Raw | ConvertFrom-Json
        if ($v.MajorVersion -eq 5 -and $v.MinorVersion -eq 9) {
            return [pscustomobject]@{
                Root = $root
                Editor = $editor
                CmdEditor = Join-Path $root 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
                Version = "5.9.$($v.PatchVersion)"
            }
        }
    }
    throw "Missing UE 5.9 editor for '$association'. Install via Epic Games Launcher or supply the matching -EngineRoot."
}

function Get-RelayNetFxSdk {
    # Match UBT's registry views and selection order; validate the selected SDK's actual build inputs.
    $preferred = @('4.6.2','4.6.1','4.6')
    $candidate = $null
    if ($env:UE_SDKS_ROOT) {
        foreach ($version in $preferred) {
            $dir = Join-Path $env:UE_SDKS_ROOT "HostWin64/Win64/Windows Kits/NETFXSDK/$version"
            if (Test-Path -LiteralPath (Join-Path $dir 'Include/um/mscoree.h') -PathType Leaf) { $candidate = $dir; break }
        }
    }
    if (!$candidate) {
        $roots = @()
        try {
            foreach ($view in @([Microsoft.Win32.RegistryView]::Registry64, [Microsoft.Win32.RegistryView]::Registry32)) {
                foreach ($hive in @([Microsoft.Win32.RegistryHive]::CurrentUser, [Microsoft.Win32.RegistryHive]::LocalMachine)) {
                    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey($hive, $view)
                    $key = $base.OpenSubKey('SOFTWARE\Microsoft\Microsoft SDKs\NETFXSDK')
                    $roots += [pscustomobject]@{ Base = $base; Key = $key }
                }
            }
            $names = @($roots | Where-Object { $_.Key } | ForEach-Object { $_.Key.GetSubKeyNames() } | Select-Object -Unique)
            $ordered = @($preferred)
            $max = @($names | Where-Object { $v = $null; [version]::TryParse($_, [ref]$v) } | Sort-Object { [version]$_ } -Descending | Select-Object -First 1)
            $ordered += $max
            foreach ($name in $ordered) {
                foreach ($root in $roots) {
                    if (!$root.Key) { continue }
                    $sub = $root.Key.OpenSubKey($name)
                    try { $value = if ($sub) { $sub.GetValue('KitsInstallationFolder') } else { $null } } finally { if ($sub) { $sub.Dispose() } }
                    if ($value -and (Test-Path -LiteralPath $value -PathType Container)) { $candidate = $value; break }
                }
                if ($candidate) { break }
            }
        } finally { foreach ($root in $roots) { if ($root.Key) { $root.Key.Dispose() }; $root.Base.Dispose() } }
    }
    if ($candidate -and (Test-Path -LiteralPath (Join-Path $candidate 'Include/um/mscoree.h') -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $candidate 'Lib/um/x64/mscoree.lib') -PathType Leaf)) { return $candidate }
    return $null
}

function Get-RelayClangMinimum($Policy, $MsvcVersion) {
    $minimum = [version]$Policy.MinimumClangVersion
    foreach ($rule in $Policy.MinimumRequiredClangVersion) {
        $family, $major = $rule.Split('-')
        if ($MsvcVersion -and $MsvcVersion -ge [version]$family -and [int]$major -gt $minimum.Major) {
            $minimum = [version]::new([int]$major,0,0)
        }
    }
    return $minimum
}

function Test-RelayAmd64Image([string]$Path) {
    if (![IO.File]::Exists($Path)) { return $false }
    try {
        $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($Path))
        try {
            if ($reader.ReadUInt16() -ne 0x5a4d) { return $false }
            $reader.BaseStream.Position = 0x3c
            $reader.BaseStream.Position = $reader.ReadUInt32()
            return ($reader.ReadUInt32() -eq 0x4550 -and $reader.ReadUInt16() -eq 0x8664)
        } finally { $reader.Dispose() }
    } catch [IO.IOException] { return $false }
}

function Find-RelayClang($Roots, [version]$Minimum) {
    # UBT discovers the compiler by installation root, not by a PATH-only alias.
    foreach ($root in $Roots) {
        if (!$root -or ![IO.Path]::IsPathRooted($root)) { continue }
        $compiler = Join-Path $root 'bin/clang-cl.exe'
        $server = Join-Path $root 'bin/clangd.exe'
        if (!(Test-RelayAmd64Image $compiler) -or !(Test-RelayAmd64Image $server)) { continue }
        $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($compiler)
        $version = [version]::new($info.FileMajorPart,$info.FileMinorPart,$info.FileBuildPart)
        if ($version -lt $Minimum) { continue }
        if (![IO.File]::Exists((Join-Path $root "lib/clang/$($version.Major)/include/stddef.h"))) { continue }
        return [pscustomobject]@{ Root=$root; Compiler=$compiler; Server=$server; Version=$version }
    }
}

function Get-RelayToolchain {
    param($Engine, [string] $Project)
    $profileFile = Join-Path (Split-Path -Parent $PSScriptRoot) 'offline/toolchain-ue5.9-win64.v1.json'
    $profile = Get-Content -LiteralPath $profileFile -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
    $policy = $profile
    if ($Engine) {
        $policyFile = Join-Path $Engine.Root 'Engine/Config/Windows/Windows_SDK.json'
        $policy = Get-Content -LiteralPath $policyFile -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
    }
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
    $instances = @()
    if (Test-Path -LiteralPath $vswhere) {
        $instances = @((& $vswhere -all -products '*' -format json | Out-String | ConvertFrom-Json) |
            Where-Object { $_.productId -match '^Microsoft\.VisualStudio\.Product\.(Community|Professional|Enterprise|BuildTools)$' -and
                ([version]$_.installationVersion -ge [version]$profile.MinimumVisualStudio) })
    }
    $compilers = foreach ($instance in $instances) {
        if (!$instance.isComplete) { continue }
        $msvcDir = Join-Path $instance.installationPath 'VC/Tools/MSVC'
        foreach ($family in (Get-ChildItem -LiteralPath $msvcDir -Directory -ErrorAction SilentlyContinue)) {
            $compiler = Get-Item -LiteralPath (Join-Path $family.FullName 'bin/Hostx64/x64/cl.exe') -ErrorAction SilentlyContinue
            if (!$compiler -or !(Test-Path -LiteralPath (Join-Path $family.FullName 'lib/x64/libcmt.lib'))) { continue }
            $version = [version]$compiler.VersionInfo.ProductVersion
            # UBT compares three fields. Directory family numbers can predate patched binaries.
            $version = [version]::new($version.Major,$version.Minor,$version.Build)
            if ($version -lt [version]$policy.MinimumVisualCppVersion) { continue }
            $banned = @($policy.BannedVisualCppVersions | Where-Object {
                $limits = $_.Split('-')
                $version -ge [version]$limits[0] -and $version -le [version]$limits[1]
            })
            if ($banned.Count) { continue }
            $preferred = @($policy.PreferredVisualCppVersions | Where-Object {
                $limits = $_.Split('-')
                $version -ge [version]$limits[0] -and $version -le [version]$limits[1]
            })
            [pscustomobject]@{
                Version = $version; Label = "$version [$($instance.productId)]"
                Compiler = $compiler.FullName; ToolsDir = $family.FullName; Preferred = [bool]$preferred.Count
            }
        }
    }
    $kitKey = Get-Item -LiteralPath 'HKLM:/SOFTWARE/WOW6432Node/Microsoft/Windows Kits/Installed Roots' -ErrorAction SilentlyContinue
    $kitDir = if ($kitKey) { $kitKey.GetValue('KitsRoot10') }
    if (!$kitDir) { $kitDir = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits/10' }
    $sdkVersions = foreach ($inc in (Get-ChildItem -LiteralPath (Join-Path $kitDir 'Include') -Directory -ErrorAction SilentlyContinue)) {
        $sdk = $null
        if (![version]::TryParse($inc.Name, [ref]$sdk)) { continue }
        if ($sdk -lt [version]$profile.DocumentedMinimumWindowsSdk -or $sdk -lt [version]$policy.MinVersion -or $sdk -gt [version]$policy.MaxVersion) { continue }
        if ((Test-Path -LiteralPath (Join-Path $inc.FullName 'um/Windows.h')) -and
            (Test-Path -LiteralPath (Join-Path $inc.FullName 'ucrt/stdlib.h')) -and
            (Test-Path -LiteralPath (Join-Path $kitDir "Lib/$sdk/um/x64/kernel32.lib")) -and
            (Test-Path -LiteralPath (Join-Path $kitDir "Lib/$sdk/ucrt/x64/ucrt.lib")) -and
            (Test-Path -LiteralPath (Join-Path $kitDir "bin/$sdk/x64/rc.exe"))) { $sdk.ToString() }
    }
    $selectedCompiler = $compilers | Sort-Object Preferred,Version -Descending | Select-Object -First 1
    $minimum = Get-RelayClangMinimum $policy $selectedCompiler.Version
    $roots = @($env:LLVM_PATH, (Join-Path $env:ProgramFiles 'LLVM'))
    foreach ($vs in $instances) {
        if ($vs.isComplete) { $roots += Join-Path $vs.installationPath 'VC/Tools/Llvm/x64' }
    }
    $clang = Find-RelayClang $roots $minimum
    $sdks = @($sdkVersions | Where-Object { $_ } | Sort-Object { [version]$_ } -Descending)
    $selectedSdk = if ($policy.MainVersion -in $sdks) { $policy.MainVersion } else { $sdks | Select-Object -First 1 }
    $os = Get-ItemProperty -LiteralPath 'HKLM:/SOFTWARE/Microsoft/Windows NT/CurrentVersion'
    [pscustomobject]@{
        Profile = $profile; Compilers = @($compilers | ForEach-Object { if ($_) { $_.Label } })
        SDKs = $sdks; NetFxSdk = Get-RelayNetFxSdk; Instances = $instances; Compiler = $selectedCompiler
        KitDir = $kitDir; SdkVersion = $selectedSdk
        Clang = $clang; MinimumClang = $minimum
        WindowsBuild = [int]$os.CurrentBuildNumber; WindowsType = $os.InstallationType
    }
}

function Write-RelayDoctor {
    param($Engine, [string] $Project)
    $state = Get-RelayToolchain $Engine
    if ($Engine) { Write-Output "ENGINE version=$($Engine.Version) root=$($Engine.Root)" }
    else { Write-Output "TOOLCHAIN_PROFILE $($state.Profile.Profile) windows-x64" }
    Write-Output "MSVC $($state.Compilers -join ', ')"
    Write-Output "SDK $($state.SDKs -join ', ')"
    Write-Output "NETFXSDK $($state.NetFxSdk)"
    Write-Output "CLANG $($state.Clang.Version) compiler=$($state.Clang.Compiler) clangd=$($state.Clang.Server)"
    $work = if ($Project) { (Get-Item -LiteralPath $Project -ErrorAction Stop).DirectoryName } else { $PWD.Path }
    $volumes = @([IO.Path]::GetPathRoot($work))
    if ($Engine) { $volumes += [IO.Path]::GetPathRoot($Engine.Root) }
    $missing = @()
    foreach ($volume in $volumes | Select-Object -Unique) {
        $drive = [IO.DriveInfo]::new($volume)
        Write-Output "DISK volume=$volume freeGiB=$([math]::Round($drive.AvailableFreeSpace / 1GB, 1))"
        if (!$drive.AvailableFreeSpace) { $missing += "free space on $volume" }
    }
    if (!$state.Compilers.Count) { $missing += 'compatible Visual Studio C++ x64 compiler' }
    if (!$state.SDKs.Count) { $missing += "Windows SDK x64 $($state.Profile.DocumentedMinimumWindowsSdk) or newer" }
    if (!$state.NetFxSdk) { $missing += '.NET Framework SDK (NETFXSDK x64)' }
    if (!$state.Clang) { $missing += "Clang x64 >= $($state.MinimumClang), clangd and builtin headers" }
    if ($Engine) {
        foreach ($part in @('Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll', 'Engine/Binaries/ThirdParty/DotNet/10.0/win-x64/dotnet.exe')) {
            if (!(Test-Path -LiteralPath (Join-Path $Engine.Root $part) -PathType Leaf)) {
                $missing += "$part (verify or rebuild this UE installation)"
            }
        }
    }
    if ($missing.Count) { throw "Missing $($missing -join ' and '). Run install-toolchain for Microsoft components, then rerun doctor." }
    if ($Engine) { Write-Output 'TOOLCHAIN_READY Run build to verify the selected Editor Target.' }
    else { Write-Output "TOOLCHAIN_READY profile=$($state.Profile.Profile) scope=Windows-native-development" }
}

function Test-RelayElevated {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    try {
        $principal = [Security.Principal.WindowsPrincipal]::new($identity)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } finally { $identity.Dispose() }
}

function Install-RelayToolchain {
    param($Engine, [string] $Project, [switch] $PlanOnly, [switch] $Offline, [string] $InstallerDirectory)
    . (Join-Path $PSScriptRoot 'managed-build-tools.ps1')
    $state = Get-RelayToolchain $Engine
    if ($state.Compilers.Count -and $state.SDKs.Count -and $state.NetFxSdk -and $state.Clang) {
        if (!$PlanOnly) { Complete-RelayPendingBuildTools }
        Write-Output 'TOOLCHAIN_REUSED'; return
    }
    $instances = @($state.Instances | Sort-Object { [version]$_.installationVersion } -Descending)
    $instance = $instances | Select-Object -First 1
    $layoutIssue = $null
    $layout = $null
    if ($Offline) {
        if (!$InstallerDirectory) { $InstallerDirectory = Join-Path $env:LOCALAPPDATA 'PlayableRelay/downloads' }
        $directory = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($InstallerDirectory)
        $layoutDir = Join-Path $directory 'vs-layout'
        if (Test-Path -LiteralPath (Join-Path $directory 'Layout.json') -PathType Leaf) { $layoutDir = $directory }
        $layoutFile = Join-Path $layoutDir 'Layout.json'
        if (Test-Path -LiteralPath $layoutFile -PathType Leaf) {
            try { $layout = Get-Content -LiteralPath $layoutFile -Encoding UTF8 -Raw | ConvertFrom-Json -ErrorAction Stop }
            catch { $layoutIssue = "Invalid offline Layout.json in $layoutDir. Verify or recreate the Microsoft layout." }
            $matching = $instances | Where-Object {
                $layout -and $_.productId -eq $layout.productId -and $layout.channelId -like "VisualStudio.$(([version]$_.installationVersion).Major).*"
            } | Select-Object -First 1
            if ($matching) { $instance = $matching }
        }
    }
    $components = @()
    if (!$state.Compilers.Count) { $components += $state.Profile.CompilerComponent }
    if (!$state.SDKs.Count) { $components += $state.Profile.SdkComponent }
    if (!$state.NetFxSdk) { $components += $state.Profile.NetFxSdkComponent }
    if (!$state.Clang) { $components += $state.Profile.ClangComponent }
    $arguments = @()
    $download = $null
    if ($instance) {
        $product = $instance.productId
        $major = ([version]$instance.installationVersion).Major
        $installer = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/setup.exe'
        $arguments += @('modify', '--installPath', ('"' + $instance.installationPath + '"'))
        $operation = "modify=$($instance.installationPath)"
        $source = 'Microsoft-Visual-Studio-Installer'
    } else {
        $arguments += '--wait'
        $edition = '2026'
        $major = 18
        $product = 'Microsoft.VisualStudio.Product.BuildTools'
        $uri = $state.Profile.BuildToolsInstaller
        if (($state.WindowsType -eq 'Client' -and $state.WindowsBuild -lt 22000) -or $state.WindowsBuild -lt 17763) {
            $edition = '2022'
            $major = 17
            $uri = $state.Profile.BuildTools2022Installer
        }
        # An explicitly supplied compatible offline layout can carry an already licensed IDE.
        if ($layout -and $layout.productId -match '^Microsoft\.VisualStudio\.Product\.(Community|Professional|Enterprise|BuildTools)$' -and
            ($layout.channelId -like "VisualStudio.$major.*" -or $layout.channelId -like 'VisualStudio.17.*')) {
            $product = $layout.productId
            if ($layout.channelId -like 'VisualStudio.17.*') { $major = 17; $edition = '2022' }
        }
        $operation = "new=Visual-Studio-$($product.Split('.')[-1])-$edition windowsBuild=$($state.WindowsBuild)"
        if (!$Offline -and $product -eq 'Microsoft.VisualStudio.Product.BuildTools') {
            $dedicated=Get-RelayDedicatedBuildToolsPath
            if (!(Test-Path -LiteralPath $dedicated)) {
                $arguments+=@('--installPath',('"'+$dedicated+'"'))
                $recordDedicated=$true
            }
        }
        $source = $uri
    }
    if ($Offline) {
        $source = $layoutDir
        $bootstrap = 'vs_' + $product.Split('.')[-1].ToLowerInvariant() + '.exe'
        $installer = Join-Path $source $bootstrap
        $missing = @(@($bootstrap, 'Layout.json', 'Catalog.json', 'ChannelManifest.json') |
            Where-Object { !(Test-Path -LiteralPath (Join-Path $source $_) -PathType Leaf) })
        if ($missing.Count) {
            $layoutIssue = "Missing offline VS layout files in $source : $($missing -join ', '). Prepare the Microsoft layout for $product $major with $($components -join ', ')."
        } elseif (!$layoutIssue -and ($layout.productId -ne $product -or $layout.channelId -notlike "VisualStudio.$major.*")) {
            $layoutIssue = "Offline layout at $source targets '$($layout.productId)' on '$($layout.channelId)'. Supply a matching layout for $product $major."
        }
        if ($instance) { $arguments += '--wait' }
        $arguments += '--noWeb'
    }
    $arguments += @('--quiet','--norestart')
    Write-Output "TOOLCHAIN_PLAN $operation components=$($components -join ',') source=$source mode=quiet restart=deferred"
    if ($Offline -and $layoutIssue) {
        if ($PlanOnly) { Write-Output "LAYOUT_REQUIRED $layoutIssue"; return }
        throw $layoutIssue
    }
    foreach ($component in $components) { $arguments += @('--add',$component) }
    Write-Output 'TOOLCHAIN_AUTHORITY Installation uses the Microsoft license for the selected product. Windows requests UAC only if elevation is needed.'
    if ($PlanOnly) { return }
    if ($instance -and !$Offline -and !(Test-Path -LiteralPath $installer)) { throw 'Repair the Microsoft Visual Studio Installer and rerun install-toolchain.' }
    $logs = [IO.Directory]::CreateDirectory((Join-Path $env:LOCALAPPDATA 'PlayableRelay/logs'))
    $log = Join-Path $logs.FullName ('vs-install-' + [guid]::NewGuid().ToString('N') + '.log')
    "startedUtc=$([datetime]::UtcNow.ToString('o')) $operation source=$source arguments=$($arguments -join ' ')" |
        Set-Content -LiteralPath $log -Encoding UTF8
    Write-Output "TOOLCHAIN_INSTALL_LOG $log"
    try {
        if (!$instance -and !$Offline) {
            $download = Join-Path ([IO.Path]::GetTempPath()) ('vs_buildtools_' + [guid]::NewGuid().ToString('N') + '.exe')
            $installer = $download
        }
        if ($download) {
            Write-Output "Downloading Microsoft Visual Studio Build Tools $edition."
            Invoke-WebRequest -UseBasicParsing -Uri $uri -OutFile $download -ErrorAction Stop
        }
        $signature = Get-AuthenticodeSignature -LiteralPath $installer
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation(,|$)') {
            throw 'The Visual Studio installer does not have a valid Microsoft signature. Download it again from Microsoft.'
        }
        $launch = @{ FilePath = $installer; ArgumentList = $arguments; WindowStyle = 'Hidden'; PassThru = $true; Wait = $true; ErrorAction = 'Stop' }
        if (!(Test-RelayElevated)) { $launch.Verb = 'RunAs' }
        "launchUtc=$([datetime]::UtcNow.ToString('o')) elevationRequested=$($launch.ContainsKey('Verb')) nativeLogs=%TEMP%\dd_*.log" |
            Add-Content -LiteralPath $log -Encoding UTF8
        $process = Start-Process @launch
        "finishedUtc=$([datetime]::UtcNow.ToString('o')) exitCode=$($process.ExitCode)" | Add-Content -LiteralPath $log -Encoding UTF8
        if ($process.ExitCode -in @(3010,1641)) {
            if ($recordDedicated) { Set-RelayPendingBuildTools }
            Write-Output 'RESTART_REQUIRED After reboot, rerun the original setup command.'; return
        }
        if ($process.ExitCode -in @(1001,1003,1618,8006)) { throw "Microsoft Installer is busy or Visual Studio is open (exit $($process.ExitCode)). Close it when your work is saved and rerun setup." }
        if ($process.ExitCode -in @(5007,8010)) { throw "Microsoft Installer rejected the system requirements (exit $($process.ExitCode)). Check the OS, servicing updates and Microsoft installer log for the selected edition." }
        if ($process.ExitCode -ne 0) { throw "Visual Studio Installer exited $($process.ExitCode). Review the installer log and rerun install-toolchain." }
        if ($recordDedicated) {
            try { Save-RelayDedicatedBuildTools }
            catch { Write-Output "TOOLCHAIN_OWNERSHIP_UNVERIFIED automaticRemoval=unavailable detail=$($_.Exception.Message)" }
        }
        Write-RelayDoctor -Engine $Engine -Project $Project
    } catch {
        $reason = $_.Exception.Message
        for ($cause = $_.Exception; $cause; $cause = $cause.InnerException) {
            if ($cause -is [ComponentModel.Win32Exception] -and $cause.NativeErrorCode -eq 1223) {
                $reason = 'Windows elevation was canceled (1223). Rerun setup when an administrator can approve UAC.'
                break
            }
        }
        "failure=$reason" | Add-Content -LiteralPath $log -Encoding UTF8
        throw "$reason Log: $log"
    } finally {
        if ($download -and (Test-Path -LiteralPath $download)) { Remove-Item -LiteralPath $download }
    }
}

function Invoke-RelayToolchainProbe {
    param($Engine)
    $state = Get-RelayToolchain -Engine $Engine
    if (!$state.Compiler -or !$state.SdkVersion) { throw 'Missing native compiler or Windows SDK. Run doctor, then install-toolchain.' }
    if (!$state.Clang) { throw 'Missing compatible Clang x64, clangd or builtin headers. Run install-toolchain and retry.' }
    $tempRoot = [IO.Path]::GetTempPath()
    $work = [IO.Directory]::CreateDirectory((Join-Path $tempRoot ('PlayableRelay-probe-' + [guid]::NewGuid().ToString('N')))).FullName
    $kits = $state.KitDir
    $sdk = $state.SdkVersion
    $vc = $state.Compiler.ToolsDir
    $cl = $state.Compiler.Compiler
    $link = Join-Path ([IO.Path]::GetDirectoryName($cl)) 'link.exe'
    $cpp = Join-Path $work 'probe.cpp'
    $obj = Join-Path $work 'probe.obj'
    $exe = Join-Path $work 'probe.exe'
    try {
        [IO.File]::WriteAllText($cpp, "#include <windows.h>`nint main() { SYSTEM_INFO info{}; GetNativeSystemInfo(&info); return sizeof(void*) == 8 && info.dwNumberOfProcessors > 0 ? 0 : 1; }")
        & $cl /nologo /c /X /MT "/I$vc/include" "/I$kits/Include/$sdk/shared" "/I$kits/Include/$sdk/um" "/I$kits/Include/$sdk/ucrt" "/Fo$obj" $cpp | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "MSVC compile probe failed (exit $LASTEXITCODE)." }
        & $link /nologo /MACHINE:X64 "/LIBPATH:$vc/lib/x64" "/LIBPATH:$kits/Lib/$sdk/um/x64" "/LIBPATH:$kits/Lib/$sdk/ucrt/x64" "/OUT:$exe" $obj kernel32.lib | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Windows SDK link probe failed (exit $LASTEXITCODE)." }
        & $exe
        if ($LASTEXITCODE -ne 0) { throw "Native x64 probe failed to run (exit $LASTEXITCODE)." }
        [IO.File]::WriteAllText($cpp, "#include <stddef.h>`nstatic_assert(sizeof(void*) == 8, ""x64"");")
        & $state.Clang.Compiler /nologo /Zs /TP $cpp | Out-Host
        if ($LASTEXITCODE) { throw "Clang x64 probe failed (exit $LASTEXITCODE)." }
        $serverVersion = & $state.Clang.Server --version
        if ($LASTEXITCODE -or "$serverVersion" -notmatch 'clangd version') { throw 'clangd version probe failed.' }
        Write-Output "TOOLCHAIN_VERIFIED cl=$($state.Compiler.Version) sdk=$sdk compiled=true linked=true ran=true clang=$($state.Clang.Version) clangd=true"
    } finally {
        if ([IO.Path]::GetDirectoryName($work) -eq [IO.Path]::GetFullPath($tempRoot).TrimEnd('\','/') -and
            [IO.Path]::GetFileName($work) -match '^PlayableRelay-probe-[a-f0-9]{32}$') {
            Remove-Item -LiteralPath $work -Recurse -Force
        }
    }
}

function Invoke-RelayBuild {
    param($Engine, [string] $Project, [string] $Target, [switch] $Serial)
    $descriptor = Get-Item -LiteralPath $Project -ErrorAction Stop
    $selector = '-TargetType=Editor'
    if ($Target) {
        if ($Target -notmatch '^[A-Za-z_][A-Za-z_0-9]*$') { throw 'Pass a target name from Source (for example RelaySeedEditor).' }
        $selector = $Target
    }
    $runner = Join-Path $Engine.Root 'Engine/Binaries/ThirdParty/DotNet/10.0/win-x64/dotnet.exe'
    $ubt = Join-Path $Engine.Root 'Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll'
    $logs = [IO.Directory]::CreateDirectory((Join-Path $descriptor.DirectoryName 'Saved/Logs'))
    $log = Join-Path $logs.FullName ('RelayBuild-' + [guid]::NewGuid().ToString('N') + '.log')
    Write-Output "RELAY_ENGINE=$($Engine.Root)"
    Write-Output "BUILDING project=$($descriptor.FullName) selector=$selector log=$log"
    $extra = @()
    if ($Serial) { $extra = @('-NoUBA','-MaxParallelActions=1') }
    for ($attempt=0; $attempt -lt 3; $attempt++) {
        & $runner $ubt $selector Win64 Development "-Project=$($descriptor.FullName)" -WaitMutex -NoHotReloadFromIDE @extra "-Log=$log" |
            Where-Object { $_ -match 'Using Visual Studio .* toolchain|\berror\b(?!\s*=\s*(false|0)\b)|^Result:' } | Out-Host
        # UE 5.9 rotates the shared Trace.uba before acquiring -WaitMutex. Concurrent
        # starts can terminate the CLR before UBT has even created its project log.
        if ($LASTEXITCODE -ne -532462766 -or [IO.File]::Exists($log) -or $attempt -eq 2) { break }
        Start-Sleep -Milliseconds (300 * ($attempt + 1))
    }
    if ($LASTEXITCODE -ne 0) { throw "UBT exited $LASTEXITCODE. Inspect $log and run doctor. For projects with multiple editor targets, pass -Target." }
    Write-Output "BUILT project=$($descriptor.FullName) selector=$selector log=$log"
}

function New-RelayCppDatabase {
    param($Engine, [string] $Project, [string] $SourceFile, [string] $Target, [switch] $ProjectIndex)
    $folder = [IO.Path]::GetDirectoryName($Project)
    if ($ProjectIndex) {
        $leaf = [IO.Path]::GetFileName($folder)
        if ($leaf -match '[;*?]|\.\.\.') { throw 'The project directory name contains a UBT filter separator or wildcard.' }
        $filter = ".../$leaf/Source/...;.../$leaf/Plugins/.../Source/..."
    } else {
        if (!$SourceFile) { throw 'Supply SourceFile as a project-relative .cpp path.' }
        $relative = $SourceFile.Replace('\','/')
        if ($relative -notmatch '^(?:Source/|Plugins/[^:]+/Source/)[^:]+\.cpp$' -or
            $relative -match '(^|/)(\.{1,2}|)(/|$)' -or $relative -match '[*?"<>|]') {
            throw 'Pass the project-relative path of one .cpp file in Source or a project plugin Source directory.'
        }
        $source = Get-Item -LiteralPath (Join-Path $folder $relative) -ErrorAction Stop
        if ($source.PSIsContainer) { throw 'SourceFile must be a C++ translation unit.' }
        for ($item = $source; $item.FullName -ine $folder; $item = Get-Item -LiteralPath ([IO.Path]::GetDirectoryName($item.FullName))) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'The selected source crosses a reparse point. Select a source inside this project.' }
        }
        $filter = ".../$relative"
    }
    $targets = @(Get-ChildItem -LiteralPath (Join-Path $folder 'Source') -File -Filter '*.Target.cs')
    if (!$Target) {
        $editors = @($targets | Where-Object Name -like '*Editor.Target.cs')
        if ($editors.Count -ne 1) { throw 'Supply the Editor Target name declared in this project Source directory.' }
        $Target = $editors[0].Name -replace '\.Target\.cs$',''
    }
    if ($Target -notmatch '^[A-Za-z_][A-Za-z_0-9]*$' -or ($Target + '.Target.cs') -notin $targets.Name) { throw 'Target must name a declared project target.' }
    $clang = (Get-RelayToolchain -Engine $Engine).Clang
    if (!$clang) { throw 'Run install-toolchain to provision Clang x64, clangd and builtin headers, then retry the index.' }
    $output = [IO.Directory]::CreateDirectory((Join-Path $folder ('Saved/PlayableRelay/CompileDatabases/' + [guid]::NewGuid().ToString('N')))).FullName
    $runner = Join-Path $Engine.Root 'Engine/Binaries/ThirdParty/DotNet/10.0/win-x64/dotnet.exe'
    $ubt = Join-Path $Engine.Root 'Engine/Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll'
    $log = Join-Path $output 'ubt.log'
    & $runner $ubt '-Mode=GenerateClangDatabase' $Target Win64 Development "-Project=$Project" "-OutputDir=$output" "-Include=$filter" -NoPCH -NoUnity -WaitMutex "-Log=$log" | Out-Null
    if ($LASTEXITCODE) { throw "UBT compilation database generation failed (exit $LASTEXITCODE). Inspect $log." }
    $database = Join-Path $output 'compile_commands.json'
    $entries = @(Get-Content -Raw -Encoding UTF8 -LiteralPath $database | ConvertFrom-Json)
    if ($ProjectIndex) {
        $prefix = $folder.TrimEnd('\') + '\'
        $local = @($entries | ForEach-Object { $_ } | Where-Object {
            $path = [IO.Path]::GetFullPath($_.file)
            $path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) -and
                $path.Substring($prefix.Length).Replace('\','/') -match '^(Source/|Plugins/.+/Source/)'
        })
        if (!$local.Count) { throw "UBT returned no project translation units. Inspect $log." }
        $index = [IO.Directory]::CreateDirectory((Join-Path $folder 'Intermediate/PlayableRelay/clangd')).FullName
        $published = Join-Path $index 'compile_commands.json'
        $partial = Join-Path $index ([guid]::NewGuid().ToString('N') + '.tmp')
        try {
            [IO.File]::WriteAllText($partial,(ConvertTo-Json -InputObject $local -Depth 5),[Text.UTF8Encoding]::new($false))
            if (!(Test-Path -LiteralPath $published)) {
                try { [IO.File]::Move($partial,$published) } catch [IO.IOException] { if (!(Test-Path -LiteralPath $published)) { throw } }
            }
            if (Test-Path -LiteralPath $partial) {
                $backup = $partial + '.old'
                [IO.File]::Replace($partial,$published,$backup)
                [IO.File]::Delete($backup)
            }
        } finally { if ([IO.File]::Exists($partial)) { [IO.File]::Delete($partial) } }
        [ordered]@{status='ready';target=$Target;database=$published;entries=$local.Count;clangd=$clang.Server;log=$log} | ConvertTo-Json -Compress
        return
    }
    $matches = @($entries | ForEach-Object { $_ } | Where-Object { $_.file -and [IO.Path]::GetFullPath($_.file) -ieq $source.FullName })
    if (!$matches.Count) { throw "The compilation database contains no entry for the requested source. Inspect $log." }
    [ordered]@{status='ready';source=$source.FullName;target=$Target;database=$database;clangd=$clang.Server;log=$log} | ConvertTo-Json -Compress
}

function Invoke-RelayPlay {
    param($Engine, [string] $Project, [string] $Map)
    $descriptor = Get-Item -LiteralPath $Project -ErrorAction Stop
    $arguments = @('"' + $descriptor.FullName + '"')
    if ($Map) {
        if ($Map -notmatch '^/(?!/)[\p{L}\p{N}_]+(?:/[\p{L}\p{N}_]+)+$') { throw 'Pass a UE map package name such as /Game/Maps/L_Empty.' }
        $arguments += $Map
    }
    $arguments += '-EnablePlugins=PythonScriptPlugin'
    $arguments += '-ExecCmds="py import unreal; unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()"'
    $process = Start-Process -FilePath $Engine.Editor -ArgumentList $arguments -WindowStyle Normal -PassThru
    Write-Output "PLAY_REQUESTED pid=$($process.Id) project=$($descriptor.FullName)"
}

function Invoke-RelayObjectLookup {
    param($Engine, [string]$Project, [string]$Name, [string]$Map, [string]$ReportDir)
    if ([string]::IsNullOrWhiteSpace($Name)) { throw 'Pass -Name with a project alias, Outliner label, or instance path.' }
    $descriptor = Get-Item -LiteralPath $Project -ErrorAction Stop
    if (!$ReportDir) { $ReportDir = Join-Path $descriptor.DirectoryName 'Saved/PlayableRelay/ObjectLookup' }
    $reports = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReportDir)
    $run = [IO.Directory]::CreateDirectory((Join-Path $reports ([guid]::NewGuid().ToString('N')))).FullName
    $request = Join-Path $run 'query.json'
    $report = Join-Path $run 'result.json'
    $log = Join-Path $run 'editor.log'
    [IO.File]::WriteAllText($request,(@{name=$Name;map=$Map} | ConvertTo-Json))
    $scriptFile = Join-Path (Split-Path -Parent $PSScriptRoot) 'tools/ue_find_object.py'
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $Engine.CmdEditor
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.EnvironmentVariables['PLAYABLERELAY_OBJECT_QUERY'] = $request
    $start.Arguments = @('"' + $descriptor.FullName + '"'
        ('-ExecutePythonScript="' + $scriptFile.Replace('\','/') + '"')
        ('-abslog="' + $log + '"')
        '-EnablePlugins=PythonScriptPlugin -nowrite -unattended -nosplash -nullrhi -nosound -NoLiveCoding -NoAnalytics') -join ' '
    $process = [Diagnostics.Process]::Start($start)
    try {
        if (!$process.WaitForExit(300000)) { $process.Kill(); throw "Object lookup timed out. Inspect $log" }
        if ($process.ExitCode -ne 0 -or ![IO.File]::Exists($report)) { throw "Object lookup failed (exit $($process.ExitCode)). Inspect $log" }
    } finally { $process.Dispose() }
    $result = [IO.File]::ReadAllText($report) | ConvertFrom-Json
    Write-Output "OBJECT_LOOKUP status=$($result.status) map=$($result.map) count=$($result.matches.Count) report=$report"
    foreach ($match in $result.matches) {
        Write-Output "OBJECT label=$($match.label) level=$($match.level) instance=$($match.instance) type=$($match.type) cm=$($match.positionCm -join ',')"
    }
}

function Invoke-RelayAutomation {
    param($Engine, [string] $Project, [string] $ReportDir, [string] $TestName)
    $named = $PSBoundParameters.ContainsKey('TestName')
    if ($named -and ($TestName.Length -gt 200 -or $TestName -cnotmatch '\A[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\z')) {
        throw 'TestName must be one fully qualified dotted automation identifier.'
    }
    $descriptor = Get-Item -LiteralPath $Project -ErrorAction Stop
    if (!$ReportDir) { $ReportDir = Join-Path $descriptor.DirectoryName 'Saved/PlayableRelay/Reports' }
    $destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ReportDir)
    $run = [IO.Directory]::CreateDirectory((Join-Path $destination ([guid]::NewGuid().ToString('N')))).FullName
    $screenshot = Join-Path $run 'PIE.png'
    $log = Join-Path $run 'automation.log'
    if (!$named) { $TestName = 'PlayableRelay.Seed.Play' }
    $registration = Join-Path $descriptor.DirectoryName '.playablerelay/project.json'
    if (!$named -and [IO.File]::Exists($registration)) {
        $projectConfig = Get-Content -LiteralPath $registration -Raw -Encoding UTF8 | ConvertFrom-Json -ErrorAction Stop
        switch ($projectConfig.example) {
            'snake-3d' { $testName = 'PlayableRelay.Snake3D.Play' }
            'drawbridge' { $testName = 'PlayableRelay.Drawbridge.Play' }
        }
    }
    $selector = if ($named) { '^' + $TestName + '$' } else { $TestName }
    $arguments = @('"' + $descriptor.FullName + '"')
    $arguments += @('-RenderOffscreen', '-nowrite', '-unattended', '-nosplash', '-nosound', '-NoLiveCoding',
        ('-ExecCmds="Automation RunTests ' + $selector + '"'), '-TestExit="Automation Test Queue Empty"',
        ('-ReportExportPath="' + $run + '"'), ('-abslog="' + $log + '"'), ('-RelayScreenshot="' + $screenshot + '"'))
    Write-Output "TESTING $testName log=$log"
    $process = Start-Process -FilePath $Engine.CmdEditor -ArgumentList $arguments -WindowStyle Hidden -PassThru
    if (!$process.WaitForExit(900000)) {
        $process.Kill()
        throw "UE Automation timed out. Inspect $log"
    }
    $report = Join-Path $run 'index.json'
    if ($process.ExitCode -ne 0 -or !(Test-Path -LiteralPath $report)) {
        $tail = if ([IO.File]::Exists($log)) { @(Get-Content -LiteralPath $log -Encoding UTF8 -Tail 300) }
        $assertions = @($tail | Where-Object { $_ -match 'Assertion failed:|Fatal error:' } | Select-Object -First 5)
        $reason = if (($tail -match 'MassEntityManager') -and ($assertions -match 'IsProcessing\(\)\s*==\s*false')) {
            'mass_entity_processing_assertion'
        } elseif ($assertions.Count) { 'engine_fatal_error' } else { 'automation_report_incomplete' }
        $failure = Join-Path $run 'failure.json'
        $details = [ordered]@{status='failed';error=$reason;test=$TestName;exitCode=$process.ExitCode;log=$log;assertions=$assertions}
        [IO.File]::WriteAllText($failure,($details | ConvertTo-Json -Depth 3),[Text.UTF8Encoding]::new($false))
        throw "UE Automation exited $($process.ExitCode). Inspect $failure"
    }
    $summary = Get-Content -LiteralPath $report -Encoding UTF8 -Raw | ConvertFrom-Json
    $tests = @($summary.tests | Where-Object fullTestPath -eq $testName)
    if ($tests.Count -ne 1 -or ($named -and $summary.tests.Count -ne 1) -or $tests[0].state -ne 'Success' -or $summary.failed -ne 0) {
        throw "Expected exactly one successful $TestName. Inspect $report"
    }
    $hasImage = (Test-Path -LiteralPath $screenshot -PathType Leaf) -and (Get-Item -LiteralPath $screenshot).Length -ge 8
    if ($named) {
        [ordered]@{status='passed';test=$TestName;durationSeconds=$tests[0].duration;report=$report;
            screenshot=$(if ($hasImage) { $screenshot } else { $null })} | ConvertTo-Json -Compress
        return
    }
    if (!$hasImage) { throw "Expected a rendered screenshot. Inspect $report" }
    Write-Output "PLAY_VERIFIED report=$report screenshot=$screenshot"
}
