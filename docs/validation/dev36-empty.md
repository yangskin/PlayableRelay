# UE 5.9 纯空模板验收

## 默认交付

[客户端 1.0.28 与专家 1.0.20](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.28) 使用 [0.2.0.dev36](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev36)。新建工程的 `Content` 只有 `Maps/L_Empty.umap`。编辑器和游戏启动地图都指向它，未覆盖 GameMode。游戏源码只有模块注册与构建配置，没有示例角色、控制器、输入操作、控件、ViewModel 或通关逻辑。MVVM 和 Enhanced Input 插件保持开启。

空白的 PIE 视口是预期结果。编辑器专用的 `RelayChecks` 只在运行自动化检查时核对世界、地图和截图，游戏目标不加载该模块。创作者请求后才能选用 UE 自带的新建关卡预设或创建自定义场景。旧项目升级工具不会清空原关卡。

## 关卡来源

在独立维护工程中通过工程 stdio 核对 UE 5.9 编辑器与 PID，搜索并检查 Epic Unreal MCP 的资产和关卡工具。`FindAssets` 确认目标路径空闲，`IsDirty` 确认当前地图已经保存。`EditorToolset.LevelToolset.CreateLevel` 在 `/Game/Maps/L_Empty` 新建空关卡，`bWorldPartition=false`。该接口可创建分区或非分区的空地图，没有选择带内容预设的参数。

`GetCurrentLevel` 回读了目标包。加载状态下的 `FindActors` 只返回 UE 自身的世界设置、构造笔刷和管理对象，没有设计者放置的实例。尝试以 `levelPackage` 枚举磁盘中的 Actor 时，Epic 返回该模式要求外部 Actor。此地图采用单个包保存。`IsDirty` 回读为 `false`，编辑器正常关闭。新项目的独立验收使用实际加载的世界进行核对。

| 文件 | SHA-256 |
| --- | --- |
| L_Empty.umap | `39167f50078693ccd4ed425a55e7f0dcea19d32174c6ac08c64543dacfce1a26` |
| PlayableRelay-0.2.0.dev36.zip | `f30a5a8e065231b3a664fdf08b163ddc13c2ba18ff084cfb23784d05bea6003d` |
| playablerelay-init-0.2.0.dev36.zip | `e4ecbadc25fd1ea311aa2762d27c0addefa91eab501ce6a752ee68264bca9c4b` |
| playablerelay-workbuddy-1.0.28.zip | `6a333f764832d96adcb0d27e27ef347086360e58ff26668298e97a970acca2a3` |
| playablerelay-workbuddy-expert-1.0.20.zip | `f5d11c3a9020d97fd5d7e848aca1aa423f91532a1efaacd7244125ef3178a84c` |

## 新建工程的实测结果

从标准专家内置技能独立创建 `BlankGame`。部署通过 9 项检查。UE 5.9 编译成功，Epic Unreal MCP 返回 2,357 个工具。编辑器重新加载关卡后，回读的 7 个对象均为引擎管理对象，放置实例为 0。游戏模块仅注册 `FDefaultGameModuleImpl`。`PlayableRelay.Seed.Play` 返回成功，运行 ID 为 `836c4e9c7de94e62a3bf5bf7833c7837`。[实际视口](dev36-empty/PIE.png)为纯黑，没有示例物件或界面。游戏视频的对比度和运动验收仍用于有内容的测试工程。

## 测试范围

[打包检查](../../tests/release_bundle.py)核对默认内容清单、空别名表、地图配置和游戏源文件。两种专家检查及 22 项客户端检查通过。Windows 安装器覆盖从 1.0.27 升级、本地编辑保护和摘要不匹配。独立工程和归档的 17 个技能通过了通用性审计。

[维护验收](../../tests/acceptance.ps1)仅在临时工程中安装[收集玩法测试材料](../../tests/fixtures/collect)，用于继续测试输入、UI、版本恢复及材质调整。这些测试材料不进入新工程。旧版本的[远端 WorkBuddy 玩法验收](dev34-workbuddy.md)记录了当时的客户端与玩法版本。
