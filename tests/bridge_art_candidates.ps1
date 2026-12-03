[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$BlenderExe,[string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
if (!$OutputDirectory) { $OutputDirectory = Join-Path ([IO.Path]::GetTempPath()) ('RelayBridgeCandidates-' + [guid]::NewGuid().ToString('N')) }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Choose a new test directory.' }
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$script = Join-Path $repo 'examples/drawbridge/Tools/Art/New-BridgeCandidate.ps1'
$source = Join-Path $repo 'examples/drawbridge/Art'
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$result = [ordered]@{status='running';cases=@()}
function Run-Case($name,[string[]]$arguments) {
    $dir = Join-Path $OutputDirectory $name
    $log = Join-Path $OutputDirectory ($name + '.log')
    $previous = $ErrorActionPreference
    try { $ErrorActionPreference = 'Continue'; & $ps -NoProfile -ExecutionPolicy Bypass -File $script @arguments -OutputDirectory $dir *> $log; $code = $LASTEXITCODE }
    finally { $ErrorActionPreference = $previous }
    if ($code) { throw "Candidate $name failed; log=$log" }
    $candidate = Get-Content -Raw -Encoding UTF8 (Join-Path $dir 'candidate-result.json') | ConvertFrom-Json
    $manifest = Get-Content -Raw -Encoding UTF8 (Join-Path $dir 'source-manifest.json') | ConvertFrom-Json
    if ($candidate.status -ne 'created' -or $candidate.network -ne 'none' -or !(Test-Path -LiteralPath (Join-Path $dir 'Exports/deck-v1.glb'))) { throw "Candidate $name incomplete." }
    return [pscustomobject]@{name=$name;action=$candidate.action;sha256=$candidate.sourceSha256;color=$manifest.generated_base_color;referenceSha256=$candidate.referenceSha256}
}
$result.cases += Run-Case 'placeholder' @('-Action','placeholder','-BlenderExe',$BlenderExe)
$result.cases += Run-Case 'existing' @('-Action','existing','-ExistingDirectory',$source)
$result.cases += Run-Case 'text' @('-Action','generated','-BlenderExe',$BlenderExe,'-Brief',([string][char]0x6df1 + [char]0x8272 + [char]0x6728 + [char]0x6865))
$result.cases += Run-Case 'reference' @('-Action','generated','-BlenderExe',$BlenderExe,'-ReferenceImage',(Join-Path $source 'blender-preview-v1.png'))
$text = @($result.cases | Where-Object name -eq 'text')[0]
if ([math]::Abs([double]$text.color[0]-0.12) -gt 0.001) { throw 'Chinese description did not select the dark palette.' }
$ref = @($result.cases | Where-Object name -eq 'reference')[0]
if (!$ref.referenceSha256 -or $ref.color.Count -ne 3) { throw 'Reference image was not sampled.' }
$before = (Get-FileHash -LiteralPath (Join-Path $OutputDirectory 'text/Drawbridge_Source.blend')).Hash
$previous = $ErrorActionPreference
try {
    $ErrorActionPreference = 'Continue'
    & $ps -NoProfile -ExecutionPolicy Bypass -File $script -Action generated -BlenderExe $BlenderExe -Brief 'gold' -OutputDirectory (Join-Path $OutputDirectory 'text') *> (Join-Path $OutputDirectory 'refuse.log'); $refuseCode=$LASTEXITCODE
    & $ps -NoProfile -ExecutionPolicy Bypass -File $script -Action generated -BlenderExe $BlenderExe -OutputDirectory (Join-Path $OutputDirectory 'missing') *> (Join-Path $OutputDirectory 'missing.log'); $missingCode=$LASTEXITCODE
    & $ps -NoProfile -ExecutionPolicy Bypass -File $script -Action generated -BlenderExe $BlenderExe -Brief 'unsupported-appearance' -OutputDirectory (Join-Path $OutputDirectory 'unsupported') *> (Join-Path $OutputDirectory 'unsupported.log'); $unsupportedCode=$LASTEXITCODE
} finally { $ErrorActionPreference = $previous }
if (!$refuseCode -or (Get-FileHash -LiteralPath (Join-Path $OutputDirectory 'text/Drawbridge_Source.blend')).Hash -ne $before) { throw 'Existing candidate was not protected.' }
if (!$missingCode) { throw 'Missing generated input was accepted.' }
if (!$unsupportedCode -or (Test-Path -LiteralPath (Join-Path $OutputDirectory 'unsupported/Drawbridge_Source.blend'))) { throw 'Unsupported brief was accepted.' }
$result.status = 'passed'
$report = Join-Path $OutputDirectory 'candidates.json'
[IO.File]::WriteAllText($report,($result | ConvertTo-Json -Depth 8),(New-Object Text.UTF8Encoding($false)))
Write-Output "BRIDGE_CANDIDATE_TEST_OK report=$report"
