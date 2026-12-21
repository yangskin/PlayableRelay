# Windows PowerShell 5.1. Paths are selected by the Windows executor.
[CmdletBinding()]
param(
    [string]$Action,
    [string]$RequestFile,
    [string]$ProjectDirectory,
    [string]$SddSpace,
    [string]$EngineRoot,
    [string]$ReportPath,
    [string]$SddReceipt,
    [ValidateSet('force','serial')][string]$BuildMode,
    [string]$FilePath,
    [string]$PathsFile,
    [string]$Message,
    [string]$Destination,
    [switch]$EditorSaved
)
$ErrorActionPreference = 'Stop'
# Agent hosts may inherit PowerShell 7 modules. Use the 5.1 built-ins for the
# pinned runtime's digest, networking and Windows DPAPI commands.
$env:PSModulePath = (Join-Path $PSHOME 'Modules') + ';' + $env:PSModulePath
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
    $history = $Action -cin 'save-project-changes','save-and-push','push-project','pull-project','clone-project'
    if (!$history -and $Action -cnotin 'plan-project','provision-project','verify-project','ensure-git-service') { throw 'Choose a supported project action.' }
    if ([string]::IsNullOrWhiteSpace($ProjectDirectory)) { throw 'Supply ProjectDirectory on the Windows host.' }
    if (!$history -and $Action -ne 'ensure-git-service' -and [string]::IsNullOrWhiteSpace($SddSpace)) { throw 'Supply SddSpace on the Windows host.' }
    $saving=$Action -cin 'save-project-changes','save-and-push'
    if (($Action -eq 'clone-project') -ne [bool]$Destination) { throw 'Supply Destination only for clone-project.' }
    if ($saving) {
        if ([bool]$FilePath -eq [bool]$PathsFile -or [string]::IsNullOrWhiteSpace($Message)) { throw 'Supply FilePath or PathsFile and a descriptive Message.' }
        $files=@($FilePath)
        if ($PathsFile) {
            $list=Get-Content -LiteralPath $PathsFile -Raw -Encoding UTF8
            if ($list -notmatch '^\s*\[') { throw 'PathsFile must contain a JSON array of project-relative paths.' }
            $files=$list | ConvertFrom-Json
            if (!$files.Count -or @($files | Where-Object { $_ -isnot [string] -or !$_ }).Count) { throw 'Expected one or more literal project-relative paths.' }
        }
    } elseif ($FilePath -or $PathsFile -or $Message -or $EditorSaved) { throw 'Save arguments require a save action.' }

    $code = 'INCOMPLETE_SKILL'
    $skill = Split-Path $PSScriptRoot -Parent
    $pin = Get-Content -LiteralPath (Join-Path $skill 'release.json') -Raw | ConvertFrom-Json
    $payload = Join-Path $skill ('assets/' + $pin.archive)
    if (!(Test-Path -LiteralPath $payload -PathType Leaf)) { throw 'Reinstall the complete client skill ZIP with its bundled archive.' }
    # The runtime can write Python bytecode. Start each action from freshly
    # verified files so one action cannot change which code the next one loads.
    $temp = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
    $scratch = Join-Path $temp ('pr-' + [guid]::NewGuid().ToString('N'))
    $initDirectory = Join-Path $scratch 'i'
    $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $receipt = & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'acquire.ps1') -Archive $payload -Destination $initDirectory
    if ($LASTEXITCODE -ne 0) { $receipt; exit $LASTEXITCODE }

    $code = 'INIT_FAILED'
    $runtime = Join-Path $initDirectory 'assets/runtime'
    $entry = Join-Path $initDirectory 'scripts/initialize.ps1'
    $service = $null
    $registered = [IO.File]::Exists((Join-Path $ProjectDirectory '.playablerelay/project.json'))
    . (Join-Path $PSScriptRoot 'git-service.ps1')
    if ($history) {
        . (Join-Path $PSScriptRoot 'git-transfer.ps1')
        $result = Invoke-ClientProjectTransfer $ProjectDirectory $runtime $Action -Files $files -Message $Message -EditorSaved:$EditorSaved -Destination $Destination
        Write-ClientReceipt $result $ReportPath $runtime
        if ($result.status -eq 'failed') { exit 1 }
        exit 0
    }
    $resuming = $Action -eq 'provision-project' -and $registered -and (Test-ClientBoundRemote $ProjectDirectory $runtime)
    if ($Action -eq 'ensure-git-service' -or $resuming -or ($Action -eq 'verify-project' -and $registered)) {
        $service = Confirm-ClientGitService $ProjectDirectory $runtime
        if ($service.status -ne 'available' -or $Action -eq 'ensure-git-service') {
            $result = [ordered]@{schema=1; action=$Action; stage='git-service'; status=$service.status
                projectDirectory=$ProjectDirectory; gitServiceRecovery=$service; log=$service.log; nextAction=$null}
            if ($service.status -ne 'available') {
                if ($Action -ne 'ensure-git-service') { Clear-ClientReadyReceipt $ProjectDirectory $runtime }
                $result.problem = [ordered]@{code=$service.code; stage='git-service'; recovery=$service.recovery; log=$service.log}
                $result.error=$service.message
                $result.nextAction=$Action
            }
            Write-ClientReceipt $result $ReportPath $runtime
            if ($service.status -ne 'available') { exit 1 }
            exit 0
        }
    }
    $arguments = @('-Action',$Action,'-ProjectDirectory',$ProjectDirectory,'-SddSpace',$SddSpace)
    foreach ($key in 'EngineRoot','ReportPath','SddReceipt','BuildMode') {
        if ($PSBoundParameters[$key]) { $arguments += @("-$key",$PSBoundParameters[$key]) }
    }
    if (!$service) {
        & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $entry @arguments
        exit $LASTEXITCODE
    }
    $output = & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $entry @arguments
    $exitCode = $LASTEXITCODE
    $result = ($output -join [Environment]::NewLine) | ConvertFrom-Json
    # A checkout can lose its listener between the preflight and ls-remote.
    if ($Action -eq 'verify-project' -and $exitCode -eq 1 -and $result.stage -eq 'git-service' -and $service.attempts -eq 0 -and
        $result.error -match 'Failed to connect|Could not connect|Connection (was )?reset|Empty reply from server') {
        $firstLog = $result.log
        $service = Confirm-ClientGitService $ProjectDirectory $runtime
        $service | Add-Member -NotePropertyName firstFailureLog -NotePropertyValue $firstLog
        $service | Add-Member -NotePropertyName firstFailureError -NotePropertyValue $result.error
        if ($service.status -eq 'available') {
            $output = & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $entry @arguments
            $exitCode = $LASTEXITCODE
            $result = ($output -join [Environment]::NewLine) | ConvertFrom-Json
        } else {
            $result.problem.code=$service.code
            $result.problem.recovery=$service.recovery
        }
    }
    $result | Add-Member -NotePropertyName gitServiceRecovery -NotePropertyValue $service
    Write-ClientReceipt $result $ReportPath $runtime
    exit $exitCode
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
