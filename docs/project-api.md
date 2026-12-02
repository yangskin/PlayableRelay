# 工程部署 API

用户在对话中确认工程目录和 SDD 空间。Agent 从已激活 Skill 的 `scripts/initialize.ps1` 调用 API。独立包的 `relay.cmd` 使用相同动作名与参数。建好工程后，可使用工程内的 `.playablerelay/runtime/relay.cmd`。

| 动作 | 行为 | 成功状态 |
| --- | --- | --- |
| `plan-project` | 检查目录及已有工程的归属，列出拟执行步骤。可在只有 Windows PowerShell 的机器运行。 | `planned` |
| `provision-project` | 准备开发工具，创建工程、规格、Skills、MCP 和私有仓库，推送工程，构建并试玩。中断后对同一工程及 SDD 空间再次调用。 | `ready` |
| `verify-project` | 在已登记的工程上复查规格、Skills、Git 和两项 MCP，重新构建并运行小游戏 PIE。 | `ready` |

每个动作接收 `-ProjectDirectory` 和 `-SddSpace`。新工程使用独立空目录。相对 SDD 目录以工程根为起点；规格及验收清单写入 SDD 空间中本工程专属的子目录，绝对路径分别由 `specification` 和 `acceptanceTasks` 返回。使用线上空间时传 `https://…` 或 `page://…`，工作副本位于 `Design/SDD`。

`-EngineRoot` 指向包含 `Engine/Build/Build.version` 的 UE 5.9 安装。用 `-Offline -InstallerDirectory <目录>` 可复用离线材料。stdout 返回 UTF-8 JSON，版本为 `schema=1`。可用 `-ReportPath <文件>` 保存结果，在 `log` 指向的文件中查看详细日志。

当用户的任务是制作 3D 贪吃蛇时，Agent 在上述动作传入 `-Example snake-3d`。新工程使用该案例的 C++ 玩法、规格和验收任务。`relay.cmd test` 在已登记的贪吃蛇工程中选择 `PlayableRelay.Snake3D.Play`。续跑时可省略该参数，工具会沿用工程记录；不同案例各自使用新目录。其他新工程默认使用 `none` 和通用种子。

| 退出码 | `status` | Agent 如何继续 |
| --- | --- | --- |
| 0 | `planned`、`ready` | 执行已确认的部署，或根据 `checks` 和 `playtest` 交付。 |
| 2 | `restart-required` | 告知用户 Windows 请求重启，重启后续跑。 |
| 2 | `engine-required` | 读取 `detail`，定位正确的 5.9 安装，加 `-EngineRoot` 续跑。 |
| 2 | `sdd-sync-required` | 通过用户所选空间的连接器写入并读回两份文档，传回执复验。 |
| 1 | `failed` | 根据 `stage`、`error`、`log` 处理具体缺项，再调用报告的 `nextAction`。 |

线上 SDD 使用当前 Agent 的空间连接器。先读已有内容，在用户指定的空间创建或更新本工程的规格与验收清单。再次读取并核对各自与本地 Markdown 一致后，生成 UTF-8 JSON 回执，传给 `verify-project -SddReceipt <文件>`。回执包含用户确认的 `space`、可打开的 `specUrl` 和 `tasksUrl`，以及两个已核对文件的 `specSha256` 和 `tasksSha256`。工具将这项结果标记为 `client-readback`。

3D 贪吃蛇用 W/S、A/D、Q/E 分别控制 X、Y、Z 方向，R 重开。各工程的操作说明保存在 `Design/Gameplay.md`。MCP 客户端路径和缓存保存在当前设备。协作规则、插件源码和团队共享的项目记忆随工程提交到本地私有 Gitea。
