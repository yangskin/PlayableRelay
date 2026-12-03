---
name: unreal-cpp
description: 修改 Unreal C++ 玩法、模块、插件或编辑器工具，以及诊断编译问题时使用。
---

# unreal-cpp

定位 UE 5.9 源码接口时，在工程绑定的 UEEditor MCP 查询并运行 `project.generate_cpp_database`。`SourceFile` 传工程内 .cpp 文件的相对路径，多 Editor Target 工程用 `Target` 指定目标。动作调用当前引擎的 UBT，返回已核对的 `database`、`source`、`target` 和 `log`。用工程工具 Python 运行 `tools/ue_locate_cpp.py --compile-db "<数据库目录>" --file "<source>" --line <行号> --symbol <调用名>`，读取 clangd 返回的真实声明位置。行号从 1 开始，所选行应只含一次该调用。已有 clangd 未加入 PATH 时传 `--clangd "<clangd.exe>"`。

先检索相关实现、调用和模块依赖，沿用工程架构。区分 Runtime 与 Editor 模块，不把编辑器专用依赖引入运行时。考虑 UObject 生命周期、反射、资源引用及持久化兼容性；必要时用历史固定样例验证。构建正确的 Editor 目标并检查真实退出状态；构建通过不等同于 PIE 或玩法通过。

## 可执行路线

例如新增 Actor 行为时，先用 `rg` 查现有类和调用、核对 `.Build.cs` 及模块类型，再按现有代码实现。运行发布包的 `relay.cmd build -Project "<工程.uproject>"`；记录实际目标、退出码与编译错误。行为要求再在目标地图验证，不以构建代替运行。

构建调用工程绑定的 `project.build`。仅有命令行的客户端通过 `relay.cmd build` 调用同一服务。动作缺失时报告已安装版本、缺少的动作和恢复步骤。
