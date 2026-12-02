# All editor work is dispatched to the bound project's UEEditorMCP server.
function Invoke-RelayVisualAction {
    $options = @{Offline=$Offline}
    if ($InstallerDirectory) { $options.InstallerDirectory=$InstallerDirectory }
    $prepare = Join-Path $packageRoot 'offline/prepare-media-tools.ps1'
    if ($Action -eq 'prepare-media-tools') { & $prepare @options; return }
    try {
        $descriptor = Resolve-RelayProject $Project
        $version = (Get-Content -Raw -LiteralPath (Join-Path $packageRoot 'offline/tool-python.lock.json') | ConvertFrom-Json).standalone_archive.version
        $python = Join-Path $env:LOCALAPPDATA "PlayableRelay/runtimes/python-$version/python.exe"
        if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Run project initialization to prepare tool Python and configure UEEditorMCP.' }
        $arguments = @('--project',$descriptor)
        if ($Action -eq 'editor-mcp') {
            if (!$Name) { $Name='list_tools' }
            $arguments += @('--tool',$Name)
            if ($ArgsFile) { $arguments += @('--args-file',$ArgsFile) }
            & $python -I (Join-Path $packageRoot 'tools/ue_mcp_client.py') @arguments
            return
        }
        if ($ReportDir) { $arguments += @('--report-dir',$ReportDir) }
        if ($Action -in 'capture-editor-viewport','capture-gameplay') {
            if ($Map) { $arguments += @('--map',$Map) }
            if ($ArgsFile) { $arguments += @('--args-file',$ArgsFile) }
            if ($null -ne $DurationSeconds) { $arguments += @('--duration',$DurationSeconds) }
            if ($null -ne $FrameRate) { $arguments += @('--fps',$FrameRate) }
            if ($Action -eq 'capture-gameplay') {
                $media = (& $prepare @options) | ConvertFrom-Json
                if ($media.status -ne 'ready') { $media | ConvertTo-Json -Compress; exit 1 }
                $arguments += @('--ffmpeg',$media.ffmpeg,'--ffprobe',$media.ffprobe)
            }
            & $python -I (Join-Path $packageRoot 'tools/ue_mcp_capture.py') $Action @arguments
            return
        }
        if (!$ArgsFile) { throw 'Supply -ArgsFile with a JSON request for this asset operation.' }
        & $python -I (Join-Path $packageRoot 'tools/ue_asset_request.py') $Action @arguments --args-file $ArgsFile
    } catch {
        [ordered]@{status='failed';action=$Action;error='visual_action_unavailable';message=$_.Exception.Message;
            recovery='Check the named inputs and the project MCP configuration, then retry.'} | ConvertTo-Json -Compress
        exit 1
    }
}
