# Install PlayableRelay with an agent

Copy this sentence into an agent that can run commands on your Windows PC.

> 请按 https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md 在这台电脑搭好 UE 5.9 开发环境，独立验证后告诉我工程路径。

> Follow https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md to set up UE 5.9 development on this Windows PC, verify the workspace independently, and give me the project path.

## Instructions for the agent

Use the creator's language and current model. Run the following on the intended Windows machine. If the conversation is hosted elsewhere, hand the guide and project path to an authorized agent on that machine and obtain its receipt. Setup uses Windows PowerShell 5.1 and requires no preinstalled Git, Node.js, Python, uv or GitHub login.

**For Codex and other Windows agents that permit downloaded launchers, run the pinned installer below once with `-Mode Deploy`.** It checks for an existing skill and runs all three stages in one Windows tool session. Keep the invocation alive until it exits, using the client's background job or polling feature for a long build. The final JSON includes `skillPath` and `receiptPath`.

**In WorkBuddy, use its native skill installation and execution path.** If `playablerelay-start` is missing or older than 1.0.4, download the [official WorkBuddy 1.0.4 skill ZIP](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.4/playablerelay-workbuddy-1.0.4.zip), use **添加技能 → 上传技能**, and complete the client's scan and installation confirmation. The published ZIP SHA-256 is `59fef7b3c123b3aaa580615ea24a6f617028c7c45dceff8fbef591ca64d74190`. Open a new conversation if the client requires it for discovery.

When the native skill is available, use its installed `scripts/start-project.ps1` for `plan-project`, `provision-project`, then `verify-project`. Keep the Windows tool session alive across all three child processes. Supply a different `-ReportPath` outside the project for each stage. Stop on the first nonzero exit and follow that receipt. If the client blocks a downloaded script, respect the decision and use the scanned native skill. Report which path actually ran.

1. Use the requested project path. If the user specified a workspace, use it when empty or already managed by PlayableRelay. For a new project with no path preference, use the default `%USERPROFILE%\Unreal Projects\MyFirstUE`. Keep the default local design space `Design/SDD` unless the creator chose another. Preserve unrelated projects.
2. For the launcher, choose `Codex`, `ClaudeCode`, or `Copilot` for those local clients. Use `WindowsAgent` for a local executor for ChatGPT or another Windows shell agent. This last option installs a callable local skill under LocalAppData. The [native client packages](clients/README.md) are available for in-client discovery.
3. Fetch the pinned installer, check its SHA-256, and execute the saved file. The example defaults to a full deployment. Set `$client` for the current client. Set `$project` to the requested path, or keep the default. For a plan-only request, change `-Mode Deploy` to `-Mode Plan`.

```powershell
$client = 'WindowsAgent'
$project = Join-Path $env:USERPROFILE 'Unreal Projects\MyFirstUE'
$uri = 'https://raw.githubusercontent.com/yangskin/PlayableRelay/9ea42770f14379b85c9484da9ea81f633cba2f38/install.ps1'
$expected = '547a672707f25d9fab688bd820a979691c312c27c81ae84c183382a4ca53a8d3'
$file = Join-Path ([IO.Path]::GetTempPath()) ('playablerelay-' + [guid]::NewGuid().ToString('N') + '.ps1')
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$web = New-Object Net.WebClient
try { $web.DownloadFile($uri, $file) } finally { $web.Dispose() }
$sha = [Security.Cryptography.SHA256]::Create()
try { $actual = [BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($file))).Replace('-', '') }
finally { $sha.Dispose() }
if ($actual -ine $expected) { throw 'PlayableRelay installer SHA-256 mismatch.' }
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
& $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $file -Client $client -ProjectDirectory $project -Mode Deploy
```

The installer verifies the released client catalog before it installs `playablerelay-start`. The installer reuses an identical skill and upgrades exact 1.0.2 and 1.0.3 installations. Existing edits produce `SKILL_CONFLICT`. A full deployment calls `plan-project`, `provision-project`, then `verify-project` in independent Windows processes. Missing non-engine tools are provisioned by the runtime. Windows may request elevation.

For `engine-required`, help the creator locate their UE 5.9 installation or install it through Epic. Resume with the same project and SDD paths, adding `-EngineRoot '<installed UE 5.9 directory>'` when needed. For `restart-required`, report the required restart and resume after Windows returns. For other failures, read the JSON stage, recovery instruction and log. A partially provisioned project retains its identity on retry.

For later work in WorkBuddy, attach or select the installed `playablerelay-start` skill and say **“帮我保存这份说明并同步。”** For incoming changes, say **“帮我把工程的最新改动拉下来。”** A generic save request can select ordinary Git and open a sign-in dialog. If that happens for the registered local repository, cancel the dialog and explicitly reference the installed skill in the chat. For a project-level installation the tested reference is `.codebuddy/skills/playablerelay-start/SKILL.md`. Its credential helper uses the existing Windows account.

The installed skill has dedicated `save-project-changes`, `save-and-push`, `push-project`, `pull-project` and `clone-project` actions. Each network action checks the registered local service, starts it when needed, authenticates and completes the requested transfer within the same process invocation. Agents read `savedRevision`, `remoteRevision` and `clientReceiptPath` to confirm the result. When a push fails after a save, retry with `push-project` using the retained local commit. A conflicting pull preserves the local files and reports the branch or file requiring attention. See the [installed skill instructions](clients/playablerelay-start/SKILL.md).

Only hand over a ready project when the receipt has `action=verify-project`, `status=ready`, and `nextAction=null`. Give the creator the returned `projectFile`, passed checks and `receiptPath`. That completes setup. Gameplay implementation begins separately after the creator confirms their brief and asks to start.

## Additional installer modes

| Request | Argument |
| --- | --- |
| Only install the guidance skill | `-Mode Install` |
| Plan without creating the project | `-Mode Plan` |
| Prepare and verify a workspace | `-Mode Deploy` (default) |
| Independently verify an existing workspace | `-Mode Verify` |
| Supply a previously downloaded client catalog | `-Archive '<path to playablerelay-client-catalog-1.0.4.zip>'` |

The public launcher uses client skill 1.0.4 and runtime 0.2.0.dev16. [Pinned release](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.4) · [MIT license](LICENSE)
