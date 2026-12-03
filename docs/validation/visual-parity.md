# 视觉能力对标与验收矩阵

实测环境为 Windows 和 UE 5.9.0 CL 60738873。P111 源修订 `911d0c25e0a32a3a61929459c0902a8aa3b25ba7`；下面仅列源仓库相对定位，不包含机器路径或私有素材。本项目以 UE 5.9 和当前 [视觉证据入口](../visual-evidence.md) 为准，不依赖 P111 专用插件。

| 能力 | P111 可核实机制 | PlayableRelay 路线 |
| --- | --- | --- |
| 截图 | `Plugins/UEEditorMCP/Python/ue_editor_mcp/registry/actions/editor.py` 的 `editor.capture_screenshot` 支持窗口或视口；受限序列绑定窗口和 PIE world，返回实际时间，不能假称固定帧率。 | 经 UEEditorMCP 映射 Epic 原生 CaptureEditorViewport 与 CaptureGameViewport，实取关卡视口与 PIE 图片；确认了地图、world 和引擎日志。[证据](agent-capture/README.md) |
| 视频和日志 | `.agents/skills/p111-recording-review/SKILL.md` 先通过 `list_toolsets` / `describe_toolset` 发现录屏工具，记录 ID 后查询状态；`start_image_sequence` 可输入 `{"duration_seconds":5,"fps":10}`，带日志视频可用 `start` 的 `include_logs`。源实现的特定硬件和音频条件只适用于源项目。 | 原生 H.264 在本机出现彩块。审阅录像由 41 张引擎 PNG 按实采时间编码，逐帧校验时间，保留首、中、末图和同轮玩法事件。[证据](agent-capture/README.md) |
| 日志 | 源 registry 中 `editor.get_logs` 支持 `count`、`category`、`min_verbosity`；内存环形缓冲不代表完整历史。 | 通过 MCP 按类别分段取回日志，以运行标记限定时间区间。四条预期玩法消息按顺序命中；追加一条不存在的消息返回 expected_log_event_missing。 |
| 缩略图 | 源 registry 的 `editor.get_selected_asset_thumbnail` 支持路径和尺寸，`editor.regenerate_asset_thumbnail` 按注册 renderer 重生成并可保存；源工程亦为特定类型注册自定义 renderer。 | MCP 实际渲染 256×256 预览，保存自定义 PNG，重开后读回的 64×64 缩略图摘要一致。[证据](asset-visual-mcp/README.md) |
| 3D 导入 | 源 `registry/actions/assetcustoms.py` 的 `assetcustoms.import_generated_model` 按受限任务清单、哈希及预设导入，默认 dry-run，拒绝覆盖；依赖源项目资产管线。 | MCP 异步导入 240 三角面 FBX，相同 operation_id 可续查，重复目标默认拒绝。[实测](asset-visual-mcp/README.md) · [重导与材质槽](drawbridge/reimport-slots/README.md) |

源工程截图辅助脚本要求显式在 Editor Python 中执行；不要为使用脚本自动启用远程执行。现场 MCP 的工具和 schema 需要现场发现；不存在的工具标记不可用。

## 验收矩阵

所有操作在隔离工程或隔离发行包进行，保留输入版本、命令、时间、退出码、报告和摘要。具体参数见 [视觉证据操作](../visual-evidence.md)。

| 场景 | 操作及通过证据 | 失败边界 |
| --- | --- | --- |
| 实际 PIE 截图 | 运行 `relay.cmd test`，核对 automation 成功及截图可解码；检查目标对象、UI、相机和画面，记录环境、地图和摘要。 | 黑场、仅 HUD、目标缺失或报告缺失不通过；单帧不证明完整玩法。 |
| B08 独立包自动化 | 用可信 SHA 和版本核对 ZIP，分别核对独立包中的启动、过桥、碰撞和渲染后端，以及项目 UEEditorMCP 在 PIE 中取得的视频、帧时间、首中末图、同轮玩法日志。记录每份证据的实际来源。 | 包不符、输入复放失败、画面不可用、视频无法完整解码或证据缺失均不通过；基础设施缺失标不可用。真人反馈不是 B08 通过条件。 |
| 预览与自定义缩略图 | 在隔离工程设置 PNG，保存后重启并导出；比较输入及读回图的可识别内容和尺寸，并核对保存前后两次导出摘要；缩略图可能有损。另行检查渲染预览。 | 仅看到内存预览、未保存或未重开读回不能证明持久化；失败保留报告和日志。 |
| 3D 导入与重导 | 导入自制或公开 FBX，核对源摘要、尺寸、轴、槽名和碰撞；保存前后快照，重导后检查同一对象、材质覆盖、位置，保存重开并比较固定视角图。 | 未知或重复槽名须先失败；结构快照不能代替真实渲染。 |

现有实际结果与限制见 [阶段二记录](phase-two.md)、[PIE 验证](ue59-snake.md) 和 [吊桥重导](drawbridge/reimport-slots/README.md)。本轮公开支持分支以 GitHub 上游为基线，针对 Epic 5.9 采用通用原生工具集。项目专用的角色、音频、编辑器模块和资产均不属于分支交付。[UEEditorMCP 分支](https://github.com/yangskin/UEEditorMCP/tree/codex/ue5.9-support)
