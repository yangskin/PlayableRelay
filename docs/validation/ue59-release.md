# UE 5.9.0 正式版与原生 MCP 验收

2026 年 12 月 14 日，两台 Windows 测试机均从引擎的 `Build.version` 读到 `++UE5+Release-5.9`、CL 61469031。仓库基线为 `d8082a80ade312b7d81a86f1e640919395fa940a`。使用独立工程和本地 SDD，复用已有的编译器、Git/LFS 和开发工具。首次双机验收时保留旧版客户端。验收通过后，客户端 1.0.19 和 WorkBuddy 专家 1.0.11 采用同一份 dev27 初始化包，详见[安装指南](../../INSTALL.md)。

| 初始化包 | SHA-256 | 测试结论 |
| --- | --- | --- |
| dev25 | `74a93572d46727eb6b69bdddb7e15e8a17368c63acf69e4e0c8830a8c864b12a` | 1.0.18 固定版。两机部署、复验、PIE、私有 Git/LFS 恢复均通过，原生工具发现失败。 |
| dev26 | `688ce0c4685a3c7cb634384ae46dcef2247b277916bb9a56870b6d7321b3a89f` | 改用工具端 Python，实测 Fab 搜索通过。远端首次读目录时漏掉晚注册的工具。 |
| dev27 | `c0b80d7a190283d00d3275a726a59123b5a0617041c5b2bdbf8c4aedecf338d2` | 增加连续采样，按名称集合稳定后读取 schema。远端两次得到相同的完整目录。 |

## 可复现的问题和处理

1. 正式版把引擎 Python 移到 `Python3/3.13/Win64`。dev25 的工具发现、模板和试玩打包宿主共用旧路径。修复后通过工程绑定的 stdio 调用命名动作，宿主使用工具锁指定的 Python 3.11.9。编辑器插件在引擎内运行 Python 3.13.17，保留对先前 5.9 编辑器 Python 3.11 的兼容检查。两套锁分开验证。
2. 远端 dev26 在 Python 注册完成前拿到 115 组、2,250 项。差集为 StateTree 49 项、蓝图比较 3 项、Python 脚本 4 项、对话 7 项、Control Rig 44 项。dev27 每隔两秒比较连续两次工具集名称，并受启动超时约束。两次远端实测都得到 115、120、120。测试不要求固定数量。详见[远端事故和复验记录](../../skills/playablerelay-remote-deploy/references/remote-incidents.md)。
3. 新中性工程按目录生成模块名。能力测试使用描述文件中的实际运行时模块和工程绑定的 Memory 配置。测试无需固定的 `RelaySeed` 模块名或某一客户端配置。

## MCP 覆盖

[Epic 5.9 发行说明](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-9-release-notes)与[Unreal MCP 文档](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor)将这些接口标为试验性。编辑器内的能力取决于安装内容、插件和项目。工具集统计不等同于逐个执行。先前 CL 60738873 的[实测基线](p111-skill-migration.md)为 106 组。

| 通道 | 本次覆盖 |
| --- | --- |
| 工程 UEEditor MCP | 在工程绑定上先读取 schema，再调用命名动作。读到项目、编译与 PIE 回执。 |
| Epic Unreal MCP | 原生协议 2025-11-25，4 个顶层工具。目录包含 120 组、2,357 个子工具。完整目录通过工程动作读取，未直接连接用户编辑器。 |
| FabToolset | 发现商品、卖家、个人库、详情、登录、安装共六项。只调用了两个公共搜索，免费商品查询 `trees` 和卖家查询 `Quixel` 各请求并校验 3 条。没有读私人库、接受许可、购买或安装。 |
| [Fab Agent API](https://www.fab.com/llms.txt) | 独立 HTTP 对照。两机匿名请求商品、卖家和非成熟商品详情均为 HTTP 200。搜索 UID 与详情 UID 匹配。详情由 HTTP API 验证，未在编辑器内验证。 |
| Unreal Insights MCP | 两机独立 stdio 服务均报告 1.7.6、CL 61469031。读取 11 组、47 项 schema 并调用 `trace-session.server_info`。无工程参数，未启动采集，未加载追踪。 |

本机编译出现 Fab 模块依赖 ToolsetRegistry 的声明警告。实测插件加载、工具注册和两项搜索均通过。未更改引擎插件。Texture Graph 的 `ListNodeTypes` 声明为 `execute`，只读检查拒绝执行。对插件、设置、Dataflow、UMG、场景、PCG、性能统计和内存的固定检查只接受注册为 `read` 的已知工具。此检查入口只接受固定探针。

## 目录与操作结果

[按工具集和访问权限统计的目录](ue59-release-mcp.json)保留两台机器的采样、实际只读结果和报告摘要。本机读到了 2,357 份输入 schema，按 `accessMode` 分为 970 项读取、1,297 项写入和 90 项执行。权限标签来自引擎声明。十个固定请求均通过，其他工具只核对了定义。未启用新的外部服务，也没有向系统注册全局 MCP。

| 子系统 | 本机实际读回 |
| --- | --- |
| 插件与设置 | 317 个已启用插件、3 个设置容器 |
| Dataflow、UMG、场景抓取 | 4 个资产类、133 个控件类、1 个世界 |
| PCG | 212 个原生节点 |
| PerfToolset | 199 个统计组、8 个进程内存字段 |
| Fab | 公共商品和卖家检索各 3 条，校验标识符及商品免费标记 |

还发现了蓝图、Niagara、Sequencer、IK Rig、MetaSound 等工具集。比如蓝图主工具集有 97 个子工具，Control Rig 的 Sequencer 编辑器库有 238 个。没有测试批量改图、安装插件、资产购买或写入。引擎中出现某个子工具，不代表工程的 stdio 注册表已经为其提供同名动作。

### Fab 操作边界

下表是正式版 `FabToolset.FabToolset` 实际返回的名称和访问类型。目录中的登录和安装都会产生外部影响，未纳入检查。

| 工具名 | 声明 | 验收范围 |
| --- | --- | --- |
| `SearchFabListings` | read | 两机实测。按免费条件搜索，逐条验证 `listingId` 和 `free`。 |
| `SearchFabSellers` | read | 两机实测。验证每条结果带有 `sellerId`。 |
| `GetFabListingDetails` | read | 仅读取定义，需要 `listingId`。 |
| `SearchFabMyLibrary` | read | 仅读取定义，未访问账户资产。 |
| `FabSignIn` | write | 仅读取定义，未打开登录页。 |
| `InstallFabListing` | write | 仅读取定义，需要 `listingId` 和 `assetFormat`，未下载。 |

## 本机回归

使用 dev27 初始化包在独立工作目录部署，项目和 SDD 分开存放。第一次在移动临时运行时目录时收到 Windows 拒绝访问，保留失败报告，原参数重试通过。未调整系统权限，首次拒绝的原因尚未确定。构建过程中 UBA 曾因系统可提交内存不足等待，随后自行继续。采用 MSVC 14.44.35230 和 Windows SDK 10.0.26100.0。另有 UEEditorMCP 的 `UMGActions.cpp` 第 350 行使用 `REN_ForceNoResetLoaders` 的弃用警告，本次编译成功，后续升级需跟踪上游插件。

| 检查 | 结果 |
| --- | --- |
| 部署、独立复验 | 分别通过 9/9，均为 `ready`。实际 PIE 运行 ID 为 `2ece47341a1742cfa97c9692bcd8e03c` 和 `736f7539cedc433ea222c2127ab3dece`，复验画面可见方块和操作提示。 |
| 私有 Git/LFS 恢复 | 通过。工程提交 `f9a48d4b7692f4c5ae5633be6c3fc6bd59ac521a`，恢复的地图 18,461 字节。部署证据包 SHA-256 为 `d8bbe60d61e758d5493c4d818c4de945be3345c6466835ee0447b732dbaee73f`。 |
| 模板工作流 | `TP_FirstPersonBP` 首次增加 238 个文件，重复安装复用 238 个。Platforming 增加 247 个，复用 166 个。 |
| 试玩包工作流 | 已验证已有目标 ZIP 时拒绝覆盖，原文件摘要不变。本次未执行完整的 Windows 烘焙和独立程序试玩。 |
| 离线与包回归 | `environment`、`history`、`engine`、`editor_workflow_contract`、`package_updates` 和 `init-skill` 均通过。缺少系统 Python 和 uv 的测试覆盖安装计划，本次未在全新 Windows 上重新安装所有依赖。 |
| Python 回归 | 原生目录解析和只读保护、工作流 schema、平台跳跃模板、试玩交付、对象交接、包下载中断恢复和摘要校验均通过。 |

### 引擎和工程验收

运行时 ZIP 的 SHA-256 为 `4767d8a451a70bfb99a3aa5b0117363b54f8b10274ccd9f0fb15564ad441ef14`。远端运维 ZIP 为 `40c1c865e2ecbec79bd68bf514c794416e9be679b7e8e6ae6de447a700e84625`，解包核对其嵌入的初始化 ZIP 与两机验证的 dev27 逐字节一致。

- `tests/acceptance.ps1` 通过 8/8。编辑器离线检查读到 Python 3.13.17，工具端读到 3.11.9，禁用套接字检查通过。首次 PIE 运行 `0c64784185f34a8d82df3d6a3c324f23`。
- 红色材质对应测试提交 `540947bca3e4e7924b9fb8d0c3c7f3214fac16c9`。手动移动并改为蓝色后只恢复材质，关卡摘要未变，恢复提交 `1262b5d957cec4484f2f42ea9ab296ee2511fad1`。重新挂接保留了未提交的项目规则。独立克隆取回 LFS 正文，重新编译成功，[恢复后 PIE 截图](ue59-release-pie.png)和原工程恢复后的检查截图摘要相同。克隆运行 ID 为 `bc351712f67e44dc8c47fdebba4daa89`。
- 中性工程 `tests/ue59_project_capabilities.py --probe fab-public` 通过。已验证 Memory 的任务上下文和项目规则、7 个 stdio 工具、25 条编译数据库记录和重复生成、工程符号 `HasWon` 及引擎符号 `SetActorEnableCollision` 的定位。clangd 检查为 0 个错误。此工程采样为 115、120、120，报告 SHA-256 为 `79a76a5445bc330b5663bada7f7e3085747630433b3fb41150b06c5e43b777ff`。与本机另一独立工程比较，全部 2,357 个工具的名称、分组、权限和输入 schema 一致。两次各通过 10 项固定检查。
- 此外，通过 Epic SceneCaptureToolset 取得编辑器视口截图 `81147f2a3c8a4f0caa7eb4c9f5cb4058` 和 PIE 录像 `398f9ec08fd6483f98cd0a008cd97754`。录像为 H.264、960 × 516、11 帧、2.735 秒，SHA-256 为 `5515267a87f6ff2b113fcda33b1d4df53ea6ed99ee8560978ef7cd1c7b2a2e3c`。仅验证静态画面采集，未注入玩家操作。

- `tests/multi_project.py` 初次未传入工程参数，仅输出用法。传入两个已编译的同名独立工程和引擎目录后通过。两端进程 ID 和端口不同，工程路径、进程身份和资产快照均经各自的 stdio 连接验证。快照运行 ID 为 `009025333b1043cf98319afc1223a5ca` 和 `74b3ad245dc944f3bd39984ef88285a7`。仅请求关闭测试启动的实例，确认均已退出。

## 1.0.19 安装入口

构建客户端时直接使用上面已验收的 dev27 ZIP。四种客户端均重复构建并核对字节。技能示例最初带有固定版本号，市场字段回归拒绝此格式。移除示例中的版本号后重新构建，版本约束仍由安装指南和包内清单提供。

- 独立 Codex 配置完成本地目录安装、技能发现和工程技能发现。Windows PowerShell 5.1 安装器通过受限 PATH、重复调用、12 个已发布版本升级、篡改拒绝及本地修改保护测试。
- WorkBuddy 技能 ZIP 共 2,992,514 字节，SHA-256 为 `e73bab095fbce0da3136223044993a2730bf11ee85ee13da1aa5249dfe0fe4b1`。在本机解包后执行 Windows 入口，独立验证 9/9 通过，PIE 运行 `ee2ce1566cd5473289f44c8733f44896`，报告 SHA-256 为 `f9e7f234fdb59a6de29a369a1879ccb8d3fc8caab4f5a1af541d57fdac578cc8`。
- 专家 1.0.11 的标准包与轻量包均通过结构和重复构建检查，标准包还通过内置技能逐文件比较与解包规划。测试保留原获准使用的 29 字简介，现有检查提示市场建议 40 至 50 字。未通过 WorkBuddy 客户端上传本版或提交市场审核。

## 复验入口

在已配置的独立测试工程上运行。默认发现不向 Fab 发起搜索。指定 `fab-public` 会联网，`local` 只选本地探针。使用不同的报告文件保留各次结果。

```powershell
& $relay discover-editor-tools -Project $project -ReportPath "$evidence/catalog.json"
& $relay discover-editor-tools -Project $project -Probe local -ReportPath "$evidence/local.json"
& $relay discover-editor-tools -Project $project -Probe fab-public -ReportPath "$evidence/fab.json"
& $toolPython -I tests/ue59_project_capabilities.py --project $project --output "$evidence/capabilities" --probe fab-public
# Use a Python environment with the MCP SDK for the standalone Insights server.
python tests/insights_mcp.py --engine $engine --output "$evidence/insights"
```
