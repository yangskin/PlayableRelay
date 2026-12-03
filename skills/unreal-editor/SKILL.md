---
name: unreal-editor
description: 操作 Unreal Editor、构建、启动、重启与编辑器自动化时使用。
---

# unreal-editor

确认目标工程、引擎版本、工作区及现有 Editor 身份。优先复用工程提供的受控工具并检查就绪状态；不要用启动或关闭来探活。编译前检查 Editor 和构建锁；关闭或重启前确认目标进程、PIE 状态及未保存内容，无法安全确认时停下。异步任务跟踪到终态，不将命令已提交视为成功。

## 可执行路线

从发布包目录执行 `relay.cmd doctor -Project "<工程.uproject>"` 检查引擎和工具，再执行 `relay.cmd build -Project "<工程.uproject>"`。成功需确认退出码和构建输出；若缺引擎则记录缺项，不能报告编译完成。要启动时使用 `relay.cmd play -Project "<工程.uproject>"`，启动请求与实际进入 PIE 分别核验。

通过工程绑定的 UEEditor MCP 使用 `ue_actions_search` 和 `ue_actions_schema` 读取动作参数。编辑器运行时先调用 `editor.get_project_identity`。需要打开时调用 `project.open_editor`，编译调用 `project.build`，异步动作按返回 ID 查询终态。只提供命令行的客户端可用上述 relay 入口调用同一服务。服务或动作缺失时记录错误和恢复步骤。

交接实例参数时，用 `project.find_object` 找到精确实例名。在工程的 UEEditorMCP 中调用 `project.record_actor_properties`，例如 `{"task":"bridge-timing","map":"/Game/Maps/RelayStart","actor":"BP_Drawbridge_C_0","properties":["WarningB","OpenB"]}`。接手的客户端调用 `project.compare_actor_properties` 并传入 `{"task":"bridge-timing"}`。它会从工程 Memory 读回原记录，核对当前打开的关卡与实例。`changed` 会列出原值和现值。验收保存后的值时，先重开已保存的关卡。创作者明确确认过的取值另记为决定。

可比较的字段包括布尔值、数值、字符串、名称和命名枚举。引擎会截断长数组，并以双精度数字传递 64 位整数；助手遇到无法保真比较的类型或数值时返回 `actor_property_not_comparable`。网格和材质绑定使用 `project.snapshot_asset_state` 读回。
