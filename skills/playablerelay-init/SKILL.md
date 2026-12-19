---
name: playablerelay-init
description: Prepare, verify and hand over a neutral Windows UE 5.9 development environment.
---

# Creator onboarding

Use the versioned neutral initialization ZIP selected for this deployment. Obtain its digest from the maintainer or the matching [PlayableRelay release](https://github.com/yangskin/PlayableRelay/releases). Verify the SHA-256 before extraction, then use the enclosed runtime and release manifest together. Windows PowerShell 5.1 starts without system Git, Python or uv. Prefer a capable low- or mid-tier agent, such as a Terra-equivalent model.

Confirm the creator's project directory and SDD space; reuse choices already supplied. Offer `Documents/MyGame` and `Design/SDD` within that project as examples. An SDD space can be an existing directory or a selected online space. An agent with authorized local Windows execution performs commands and reads reports. A ChatGPT or other chat-only client must hand off the package, verified digest, paths and instructions to an authorized Windows executor and wait for real results; it cannot claim execution.

1. Call `scripts/initialize.ps1` with `plan-project`, then `provision-project` and `verify-project`, using the same `-ProjectDirectory` and `-SddSpace`. Start with the neutral project. Read returned `status`, `checks`, `stage`, `nextAction` and logs. A plan is not completion. Handle reported missing dependencies and resume with the same inputs after Windows authorization or restart.
2. UE 5.9 must be installed on the target Windows machine. If absent, guide the creator through installation using their authorized Epic Games installation, then verify `Engine/Build/Build.version` and that the editor and build tools belong to that installation. Resume with `-EngineRoot` when needed. Environment preparation can proceed while the engine is installing. For online SDD, actually write and read back specifications and acceptance criteria through the authorized connector and provide the document link.
3. Finish setup when independent verification returns `ready` with `nextAction: null`. In the creator's language, give the workspace and .uproject paths and summarize the verified local history, Memory, editor connection, build and PIE. Stop here for a setup-only request.

Setup also provisions x64 Clang and clangd for UE source navigation. If the compiler probe fails, review the installation log and use the same project and SDD when resuming. An offline Visual Studio layout must include Microsoft.VisualStudio.Component.VC.Llvm.Clang.

## Later game development

When the creator separately requests game development, help them author or coauthor at least one page describing their game in `Design/GameBrief.md`, including vision, player actions, scope and acceptance expectations. Run `review-brief -ProjectDirectory <project>` and present the brief and its exact SHA-256. Once the creator explicitly confirms that exact brief, call `confirm-brief -ProjectDirectory <project> -BriefSha256 <exact SHA-256> -CreatorStatement <creator confirmation>`. After the creator explicitly says to begin implementation, call `start-implementation -ProjectDirectory <project> -BriefSha256 <same exact SHA-256> -CreatorStatement <explicit begin statement>`. If the brief changes, review and confirm its new digest before beginning. Preserve the creator's actual statements.
Implement only after that gate. Use Epic Unreal MCP first through the project-bound stdio channel. After verifying the live editor, search `project.native_search`, inspect `project.native_schema` and invoke `project.native_call`. Use UEEditorMCP extensions only for missing capabilities. Never retry a failed, denied or uncertain operation through another provider. For setup, require the nativeMcp receipt with a live read and Fab schema discovery. Use named actions on the project stdio service; shell commands for UE are client aliases for the same channel. Report unavailable actions rather than bypassing it. The agent performs automation and reports actual assertions, logs and screenshots. Skip packaging by default. For routine development, verification, playtesting, saves and syncs, use focused checks or PIE. Only cook or package a game when the creator explicitly requests packaging, a game release or a standalone build. For a requested standalone build include launch instructions, objective and controls. Preserve voluntary feedback in its original meaning with the version.

Guide the creator to open the project folder in a fresh chat. Explain any required workspace trust and project server approvals. Follow AGENTS.md for task-begin, task-resume and verified task-finish.

At handoff, give the creator the directory containing the .uproject. Opening that directory in a workspace agent exposes the English task table in AGENTS.md and the project's installed skills and scripts. The creator can ask to save and sync in their own language. The project Memory MCP advertises its task context and write instructions during initialization. Verify a shared decision through a fresh connection before reporting the memory service ready.

Fixture samples such as `-Example drawbridge` and `-Example snake-3d` are maintenance validation only and require `-ValidationFixture`; they are not creator briefs or approval to implement.

For Lisp SOPs, call `sop-validate -SopFile "<definition>"`, then `sop-run -Project "<project file>" -Name "<task ID>" -SopFile "<definition>"`. Resume with `sop-status` and the recorded recovery. Project Memory MCP uses a stable local identity with LLM disabled by default. Remote task assignment or reporting requires a connected Memory Hub. [Lisp SOP](assets/runtime/docs/lisp-sop.md)

For an explicitly requested Windows build from a committed project, `package-playtest -Project "<project file>" -Revision "<commit>" -Destination "<new ZIP>"` creates a Windows playtest package. The drawbridge fixture also has `Prototype/index.html` for browser play.

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$entry = Join-Path $skillDirectory 'scripts/initialize.ps1'
$inputs = @('-ProjectDirectory', $confirmedProject, '-SddSpace', $confirmedSdd)
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project @inputs
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action provision-project @inputs
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action verify-project @inputs
```

For environment-only setup use `-Action agent-setup -PlanOnly`, then remove `-PlanOnly` to install. Offline materials use `-Offline -InstallerDirectory "<directory>"`. [Project API](assets/runtime/docs/project-api.md)

For environment removal, use Windows PowerShell 5.1 to run `plan-remove-environment` with either `-Scope Project -ProjectDirectory <directory>` or `-Scope UserTools`. Present the managed targets and byte counts to the creator. After the creator explicitly decides to proceed, run `remove-environment` with the same scope and `-PlanSha256 <planSha256>` from that plan. Retain project source and history, private Gitea, Memory, UE and shared installers. Report retained and blocked items and verify removal in clean tests; remote WorkBuddy follows local acceptance.
