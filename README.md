# PlayableRelay

PlayableRelay is distributed under the [MIT License](LICENSE). Unreal Engine and third-party tools obtained during setup retain their own licenses.

PlayableRelay sets up a neutral Windows Unreal Engine 5.9 workspace through your agent and verifies it with a build and an editor play session.

## 最简单的部署方法

在要开发游戏的 Windows 电脑上打开 **Codex**，允许它在本机运行命令，然后把下面这句话发给它。Agent 会下载已发布的脚手架，自动准备 Git、Git LFS、本地 Gitea、uv、Python 和 C++ 编译工具。

> 请按 https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md 在这台电脑搭好 UE 5.9 开发环境，独立验证后告诉我工程路径。

**用 WorkBuddy 首次部署**时，先下载技能 ZIP，在「技能 → 添加技能 → 上传技能」中选择原 ZIP，按提示完成扫描和安装。然后打开新对话，发送上面同一句话。[下载 WorkBuddy 技能 ZIP](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.5/playablerelay-workbuddy-1.0.5.zip)

如果电脑还没有 UE 5.9，按 agent 提示通过 Epic Games Launcher 安装引擎，再在原对话说「已装好，请继续部署并验证」。看到 `ready` 和工程路径就完成了。打开 **`.uproject` 所在目录**即可继续用对话操作，例如「帮我保存并同步」。默认工程目录是 `%USERPROFILE%\Unreal Projects\MyFirstUE`。

## Quick start in English

Send this to an agent with permission to run commands on the target Windows PC. For a first WorkBuddy installation, import the native skill ZIP linked above, then send the same request.

> Follow https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md to set up UE 5.9 development on this Windows PC, verify it, and give me the project path.

[Agent installation guide](INSTALL.md) · [Native client imports](clients/README.md) · [Public release downloads](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.5)

A capable low- or mid-tier model, such as a Terra-equivalent model, is preferred. A chat-only ChatGPT session needs an authorized Windows executor for local setup and verification.

1. Choose the project directory and SDD space. The agent calls `plan-project`, `provision-project`, then `verify-project` with consistent `-ProjectDirectory` and `-SddSpace`. Prepare and verify the neutral environment first. Windows PowerShell 5.1 can start without system Git, Python or uv. Reuse installed dependencies; follow the actual report for missing tools, Windows authorization and restarts.
2. Install UE 5.9 through the creator's authorized Epic Games installation if needed. Environment setup may proceed during installation. Confirm the target engine's `Build.version`, editor and build tools; resume with the same inputs and `-EngineRoot` if required. A planned or partially provisioned project is not a verified one.
3. When independent verification returns `ready`, give the creator the project directory, .uproject path and verified checks. Open that directory for later work. The agent can use the project's English task table, skills and scripts when the creator asks **“帮我保存并同步”**.

For a separate request to implement gameplay, write or coauthor at least one page with the creator in `Design/GameBrief.md`. Review the vision, player actions, scope and acceptance expectations. The agent calls `review-brief -ProjectDirectory <project>` and presents the exact SHA-256. On the creator's explicit confirmation of that exact brief, call `confirm-brief -ProjectDirectory <project> -BriefSha256 <SHA-256> -CreatorStatement <confirmation>`. Only after the creator explicitly says to begin, call `start-implementation -ProjectDirectory <project> -BriefSha256 <same SHA-256> -CreatorStatement <begin statement>`. Re-review and reconfirm if the file changes.
After that separate approval, develop the game. The agent handles automated validation and delivers a playable build, launch instructions and controls; the player plays personally. Record voluntary player feedback with its version in the player's intended meaning. Drawbridge and snake examples are maintenance fixtures, used only with `-ValidationFixture`, not a substitute for the creator's brief.

UE operations discover schema and invoke named actions through the project's native UEEditor MCP stdio channel. Shell commands for UE are client aliases for this channel; report missing or unavailable actions rather than bypassing it. Git, offline environment and Memory use their own entry points. Project Memory uses a local identity with LLM disabled by default; remote task synchronization requires a connected Memory Hub. [Project API](docs/project-api.md) · [Task memory](docs/task-memory.md) · [Lisp SOP](docs/lisp-sop.md)

## Environment, existing projects and recovery

The full environment-only entry point is `relay.cmd agent-setup`, with `-PlanOnly` for a plan. `relay.cmd verify`, `doctor`, and `probe` check the package, dependencies and C++ toolchain. Resume after a restart with the original command. Use `-Offline -InstallerDirectory "<directory>"` with prepared materials. `prepare-offline` gathers locked installers; a Microsoft VS layout is also needed for offline C++ installation. `tool-python` provides a locked standalone interpreter. [Git tools](docs/git-tools.md) · [C++ toolchain](docs/engine.md) · [Offline guide](docs/offline.md) · [Local Gitea](docs/gitea.md)

For an existing project use `relay.cmd inspect -Project "<project.uproject>"` to examine existing rules, assets, plugins and repository ownership before `attach`. Preserve the team's existing rules and version-control workflow. Use `history`, `save`, `restore` and `handoff` with `-Project` for version history and continuation. Save editor changes first, recover only the intended files or values, and confirm whole-project recovery scope. Use `plan-update`, `update` and `rollback` to maintain installed capabilities. [Deployment Skill](skills/playablerelay-deploy/SKILL.md)

Saved level objects can be queried using `relay.cmd find-object` and the project's naming conventions. Multiple matches must be presented with their instance paths. [Development workflow](docs/unreal-workflows.md) · [Visual evidence](docs/visual-evidence.md)

For agent-driven environment removal, use Windows PowerShell 5.1 and ask the agent to run `plan-remove-environment` with either `-Scope Project -ProjectDirectory <directory>` or `-Scope UserTools`. Review the managed targets and byte counts, then explicitly decide whether to remove them. Only after that decision run `remove-environment` with the same scope and `-PlanSha256 <planSha256>` from the reviewed plan. Preserve project source and history, private Gitea, Memory, UE and shared installers; report retained and blocked items. Verify removal in clean tests. Remote WorkBuddy removal follows local acceptance.

The lightweight [bootstrap Skill](skills/playablerelay-bootstrap/SKILL.md) can acquire the pinned initialization ZIP from GitHub, an HTTPS mirror or an offline file. The [development plan](docs/development-plan.md) tracks the workflow and its acceptance evidence.

For a dedicated C++ toolchain installed by this release, review `plan-remove-build-tools`. An eligible plan identifies one Microsoft Build Tools installation. After the creator accepts the impact on other projects, run `remove-build-tools -PlanSha256 <digest> -AcceptSharedImpact`. Windows may ask for elevation. [Removal scope and recovery](docs/environment-removal.md)

## Maintaining and validating the repository

Read [AGENTS.md](AGENTS.md), the [phase-one acceptance record](docs/phase-one.md), relevant project API and current CI workflows before changing implementation. Build the release with `uv run --locked python tools/package.py` after retrieving Git LFS assets. Use the candidate ZIP in the relevant `tests/environment.ps1`, `tests/history.ps1`, `tests/handoff.ps1`, `tests/object_lookup.ps1` and `tests/acceptance.ps1` checks as appropriate; engine checks need an independent UE 5.9 project and actual engine evidence. Newcomer installation, editor compilation, PIE and visual results are distinct checks. Report actual outputs and gaps. [Remote deployment](skills/playablerelay-remote-deploy/SKILL.md) · [Deployment SOP](skills/playablerelay-remote-deploy/references/deployment-sop.md)
