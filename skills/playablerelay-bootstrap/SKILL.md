---
name: playablerelay-bootstrap
description: Acquire the pinned PlayableRelay initialization Skill on Windows for a client starting without development tools.
---

Use this Skill to acquire the pinned initialization package with Windows PowerShell 5.1. The public release accepts anonymous downloads. Git, Python and uv are not prerequisites. The packaged release.json pins the init ZIP version and SHA-256. If the download is unavailable, use the same archive from a local path or an authorized HTTPS mirror. For a full deployment from a new conversation, follow the [public installation guide](https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md). Put the archive beside release.json for offline acquisition, or set PLAYABLERELAY_INIT_URI to an authorized HTTPS mirror. Interrupted downloads resume from the pinned cache on retry.

An executor with an authorized repository connection can supply the ZIP locally. For a private distribution using the official repository URL, acquisition can use a preconfigured GitHub token from the process environment. Credentials go only to the pinned repository's GitHub API calls. An explicit mirror URI receives an anonymous request.

After extracting the bootstrap ZIP, run the following with paths chosen for the local machine. The destination must be a dedicated new directory. A matching installation can be reused. The result is JSON and a nonzero exit code indicates failure.

```powershell
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$entry = Join-Path $bootstrapDirectory 'scripts\acquire.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Destination $initDirectory
# Or add -Archive 'C:\path\playablerelay-init.zip' or -Uri 'https://mirror.example/init.zip'
```

Read the returned `skillPath` and follow its SKILL.md for project setup. Acquisition verifies the pinned digest before extraction. It does not install tools or create a project. For a source checkout, first build the bootstrap package with `uv run --locked python tools/package_bootstrap_skill.py --init-archive <existing-init-zip>`, extract it, and use the installed instructions above. For source-script development, supply `-Manifest <extracted-bootstrap\release.json>` explicitly.
