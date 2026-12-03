---
name: playablerelay-bootstrap
description: Acquire the pinned PlayableRelay initialization Skill on Windows for a client starting without development tools.
---

Use this Skill when a user wants to start a PlayableRelay project and only has this small bootstrap package. Run Windows PowerShell 5.1; Git, Python and uv are not prerequisites. The packaged release.json pins the init ZIP version and SHA-256. The default URL is a private GitHub release: access must be provided separately. Do not ask the user to paste credentials into chat or expose credentials in a command line. If access fails, ask for the ZIP via a secure local path or an authorized HTTPS mirror.

An executor with an authorized repository connection can supply the ZIP locally. If its credential manager already supplies `PLAYABLERELAY_GITHUB_TOKEN` in the process environment, the default acquisition uses GitHub's release asset API. Credentials go only to the pinned repository's GitHub API calls. An explicit mirror URI receives an anonymous request.

After extracting the bootstrap ZIP, run the following with paths chosen for the local machine. The destination must be a dedicated new directory. A matching installation can be reused. The result is JSON and a nonzero exit code indicates failure.

```powershell
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$entry = Join-Path $bootstrapDirectory 'scripts\acquire.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Destination $initDirectory
# Or add -Archive 'C:\path\playablerelay-init.zip' or -Uri 'https://mirror.example/init.zip'
```

Read the returned `skillPath` and follow its SKILL.md for project setup. Acquisition verifies the pinned digest before extraction. It does not install tools or create a project. For a source checkout, first build the bootstrap package with `uv run --locked python tools/package_bootstrap_skill.py --init-archive <existing-init-zip>`, extract it, and use the installed instructions above. For source-script development, supply `-Manifest <extracted-bootstrap\release.json>` explicitly.
