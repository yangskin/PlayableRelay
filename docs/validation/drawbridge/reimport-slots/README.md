# UE 5.9 同引用重导的材质槽验证

实测 UE 5.9.0，RelayStart 原有关卡 DirectionalLight、固定相机，静态网格 `/Game/Bridge/Art/SM_Joint` 在同一组件上原位从 V1 重导为 V2。截图是编辑器渲染，并非 PIE。V1 240、V2 288 三角形；对象路径、位置、复杂碰撞和创作者指定的表面 Wood、边框 Iron 组件覆盖保持。原始 FBX 用 Blender 导入检查：V1 槽 `Deck_Planks`/`Deck_Iron` 对应 78/42 面；V2 槽 `Deck_Stone`/`Deck_Brass` 对应 78/66 面。V2 输入没有有意交换面语义。

UE 原位重导将 `imported_material_slot_name` 排为 `Deck_Brass`、`Deck_Stone`，旧的 `material_slot_name` 仍是 `Deck_Planks`、`Deck_Iron`。仅保留索引造成材质错位；回归脚本以明确的来源名称映射表面和边框，移动组件覆盖到相应新索引。未知、重复或缺失名称会报错，要求作者确认映射后重试。此检查不推断其他资产名称的含义，也不声称自动处理全部现有关卡实例。恢复前应在隔离工程确认映射，保存或版本化资产并逐一核对所有实例覆盖。

[joint.json](joint.json) 是实际 UE 结果；[V1](joint-v1.png)、[V2](joint-v2.png) 是同一相机下图像。UE 自动化结果为 Success，0 errors、5 warnings；无金标准截图比较。截图保留了 Wood 和 Iron 手调值，因此 V2 仅显示新几何而不会显示源 FBX 的 Stone/Brass 外观。

复现：在新的、已启用 PythonScriptPlugin、PythonAutomationTest 和 EditorScriptingUtilities 的 UE 5.9 临时工程中，放入种子 `Content/Maps/RelayStart.umap`、本案例 `Content/Bridge/Art/M_DeckWood.uasset` 和 `M_DeckIron.uasset`，并将 `deck-v1-static.fbx`、`deck-v2-static.fbx` 放在工程根的 `Source/`。创建空的 `Evidence/` 和 `Content/Python/`，将仓库 `tests/bridge_art_slot_semantics.py` 复制到后者并命名为 `test_joint.py`。设置进程环境变量 `RELAY_JOINT_ROOT` 为该临时工程目录，并将 `RELAY_SLOT_HELPER` 指向仓库 `skills/unreal-asset-reimport/scripts/remap_imported_slots.py` 的绝对路径，然后运行 `UnrealEditor-Cmd.exe <工程.uproject> -RenderOffscreen -unattended -nop4 -nosplash -nosound -NoLiveCoding "-ExecCmds=Automation RunTests Editor.Python.<工程名>.test_joint" "-TestExit=Automation Test Queue Empty" -ReportExportPath=<工程目录>/Evidence`。该测试会修改临时关卡与资产，请勿对现有创作者工程直接运行。核查 `Evidence/index.json` 中对应测试的 Success 及 `joint.json` 的 status，不能仅凭进程退出码。
