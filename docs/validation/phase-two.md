# 第二阶段验收记录

本轮在 UE 5.9.0（CL 60738873）开发分支上实现吊桥案例。以下记录分别对应计划中的 B01–B09。标明为人工的项目需要实际参与者留下结果。[开发计划](https://chatgpt.com/space/page_d4cbe096cb2c8191ac315a946e255bfb)

| 项目 | 已取得的证据 | 待补证据 |
| --- | --- | --- |
| B01 中文定位与共用规则 | 吊桥的中文称呼、地图实例、蓝图和 Details 参数均已写入工程。按名称查询已保存的关卡可取得实际实例。 | 新人在编辑器里找到同一个对象。 |
| B02 工具与任务记忆 | 远端 WorkBuddy 默认模型完成过新建方块工程。本机吊桥工程在没有 Hub 的情况下运行完整 Lisp SOP，另一进程从原生 Memory MCP 读回三个步骤及证据摘要。[吊桥 SOP 记录](drawbridge/sop-v2.json) | 在远端 WorkBuddy 用本轮 Skill 接续吊桥工程，并核对创作者确认的参数。 |
| B03 两种机关时机 | 离线浏览器中的真实输入覆盖了 A 的失败和成功、B 的成功。已保存参数、操作事件、可复用模型和所选 B。另一位 Agent 在 UE 5.9 复现了 B 的过桥流程，同时验证了 A 的时机。[原型](../../examples/drawbridge/Prototype/index.html) · [UE 复现](drawbridge/skeletal-play.json) | 已验证计划中的演示和复现。当前 B 是自动比较的选择。 |
| B04 稳定机关与原生扩展 | 最终工程的 Epic 原生 UE MCP 只读列出 106 个工具集，并成功描述 26 个 Editor、Blueprint 和自动化工具集；UBT 编译数据库与 clangd 实测定位到 UE 5.9 `PrimitiveComponent.h` 第 2034 行的 `SetCollisionEnabled`。[工具清单](drawbridge/native-mcp.json) | 最终发布包的独立复测。 |
| B05 可见状态与逻辑 | 同一 PIE 中，真实 E/D 输入先走过不可见但仍有碰撞的桥，再以相同输入走过恢复可见的桥。脚下射线命中桥面，世界 +X 在屏幕向右。开发机独立 EXE 同样通过输入复放，开桥与到达对岸各有一张 1024×576 截图。[缺失画面](drawbridge/skeletal-bridge-missing.png) · [恢复画面](drawbridge/skeletal-bridge-visible.png) · [PIE 证据](drawbridge/skeletal-play.json) | 首次独立复放发现木、铁材质缺少骨骼网格使用标志，打包画面中的桥为灰白色。 |
| B06 三种素材入口 | 本地 PowerShell API 验证了占位、已有素材、中文描述和本地参考图。UE 在同一网格引用上从 240 三角形重导为 288，并保留手调材质、碰撞和位置。另在同一实例、相机和灯光下切换两个预览网格，得到两张 1280×720 实际截图。相隔 8 像素采样的 14,400 个点中有 1,258 个超过差异阈值。独立新工程重开复查通过。[重导](../../examples/drawbridge/Art/ue-validation.json) · [木铁外观](../../examples/drawbridge/Art/ue-preview-v1.png) · [石铜外观](../../examples/drawbridge/Art/ue-preview-v2.png) · [新工程快照](../../examples/drawbridge/Art/ue-snapshot-second-project.json) | 视觉 Automation 通过 1 项，带有接口弃用、首次截图缺少基准及着色器工作进程启动慢的警告。 |
| B07 可编辑动作 | 在同一个骨架和网格上仅重导动作，采样姿态改变。UE 5.9 真实 PIE 验证了骨骼桥面的抬起和开启，碰撞跟随桥面转动，实际 Pawn 通过及 R 重试均成功。[导入报告](../../examples/drawbridge/Art/ue-validation.json) · [玩法证据](drawbridge/skeletal-play.json) | 独立包复放结果列入 B08。 |
| B08 独立 Windows 试玩 | 可分发的 v1 来自提交 `8b86a904c75a8c5980547b29294ad8c1473314ad`，文件名 `Drawbridge-v1-shareable.zip`，349,787,250 字节，SHA-256 为 `495db3878ae2b10fb5a0d7c8cf6f24219ea29cdc35543c313a1a5708a9bc365b`。在开发机解压并启动 `RelaySeed.exe`，实际载入 `RelayStart` 和 `DrawbridgeGameMode`，取得 1024×576 渲染截图并以 0 退出。 | 第二版及无编辑器参与者的真实反馈。 |
| B09 能力提取 | dev5 → dev6 的按项更新、回滚及重新应用已复验，保留本地定制。独立空工程实际载入资产，重开后读回了碰撞及静态、骨骼网格材质槽。[复查记录](../../examples/drawbridge/Art/ue-snapshot-second-project.json) | dev7 最终交付摘要。 |

## 远端 WorkBuddy 基线

吊桥基线中同一次自动化运行包含故障注入和恢复后的两次输入。HUD 均显示 `OPEN - CROSS NOW`，可对照视口内的桥面。[故障画面](drawbridge/open-bridge-missing.png) · [恢复后的画面](drawbridge/open-bridge-visible.png)

WorkBuddy 5.11.3 使用默认 Hy4 flash，从解压目录读取 `playablerelay-init` 并在独立新工程完成点击方块任务。独立 Skill 是 `0.2.0.dev5`，SHA-256 为 `6031081bc6524e62bd7eac8ec5e36513bbde5b85550cb8d6fbdfe072e3c24c40`。工程提交为 `b2231f56bbcfc694ad505e498a0094b2f0f2d105`。Automation 的 `PlayableRelay.Seed.Play` 成功 1 项、失败 0 项。

点击前、后两张实际视口图均为 1280×722，SHA-256 分别为 `8d49df9854bbc4476e8672852edbe6c828ca4947d47b9d7b090e79bcb2a57009` 和 `2db4e81de45784d9ca56ef5c2e1083f323453f69e04ccd69c52864ddafcc1a4b`。运行库版本警告、首次防火墙提示和 UE 5.9 的编译签名问题见远端台账。此前的 3D 贪吃蛇已在两台机器独立创建和试玩。[远端故障记录](../../skills/playablerelay-remote-deploy/references/remote-incidents.md) · [贪吃蛇双机验收](ue59-snake.md)

## 无 Hub 的任务记忆

在隔离工程通过发布入口调用了原生 `memory_task_sync`，请求为 `{"action":"sync"}`。退出码为 1，返回 `ok=false`、`error=task_hub_required`、`hub_connection.status=disabled` 和 `task_outbox_failures=0`。同一工程的 Lisp SOP 已通过本地 Memory MCP 写入定义、步骤和检查点，由独立进程读取并核对证据。真正的远端接受需要已配置的服务端返回相应结果。[工程任务记忆](../task-memory.md) · [固定版上游实现](https://github.com/yangskin/Memory/blob/46e1a084f1099b9f7c713bf67c610971efd58be0/servers/memory_server/memory_task_sync.py)

任务 `typed-history-v1` 在 Git 提交 `c25e43caa567df2aef7b9f5ac9ae7995fa332052` 上实际运行至完成，从原生记忆读回 `procedure`、`validation_result` 和 `handoff`。另建克隆，只由 Git 带入项目共享 journal，新建本机索引。没有旧 SQL、个人 activeContext 或 SOP 源文件时可取回原定义。缺少步骤日志时返回 `evidence_missing`，提供所需日志、核对摘要后才返回 `complete`。[复现实验](../../tests/sop_integration.py)

真实吊桥工程的任务 `drawbridge-playtest-v2` 绑定提交 `dc12c0bc1e11a01d2ad9a0b119a72ad8c5cb49b4`。第一步按中文查到唯一实例 `BP_Drawbridge_C_0`，第二步在 PIE 通过 `PlayableRelay.Drawbridge.Play`，第三步从该提交打包。续跑复查了前两步的原始证据。独立进程的 `sop-status` 返回 `complete`。随后启动独立游戏才发现材质问题，发行检查也在 EXE 中发现了本机构建路径。这个中间包仅保存在工程测试机。[原生 SOP 读回结果](drawbridge/sop-v2.json)

固定版上游在检查 Hub 前处理 `outbox` 和 `outbox_dismiss`，它们只操作本机队列。任务板的读取、创建、分派和同步均需远端服务。远端根据设备凭据确定操作者。工程的默认 Memory 用户 ID 用于本地记忆。回归覆盖关闭同步、缺少注册资料、服务不可达三种情况。排队分支使用一次性测试凭据和合成的既有能力确认状态。

独立云端验收启动了固定版本的原版 Memory Hub 和 PostgreSQL 16。服务通过 HTTPS 接受创建、分派和领取，返回 `status=accepted`、`authoritative=true`。同一条创建命令重复提交返回幂等结果。第二个原生 MCP 进程用同一测试设备身份读回任务、同步列表和历史。测试结束后临时服务随作业回收。实际创作者工程的团队 Hub 连接仍待单独验证。[原版服务 CI 及日志](https://github.com/yangskin/PlayableRelay/actions/runs/46828207240)
