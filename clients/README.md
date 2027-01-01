# Install PlayableRelay in an agent client

For a conversation-first installation on Windows, give the agent the [public installation guide](../INSTALL.md). It installs the released skill and runs the independent project verification. Download the [published client files and checksums](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.45) for a native import. Use the [publisher guide](marketplace.md) for marketplace submission. The WorkBuddy upload and download are identical.

WorkBuddy **虚幻游戏开发 1.0.45** and the other 1.0.45 clients bundle the Windows initialization release **0.2.0.dev51**. Install one skill, open a new conversation in an empty Windows workspace and send the [README setup request](../README.md#quick-start-in-english). A plan-only request stops before installation. New workspaces start on an empty level. The editor-only PIE check adds no sample gameplay or interface. Use a built-in level preset or custom scene only when requested.

Routine development, verification and sync use focused checks or editor playtests. Only create a standalone game package on explicit request.

The project includes [model editing and import](../skills/unreal-model-generation/SKILL.md). Blender is optional for setup. The new import workflow handles opaque, single-material static meshes. For an older project, review upgrades for the project MCP runtime, `unreal-skills` and `asset-reimport` together. Installing the client alone does not upgrade a project.

After deployment, open the folder containing the game's `.uproject`. Its [English task table](../seed/AGENTS.md) links to the skills and scripts that travel with the game in Git. In WorkBuddy, for example, a creator can open a new conversation there and say *帮我保存并同步*. A local script uses the registered private repository and returns the revision it read back. Claude Code and WorkBuddy receive root instruction files pointing to AGENTS.md. The Copilot instruction file links to the same table. Hosted chat needs a Windows executor with access to this checkout.

New projects link [asset naming and organization](../skills/unreal-asset-naming/SKILL.md) from AGENTS.md before asset changes. Preserve custom guidance and merge the link manually if needed.

For a dev16, dev17 or dev18 project, use the verified dev21 runtime's `relay.cmd plan-update -Project "<game.uproject>" -Capability unreal-skills`. Review the plan before running `update` with the same arguments. This installs the naming skill and updates stock navigation. For a customized AGENTS.md, keep the team's rules and add a link to `.agents/skills/unreal-asset-naming/SKILL.md` before any asset changes. Keep the existing asset index. Review `asset-reimport` separately to update its import guidance.

| Client | File (client ZIPs in `dist/clients/`) | Install |
| --- | --- | --- |
| WorkBuddy expert | [Standard 1.0.37](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.45/playablerelay-workbuddy-expert-1.0.37.zip) | [Import the expert](../README.md#workbuddy-本地专家). Skill 1.0.45 is included. |
| WorkBuddy standalone skill | [playablerelay-workbuddy-1.0.45.zip](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.45/playablerelay-workbuddy-1.0.45.zip) | In 技能 → 添加技能 → 上传技能, select the ZIP. Finish the scan and installation, check 我的技能 and open a new conversation. |
| Claude | [playablerelay-claude-skill-1.0.45.zip](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.45/playablerelay-claude-skill-1.0.45.zip) | In Customize → Skills, upload the ZIP containing the skill folder and enable it. Cloud code execution and Skills must be available in that workspace. |
| Codex and Claude Code | [playablerelay-client-catalog-1.0.45.zip](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.45/playablerelay-client-catalog-1.0.45.zip) | Extract into a dedicated directory that will remain available. Use the native marketplace commands below. |
| ChatGPT | [playablerelay-chatgpt-plugin-1.0.45.zip](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.45/playablerelay-chatgpt-plugin-1.0.45.zip) | Upload the intact plugin ZIP in a workspace with plugin-upload permission, then install it in that workspace. The archive has a root `plugin.json` and a single onboarding skill. |

For a local Codex or Claude Code user, the agent can run the appropriate pair.

```powershell
codex plugin marketplace add "C:\AgentTools\PlayableRelayCatalog"
codex plugin add playablerelay@playablerelay-clients
```

```powershell
claude plugin marketplace add "C:\AgentTools\PlayableRelayCatalog"
claude plugin install playablerelay@playablerelay-clients
```

On a Windows-capable client, the installed skill runs one named operation at a time. A chat-only session sends a small JSON request to a Windows agent authorized by the creator and waits for that machine's receipt. The Windows agent binds the project and SDD paths locally. Remote execution requires an available executor and a way to return the receipt.

1. **Plan** the environment. A `planned` receipt lists the work and leaves the project directory untouched.
2. **Prepare and verify** the environment. The local runtime provisions missing non-engine tools. If UE is missing, guide the creator through their authorized UE 5.9 installation. A successful `verify-project` receipt returns `ready`. Each invocation starts from the pinned ZIP so files generated during compilation or Python imports cannot affect the following invocation.
3. **Hand over the verified workspace.** When independent verification returns `ready` and `nextAction: null`, give the creator the exact `.uproject` path, the checks that passed and the receipt location. End the setup conversation there.

For development use the installed project's instructions. Current source treats design notes as reminders and handles changes without waiting for a second request. In a fresh local chat open the exact project directory and follow AGENTS.md. Review project trust and approve only the intended services when prompted. Codex uses .codex/config.toml and Claude Code uses .mcp.json. A preserved custom file can be reconciled with .playablerelay/mcp/stdio.json. WorkBuddy can use the authorized project command. Verify task-begin or task-resume before edits and task-record at verified outcomes. Continue authorized work across saves and builds. Local stdio success does not verify native client registration.

In the deployed project folder, ask **“帮我保存并同步”**, **“帮我拉取最新版本”** or **“把本机私有仓库里的工程完整还原到另一个新目录，保留原件”**. The project handles local Git identity, service startup, private repository credentials and Git LFS transfers. Each operation returns a JSON receipt at `clientReceiptPath`. [WorkBuddy deployment and restore test](../docs/validation/workbuddy-readme-105.md)

## Prepare a marketplace submission

Use the [publisher guide](marketplace.md) to choose the correct archive, check the publishing identity and run the marketplace-specific tests. The [listing source](marketplace.json) supplies both languages and the OpenAI directory details. The commands below reproduce the published client downloads.

[WorkBuddy publisher specification](https://open.workbuddy.cn/docs/skill) · [WorkBuddy onboarding](https://open.workbuddy.cn/docs/onboarding) · [Claude custom skills](https://support.claude.com/en/articles/12512180-use-skills-in-claude) · [ChatGPT plugin controls](https://learn.chatgpt.com/docs/enterprise/apps-and-connectors) · [OpenAI plugin packages](https://developers.openai.com/plugins/deploy/submission)

## Build and verify

This release uses client 1.0.45, standard expert 1.0.37 and runtime 0.2.0.dev51. Design notes are reminders only. For existing workspaces check both the project runtime and project skills so the task API and guidance agree. This release includes the [Unreal audio skill](../skills/unreal-audio-generation/SKILL.md). For an existing project, run the released runtime's `relay.cmd plan-update -Project "<game.uproject>" -Capability unreal-skills` and review the plan before applying `update`. In a customized project guide, preserve the team's instructions and add the audio entry manually. Each local user can run `init` in the installed skill to configure their own audio provider keys.

On Windows use uv 0.13.10 and its managed Python 3.15.2 for client and expert ZIPs. Different DEFLATE implementations change the archive checksum even when all extracted files match. This build pin is independent of the installed tool and editor interpreters.

The packaging input is the exact init ZIP named in [release.json](playablerelay-start/release.json). Place it in `dist/skills/` or supply `--init-archive FILE`. The builder verifies the pinned SHA-256 before writing client ZIPs and `SHA256SUMS`. Each downloadable client package includes that ZIP.

In the 1.0.45 WorkBuddy build, a missing or incompatible Windows tar triggers portable [XZ Utils](https://tukaani.org/xz/) setup during `provision-project` or an authorized `agent-setup`. The launcher checks the official Windows ZIP and the x64 executable against separate SHA-256 pins. It stores only `xz.exe` in `%LOCALAPPDATA%/PlayableRelay/runtimes/xz-5.8.5` and rechecks the executable on reuse. System tar and PATH stay unchanged. Plans and verification never install XZ.

For offline installation, put `xz-5.8.5-windows.zip` in the installer directory and run `scripts/install-xz.ps1 -Offline -InstallerDirectory <directory>` from the imported skill. Without a usable XZ executable, the bundled reader handles this skill's single-member archive using Windows PowerShell 5.1. If policy blocks Add-Type too, provide the original init ZIP beside `init-release.json` or under `%LOCALAPPDATA%/PlayableRelay/downloads/`. Set `PLAYABLERELAY_OFFLINE=1` to prevent archive downloads. Every path checks the outer digest and original ZIP before running the initialization scripts.

```powershell
uv run --locked --managed-python --python 3.15.2 python tools/package_client_skills.py
uv run --locked --managed-python --python 3.15.2 python tests/client_skills.py --codex codex --claude claude
```

The CLI flags are optional. Supply actual executable paths when the tools are installed outside PATH. The test uses temporary client profiles and a fresh independent workspace.

[Project discovery and sync acceptance](../docs/validation/workbuddy-project-sync.md#dev17-project-directory-discovery) · [Earlier client acceptance](../docs/validation/native-clients.md)
