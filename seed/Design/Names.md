# 在关卡中按名称找到对象

| 日常称呼 | 设计中的名称 | 关卡与 World Outliner 标签 | 当前资产 |
| --- | --- | --- | --- |
| 方块、机关方块 | 起始关卡的方块 | `RelayStart → RelayCube` | `/Engine/BasicShapes/Cube.Cube` |
| 地面 | 起始关卡的地面 | `RelayStart → Floor` | `/Engine/BasicShapes/Plane.Plane` |

打开 `/Game/Maps/RelayStart`，在 World Outliner 搜索标签，选中后按 `F` 聚焦。遇到重名，可对照查询结果的实例路径、文件夹和厘米坐标，在 Details 中核实位置与 Static Mesh。

项目自己的中文别名放在同目录 `ObjectNames.json`，每条记录指向一个地图和标签。新增对象前先查日常称呼及准备使用的正式名称。已有游戏沿用团队命名。需要更名时，先核对关卡和资产引用；制作版本由 Git 记录。
