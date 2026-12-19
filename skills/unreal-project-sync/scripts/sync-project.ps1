# Project-relative entry for a provisioned Windows workspace.
[CmdletBinding()]
param([string]$Action, [string]$FilePath, [string]$PathsFile, [string]$Message,
    [switch]$EditorSaved, [string]$Destination, [string]$ReportPath)
$ErrorActionPreference = 'Stop'
$env:PSModulePath = (Join-Path $PSHOME 'Modules') + ';' + $env:PSModulePath
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$code = 'invalid_request'
try {
    $saving = $Action -cin 'save-project-changes','save-and-push'
    if (!$saving -and $Action -cnotin 'preview','push-project','pull-project','clone-project') { throw 'Choose a supported project history action.' }
    if (($Action -eq 'clone-project') -ne [bool]$Destination) { throw 'Supply Destination only for clone-project.' }
    $files = @()
    if ($saving) {
        if ([bool]$FilePath -eq [bool]$PathsFile -or [string]::IsNullOrWhiteSpace($Message)) { throw 'Supply FilePath or PathsFile and a descriptive Message.' }
        $files = @($FilePath)
        if ($PathsFile) {
            $json = Get-Content -LiteralPath $PathsFile -Raw -Encoding UTF8
            if ($json -notmatch '^\s*\[') { throw 'PathsFile must contain a JSON array.' }
            $files = $json | ConvertFrom-Json
            if (!$files.Count -or @($files | Where-Object { $_ -isnot [string] -or !$_.Trim() }).Count) { throw 'Expected literal project-relative paths.' }
        }
    } elseif ($FilePath -or $PathsFile -or $Message -or $EditorSaved) { throw 'Save arguments require a save action.' }
    $code = 'project_tools_missing'
    $project = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../..'))
    $runtime = Join-Path $project '.playablerelay/runtime'
    if ($Action -ceq 'preview') {
        # No fetch, credential lookup, staging, editor save or service startup.
        $changes = @(& git --no-optional-locks -C $project -c core.quotepath=false status --porcelain=v2 --branch --untracked-files=all)
        if ($LASTEXITCODE) { throw 'Cannot inspect this Git checkout.' }
        $files = @($changes | Where-Object { !$_.StartsWith('# ') })
        $tracking = @($changes | Where-Object { $_.StartsWith('# branch.') })
        $outgoing = @()
        if ($tracking -match '^# branch\.ab ') {
            $outgoing = @(& git -C $project log -5 --format='%h %s' '@{upstream}..HEAD')
            if ($LASTEXITCODE) { throw 'Cannot read cached upstream history.' }
        }
        $lfs = & git -C $project lfs version 2>$null
        $lfsAvailable = $LASTEXITCODE -eq 0
        [ordered]@{schema=1;action=$Action;status='preview';scope='local_and_cached_tracking_only'
            tracking=$tracking;gitLfsAvailable=$lfsAvailable;changeCount=$files.Count
            changes=@($files | Select-Object -First 12);truncated=($files.Count -gt 12)
            recentOutgoing=$outgoing} | ConvertTo-Json -Depth 4
        exit 0
    }
    . (Join-Path $PSScriptRoot 'git-service.ps1')
    . (Join-Path $PSScriptRoot 'git-transfer.ps1')
    $result = Invoke-ClientProjectTransfer $project $runtime $Action -Files $files -Message $Message -EditorSaved:$EditorSaved -Destination $Destination
    Write-ClientReceipt $result $ReportPath $runtime
    if ($result.status -eq 'failed') { exit 1 }
} catch {
    $recovery = if ($code -eq 'invalid_request') { 'Check the action and path arguments in the project sync skill.' } else { 'Check the installed project skill, runtime and receipt directory.' }
    [Console]::WriteLine((@{schema=1;action=$Action;status='failed';problem=@{code=$code;message=$_.Exception.Message;recovery=$recovery}} | ConvertTo-Json -Depth 4))
    exit 1
}
