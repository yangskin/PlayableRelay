# Each task is a UTF-8 Markdown file that travels with the creator's project.
function Read-RelayHandoffNote([string]$Path) {
    $bytes = [IO.File]::ReadAllBytes($Path)
    $utf8 = [Text.UTF8Encoding]::new($false, $true)
    try { $body = $utf8.GetString($bytes).TrimStart([char]0xfeff) }
    catch [Text.DecoderFallbackException] { throw 'Expected a UTF-8 task note.' }
    if ([string]::IsNullOrWhiteSpace($body) -or $body.Contains([char]0)) {
        throw 'Expected a nonempty UTF-8 task note.'
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $revision = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
    return [pscustomobject]@{ Bytes = $bytes; Body = $body; Revision = $revision }
}

function Invoke-RelayHandoff([string]$ProjectRoot, [string]$Name, [string]$NoteFile, [string]$Revision) {
    $folder = Get-RelayChildPath $ProjectRoot '.playablerelay/memory'
    if ([IO.File]::Exists($folder)) { throw "Expected a task directory: $folder" }
    if (!$Name) {
        if ($NoteFile -or $Revision) { throw 'Choose a task with -Name before writing a handoff.' }
        $tasks = @(if ([IO.Directory]::Exists($folder)) {
            Get-ChildItem -LiteralPath $folder -File -Filter '*.md' | Sort-Object Name
        })
        Write-Output "HANDOFF tasks=$($tasks.Count)"
        foreach ($task in $tasks) { Write-Output $task.BaseName }
        return
    }
    if ($Name -notmatch '^[\p{L}\p{Nd}][\p{L}\p{M}\p{Nd} _-]{0,79}\z' -or $Name.EndsWith(' ') -or
        $Name -match '^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])$') { throw 'Invalid task name. Use letters, digits, internal spaces, hyphens or underscores.' }
    $path = Get-RelayChildPath $ProjectRoot ".playablerelay/memory/$Name.md"
    if ([IO.Directory]::Exists($path)) { throw "Expected a task file: $path" }
    if (!$NoteFile) {
        if ($Revision) { throw '-Revision applies only when writing with -NoteFile.' }
        if (![IO.File]::Exists($path)) { Write-Output "HANDOFF task=$Name revision=none"; return }
        $note = Read-RelayHandoffNote $path
        Write-Output "HANDOFF task=$Name revision=$($note.Revision)"
        Write-Output $note.Body
        return
    }
    if ($Revision -notmatch '^(none|[0-9a-f]{64})\z') {
        throw 'Read the task first and pass the returned revision, including none for a new task.'
    }
    $incoming = Read-RelayHandoffNote (Get-Item -LiteralPath $NoteFile -ErrorAction Stop).FullName
    $lockPath = Get-RelayChildPath $ProjectRoot ".playablerelay/memory/$Name.lock"
    [IO.Directory]::CreateDirectory($folder) | Out-Null
    try { $lock = [IO.FileStream]::new($lockPath, [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite,
        [IO.FileShare]::None, 4096, [IO.FileOptions]::DeleteOnClose) }
    catch [IO.IOException] { throw "Cannot lock task $Name. Read it again and retry. $($_.Exception.Message)" }
    try {
        $current = Get-RelayFileDigest $path
        if (!$current) { $current = 'none' }
        if ($current -eq $incoming.Revision) { Write-Output "HANDOFF task=$Name revision=$current unchanged"; return }
        if ($current -ne $Revision) { throw "Handoff conflict for $Name. Current revision=$current. Read again and reconcile the notes." }
        Set-RelayAtomicFile $path { param($temp) [IO.File]::WriteAllBytes($temp, $incoming.Bytes) }
        Write-Output "HANDOFF task=$Name revision=$($incoming.Revision) saved"
    } finally { $lock.Dispose() }
}
