---
name: unreal-cpp
description: 修改 Unreal C++ 玩法、模块、插件或编辑器工具，以及诊断编译问题时使用。
---

# unreal-cpp

定位 UE 5.9 源码接口时，使用当前工程、引擎和已构建的 Editor Target。让 UnrealBuildTool 以 `-Mode=GenerateClangDatabase <EditorTarget> Win64 Development -Project=<描述文件> -OutputDir=<输出目录> -Include=.../<源文件名>.cpp -NoPCH -NoUnity` 生成该源文件的编译数据库。再用工程工具 Python 运行 `tools/ue_locate_cpp.py --compile-db "<输出目录>" --file "<源文件>" --line <行号> --symbol <调用名>`，读取 clangd 返回的真实头文件或实现位置。行号从 1 开始，所选行应仅含一次该调用。已有 clangd 未加入 PATH 时传 `--clangd "<clangd.exe>"`。

先检索相关实现、调用和模块依赖，沿用工程架构。区分 Runtime 与 Editor 模块，不把编辑器专用依赖引入运行时。考虑 UObject 生命周期、反射、资源引用及持久化兼容性；必要时用历史固定样例验证。构建正确的 Editor 目标并检查真实退出状态；构建通过不等同于 PIE 或玩法通过。

## 可执行路线

例如新增 Actor 行为时，先用 `rg` 查现有类和调用、核对 `.Build.cs` 及模块类型，再按现有代码实现。运行发布包的 `relay.cmd build -Project "<工程.uproject>"`；记录实际目标、退出码与编译错误。行为要求再在目标地图验证，不以构建代替运行。

若工程提供构建 MCP，搜索 launcher/build 动作并读取当前 schema，先查目标 Editor 状态；提交后以返回的任务 ID 查到终态。没有该 MCP 时使用 relay build；两者均不可用时提供可复现缺项和未验证结论。
