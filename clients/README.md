# Install PlayableRelay in an agent client

For a conversation-first installation on Windows, give the agent the [public installation guide](../INSTALL.md). It installs the released skill and runs the independent project verification. Use the client imports below for native marketplace installation or manual ZIP distribution.

Client release **1.0.4** bundles the Windows initialization release **0.2.0.dev16**. The creator installs one skill, opens a new conversation and chooses an empty Windows project directory and a place for design documents. A first prompt can be *I am new to Unreal. Help me plan the development environment for this workspace. Keep the design documents in Design/SDD.*

The **1.0.5 candidate** bundles **0.2.0.dev17** for local installation from its ZIP. After deployment, open the folder containing the game's `.uproject`. Its [English task table](../seed/AGENTS.md) links to the skills and scripts that travel with the game in Git. In WorkBuddy, for example, a creator can open a new conversation there and say *帮我保存并同步*. A local script uses the registered private repository and returns the revision it read back. Claude Code and WorkBuddy receive root instruction files pointing to AGENTS.md. The Copilot instruction file links to the same table. Hosted chat needs a Windows executor with access to this checkout.

For a previously provisioned dev16 project, use the verified candidate runtime's `relay.cmd plan-update -Project "<game.uproject>" -Capability unreal-skills`, then `update` with the same arguments. This installs the project sync entry alongside the existing project runtime. The updater recognizes the stock dev16 guide and preserves team-authored instruction files. When a team already maintains its own root guide, it can link the [project sync skill](../skills/unreal-project-sync/SKILL.md) at `.agents/skills/unreal-project-sync/SKILL.md`.

| Client | File in `dist/clients/` | Install |
| --- | --- | --- |
| WorkBuddy | `playablerelay-workbuddy-1.0.4.zip` | Open 专家·技能·连接器 → 技能 → 添加技能 → 上传技能. Select the ZIP, let the native scan finish, then complete installation. Check 我的技能 and open a new conversation. |
| Claude | `playablerelay-claude-skill-1.0.4.zip` | In Customize → Skills, upload the ZIP containing the skill folder and enable it. Cloud code execution and Skills must be available in that workspace. |
| Codex and Claude Code | `playablerelay-client-catalog-1.0.4.zip` | Extract into a dedicated directory that will remain available. Use the native marketplace commands below. |
| ChatGPT | `playablerelay-chatgpt-plugin-1.0.4.zip` | Upload the intact plugin ZIP in a workspace with plugin-upload permission, then install it in that workspace. The archive has a root `plugin.json` and a single onboarding skill. |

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

If the creator later requests game development, the deployed project uses its own rules for a confirmed brief and permission to implement. Its Memory and UEEditor MCP configuration is already available.

In an existing project, the creator can ask to save specific files and sync, get the latest changes, or make another local copy. In WorkBuddy, start with **“用当前工作区的 PlayableRelay 技能保存这份说明并同步。”** If WorkBuddy picks ordinary Git, select the installed `playablerelay-start` skill or mention its `SKILL.md` in the chat and repeat the task. The skill handles local Git identity, service startup, private repository credentials and Git LFS transfers. The agent can find each operation's JSON receipt at `clientReceiptPath`.

## Prepare the WorkBuddy marketplace submission

Use the WorkBuddy ZIP from the table. Its single skill folder contains English instructions, a Chinese and English listing name, descriptions and example prompts, the version and the publisher label `PlayableRelay`. Match that label to the publishing identity registered in the WorkBuddy Open Platform. Personal import and publisher submission are separate operations. Submit from the publisher account and keep the platform review receipt with that version's checksum. For an existing local installation, inspect the installed version before retrying a duplicate-name import. Preserve the previous skill until ownership is established.

[WorkBuddy publisher specification](https://open.workbuddy.cn/docs/skill) · [WorkBuddy onboarding](https://open.workbuddy.cn/docs/onboarding) · [Claude custom skills](https://support.claude.com/en/articles/12512180-use-skills-in-claude) · [ChatGPT plugin controls](https://learn.chatgpt.com/docs/enterprise/apps-and-connectors) · [OpenAI plugin packages](https://developers.openai.com/plugins/deploy/submission)

## Build and verify

The packaging input is the exact init ZIP from the [public dev16 release](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev16). Place it in `dist/skills/` or supply `--init-archive FILE`. The builder verifies the pinned SHA-256 before writing client ZIPs and `SHA256SUMS`. Each downloadable client package includes that ZIP, so users can plan without GitHub credentials, Git, Python or uv. Provisioning uses the normal dependency sources and Windows permissions.

```powershell
uv run --locked python tools/package_client_skills.py
uv run --locked python tests/client_skills.py --codex codex --claude claude
```

The CLI flags are optional. Supply actual executable paths when the tools are installed outside PATH. The test uses temporary client profiles and a fresh independent workspace.

[Current scaffold acceptance](../docs/validation/scaffold-dev16.md) · [Earlier client acceptance](../docs/validation/native-clients.md)
