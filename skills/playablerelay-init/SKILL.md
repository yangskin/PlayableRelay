---
name: playablerelay-init
description: 在 Windows x64 上从仅有 Agent 客户端的起点初始化 Unreal 开发环境。用于“帮我初始化”“准备本地 Git 服务”和首次装机等请求，自动准备 uv、工具 Python、Git/LFS、Gitea、MSVC 和 Windows SDK。
---

定位本文件旁的 `scripts/initialize.ps1`。发行版附带所需的部署脚本和依赖清单；首次联网时会下载缺少的官方工具。使用系统自带的 Windows PowerShell 5.1 从任意目录调用。用户只需说出目标，由 Agent 执行以下操作。

1. 先以 `-PlanOnly` 调用脚本，读取机器缺项。用户只问现状时，到此为止。
2. 用户要求初始化时，再调用同一脚本并去掉 `-PlanOnly`。已有组件复用，缺少的按清单静默安装。为 Windows 授权提示说明当前正在安装的组件。遇到 `RESTART_REQUIRED` 时保留现场，在用户重启后续跑同一入口。离线时传 `-Offline -InstallerDirectory "<材料目录>"`。
3. 核对本机 Git 服务已就绪，以及 `TOOLCHAIN_VERIFIED`、`SETUP_READY`。前者是实际编译、链接、运行 Win64 程序的结果。向用户报告实际通过的项目和仍待处理的缺项。

```powershell
$windowsPS = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
& $windowsPS -NoProfile -ExecutionPolicy Bypass -File "<本 Skill 的绝对路径>\scripts\initialize.ps1" -PlanOnly
& $windowsPS -NoProfile -ExecutionPolicy Bypass -File "<本 Skill 的绝对路径>\scripts\initialize.ps1"
```

本地服务使用 Gitea、SQLite 和内置 LFS。通过随包 `assets/runtime/relay.cmd git-service -ServiceAction status` 查看状态。用户要为项目建立本地托管仓库时使用 `-ServiceAction repository -Name "<仓库名>"`，保留现有远端和已有 Git、SVN 或 Perforce 的仓库归属。单人工作默认在当前主干保存。
