# Fetch the redistributable inputs into a directory that can be taken offline.
[CmdletBinding()]
param([Parameter(Mandatory)] [string] $InstallerDirectory, [switch] $WithMediaTools)
$ErrorActionPreference = 'Stop'
$git = Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'toolchain-git.lock.json') | ConvertFrom-Json
$tool = Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'tool-python.lock.json') | ConvertFrom-Json
$uv = Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'uv.lock.json') | ConvertFrom-Json
$gitea = Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'gitea.lock.json') | ConvertFrom-Json
$mcp = Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'dev-mcp.lock.json') | ConvertFrom-Json
$packages = @($git.git, $git.lfs, $tool.standalone_archive, $uv, $gitea, $mcp.memory, $mcp.editor)
if ($WithMediaTools) { $packages += (Get-Content -Encoding UTF8 -Raw -LiteralPath (Join-Path $PSScriptRoot 'media-tools.lock.json') | ConvertFrom-Json) }
foreach ($package in $packages) {
    $name = if ($package.file) { $package.file } else { $package.filename }
    & (Join-Path $PSScriptRoot 'fetch-release.ps1') -Uri $package.url -Sha256 $package.sha256 -Destination (Join-Path $InstallerDirectory $name)
}
Write-Output 'OFFLINE_FILES_READY Git, Git LFS, standalone tool Python, uv, Gitea and both MCP sources verified. For offline C++ installation place a Microsoft layout under vs-layout.'
