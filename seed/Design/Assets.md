# 方块实例和共享资产

`RelayCube` 是摆在关卡里的实例。它的变换决定这一个方块放在哪里。Static Mesh 组件引用 `/Engine/BasicShapes/Cube.Cube` 提供几何形状。组件的 Materials 记录它使用的材质。

只调整这一个方块的位置时，在 World Outliner 选中 `RelayCube`，修改 Details 中的 Transform 并保存关卡。只改变该实例的外观时，可以为它的组件指定项目自己的材质实例。修改共享材质会影响其他引用者。替换外观前，先记下该实例的网格、材质和位置，再检查同一实例的变化。
