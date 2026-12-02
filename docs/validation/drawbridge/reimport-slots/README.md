# UE 5.9 同引用重导的材质槽验证

实测 UE 5.9.0，RelayStart 原有关卡 DirectionalLight、固定相机，静态网格 `/Game/Bridge/Art/SM_Joint` 在同一组件上原位从 V1 重导为 V2。截图是编辑器渲染，并非 PIE。V1 240、V2 288 三角形；对象路径、位置、复杂碰撞和创作者指定的表面 Wood、边框 Iron 组件覆盖保持。原始 FBX 用 Blender 导入检查：V1 槽 `Deck_Planks`/`Deck_Iron` 对应 78/42 面；V2 槽 `Deck_Stone`/`Deck_Brass` 对应 78/66 面。V2 输入没有有意交换面语义。

UE 原位重导将 `imported_material_slot_name` 排为 `Deck_Brass`、`Deck_Stone`，旧的 `material_slot_name` 仍是 `Deck_Planks`、`Deck_Iron`。仅保留索引造成材质错位；回归脚本以明确的来源名称映射表面和边框，移动组件覆盖到相应新索引。未知、重复或缺失名称会报错，要求作者确认映射后重试。此检查不推断其他资产名称的含义，也不声称自动处理全部现有关卡实例。恢复前应在隔离工程确认映射，保存或版本化资产并逐一核对所有实例覆盖。

[joint.json](joint.json) 是实际 UE 结果；[V1](joint-v1.png)、[V2](joint-v2.png) 是同一相机下图像。UE 自动化结果为 Success，0 errors、5 warnings；无金标准截图比较。截图保留了 Wood 和 Iron 手调值，因此 V2 仅显示新几何而不会显示源 FBX 的 Stone/Brass 外观。

复核此案例时，在保留吊桥实例与手调材质的工程副本里连接项目 UEEditorMCP。调用 `project.snapshot_asset_state`，传入地图 `/Game/Maps/RelayStart`、资产 `/Game/Bridge/Art/SM_Joint` 并设 `find_mesh_instances=true`，记录实际返回的 Actor 路径。用 `project.reimport_static_mesh` 传入这些路径、第二版 FBX 和已确认的槽位映射。再取一次快照，核对资产引用、碰撞、位置和材质。截图与实际玩法验证分别使用 `project.capture_editor_viewport` 和 `project.test`。[视觉操作说明](../../../visual-evidence.md)

上方两张图和 `joint.json` 来自较早的固定相机回归，保留了当时的输入和检查项。[原始测试源](../../../../tests/bridge_art_slot_semantics.py)

历史回归在 V1 保存了关卡。V2 的木面、铁边断言与截图发生在同一次编辑器会话中，随后保留的关卡文件早于 V2 截图。用该目录建立新副本时，应重新读取已保存实例、实际材质和当前槽名，再决定对应关系。历史截图里的 Actor 路径和当时的组件覆盖不能直接用作新副本的输入。
