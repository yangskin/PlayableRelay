---
name: unreal-python
description: 使用 Unreal Editor Python 查询或修改关卡、Actor 和资产，或制作编辑器自动化时使用。
---

# unreal-python

确认目标工程、引擎版本、插件和 Editor 上下文；系统 Python 不等同于 Editor Python。先查询对象路径、类型、World、Level 和现有值，验证 API 适用于当前版本。修改限定目标并保留原值；显式保存并重新读取验证，检查引用和工程文件状态。无法访问 Editor 或 API 不支持时报告限制。

## 可执行路线

通过该工程 UEEditor MCP stdio 通道发现目标动作和完整 schema，确认工程、编辑器身份及引擎版本。只有服务明确提供受约束的 Python 动作时才按其 schema 调用；不将系统 Python 当作 Editor 环境，也不使用控制台或直接启动脚本绕过缺失动作。

例如先发现资产读取动作，输入已确认的资产路径，检查返回的对象路径或 missing。编辑前读取属性，修改后经 MCP 保存并重新加载核对；动作或 API 不存在时报告阻断，查阅当前版本文档后安排支持，不以 UI 回退绕过通道。
