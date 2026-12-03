# Windows PowerShell 5.1. Paths are selected by the Windows executor.
[CmdletBinding()]
param(
    [string]$Action,
    [string]$RequestFile,
    [string]$ProjectDirectory,
    [string]$SddSpace,
    [string]$EngineRoot,
    [string]$ReportPath,
    [string]$SddReceipt
)
$ErrorActionPreference = 'Stop'
$code = 'INVALID_REQUEST'
$scratch = $null
try {
    if ($RequestFile) {
        if ($Action) { throw 'Choose Action or RequestFile.' }
        $raw = Get-Content -LiteralPath $RequestFile -Raw -Encoding UTF8
        if ($raw -notmatch '^\s*\{') { throw 'Expected a JSON object.' }
        $request = $raw | ConvertFrom-Json
        if ($request -isnot [pscustomobject] -or
            @(Compare-Object @('action','schema') @($request.PSObject.Properties.Name) -CaseSensitive).Count -or
            $request.schema -isnot [int] -and $request.schema -isnot [long] -or
            $request.schema -ne 1 -or $request.action -isnot [string]) {
            throw 'Expected an object with integer schema 1 and a single action.'
        }
        $Action = $request.action
    }
    if ($Action -cnotin 'plan-project','provision-project','verify-project') { throw 'Choose plan-project, provision-project or verify-project.' }
    if ([string]::IsNullOrWhiteSpace($ProjectDirectory) -or [string]::IsNullOrWhiteSpace($SddSpace)) { throw 'Supply ProjectDirectory and SddSpace on the Windows host.' }

    $code = 'INCOMPLETE_SKILL'
    $skill = Split-Path $PSScriptRoot -Parent
    $pin = Get-Content -LiteralPath (Join-Path $skill 'release.json') -Raw | ConvertFrom-Json
    $payload = Join-Path $skill ('assets/' + $pin.archive)
    if (!(Test-Path -LiteralPath $payload -PathType Leaf)) { throw 'Reinstall the complete client skill ZIP with its bundled archive.' }
    # The runtime can write Python bytecode. Start each action from freshly
    # verified files so one action cannot change which code the next one loads.
    $temp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
    $scratch = Join-Path $temp ('pr-' + [guid]::NewGuid().ToString('N'))
    $destination = Join-Path $scratch 'i'
    $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $receipt = & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'acquire.ps1') -Archive $payload -Destination $destination
    if ($LASTEXITCODE -ne 0) { $receipt; exit $LASTEXITCODE }

    $code = 'INIT_FAILED'
    $arguments = @('-Action',$Action,'-ProjectDirectory',$ProjectDirectory,'-SddSpace',$SddSpace)
    foreach ($key in 'EngineRoot','ReportPath','SddReceipt') {
        if ($PSBoundParameters[$key]) { $arguments += @("-$key",$PSBoundParameters[$key]) }
    }
    & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $destination 'scripts/initialize.ps1') @arguments
    exit $LASTEXITCODE
} catch {
    [ordered]@{status='error'; code=$code; message=$_.Exception.Message} | ConvertTo-Json -Compress
    exit 1
} finally {
    if ($scratch -and [IO.Directory]::Exists($scratch)) {
        $path = [IO.Path]::GetFullPath($scratch)
        if ([IO.Path]::GetDirectoryName($path) -ieq $temp -and
            [IO.Path]::GetFileName($path) -match '^pr-[0-9a-f]{32}$' -and
            !([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)) {
            Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction Continue
        }
    }
}
