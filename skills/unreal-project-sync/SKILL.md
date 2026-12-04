---
name: unreal-project-sync
description: Save scoped changes, synchronize the current Unreal project with its registered private Git/LFS repository, pull updates or create a second checkout.
---

# Save and sync the open project

Run the following entry from the directory containing the `.uproject` using Windows PowerShell 5.1. It locates the checkout from its own installed path. It handles repository credentials, the commit identity, Gitea startup and remote readback within the operation.

For a save-and-sync request, inspect `git -c core.quotepath=false status --short --untracked-files=all`. When there is one pending project edit, save that path. For several edits use the request and diff to select the intended files. Preserve unrelated staged and unstaged work. If there are no pending edits, use `push-project` to sync the current commit. If the editor has unsaved work, save the relevant packages through the project UEEditor MCP first. Only pass `-EditorSaved` after confirming the save.

```powershell
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\.agents\skills\unreal-project-sync\scripts\sync-project.ps1 -Action save-and-push -FilePath "Design/Gameplay.md" -Message "Save the revised gameplay rules"
```

Replace the example path and message with the actual change. For multiple paths, pass `-PathsFile` pointing to a temporary UTF-8 JSON array of literal project-relative paths outside the checkout. Other actions are `save-project-changes` (local commit), `push-project`, `pull-project` (fast-forward), and `clone-project -Destination <new directory>`.

Read the JSON response. For a push, verify `status` is `pushed` and `localAfter` equals `remoteRevision`. Report the branch and short revision. If a push fails after committing, retain `savedRevision`, follow `problem.recovery` and retry with `push-project`. Report any unresolved conflict with its receipt path.
