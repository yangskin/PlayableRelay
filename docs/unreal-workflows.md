# Unreal 通用工作流

各 Skill 按任务独立发现，可同时使用多个。UE 工程操作通过工程配置的 UEEditor MCP stdio 通道；先读工程规则、发现动作和 schema，缺少动作时报告，不经直接启动或脚本绕过。

| 类别 | Skill | 适用任务 |
| --- | --- | --- |
| 规格驱动 | `unreal-sdd` | 探索、OpenSpec 提案、实施、同步与归档 |
| 编辑器 | `unreal-editor` | Editor 生命周期、构建及自动化 |
| 脚本 | `unreal-python` | Editor Python 查询和资产操作 |
| 原生代码 | `unreal-cpp` | C++、模块与插件 |
| 可视化脚本 | `unreal-blueprint` | 蓝图组件、图表与实例 |
| 渲染 | `unreal-material` | 材质、实例与槽位 |
| 特效 | `unreal-niagara` | Niagara 系统和发射器 |
| 验证交接 | `unreal-validation` | Automation、PIE、性能、截图与证据 |
| 资产重导 | `unreal-asset-reimport` | 记录场景引用、碰撞和骨骼，在原引用上重导后比较 |

已有工程可从新发布包运行 `relay.cmd plan-update -Project "<工程>" -Capability asset-reimport`，再用相同选择执行 `update`。该项包含 Skill 与维护用辅助脚本；Agent 对 UE 的调用须经命名 MCP 动作。要撤销本次安装，从同一发布包运行 `relay.cmd rollback -Project "<工程>"`。

先发现并复用工程或客户端现有的编辑器、规格、性能与截图工具。跨客户端接续使用项目 Memory MCP 保存已确认的决定、失败、证据和下一步。早期工程的 Markdown 交接可通过 `relay.cmd handoff` 读取。[任务记忆](task-memory.md)

通过默认工程部署时，`project-memory-mcp` 负责项目决定与历史，`ue-editor-mcp` 负责 UE 操作。`relay.cmd build/play/test` 和 `find-object` 是 MCP 命名工作流的客户端别名；动作及视觉能力迁移以当前版本的 schema 和实际联调为准。性能追踪和美术审阅根据实际任务选用工程 MCP 提供的证据。

来源工程中的业务资产、专用任务调度、服务协议、私有设备与网络配置、专用测试和性能工具均留在来源工程；不会因安装这些 Skill 获得或启用。不要把项目特定命令、配置或证据结论当作其他工程的事实。

每个 Skill 给出当前 MCP schema 的发现方法、具体任务与证据；能力不足时记录缺口。SDD 的持久空间须由用户确认或沿用工程已约定的 OpenSpec 目录；仅讨论时不自动创建。
