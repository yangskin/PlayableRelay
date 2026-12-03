[CmdletBinding()]
param([string] $InstallerDirectory, [switch] $Offline)
$ErrorActionPreference = 'Stop'
$lock = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'media-tools.lock.json') | ConvertFrom-Json
$base = Join-Path $env:LOCALAPPDATA 'PlayableRelay/media'
$installation = Join-Path $base $lock.sha256
$stage = $null
$guard = $null
function Test-MediaTools([string] $Directory) {
    foreach ($exe in 'ffmpeg.exe','ffprobe.exe') {
        $path = Join-Path $Directory $exe
        if (![IO.File]::Exists($path) -or (Get-FileHash -LiteralPath $path).Hash -ine $lock.executables.$exe) { return $false }
    }
    return $true
}
try {
    [void][IO.Directory]::CreateDirectory($base)
    $guard = [IO.File]::Open((Join-Path $base ($lock.sha256 + '.lock')), [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::Write, [IO.FileShare]::None)
    if (!(Test-MediaTools $installation)) {
        if (!$InstallerDirectory) { $InstallerDirectory = Join-Path $base 'downloads' }
        $archive = Join-Path $InstallerDirectory $lock.file
        if ($Offline -and ![IO.File]::Exists($archive)) { throw "Offline archive missing. Supply -InstallerDirectory containing $($lock.file)." }
        $null = & (Join-Path $PSScriptRoot 'fetch-release.ps1') -Uri $lock.url -Sha256 $lock.sha256 -Destination $archive
        $stage = [IO.Directory]::CreateDirectory((Join-Path $base ([guid]::NewGuid().ToString('N')))).FullName
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [IO.Compression.ZipFile]::OpenRead((Get-Item -LiteralPath $archive).FullName)
        try {
            foreach ($exe in 'ffmpeg.exe','ffprobe.exe') {
                $entry = $zip.GetEntry("$($lock.zipRoot)/bin/$exe")
                if (!$entry) { throw "Missing $exe in the verified archive." }
                $target = Join-Path $stage $exe
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target)
                if ((Get-FileHash -LiteralPath $target).Hash -ine $lock.executables.$exe) { throw "Unexpected SHA-256 for $exe in the media archive." }
            }
        } finally { $zip.Dispose() }
        if ([IO.Directory]::Exists($installation)) {
            $damaged = Join-Path $base ($lock.sha256 + '.damaged-' + [guid]::NewGuid().ToString('N'))
            [IO.Directory]::Move($installation, $damaged)
        }
        [IO.Directory]::Move($stage, $installation)
        $stage = $null
    }
    [ordered]@{status='ready';version=$lock.version;archiveSha256=$lock.sha256;ffmpeg=(Join-Path $installation 'ffmpeg.exe');ffprobe=(Join-Path $installation 'ffprobe.exe')} | ConvertTo-Json -Compress
} catch {
    [ordered]@{status='failed';error='media_tools_unavailable';message=$_.Exception.Message;recovery='Verify the pinned archive in the installer directory or retry prepare-media-tools online.'} | ConvertTo-Json -Compress
    exit 1
} finally {
    if ($guard) { $guard.Dispose() }
    if ($stage -and [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($stage)) -eq [IO.Path]::GetFullPath($base) -and [IO.Path]::GetFileName($stage) -match '^[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $stage -Recurse -Force
    }
}
exit 0
