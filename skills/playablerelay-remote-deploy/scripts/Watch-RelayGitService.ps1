# Observe one registered Gitea listener across a client command boundary.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$RuntimeDirectory,
    [ValidateRange(1,1800)][int]$Seconds = 120
)
$ErrorActionPreference = 'Stop'
$result = [ordered]@{
    schema=1; action='observe-git-service'; status='not-observed'
    startedUtc=[datetime]::UtcNow.ToString('o'); port=$null; pid=$null
    observedUtc=$null; processStartedUtc=$null; parentPid=$null; parentName=$null
    exitedUtc=$null; exitCode=$null
}
$process = $null
try {
    . (Join-Path $RuntimeDirectory 'scripts/gitea.ps1')
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do {
        $state = Get-RelayGiteaState
        if (!$state.Exists) { throw 'The Windows account has no registered Gitea instance.' }
        $result.port = $state.Port
        if ($state.Occupied) { throw 'A different process owns the registered port.' }
        if ($state.Running) {
            $process = [Diagnostics.Process]::GetProcessById($state.Pid)
            # Acquire the native process handle before the client tool ends.
            $null = $process.Handle
            if ($process.MainModule.FileName -ine $state.Exe) { throw 'The listener PID changed during observation.' }
            $result.pid = $process.Id
            $result.observedUtc = [datetime]::UtcNow.ToString('o')
            $result.processStartedUtc = $process.StartTime.ToUniversalTime().ToString('o')
            try {
                $child = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $process.Id)
                if ($child) {
                    $result.parentPid = $child.ParentProcessId
                    $parent = Get-Process -Id $child.ParentProcessId -ErrorAction SilentlyContinue
                    if ($parent -and $parent.StartTime -le $process.StartTime) { $result.parentName = $parent.ProcessName }
                }
            } catch { $result.parentObservation = $_.Exception.Message }
            $remaining = [Math]::Max(0, $Seconds * 1000 - $clock.ElapsedMilliseconds)
            if ($process.WaitForExit([int]$remaining)) {
                $result.status = 'exited'
                $result.exitedUtc = $process.ExitTime.ToUniversalTime().ToString('o')
                $result.exitCode = $process.ExitCode
            } else { $result.status = 'still-running' }
            break
        }
        Start-Sleep -Milliseconds 250
    } while ($clock.Elapsed.TotalSeconds -lt $Seconds)
} catch {
    $result.status = 'observation-failed'
    $result.error = $_.Exception.Message
} finally {
    if ($process) { $process.Dispose() }
}
$result.finishedUtc = [datetime]::UtcNow.ToString('o')
[pscustomobject]$result | ConvertTo-Json -Depth 4
if ($result.status -eq 'observation-failed') { exit 1 }
