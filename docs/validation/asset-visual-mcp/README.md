# UEEditorMCP 资产视觉验证

在隔离 UE 5.9.0 工程，通过公开 UEEditorMCP stdio 客户端提交本仓库示例 FBX。导入先返回 pending，按 operation_id 轮询至 completed，得到 240 三角面；重复相同请求返回同一结果，不同目标复用同一 ID 返回 operation_conflict，目标已存在时默认拒绝。

同一个编辑器实例用 MCP 渲染 [3D 预览](rendered.png)、设置 [自定义图片](custom.png) 并 [导出缓存缩略图](saved.png)。第二个独立 MCP 客户端读取对应 runId 的 UE 原生日志，确认导入 begin/end/terminal 及渲染、设置、导出 begin/end。安全关闭后新进程通过 MCP [再次导出](reopened.png)，三次导出的 SHA-256 相同；导出前后资产文件 SHA-256 不变。原生缓存可能有损：请以重开后的图作为实际保存结果，不承诺输入像素逐位不变。

最终构建的 MCP 负例返回：目标已存在 `output_exists` 且文件摘要不变、输出不是 PNG 后缀 `invalid_request`、非法 UE 包路径 `invalid_request`、输入不存在 `input_not_found`。完整脱敏字段与日志事件见 [summary.json](summary.json)。PIE 运行时安全关闭返回 `pie_active`，错误 PID 返回 `pid_mismatch`，停止 PIE 后正确 PID 的非强制关闭确认进程退出。脏包拒绝分支有代码保护，但尚未实机覆盖。
