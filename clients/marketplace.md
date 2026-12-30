# PlayableRelay 部署与上架

## 已发布版本

[各客户端 1.0.41](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.41) 内置 [0.2.0.dev49 初始化包](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev49)。WorkBuddy 个人导入和市场提交使用同一份 ZIP。公开下载与平台审核分开记录。

新建工程使用[纯空关卡](../docs/validation/dev36-empty.md)，未指定场景时不添加示例内容。已有工程保留当前地图和玩法。

日常开发、验收和同步默认不打包。需要独立 Windows 试玩版时，请明确提出打包要求。

## WorkBuddy 下载与校验

[标准专家 1.0.33](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-expert-1.0.33.zip) 已内置技能。[轻量专家 1.0.33](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-expert-1.0.33-lite.zip) 需配合独立技能使用。下载后请核对[专家校验清单](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/EXPERT-SHA256SUMS)。

[playablerelay-workbuddy-1.0.41.zip](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-1.0.41.zip) 为 2,815,650 字节。[技能校验清单](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/SHA256SUMS) 中的 SHA-256 为 `b9fe8ce10ed09a8cfdddf44c496a543549a73e5915846e9ef0d80daf20c4aa0e`。[远端玩法与界面验收记录](../docs/validation/dev34-workbuddy.md)

### WorkBuddy 复审候选（未发布）

专家复审使用 `playablerelay-workbuddy-expert-1.0.35.zip`，独立技能复审使用 `playablerelay-workbuddy-1.0.43.zip`。两者使用相同的技能文件和 0.2.0.dev49 初始化包。标准专家只需导入一次，轻量版另行安装独立技能。独立技能版本和校验值由[客户端配置](marketplace.json)统一维护。

按 [WorkBuddy 依赖声明规范](https://open.workbuddy.cn/docs/expert#声明方式)，[专家配置](workbuddy-expert/.codebuddy-plugin/plugin.json) 的 `dependencies.connectors` 为空列表。召唤专家无需外部连接器或内置 MCP。UE 5.9 是本机软件，技能只检查安装情况，缺少引擎时保留工程和 SDD 路径。工程创建后由本机工程提供 Memory 和 UEEditor MCP 配置。专家不处理 Epic 凭据，初始化期间仅检查 Fab 工具的接口定义。

1.0.35 在打开目标工程后按工程根目录的任务表查找策划案、玩法、资源命名和同步流程。专家包只直接引用随包提供的文件和技能。[上一版远端验收](workbuddy-expert-review.md#标准专家-1034-远端验收)覆盖 1.0.34 的私有导入和部署计划。开放平台审核另行确认。

## 用户怎么安装

在准备开发的 Windows 电脑上选一种入口即可。首次使用时，允许客户端在本机运行 PowerShell。脚手架会检查 Git、Git LFS、Gitea、uv、Python 和编译工具，按需下载和安装。系统组件可能需要 Windows 授权。若缺少 UE 5.9，按提示通过 Epic Games Launcher 安装引擎，然后在原对话继续。

| 客户端 | 现在可用的入口 | 上架后的入口 |
| --- | --- | --- |
| WorkBuddy | [下载 1.0.41 原始 ZIP](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-1.0.41.zip)，在「技能 → 添加技能 → 上传技能」扫描并安装 | 「专家·技能·连接器 → 技能 → 技能市场」，搜索「虚幻游戏开发」，点击加号 |
| Codex | 在 Windows 上直接发送下方安装请求，或使用[本地插件目录](README.md) | 在支持本机执行的桌面端从 OpenAI 插件目录安装 |
| ChatGPT | 有插件上传权限的工作区可按[客户端指南](README.md)导入，部署需能访问目标 Windows 电脑 | 通过 OpenAI 插件目录获取桌面插件，在本地会话执行 |
| Claude Code / Claude | Claude Code 使用[本地插件目录](README.md)。Claude 使用单技能 ZIP，Windows 执行端负责部署 | 当前提供手动分发包 |

WorkBuddy 安装技能后，在空工作区打开新对话即可直接部署。

> 帮我搭好 UE 开发环境，编译并试运行新项目，验证通过后告诉我工程路径。

首次使用 Codex 且尚未安装插件时，可发送包含公开安装指南的请求。

> 请按 https://raw.githubusercontent.com/yangskin/PlayableRelay/clients-v1.0.41/INSTALL.md 在这台 Windows 电脑上搭好 UE 5.9 开发环境。使用 PlayableRelay 1.0.41 新建工程，编译并在编辑器里试运行。独立验证通过后，告诉我工程路径、检查结果和验证报告位置。

完成标志是独立验证返回 `ready`、`nextAction` 为 `null`，并给出工程目录和 `.uproject` 路径。打开这个目录后即可说「帮我保存并同步」。Git LFS 还原覆盖已提交并推送的文件。未跟踪文件和编辑器中尚未保存的改动需要另行保存。[远端验收记录](../docs/validation/workbuddy-readme-105.md)

## 发布者上传哪个文件

下表列出当前源码在 `dist/marketplace/` 生成的候选文件，使用同一份英文技能、Windows 脚本和固定版本初始化包。用户安装和公开演示请使用[已发布版本](#已发布版本)。

| 文件 | 用途 |
| --- | --- |
| `playablerelay-workbuddy-1.0.43.zip` | WorkBuddy 开放平台的「技能」复审包。ZIP 顶层仅有 `playablerelay-start/` |
| `playablerelay-chatgpt-plugin-1.0.43.zip` | OpenAI 公共目录的便携插件，供 ChatGPT 和 Codex 使用。ZIP 根目录包含 `plugin.json` |
| `playablerelay-client-catalog-1.0.43.zip` | Codex CLI 与 Claude Code 本地安装测试。先解压到长期保留的目录，再执行[安装命令](README.md) |
| `playablerelay-claude-skill-1.0.43.zip` | Claude 个人或工作区上传，包含一个技能目录 |

## WorkBuddy 开放平台

**虚幻游戏开发专家**的[公开标准包](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-expert-1.0.33.zip)包含 [1.0.33 专家配置](https://github.com/yangskin/PlayableRelay/blob/clients-v1.0.41/clients/workbuddy-expert/.codebuddy-plugin/plugin.json)、[系统提示词](https://github.com/yangskin/PlayableRelay/blob/clients-v1.0.41/clients/workbuddy-expert/agents/playablerelay-creator.md)、原始头像和「虚幻游戏开发」技能 1.0.41。[轻量包](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.41/playablerelay-workbuddy-expert-1.0.33-lite.zip)按需安装技能。专家优先执行工程 AGENTS.md 中的 task-begin、task-resume 和 task-finish。旧运行时通过工程入口读取任务上下文、写入验证结果并读回，也会在续作时主动读取其他任务的项目记忆。市场 v1.0.3 的实际观测见[远端验收记录](../skills/playablerelay-remote-deploy/references/remote-incidents.md#workbuddy-marketplace-expert-acceptance-on-december-8-2026)。

Windows 构建端固定使用 uv 0.13.10 管理的 Python 3.15.2，避免压缩库差异改变 ZIP 摘要。用户安装时无需准备这个环境。将[指定的初始化包](playablerelay-start/release.json)放到 `dist/skills/`，运行 `uv run --locked --managed-python --python 3.15.2 python tools/package_workbuddy_expert.py`，再运行 `uv run --locked --managed-python --python 3.15.2 --with pyyaml python tests/workbuddy_expert.py`。两个命令都支持 `--init-archive` 和 `--output-dir`，无需下载独立技能。[提示词审阅稿与对话用例](workbuddy-expert-review.md)供原生客户端验收使用。

重新提交时上传本页对应的原文件，在「配置技能」选择「重新上传」，核对预览名称「虚幻游戏开发」、版本、头像和分类，再提交审核。

1.0.9 于 2026-12-07 因缺少 `scripts/initialize.ps1` 被驳回。旧版只在内层初始化包提供该脚本，外层技能却直接引用了它。1.0.10 把可执行入口放在技能目录的 `scripts/` 下。仅检查开发工具时运行 `scripts/initialize.ps1 -Action agent-setup -PlanOnly`。创建或验证项目继续使用 `scripts/start-project.ps1`。构建时检查外层资源引用和 3,000,000 字节上限。

当 Windows 缺少 tar 或不支持 XZ，部署会在当前用户的 PlayableRelay 目录中安装 [XZ Utils 5.8.5](https://tukaani.org/xz/) 的 x64 解压工具，校验 ZIP 和可执行文件，保留系统 PATH。仅做计划时不会安装。设置 `PLAYABLERELAY_OFFLINE=1` 后可使用内置读取器离线解包，也可使用经校验的 `xz-5.8.5-windows.zip`。详见[离线解包](README.md)和[部署材料准备](../docs/offline.md)。

1. 登录[开放平台](https://open.workbuddy.cn/)，按实际情况办理个人、企业或组织主体认证，确认发布主体与开发者名称。[入驻说明](https://open.workbuddy.cn/docs/onboarding)
2. 创建「技能」资产，上传 WorkBuddy ZIP。平台从 `playablerelay-start/SKILL.md` 的 YAML 头读取展示信息。核对下表、使用示例和版本。若解析失败，先检查顶层目录和 UTF-8 YAML，再按平台文档排查。[技能结构与市场入口](https://open.workbuddy.cn/docs/skill#技能市场)
3. 单独提交技能时，在「我的技能」核对实际启用的版本与提交版本一致。旧版同名技能可能在扫描通过后继续生效。先备份旧版并确认归属，再通过客户端处理冲突。检查 `release.json` 指向内置 XZ 包，`init-release.json` 与[初始化包配置](playablerelay-start/release.json)一致，并核对全部发行文件。[历史问题](../skills/playablerelay-remote-deploy/references/remote-incidents.md#workbuddy-105-import-over-a-previous-installation)
4. 完成平台要求的资料和能力配置，提交审核。审核通过后发布，再从市场搜索并安装，复测原句部署。记录资产链接、版本、ZIP 摘要、审核回执和实际安装结果。[平台发布流程](https://open.workbuddy.cn/docs)

| 字段 | 本次填写内容 |
| --- | --- |
| `name` | `playablerelay-start` |
| `display_name` / `display_name_en` | 虚幻游戏开发 / PlayableRelay Unreal AI Setup |
| `description` | 由[共享技能](playablerelay-start/SKILL.md)提供英文触发说明，识别 UE、UE5、Unreal、虚幻和虚幻引擎等常用说法 |
| `description_zh` / `description_en` | 由[展示信息](marketplace.json)生成中英文简介 |
| `version` / `author` | `1.0.43` / `PlayableRelay`。后者为项目发布标签，提交前需要与实际认证主体核对 |
| `examples_zh` / `examples_en` | 每种语言三条，分别用于搭建环境、创建首个项目和检查已有项目 |

在平台预览中核对[头像](playablerelay-smile-clean-512.png)、能力介绍和「试试这样问」。

> 一键搭好虚幻引擎的 AI 开发环境。用日常语言说出想法，让 AI 帮你实现功能、编辑和导入模型、测试效果并保存进度。

1. 帮我搭好 UE 开发环境，编译并试运行新项目，验证通过后告诉我工程路径。
2. 我刚装好 Unreal，帮我建个能跑起来的项目。
3. 帮我看看这个虚幻项目能不能正常运行。

[虚幻引擎中文文档](https://dev.epicgames.com/documentation/unreal-engine/create-your-first-project-in-unreal-engine?lang=zh-CN)和[中文入门教程](https://www.bilibili.com/video/BV1BE421L7su/)都把创建首个项目作为入门步骤。示例用创作者自己的说法，版本和验证步骤交给助手处理。

如果还有详细介绍栏，可以用一个例子说明用户和 AI 怎么合作。

> 你可以用它制作游戏、产品演示或教学动画。把自己的模型交给 AI，告诉它怎么调整、导入项目、加上互动效果。让 AI 测试并截图，再按你的反馈修改。满意后保存版本，下次换个助手也能接着做。

可用于填写运行条件的补充说明如下。

> 适用于 Windows 和 Unreal Engine 5.9。技能在用户授权的电脑上运行 PowerShell，准备开发工具、本机私有 Git LFS 仓库与工程记忆，配置 UEEditor MCP，执行编译和编辑器自动化测试。安装缺失组件需要网络和磁盘空间，UE 引擎由用户通过 Epic 安装。工程默认保存在本机，跨设备任务同步需要另行连接 Memory Hub。模型编辑按需使用 Blender。新导入工具支持单一不透明材质的静态模型。云端生成可选，可能收费。

## OpenAI 公共目录和 Codex 本地安装

1. 在 [OpenAI Plugins](https://platform.openai.com/plugins) 选择拥有插件的组织、项目和已验证发布身份。提交人需要组织所有者权限或 Apps Management Write。[官方提交流程](https://developers.openai.com/plugins/deploy/submission)
2. 选择 **Skills only**，上传 `playablerelay-chatgpt-plugin-1.0.41.zip`。插件通过技能调用本地 PowerShell，在生成的 UE 工程中配置 MCP。当前上传包自身只声明技能，`extensions.com.openai.requires_local_executor` 为 `true`。如果将来直接在插件内注册本机 MCP 服务，需要先核对本地 MCP 的提交资格。[桌面插件要求](https://developers.openai.com/plugins/deploy/desktop-only)
3. 核对 Developer Tools 分类、发布者、图标、官网、支持链接和启动示例。按控制台提示完成检查和审核，获批后发布。ChatGPT 与 Codex 共用公共目录。本地插件目录用于开发和团队分发。[插件包装规范](https://developers.openai.com/plugins/build/plugins) · [目录与分发](https://developers.openai.com/codex/plugins/)

## 构建和复核

将已发布的 `playablerelay-init-0.2.0.dev49.zip` 放在 `dist/skills/`，或为构建和测试命令传入相同的 `--init-archive`。维护者从仓库根目录执行以下命令。仅用户安装时无需预装这些开发工具。

```powershell
uv run --locked --managed-python --python 3.15.2 python tools/package_client_skills.py --marketplace
uv run --locked --managed-python --python 3.15.2 --with pyyaml python tests/client_skills.py --marketplace --codex codex --claude claude
Get-Content dist/marketplace/SHA256SUMS
```

两个 CLI 参数可填写实际可执行文件路径。省略某个参数会跳过对应客户端的原生发现测试。改动发布者名称、描述或示例后，从 [marketplace.json](marketplace.json) 重新构建并核对摘要。Codex 技能卡片信息位于 [agents/openai.yaml](playablerelay-start/agents/openai.yaml)。

此前的客户端发布包通过了重复构建、YAML 字段、图标、公开插件 JSON Schema、受限 PATH 下的 Windows 规划、固定包摘要和篡改拒绝测试。Codex CLI 0.174.0-alpha.17 和 Claude Code 2.1.335 在独立配置中完成本地安装和技能发现。WorkBuddy 原生对话部署与 Git LFS 往返实测使用 1.0.5。1.0.6 已在开放平台解析出信息预览。1.0.27 的[远端 WorkBuddy 验收](../docs/validation/dev34-workbuddy.md)记录了专家安装、内置技能校验及 UE 5.9 玩法复测。另见[原生 MCP 与 Fab 验收记录](../docs/validation/native-first.md)。市场审核状态以平台为准。
