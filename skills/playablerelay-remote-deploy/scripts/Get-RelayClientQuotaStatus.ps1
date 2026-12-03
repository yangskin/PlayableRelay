# Capture an observed client interruption that occurred before a deployment report existed.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Client,[Parameter(Mandatory)][string]$Model,
    [Parameter(Mandatory)][string]$ResetAsDisplayed,[Parameter(Mandatory)][string]$EvidenceFile)
$ErrorActionPreference='Stop'
try {
    $file=Get-Item -LiteralPath $EvidenceFile
    if ($file.PSIsContainer -or !$file.Length -or $file.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Supply a nonempty regular screenshot or observation file.' }
    [ordered]@{schema=1;status='waiting-for-client';client=$Client;model=$Model;resetAsDisplayed=$ResetAsDisplayed
        evidenceSha256=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        nextAction='resume-client-conversation';problem=@{code='client_quota_limited';retryable=$false
            recovery='Resume the same conversation with the same model after the displayed reset. Keep separate receipts for independent Windows executor tests.'}
    }|ConvertTo-Json -Depth 4
    exit 2
} catch {
    [ordered]@{schema=1;status='failed';problem=@{code='client_evidence_unreadable';message=$_.Exception.Message;recovery='Supply the original UI observation or screenshot.'}}|ConvertTo-Json -Depth 4
    exit 1
}
