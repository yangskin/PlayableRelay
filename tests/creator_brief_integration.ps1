#Requires -Version 5.1
# Contract fixture: invoke only against an explicitly supplied, isolated, ready disposable project.
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$ProjectDirectory,[string]$InitEntry,[string]$EvidenceDirectory)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ProjectDirectory)).TrimEnd('\','/')
$repo=[IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot)).TrimEnd('\','/')
if ($root.Equals($repo,[StringComparison]::OrdinalIgnoreCase) -or $root.StartsWith($repo+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Use an independent disposable project outside the repository.' }
$brief=Join-Path $root 'Design/GameBrief.md'
$template=Join-Path $repo 'seed/Design/GameBrief.md'
$ready=Join-Path $root 'Saved/PlayableRelay/environment-ready.json'
$registration=Get-Content -LiteralPath (Join-Path $root '.playablerelay/project.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$descriptors=@(Get-ChildItem -LiteralPath $root -File -Filter '*.uproject')
if ($registration.projectFile) { $descriptors=@($descriptors | Where-Object Name -eq $registration.projectFile) }
if ($descriptors.Count -ne 1) { throw 'Expected one registered descriptor in the disposable project.' }
$descriptor=$descriptors[0].FullName
$relay=Join-Path $root '.playablerelay/runtime/relay.cmd'
$init=if ($InitEntry) { (Get-Item -LiteralPath $InitEntry).FullName } else { Join-Path $repo 'skills/playablerelay-init/scripts/initialize.ps1' }
foreach ($path in @($brief,$template,$ready,$descriptor,$relay,$init)) { if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing required fixture input: $path" } }
$utf8=[Text.UTF8Encoding]::new($false,$true)
function Normalize([string]$value) { return $value.TrimStart([char]0xFEFF).Replace("`r`n","`n") }
$original=[IO.File]::ReadAllBytes($brief)
if ((Normalize ($utf8.GetString($original))) -cne (Normalize ([IO.File]::ReadAllText($template,$utf8)))) { throw 'Refusing to overwrite a brief that is not the canonical untouched seed draft.' }
$receipt=Get-Content -LiteralPath $ready -Raw -Encoding UTF8 | ConvertFrom-Json
if ($receipt.status -ne 'ready') { throw 'The explicitly supplied disposable project must already be verified ready.' }
$temporary=if ($EvidenceDirectory) { [IO.Path]::GetFullPath($EvidenceDirectory) } else { Join-Path ([IO.Path]::GetTempPath()) ('relay-brief-client-'+[guid]::NewGuid().ToString('N')) }
if (Test-Path -LiteralPath $temporary) { throw 'Select a new evidence directory.' }
[void][IO.Directory]::CreateDirectory($temporary)
$ps=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
function Chinese([int[]]$codes) { return -join ($codes | ForEach-Object { [char]$_ }) }
$goal=Chinese @(0x73A9,0x5BB6,0x5BFB,0x627E,0x706F,0x5854)
$design="# Creator fixture`n`n## Player goal <!-- relay:goal -->`n$goal. " + ('Explore the island and find a working lantern. ' * 8) + "`n`n## Player actions, core loop and feedback <!-- relay:loop -->`n" + ('Walk, jump, follow clues, and receive visible feedback. ' * 8) + "`n`n## First iteration scope <!-- relay:scope -->`n" + ('One island, one lantern, and a small repeatable challenge. ' * 8) + "`n`n## Observable acceptance and player entry point <!-- relay:acceptance -->`n" + ('A player can launch, use the controls, finish and see the result. ' * 8) + "`n"
function Invoke-Brief([string]$client,[string]$action,[hashtable]$fields,[string]$expected,[bool]$success=$true) {
    $request=@{schema=1;action=$action}
    foreach($key in $fields.Keys) { $request[$key]=$fields[$key] }
    $requestFile=Join-Path $temporary ([guid]::NewGuid().ToString('N')+'.json')
    $report=Join-Path $temporary ([guid]::NewGuid().ToString('N')+'.report.json')
    [IO.File]::WriteAllText($requestFile,($request | ConvertTo-Json -Compress),$utf8)
    if ($client -eq 'init') { $output=@(& $ps -NoProfile -ExecutionPolicy Bypass -File $init -Action $action -ProjectDirectory $root -ArgsFile $requestFile -ReportPath $report 2>&1); $exit=$LASTEXITCODE }
    else { $output=@(& $relay $action -ProjectDirectory $root -ArgsFile $requestFile -ReportPath $report 2>&1); $exit=$LASTEXITCODE }
    if (!(Test-Path -LiteralPath $report)) { throw "Missing $client $action report: $output" }
    $result=Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
    if (($success -and $exit -ne 0) -or (!$success -and $exit -eq 0)) { throw "Unexpected $client $action exit $exit : $output" }
    if ($success -and $result.status -ne $expected) { throw "Expected $expected from $client $action; got $($result.status)" }
    if (!$success -and $result.problem.code -ne $expected) { throw "Expected $expected from $client $action; got $($result.problem.code)" }
    return $result
}
try {
    $draft=Invoke-Brief 'relay' 'review-brief' @{} 'draft'
    if (!$draft.reminder -or $draft.nextAction -ne 'continue-request') { throw 'Draft blocked the task.' }
    [IO.File]::WriteAllText($brief,$design,$utf8)
    $review=Invoke-Brief 'init' 'review-brief' @{} 'available'
    if (!$review.briefSha256 -or $review.content -cne $design -or $review.content -notlike "*$goal*") { throw 'Review did not preserve fixture content, non-English text or digest.' }
    $sha=$review.briefSha256
    [void](Invoke-Brief 'relay' 'start-implementation' @{} 'available')
    [IO.File]::AppendAllText($brief,"`nChanged fixture revision.`n",$utf8)
    $changed=Invoke-Brief 'init' 'review-brief' @{} 'available'
    if ($changed.briefSha256 -eq $sha -or $changed.nextAction -ne 'continue-request') { throw 'Revision blocked the task.' }
    foreach ($action in 'confirm-brief','start-implementation') {
        $alias=Invoke-Brief 'relay' $action @{briefSha256=$sha;creatorStatement='fixture-only'} 'available'
        if ($alias.aliasFor -ne 'review-brief' -or $alias.nextAction -ne 'continue-request' -or
            $alias.briefSha256 -ne $changed.briefSha256 -or $alias.memoryTask) { throw 'Legacy action requested a decision.' }
    }
    Write-Output 'CREATOR_BRIEF_INTEGRATION_OK draft, direct start, revised design, read-only aliases'
} finally {
    [IO.File]::WriteAllBytes($brief,$original)
    Write-Output "CREATOR_BRIEF_EVIDENCE=$temporary"
}
exit 0
