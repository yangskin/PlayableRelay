# PlayableRelay

把 `playablerelay-init-0.2.0.dev10.zip` 交给能执行本机命令的 Windows Agent，说 **“做一个可以放下吊桥、走到对岸的小游戏，工程放在我的文档，规格放工程里的 Design/SDD”**。也可以要求制作 3D 贪吃蛇。Agent 会创建 UE 5.9 工程、配置工具并试玩。已有 Git、Python、uv 和 Visual Studio 均可复用，缺少的工具由初始化入口补齐。[初始化 Skill](skills/playablerelay-init/SKILL.md)

新工程包含九项 Unreal 开发 Skills、协作规则、编辑器与记忆 MCP、轻量本地私有 Git/LFS。吊桥案例自带离线网页原型，用来比较预警与通行时机。Agent 可按已保存的 Git 版本生成独立 Windows 试玩包。贪吃蛇支持三轴移动和 R 重开，通用种子提供点击方块的基础试玩。[开发工作流](docs/unreal-workflows.md) · [Agent 调用 API](docs/project-api.md)

Agent 对 UE 工程的操作通过本工程的 UEEditor MCP stdio 通道发现 schema 并调用命名动作。命令行入口也通过这项服务执行。Agent 先查询当前工程支持的动作，再按返回的参数调用。Git、离线环境和 Memory 继续使用各自入口。

也可以对 Agent 说“录下吊桥放平和角色过桥的过程，找出画面对应的日志”，或“导入这个 FBX，显示实际预览，并用这张 PNG 作为资产缩略图”。视频录制按需准备本机编码工具。资产操作使用工程中的 UE 5.9 编辑器模块。[视觉任务与调用示例](docs/visual-evidence.md)

初始化会按需准备 uv、工具 Python、Git/LFS、Windows 原生 Gitea（SQLite 和内置 LFS）、微软 C++ Build Tools、Windows SDK 和 UE 编辑器编译所需的 .NET Framework SDK。Gitea 仅绑定本机。Git 和微软工具均使用静默安装参数；首次安装系统级组件时，Windows 可能显示管理员授权。安装后会用实际的 Win64 程序验证编译、链接和运行。[本机 Git 服务](docs/gitea.md)

## 自动搭建开发环境

在解压目录运行。环境准备可以在安装 Unreal Engine 之前或期间完成，也可用于尚未创建工程的机器。

```powershell
.\relay.cmd verify
.\relay.cmd agent-setup -PlanOnly
.\relay.cmd agent-setup
.\relay.cmd doctor
```

`agent-setup` 是初始化 Skill 使用的完整入口。`setup` 也可独立补齐 Git/LFS 和原生编译环境。重启后重跑原命令可以复用已安装组件；`relay.cmd probe` 可单独复验 C++。离线部署可传 `-Offline -InstallerDirectory "<材料目录>"`。[Git 安装材料](docs/git-tools.md) · [C++ 工具链](docs/engine.md)

需要独立的工具 Python 时执行 `.\relay.cmd tool-python`。它按锁文件取得并验证官方 Windows x64 嵌入式 CPython，输出专用解释器路径。已有 Win64 CPython 3.11 也可直接运行 `offline/check_runtime.py`。离线场景将锁文件指定的 ZIP 放入材料目录后使用 `tool-python -Offline -InstallerDirectory "<目录>"`。

在联网机运行 `.\relay.cmd prepare-offline -InstallerDirectory "D:\RelayInstallers"`，可一次备齐并验证 Git、LFS、Gitea、uv 和工具 Python 的官方安装文件。还需离线安装 C++ 的机器，请按工具链说明把微软官方 layout 放入同一目录下的 `vs-layout`。

## 没有引擎时先准备工程

在解压包中运行以下命令即可从空目录生成工程并用本地 Git/LFS 保存第一版。可以在引擎安装期间使用。包校验、已有工程的 `inspect/attach`、存档、恢复及能力更新均可独立运行。

```powershell
.\relay.cmd verify
.\relay.cmd create -PrepareOnly -Destination "..\MyFirstGame"
.\relay.cmd history -Project "..\MyFirstGame\RelaySeed.uproject"
```

种子标记的引擎版本是 5.9。准备好对应引擎后，从下节的 `doctor` 继续。

## 可选的引擎联调

### 用中文找到场景中的对象

新工程在 `Design/` 里记录当前玩法、命名、资产和工具约定。构建编辑器目标后，对 Agent 说“帮我找一下机关方块”。Agent 执行下列查询，从已保存的关卡读回实例的完整路径、位置、网格和材质引用。打开同一地图，在 World Outliner 搜索返回的标签并按 `F`，即可聚焦对象。多个匹配项会同时列出。

```powershell
.\relay.cmd find-object -Project "..\MyFirstGame" -Map /Game/Maps/RelayStart -Name "机关方块"
```

### 构建与试玩

已有 UE 5.9 时可以运行附带的 C++ 种子，默认关卡含方块、地面和玩家出生点。以下示例用于新目录；已通过 `-PrepareOnly` 建好工程时直接从 `doctor` 开始。

```powershell
.\relay.cmd verify
.\relay.cmd check
.\relay.cmd create -Destination "..\MyFirstGame"
$project = "..\MyFirstGame\RelaySeed.uproject"
.\relay.cmd doctor -Project $project
.\relay.cmd build -Project $project
.\relay.cmd play -Project $project
```

首次编译需要兼容的 MSVC 和 Windows SDK。若 `doctor` 报缺项，可运行 `.\relay.cmd install-toolchain -Project $project` 静默补齐缺少的组件。自定义引擎安装可传 `-EngineRoot "D:\Epic\UE_5.9"`。Git 和 Git LFS 用于首次存档，若 `create` 已写出工程，补齐它们后对同一路径运行 `attach` 续接。

## 接入自己的工程

```powershell
$project = "D:\Games\MyDemo\MyDemo.uproject"
.\relay.cmd inspect -Project $project
.\relay.cmd attach -Project $project
```

`inspect` 列出工程描述、已有规则、插件、资产数量、版本库归属和补入计划。首次接入先保存基线，再安装工程专属的 `.playablerelay` 能力。已有的 `AGENTS.md`、关卡与插件配置沿用原样。上层 Git 仓库继续管理该工程。SVN、Perforce 工程按原工作流核对恢复点。

## 换一个 Agent 继续工作

对 Agent 说“把机关方块的进度交给下一个客户端”。新工程默认用本地 Memory MCP 保存决定、失败、证据和下一步。Lisp SOP 可通过任务标识接续，用户无需配置模型密钥。跨机器时可用工程原有的 Git 传递共享记忆。团队需要任务分派、上报和远端确认时，另行连接支持任务命令的 Memory Hub。[Lisp SOP](docs/lisp-sop.md) · [工程任务记忆](docs/task-memory.md)

以下入口可读取早期工程保存在 `.playablerelay/memory/` 的 Markdown 交接。

```powershell
.\relay.cmd handoff -Project $project
.\relay.cmd handoff -Project $project -Name "机关方块"
```

## 存档与恢复

```powershell
.\relay.cmd save -Project $project -Files "Content/Maps/RelayStart.umap" -Message "摆好方块"
.\relay.cmd history -Project $project
$revision = Read-Host "要恢复的提交号"
.\relay.cmd restore -Project $project -Revision $revision -Files "Content/Maps/RelayStart.umap"
```

多个文件可用 `-PathsFile` 传入存有相对路径数组的 UTF-8 JSON 文件。恢复前核对范围，需要找回同一资产里的单项参数时，用独立副本读取旧值再应用到当前工程。整版恢复使用 `-WholeProject`。编辑器开着时先 Save All，再传 `-EditorSaved`。

## 更新与离线

在新包里运行 `plan-update -Project $project` 查看逐文件计划。`update -Project $project` 更新可用能力；加 `-Capability offline-tools` 可只更新离线脚本。重跑原命令可以续接中断的更新。`rollback -Project $project` 恢复上一套能力。下载校验、离线运行和官方组件来源见 [离线说明](docs/offline.md)。

## 构建与验收

源码维护者运行以下命令构建 ZIP 并验证第一阶段。环境验收从无引擎和工程路径的命令开始，验证工具链并恢复真实 Git/LFS 资产。有引擎的开发机还可单独运行联调脚本。证据由各验收脚本写入其输出目录。

```powershell
git lfs pull
uv run --locked python tools/package.py
.\tests\environment.ps1 -Archive .\dist\PlayableRelay-0.2.0.dev10.zip
.\tests\handoff.ps1 -Archive .\dist\PlayableRelay-0.2.0.dev10.zip
.\tests\acceptance.ps1 -Archive .\dist\PlayableRelay-0.2.0.dev10.zip -EngineRoot "C:\Program Files\Epic Games\UE_5.9"
```

一次真实试玩可通过 `.\relay.cmd test -Project $project` 的 MCP 客户端入口运行。成功时输出本次 Automation JSON 报告和 PIE 截图路径；其他 UE 操作先发现工程 MCP 的可用动作，不直接运行编辑器脚本绕过缺失能力。
