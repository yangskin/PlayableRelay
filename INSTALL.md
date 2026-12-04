# Install PlayableRelay with an agent

Copy this sentence into an agent that can run commands on your Windows PC.

> 请按 https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md 在这台电脑搭好 UE 5.9 开发环境，独立验证后告诉我工程路径。

> Follow https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md to set up UE 5.9 development on this Windows PC, verify the workspace independently, and give me the project path.

## Instructions for the agent

Use the creator's language and current model. Run the following on the intended Windows machine. If the conversation is hosted elsewhere, hand the guide and project path to an authorized agent on that machine and obtain its receipt. Setup uses Windows PowerShell 5.1 and requires no preinstalled Git, Node.js, Python, uv or GitHub login.

**For Codex and other Windows agents that permit downloaded launchers, run the pinned installer below once with `-Mode Deploy`.** It checks for an existing skill and runs all three stages in one Windows tool session. Keep the invocation alive until it exits, using the client's background job or polling feature for a long build. The final JSON includes `skillPath` and `receiptPath`.

**In WorkBuddy, use its native skill installation and execution path.** If `playablerelay-start` is missing or older than 1.0.3, download the [official WorkBuddy 1.0.3 skill ZIP](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.3/playablerelay-workbuddy-1.0.3.zip), use **添加技能 → 上传技能**, and complete the client's scan and installation confirmation. The published ZIP SHA-256 is `32802dc788aa8ea5c71958f3c3f0f3d0a41c7517ded20933c14ef345457a397e`. Open a new conversation if the client requires it for discovery.

When the native skill is available, use its installed `scripts/start-project.ps1` for `plan-project`, `provision-project`, then `verify-project`. Keep the Windows tool session alive across all three child processes. Supply a different `-ReportPath` outside the project for each stage. Stop on the first nonzero exit and follow that receipt. If the client blocks a downloaded script, respect the decision and use the scanned native skill. Report which path actually ran.

1. Use the requested project path. If the user specified a workspace, use it when empty or already managed by PlayableRelay. For a new project with no path preference, use the default `%USERPROFILE%\Unreal Projects\MyFirstUE`. Keep the default local design space `Design/SDD` unless the creator chose another. Preserve unrelated projects.
2. For the launcher, choose `Codex`, `ClaudeCode`, or `Copilot` for those local clients. Use `WindowsAgent` for a local executor for ChatGPT or another Windows shell agent. This last option installs a callable local skill under LocalAppData. The [native client packages](clients/README.md) are available for in-client discovery.
3. Fetch the pinned installer, check its SHA-256, and execute the saved file. The example defaults to a full deployment. Set `$client` for the current client. Set `$project` to the requested path, or keep the default. For a plan-only request, change `-Mode Deploy` to `-Mode Plan`.

```powershell
$client = 'WindowsAgent'
$project = Join-Path $env:USERPROFILE 'Unreal Projects\MyFirstUE'
$uri = 'https://raw.githubusercontent.com/yangskin/PlayableRelay/10420cfe32bed2c1a13d2864b9e7dd60fa310fdc/install.ps1'
$expected = '756f16342dc713f06e4151d42c7040842f6345083e8b31e436472b9fdad7e402'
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

The installer verifies the released client catalog before it installs `playablerelay-start`. The installer reuses an identical skill and upgrades an exact 1.0.2 installation. Existing edits produce `SKILL_CONFLICT`. A full deployment calls `plan-project`, `provision-project`, then `verify-project` in independent Windows processes. Missing non-engine tools are provisioned by the runtime. Windows may request elevation.

For `engine-required`, help the creator locate their UE 5.9 installation or install it through Epic. Resume with the same project and SDD paths, adding `-EngineRoot '<installed UE 5.9 directory>'` when needed. For `restart-required`, report the required restart and resume after Windows returns. For other failures, read the JSON stage, recovery instruction and log. A partially provisioned project retains its identity on retry.

When local Git hosting stops, the installed skill restarts the registered instance and continues verification. Agents can inspect `gitServiceRecovery.outcome` in the receipt. For later fetch, pull or push requests, call the installed skill's `start-project.ps1 -Action ensure-git-service -ProjectDirectory <project>` before Git in the same Windows tool call. Continue on `status=available`. If a different program owns the port, storage is missing, or project and remote disagree, use the returned code, recovery instruction and log. Keep the original repository and any unpublished work.

Only hand over a ready project when the receipt has `action=verify-project`, `status=ready`, and `nextAction=null`. Give the creator the returned `projectFile`, passed checks and `receiptPath`. That completes setup. Gameplay implementation begins separately after the creator confirms their brief and asks to start.

## Additional installer modes

| Request | Argument |
| --- | --- |
| Only install the guidance skill | `-Mode Install` |
| Plan without creating the project | `-Mode Plan` |
| Prepare and verify a workspace | `-Mode Deploy` (default) |
| Independently verify an existing workspace | `-Mode Verify` |
| Supply a previously downloaded client catalog | `-Archive '<path to playablerelay-client-catalog-1.0.3.zip>'` |

The public launcher uses client skill 1.0.3 and runtime 0.2.0.dev16. [Pinned release](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.3) · [MIT license](LICENSE)
