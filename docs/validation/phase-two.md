# 第二阶段验收记录

本轮在 UE 5.9.0（CL 60738873）开发分支上实现吊桥案例。以下记录分别对应计划中的 B01–B09。标明为人工的项目需要实际参与者留下结果。[开发计划](https://chatgpt.com/space/page_d4cbe096cb2c8191ac315a946e255bfb)

| 项目 | 已取得的证据 | 待补证据 |
| --- | --- | --- |
| B01 中文定位与共用规则 | 吊桥的中文称呼、地图实例、蓝图和 Details 参数均已写入工程。dev8 实测中文名称命中 1 个实例、重名时返回 2 个候选、缺失时返回 0 个，再按实例路径唯一定位，测试后工程干净。[查询与恢复实测](dev8-editor.json) | 新人在编辑器里找到同一个对象。 |
| B02 工具与任务记忆 | 远端 WorkBuddy 默认模型完成过新建方块工程。本机吊桥工程在没有 Hub 的情况下运行完整 Lisp SOP，另一进程从原生 Memory MCP 读回三个步骤及证据摘要。[吊桥 SOP 记录](drawbridge/sop-v2.json) | 在远端 WorkBuddy 用本轮 Skill 接续吊桥工程，并核对创作者确认的参数。 |
| B03 两种机关时机 | 离线浏览器中的真实输入覆盖了 A 的失败和成功、B 的成功。已保存参数、操作事件、可复用模型和所选 B。另一位 Agent 在 UE 5.9 复现了 B 的过桥流程，同时验证了 A 的时机。[原型](../../examples/drawbridge/Prototype/index.html) · [UE 复现](drawbridge/skeletal-play.json) | 已验证计划中的演示和复现。当前 B 是自动比较的选择。 |
| B04 稳定机关与原生扩展 | Epic 原生 UE MCP 列出 106 个工具集，其中 26 个 Editor、Blueprint 和自动化工具集已取得描述。UBT 编译数据库与 clangd 定位到 UE 5.9 的 `PrimitiveComponent.h` 第 2034 行。dev8 种子经独立恢复后再次编译并进入 PIE。吊桥的原生触发、脚下碰撞和实例参数另有工程内复放证据。[工具清单](drawbridge/native-mcp.json) · [吊桥复放](drawbridge/skeletal-play.json) | 编译日志仍有 `InputKey` 弃用警告。 |
| B05 可见状态与逻辑 | 同一次 PIE 用相同输入先走过不可见但仍有碰撞的桥，再走过恢复可见的桥。脚下射线命中桥面。独立包另发现木、铁材质缺少骨骼网格使用标志，已保存修正并重新烘焙。开桥与到岸两张画面分别检查木色区域和玩法断言。[缺失画面](drawbridge/skeletal-bridge-missing.png) · [恢复画面](drawbridge/skeletal-bridge-visible.png) · [独立包实测](drawbridge/standalone-v2/README.md) | 修正后的同一 ZIP 首次运行两张图的桥面仍近黑，随后默认设置下多次呈现木色。首次差异的原因尚未确定。 |
| B06 三种素材入口 | 占位、已有素材、中文描述和本地参考图均有实测。UE 5.9 在 RelayStart 原有灯光和固定相机下，原位重导同一组件的网格，三角形从 240 变为 288。两版 FBX 的导入槽顺序变化，已按来源槽名保住木桥面和铁边框的手调材质、位置与碰撞。未知槽名在赋值前返回恢复提示。两张截图来自同一场景。[槽名与截图](drawbridge/reimport-slots/README.md) · [新工程重开](../../examples/drawbridge/Art/ue-snapshot-second-project.json) | 此项编辑器自动化成功 1 项、错误 0 项，带 5 条警告。玩法 PIE 和独立游戏画面另列 B05、B07、B08。 |
| B07 可编辑动作 | 在同一个骨架和网格上仅重导动作，采样姿态改变。UE 5.9 真实 PIE 验证了骨骼桥面的抬起和开启，碰撞跟随桥面转动，实际 Pawn 通过及 R 重试均成功。[导入报告](../../examples/drawbridge/Art/ue-validation.json) · [玩法证据](drawbridge/skeletal-play.json) | 独立包复放结果列入 B08。 |
| B08 独立 Windows 试玩 | 已保留 v1 和 v2，可按下表校验。两版都在开发机解压并启动过。v2 从新目录以默认渲染器启动，通过 R/E/D 输入复放，脚下射线命中桥面，角色到达右岸。v1 在无编辑器云端 Windows 载入关卡并以 0 退出，软件渲染画面检查失败。[v2 试玩](drawbridge/standalone-v2/README.md) · [v1 云端截图](drawbridge/standalone-v1/initial-hud-only.png) | 云端软件渲染的场景区全黑。尚缺一位未安装 UE 编辑器的试玩者运行并提交真实反馈。 |
| B09 能力提取 | 材质覆盖恢复按导入槽名匹配，已随 dev8 提供给新工程。独立空白工程重开后读回碰撞及材质槽。dev5 和 dev6 分别向 dev8 更新、回滚并重新应用，工程地图及自定义 Skill 文件的摘要保持一致。[第二工程复查](../../examples/drawbridge/Art/ue-snapshot-second-project.json) · [槽位方法](drawbridge/reimport-slots/README.md) | dev8 为私有验收候选包。 |

## 本轮候选包和试玩版本

候选包源码为 `e2c89bff7de0454826c25beda4aeec9abbb99889`。本机与独立云端 Windows 生成的三份 ZIP 逐一同哈希，远端实机也已接收并重新计算三份摘要。[云端构建产物](https://github.com/yangskin/PlayableRelay/actions/runs/46831560017)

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

dev8 的 PowerShell 5.1 本机回归覆盖初始化、工程 API、WorkBuddy 项目级 Skill 文件安装、Win64 编译探针、本地 Git 历史与恢复，以及从 dev5、dev6 分别升级。独立测试工程还验证了私有 Git/LFS 克隆和恢复，在缺少引擎的测试条件下保留全部已成功的环境步骤与真实提交。[云端 Windows 发布回归](https://github.com/yangskin/PlayableRelay/actions/runs/46833700473)

## 远端 WorkBuddy 基线

吊桥基线中同一次自动化运行包含故障注入和恢复后的两次输入。HUD 均显示 `OPEN - CROSS NOW`，可对照视口内的桥面。[故障画面](drawbridge/open-bridge-missing.png) · [恢复后的画面](drawbridge/open-bridge-visible.png)

WorkBuddy 5.11.3 使用默认 Hy4 flash，从解压目录读取 `playablerelay-init` 并在独立新工程完成点击方块任务。独立 Skill 是 `0.2.0.dev5`，SHA-256 为 `6031081bc6524e62bd7eac8ec5e36513bbde5b85550cb8d6fbdfe072e3c24c40`。工程提交为 `b2231f56bbcfc694ad505e498a0094b2f0f2d105`。Automation 的 `PlayableRelay.Seed.Play` 成功 1 项、失败 0 项。

点击前、后两张实际视口图均为 1280×722，SHA-256 分别为 `8d49df9854bbc4476e8672852edbe6c828ca4947d47b9d7b090e79bcb2a57009` 和 `2db4e81de45784d9ca56ef5c2e1083f323453f69e04ccd69c52864ddafcc1a4b`。运行库版本警告、首次防火墙提示和 UE 5.9 的编译签名问题见远端台账。此前的 3D 贪吃蛇已在两台机器独立创建和试玩。[远端故障记录](../../skills/playablerelay-remote-deploy/references/remote-incidents.md) · [贪吃蛇双机验收](ue59-snake.md)

后续实机已打开旧方块工程。将 dev6 放入独立工作区的项目级技能目录后，WorkBuddy 显示“选择打开方式”，说明项目配置可能自动执行。现场停留在该提示。dev8 已核验收件，WorkBuddy 原生技能发现、默认模型接续吊桥及其工程结果仍待实测。

## 本地任务记忆与服务端任务同步

dev8 默认生成当前 Windows 用户的匿名 Memory ID，关闭 LLM 与自动整理的 LLM 调用。Gitea 保存工程提交和纳入版本管理的共享 journal。Lisp SOP 用本地 Memory MCP 保存步骤与证据。团队任务板由单独部署的 Memory Hub 提供。[部署实测](task-sync.json) · [Lisp SOP](../lisp-sop.md)

在隔离工程通过发布入口调用了原生 `memory_task_sync`，请求为 `{"action":"sync"}`。退出码为 1，返回 `ok=false`、`error=task_hub_required`、`hub_connection.status=disabled` 和 `task_outbox_failures=0`。同一工程的 Lisp SOP 已通过本地 Memory MCP 写入定义、步骤和检查点，由独立进程读取并核对证据。真正的远端接受需要已配置的服务端返回相应结果。[工程任务记忆](../task-memory.md) · [固定版上游实现](https://github.com/yangskin/Memory/blob/46e1a084f1099b9f7c713bf67c610971efd58be0/servers/memory_server/memory_task_sync.py)

任务 `typed-history-v1` 在 Git 提交 `c25e43caa567df2aef7b9f5ac9ae7995fa332052` 上实际运行至完成，从原生记忆读回 `procedure`、`validation_result` 和 `handoff`。另建克隆，只由 Git 带入项目共享 journal，新建本机索引。没有旧 SQL、个人 activeContext 或 SOP 源文件时可取回原定义。缺少步骤日志时返回 `evidence_missing`，提供所需日志、核对摘要后才返回 `complete`。[复现实验](../../tests/sop_integration.py)

真实吊桥工程的任务 `drawbridge-playtest-v2` 绑定提交 `dc12c0bc1e11a01d2ad9a0b119a72ad8c5cb49b4`。第一步按中文查到唯一实例 `BP_Drawbridge_C_0`，第二步在 PIE 通过 `PlayableRelay.Drawbridge.Play`，第三步从该提交打包。续跑复查了前两步的原始证据。独立进程的 `sop-status` 返回 `complete`。随后启动独立游戏才发现材质问题，发行检查也在 EXE 中发现了本机构建路径。这个中间包仅保存在工程测试机。[原生 SOP 读回结果](drawbridge/sop-v2.json)

固定版上游在检查 Hub 前处理 `outbox` 和 `outbox_dismiss`，它们只操作本机队列。任务板的读取、创建、分派和同步均需远端服务。远端根据设备凭据确定操作者。工程的默认 Memory 用户 ID 用于本地记忆。回归覆盖关闭同步、缺少注册资料、服务不可达三种情况。排队分支使用一次性测试凭据和合成的既有能力确认状态。

独立云端验收启动了固定版本的原版 Memory Hub 和 PostgreSQL 16。服务通过 HTTPS 接受创建、分派和领取，返回 `status=accepted`、`authoritative=true`。同一条创建命令重复提交返回幂等结果。第二个原生 MCP 进程用同一测试设备身份读回任务、同步列表和历史。测试结束后临时服务随作业回收。实际创作者工程的团队 Hub 连接仍待单独验证。[默认工程和临时服务实测结果](task-sync.json) · [原版服务 CI 及日志](https://github.com/yangskin/PlayableRelay/actions/runs/46828207240)
