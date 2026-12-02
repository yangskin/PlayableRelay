# 在关卡里找到吊桥

| 对话称呼 | 设计对象 | 地图与 World Outliner 标签 | 蓝图 |
| --- | --- | --- | --- |
| 吊桥、桥 | 玩家触发并步行通过的吊桥机关 | `/Game/Maps/RelayStart` 中的 `BP_Drawbridge` | `/Game/Bridge/BP_Drawbridge` |

对 Agent 说“找到吊桥”，它会用 `relay.cmd find-object` 读出已保存的地图、实例路径、位置与资产引用。打开同一地图，在 World Outliner 搜索返回的标签，选中并按 F 聚焦。若有两个同名实例，对照返回的位置和实例路径再选。

在 Details 的 Timing 类别可修改该实例的 `Warning B` 或 `Open B`。保存关卡后进 PIE，按 E 触发并穿过桥。把改前值、选定值和这次体验写入任务交接，以便换 Agent 时能核对。
