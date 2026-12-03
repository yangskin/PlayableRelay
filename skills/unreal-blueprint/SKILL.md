---
name: unreal-blueprint
description: 创建、修改或排查 Unreal Blueprint、组件、事件图与蓝图资产时使用。
---

# unreal-blueprint

先检查父类、组件、变量、引用和图表；沿用工程已有资产与接口。确定实例与类默认值的作用范围，避免覆盖手调实例。用工程可用的 Editor 工具修改并编译蓝图，检查错误、保存后重新读取；涉及行为时在目标地图中验证。无法操作或检查图表时说明缺口。

## 可执行路线

例如修改开关蓝图：先确认资产路径、父类和实例范围，在 Blueprint Editor 查看事件图与默认值；修改后点击 Compile、检查结果并保存，重新打开资产核对，再在目标关卡触发并记录结果。已有自动化桥时，搜索 blueprint、graph、compile、save 动作，读取当前 MCP schema 和支持的节点类型，先只读检查；仅在支持时按 schema 调用。

若工程 MCP 没有图表编辑动作，报告缺口，不通过 Editor UI 或直接脚本绕过。Python 只能经版本实际暴露的受约束 MCP 动作使用；无 Editor 时报告尚未实施或验证，不能把脚本构想当作资产变更。
