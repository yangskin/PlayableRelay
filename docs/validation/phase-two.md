# 第二阶段验收记录

本轮在 UE 5.9.0（CL 60738873）开发分支上实现吊桥案例。以下记录分别对应计划中的 B01–B09。B08 以可复查的 Agent 视觉证据验收。[开发计划](https://chatgpt.com/space/page_d4cbe096cb2c8191ac315a946e255bfb)

| 项目 | 已取得的证据 | 待补证据 |
| --- | --- | --- |
| B01 中文定位与共用规则 | 已按本轮范围验收。吊桥的中文称呼、地图实例、蓝图和 Details 参数均已写入工程。dev8 实测中文名称命中 1 个实例、重名时返回 2 个候选、缺失时返回 0 个，再按实例路径唯一定位，测试后工程干净。[查询与恢复实测](dev8-editor.json) | 产品需求 2.9 保留按文档名称在编辑器中找到对象的能力。新人亲自操作的试用延后。 |
| B02 工具与任务记忆 | 已通过。远端 WorkBuddy 默认 Hy4 flash 从项目 Skill 建起吊桥工程，运行真实 PIE 并写入原生项目 Memory。远端 Codex 凭工程与任务名重新运行 PIE，预警 0.9 秒、通行 3 秒、桥面行程 0.6 秒均匹配，两次各成功 1 项、失败 0 项。本机另在独立客户端复核了已保存的木、铁材质和地图，并验证示例 Lisp SOP 的步骤及证据可在无 Hub 时读回。[远端交接](dev12-workbuddy.json) · [手调材质](dev13-saved-material-handoff.json) · [Lisp SOP](drawbridge/sop-v2.json) | 远端 dev12 试玩使用了工作区兼容处理，参数取自示例关卡。本机已验证包内修复和交互编辑器的原生命名动作。[修正包 PIE](dev13-registered-pie.json) · [交互编辑器交接](dev12-mcp-handoff.json) |
| B03 两种机关时机 | 离线浏览器中的真实输入覆盖了 A 的失败和成功、B 的成功。已保存参数、操作事件、可复用模型和所选 B。另一位 Agent 在 UE 5.9 复现了 B 的过桥流程，同时验证了 A 的时机。[原型](../../examples/drawbridge/Prototype/index.html) · [UE 复现](drawbridge/skeletal-play.json) | 已验证计划中的演示和复现。当前 B 是自动比较的选择。 |
| B04 稳定机关与原生扩展 | Epic 原生 UE MCP 列出 106 个工具集，其中 26 个 Editor、Blueprint 和自动化工具集已取得描述。UBT 编译数据库与 clangd 定位到 UE 5.9 的 `PrimitiveComponent.h` 第 2034 行。dev8 种子经独立恢复后再次编译并进入 PIE。吊桥的原生触发、脚下碰撞和实例参数另有工程内复放证据。[工具清单](drawbridge/native-mcp.json) · [吊桥复放](drawbridge/skeletal-play.json) | 编译日志仍有 `InputKey` 弃用警告。 |
| B05 可见状态与逻辑 | 同一次 PIE 用相同输入先走过不可见但仍有碰撞的桥，再走过恢复可见的桥。脚下射线命中桥面。独立包另发现木、铁材质缺少骨骼网格使用标志，已保存修正并重新烘焙。开桥与到岸两张画面分别检查木色区域和玩法断言。[缺失画面](drawbridge/skeletal-bridge-missing.png) · [恢复画面](drawbridge/skeletal-bridge-visible.png) · [独立包实测](drawbridge/standalone-v2/README.md) | 修正后的同一 ZIP 首次运行两张图的桥面仍近黑，随后默认设置下多次呈现木色。首次差异的原因尚未确定。 |
| B06 三种素材入口 | 占位、已有素材、中文描述和本地参考图均有实测。通过项目 MCP 在同一已保存地图原位更换 V1（240 个三角面）和 V2（288 个三角面），按导入槽名保留手调材质和组件覆盖。重开后核对了位置、碰撞与引用。两次以相同相机截取的真实关卡视口可见灰色桥面和棕色横档，V2 横档更多。错误槽映射触发恢复，地图与网格 SHA-256 均与备份相同。[视口与槽位](drawbridge/mcp-reimport/result.json) · [重导与恢复](dev10-static-reimport.json) · [历史固定相机对照](drawbridge/reimport-slots/README.md) | 此次验证普通地图、复杂碰撞及零个简单碰撞形状。带外部 Actor 包或已有简单碰撞形状的网格，会在写入前收到对应错误码。 |
| B07 可编辑动作 | 在带木、铁材质的吊桥副本上，通过工程 MCP 原位重导 `AN_Deck`。重开后 `Hinge` 在 0.5 秒的旋转改变，两项材质绑定以及网格、骨架、地图的文件摘要保持一致。另在真实 PIE 验证过碰撞随桥面转动、Pawn 走过桥面和 R 重试。[动作重导与材质](dev10-animation-mcp.json) · [玩法证据](drawbridge/skeletal-play.json) | 两次实测分别覆盖重导和玩法。独立包的结果见 B08。 |
| B08 独立试玩与 Agent 视觉验收 | 已通过。保留了 v1、v2 两版独立游戏，v2 实测角色走过桥面到达右岸。另在 PIE 中取得 41 帧带输入的录像和同轮 4 条日志。两个独立客户端各自通过同一 UEEditorMCP 取得截图和录像，FBX 实测覆盖导入、渲染和重开后自定义缩略图读回。[v2 试玩](drawbridge/standalone-v2/README.md) · [视频与日志](agent-capture/README.md) · [资产证据](asset-visual-mcp/README.md) · [跨客户端](dev9-independent-stdio.json) | 无编辑器云端 Windows 的 v1 在 D3D11 软件渲染时显示完整场景，在 D3D12 软件渲染时仅显示 HUD。远端 WorkBuddy 的新版接续另列 B02。[v1 云端画面](drawbridge/standalone-v1/clean-windows-d3d11.png) |
| B09 能力提取 | dev10 提供可按项更新的资产重导 Skill，以及可迁移和回滚的工程 MCP 运行时。由 dev9 建立的独立种子工程已通过命名动作导入骨骼网格和动画，再原位重导演示动作。错误骨骼返回 `bone_not_found` 并恢复原资产。单独的旧工程实测仅更新重导能力，回滚后再应用，地图和用户自己的材质 Skill 均保持原摘要。[运行时升级](dev10-runtime-upgrade.json) · [按项更新和资产实测](dev10-packaging.json) · [静态网格复查](../../examples/drawbridge/Art/ue-snapshot-second-project.json) | 235 字符的工程目录已验证旧工程运行时迁移。真实引擎资产操作和 PIE 使用带空格的普通长度工程路径。 |

## 本轮候选包和试玩版本

### dev10 旧工程和保存资产

私有预发布 `v0.2.0.dev10` 固定在提交 `dc5ac11`。三个 ZIP 在两次本机构建和托管 Windows 构建之间逐一同摘要。发布后重新下载了三个 ZIP 及各自的校验文件，六个附件均与本机字节匹配。推送与 PR 的 Windows 回归都已通过。[版本与附件](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev10) · [归档核对](dev10-cloud-archives.json) · [工程 PIE 截图](dev10-upgrade-pie.png)

从已配置的 dev9 工程升级后，新启动的 UEEditorMCP 客户端可以发现静态网格重导与资产快照。回滚后旧版接口恢复，再次升级可重新调用新动作。不同阶段都先读取既有的 `project.build`，再检查新增动作的参数类型。错误请求实际到达处理程序并返回 `invalid_asset_request`。短路径和 235 字符路径均保留了地图、客户端配置和运行时中额外的创作者文件。[旧工程迁移实测](dev10-runtime-upgrade.json)

托管 Windows 首轮运行发现了一个本机普通路径未触发的问题。同一个已登记的 MCP 启动器可以通过不同的 Windows 路径访问。旧检查直接比较路径文本，把正确的工程判断为配置冲突。在本机通过目录联接复现后，迁移工具改用已存在文件的身份核对工程描述文件与启动器。回归同时检查了指向同一文件的另一个名字、内容相同的另一份文件，以及缺失或相对的路径。[首次 Windows 运行](https://github.com/yangskin/PlayableRelay/actions/runs/46881900546)

在吊桥副本的动作重导后，本地 Memory MCP 写入了三次资产操作的收据路径与摘要、两项材质绑定、网格、骨架和地图的摘要。另一客户端进程从同一任务读回记录，并与实际文件逐项核对。[动画和记忆交接](dev10-animation-mcp.json)

在名为 `Creator Game` 的旧工程上首次执行资产快照时，编辑器报告缺少游戏模块。通过工程 MCP 编译 Editor 目标后，再次执行发现带空格的脚本路径被 UE 当作含转义字符的字符串。资产后端改用正斜杠传递脚本和日志参数。用 `9d161d0b` 的运行时升级同一工程后，`project.snapshot_asset_state` 在保存的关卡中读到强度为 10 的定向光；随后 `project.test` 实际进入 PIE，1 项成功、0 项失败，取得 1280 × 688 的引擎截图。[部署包和引擎收据](dev10-packaging.json)

### UEEditorMCP 5.9 专用分支

已编译的独立工程用校验后的 `7405881f` 运行时重新配置 MCP。Node.js 客户端读取工程导出的 stdio 配置，发现 7 个工具、读取 7 项动作 schema，在相同 PID 的 UE 5.9 编辑器取得 887 × 585 原生 PNG、9 帧短片及对应日志。另一客户端取得关卡视口图和 10 帧短片。两段短片没有输入；带按键和过桥事件的玩法证据来自吊桥的独立运行。[跨客户端实测](dev9-independent-stdio.json) · [吊桥对照](agent-capture/README.md)

上游主线、P111 的项目分支和已安装的 UE 5.9 接口分别做了核对。公开支持分支从上游源码派生，插件按 5.9 的 JSON API 编译，并在同一 stdio 服务提供工程身份、资产导入、缩略图和采集动作。P111 的项目资产与业务模块保留在原工程。源码归档 SHA-256 为 `d3fcd819631f510cf05b11ae3a8a8d28d84645d795d964be318d31b97cca6bab`。[固定提交](https://github.com/yangskin/UEEditorMCP/commit/2fcdeaafe6fbe59344c4996b2511e64cc5ad7c57) · [部署锁](../../offline/dev-mcp.lock.json)

| 本机 Windows 实测问题 | 处理及复核 |
| --- | --- |
| 同步 FBX 导入触发游戏线程 TaskGraph 的递归保护 | 改为在后续帧导入。MCP 返回操作 ID，重复请求可续查，导入结束返回 240 个三角面。 |
| 事务保存在内存时不能判断缩略图是否持久化 | 通过另一实例重开再导出，三次导出 SHA-256 相同。另通过本地 Memory MCP 在独立进程读回图片与日志摘要。[资产结果](asset-visual-mcp/README.md) · [记忆读回](asset-visual-mcp/memory-proof.json) |
| 原生 MP4 可解码且报告零丢帧，实图仍有彩块 | 同时刻比对原生 GameViewport PNG。审阅视频使用连续 PNG 的真实采集时间，逐帧验证时间戳；滚动日志按类别分段取回，缺少预期事件会返回可处理错误。[视频和日志](agent-capture/README.md) |
| 一次性 MCP 客户端退出后，其启动的编辑器也退出 | 通过已登录用户的 Explorer 桌面打开指定工程，校验进程和工程身份。第一客户端结束后，第二客户端读到同一 PID 及对应工程。构建来源不符时返回 BuildId 不匹配。 |
| 采集子进程继承 MCP 的标准输入后卡住 | 给非交互后端使用独立的空标准输入，stdout 与 stderr 分别处理，返回结构化收据。旧插件缺少 capture 动作时，客户端能获得错误并保留 UE 进程。 |
| 长工程路径在 Windows PowerShell 5.1 写忽略规则和安装运行时时失败 | 用 235 字符的工程目录从最终 ZIP 执行两次离线 Configure，逐文件核对运行时清单；本地 Memory MCP 跨进程写读通过。另验证篡改、已有暂存目录和路径越界均返回错误并保住既有文件。 |

dev9 清单覆盖 172 个文件，包含两组离线视觉样例。上一候选 `4ba562ee` 的本机和云端 Windows 归档逐一相同，但两个新工程的真实编译都在进入 UBT 前失败。修复后扩展路径用于文件读写，PowerShell 5.1 宿主接收普通路径。路径过长时，服务逐文件校验并临时复制受控运行时，仍将原工程交给 UE。短、长路径负例均要求实际到达引擎发现步骤。[旧候选云端归档](dev9-cloud-4ba562.json)

C++ Skill 通过同一服务的 `project.generate_cpp_database` 请求生成指定工程源文件的编译数据库。在独立的 UE 5.9 工程实测生成 `RelaySeedEditor` 的记录，核对 `compile_commands.json` 中的源文件与请求一致。下表为修复后重新构建的候选。

| dev9 交付物 | SHA-256 |
| --- | --- |
| `PlayableRelay-0.2.0.dev9.zip` | `7405881f7a8ef9f8d8989b3a8db13acb57683b3383a944e226a142cf8587fe48` |
| `playablerelay-init-0.2.0.dev9.zip` | `cdcde15210a62edb7264ac2e82ba712b2cf8bdfbcacd42eb57325016a018f6b0` |
| `playablerelay-remote-deploy-0.2.0.dev9.zip` | `796b40b6bbbf9f0a93b12520f930c5cc300862bb6ae2aa9353d8befd6374ad5f` |

`2f5a5b` 候选在托管 Windows 与开发机分别构建，三份归档逐一同摘要。该候选通过环境、Git 历史与恢复、升级回滚、新工程 UE 5.9 Editor 编译和编译数据库验收。235 字符工程目录实测配置、Memory 跨进程读写、schema 及缺引擎错误；其视觉调用只测试了派发。[该候选包与环境记录](dev9-packaging-2f5a5b.json) · [云端归档对照](dev9-cloud-2f5a5b.json) · [Windows PR 回归](https://github.com/yangskin/PlayableRelay/actions/runs/46861962516)

随后独立 Node 客户端实录 9 张原始引擎 PNG，FFmpeg 打开带 Windows 扩展路径的清单时丢失了相对帧目录，录像生成失败。`7405881f` 调整媒体进程使用的工作目录和帧路径。逐帧校验该失败现场并重新编码，得到 9 帧、960 × 516 的视频，最大时间误差为零。另在短路径和超过 275 字符的目录验证了实际编码、解码和时间戳。两个 runtime 逐文件比较，只有 `tools/ue_mcp_capture.py` 和它的清单摘要发生变化。

最终 dev9 的环境、历史、升级、媒体和长路径回归均通过。恢复克隆通过该版本的 `project.test`，得到 1280 × 688 实际 PIE 截图。云端 Windows 与本机的三份归档逐个校验一致。[包与环境](dev9-packaging.json) · [编译和恢复克隆](dev9-editor-recovery.json) · [云端构建对照](dev9-cloud-archives.json) · [独立客户端](dev9-independent-stdio.json)

随后从同一份 dev9 ZIP 新建并编译了独立工程。通过工程 MCP 导入 240 个三角面的 FBX，渲染预览，并在重开编辑器后读回 64 × 64 的自定义缩略图。只读导出前后资产文件 SHA-256 相同。独立 Node 客户端取得 9 帧视频，另一客户端取得 10 帧。首次脚本在编辑器启动时遇到并发请求退出；后续按同一工程和进程身份接续完成。完整收据保留了中断及恢复过程。[新工程实测](dev9-independent-stdio.json)

另从吊桥工程源文件第 46 行调用的 `SetCollisionEnabled` 出发，通过 `project.generate_cpp_database` 生成编译数据库，再用 clangd 找到 UE 5.9 `PrimitiveComponent.h` 第 2034 行的声明。[源代码定位实测](dev10-cpp-navigation.json)

### dev8 历史基线

下表为 dev8 历史候选包。源码为 `e2c89bff7de0454826c25beda4aeec9abbb99889`。本机与独立云端 Windows 生成的三份 ZIP 逐一同哈希，远端实机也已接收并重新计算三份摘要。[云端构建产物](https://github.com/yangskin/PlayableRelay/actions/runs/46831560017)

| 文件 | SHA-256 |
| --- | --- |
| `PlayableRelay-0.2.0.dev8.zip` | `ccffb553e18796511cbe44712077c29e6eddf40f2ec078d76e5b72bccb0fd54d` |
| `playablerelay-init-0.2.0.dev8.zip` | `d6f6d6e5e100d0fcdace1b83b5b9d841778f70188ca450abfbdd9afa2a0c8869` |
| `playablerelay-remote-deploy-0.2.0.dev8.zip` | `b6547636bfbe6b0dd515a185596e4e8e6e00a0fbe1de0b0c86d641492daed462` |

| Windows 试玩 ZIP | 游戏工程提交 | SHA-256 |
| --- | --- | --- |
| `Drawbridge-v1-shareable.zip` | `8b86a904c75a8c5980547b29294ad8c1473314ad` | `495db3878ae2b10fb5a0d7c8cf6f24219ea29cdc35543c313a1a5708a9bc365b` |
| `Drawbridge-v2-shareable.zip` | `448005f0191cc9dc9b5af541ed443468c670a301` | `089188dc06f78c34b56449f50479dd5c7fa9d1e792c959cbbb108c7f93d11ee5` |

两版游戏提交可分别取回。第二版修正了向右的屏幕移动方向，并使可见铰链与可行走桥面同步。逐文件比较两个提交，`RelayStart` 地图、`BP_Drawbridge` 蓝图、中文命名文档和对象对照表的 Git 对象摘要逐一相等。[版本比较](drawbridge/version-comparison.json)

### 无编辑器 Windows 试玩台账

| 现场 | 处理与实测结果 |
| --- | --- |
| 较大的私有草稿附件上传中断 | `tests/publish_playtest_parts.ps1` 按摘要复用服务端已接受的分片，缩小其余分片。103 片全部校验，本机逐片读回对照原始字节，云端重组后再验整包 SHA-256。 |
| GitHub 只读作业下载私有草稿返回 HTTP 403 | 单独的下载作业只读取附件并校验摘要，再交给另一台只读 Windows 执行。实测已取回完整 v1。[取件与首次启动](https://github.com/yangskin/PlayableRelay/actions/runs/46836865117) |
| v1 正常退出，截图仅显示 HUD | 用无编辑器 Windows 的 D3D12 WARP 运行相同 ZIP。两次都载入 `RelayStart` 和 `DrawbridgeGameMode`，提前和延后八次引擎 tick 的截图字节相同。场景区域 6,400 个采样点全部为黑，画面验收失败。本机正常显卡和本机 D3D12 WARP 同一包均有 601 个明亮采样点。云端差异的原因尚未确定。[原始结果](drawbridge/standalone-v1/clean-windows.json) · [对照数据](drawbridge/standalone-v1/render-comparison.json) · [复测作业](https://github.com/yangskin/PlayableRelay/actions/runs/46838015072) |
| 无编辑器云端 Windows 需要可见场景的验收路径 | 在同一自动化中选择 `renderer=warp-d3d11`，以 D3D11 SM5 和 Microsoft Basic Render Driver 运行原始 v1。43.4 秒后正常退出。1024×576 截图呈现两岸平台、角色和阴影，场景区域 6,400 个采样点中有 601 个达到亮度阈值。此项只检查启动与画面。[正式作业](https://github.com/yangskin/PlayableRelay/actions/runs/46839487566) · [实际截图](drawbridge/standalone-v1/clean-windows-d3d11.png) · [运行结果](drawbridge/standalone-v1/clean-windows-d3d11.json) |

dev8 的 PowerShell 5.1 本机回归覆盖初始化、工程 API、WorkBuddy 项目级 Skill 文件安装、Win64 编译探针、本地 Git 历史与恢复，以及从 dev5、dev6 分别升级。独立测试工程还验证了私有 Git/LFS 克隆和恢复，在缺少引擎的测试条件下保留全部已成功的环境步骤与真实提交。[云端 Windows 发布回归](https://github.com/yangskin/PlayableRelay/actions/runs/46833700473)

## 远端 WorkBuddy 基线

吊桥基线中同一次自动化运行包含故障注入和恢复后的两次输入。HUD 均显示 `OPEN - CROSS NOW`，可对照视口内的桥面。[故障画面](drawbridge/open-bridge-missing.png) · [恢复后的画面](drawbridge/open-bridge-visible.png)

WorkBuddy 5.11.3 使用默认 Hy4 flash，从解压目录读取 `playablerelay-init` 并在独立新工程完成点击方块任务。独立 Skill 是 `0.2.0.dev5`，SHA-256 为 `6031081bc6524e62bd7eac8ec5e36513bbde5b85550cb8d6fbdfe072e3c24c40`。工程提交为 `b2231f56bbcfc694ad505e498a0094b2f0f2d105`。Automation 的 `PlayableRelay.Seed.Play` 成功 1 项、失败 0 项。

点击前、后两张实际视口图均为 1280×722，SHA-256 分别为 `8d49df9854bbc4476e8672852edbe6c828ca4947d47b9d7b090e79bcb2a57009` 和 `2db4e81de45784d9ca56ef5c2e1083f323453f69e04ccd69c52864ddafcc1a4b`。运行库版本警告、首次防火墙提示和 UE 5.9 的编译签名问题见远端台账。此前的 3D 贪吃蛇已在两台机器独立创建和试玩。[远端故障记录](../../skills/playablerelay-remote-deploy/references/remote-incidents.md) · [贪吃蛇双机验收](ue59-snake.md)

2026-12-03，远端访问私有构建制品时收到 404。发送端提供限时只读地址，接收端核对了 9,256,939 字节归档和三个组件的 SHA-256。远端 WorkBuddy 正常打开 dev12 测试工作区，默认模型 Hy4 flash 读取项目内的 `.codebuddy/skills/playablerelay-init/SKILL.md`，得到吊桥工程计划并编译通过。WorkBuddy 将只读观测结果写入任务 `drawbridge-observe-timing`，远端 Codex 从工程 Memory 读回基线后独立进入 PIE 并复核三项参数。新任务里从“更多操作 → 技能”搜索 `playablerelay`，5.11.3 显示“未找到技能”。[远端收件及执行记录](dev12-workbuddy.json)

### 在另一个工程占用编辑器端口时验收吊桥

1. `provision-project` 停在 `editor-mcp` 时，先保留返回的阶段结果。通过 `project.open_editor` 和工程身份检查确认监听者。远端 55558 的使用者是上一次方块测试的编辑器，该旧插件只接受 `force` 参数，无法校验关闭请求的目标 PID。保留原项目的端口与配置。[动作与错误码](../project-api.md)
2. 对需要验证玩法的新工程，使用它自己的 UEEditorMCP 调用 `project.test`，保留本次运行 ID 和报告目录。在报告中核对完整测试名 `PlayableRelay.Drawbridge.Play`、成功与失败数及过桥断言。独立运行自动化时，先前工程的监听端口可以保持占用。
3. 已登记的 dev12 工程在启动 UE 前可能报 `Read-RelayJson` 缺失。dev13 修正了独立 MCP 宿主读取工程登记文件时的依赖。本机从修正版 ZIP 运行上述动作，真实吊桥 PIE 通过 1 项、失败 0 项，两次地图摘要一致。[修正版实测](dev13-registered-pie.json) · [引擎截图](drawbridge/dev13-registered-pie.png)
4. 交给下一客户端时只提供工程和任务名。正常连接到目标编辑器后，第一客户端用 `project.record_actor_properties` 保存实例字段，第二客户端用 `project.compare_actor_properties` 从工程 Memory 取回基线并重新读取实例。若改由独立 PIE 观测，记录两次不同的运行 ID、关卡、实例及属性，在结果中注明取值途径。每次核对原地图摘要。[已验证的 MCP 参数交接](dev12-mcp-handoff.json)

本机另用创作工程副本验证了手调资产。复核客户端只凭任务名从原生 Memory 取回两项材质绑定及原始收据，重新用 UE 5.9 读取骨骼网格，木、铁两槽逐项匹配，网格、骨架和地图的摘要均保持一致。作为反例，旧种子的一次属性写入曾返回 `crash_prevented`。重新打开后，`DirectionalLight_0.NetPriority` 实际为 1，Memory 中为 4.25，比较动作返回 `actor_properties_changed` 并保留原基线。持久化验收应以重开后读回的值为准。[手调材质实测](dev13-saved-material-handoff.json) · [属性差异实测](dev11-actor-handoff.json)

### dev13 在空工作区完成部署与吊桥试玩

2026-12-03，远端 WorkBuddy 5.11.3 沿用默认 Hy4 flash，从空工作区通过对话读取旁边已校验的初始化 Skill。首次部署和独立复验各自返回 `ready`，环境、工程、SDD、Skills、Memory、Git 服务、构建、编辑器 MCP 和试玩全部通过。随后，同一客户端发现工程的 `project.test` schema 并另跑一次吊桥。UE 报告为 1 项成功，0 项失败，0 条警告。可见桥面过桥、不可见碰撞面反例、A/B 时机与重试均有记录。私有 Gitea 独立克隆恢复了与 LFS 对象相符的 20,625 字节地图。[核验数据](dev13-release.json) · [远端 UE 画面](drawbridge/dev13-workbuddy-pie.jpg)

## 本地任务记忆与服务端任务同步

dev8 默认生成当前 Windows 用户的匿名 Memory ID，关闭 LLM 与自动整理的 LLM 调用。Gitea 保存工程提交和纳入版本管理的共享 journal。Lisp SOP 用本地 Memory MCP 保存步骤与证据。团队任务板由单独部署的 Memory Hub 提供。[部署实测](task-sync.json) · [Lisp SOP](../lisp-sop.md)

在隔离工程通过发布入口调用了原生 `memory_task_sync`，请求为 `{"action":"sync"}`。退出码为 1，返回 `ok=false`、`error=task_hub_required`、`hub_connection.status=disabled` 和 `task_outbox_failures=0`。同一工程的 Lisp SOP 已通过本地 Memory MCP 写入定义、步骤和检查点，由独立进程读取并核对证据。真正的远端接受需要已配置的服务端返回相应结果。[工程任务记忆](../task-memory.md) · [固定版上游实现](https://github.com/yangskin/Memory/blob/46e1a084f1099b9f7c713bf67c610971efd58be0/servers/memory_server/memory_task_sync.py)

任务 `typed-history-v1` 在 Git 提交 `c25e43caa567df2aef7b9f5ac9ae7995fa332052` 上实际运行至完成，从原生记忆读回 `procedure`、`validation_result` 和 `handoff`。另建克隆，只由 Git 带入项目共享 journal，新建本机索引。没有旧 SQL、个人 activeContext 或 SOP 源文件时可取回原定义。缺少步骤日志时返回 `evidence_missing`，提供所需日志、核对摘要后才返回 `complete`。[复现实验](../../tests/sop_integration.py)

真实吊桥工程的任务 `drawbridge-playtest-v2` 绑定提交 `dc12c0bc1e11a01d2ad9a0b119a72ad8c5cb49b4`。第一步按中文查到唯一实例 `BP_Drawbridge_C_0`，第二步在 PIE 通过 `PlayableRelay.Drawbridge.Play`，第三步从该提交打包。续跑复查了前两步的原始证据。独立进程的 `sop-status` 返回 `complete`。随后启动独立游戏才发现材质问题，发行检查也在 EXE 中发现了本机构建路径。这个中间包仅保存在工程测试机。[原生 SOP 读回结果](drawbridge/sop-v2.json)

固定版上游在检查 Hub 前处理 `outbox` 和 `outbox_dismiss`，它们只操作本机队列。任务板的读取、创建、分派和同步均需远端服务。远端根据设备凭据确定操作者。工程的默认 Memory 用户 ID 用于本地记忆。回归覆盖关闭同步、缺少注册资料、服务不可达三种情况。排队分支使用一次性测试凭据和合成的既有能力确认状态。

独立云端验收启动了固定版本的原版 Memory Hub 和 PostgreSQL 16。服务通过 HTTPS 接受创建、分派和领取，返回 `status=accepted`、`authoritative=true`。同一条创建命令重复提交返回幂等结果。第二个原生 MCP 进程用同一测试设备身份读回任务、同步列表和历史。测试结束后临时服务随作业回收。实际创作者工程的团队 Hub 连接仍待单独验证。[默认工程和临时服务实测结果](task-sync.json) · [原版服务 CI 及日志](https://github.com/yangskin/PlayableRelay/actions/runs/46828207240)
