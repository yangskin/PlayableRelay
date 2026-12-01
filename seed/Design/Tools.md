# 查询与试玩

在已构建编辑器目标的工程上，让 Agent 运行发布包的 `relay.cmd find-object -Project "<工程>" -Name "方块"`。该命令在独立 UE 编辑器进程读取磁盘上的启动关卡，`-Map /Game/Maps/RelayStart` 可指定其他已保存关卡。查询进行期间可继续使用原编辑器。想核对刚手调的状态时，先在原编辑器保存关卡。

结果给出 `found`、`ambiguous` 或 `missing`，并列出实际匹配的实例路径。`result.json` 还记录类型、文件夹、位置及静态网格和材质的引用。重名时先用这些信息辨认目标；查不到时先核对当前地图、标签和项目别名表。

`relay.cmd build -Project "<工程>"` 构建编辑器目标，`play` 启动试玩，`test` 运行种子的 PIE 验收。查询不会保存关卡。手调后使用 `save` 记录选中的工程改动。
