# Portable upstream XZ Utils for Windows x64. No system tar or PATH changes.
[CmdletBinding()]
param([switch]$PlanOnly, [switch]$Offline, [switch]$ReuseOnly, [string]$InstallerDirectory)
$ErrorActionPreference = 'Stop'
$name = 'xz-5.8.5-windows.zip'
$zipHash = 'af1b1e7a2fab7bece9ea8d3d65e8d944de572db079253ed0ce356fa95b2e4264'
$exeHash = 'a12a6d835f7a6badc2d67969592fb195b4fca123d727eba596ce89c3a09e1e2f'
$homeDir = Join-Path $env:LOCALAPPDATA 'PlayableRelay'
$root = Join-Path $homeDir 'runtimes/xz-5.8.5'
$exe = Join-Path $root 'xz.exe'
function Test-XzDigest($path, $expected) {
    [IO.File]::Exists($path) -and (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ieq $expected
}
if (Test-XzDigest $exe $exeHash) { return $exe }
if ($ReuseOnly) { return }
if (!$InstallerDirectory) { $InstallerDirectory = Join-Path $homeDir 'downloads' }
$archive = Join-Path $InstallerDirectory $name
if ($PlanOnly) { return "XZ_PLAN version=5.8.5 source=$name target=$exe" }
if ([IO.File]::Exists($exe)) { throw "Unverified xz.exe at $exe. Preserved existing file." }
$download = ![IO.File]::Exists($archive)
if ($download -and ($Offline -or $env:PLAYABLERELAY_OFFLINE -eq '1')) { throw "Supply $archive for offline installation." }
[void][IO.Directory]::CreateDirectory($root)
$tmp = Join-Path $root ([guid]::NewGuid().ToString('N'))
try {
    if ($download) {
        $archive = $tmp + '.zip'
        $ProgressPreference = 'SilentlyContinue'
        $api = 'https://api.github.com/repos/tukaani-project/xz/releases/assets/828205542'
        try {
            Invoke-WebRequest -UseBasicParsing -Headers @{Accept='application/octet-stream'} -Uri $api -TimeoutSec 45 -OutFile $archive
        } catch {
            Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/tukaani-project/xz/releases/download/v5.8.5/$name" -TimeoutSec 45 -OutFile $archive
        }
    }
    if (!(Test-XzDigest $archive $zipHash)) { throw 'XZ Utils ZIP SHA-256 mismatch.' }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $package = [IO.Compression.ZipFile]::OpenRead((Get-Item -LiteralPath $archive).FullName)
    try {
        [IO.Compression.ZipFileExtensions]::ExtractToFile($package.GetEntry('bin_x86-64/xz.exe'), $tmp)
    } finally { $package.Dispose() }
    if (!(Test-XzDigest $tmp $exeHash)) { throw 'XZ executable SHA-256 mismatch.' }
    try { [IO.File]::Move($tmp, $exe) }
    catch { if (!(Test-XzDigest $exe $exeHash)) { throw } }
    return $exe
} finally {
    if ($download) { [IO.File]::Delete($tmp + '.zip') }
    [IO.File]::Delete($tmp)
}
