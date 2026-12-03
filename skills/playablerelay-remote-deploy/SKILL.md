---
name: playablerelay-remote-deploy
description: 在 Windows 远端机器通过对话部署并验收 PlayableRelay UE 5.9 工程，使用独立初始化包、核对包摘要、工程与 SDD，并收集可复查的部署证据；仅本机环境初始化使用 playablerelay-init。
---

# 远端部署 PlayableRelay

用户要求在另一台 Windows 机器部署时，先明确目标机器和操作通道，以及用户选择的工程目录、SDD 空间；已有选择直接沿用。确认要交付的独立 `playablerelay-init` ZIP 和可信 SHA-256，远端在核对摘要后使用同一包。工程、SDD、证据和本机安装材料的路径在目标机解析；不要把当前机器的路径或配置当成远端事实。

发行包在本 Skill 的 `assets/` 目录附带独立初始化 ZIP 和对应的 `.sha256`。如指定了其他候选，使用经确认的 ZIP 及其预期摘要。阅读[部署操作手册](references/deployment-sop.md)，通过 `scripts/Invoke-RelayRemoteDeployment.ps1` 执行计划、部署及验证，用 `scripts/Test-RelayPrivateGitRestore.ps1` 独立恢复 Git/LFS，再用 `scripts/Export-RelayDeploymentEvidence.ps1` 导出证据。Windows PowerShell 5.1 即可启动。在线空间使用当前客户端支持的连接器实际写入并读回。用户仅要求复验时使用 `-VerifyOnly`。

先识别并处理报告中的具体阻断，再按相同工程、SDD 和包续跑；Windows 授权、重启或登录由用户完成。构建、真实 PIE、Git/LFS、Memory MCP 与 Editor MCP 分别核验，缺少任何必需证据不得声称部署完成。GitHub 或云端托管仅在用户明确要求时启用，不是本机私有 Git 的前置条件。遇到故障时可参考 [实测故障台账](references/remote-incidents.md)，只应用与当前现象和版本相符的结论。

遇到失败时，运行 `scripts/Get-RelayDeploymentIncident.ps1` 核对本次报告和对应的日志。需要通过聊天回传证据 ZIP 时，用 `scripts/Transfer-RelayEvidence.ps1` 描述、分片、重组并核对原始文件。

联网开发机验证离线能力时使用 `scripts/offline-sandbox/verify.py`，它为独立种子工程创建无网络权限的 Windows AppContainer，返回工具、编辑器与网络对照结果。专用断网虚拟机可运行 `scripts/Test-RelayOfflineProject.ps1`，按手册读取整机网络状态与 UE 收据。

WorkBuddy 的项目级 Skill 放置入口及发现验证边界见手册的 WorkBuddy 章节；本地安装成功不等于客户端已发现。
