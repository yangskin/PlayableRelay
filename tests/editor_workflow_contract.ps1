$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$directory = Join-Path ([IO.Path]::GetTempPath()) ('relay-workflow-contract-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($directory)
try {
    $project = Join-Path $directory 'Test.uproject'
    $request = Join-Path $directory 'request.json'
    [IO.File]::WriteAllText($project, '{}')
    [IO.File]::WriteAllText($request, '{"Unexpected":"x"}')
    $exe = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    $ErrorActionPreference = 'Continue'
    $output = & $exe -NoProfile -File (Join-Path $root 'scripts/editor-workflow.ps1') -Action build -Project $project -RequestPath $request 2>&1
    $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE -ne 1 -or ($output -join ' ') -notmatch 'Unexpected or invalid argument') { throw 'Unknown field was not rejected before engine resolution.' }
    [IO.File]::WriteAllText($request, '{"Mode":"other"}')
    $ErrorActionPreference = 'Continue'
    $output = & $exe -NoProfile -File (Join-Path $root 'scripts/editor-workflow.ps1') -Action build -Project $project -RequestPath $request 2>&1
    $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE -ne 1 -or ($output -join ' ') -notmatch 'Unexpected or invalid argument') { throw 'Arguments leaked between workflow schemas.' }
    Write-Output 'EDITOR_WORKFLOW_CONTRACT_OK'
} finally {
    Remove-Item -LiteralPath $directory -Recurse -Force
}
exit 0
