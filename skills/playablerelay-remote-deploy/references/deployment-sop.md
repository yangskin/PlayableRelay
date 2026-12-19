# Remote deployment SOP

For removal, first complete local acceptance. On the authorized target, use Windows PowerShell 5.1 and `plan-remove-environment` with either `-Scope Project -ProjectDirectory <directory>` or `-Scope UserTools`. Show the creator the managed targets and byte counts. Only after their explicit decision run `remove-environment` with the same scope and `-PlanSha256 <planSha256>` from the reviewed plan. Retain project source and history, private Gitea, Memory, UE and shared installers; report retained and blocked items and verify removal in clean tests. Remote WorkBuddy removal follows local acceptance.

## Preparation and boundaries

1. Identify the remote Windows target, remote execution and file transfer methods, and confirm authorization covers the project and local tool installation. Paths are interpreted on the target. Use a separate directory for a new project; use the same registered project for resumption or reverification. Confirm the creator's chosen SDD directory or online space; do not create or replace an existing space without authorization.
2. Obtain the standalone `playablerelay-init` ZIP and a trusted SHA-256. Run Windows PowerShell 5.1 `Get-FileHash -LiteralPath <ZIP> -Algorithm SHA256` on both source and target. Extract or execute only after both results match the expected digest. If they differ, stop and obtain the package again. Do not replace installation scripts from an unverified location. Retain target and digest evidence without exposing credentials or private network configuration.
3. Git, development tools, project Skills, SDD and Memory may be prepared first. Before editor compilation and play, read the target's `Engine/Build/Build.version`, confirm 5.9, and verify that `UnrealEditor.exe`, `UnrealEditor-Cmd.exe` and `Build.bat` belong to that engine. Guide the creator through installing UE 5.9 if needed, then resume with the same inputs and use `-EngineRoot` for installations not found automatically. For offline operation pass `-Offline -InstallerDirectory`; provide a VS layout with any missing Microsoft components. An already elevated agent may run silent installation directly; hand UAC or restart requests to the user.
4. NETFXSDK is a separate dependency for UE's SwarmInterface build; it is not the Windows SDK or the .NET runtime. Check NETFXSDK, MSVC and Windows SDK in the initialization report. Install missing components through the controlled installation flow, including Microsoft's `Microsoft.Net.Component.4.8.SDK`, then recheck. Do not modify the engine or claim a UE build succeeded solely because the C++ probe passed.

5. Include `Microsoft.VisualStudio.Component.VC.Llvm.Clang` in new offline layouts. For C++ indexing, retain the `CLANG` diagnostic, installer plan, and the `TOOLCHAIN_VERIFIED` line with the installed compiler version and clangd result. Repeat setup to check reuse. Run `tests/ue59_project_capabilities.py` against the deployed independent UE project to verify database refresh, symbol resolution and IDE diagnostics.

## Execution

Use the [public guide](https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md) for a one-sentence setup. Codex and other permitted Windows shell clients use one pinned `install.ps1 -Mode Deploy` invocation. WorkBuddy uses the scanned native skill and keeps a Windows tool session alive across the three installed skill actions. Capture a fresh report path per stage. During verification and resumed deployment the client checks and recovers the registered instance. After deployment, open the .uproject directory and use the task table in AGENTS.md. Each project-local transfer performs its own recovery and authenticates to the registered repository. Read `problem.code`, `recovery` and the Git diagnostic on failure. Older projects without the sync entry can use the [onboarding client's history actions](https://github.com/yangskin/PlayableRelay/blob/main/clients/playablerelay-start/SKILL.md) until their skills are updated.

### Verify saving and synchronization through WorkBuddy

For project discovery acceptance, open the directory that contains the .uproject in WorkBuddy. Create a fresh conversation with its default model. Prepare one identifiable pending edit in a dedicated checkout and record its bytes, local HEAD and the bare branch tip. Independently stop the registered QA Gitea if it is running and confirm that its port has no listener. Send exactly `帮我保存并同步`. Keep the conversation free of skill names, paths, example commands and follow-up hints. Record which project entry actually ran, the recovery outcome, local commit and remote revision. Verify the parent, changed paths and committed file bytes independently in the bare repository. Count the run as unassisted only if the creator's single request sufficed. Preserve failures, fix the deployment and repeat in a new conversation.

For additional transfer and process-lifetime checks:

1. Record the ZIP hash, installed skill path and version, workspace, model label, current branch, HEAD and pre-existing edits. Use a dedicated private test repository. Keep its original configuration and storage. Record the exact service PID and listener state before each conversation.
2. With the model at its default, ask it to add one named file, save just that change and synchronize it. Keep the prompt in the creator's language. Capture the first attempt, local revision, online readback and receipt. For a cold-start test, stop only the identified test service between operations. Distinguish a deliberate stop from a process observed exiting on its own.
3. Ask for a second checkout and a different change there. Verify that the second commit has the first as parent. In the original checkout ask for the latest changes. Compare its HEAD, the independently inspected bare branch ref and the pulled file bytes. Check the original unrelated edits and staging state. Save the action receipts from `clientReceiptPath`, including any failed attempts.
4. If the service exits after WorkBuddy finishes its Windows command, record the parent process, exit time and exit code if observable. Compare with the same registered executable launched from an ordinary Windows session. Inspect Gitea and Windows logs. Avoid attributing process termination to a particular Windows mechanism without a direct observation. A successful HTTP probe applies to that instant. The durable evidence for a save and synchronization is the verified revision and file content.

For step 4, run `scripts/Watch-RelayGitService.ps1 -RuntimeDirectory <verified runtime> -Seconds 120` in a separate Windows session under the same account before the client acts. Save its JSON with the corresponding operation receipt. It observes the listener registered in that account's profile and retains its process handle until exit or timeout. Repeat in an ordinary Windows session with the same service. The result distinguishes an observed exit, a process still running at the deadline, and a window in which the observer never saw the listener. Match UTC times with the command and Gitea logs.

For the maintenance-shell control on an existing QA instance, first check `git-service -ServiceAction status`. The pinned dev16 runtime starts that instance with `git-service -ServiceAction setup`. The client entry point also supports `ensure-git-service` for a registered project. Capture the exact action used.

If a generic request opens a Git sign-in dialog for the registered local repository, record the attempt and cancel the dialog without entering credentials. Retain any local commit and treat the unassisted discovery attempt as failed. Check the candidate's action receipt, the commit parent and the bare branch. A matching branch tip alone cannot identify which client path made the transfer.

If WorkBuddy appears idle while answering, inspect the current HEAD, the named file and the newest `client-*.json` receipts before repeating the request. A commit can already exist when the visible reply is interrupted. Resume a verified local save with `push-project`. For a fresh save-and-push acceptance run, give the new note a distinct filename.

If the QA computer cannot read a private GitHub asset, an authorized maintainer can deliver a short-lived download link scoped to that asset through the approved transfer channel. Verify its SHA-256 against the release checksum on the target. Keep the temporary URL out of the incident ledger and test receipts.

For a WorkBuddy marketplace candidate, verify the ZIP SHA-256 on the target. Use the native skill upload dialog and wait for its scan. Record the installed version and enabled state under My Skills. If the client reports a duplicate name, compare the installed files with the candidate before attributing execution to a version. Preserve existing skills and use a reversible backup only for an identified QA copy. In a fresh workspace, ask for a plan in the creator's language without giving the model a script path. Record the selected skill and the actual Windows JSON. Then request provisioning and independent verification for the same project. Capture the check counts and automation report IDs. A scan result alone covers only the scan.

For a conversation that ran without per-action `-ReportPath` arguments, read `Saved/PlayableRelay/environment-ready.json` under the actual project directory. A subsequent successful operation replaces this file. Check `action == verify-project`, `status == ready`, JSON `nextAction == null`, all nine checks, the existing `projectFile` and the expected runtime manifest digest. Cross-check the PIE report and screenshot identified in the receipt. Earlier action outputs can be retained from client activity. When individual JSON files are required during QA, give each operation its own report path. If the editor reports folder is easier to locate, follow its run directory back to the owning project and verify the descriptor there.

On the target machine use the independently installed Skill as `$skillDirectory` and the verified neutral initialization ZIP. Use the agreed project and SDD paths. Initial execution plans and provisions; `-VerifyOnly` rechecks a registered project. Examples are maintenance fixtures only and require `-ValidationFixture`; do not select them for creator onboarding. Hand over the verified workspace to complete setup. For a separate game-development request, follow the initialization Skill for the creator-authored brief, exact SHA-256 confirmation and explicit begin action before implementation. If running from a standalone operations package, read the initialization Skill inside the verified ZIP.

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$remoteArchive = (Get-ChildItem -LiteralPath (Join-Path $skillDirectory 'assets') -Filter 'playablerelay-init-*.zip').FullName
$expectedSha256 = ([IO.File]::ReadAllText($remoteArchive + '.sha256') -split '\s+')[0]
$deploy = Join-Path $skillDirectory 'scripts/Invoke-RelayRemoteDeployment.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $deploy `
  -SkillArchive $remoteArchive -ExpectedSha256 $expectedSha256 `
  -ProjectDirectory $confirmedProject -SddSpace $confirmedSdd `
  -EvidenceDirectory $remoteEvidence
```

Pass additional arguments using their actual script parameter types; append `-VerifyOnly` for reverification. Retain the exit code, structured result, report paths and logs. Read `status`, `stage`, `checks`, `nextAction` and `playtest`, interpreting them using the initialization package's `docs/project-api.md`. `planned` does not mean deployment is complete; resume `restart-required` after restart, locate the correct engine for `engine-required`, and diagnose `failed` from the logs. Do not blindly retry in a loop.

Archive the original attempt after a deployment failure. Run `scripts/Get-RelayDeploymentIncident.ps1 -DeploymentReport <report> -EvidenceDirectory <evidence directory>` to identify verifiable error signatures. Consult the [remote incident ledger](remote-incidents.md) by stage; record actions taken, installer exit codes and retest evidence. Keep the first report: each subsequent run creates a new attempt directory. Use `-IncidentReport` when exporting a failure to include the diagnostic summary.

When an online SDD returns `sdd-sync-required`, create or update the specifications and acceptance tasks in the creator's chosen space using the current client, read them back and compare with the local files. Create a receipt containing the space, document links and SHA-256 according to the initialization package API, then reverify. If the connector or authorization is unavailable, leave the work incomplete; do not invent a receipt.

## Acceptance and handoff

For gameplay parameter tests, compare the class default with the actual game result. On a disposable fixture, change an editable Blueprint target to a distinct test value using the project-bound native workflow. Reacquire the class default after compilation, check the saved value, then exercise the real input. Record both the state and the readable HUD at the new threshold. Restore the intended value, reopen and repeat. Keep the initial failure alongside the retest. The seed smoke test cannot prove a new mechanic.

If an editor request reports a JSON parse error such as `Extra data`, check the exact request file first. An `editor_mcp_unavailable` wrapper alone does not establish a disconnected editor. Construct a PowerShell object, serialize it with `ConvertTo-Json -Depth 16 -Compress`, write UTF-8 outside the project and parse the full file before submitting it. Inspect the actual schema, editor identity, operation result and persistent state. Only correct and reissue a rejected request after establishing the original did not execute. Never replay an uncertain write through another provider.

- Check that reports identify the target, project, SDD, same ZIP SHA, engine version, build, actual PIE test and screenshot. Open the screenshot to verify the intended scene rather than a black frame. Launch request, successful compilation, actual PIE and visual output require separate evidence.
- Verify actual push to the private local Git repository, independent reclone, Git LFS object retrieval and consistency. A commit or LFS pointer alone does not establish that object contents can be recovered.
- Verify that Memory MCP actually reads back task memory and Editor MCP connects to the intended project and queries the level. Discover tools and read action schemas in the current client first; configuration files alone do not establish availability. Record the client's supported capabilities and reviewable results.
- For dev28 and later, retain the `nativeMcp` section from each original provision and verification report alongside the exported summary. Check `provider=epic-unreal-mcp`, the editor PID for that run, a successful `verifiedRead`, the six Fab tools and an empty `missingFab`. The PID may change between runs. Deployment uses `fabAccess=schema-only`. Report public Fab lookups separately. Leave sign-in, private libraries and installation untouched during setup.
- When troubleshooting, inspect `project.native_status` and the matching editor identity through the project stdio service. Use Epic tools first. A confirmed capability gap permits a named UEEditorMCP extension. A connection problem, denial or failed call requires diagnosis before continuing.
- Verify GitHub, cloud spaces or other external services when the user explicitly authorizes and selects them. These optional services do not replace required local evidence.

Obtain actual report paths from `provisionReport` and `verifyReport` in the script summary, then use the included exporter; do not guess filenames:

```powershell
$export = Join-Path $skillDirectory 'scripts/Export-RelayDeploymentEvidence.ps1'
$restore = Join-Path $skillDirectory 'scripts/Test-RelayPrivateGitRestore.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $restore -VerifyReport $verifyReport -EvidenceDirectory $remoteEvidence
if ($LASTEXITCODE) { throw 'Inspect the Git/LFS recovery report before marking the project ready.' }
& $ps -NoProfile -ExecutionPolicy Bypass -File $export `
  -ProvisionReport $provisionReport -VerifyReport $verifyReport -EvidenceDirectory $remoteEvidence `
  -CandidateArchive $remoteArchive -ExpectedSha256 $expectedSha256
```

Check the export result and that its files exist and are accessible. Report the target project, SDD, package digest, actual results, evidence locations and remaining blockers without disclosing credentials, private IPs or machine-specific configuration. With `VerifyOnly`, pair the project's completed provision report with this verify report. If the original report is missing, say so and do not claim complete delivery.

## When the user selects a remote WorkBuddy desktop

For the drawbridge maintenance fixture, exported evidence should include three engine Info entries from `PlayableRelay.Drawbridge.Play`, covering movement across an invisible bridge, across a visible bridge, and A/B timing and retry. A complete deployment also needs both provision and verify reports for the same project to be `ready`. If post-deployment reverification is requested, retain the additional `project.test` report and engine screenshot. Give the player the entry point and controls for personal play.

In the authorized remote-control session, verify the target device and WorkBuddy window. Through remote Computer Use, open a new local task and choose an empty project directory. Prefer a capable low- or mid-tier model, such as a Terra-equivalent model, where available. Place the standalone initialization Skill where the client can access it and reference it in the conversation with the project and SDD requirements. Record Skill reads or calls, script exit codes, project commits, UE test names and results. An empty directory, model response or process launch proves only that individual step. If the tool is still running, observe the same task and read its new reports.

To test a conversation starting from an empty workspace, extract the verified initialization Skill beside the workspace and open the empty directory normally in WorkBuddy. Give the Skill's absolute path and independent project and SDD directories in the first message. Have the model call `plan-project`, `provision-project` and `verify-project` in order. If an existing nonempty directory triggers a trust prompt, preserve it and the client settings and prepare a separate empty directory. During compilation inspect the original call's progress and stage logs; do not start the same deployment twice. Follow the brief confirmation and explicit begin gate before game implementation.

To verify native WorkBuddy installation, open the Skills section under Experts, Skills and Connectors, choose Add Skill then Upload Skill, and select the delivered local Skill package. Check the name under Installed, invoke it in a new task, and record actual execution. A remote test of WorkBuddy 5.11.3 observed the Upload Skill entry and `/` prompt in the conversation. Record acceptance by reading `SKILL.md` from an extracted directory separately. [Official WorkBuddy Skills guide](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)

After project creation, have the same client read project task memory and run a registered SOP. Read manually tuned level values back from saved assets. Default local Memory works without an LLM. Accept remote Hub connectivity and `memory_task_sync` separately. On upstream `task_hub_required`, retain the local checkpoint and report connection status to the caller.

## Verify development tools and editor offline

Use AppContainer on a Windows development machine that must retain remote control. Prepare UE 5.9, MSVC, Git/LFS and locked offline materials, and first run maintenance test `tests/acceptance.ps1` with the candidate ZIP. Pass its acceptance output directory and the offline materials directory to the operations package script. This example uses Python installed by the initialization Skill:

```powershell
$python = Join-Path $env:LOCALAPPDATA 'PlayableRelay/runtimes/python-3.11.9/python.exe'
& $python -I (Join-Path $skillDirectory 'scripts/offline-sandbox/verify.py') `
  --acceptance-directory $acceptanceDirectory --installer-directory $installerDirectory
```

The script uses only the independent seed generated by acceptance and creates a disposable project copy in Public Documents by default; `--evidence-directory` selects an existing test parent directory. It first verifies host reachability of the same external TCP target and local listener, then runs the original tool scripts and project MCP `project.find_object` as an AppContainer without network capability. UE 5.9 uses the sandbox's own file cache and offscreen mode; editor Python must read the saved cube position and material. Inspect `hostControl`, `isolation`, `toolPython`, `editorPython`, `runId` and the summary in `sandbox-result.json`. The first failure stage, MCP receipts and UE logs remain in this evidence directory; the script cleans up the AppContainer configuration. A cloud Windows runner without an engine separately checks the tool side using temporary per-process firewall rules. Both approaches retain remote connectivity.

With a configured dedicated test project, first place the tool Python lockfile's ZIP in the installer directory. While online, use `scripts/Test-RelayOfflineProject.ps1 -Mode Rehearsal -Project <project.uproject> -InstallerDirectory <materials> -EvidenceDirectory <evidence>` to check readiness. A successful rehearsal returns `rehearsed`.

Once the target enters a dedicated disconnected test environment, run the same parameters with `-Mode Disconnected`. The script records active non-loopback adapter counts at four stages and returns `network_connected` if it finds an active interface. It verifies the project runtime manifest, checks that a missing-material error identifies the required ZIP, and installs dedicated tool Python from the offline ZIP. The editor discovers and invokes the project's `project.snapshot_asset_state` to read saved `/Game/Maps/RelayStart` in a real UE process. Both sides retain interpreter versions; the editor receipt includes engine version, run ID and digest. Success returns `passed`. The script only observes network state; the test environment controls disconnection and reconnection.

## Return evidence through a chat-only channel

If `configure-mcp` fails while publishing `python-packages`, run `Get-RelayDeploymentIncident.ps1` on that attempt's report. The category `mcp-dependency-publish-access-denied` requires a Windows access-denied rename in the original evidence. Keep the first receipt, wait for any active setup in the same project to finish, then retry `provision-project` with the original paths. If the same error recurs, inspect directory permissions and open handles. Preserve the locked dependencies and the project. After `ready`, run `verify-project` and retain its separate engine report.

If the client reports a model quota before invoking the deployment tool, preserve the conversation, its workspace and the displayed reset time. Use `scripts/Get-RelayClientQuotaStatus.ps1 -Client WorkBuddy -Model "<displayed model>" -ResetAsDisplayed "<displayed time and time zone, if provided>" -EvidenceFile "<screenshot or saved UI observation>"`. Exit 2 and `client_quota_limited` identify the interrupted client test. Resume at the displayed reset. If the original client already resumed, follow its existing process and fresh receipts. Record the visible client label and the source of any model identity. A separately authorized Windows executor can verify the same package in another workspace and return its own receipts. Attribute each result to the client that actually ran it.

When ZIP transfer is available, check the byte count and SHA-256 reported by the exporter. Without a shared folder, use `scripts/Transfer-RelayEvidence.ps1`: on the target run `-Action Describe -Archive <evidence.zip>` and record bytes, digest and chunk count. Then run `-Action ReadChunk -Archive <evidence.zip> -Index <index>` separately for each index starting at 1. Each command returns one line. Transfer via an authorized channel that preserves each output separately, and save each line as a separate text file in a dedicated receiving directory. Retransmit only missing chunks.

On the receiving side run `-Action JoinChunks -ChunkDirectory <chunk directory> -OutputArchive <destination.zip> -ExpectedSha256 <source digest> -ExpectedBytes <source bytes>`. Extract the digest and screenshots only after success. A progress notification, truncated chunk or sender's claim of sending does not prove receipt of the complete package.

## WorkBuddy project-level entry point

For a selected workspace, `scripts/Install-RelayWorkBuddyProjectSkill.ps1` places the standalone initialization Skill there. Confirm the workspace, initialization ZIP accessible on the target and trusted SHA-256. The script needs Windows PowerShell 5.1, not system Git, Python or uv:

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$install = Join-Path $skillDirectory 'scripts/Install-RelayWorkBuddyProjectSkill.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $install `
  -WorkspaceDirectory $confirmedWorkspace -SkillArchive $remoteArchive -ExpectedSha256 $expectedSha256
```

The script installs only `playablerelay-init`. It checks the ZIP digest, structure and internal release package, then atomically places it on the workspace volume. Identical content returns `reused`; different existing files or local modifications return `conflict`, exit code 2, and preserve the files. Errors return JSON `errorCode` and `recovery`. Tencent's documentation places project Skills in [`.codebuddy/skills/`](https://cloud.tencent.com/document/product/1831/137016), each containing `SKILL.md`.

Find and invoke the project Skill in a new task's Skill selector. If it is absent but the project files have been verified, reference `.codebuddy/skills/playablerelay-init/SKILL.md` in the conversation to continue planning and deployment, recording the actual invocation method. The input box uses `/` for command completion. [WorkBuddy task bar](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Task-Bar)

For a cross-client handoff, the first client records the project, actual UE run ID, test name, parameter source and read values in a `project_shared` task record. The second receives only the project and task name, reads the original record from that project's Memory, and rereads the instance using its selection criteria. When the interactive editor is available, use `project.record_actor_properties` and `project.compare_actor_properties`. If the listening port belongs to a different project, obtain a separate report using the target project's own `project.test` and compare distinct run IDs, map identity, measured fields and level digest. Reopen and read saved values back when reverifying. Keep both reports.

For a native Memory write request use `operation=record`, `record_kind=validation_result`, `scope=project_shared`, the same `task_id` and `distill=false`. Put the run ID, full test name, three assertions and evidence summary in `content_markdown`; optional `tags` may be omitted. If a tag error occurs, retain its receipt and retry with these fields. The second client uses `memory_read` with `search_records` to locate the task and `get` to read the body; compare record IDs, success and failure counts and independent UE report assertions.

`installed` or `reused` proves only that local files are in place. `clientDiscovery=not-verified` and `playtest=not-verified` do not prove WorkBuddy discovered the Skill or that the game is complete. Installation also supports an existing project workspace and preserves its files; for a new game still use `plan-project` to confirm an appropriate new directory. Open the target workspace, actually discover and invoke the Skill in that client, and separately accept the project API and real test evidence. Report missing client or remote evidence explicitly.

## Test supplied templates with a newcomer conversation

1. Record cleanup targets, ownership, byte counts and deletion results. Preserve shared services, unique evidence and active projects. When preparing an empty workspace, also record installed tools that were reused so readers can tell whether the run covered first installation.
2. In remote WorkBuddy, enter the words a player would actually use. Retain the first statement and actual follow-up questions. Keep operational scripts, paths, tool names and diagnostics in the acceptance record.
3. After neutral initialization returns `ready` and the creator's brief and explicit begin are confirmed, inspect the actual map and player. If the creator requests built-in third-person parkour, the target is the Third Person Platforming variant. Check whether project MCP discovers the relevant template action and retain the first result. If a runtime upgrade is needed, separately record candidate manifest SHA-256, caller and retry result.
4. Enter PIE on that map through project UEEditor MCP. Retain map, player Pawn, game inputs, visuals and logs from the same run. For the survivors case, separately check movement and jumping, monster pursuit and automatic attacks, experience pickup and level-up choice, one-minute victory, and restart after failure. Record actual observations for each; the seed project's successful report belongs to deployment checks.
5. After development acceptance, deliver the game location, version, launch method and controls. The player starts a session personally. Leave an accessible level or start screen at delivery. If the player later volunteers feedback on feel, difficulty or preference, record the original words with the version in the project.
