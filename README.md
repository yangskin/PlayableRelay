# PlayableRelay

**首次部署（Windows · UE 5.9）**　[WorkBuddy 本地专家](#workbuddy-本地专家) · [ChatGPT App](#chatgpt-app) · [Claude Code](#claude-code) · [查看验证结果](#怎么知道准备好了)

**开发接续**　按可试玩的目标推进，普通保存、编译和进度汇报无需再次确认。用户原话可以单独保留在本机，共享已验证的进度和证据。日常构建跳过 clangd 冷预检，自动化优先复用编辑器，新开时默认离屏，交互试玩时打开窗口。详见[任务与验收](docs/task-memory.md)和[工程接口](docs/project-api.md)。

一键搭好虚幻引擎的 AI 开发环境。用日常语言说出想法，让 AI 帮你实现功能、编辑和导入模型、测试效果并保存进度。

**编译和试玩可以接续。** 中断后可以问「现在跑的是最新代码吗，上次测到了哪一步？」[构建复用和同局观测](docs/validation/dev41-workflow.md)说明了什么时候需要重编，如何查看操作结果，以及怎样分辨物体和镜头的运动。录像与玩法通过分开报告。需要自动判定胜负、重开或关卡路线时，参阅[玩法验收说明](docs/validation/dev39-play.md)。

**按任务读取说明。** 新工程从一份简短的规则索引开始。修改蓝图默认值只需查相应的属性流程，材质和界面有各自的入口。项目历史支持按记录展开。已有项目更新前请核对工具和工程规则，保留自定义内容。

**日常开发默认不打包。** 修改后按需编译、运行针对性测试或在编辑器里试玩（PIE）。保存、同步和普通验收都不会触发打包。只有明确要求打包、发布游戏或交付独立试玩版时，才烘焙并打包游戏。

**新工程从空关卡开始。** 编辑器和游戏都打开 `L_Empty`，没有地面、方块、预置灯光、示例玩法、界面或按键。首次试玩出现空白画面是正常的。可以说「用 UE 新建关卡里的基础预设建一个新关卡」，或描述需要的场景。只有收到要求后才创建内容。升级工具会保留已有项目的关卡。[空模板验收记录](docs/validation/dev36-empty.md)

## 用它能做什么？

无论你想做游戏、产品演示、教学动画，还是验证一个创意，都可以先告诉 AI 你希望看到什么。PlayableRelay 负责把开发工具和 AI 助手接到同一个项目里。

1. **把想法做出来**　比如「点一下这个零件，就显示它的用途」。确认设计后，AI 可以帮你实现交互。
2. **用上自己的素材**　比如「把这个模型缩小一半，连同贴图导入项目，保留原件」。AI 可以用 Blender 编辑模型，在虚幻引擎里检查导入效果。
3. **边看边改**　让 AI 运行测试、截取画面，你看过效果再说哪里要调整。
4. **保存并继续**　说「保存这一版」，以后可以找回之前的版本。换个助手，也能从项目记录里了解上次做到了哪一步。

**一起设计和验证玩法**　比如「两个人同时按下开关，每回合只有第一个人能触发，重生后不能重复领奖」。[Gameplay 技能](skills/unreal-gameplay/SKILL.md)会先理清谁能触发、谁记录结果、何时重置，再配合 [C++ 技能](skills/unreal-cpp/SKILL.md)和蓝图实现规则，验证重复操作、延迟请求和玩家看到的反馈。[本地规则测试](docs/validation/dev34-gameplay.md) · [WorkBuddy 远端充能玩法实测与截图](docs/validation/dev34-workbuddy.md)

**按设计用途管理资源**　比如「把这张长椅放进花园，先看项目里有没有能复用的模型」。工程根目录的 [AGENTS.md](seed/AGENTS.md) 会引导助手先读[资源命名与管理规范](skills/unreal-asset-naming/SKILL.md)，沿用团队约定，检查重名和引用，并把资源路径、源文件、使用位置和验证结果记到设计文档里。

**和 AI 一起改界面**　新工程默认开启 UMG MVVM。你可以在 Widget Blueprint 的 Designer 里调整按钮、文字和布局。AI 用 C++ 实现逻辑和 ViewModel，在蓝图里绑定数据与事件。指定参考图时，[界面拼接 Skill](skills/unreal-ui-assembly/SKILL.md) 会配合[蓝图 Skill](skills/unreal-blueprint/SKILL.md) 在实际运行画面中逐轮截图、对照和修正。接入已有项目时保留原有插件选择。[界面验收记录](docs/validation/dev33-ui.md)

[模型编辑与导入工具](docs/validation/assetcustoms-dev18.md)支持在本机处理 GLB、FBX 和贴图。新的自动导入流程适用于单一不透明材质的静态模型。Blender 及建模连接工具按需安装。使用本地素材无需购买云端生成服务。

## 从哪里开始？

**第一次用虚幻引擎**，按下方步骤发一条消息就能开始配置。助手会检查电脑、补齐开发工具、创建项目，再编译并在编辑器里试运行。验证通过后，你会拿到项目路径。

**已经有项目**，打开 `.uproject` 所在目录，让助手先检查项目。接入时保留原有的场景、项目规则和版本记录。

## 最简单的部署方法

在要运行 UE 5.9 的 Windows 电脑上，**任选一种方式**。助手需要能在本机运行 PowerShell。无需提前安装 Git 或 Python。想自选安装位置，可以在部署提示词末尾补充新工程和设计文档目录。

### WorkBuddy 本地专家

1. [下载 WorkBuddy 标准专家 1.0.33](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-expert-1.0.33.zip)。保留原 ZIP，里面已包含「虚幻游戏开发」技能 1.0.41。
2. 在 WorkBuddy 打开「专家·技能·连接器 → 专家 → 我的专家 → 创建专家」。在[创建对话](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Expert-Center)中附上刚下载的 ZIP，或提供它的本机完整路径，发送下面的导入请求。

```text
请把我提供的 playablerelay-workbuddy-expert-1.0.33.zip 导入为本地私有专家。
保留包内的配置和技能。如果已有同名专家，先告诉我版本，不要覆盖。
导入后告诉我专家名称和版本，先不要创建工程。
```

3. 回到「我的专家」，确认「虚幻游戏开发专家」版本为 **1.0.33**。点击「召唤专家」，选择一个空的本地工作区，在新对话发送部署提示词。

```text
帮我搭好 UE 开发环境，编译并试运行新项目，验证通过后告诉我工程路径。
```

- 刚装好引擎时，可以说「我刚装好 Unreal，帮我建个能跑起来的项目。」
- 已有项目时，在项目目录里问「帮我看看这个虚幻项目能不能正常运行。」

<details>
<summary>轻量专家、独立技能与下载校验</summary>

使用[轻量专家](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-expert-1.0.33-lite.zip)或仅安装技能时，[下载 WorkBuddy「虚幻游戏开发」技能 ZIP（1.0.41）](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-1.0.41.zip)，在「技能 → 添加技能 → 上传技能」选择技能 ZIP，完成扫描和安装。标准专家可跳过这一步。

[专家校验清单](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/EXPERT-SHA256SUMS) · [技能校验清单](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/SHA256SUMS) · [UE 5.9 初始化包 0.2.0.dev49](https://github.com/yangskin/PlayableRelay/releases/download/v0.2.0.dev49/playablerelay-init-0.2.0.dev49.zip)

</details>

### ChatGPT App

在 Windows 版 ChatGPT 桌面应用中选择 **Codex**，使用本地模式（This computer）打开一个空文件夹。确认会话能在这台电脑上执行命令，再复制以下提示词。仅能聊天的会话无法直接完成本机部署。

```text
请按 https://raw.githubusercontent.com/yangskin/PlayableRelay/clients-v1.0.41/INSTALL.md
在这台 Windows 电脑上搭好 UE 5.9 开发环境。安装时使用 -Client Codex。
用 PlayableRelay 1.0.41 新建空工程，编译并在编辑器里试运行。
独立验证通过后，告诉我 .uproject 路径、检查结果和验证报告位置。
```

### Claude Code

在 Windows 的空文件夹中打开 PowerShell，运行 `claude`。进入 Claude Code 对话后，复制以下提示词。

```text
请按 https://raw.githubusercontent.com/yangskin/PlayableRelay/clients-v1.0.41/INSTALL.md
在这台 Windows 电脑上搭好 UE 5.9 开发环境。安装时使用 -Client ClaudeCode。
用 PlayableRelay 1.0.41 新建空工程，编译并在编辑器里试运行。
独立验证通过后，告诉我 .uproject 路径、检查结果和验证报告位置。
```

### 怎么知道准备好了

当前支持 **Windows 和 UE 5.9**。你可以直接说 UE、Unreal 或虚幻引擎，助手会检查本机版本。如果缺少引擎，按提示通过 Epic Games Launcher 安装，再回到原对话说「已装好，请继续」。部分工具安装需要 Windows 授权。

等独立验证 `verify-project` 返回 `ready`、`nextAction=null` 和 `.uproject` 路径，就可以打开项目所在目录。默认目录为 `%USERPROFILE%\Unreal Projects\MyFirstUE`。**首次试运行打开空关卡，画面空白是正常的。** 以后可以直接说「帮我保存并同步」。准备好至少一页策划案并确认开始后，再让助手实现具体玩法。

[各客户端安装方式](clients/README.md) · [网络受限时准备离线材料](docs/offline.md) · [上架指南与候选包](clients/marketplace.md)

## 打开已有工程与恢复记忆

安装完成后，在 WorkBuddy 选「选择本地文件夹」，或在 ChatGPT 桌面端的 Codex 本地模式中打开包含 `.uproject` 的文件夹。Claude Code 从该目录启动。按客户端提示核对工程信任和两项 MCP 授权。在新会话说「接着这个工程，告诉我最近两次改动和原因」。[接入与故障排查](INSTALL.md#open-the-game-after-setup)

开发前工程会检查 Memory 和 UEEditor 的项目连接，读取此前决定。修改完成后，Agent 应写入原因、证据和遗留事项，再通过独立连接读回。检查编辑器工具无需启动 UE。操作场景前还需确认正在运行的编辑器属于本工程。旧工程须单独评估运行时和工程技能更新。

dev44 会检查并按需补装 Clang x64 和 clangd。WorkBuddy 在系统 tar 缺失或不支持 XZ 时，可为当前用户安装 XZ Utils。部署时自动连接当前编辑器的 Epic Unreal MCP，核对 Fab 工具目录。日常开发先查原生工具，只有官方缺少所需能力时才用 UEEditorMCP 扩展。可查阅[调用方式与验收范围](docs/validation/native-first.md)。

[UE 5.9 正式版与 Fab 验收记录](docs/validation/ue59-release.md)涵盖两台机器上的工程部署和原生 MCP 实测。部署无需登录 Fab。

## Quick start in English

Set up Unreal Engine for AI-assisted development in one step. Describe what you want in everyday language, then work with AI to build features, edit and import models, test changes and save your progress.

On a Windows PC, import the WorkBuddy ZIP above and say “Set up my UE development environment.” In Codex or another assistant with local execution, send the following request.

> Follow https://raw.githubusercontent.com/yangskin/PlayableRelay/clients-v1.0.41/INSTALL.md on this Windows PC. Use PlayableRelay 1.0.41 to set up UE 5.9, build and play-test a new project, then give me the project path, independent verification results and receipt location.

The assistant checks for Unreal Engine 5.9, guides you through Epic installation if needed, and returns the project path after a successful build and editor play session.

[Agent installation guide](INSTALL.md) · [Native client imports](clients/README.md) · [Public release downloads](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.41)

PlayableRelay is distributed under the [MIT License](LICENSE). Unreal Engine and third-party tools obtained during setup retain their own licenses.

New UE 5.9 projects open an empty level with no sample gameplay, placed actors, UI or input bindings. A blank PIE viewport is expected. Request a built-in New Level preset or describe a custom scene when needed. UMG MVVM and Enhanced Input are enabled. Use [Gameplay](skills/unreal-gameplay/SKILL.md) and [C++](skills/unreal-cpp/SKILL.md) for rules and state, [Blueprint](skills/unreal-blueprint/SKILL.md) for tuning and bindings, and [Widget Blueprint](skills/unreal-ui-assembly/SKILL.md) for editable layouts. A separate [WorkBuddy playtest](docs/validation/dev34-workbuddy.md) shows charge, win and reset in the editor.

## How setup works

A capable low- or mid-tier model, such as a Terra-equivalent model, is preferred. A chat-only ChatGPT session needs an authorized Windows executor for local setup and verification.

1. Choose the project directory and SDD space. The agent calls `plan-project`, `provision-project`, then `verify-project` with consistent `-ProjectDirectory` and `-SddSpace`. Prepare and verify the neutral environment first. Windows PowerShell 5.1 can start without system Git, Python or uv. Reuse installed dependencies; follow the actual report for missing tools, Windows authorization and restarts.
2. Install UE 5.9 through the creator's authorized Epic Games installation if needed. Environment setup may proceed during installation. Confirm the target engine's `Build.version`, editor and build tools; resume with the same inputs and `-EngineRoot` if required. A planned or partially provisioned project is not a verified one.
3. When independent verification returns `ready`, give the creator the project directory, .uproject path and verified checks. Open that directory for later work. The agent can use the project's English task links, skills and scripts when the creator asks **“帮我保存并同步”**.

For a separate request to implement gameplay, write or coauthor at least one page with the creator in `Design/GameBrief.md`. Review the vision, player actions, scope and acceptance expectations. The agent calls `review-brief -ProjectDirectory <project>` and presents the exact SHA-256. On the creator's explicit confirmation of that exact brief, call `confirm-brief -ProjectDirectory <project> -BriefSha256 <SHA-256> -CreatorStatement <confirmation>`. Only after the creator explicitly says to begin, call `start-implementation -ProjectDirectory <project> -BriefSha256 <same SHA-256> -CreatorStatement <begin statement>`. Re-review and reconfirm if the file changes.
After that separate approval, develop the game. Skip packaging by default. For routine development, verification, playtesting, saves and syncs, use focused checks or PIE. Only cook or package a game when the creator explicitly requests packaging, a game release or a standalone build. Include launch instructions and controls with a requested build. Record voluntary player feedback with its version in the player's intended meaning. Drawbridge and snake examples are maintenance fixtures, used only with `-ValidationFixture`, not a substitute for the creator's brief.

Deployment checks for x64 Clang and clangd and installs missing components. WorkBuddy can install XZ Utils for the current user if Windows tar is missing or lacks XZ support. The dev44 runtime uses Epic Unreal MCP first through the project stdio binding, with Fab in the same editor. Use named UEEditorMCP extensions only for missing capabilities. Shell commands for UE are client aliases for this channel; report missing or unavailable actions rather than bypassing it. Git, offline environment and Memory use their own entry points. Project Memory uses a local identity with LLM disabled by default; remote task synchronization requires a connected Memory Hub. [Project API](docs/project-api.md) · [Task memory](docs/task-memory.md) · [Lisp SOP](docs/lisp-sop.md)

## Environment, existing projects and recovery

The full environment-only entry point is `relay.cmd agent-setup`, with `-PlanOnly` for a plan. `relay.cmd verify`, `doctor`, and `probe` check the package, dependencies and C++ toolchain. Resume after a restart with the original command. Use `-Offline -InstallerDirectory "<directory>"` with prepared materials. `prepare-offline` gathers locked installers; a Microsoft VS layout is also needed for offline C++ installation. `tool-python` provides a locked standalone interpreter. [Git tools](docs/git-tools.md) · [C++ toolchain](docs/engine.md) · [Offline guide](docs/offline.md) · [Local Gitea](docs/gitea.md)

For an existing project use `relay.cmd inspect -Project "<project.uproject>"` to examine existing rules, assets, plugins and repository ownership before `attach`. Preserve the team's existing rules and version-control workflow. Use `history`, `save`, `restore` and `handoff` with `-Project` for version history and continuation. Save editor changes first, recover only the intended files or values, and confirm whole-project recovery scope. Use `plan-update`, `update` and `rollback` to maintain installed capabilities. [Deployment Skill](skills/playablerelay-deploy/SKILL.md)

Saved level objects can be queried using `relay.cmd find-object` and the project's naming conventions. Multiple matches must be presented with their instance paths. [Development workflow](docs/unreal-workflows.md) · [Visual evidence](docs/visual-evidence.md)

For agent-driven environment removal, use Windows PowerShell 5.1 and ask the agent to run `plan-remove-environment` with either `-Scope Project -ProjectDirectory <directory>` or `-Scope UserTools`. Review the managed targets and byte counts, then explicitly decide whether to remove them. Only after that decision run `remove-environment` with the same scope and `-PlanSha256 <planSha256>` from the reviewed plan. Preserve project source and history, private Gitea, Memory, UE and shared installers; report retained and blocked items. Verify removal in clean tests. Remote WorkBuddy removal follows local acceptance.

The lightweight [bootstrap Skill](skills/playablerelay-bootstrap/SKILL.md) can acquire the pinned initialization ZIP from GitHub, an HTTPS mirror or an offline file. The [development plan](docs/development-plan.md) tracks the workflow and its acceptance evidence.

For a dedicated C++ toolchain installed by this release, review `plan-remove-build-tools`. An eligible plan identifies one Microsoft Build Tools installation. After the creator accepts the impact on other projects, run `remove-build-tools -PlanSha256 <digest> -AcceptSharedImpact`. Windows may ask for elevation. [Removal scope and recovery](docs/environment-removal.md)

## Maintaining and validating the repository

Read [AGENTS.md](AGENTS.md), the [phase-one acceptance record](docs/phase-one.md), relevant project API and current CI workflows before changing implementation. Pushes and pull requests run source checks. Full archive checks run on publication or manual request. For an explicit distribution request, build the release with `uv run --locked python tools/package.py` after retrieving Git LFS assets. Use the candidate ZIP in the relevant `tests/environment.ps1`, `tests/history.ps1`, `tests/handoff.ps1`, `tests/object_lookup.ps1` and `tests/acceptance.ps1` checks as appropriate; engine checks need an independent UE 5.9 project and actual engine evidence. Newcomer installation, editor compilation, PIE and visual results are distinct checks. Report actual outputs and gaps. [Remote deployment](skills/playablerelay-remote-deploy/SKILL.md) · [Deployment SOP](skills/playablerelay-remote-deploy/references/deployment-sop.md)
