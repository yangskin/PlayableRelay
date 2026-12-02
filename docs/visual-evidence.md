# 视觉证据操作

通过工程绑定的 UEEditorMCP stdio 服务运行每项 UE 操作。先用 `editor.get_project_identity` 核对工程，用 `ue_actions_search` 和 `ue_actions_schema` 确认动作及参数。写入前保存创作者工作。

在已配置并连接目标 Editor 的工程内，可用 `relay.cmd editor-mcp -Project "<项目.uproject>" -Name ue_actions_schema -ArgsFile "<schema.json>"` 读取动作 schema；文件例如 `{"action_id":"project.capture_gameplay"}`。调用命名动作时，将 `{"action_id":"project.capture_gameplay","params":{"duration":6,"frameRate":10}}` 写入 UTF-8 JSON，并将 `-Name` 改为 `ue_actions_run`。单帧使用 `project.capture_editor_viewport`；资产操作先在同一通道搜索并核对 schema。时长、帧率及输入事件范围以实际 schema 为准。旧 CLI 仅作该通道的客户端别名，不能作为绕过动作缺失的后备方法。

## 证据验收

- PIE 测试核对目标 Automation 报告、退出状态和实际截图；图片标头或尺寸合格不代表场景正确。
- 关卡视口截图标明地图、相机、来源进程、尺寸和摘要；保存的关卡画面、交互编辑器、PIE 和独立游戏是不同来源。
- 独立游戏录像仅接受 UE 内部渲染视口的实采帧；核对来源、时间、完整解码、关键帧、同次日志和摘要。没有该来源的旧包标记不可用。B08 不要求真人反馈。
- FBX 导入验证尺寸、轴、材质槽、碰撞和目标；覆盖须明确指定。预览和已保存缩略图分别检查。自定义缩略图保存后先导出，再重开工程导出，核对两次导出摘要及视觉特征；UE 缩略图可能有损，输入与导出文件摘要可不同。

报告字段、错误与恢复以当前 MCP 实际 schema 和报告为准。画面、操作结果、日志和文件摘要各自核验，不以单个退出码代替。

本包附两组可离线打开的证据。吊桥样例由 41 张引擎 PNG 按实采时间编码，实测 5.806 fps，同轮四条日志确认角色到岸。资产样例保留 FBX 的实际渲染、自定义 PNG 和重开后的导出图。[录像、截图与日志](validation/agent-capture/README.md) · [资产视觉实测](validation/asset-visual-mcp/README.md)

## 对照重导前后的已保存工程

dev10 的 `project.snapshot_asset_state` 接收 `map`、`assets`、`actors` 及可选的 `animation_samples`。每次调用可取得单独的收据、对象路径、材质、碰撞和实例变换。`project.reimport_static_mesh` 接收本地 FBX、已有网格包、已保存关卡和完整实例路径。源槽名变化时通过 `slot_mapping` 指明新名称对应哪个旧名称。骨骼网格和动作分别使用 `project.import_skeletal_mesh`、`project.import_animation` 与 `project.reimport_animation`。

资产和地图参数填写包路径，例如 `/Game/Art/SM_Deck`。若只知道网格包，可将它列入 `assets` 并设置 `find_mesh_instances=true`，从目标地图取得引用网格的 Actor 和组件，再用返回的完整实例路径填写重导请求的 `actors`。

以吊桥从 V1 更新为 V2 为例，先通过 `ue_actions_run` 查出当前保存的实例。

```json
{"action_id":"project.snapshot_asset_state","params":{"map":"/Game/Maps/RelayStart","assets":["/Game/Bridge/Art/SM_Joint"],"find_mesh_instances":true}}
```

从 `receipt.result.mesh_instances` 收集该网格全部不同的 `actor` 路径，再发送重导请求。将下例的两个占位值换成已读回的路径和实际选中的 FBX 绝对路径。字典左侧是传入 V2 的槽名，右侧是当前 V1 中同一部位的槽名。各槽使用的材质取自重导前的实际快照。

```json
{"action_id":"project.reimport_static_mesh","params":{"map":"/Game/Maps/RelayStart","destination":"/Game/Bridge/Art/SM_Joint","actors":["<当前实例完整路径>"],"source_fbx":"<本机 V2 FBX 绝对路径>","slot_mapping":{"Deck_Brass":"Deck_Iron","Deck_Stone":"Deck_Planks"}}}
```

Agent 从绑定工程的 UEEditor MCP 查询动作 schema，用 `ue_actions_run` 提交。宿主为每次操作创建独立运行 ID 和证据目录，编辑器读取已保存的工程。遇到 `editor_session_active` 时先核对工程和编辑器状态，保存创作者修改后按已配置的安全关闭流程续跑。读回资产状态后，再运行真实视口或玩法检查。

刚创建或迁移的 C++ 工程若返回 `project_build_required`，用同一服务的 `project.build` 编译该工程与所选引擎，成功后重试原来的请求。收据中的 `log` 指向这一次编辑器启动的日志。

写入中断后，`asset_recovery_required` 会给出上一次的运行 ID。调用 `project.recover_asset_operation`，传入 `run_id` 和 `mode=inspect`，核对每个包的原始摘要、当前摘要和拟执行的恢复动作。需要按该方案恢复时，传入同一运行 ID、`mode=apply` 及检查返回的 `observed_sha256`。期间文件发生改变时会返回 `asset_recovery_state_changed`，可重新检查。原始备份和收据保存在工程的 `Saved/PlayableRelay/AssetOperations`。

## 将证据写入本地任务记忆

完成实际视觉检查后，用工程已配置的本地 Memory MCP 记录本次 `runId`、工程提交、工程内相对证据路径、各文件 SHA-256 和具体判断。先用同一任务 ID 和唯一运行标识通过 `memory_read` 的 `search_records` 查重；未找到时调用 `memory_write`：

```json
{"operation":"record","task_id":"<任务ID>","record_kind":"validation_result","scope":"project_shared","content_markdown":"视觉运行 <runId>；工程提交 <commit>；证据 <相对路径>；SHA-256 <摘要>；判断 <实际结果>","distill":false}
```

再用 `memory_read` 的 `search_records`（`query` 为唯一运行标识、`task_id` 为同一任务）查到记录路径，以 `get` 读回并核对正文及证据文件摘要。若已有同标识记录但内容不同，先处理冲突，勿重复写入。路径应是可交接的工程相对路径，不写凭据或机器私有路径。调用方式和错误恢复见 [工程任务记忆](task-memory.md)。本地记录不代表团队同步；`memory_task_sync` 需要配置真实远端 Hub，按其权威结果确认。
