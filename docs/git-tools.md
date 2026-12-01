# Windows Git 与 Git LFS

可在空目录运行发布包的环境检查和安装入口。PlayableRelay 先实际执行 `git --version` 与 `git lfs version`。LFS 随某个 Git 客户端一起安装时，也能通过 Git 子命令被识别。已有可用组件直接复用。

新装使用 `offline/toolchain-git.lock.json` 固定的 Windows x64 发布文件，首次获取后缓存到 `%LOCALAPPDATA%\PlayableRelay\downloads`。引擎及 Python 可在这一步之后准备。若要在断网电脑安装，请从以下官方发布页备齐锁文件点名的 EXE 和 ZIP，连同部署包带到本机。也可把文件放入默认缓存。安装前逐一核对 SHA-256。

- 缺少 Git 时，`relay.cmd setup` 以当前用户身份静默安装至 `%LOCALAPPDATA%\Programs\Git`，选择 Git LFS 并将 Git 加入命令行。脚本先核对锁定文件的 SHA-256；上一版部署包缓存中同名且校验通过的官方 EXE 可以直接复用。安装后立即检查 `git --version` 和 `git lfs version`。[Git for Windows 官方静默安装说明](https://gitforwindows.org/silent-or-unattended-installation.html) · [固定版本官方下载](https://github.com/git-for-windows/git/releases/tag/v2.56.1.windows.2)
- 每次 Git 首装尝试将日志写到 `%LOCALAPPDATA%\PlayableRelay\logs\git-setup-*.log`，控制台显示本次路径。安装返回错误时按该日志处理，再执行同一条 `setup` 命令。遇到 `RESTART_REQUIRED` 时，保存工作、重启 Windows，再运行原命令。已装好的组件将直接复用。[Inno Setup 安装参数](https://jrsoftware.org/ishelp/topic_setupcmdline.htm)
- 安装完 Git 会再检查自带的 LFS。已有 Git 单独缺 LFS 时，脚本将官方便携包解压到 `%LOCALAPPDATA%\PlayableRelay\tools\git-lfs`。下次运行 Relay 会把该目录加入本进程 PATH。工程需要的 LFS 过滤器及钩子由工程自己的版本管理步骤配置。[Git LFS 3.8.1 官方发布](https://github.com/git-lfs/git-lfs/releases/tag/v3.8.1)

本地 Agent 可在 Windows PowerShell 5.1 中直接调用模块，从指定目录使用预先下载的安装材料。两条命令均返回包含 `Ready`、`Missing`、`Plan` 和 `RestartRequired` 的对象，便于在重启后续跑。检查实际返回的 Git/LFS 版本可判断能否继续首次存档。

```powershell
. .\scripts\git-tools.ps1
Install-RelayGitTools -PlanOnly
Install-RelayGitTools -Offline -InstallerDirectory 'D:\RelayOffline\installers'
```
