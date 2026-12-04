---
name: playablerelay-start
description: Set up or verify a creator's Windows Unreal Engine 5.9 workspace with PlayableRelay, local Git/LFS and project MCP tools. Use for requests to prepare an Unreal development environment.
---

# Prepare an Unreal workspace

Reply in the creator's language. Keep their current model. Reuse their chosen Windows project directory and SDD space. For a new workspace, suggest an empty project directory and `Design/SDD` inside it. If the creator asks only for a plan, stop after the plan receipt.

On an authorized Windows desktop, locate `scripts/start-project.ps1` relative to **this installed SKILL.md**. Run it with Windows PowerShell 5.1. The distribution includes the verified initialization archive. Windows can start with only the agent client and PowerShell.

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$entry = Join-Path $skillDirectory 'scripts/start-project.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project -ProjectDirectory $project -SddSpace $sdd
```

For setup, run `provision-project` and then `verify-project` with the same arguments. Relay handles missing Git, LFS, uv, Python, build tools and local private Git hosting. Read the JSON status, failed stage, log and next action. When UE is missing, guide the creator to install UE 5.9 using their Epic account, then resume with the same paths and optional `-EngineRoot`. Report readiness only after verification returns `ready`.

Independent verification automatically restores a stopped managed Git service and checks the original private branch and LFS objects. For later fetches, pulls or pushes, run this skill's `start-project.ps1 -Action ensure-git-service -ProjectDirectory <existing project>` in the same Windows tool call before the requested Git command. Continue on `status=available`. For failures, read `problem.code`, `recovery` and `log`. Preserve the registered port, existing database, repository and credentials. Leave branch reconciliation to a separate user-authorized operation.

In a chat without access to the creator's Windows machine, give an authorized Windows agent the following UTF-8 JSON request, the chosen paths and this same skill. Set `action` to the **single** requested stage. The recipient saves the JSON and passes `-RequestFile <file>` in place of `-Action`. Wait for the resulting Windows JSON before reporting its status. A cloud sandbox is a separate machine.

```json
{"schema":1,"action":"plan-project"}
```

When `verify-project` returns `ready` and `nextAction: null`, setup is complete. Respond in the creator's language with the returned `projectDirectory` and `projectFile` and the successful Git/LFS, Memory, editor, build and PIE checks. End the setup conversation here. An empty brief is valid for a ready workspace.

For a later, separately requested game implementation, help the creator write at least one page in `Design/GameBrief.md`. Use `review-brief`, record their approval of that exact revision with `confirm-brief`, then wait for a separate instruction to `start-implementation`. Follow the project AGENTS.md. Use the project's UEEditor MCP for editor actions. The agent runs automated checks. The player personally plays the delivered build.

After setup, use the project-local `.playablerelay/runtime/relay.cmd` and its `docs/project-api.md` for creator decisions and digest-bound removal. For environment-only setup before a project exists, use this skill's `scripts/acquire.ps1 -Archive <bundled assets ZIP> -Destination <new dedicated directory>`. Read the returned `skillPath` and run that skill's `scripts/initialize.ps1 -Action agent-setup`.
