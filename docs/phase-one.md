# 第一阶段交接

当前仓库已公开并采用 MIT 授权。新人可以把[一句话安装指南](../INSTALL.md)直接交给 Windows 上的 agent，部署后获取已验证的工程路径。[公开入口验收](validation/public-onboarding.md)

UE 5.9 脚手架使用 dev19 和客户端 1.0.12，新增[资源命名与管理规范](../skills/unreal-asset-naming/SKILL.md)，保留[模型编辑和导入](validation/assetcustoms-dev18.md)。部署后直接打开 .uproject 所在目录，根目录的英文 AGENTS.md 会把保存、同步和开发任务指向工程内的技能。早期 dev17 验收时，远端 WorkBuddy 默认模型在新对话收到“帮我保存并同步”后，自动恢复了已停止的测试 Gitea，提交并推送了一份笔记。本地和裸库的提交及文件内容一致。[运行包](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev19) · [客户端](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.12) · [验收记录](validation/workbuddy-project-sync.md#dev17-project-directory-discovery)

阶段一验收 Windows 上由 Agent 自动搭建的私有 Git 服务和 UE 外部开发环境。用户将独立初始化 Skill 交给能够执行本机命令的 Agent，就可以要求它准备 uv、工具 Python、Git/LFS、Gitea、MSVC 和 Windows SDK。验收覆盖真实 Win64 编译、链接和运行，以及工程保存、私有托管和恢复。用户自行维护引擎安装。原开发计划中的 UE 5.8 种子、编译与试玩作为装有该引擎时可运行的兼容性回归。[开发计划](https://chatgpt.com/space/page_d4cbe096cb2c8191ac315a946e255bfb) · [产品策划](https://chatgpt.com/space/page_9b81682e34708191835b9962ec68a1b2)

## 早期交付 0.1.0.dev5

给创作者的文件是 `dist/skills/playablerelay-init-0.1.0.dev5.zip`，SHA-256 为 `8f2ef1cfc7beb92c892df8c54406057929f84a3539f903f4585ddd467fe28c0f`。Skill 内嵌部署包的全部文件。独立部署 ZIP 为 `dist/PlayableRelay-0.1.0.dev5.zip`，SHA-256 为 `ef6a8d7a26c0bc02877f80473ee0d039715b13a17d2139c6651f3848aa951ce1`，发布清单覆盖 40 个文件。在第二个输出目录重建，两份 ZIP 分别与第一次构建逐字节一致。

- 独立 Skill 从仓库外、仅含 Windows 工具的 PATH 成功执行只读计划。另覆盖 Agent 继承 PowerShell 7 模块路径的情况，入口可自动找到 Windows PowerShell 5.1 的系统模块。计划执行后用户工具目录仍为空。
- 在隔离的用户目录实际部署固定版本 uv 0.13.10 和工具 Python 3.11.9。提供独立 MinGit 后补装 LFS 3.8.1，复用开发机 MSVC 14.44.35230、SDK 10.0.22621.0，编译、链接并运行调用 Windows API 的 x64 程序。连续两次初始化复用了运行中的同一个 Gitea 实例。Git for Windows 全新静默安装的命令行、失败码、成功后重探测和重启码另由原生测试安装器覆盖。
- Windows 原生 Gitea 28.4.0 在环回接口提供 SQLite 私有托管和 Git LFS。测试实际推送地图并从独立克隆取回 18,461 字节本体，SHA-256 与发布包内种子一致，`git lfs fsck` 通过。另在不同绝对路径恢复停止的实例，核对凭据、重建 hooks 后重新克隆。
- 最终包在 Windows PowerShell 5.1 拒绝匿名访问（HTTP 403），推送提交 `0929f659` 后停止服务，备份并恢复 84 个文件。重新克隆恢复后的私有仓库，核对地图 SHA-256 为 `1337db14ec98f2500373f81fc45505167ec611116993e009124caa0258d7c924`。独立环境回归、已有工程接入、局部及整版恢复、更新回滚和下载续传均已通过。[托管验收](../dist/evidence/0.1.0.dev5/gitea-fe72fea6.json) · [独立 Skill 验收](../dist/evidence/0.1.0.dev5/skill-final/summary.json) · [部署包验收](../dist/evidence/0.1.0.dev5/final-environment.json)

### Windows 10 远端首装

在 Windows 10 22H2（19045.3570）、Windows PowerShell 5.1 下，由已获管理员权限的 Agent 安装。起点是普通 PATH 上已有 Git 2.56.1.windows.2 和 LFS 3.8.1，缺少可用 Python、uv、Gitea、MSVC 和 SDK。首轮候选安装了工具 Python 3.11.9、uv 0.13.10、Gitea 28.4.0、Visual Studio Build Tools 2022 和 Windows SDK。微软静默安装器退出 0，无需重启。MSVC 14.44.35230 与 SDK 10.0.26100.0 实际通过 Win64 编译、链接及运行探针。

首轮计划曾因宿主 PowerShell 的模块路径找不到 `Get-FileHash` 而中断。最终 Skill 在原始宿主环境运行只读计划、重复初始化和 `doctor`，三项均退出 0，再次通过编译探针。Gitea 在 `127.0.0.1:3000` 运行；私有仓库通过 HTTP 推送、独立克隆、LFS 拉取和 `git lfs fsck`，匿名请求返回 403。独立克隆的提交为 `d3f16923fa0c7a5227f46cb1c2aad2652ab6698b`，地图长度、SHA-256 均与种子一致。验收辅助脚本直接调用底层凭据读取函数时显式加载了 Windows PowerShell Security 模块，正式初始化入口使用原始环境。[远端验收记录](../dist/evidence/0.1.0.dev5/remote-a09.json)

## 复现

在 Windows 开发机的仓库根运行。日常脚本回归使用临时工作目录。端到端验收会保留两个可重新打开的工程和逐步结果。

```powershell
uv run --locked python tools/package.py
$zip = (Resolve-Path .\dist\PlayableRelay-0.1.0.dev5.zip).Path
$skill = (Resolve-Path .\dist\skills\playablerelay-init-0.1.0.dev5.zip).Path
.\offline\prepare-installers.ps1 -InstallerDirectory .\dist\installers-0.1.0.dev5
$materials = (Resolve-Path .\dist\installers-0.1.0.dev5).Path
.\tests\init-skill.ps1 -Archive $skill
.\tests\agent_uv.ps1 -InstallerDirectory $materials
.\tests\git-tools.ps1 -InstallerDirectory $materials
.\tests\gitea.ps1 -Archive $zip -InstallerDirectory $materials
.\tests\environment.ps1 -Archive $zip
.\tests\engine.ps1
.\tests\history.ps1
.\tests\package_updates.ps1 -Archive $zip
uv run --locked python tests/package_download.py $zip
.\tests\onboarding.ps1 -Archive $zip
# Optional compatibility check on a developer machine with UE 5.8 installed
.\tests\acceptance.ps1 -Archive $zip -EngineRoot "C:\Program Files\Epic Games\UE_5.8"
```

GitHub Actions 的 Windows 工作流覆盖引擎选择、真实版本库、下载和接入回归。真实 UE 编译、PIE 与渲染使用装有对应引擎的开发机。

## 0.1.0.dev4 独立环境验收记录

上一版 `0.1.0.dev4` 的发布包 SHA-256 为 `810a6545b8b994c3ba10961c8cbc7ce3587742e0befef83d751eae6e94f26133`。独立目录重建得到相同的摘要，清单中的 33 个文件与工作区内容逐项一致。本节保留当时的验收结果。

- 从 ZIP 解压目录运行 `doctor` 和 `setup`，将引擎路径指向一个不存在的目录。缺 Git/LFS 时 `doctor` 退出 1，同时列出 MSVC 与 SDK。只读安装计划退出 0，持久 PATH、Git 全局配置及已注册安装项均保持原值。
- 在已有开发工具的机器上实际运行 `setup`，复用 Git 2.45.2、Git LFS 3.5.1。MSVC 14.44.35230 与 SDK 10.0.22621.0 编译、链接并运行调用 Windows API 的 x64 程序，得到 `SETUP_READY`。
- 从同一 ZIP 执行 `create -PrepareOnly` 得到本地首版 `5e4779a`。删除地图并存为 `8b42175`，再仅恢复地图得到 `5b74ade`。磁盘文件的 SHA-256 与 ZIP 内地图一致，未选中的工程配置修改仍在，两个中间版本均可查。完整的八步报告及日志保存在 `dist/evidence/0.1.0.dev4/`。
- 在只含独立 MinGit 的用户目录中，实际用官方离线包补入 Git LFS 3.8.1，复跑时可直接复用。Git 首装器已验证固定 SHA-256 及 Authenticode 签名。微软安装计划已覆盖已有 VS 缺组件、Windows 10/11 的首次安装选择、脱机 layout 和重启出口。
- 使用首装验收入口在独立用户工具目录重测。安装前记录为 MinGit 2.56.1、LFS 缺失，安装后得到 LFS 3.8.1 并通过 Win64 编译探针。首次提交 `65e4d6a`，删除地图后提交 `a8192b5`，恢复地图后提交 `151342a`。此轮沿用开发机已有的 MSVC 和 SDK。另用模拟安装器连续两次请求重启，两次均返回 3010 并独立保留日志。
- 已将 Git、LFS 和 Python 的三个固定版本文件准备在 `dist/installers-0.1.0.dev4/`。从该目录实际离线安装了专用工具 Python 3.11.9，首次运行与再次复用均通过包内探针。同目录的 VS 2022 Community 引导程序已通过 Microsoft Authenticode 验签，SHA-256 为 `051dffb68c39b9a4f15b830fdae8d08dd5620369e923262c46f27e07a428a68c`。已在 17.14.45 的微软组件目录中核对 x64 MSVC 和 Windows 11 SDK 26100 的标识。完全离线首装微软 C++ 工具链需另备完整的 `vs-layout`。
- 下载中断、按字节续传、摘要错误、本地定制保护、更新回滚和已有工程接入均在本版 ZIP 上通过。真实全新 Windows 上的 Git/VS 安装界面、系统授权与重启后续跑仍待跨机实测。

## 交付与覆盖

| 计划 | 用户入口与验收证据 |
| --- | --- |
| A01 创建工程 | `verify` 和 `create -PrepareOnly` 可在引擎安装前部署种子、项目规则和本地存档。缺少 Git 的中断由 `tests/onboarding.ps1` 复现。 |
| A02 工具链 | `doctor/setup/probe` 可从空目录运行。根据发行版固定清单识别 Git/LFS、微软 C++ 工具和 SDK，安装后编译、链接并运行一个 Win64 程序。显式选择引擎时可以按其实际策略核对环境。 |
| A03 离线能力 | dev13 在无网络能力的 Windows AppContainer 中运行发布工具 Python 3.11.9 和真实 UE 5.9 编辑器 Python 3.11.8。经工程 MCP 从保存的关卡读回方块位置与材质。同一 TCP 目标在宿主可达，在沙箱被 Windows 拒绝。独立云端 Windows 也验证了被阻断的工具进程。宿主网卡保持在线。[数据与复现](validation/dev13-release.json) |
| A04 接入已有工程 | `inspect/attach` 核对已有配置、规则、插件与资产。首次接入前保存基线，重复接入保留手调和现有规则。纯蓝图工程可复用引擎的编辑器目标。 |
| A05 仓库归属 | 支持无仓库、上层 Git、SVN 和 Perforce 检测。对忽略整个工程的上层 Git 给出错误。SVN/P4 原生提交由该工程的原有流程处理。 |
| A06 保存和找回 | `history/save/restore` 支持指定文件和整版恢复。独立材质与关卡位置分别入库，选择恢复材质后核对当前关卡位置。恢复同一二进制资产内的单一属性时，由 Agent 从独立副本提取旧值。 |
| A07 恢复部署和更新 | 发布包附逐文件哈希、可续传下载脚本、按能力更新的计划和回滚入口。回归覆盖错误摘要、本地定制、部分写入、失败提交的续跑及 clone 后回滚。 |
| A08 开发机回归 | `acceptance.json` 汇总从 ZIP 到独立恢复的各步运行结果。每次 `test` 生成独立的 `index.json`、`automation.log` 和实际 PIE 视口的 `PIE.png`。 |
| A09 干净 Windows | 测试机可在安装引擎期间核对包、执行独立环境诊断与搭建、建立本地仓库并恢复文件。记录缺项、安装器实际行为、授权和重启。 |

## UE 兼容性回归与既有工程

2026-12-01 从 `0.1.0.dev3` 包（SHA-256 `0e5b2548435f37d05b9a19183539549fc4742ed6b27068b50bc68840e4358815`）在开发机完成可选引擎联调的七项验收。环境为 Epic UE 5.8.0（CL 55116800）、MSVC 14.44.35230、Windows SDK 10.0.22621.0 和 Radeon 8060S。独立 clone 重新编译、进入 PIE，画面为恢复的红色方块，坐标保留在 (0, 65, 65)。逐步 JSON 与真实视口截图保存在 `dist/evidence/0.1.0.dev3/`。

- 在新临时目录二次打包得到相同 SHA-256。使用 ZIP 内下载器和真实 ZIP 字节复现了传输中断、HTTP Range 续传和错误摘要拒绝。
- 已有工程样例在缺少 Git 的 PATH 下准确指出缺项，原地图、配置和自定义 `AGENTS.md` 的摘要保持一致。恢复 Git 可用性后取得原始基线。人为拒绝一次工具更新提交，再运行同一条命令，成功补存选中的能力，用户改过的另一项 Skill 仍留在工作区。
- Windows PowerShell 5.1 下的真实 Git/LFS 与本地 SVN 工作副本回归通过。Perforce 验证了归属识别、管理范围冲突与缺客户端的处理。真实 Perforce 服务器提交、全新微软工具链安装及重启续跑仍需相应环境。

### 干净 Windows 测试机

将候选 ZIP、同名 `.sha256` 和仓库中的 `tests/environment.ps1` 放到测试机。在 Windows PowerShell 中运行，示例将每次尝试的基线、安装输出和本地版本号写入当前用户的 Documents。

```powershell
$evidence = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'PlayableRelay-A09'
.\environment.ps1 -Archive .\PlayableRelay-0.1.0.dev5.zip -Provision -EvidenceDirectory $evidence
```

脱机首装时追加 `-Offline -InstallerDirectory D:\Offline`，该目录包含 Git/LFS 文件和匹配的微软 `vs-layout`。安装器若要求重启，脚本记录 `restart-required` 并以 3010 退出。重启后执行原命令即可。报告按机器、ZIP 摘要和尝试时间归档，可以对照首次缺项、系统启动时间以及最终的 `SETUP_READY` 和存档恢复结果。已有工具会记为复用。

独立测试机已实际执行只读自检，回报 Windows 10 企业版 22H2、32 GiB 内存和 8 GiB 显存。已检查的注册信息与常用安装位置均未发现 UE 5.8、MSVC 或 Windows SDK。Codex 自带的 Git/LFS 和 Python 可用，普通 PATH 中未找到可用 Python、uv。

2026-12-02 重新连接后取回了 `dev2` 的 28 条命令记录。测试进程使用 Codex 自带 Git/LFS，完成已有工程接入、局部恢复和二次接入，地图本体与种子一致。

同日重新传送并校验 `0.1.0.dev4` 的 57,100 字节 ZIP 和本版本验收脚本。普通用户环境的 `verify` 退出 0，`doctor` 退出 1，准确报告缺 Git、LFS、MSVC 和 Windows SDK。`setup -PlanOnly` 退出 0，选择适用于该 Windows 10 测试机的 VS 2022、x64 MSVC 和 Windows SDK 26100。

独立存档测试仅在测试进程中加入已有的 Git 2.56.0.windows.4 和 LFS 3.8.1。首次提交为 `834d444`，删除地图为 `5816b4a`，按文件恢复为 `95a8b60`。恢复后的 18,461 字节地图、LFS 指针和本地 LFS 对象的 SHA-256 均与种子一致，未选配置的修改保留，`git lfs fsck` 退出 0。

普通用户环境的 dev4 首装校验了 Git 安装文件并打开向导。后续实测确认已安装 Git 2.56.1.windows.2 和 LFS 3.8.1，旧向导已退出。dev4 的微软安装步骤已停止，以便从同机缺少 uv、可用 Python、Gitea、MSVC 和 SDK 的基线验证静默初始化 Skill。dev4 存档验收的原始记录保存在 `dist/evidence/0.1.0.dev4/remote-a09.json`。
