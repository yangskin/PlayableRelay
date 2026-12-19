---
name: playablerelay-start
description: Set up an Unreal Engine development environment, run a first project, or check an existing project on Windows. Recognize UE, UE5, Unreal, 虚幻 and 虚幻引擎 even when no version is given. Route model editing and import requests to installed project tools. Help creators save, sync or restore work in older PlayableRelay projects.
---

# Prepare an Unreal workspace

New projects start on an empty level. Leave it empty during setup and verification. Do not add sample objects, gameplay, interface or input. Preserve existing projects. Only create a level preset or custom scene when requested by the creator. Check the actual Unreal New Level choices before using a preset.

For a new UE 5.9 installation, use the bundled 0.2.0.dev37 runtime. Check the version in release.json before starting. If the creator requested a different release, follow its installation guide. For general setup or a first project, plan, provision and independently verify the workspace. Prefer the selected empty folder or default to `%USERPROFILE%\Unreal Projects\MyFirstUE`. Detect UE 5.9 locally when the creator omits the version. For an existing project, check its registration, rules and version control first. Use `verify-project` for a registered project. For an unmanaged project, explain the setup needed before making changes. When resuming development, read the project's own instructions and latest task checkpoint.

In an existing PlayableRelay project, follow AGENTS.md. Use task-begin or task-resume before development and task-finish after every change on supported runtimes. Guide the creator through required folder trust or server approval and retry. Check the project upgrade plan for older runtimes. Before creating, importing or reorganizing assets, use unreal-asset-naming to check design ownership, paths and references. For modeling, use the installed unreal-model-generation skill. For an existing asset, use unreal-asset-reimport to preserve references. Use Epic Unreal MCP first through the project-bound stdio channel. After verifying the live editor, search `project.native_search`, inspect `project.native_schema` and invoke `project.native_call`. Use UEEditorMCP extensions only for missing capabilities. Never retry a failed, denied or uncertain operation through another provider. Use unreal-fab for store requests. Prefer local files, keep editable originals and get explicit approval before external uploads or paid generation. If those skills or actions are missing, check the project's upgrade plan first. A modeling request does not authorize a new deployment.

For a previously deployed game, open the directory containing its .uproject and follow its AGENTS.md task table. If it includes the project sync skill, its local script handles saves and synchronization. Use this onboarding skill for setup or when the older project lacks that entry.

Reply in the creator's language. Keep their current model. Reuse their chosen Windows project directory and SDD space. For a new workspace, suggest an empty project directory and `Design/SDD` inside it. If the creator asks only for a plan, stop after the plan receipt.

On an authorized Windows desktop, locate `scripts/start-project.ps1` relative to **this installed SKILL.md**. Run it with Windows PowerShell 5.1. The distribution includes the verified initialization archive. Windows can start with only the agent client and PowerShell.

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$entry = Join-Path $skillDirectory 'scripts/start-project.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project -ProjectDirectory $project -SddSpace $sdd
```

For setup, run `provision-project` and then `verify-project` with the same arguments. Relay handles missing Git, LFS, uv, Python, build tools and local private Git hosting. Keep each process alive through compilation and play testing. Stop on the first failure and retain its receipt. Read the JSON status, failed stage, log and next action. When UE is missing, guide the creator to install UE 5.9 using their Epic account, then resume with the same paths and optional `-EngineRoot`. Report readiness only after independent `verify-project` returns `ready` and `nextAction: null`. Include the verification receipt path. Check nativeMcp for a live Epic read and Fab schemas. Setup does not require a Fab login, a store search or an asset download.

### Save and synchronize an existing project

For a save or sync request, use the existing workspace directly. Inspect the current branch, staged changes and changed files. Call this installed skill's `scripts/start-project.ps1` with Windows PowerShell 5.1. Pass `-ProjectDirectory <existing project>` to each action. For a local save, use `-Action save-project-changes -FilePath <project-relative-file> -Message <description>`. Use `-PathsFile <UTF-8 JSON array file>` in place of `-FilePath` for multiple paths. Include the files the creator asked to save. If packages are open in UE, save them through the project UEEditor MCP before passing `-EditorSaved`. A local save works while Git hosting is stopped. The packaged save sets a per-commit fallback identity when Git lacks one.

For “save and sync”, use `-Action save-and-push` with the same paths and message. For already committed work, use `-Action push-project`. For “get the latest changes”, use `-Action pull-project`. Each transfer brings up the registered service, authenticates, transfers the branch and reads the result in one Windows invocation. Use these actions even when an earlier check said the service was healthy. They also work in a clone tracking the registered repository as `origin`.

For another working copy on this Windows account, use `-Action clone-project -ProjectDirectory <registered source project> -Destination <new checkout directory>`. Select an existing parent outside other repositories. The skill uses the registered private repository's credential helper, fetches Git LFS content and verifies the project identity. Use the new checkout as the project directory for later saves or pulls. These operations require no Git account sign-in dialog.

Read `status`, `branch`, `remoteRevision`, `localAfter` and `clientReceiptPath`. A rejected push leaves the local save available. A pull can fast-forward and preserves unrelated local work. If Git reports divergence or overlapping edits, use `problem.code` and the specific Git error to explain what needs reconciliation. Keep the original branch history. The diagnostic `ensure-git-service` action reports availability during its own call.

In a chat without access to the creator's Windows machine, give an authorized Windows agent the following UTF-8 JSON request, the chosen paths and this same skill. Set `action` to the **single** requested stage. The recipient saves the JSON and passes `-RequestFile <file>` in place of `-Action`. Wait for the resulting Windows JSON before reporting its status. A cloud sandbox is a separate machine.

```json
{"schema":1,"action":"plan-project"}
```

When `verify-project` returns `ready` and `nextAction: null`, setup is complete. Respond in the creator's language with the returned `projectDirectory` and `projectFile` and the successful Git/LFS, Memory, editor, build and PIE checks. Guide the creator to open the folder containing the .uproject in a fresh local chat and review the two project MCP approvals if prompted. End the setup conversation here. An empty brief is valid for a ready workspace.

For a later, separately requested game implementation, help the creator write at least one page in `Design/GameBrief.md`. Use `review-brief`, record their approval of that exact revision with `confirm-brief`, then wait for a separate instruction to `start-implementation`. Follow the project AGENTS.md. Use Epic Unreal MCP first through the project's native actions. Reserve UEEditorMCP extensions for missing capabilities. Skip packaging by default. For routine development, verification, playtesting, saves and syncs, use focused checks or PIE. Only cook or package a game when the creator explicitly requests packaging, a game release or a standalone build.

After setup, use the project-local `.playablerelay/runtime/relay.cmd` and its `docs/project-api.md` for creator decisions and digest-bound removal. For environment-only setup before a project exists, use this skill's `scripts/acquire.ps1 -Archive <bundled assets ZIP> -Destination <new dedicated directory>`. Read the returned `skillPath` and run that skill's `scripts/initialize.ps1 -Action agent-setup`.
