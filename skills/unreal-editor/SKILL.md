---
name: unreal-editor
description: 操作 Unreal Editor、构建、启动、重启与编辑器自动化时使用。
---

# unreal-editor

确认目标工程、引擎版本、工作区及现有 Editor 身份。优先复用工程提供的受控工具并检查就绪状态；不要用启动或关闭来探活。编译前检查 Editor 和构建锁；关闭或重启前确认目标进程、PIE 状态及未保存内容，无法安全确认时停下。异步任务跟踪到终态，不将命令已提交视为成功。

## 可执行路线

从发布包目录执行 `relay.cmd doctor -Project "<工程.uproject>"` 检查引擎和工具，再执行 `relay.cmd build -Project "<工程.uproject>"`。成功需确认退出码和构建输出；若缺引擎则记录缺项，不能报告编译完成。要启动时使用 `relay.cmd play -Project "<工程.uproject>"`，启动请求与实际进入 PIE 分别核验。

客户端提供 MCP 时，在其工具目录按名称或描述搜索 Editor、launcher、status，读取所选动作的完整输入 schema 与说明，先执行只读状态查询；参数以当前暴露的 schema 为准，不猜服务名或参数。异步构建按返回的任务 ID 查询终态。若无 MCP，使用上述 relay 入口；无可用入口时给出缺项，不强行关闭 Editor。