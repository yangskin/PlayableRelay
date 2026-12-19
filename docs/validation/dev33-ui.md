# UE 5.9 蓝图与 UMG MVVM 验收

2026-12-19 在代码基线 `9c59550` 上构建开发候选版。以下均为维护测试工程，不含创作者项目。运行时、初始化包与客户端包分别打包和复核，远端使用单独的安装目录、工程和 SDD 空间。

## 交付与复核

| 产物 | SHA-256 |
| --- | --- |
| PlayableRelay 0.2.0.dev33 | `4901df327ac3363c1138bf5c675e22dc5e3648c2ee40a4ed1de2b5b9a2e88b16` |
| 初始化 0.2.0.dev33 | `912277ef8b143ef84508f51397a9e5f867258d04ec1c68b6a08018621e62cd1e` |
| WorkBuddy 技能 1.0.25 | `31934a493909d71bde09cdbf67a5785aec4da1766030eb3e7df336e73aab7b90` |
| 标准专家 1.0.17 | `1dfb78f634e4b4eec3498a8baee37f2c25f989702e5c7861d277e3ce98a2efa6` |
| 轻量专家 1.0.17 | `fd925229ffa0b1eee689881f03f651fcd207a919be9b5ef3842be755532e3087` |

两次独立构建得到相同的运行时与初始化包。标准专家内置同一份技能，轻量专家不含技能。技能为 2,775,168 字节。为满足上传大小限制，无损重压了已有示例预览图，保留原始像素。专家列表简介沿用已审核的 29 字符版本，检查器提示建议长度为 40 至 50 字符。

通过 `tests/release_bundle.py`、`tests/client_skills.py`、`tests/workbuddy_expert.py`、`tests/environment.ps1` 和 `tests/project_bootstrap.ps1`。独立引导验证包括 SDD、技能、Memory、私有 Git 服务的 LFS 克隆、运行时校验、私有文件隔离、篡改检测和续跑。通用技能审计覆盖 16 套技能的 32 个文件，另核对蓝图、界面技能及附属文件在源码、发布包和新工程中的字节。解开客户端和专家内嵌的 XZ、TAR、ZIP，检查文本、文件名和新界面资产，未发现来源工程标记。

## 界面制作与首次失败

通过工程绑定的 UEEditor MCP stdio 查询、核对并调用 Epic 原生工具。用 `CreateWidgetBlueprint`、`CreateAndAddWidget`、`ToggleWidgetAsVariable`、`SetProperties` 创建可编辑的 `/Game/UI/WBP_RelayStatus`。查询可绑定字段后，使用 `AddViewModelToWidget`、`CreateViewBinding`、`CompileWidgetBlueprint` 和 `SaveAsset`。界面资产 SHA-256 为 `8ad7090d56b5294bb166c5a64a5c1d710ae8d8a5588eb091afaec5c13737cb1c`。

Designer 中的 `StatusRoot → StatusLabel` 控制位置和样式。控制器响应点击和 R 键，C++ ViewModel 用 FieldNotify 更新 `StatusText`。在 View Bindings 中，`RelayStatusViewModel.StatusText` 单向传给 `StatusLabel.Text`。修改已有工程时保留原有插件选择。

| 版本和试验 | 结果 |
| --- | --- |
| dev30 改名工程 | 编辑器过早解析 MVVM 蓝图模块，收集方块后文字断言失败。远端同样失败，见[部署记录](../../skills/playablerelay-remote-deploy/references/remote-incidents.md)。 |
| dev31 延迟加载 | 运行 `a23dd4e9dfe94784b07151da5923eab8` 仍失败。检查到数据源类已解析，实例为空。额外的类重定向没有解决问题，未纳入交付。 |
| 手动数据源修复 | 在保留现有实例的前提下创建缺少的对象，通过 `SetViewModel` 赋值。诊断运行 `2dc5dc7428e346febd2687e2b3c18ded` 通过，三阶段均有已注册的数据源。 |

## dev33 独立安装与运行

新工程与 SDD 分离。部署和独立验证均为 `ready`，复验的 `nextAction` 为空。环境、工程、SDD、技能、Memory、私有 Git、编译、Editor MCP 和 PIE 检查全部通过。两轮均发现 2,357 个原生工具，通过 `ListWorlds` 读取，Fab 只核对 schema。

| 本机测试 | PIE 运行编号 | Automation 报告 SHA-256 |
| --- | --- | --- |
| 首次部署 | `ea7923f6666941f9b630da6bb4eb70d9` | `80c892300cf860db4a825b56c636ef2b3b0df18e43e3871af3229ff5350f7ac9` |
| 独立复验 | `c308cc40c0ae4955a8c3094711b2f35a` | `e6c4e147b52643ede947d03d99d00ed0696faff1bfb7c3a41eec9f11aac7fad1` |

从私有 Git 服务重新克隆测试工程提交 `845a69b098169b3c51c8ed9e1b6ef21c98c6de93`，检查 LFS 指针、拉取后的二进制和技能目录。地图 SHA-256 为 `1337db14ec98f2500373f81fc45505167ec611116993e009124caa0258d7c924`，WBP 文件与上方摘要一致。

本机 UE 5.9.0 CL 61469031 通过 `tests/ue59_project_capabilities.py --probe local`。重开编辑器后，Epic 的 `GetWidgets` 读到 `StatusRoot` 和可绑定的 `StatusLabel`，`ListWidgetViewModels` 返回改名后的 `/Script/StudioUI.RelayStatusViewModel`。绑定 ID 为 `491e15b2-4ad3-92e8-563d-78966b1f294b`，`ListWidgetViewBindings` 返回 `OneWayToDestination`，已启用且参与编译。工程和引擎 C++ 定义定位成功，clangd 为 0 错误。MCP 游戏画面采集运行 `1ae18b88b5d945b795f3a1df98cd6e29` 得到 12 帧，静止画面的左上角可见提示，交互以三阶段 PIE 为准。

dev32 执行完整引擎回归时，独立 Windows 检出在重新接入工程时拒绝了 4 个技能附件。Git 的 `core.autocrlf=true` 改了文件换行。dev33 在受管技能目录中为两份参考文档和两个检查脚本添加 `-text`，并在私有克隆和完整回归中检查字节。未改动用户的 Git 设置或放宽本地修改保护。

dev33 的 `tests/acceptance.ps1` 八个阶段全部通过。首次编译中 UBA 曾因提交内存不足回收一个编译进程，随后自动重试成功。验证首次保存、编辑器编译、编译数据库、离线 Python、PIE、材质历史与人工摆放、带本地修改重复接入、独立检出与 LFS 恢复。最后一项恢复测试工程提交 `93fb086d1ed65ba394c1fb12df8b828c3e86e4ad`，重编译后 PIE 运行编号为 `4147e7fd09144916aecd872dcdf1aea5`，报告 SHA-256 为 `6bba8f24307370908f5f730eb273b2b38216c1cf09249518102833170dd20b11`。

## 远端 WorkBuddy

远端用独立源码副本重建 dev33 初始化包、技能 1.0.25 和标准专家 1.0.17，三个摘要均匹配。首次部署和独立复验分别通过九项检查，真实 PIE 编号为 `81215f215c314ad29efc5aa1665f0b90`、`892ea150d1db4ea29211fd1298c8c96b`。两次运行的三种状态均显示对应的界面提示。

| 场景 | 观察 |
| --- | --- |
| 首次无工具提示查询，dev32 | 测试编辑器已关闭。会话定位到界面资产和 C++ 数据源，未读到实时绑定。 |
| 在线编辑器与明确 MCP 提示，dev33 | 客户端显示并调用 1.0.17。第一次只读请求缺少完整对象名，客户端自行更正后读取控件树、ViewModel 和绑定。回答给出的 ID、字段路径和方向与本机原生读回一致。 |
| 独立技能 1.0.25 | 官方上传检测显示“未检出风险行为”。远端电脑操作规则要求现场确认未发布软件的安装，故仅记录扫描结果，未另做全局安装。 |

详见[远端失败与重试记录](../../skills/playablerelay-remote-deploy/references/remote-incidents.md)。在线复测提供了明确工具提示，未验证仅凭自然语言就能自动恢复失效的编辑器连接。

远端用从技能解包的 `scripts/start-project.ps1` 部署。标准专家实际安装目录中的 12 个技能文件与独立 ZIP 逐一比对，SHA-256 均相同。测试机的 Evidence 目录保留原始文件，仅在这里记录摘要。

| 文件 | SHA-256 |
| --- | --- |
| 验收摘要 `acceptance-summary.json` | `bfff2362af960b27d653c25a184e4a80050fcf2681598521d9d0c4423be38ceb` |
| 文件比对 `skill-comparison.json` | `878a42da09457050f559bf202fe3f0345052c00b8fb210cbfd021827b63f1610` |
| WorkBuddy 会话 `94f7018c-c839-4647-9029-53561d1da493.jsonl` | `0abff4fd6f3c972dc6ad0ea7c87a8f69085b5e69267166007ddfbd4a5ed30f0a` |
| 原生调用 `call_c70c344df889444fbd60ed00-render-e4683003.txt` | `4381509ca06ad4683da56f6d25db9dc05c3fe32f9f0c83d8a4589cfa9527b52a` |

## 参考图证据

版式与切图检查器的四组自动化用例通过，覆盖偏移后重测、证据完整性、缺失状态、纹理尺寸和拉伸。dev32 的 `PIE.png` 只读出场景渲染目标，无法单独证明 UMG 可见。dev33 将带 Slate 叠层的截图纳入[默认试玩测试](../../seed/Source/RelaySeed/Private/SeedPlayTest.cpp)。没有提供外部设计稿，维护验证使用本地对照画面。

在独立改名工程使用与 dev32 相同的控制器、数据源和 WBP，给测试目标增加 Slate 截图。首次编译时修正了保存接口的字符串指针类型。重新编译并经项目 MCP 执行 `PlayableRelay.Seed.Play`，运行编号 `dda096fa03f44baf84f2e329adae2124`。下列原始帧来自 dev33 的新建改名工程，默认测试运行编号为 `ea7923f6666941f9b630da6bb4eb70d9`，分辨率为 1280 × 688。测量左上 400 × 64 像素内红通道大于 127 的字形边界，人工检查文字、遮挡和方块。重置时初始提示的四项差值均为 0 像素。

| 画面 | 可见状态 | 字形左上角、宽、高 |
| --- | --- | --- |
| [初始](dev33-ui/Widget-0.png) | 方块可见，提示点击 | 16, 17, 302, 11 |
| [点击后](dev33-ui/Widget-1.png) | 方块消失，显示获胜和重玩提示 | 16, 17, 257, 14 |
| [按 R 后](dev33-ui/Widget-2.png) | 方块与初始提示恢复 | 16, 17, 302, 11 |

再使用新工程安装的脚本核对部署和复验两次运行中的对应状态。初始、收集和重置共三对图像，提示区域逐像素比较的差异均为零。可从仓库根目录复验初始画面和重置画面。

```powershell
uv run --locked python -B skills/unreal-ui-assembly/scripts/verify_frames.py docs/validation/dev33-ui/plan.json docs/validation/dev33-ui/reset.json
```
