# Inspect or install the VC++ x64 runtime shipped with this Unreal distribution.
[CmdletBinding()]
param(
    [ValidateSet('inspect', 'ensure')][string] $Action = 'inspect',
    [string] $RootDirectory = $PSScriptRoot
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$result = [ordered]@{status='failed'; action=$Action}
$exitCode = 1
function Get-InstalledRuntime {
    $versions = foreach ($key in 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64',
                                  'SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64') {
        $entry = Get-ItemProperty -LiteralPath ("HKLM:\" + $key) -ErrorAction SilentlyContinue
        if ($entry.Installed -eq 1 -and $entry.Version -match '^v?(\d+\.\d+\.\d+(?:\.\d+)?)$') {
            [version]$Matches[1]
        }
    }
    return $versions | Sort-Object -Descending | Select-Object -First 1
}
try {
    $installer = Get-Item -LiteralPath (Join-Path $RootDirectory 'Engine/Extras/Redist/en-us/vc_redist.x64.exe')
    $version = $installer.VersionInfo
    $required = [version]::new($version.FileMajorPart, $version.FileMinorPart, $version.FileBuildPart, $version.FilePrivatePart)
    if ($required.Major -ne 14) { throw 'Unrecognized bundled VC++ x64 redistributable version.' }
    $installed = Get-InstalledRuntime
    $result.required = $required.ToString()
    $result.installed = if ($installed) { $installed.ToString() } else { $null }
    if ($installed -and $installed -ge $required) {
        $result.status = 'ready'
        $exitCode = 0
    } elseif ($Action -eq 'inspect') {
        $result.status = 'install-required'
        $result.code = 'vc_runtime_outdated'
        $result.recovery = 'Run this script with -Action ensure for the same extracted distribution.'
        $exitCode = 2
    } else {
        $signature = Get-AuthenticodeSignature -LiteralPath $installer.FullName
        if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch '(?:^|,\s*)O=Microsoft Corporation(?:,|$)') {
            throw 'The bundled redistributable requires a valid Microsoft Authenticode signature.'
        }
        $log = Join-Path ([IO.Path]::GetTempPath()) ('relay-vc-runtime-' + [guid]::NewGuid().ToString('N') + '.log')
        $result.log = $log
        $process = Start-Process -FilePath $installer.FullName -ArgumentList @('/install','/quiet','/norestart','/log',('"' + $log + '"')) -WindowStyle Hidden -Wait -PassThru
        $result.installerExitCode = $process.ExitCode
        if ($process.ExitCode -in 3010,1641) {
            $result.status = 'restart-required'
            $result.code = 'vc_runtime_restart_required'
            $result.recovery = 'After Windows restarts, rerun inspect before starting the game.'
            $exitCode = 2
        } else {
            $updated = Get-InstalledRuntime
            if (!$updated -or $updated -lt $required) { throw "VC++ runtime was not updated. Installer exit code $($process.ExitCode). See the installer log." }
            $result.installed = $updated.ToString()
            $result.status = 'ready'
            $exitCode = 0
        }
    }
} catch {
    $result.code = 'vc_runtime_check_failed'
    $result.detail = $_.Exception.Message
    $result.recovery = 'Check the extracted x64 redistributable and any installer log, then rerun inspect.'
}
[Console]::WriteLine((ConvertTo-Json $result -Compress))
exit $exitCode
