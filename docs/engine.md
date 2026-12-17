# Windows 开发环境与 UE 工程编译

## 准备 MSVC、Clang 与 Windows SDK

新电脑上可先从解压目录运行下列命令。第一条列出已有组件和缺项，第二条显示安装计划。确认产品与组件适用于自己的微软许可后，执行第三条。出现 `RESTART_REQUIRED` 时，保存工作、重启 Windows，再运行原命令。已有组件会被复用。

```powershell
.\relay.cmd doctor
.\relay.cmd install-toolchain -PlanOnly
.\relay.cmd install-toolchain
```

没有引擎和工程时，诊断采用 `offline/toolchain-ue5.9-win64.v1.json`。该配置记录 UE 5.9.0 工具链版本范围、被引擎禁用的编译器版本及 Epic 的 Windows SDK 下限。原生环境验证会用实际的编译器和 SDK 编译、链接、运行一个调用 Windows API 的 x64 程序。工程使用的引擎版本需在该引擎安装后另行编译验证。

`doctor` 同时检查 UE 编译 SwarmInterface 所需的 NETFXSDK：按 UBT 顺序检查 AutoSDK 和 32 位注册表，并核实头文件及 x64 库。缺失时安装计划加入微软 `Microsoft.Net.Component.4.8.SDK`；安装后重新检测。已有兼容 SDK 会复用。损坏的优先版本可能仍被 UBT 选中，需修复该安装。`probe` 只验证原生 C++，不能代替 Editor 编译。

已有兼容的 Community、Professional、Enterprise 或 Build Tools 时，脚本沿用已安装产品，仅添加缺失组件。在线首次安装使用微软 Build Tools。Windows 10 客户端选择 2022，Windows 11 和 Windows Server 2019 及以上选择 2026。脚本校验微软签名，以 `--quiet --norestart` 静默运行安装器。已有管理员权限时直接执行，权限不足时通过 Windows UAC 请求一次管理员授权。[微软安装器说明](https://learn.microsoft.com/en-us/visualstudio/install/use-command-line-parameters-to-install-visual-studio) · [Epic UE 5.9 工具链说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-visual-studio-development-environment-for-cplusplus-projects-in-unreal-engine?application_version=5.9)

每次安装尝试的日志路径以 `TOOLCHAIN_INSTALL_LOG` 输出，位于 `%LOCALAPPDATA%\PlayableRelay\logs\vs-install-*.log`，记录运行参数、是否请求提权、退出码或中断原因。微软安装器的详细日志位于安装账户的 `%TEMP%\dd_*.log`。安装器忙或 UAC 被取消时，处理提示后可重跑原命令。脚本每次都会重新检测缺项。

离线安装可使用 `.\relay.cmd setup -Offline -InstallerDirectory D:\Offline -PlanOnly` 核对材料。VS layout 可放在 `D:\Offline\vs-layout` 或直接指定包含 `Layout.json` 的目录。计划会给出产品、组件 ID 和缺文件名。在联网的准备机从微软取得匹配 VS 版本与授权产品的引导程序，按下例为初次安装创建 Build Tools layout，然后复制整个目录。已备好的兼容 Community 等产品 layout 也可使用。运行安装时去掉 `-PlanOnly`。脚本核对 layout 的产品和主版本、验证引导程序签名，并用 `--noWeb` 从 layout 安装组件。使用微软配置过的脱机证书信任环境。[微软离线 layout 指南](https://learn.microsoft.com/en-us/visualstudio/install/create-a-network-installation-of-visual-studio)

```powershell
.\vs_buildtools.exe --layout D:\Offline\vs-layout --lang en-US --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 --add Microsoft.VisualStudio.Component.Windows11SDK.26100 --add Microsoft.Net.Component.4.8.SDK --add Microsoft.VisualStudio.Component.VC.Llvm.Clang
```

UE 5.9 的 C++ 索引需要 x64 Clang，定义定位和诊断使用 clangd。`doctor` 报告所选编译器和语言服务器的路径。`setup` 检查内置头文件，编译一个 x64 测试源文件并运行 `clangd --version`。已有 MSVC 和 SDK 的机器会按缺项补装组件。完整验证还需要在独立工程中生成编译数据库，定位工程和引擎符号并检查诊断。

## 编译并打开种子工程

在解压目录运行下列命令。把工程路径换成自己选定的 `.uproject`。每个动作接受 `-EngineRoot`，可指定 Launcher 之外的同版本引擎。

```powershell
$project = 'D:\Game Projects\MyFirstGame\RelaySeed.uproject'
.\relay.cmd doctor -Project $project
.\relay.cmd build -Project $project
.\relay.cmd play -Project $project -Map /Game/Maps/RelayStart
.\relay.cmd test -Project $project -ReportDir 'D:\Game Projects\Reports'
```

**选择引擎。** 对使用 `5.9` 发行版标识的工程，依次检查显式路径、`UE_5_9_ROOT`、Launcher 安装清单、默认安装目录和本机注册表。使用自定义标识的工程沿用其注册路径。源码树内省略标识的工程可以从上层目录找到引擎。迁移到新电脑且注册信息缺失时，用 `-EngineRoot` 指向工程所用的构建。脚本保留工程描述文件。

**补齐编译环境。** `doctor` 读取引擎的 `Windows_SDK.json`，核对安装的 MSVC 编译器文件版本与禁止版本区间、Windows SDK x64 的头文件和库、引擎自带的 UBT 与 .NET 以及工程和引擎所在卷的可用空间。检测列出候选工具链，最终选用的版本见构建日志。磁盘需求随项目、插件与缓存而变化。

编译器或 SDK 缺失时，运行 `.\relay.cmd install-toolchain -Project $project -PlanOnly` 查看建议。用户选定工程并确认安装后，去掉 `-PlanOnly` 运行。

**编译工程。** `build` 调用该引擎的 UnrealBuildTool 解析工程的 Win64 Development Editor Target。含多个 Editor Target 的工程可传 `-Target` 指定名称。纯蓝图工程可复用引擎的 `UnrealEditor` Target。详细日志写入工程的 `Saved/Logs/RelayBuild-*.log`。

**试玩与验收。** `play` 打开交互编辑器，在指定关卡请求 Play In Editor。省略 `-Map` 时使用工程的启动关卡。`PLAY_REQUESTED` 返回进程号。种子的 `test` 单独运行 `PlayableRelay.Seed.Play`，等待 PIE 世界开始运行、检查玩家拥有 Pawn、方块网格和可见性，并从 PIE 视口读取渲染帧。每次验收使用独立子目录保存 `automation.log`、原生 `index.json` 和 `PIE.png`。恢复后的工程也可以重跑同一测试。其他工程的游戏逻辑可用自身已有的 UE Automation 用例验收。
