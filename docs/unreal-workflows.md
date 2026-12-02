# Unreal 通用工作流

各 Skill 按任务独立发现，可同时使用多个，无需依赖特定客户端、MCP 服务或项目插件。使用前先读工程规则并确认工具能力。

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

这些是工作方法，不提供 Editor 远程桥、OpenSpec CLI、性能转换器或截图服务。先发现并复用工程或客户端现有入口；不存在时按实际能力执行并报告缺口。跨客户端接续使用工程内 `.playablerelay/memory/` 与 `relay.cmd handoff`；共享记录只包含可同步的决定、状态和证据引用。

来源工程中的业务资产、专用任务调度、服务协议、私有设备与网络配置、专用测试和性能工具均留在来源工程；不会因安装这些 Skill 获得或启用。不要把项目特定命令、配置或证据结论当作其他工程的事实。

每个 Skill 给出可执行入口、当前 MCP schema 的发现方法、具体任务与证据，以及能力不足时的替代路线。SDD 的持久空间须由用户确认或沿用工程已约定的 OpenSpec 目录；仅讨论时不自动创建。
