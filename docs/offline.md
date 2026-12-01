# 离线发布、接入与回滚

维护者在含有 Git LFS 地图本体的仓库运行 `uv run --locked python tools/package.py`。将 `dist` 中同版本 ZIP 和 `.zip.sha256` 交给使用者。可从已知发布者取得预期摘要，再用 `Get-FileHash -Algorithm SHA256 <ZIP>` 比较。解压后，`release-manifest.json` 记录每个发布文件的 SHA-256。缺文件或内容不匹配时，重新从该 ZIP 解压到新目录。

有 HTTPS 下载地址时，可先取得本版本的 `offline/fetch-release.ps1`，用下列命令传输已知版本。中断后重跑同一命令可利用服务器支持的字节范围续传，服务器只支持完整下载时会从头传输。通过摘要校验后才生成目标 ZIP。

```powershell
& .\offline\fetch-release.ps1 -Uri $releaseUrl -Destination .\candidate.zip -Sha256 $expectedDigest
```

## 两套 Python 环境

Agent 可以从任意工作目录调用解压包的 `relay.cmd agent-setup`。它使用真实的 `uv run` 启动包内的零依赖脚本，随后由同一包的 PowerShell 部署入口准备本地工具和 Git 服务。只查看计划时使用 `-PlanOnly`，此时可以完全没有 uv 和 Python。`UV_PLAN` 和 `PYTHON_PLAN` 各自列出版本与路径，`reuse` 表示已有工具通过检查，`prepare` 表示安装时将准备包中锁定的版本。脚本通过绝对路径选择 Python 和 PowerShell，并保留部署步骤报告的状态和退出码。

在联网机运行 `relay.cmd prepare-offline -InstallerDirectory D:\RelayInstallers` 可取得 Git、Git LFS、Python、uv 和 Gitea 的固定版本文件。将该目录与发布包一起带到目标机器，在 Agent 入口附加 `-Offline -InstallerDirectory D:\RelayInstallers`。如需离线补齐 C++ 工具链，还要在同一材料目录中备好微软官方 `vs-layout`。

引导脚本会检查已有原生 uv 的发布摘要或签发者，并确认它支持离线模式所需参数；已有 PSF 签名的 Windows x64 CPython 3.11 或更高版本需通过实际运行探针。缺项时从已校验的安装材料准备当前用户专用的解释器和 uv。uv 的官方 Windows x64 归档与其中 `uv.exe` 的 SHA-256 均记录在 `offline/uv.lock.json`。整个引导无需先安装包管理器或修改全局 PATH。[Astral uv 0.13.10 官方发行文件](https://github.com/astral-sh/uv/releases/tag/0.13.10)

在没有引擎的电脑上，运行 `relay.cmd tool-python` 可以准备专用工具解释器。它从 Python 官方取得锁定的 Win64 嵌入式发行包，按 SHA-256 核验，在临时目录实际运行工具脚本后再安装到当前用户的 PlayableRelay 目录。已有的系统 Python 和其他工程继续使用原来的路径。需要断网运行时，预先将 `tool-python.lock.json` 指定的 ZIP 放进材料目录，执行 `relay.cmd tool-python -Offline -InstallerDirectory "<材料目录>"`。可用 `-Destination` 选择专用运行目录。[Python 官方 Windows 发行文件](https://www.python.org/downloads/release/python-3119/)

Windows x64 版本针对 CPython 3.11 和 UE 5.8 编辑器 Python。两个独立锁文件各自列出平台、解释器及依赖。此版两套依赖列表均为空，脚本所用标准库随解释器安装，UE 的 `unreal` 模块由官方编辑器插件提供。解压即含两套锁和检查脚本。维护端通过仓库 `uv.lock` 运行打包工具。

离线电脑请预先从官方取得 [UE 5.8](https://www.unrealengine.com/download)、[Microsoft C++ Build Tools 与 Windows SDK](https://visualstudio.microsoft.com/downloads/#build-tools-for-visual-studio-2022) 及用于版本管理的 [Git for Windows](https://gitforwindows.org/) 和 [Git LFS](https://git-lfs.com/)。若使用引擎自带的独立解释器，工具端可直接复用它。已有 SVN、Perforce 工作区沿用其客户端与访问配置。

从解压目录进入 PowerShell，把变量改为本机引擎和工程的完整路径。命令使用本地材料，运行结果应分别包含 `PLAYABLERELAY_OFFLINE_TOOL_OK` 与 `PLAYABLERELAY_OFFLINE_EDITOR_OK`。后者也写入工程的 `Saved/Logs`。

```powershell
$ue = 'C:\Program Files\Epic Games\UE_5.8'
$project = 'D:\Games\MyFirstGame\RelaySeed.uproject'
& "$ue\Engine\Binaries\ThirdParty\Python3\Win64\python.exe" -I .\offline\check_runtime.py
$probe = (Resolve-Path .\offline\check_editor.py).Path.Replace('\','/')
& "$ue\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $project "-ExecutePythonScript=`"$probe`"" -EnablePlugins=PythonScriptPlugin -unattended -nullrhi
```

## 管理工程内的能力

`deploy-skill` 管理项目内的部署 Skill；`offline-tools` 管理两个运行检查及对应锁文件。项目内文件在 `.playablerelay/skills` 和 `.playablerelay/offline`。计划输出的 `add`、`replace`、`current`、`conflict` 分别表示新增、替换、可复用和有本地定制。选中的能力只要有冲突就整批停下，保留定制后可改选另一能力。

执行更新前，旧文件和新文件按摘要保存在 `.playablerelay/state/blobs`，再写入 `pending.json`。意外中断后重跑更新，工具核对已完成的文件并继续；也可直接回滚。成功后项目记录最近一次实际更改，重复执行相同更新仍可回滚到这次更改前。回滚遇到后续手调会列出冲突文件。恢复整份工程时把 `.playablerelay` 一起复制或从项目版本库取回。
