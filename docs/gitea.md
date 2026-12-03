# 本机私有 Git 托管

PlayableRelay 为当前 Windows 用户准备一个监听 `127.0.0.1` 的 Gitea。它使用原生 Windows x64 程序、SQLite 和内置 Git LFS。实例数据保存在 `%LOCALAPPDATA%\PlayableRelay\gitea`，项目工作目录和部署包均可独立移动。

## 建立私有仓库

```powershell
.\relay.cmd git-service -ServiceAction setup -PlanOnly
.\relay.cmd git-service -ServiceAction setup
.\relay.cmd git-service -ServiceAction repository -Name my-first-game
.\relay.cmd git-service -ServiceAction status
```

安装时按发布清单验证 Gitea 二进制的 SHA-256。指定 `-Offline -InstallerDirectory D:\Offline` 时，从该目录读取 `gitea-28.4.0-windows-amd64.exe`。默认优先使用端口 3000，首次安装若端口已占用会选择另一个空闲端口。以后启动使用实例已记录的端口。已记录端口被其他进程占用时，先根据 `git-service -ServiceAction status` 核对冲突并释放端口。[Gitea 官方发布文件](https://dl.gitea.com/gitea/28.4.0/)

`GITEA_REPOSITORY url=` 给出新建或复用的私有仓库 URL。把它作为额外的 Git 远端，保留工程原有的远端配置。仓库名使用 1 至 63 个小写字母、数字、下划线或连字符，首字符用字母或数字。每个仓库有自己的 Gitea 账号，访问令牌用当前 Windows 用户的 DPAPI 加密。脚本启动仓库专用的 Git 凭据助手，通过 Git 自己的凭据协议交付令牌。

```powershell
. .\scripts\gitea.ps1
$gitArgs = @(Get-RelayGiteaGitArguments)
# 将下行地址替换为 git-service -ServiceAction repository 输出的 URL，工程中首次设置远端时执行一次。
git -C D:\Games\MyGame remote add relay '<GITEA_REPOSITORY URL>'
git @gitArgs -C D:\Games\MyGame push -u relay HEAD
git @gitArgs clone '<GITEA_REPOSITORY URL>' D:\Games\MyGame-Restored
```

## 停止、备份与恢复

`git-service -ServiceAction stop` 正常关闭本实例。再次运行 `git-service -ServiceAction setup` 会启动它并复用仓库和 LFS 对象。退出和重开 Agent 后也可重复运行这组命令。

先执行 `git-service -ServiceAction stop`，再使用部署入口的 `git-service -ServiceAction backup -BackupDirectory D:\RelayBackup` 创建一致备份。`git-service -ServiceAction restore -BackupDirectory D:\RelayBackup` 将已校验的备份还原到空实例位置。使用原 Windows 用户恢复仓库凭据，随后运行 `git-service -ServiceAction setup`、从私有远端克隆并核对 LFS 文件本体。详细参数见包内 `relay.cmd help`。备份含仓库、数据库、认证和服务配置，应只保存到本用户控制的位置。
## 本机启动诊断

在繁忙的 Windows 验收机上，新用户目录首次启动 SQLite 服务超过了原先的四分钟，随后的同一实例通过了 `/api/healthz`。初始化现在等待本实例的监听进程和数据库健康检查，超过十分钟时返回端口、进程和日志位置。Agent 可先调用 `relay.cmd git-service -ServiceAction status`，核对实例与日志后使用原工程续跑。

新建本机服务只使用回环 HTTP 传输 Git/LFS，SSH 目录位于实例数据目录，并显式关闭系统 SSH 的 authorized_keys 文件管理。[Gitea 服务端配置](https://docs.gitea.com/administration/config-cheat-sheet/#server-server)
