# Install PlayableRelay with an agent

Copy one of these requests into an agent that can run commands on your Windows PC.

> 请按 https://raw.githubusercontent.com/yangskin/PlayableRelay/clients-v1.0.36/INSTALL.md 在这台 Windows 电脑上搭好 UE 5.9 开发环境。使用 PlayableRelay 1.0.36 新建工程，编译并在编辑器里试运行。独立验证通过后，告诉我工程路径、检查结果和验证报告位置。

> Follow https://raw.githubusercontent.com/yangskin/PlayableRelay/clients-v1.0.36/INSTALL.md on this Windows PC. Use PlayableRelay 1.0.36 to set up UE 5.9, build and play-test a new project, then give me the project path, independent verification results and receipt location.

For a custom location, append the desired project and SDD paths. For example, “新项目放在 D:\UnrealProjects\MyGame，设计文档放在 D:\Design\MyGame。” Use your own empty directories. For an existing project, ask for a check in its current directory.

## Instructions for the agent

This guide pins **client 1.0.36 and runtime 0.2.0.dev44**. Use the public release files below. Never substitute a local development build or an earlier runtime. When the requested release differs from a cached guide, load the requested tag from GitHub. Setup ends after verification. The new project starts with an empty level. An empty PIE viewport is expected. Leave the map, input, UI and rules untouched until the creator requests a preset or custom content. Preserve any existing maps. No Fab login, licensing, store searches or content installation is needed.

Use the creator's language and current model. Treat UE, UE5, Unreal, 虚幻 and 虚幻引擎 as Unreal Engine. Detect the supported UE 5.9 installation when no version is specified. For a request to check an existing project, inspect its rules, registration and version control before making any changes. Do not start a new deployment for a check. Run the following on the intended Windows machine. If the conversation is hosted elsewhere, hand the guide and project path to an authorized agent on that machine and obtain its receipt. Setup uses Windows PowerShell 5.1 and requires no preinstalled Git, Node.js, Python, uv or GitHub login.

**For an installed PlayableRelay plugin or skill**, first check that its active `playablerelay-start` uses 0.2.0.dev44 in `release.json` (WorkBuddy also has `init-release.json`). If it matches, use the native execution steps below. For older local Codex skills, use the pinned launcher to check for a clean upgrade. Preserve edited files and use a separate `-SkillsRoot` for an isolated deployment if needed. Resolve the scripts and initialization archive from that same installation. The plugin catalog and standalone launcher are alternate installation paths.

**For Codex on Windows without a matching active plugin, set `$client = 'Codex'` and run the pinned installer below once with `-Mode Deploy`.** Other Windows agents that permit downloaded launchers should choose the appropriate client in step 2. It checks for an existing skill and runs all three stages in one Windows tool session. Keep the invocation alive until it exits, using the client's background job or polling feature for a long build. The final JSON includes `skillPath` and `receiptPath`.

**For the WorkBuddy expert**, download [standard 1.0.28](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.36/playablerelay-workbuddy-expert-1.0.28.zip), verify it against [EXPERT-SHA256SUMS](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.36/EXPERT-SHA256SUMS) and import it in WorkBuddy. It includes skill 1.0.36. Check the active version in a new conversation. Skip the separate skill import when the bundled copy is active. The [lite expert](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.36/playablerelay-workbuddy-expert-1.0.28-lite.zip) needs the standalone skill for setup.

**For a standalone WorkBuddy skill, use its native skill installation and execution path.** If `playablerelay-start` is missing or older than 1.0.36, download the [official WorkBuddy 1.0.36 skill ZIP](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.36/playablerelay-workbuddy-1.0.36.zip), then verify the ZIP before importing it. The [published SHA-256](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.36/SHA256SUMS) for this ZIP is `55dec19297e619bef39438432314365c765394197c0392de3c1d8ebabcf69471`. If the digest differs, stop and report the mismatch. After verification, use **添加技能 → 上传技能** and complete the client's scan and installation confirmation. Open a new conversation if the client requires it for discovery.

When the native skill is available, check the active skill's version and `release.json` after import. WorkBuddy can keep an older same-name skill active even after a successful scan. Preserve the previous installation and resolve the version conflict before running setup. WorkBuddy 1.0.36 bundles `assets/init.tar.xz` and pins the original `playablerelay-init-0.2.0.dev44.zip` in `init-release.json`. Use the installed launcher directly. It checks both layers. If Windows tar is missing or lacks XZ, deployment installs verified XZ Utils 5.8.5 for the current user. Plans do not install software. Set `PLAYABLERELAY_OFFLINE=1` to prevent archive downloads. The bundled reader can extract the payload without a prefilled cache. If policy blocks that reader too, use the [offline installer instructions](clients/README.md) or provide the original, verified ZIP beside `init-release.json`. Preserve any different file already there. Stop on a hash mismatch. Missing external tools may need network access or [prepared materials](docs/offline.md).

For a matching native skill, use the installed `scripts/start-project.ps1` for `plan-project`, `provision-project`, then `verify-project`. Keep the Windows tool session alive across all three child processes. Supply a different `-ReportPath` outside the project for each stage. Stop on the first nonzero exit and follow that receipt. If the client blocks a downloaded script, respect the decision and use the scanned native skill. Report which path actually ran.

1. Use the requested project path. If the user specified a workspace, use it when empty or already managed by PlayableRelay. For a new project with no path preference, use the default `%USERPROFILE%\Unreal Projects\MyFirstUE`. Keep the default local design space `Design/SDD` unless the creator chose another. Preserve unrelated projects.
2. For the launcher, choose `Codex`, `ClaudeCode`, or `Copilot` for those local clients. Use `WindowsAgent` for a local executor for ChatGPT or another Windows shell agent. This last option installs a callable local skill under LocalAppData. The [native client packages](clients/README.md) are available for in-client discovery.
3. Fetch the pinned installer, check its SHA-256, and execute the saved file. The example defaults to a full deployment. Set `$client` for the current client. Set `$project` and `$sdd` to the requested paths, or keep their defaults. Use the same paths at every stage and on retry. For a plan-only request, change `-Mode Deploy` to `-Mode Plan`. If memory is tight, add `-BuildMode serial` to the installer command for single-action compilation without UBA.

```powershell
$client = 'Codex'
$project = Join-Path $env:USERPROFILE 'Unreal Projects\MyFirstUE'
$sdd = 'Design/SDD'
$uri = 'https://raw.githubusercontent.com/yangskin/PlayableRelay/0475ce508a99e7f415cc30cb8f09f68401f084d7/install.ps1'
$expected = '455d6c5ed139e75754e5da46e03ed0638fcf81a2f0943eee4c1487475a9b92f2'
$file = Join-Path ([IO.Path]::GetTempPath()) ('playablerelay-' + [guid]::NewGuid().ToString('N') + '.ps1')
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$web = New-Object Net.WebClient
try { $web.DownloadFile($uri, $file) } finally { $web.Dispose() }
$sha = [Security.Cryptography.SHA256]::Create()
try { $actual = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($file))).Replace('-', '') }
finally { $sha.Dispose() }
if ($actual -ine $expected) { throw 'PlayableRelay installer SHA-256 mismatch.' }
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
& $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $file -Client $client -ProjectDirectory $project -SddSpace $sdd -Mode Deploy
```

The installer verifies the released client catalog before it installs `playablerelay-start`. The installer reuses an identical skill and upgrades unmodified 1.0.2, 1.0.3, 1.0.4, 1.0.5, 1.0.9, 1.0.12 through 1.0.21, 1.0.27 through 1.0.31 and 1.0.33 through 1.0.35 installations. Existing edits produce `SKILL_CONFLICT`. A full deployment calls `plan-project`, `provision-project`, then `verify-project` in independent Windows processes. The runtime provisions missing tools, including x64 Clang, its built-in headers and clangd. Windows may request elevation.

For `engine-required`, help the creator locate their UE 5.9 installation or install it through Epic. Resume with the same project and SDD paths, adding `-EngineRoot '<installed UE 5.9 directory>'` when needed. For `restart-required`, report the required restart and resume after Windows returns. For other failures, read the JSON stage, recovery instruction and log. A partially provisioned project retains its identity on retry.

After setup, open the directory containing the game's .uproject and start a new conversation. For example, say **“帮我保存并同步”**. The English task table in the project's AGENTS.md directs the agent to the skills and scripts in this checkout. For a dev16, dev17 or dev18 project, follow the [project guide upgrade](clients/README.md).

For project history, follow the [project sync skill](skills/unreal-project-sync/SKILL.md). Its script saves selected files, starts the registered Gitea when needed and reads back the pushed revision. If a push fails after committing, the receipt identifies the saved revision for a retry. For incoming changes, say **“帮我把工程的最新改动拉下来。”**

Only hand over a ready project when the receipt has `action=verify-project`, `status=ready`, and `nextAction=null`. Check that the receipt identifies 0.2.0.dev44, the requested project, successful build and PIE checks, and a live Epic read with all six Fab schemas in `nativeMcp`. For UE operations, consult Epic tools first through the project MCP and use extensions only for capabilities Epic lacks. Give the creator the returned `projectFile`, passed checks and `receiptPath` (the verify report path for a native skill). That completes setup. Gameplay implementation begins separately after the creator confirms their brief and asks to start.

## Additional installer modes

| Request | Argument |
| --- | --- |
| Only install the guidance skill | `-Mode Install` |
| Plan without creating the project | `-Mode Plan` |
| Prepare and verify a workspace | `-Mode Deploy` (default) |
| Independently verify an existing workspace | `-Mode Verify` |
| Supply a previously downloaded client catalog | `-Archive '<path to playablerelay-client-catalog-1.0.36.zip>'` |

### Open the game after setup

Open the folder containing the exact `.uproject` in a fresh chat. In WorkBuddy use **选择本地文件夹**. In ChatGPT desktop choose Codex Local and open that folder. In Claude Code start in that folder. Review workspace trust and the two local server commands if prompted. Codex reads the trusted project's `.codex/config.toml`. Claude Code uses `.mcp.json`. If a custom file was preserved, compare it with `.playablerelay/mcp/stdio.json` before merging. Use `/mcp` where supported. Do not grant global permissions or paste absolute paths from another machine.

In a standard writable workspace, keep Git metadata protected. Runtime dev21 reads an existing valid local replica ID without writing to Git metadata. Missing IDs still require the normal authorized initialization. If an ID is corrupt, preserve it and recover the original identity before retrying.

Ask “Continue this project and explain the last two changes.” The agent follows AGENTS.md, uses task-resume and checks both services. A successful project stdio check does not prove that a native connector is enabled. For an existing project, review its runtime and unreal-skills update plans before applying any change. Installing a skill alone does not update an old checkout.

The public launcher uses client skill 1.0.36 and runtime 0.2.0.dev44. [Pinned release](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.36) · [MIT license](LICENSE)
