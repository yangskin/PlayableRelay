---
name: unreal-project-sync
description: Save selected files, sync private Git/LFS, clone or restore an Unreal project.
---

# Save and sync the open project

In Windows PowerShell 5.1 run the installed script from the project folder. Use `-Action preview` to check local changes and cached tracking state. Review diffs and outgoing commits. Preserve unrelated staged and unstaged edits. Save relevant open UE packages through project MCP first. Only then pass `-EditorSaved`.

```powershell
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\.agents\skills\unreal-project-sync\scripts\sync-project.ps1 -Action save-and-push -FilePath "Design/Gameplay.md" -Message "Save the revised gameplay rules"
```

Select literal relative paths. For multiple files replace `-FilePath` with `-PathsFile` pointing to a temporary UTF-8 JSON array outside the checkout. Use `save-project-changes` for local saves, `push-project` for committed work, `pull-project` for fast-forward or `clone-project -Destination <new directory>`. For recovery read [restore](references/restore.md).

Require pushed status and localAfter equal to remoteRevision for pushes. Report branch and revision. On failure preserve savedRevision, follow problem.recovery and retry only the transfer.
