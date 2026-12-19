# 设计与资源索引

从设计需求查找资源，也能从资源反查哪些功能会受到影响。已有项目沿用团队的索引和命名约定。新资源参见[资源命名与管理](../.agents/skills/unreal-asset-naming/SKILL.md)。

| 设计用途与负责人 | 日常称呼 | 资源路径 | 可编辑来源 | 使用位置 | 验证记录 |
| --- | --- | --- | --- | --- | --- |
| [起始关卡](Gameplay.md) · 关卡设计 | 方块 | `/Engine/BasicShapes/Cube` | 引擎内置，保留原件 | `RelayStart` 中的 `RelayCube` | 在编辑器中核对网格和实例变换 |
| [起始关卡](Gameplay.md) · 游戏界面 | 方块收集提示 | `/Game/UI/WBP_RelayStatus` | Designer 中的 `StatusRoot` 和 `StatusLabel` | 本地玩家的 `RelayStatusViewModel.StatusText` 单向绑定到文字 | `PlayableRelay.Seed.Play` 检查初始、收集和重置三种状态 |

## 方块实例和共享资产

`RelayCube` 是摆在关卡里的实例。它的变换决定这一个方块放在哪里。Static Mesh 组件引用 `/Engine/BasicShapes/Cube.Cube` 提供几何形状。组件的 Materials 记录它使用的材质。

只调整这一个方块的位置时，在 World Outliner 选中 `RelayCube`，修改 Details 中的 Transform 并保存关卡。只改变该实例的外观时，可以为它的组件指定项目自己的材质实例。修改共享材质会影响其他引用者。替换外观前，先记下该实例的网格、材质和位置，再检查同一实例的变化。
