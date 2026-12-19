---
name: playablerelay-init
description: Prepare and independently verify a neutral Windows UE 5.9 workspace.
---

# Creator onboarding

Verify the pinned initialization ZIP against its trusted SHA-256 before extracting. Run the enclosed scripts and runtime together with Windows PowerShell 5.1. A chat-only client needs an authorized Windows executor and returned receipts. Reuse the selected project and SDD space. New projects start empty. Leave existing projects intact.

1. Call `scripts/initialize.ps1` with `plan-project`, then `provision-project` and `verify-project`, using the same `-ProjectDirectory` and `-SddSpace`. Start with the neutral project. Read returned `status`, `checks`, `stage`, `nextAction` and logs. A plan is not completion. Handle reported missing dependencies and resume with the same inputs after Windows authorization or restart.
2. UE 5.9 must be installed on the target Windows machine. If absent, guide the creator through installation using their authorized Epic Games installation, then verify `Engine/Build/Build.version` and that the editor and build tools belong to that installation. Resume with `-EngineRoot` when needed. Environment preparation can proceed while the engine is installing. For online SDD, actually write and read back specifications and acceptance criteria through the authorized connector and provide the document link.
3. Finish setup when independent verification returns `ready` with `nextAction: null`. In the creator's language, give the workspace and .uproject paths and summarize the verified local history, Memory, editor connection, build and PIE. Stop here for a setup-only request.

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$entry = Join-Path $skillDirectory 'scripts/initialize.ps1'
$inputs = @('-ProjectDirectory', $confirmedProject, '-SddSpace', $confirmedSdd)
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project @inputs
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action provision-project @inputs
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action verify-project @inputs
```

For environment-only setup use `-Action agent-setup -PlanOnly`, then remove `-PlanOnly` to install. Offline materials use `-Offline -InstallerDirectory "<directory>"`. [Project API](assets/runtime/docs/project-api.md)

For later development open the folder containing the .uproject and follow its AGENTS.md. Before implementation require a creator-authored or coauthored one-page brief, confirmation of its exact SHA-256 and separate instruction to begin. Fixture samples such as `-Example drawbridge` and `-Example snake-3d` are maintenance validation only and require `-ValidationFixture`. They are not creator briefs or approval to implement.

For environment removal, use Windows PowerShell 5.1 to run `plan-remove-environment` with either `-Scope Project -ProjectDirectory <directory>` or `-Scope UserTools`. Present the managed targets and byte counts to the creator. After the creator explicitly decides to proceed, run `remove-environment` with the same scope and `-PlanSha256 <planSha256>` from that plan. Retain project source and history, private Gitea, Memory, UE and shared installers. Report retained and blocked items and verify removal in clean tests. Remote WorkBuddy follows local acceptance.
