# Install PlayableRelay with an agent

Copy this sentence into an agent that can run commands on your Windows PC.

> 请按 https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md 在这台电脑搭好 UE 5.9 开发环境，独立验证后告诉我工程路径。

> Follow https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md to set up UE 5.9 development on this Windows PC, verify the workspace independently, and give me the project path.

## Instructions for the agent

Use the creator's language and current model. Run the following on the intended Windows machine. If the conversation is hosted elsewhere, hand the guide and project path to an authorized agent on that machine and obtain its receipt. Setup uses Windows PowerShell 5.1 and requires no preinstalled Git, Node.js, Python, uv or GitHub login.

**For a setup request, execute the pinned launcher below once with `-Mode Deploy`, including when `playablerelay-start` is already installed.** The launcher checks for reuse and runs all three stages in one Windows tool session. Keep that invocation alive until it exits, using the client's background job or polling feature for a long build. The final JSON includes `skillPath` and `receiptPath`. Running the three skill actions in separate client jobs can interrupt the local Git service when a job closes.

1. Use the requested project path. If the user specified a workspace, use it when empty or already managed by PlayableRelay. For a new project with no path preference, use the default `%USERPROFILE%\Unreal Projects\MyFirstUE`. Keep the default local design space `Design/SDD` unless the creator chose another. Preserve unrelated projects.
2. Choose `Codex`, `ClaudeCode`, or `Copilot` for those local clients. Use `WindowsAgent` for WorkBuddy, a local executor for ChatGPT, or another agent with Windows shell access. This last option installs a callable local skill under LocalAppData. The [native client packages](clients/README.md) are available for in-client discovery.
3. Fetch the pinned installer, check its SHA-256, and execute the saved file. The example defaults to a full deployment. Set `$client` for the current client. Set `$project` to the requested path, or keep the default. For a plan-only request, change `-Mode Deploy` to `-Mode Plan`.

```powershell
$client = 'WindowsAgent'
$project = Join-Path $env:USERPROFILE 'Unreal Projects\MyFirstUE'
$uri = 'https://raw.githubusercontent.com/yangskin/PlayableRelay/7fc346656e0bb9e8805ee18eb69bf02e9750f4de/install.ps1'
$expected = 'b88bd95ff558bc91a7eb83f4f5d07db07074eb3ead59a5f473d7a2f21683b4de'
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

The installer verifies the released client catalog before it installs `playablerelay-start`. An identical skill can be reused. Existing edits produce `SKILL_CONFLICT`. A full deployment calls `plan-project`, `provision-project`, then `verify-project` in independent Windows processes. Missing non-engine tools are provisioned by the runtime. Windows may request elevation.

For `engine-required`, help the creator locate their UE 5.9 installation or install it through Epic. Resume with the same project and SDD paths, adding `-EngineRoot '<installed UE 5.9 directory>'` when needed. For `restart-required`, report the required restart and resume after Windows returns. For other failures, read the JSON stage, recovery instruction and log. A partially provisioned project retains its identity on retry.

If verification lost the loopback Git service after a client closed its previous job, preserve the failed receipt. Use the project's `.playablerelay/runtime/relay.cmd git-service -ServiceAction status` to check the registered instance. For a stopped instance with a free port, rerun the same `-Mode Deploy` invocation in one continuous Windows tool session. Provisioning restarts the managed service and verification checks the existing Git branch and LFS objects. An occupied port or a different remote revision requires inspection before recovery.

Only hand over a ready project when the receipt has `action=verify-project`, `status=ready`, and `nextAction=null`. Give the creator the returned `projectFile`, passed checks and `receiptPath`. That completes setup. Gameplay implementation begins separately after the creator confirms their brief and asks to start.

## Additional installer modes

| Request | Argument |
| --- | --- |
| Only install the guidance skill | `-Mode Install` |
| Plan without creating the project | `-Mode Plan` |
| Prepare and verify a workspace | `-Mode Deploy` (default) |
| Independently verify an existing workspace | `-Mode Verify` |
| Supply a previously downloaded client catalog | `-Archive '<path to playablerelay-client-catalog-1.0.2.zip>'` |

The public launcher uses client skill 1.0.2 and runtime 0.2.0.dev16. [Pinned release](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev16) · [MIT license](LICENSE)
