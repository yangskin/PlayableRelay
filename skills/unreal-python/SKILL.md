---
name: unreal-python
description: 使用 Unreal Editor Python 查询或修改关卡、Actor 和资产，或制作编辑器自动化时使用。
---

# unreal-python

确认目标工程、引擎版本、插件和 Editor 上下文；系统 Python 不等同于 Editor Python。先查询对象路径、类型、World、Level 和现有值，验证 API 适用于当前版本。修改限定目标并保留原值；显式保存并重新读取验证，检查引用和工程文件状态。无法访问 Editor 或 API 不支持时报告限制。

## 可执行路线

启用工程已有的 Python Editor Script Plugin 和可用执行入口；先在目标 Editor 的 Python 控制台运行 `import unreal; print(unreal.SystemLibrary.get_engine_version())` 核对上下文。客户端若提供 Editor MCP，先搜索 Python 执行动作并读取其完整 schema、限制和返回格式；仅在明确支持时调用，不将普通系统 Python 当作 Editor 环境。

例如读取资产：`asset = unreal.EditorAssetLibrary.load_asset('/Game/Materials/M_Example'); print(asset.get_path_name() if asset else 'missing')`。输入应换成已确认的实际资产路径，输出路径或 missing 是查询证据。编辑前读取属性，修改后使用当前版本 API 保存并重新加载核对；API 不存在时先查该版本文档或 Editor Python 控制台的 `help()`。无 Python 插件或执行入口时可使用 Editor UI 完成同一操作并保存复查，仍不可用则说明阻断。