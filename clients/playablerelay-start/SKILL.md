---
name: playablerelay-start
description: Set up or verify Unreal projects on Windows. Recognize UE, UE5, Unreal, 虚幻 and 虚幻引擎. Support legacy project sync.
---

# Prepare an Unreal workspace

Reply in the creator's language and keep their selected model. Confirm the active installation pins 0.2.0.dev51. For another version follow its matching guide. Reuse the selected project and SDD space.

## Existing workspace

Open the exact .uproject directory. Respect project rules, uncommitted changes, plugin choices and existing levels. For verified projects, read the agent instructions in the project root and follow the link for the current task. Use `verify-project` for setup, invalid readiness or requested environment checks. Inspect unmanaged projects before offering attachment. For saves and synchronization use the project's own save and sync instructions. Only when that entry is absent read [legacy transfer](references/legacy-sync.md). Review upgrades before changing an older runtime.

## New workspace

Use the selected empty folder or default to `%USERPROFILE%\Unreal Projects\MyFirstUE` and suggest `Design/SDD` inside it. Detect UE 5.9 when unspecified. Keep the new level empty through verification.

On an authorized Windows desktop, locate `scripts/start-project.ps1` relative to **this installed SKILL.md**. Run it with Windows PowerShell 5.1. The distribution includes the verified initialization archive. Windows can start with only the agent client and PowerShell.

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$entry = Join-Path $skillDirectory 'scripts/start-project.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project -ProjectDirectory $project -SddSpace $sdd
```

Stop after the receipt for a plan-only request. For setup, run `provision-project` and then `verify-project` with the same arguments. Relay handles missing Git, LFS, uv, Python, build tools and local private Git hosting. Keep each process alive through compilation and play testing. Keep the first failure receipt. Read its stage, log and recovery. On memory-limited machines use `-BuildMode serial` for provisioning and verification. Never replay an uncertain build.

If the receipt reports `engine_required`, explain that setup needs a local UE 5.9 installation. Once the engine is available, resume `provision-project` with the same project and SDD paths. Pass `-EngineRoot` if automatic detection misses the installation.

Report readiness only after independent `verify-project` returns `ready` and `nextAction: null`. Include the verification receipt path. Check `nativeMcp` for a live Epic read and Fab schemas. Limit Fab checks to schema discovery (`fabAccess` must be `schema-only`).

In a chat without access to the creator's Windows machine, give an authorized Windows agent the following UTF-8 JSON request, the chosen paths and this same skill. Set `action` to the **single** requested stage. The recipient saves the JSON and passes `-RequestFile <file>` in place of `-Action`. Wait for the resulting Windows JSON before reporting its status. A cloud sandbox is a separate machine.

```json
{"schema":1,"action":"plan-project"}
```

When `verify-project` returns `ready` and `nextAction: null`, setup is complete. Respond in the creator's language with the returned `projectDirectory` and `projectFile` and the successful Git/LFS, Memory, editor, build and PIE checks. Guide the creator to open the folder containing the .uproject in a fresh local chat. The client handles any prompts for the project's Memory and UEEditor MCP servers. End setup-only requests here. An empty brief is valid for a ready workspace.

For requested development follow the project's task rules. Treat design notes as reminders only. Continue through implementation and changes without requesting a design confirmation or a start signal. Package games only by explicit request.

After setup, use the project-local `.playablerelay/runtime/relay.cmd` and its `docs/project-api.md` for task continuity and digest-bound removal. For environment-only setup before a project exists, use this skill's `scripts/acquire.ps1 -Archive <bundled assets ZIP> -Destination <new dedicated directory>`. Read the returned `skillPath` and run that skill's `scripts/initialize.ps1 -Action agent-setup`.
