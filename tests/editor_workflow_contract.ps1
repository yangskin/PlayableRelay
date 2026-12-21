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
    $engineDir = Join-Path $directory 'engine fixture'
    foreach ($folder in 'Engine/Build','Engine/Binaries/Win64') {
        [void][IO.Directory]::CreateDirectory((Join-Path $engineDir $folder))
    }
    [IO.File]::WriteAllText((Join-Path $engineDir 'Engine/Build/Build.version'),'{"MajorVersion":5,"MinorVersion":9,"PatchVersion":0}')
    [IO.File]::WriteAllText((Join-Path $engineDir 'Engine/Binaries/Win64/UnrealEditor.exe'),'fixture')
    [IO.File]::WriteAllText($request,(@{EngineRoot=$engineDir} | ConvertTo-Json))
    $wrapper = Join-Path $directory 'pending-process.ps1'
    [IO.File]::WriteAllText($wrapper,@'
param($Workflow,$ProjectFile,$RequestFile)
function Get-NetTCPConnection {}
function Get-CimInstance {
    [pscustomobject]@{Name='UnrealEditor.exe';CommandLine=('UnrealEditor.exe "'+$ProjectFile+'"');ProcessId=4242}
}
function New-Object { throw 'A second editor launch was attempted.' }
& $Workflow -Action open-editor -Project $ProjectFile -RequestPath $RequestFile
'@)
    $pending = & $exe -NoProfile -NonInteractive -File $wrapper (Join-Path $root 'scripts/editor-workflow.ps1') $project $request | ConvertFrom-Json
    if ($pending.error -ne 'editor_start_pending' -or $pending.pid -ne 4242) { throw 'The cold-start retry did not preserve its process.' }
    # Capture the actual native argument vector, without installing an engine.
    $bin = [IO.Directory]::CreateDirectory((Join-Path $engineDir 'Engine/Binaries/ThirdParty/DotNet/10.0/win-x64'))
    $fixture = Join-Path $directory 'fixture.ps1'
    [IO.File]::WriteAllText($fixture,@'
param($OutputFile)
$ErrorActionPreference='Stop'
Add-Type -OutputType ConsoleApplication -OutputAssembly $OutputFile -TypeDefinition 'public class Runner { public static void Main(string[] args) { System.Console.WriteLine("Result: ARGS " + string.Join("|", args)); } }'
'@)
    & $exe -NoProfile -NonInteractive -File $fixture (Join-Path $bin.FullName 'dotnet.exe')
    if ($LASTEXITCODE) { throw 'Failed to build the argument fixture.' }
    foreach ($serial in $false,$true) {
        $options = @{EngineRoot=$engineDir}
        if ($serial) { $options.BuildMode='serial' }
        [IO.File]::WriteAllText($request,($options | ConvertTo-Json))
        $output = & $exe -NoProfile -NonInteractive -File (Join-Path $root 'scripts/editor-workflow.ps1') -Action build -Project $project -RequestPath $request
        $line = ($output -match 'ARGS ') -join ''
        if ($LASTEXITCODE -or !$line.Contains('-WaitMutex|-NoHotReloadFromIDE|') -or !$line.Contains("-Project=$project|") -or
            $line.Contains('-NoUBA|') -ne $serial -or $line.Contains('-MaxParallelActions=1|') -ne $serial) {
            throw "Incorrect UBT arguments for serial=$serial. $line"
        }
    }
    [IO.File]::WriteAllText($request,(@{EngineRoot=$engineDir} | ConvertTo-Json))
    $hash = [Security.Cryptography.SHA256]::Create()
    try { $key = [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($project.ToUpperInvariant()))).Replace('-','') }
    finally { $hash.Dispose() }
    $guard = [Threading.Mutex]::new($true, ('Global\PlayableRelay-asset-' + $key))
    try {
        $workflow = Join-Path $root 'scripts/editor-workflow.ps1'
        $busy = & $exe -NoProfile -NonInteractive -File $workflow -Action asset-workflow -Project $project -RequestPath $request | ConvertFrom-Json
        if ($busy.error -ne 'asset_host_busy' -or !$busy.retryable) { throw 'Asset writes must wait on the bound project.' }
        $held = & $exe -NoProfile -NonInteractive -File $wrapper $workflow $project $request | ConvertFrom-Json
        if ($held.error -ne 'editor_open_in_progress') { throw 'Opening the same project must wait for the asset operation.' }
        $other = Join-Path $directory 'Other.uproject'
        [IO.File]::WriteAllText($other,'{}')
        $independent = & $exe -NoProfile -NonInteractive -File $wrapper $workflow $other $request | ConvertFrom-Json
        if ($independent.error -ne 'editor_start_pending' -or $independent.pid -ne 4242) { throw 'Asset work in one project blocked an unrelated project.' }
    } finally { $guard.ReleaseMutex(); $guard.Dispose() }
    Write-Output 'EDITOR_WORKFLOW_CONTRACT_OK'
} finally {
    Remove-Item -LiteralPath $directory -Recurse -Force
}
exit 0
