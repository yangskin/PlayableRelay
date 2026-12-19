# 通过 Memory MCP 接续 Lisp SOP

日常验收和编辑器试玩默认不打包。执行或接续 SOP 前先检查步骤，只有明确要求打包、发布游戏或交付独立试玩版时才运行 `windows-playtest` 或含 `package-playtest` 的流程。Agent 从工程内的 `.playablerelay/runtime/relay.cmd` 调用以下动作。用户无需安装 Lisp，也无需提供 LLM 密钥。

SOP 中的 UE 步骤通过工程 UEEditor MCP stdio 通道执行命名工作流；`relay.cmd` 是客户端别名，记忆读写仍由 Memory MCP 处理。先读取安装版本的动作 schema；缺动作、连接或安全关闭能力时保留失败与恢复信息，不能通过直接启动编辑器脚本绕过。迁移中以实际测试与返回为准。

| 动作 | 输入 | 返回 |
| --- | --- | --- |
| `sop-validate` | `-SopFile <文件>` | 校验定义，列出有序步骤与参数 |
| `sop-run` | `-Project <描述文件> -Name <任务标识> -SopFile <文件>` | 在 Memory MCP 登记定义和起始提交，运行各步骤，记录可复核结果 |
| `sop-status` | `-Project <描述文件> -Name <任务标识>` | 从 Memory MCP 读取已完成步骤、证据引用和下一步 |

续跑时对同一工程、同一任务执行 `sop-run`，可省略 `-SopFile`。脚本从记忆中取回原定义，核对已完成步骤的文件摘要，然后从下一步继续。某一步执行失败后，`sop-status` 的 `lastFailure` 给出步骤、尝试次数、错误码、原因和恢复方法。任务标识使用小写英文字母、数字和连字符。同一任务绑定开始时的 Git 提交，仅提交工程记忆后仍可接续。修改玩法、资产或 SOP 后，保存新提交并用新任务名运行。

以下是明确要求交付独立 Windows 试玩包时的示例。

```lisp
(sop bridge-playtest 1
  (step locate (find-object :name "吊桥" :map "/Game/Maps/RelayStart"))
  (step play (test))
  (step deliver (package-playtest :controls "Design/Playtest.md")))
```

第一项是 SOP 名称，第二项是版本。每个 `step` 有独立标识和一个已登记的操作。`find-object` 要求唯一候选，`test` 要求真实 PIE 报告与截图，`package-playtest` 检查交付 ZIP 的提交、游戏启动文件和内容摘要。还可使用 `build`、`history`。工程内成品与步骤日志位于 `Saved/PlayableRelay/SopRuns/<任务标识>/`。跨设备交接时按需转移日志、试玩 ZIP 和截图，并核对摘要。

默认通过本地 `memory_write` 保存记录和检查点，通过 `memory_read` 检索和读回。同一台机器上的客户端复用同一个用户标识。换机器时先通过工程的版本管理传递共享的 `memory-bank`，再在新工作区配置本机的 Memory MCP，并复制本次所需的证据文件。缺少证据时脚本会指出路径。

SOP 定义保存为原生 `procedure` 记录，其中包含完整 Lisp 文本和工程提交。每一步的证据为 `validation_result`，失败为 `incident`，完成后有 `handoff` 记录和检查点。它们共用同一 `task_id`。记录检索也兼容先前版本留下的决定记录。

任务板、任务创建、分派和同步需要单独部署的 Memory Hub。设备须先在服务端注册，工程须启用 `project_shared` 同步。默认工程执行 `memory_task_sync` 的 `sync` 操作会收到 `task_hub_required`，Agent 可以继续本地 SOP。`outbox` 和 `outbox_dismiss` 只操作本机待发队列。对于此前已确认支持任务命令的同一 Hub，`report` 和 `submit` 遇到可重试的连接故障时可能进入队列。收到 `status=queued`、`authoritative=false` 时向调用者报告「等待远端确认」。[任务记忆与错误处理](task-memory.md)


具名测试可写为 `(test :test-name "HarborGame.Acceptance.Play")`。运行器保存引擎报告并校验实际测试名，若该测试产生截图也会记录其摘要。`capture-gameplay`、`snapshot-asset-state`、`reimport-static-mesh`、`record-actor-properties` 和 `compare-actor-properties` 接受 `:request "Design/请求.json"`。JSON 对象使用相应项目 MCP 动作的字段。重导后可以继续比较或截图。打包前请先保存新的工程提交并开启对应版本的交付 SOP。
