# 远端部署操作手册

## 准备与边界

1. 确定远端 Windows 目标、远程执行和文件传输方式，确认授权覆盖本次工程与本机工具安装。路径必须由目标机器解释。新工程使用独立目录，复验或续跑使用已登记的同一工程。确认用户选定的 SDD 目录或线上空间；不要擅自创建或替换已有空间。
2. 取得独立 `playablerelay-init` ZIP 及可信 SHA-256。在来源和远端分别运行 Windows PowerShell 5.1 的 `Get-FileHash -LiteralPath <ZIP> -Algorithm SHA256`，两者与预期完全一致后才解压或执行；不匹配时停止并重新取得包。不要从未核验的位置替换安装脚本。保留目标机和摘要的证据，避免输出凭据和私有网络配置。
3. Git、开发工具、工程 Skills、SDD 和 Memory 可以先部署。进入编辑器编译和试玩之前，读取目标机的 `Engine/Build/Build.version`，核对 5.9，并确认 `UnrealEditor.exe`、`UnrealEditor-Cmd.exe` 和 `Build.bat` 同属该引擎。自动定位之外的安装用 `-EngineRoot` 指定。采用离线模式时传 `-Offline -InstallerDirectory`，机器还缺微软组件时需提供含该组件的 VS layout。已提升权限的 Agent 可直接静默执行；Windows 请求 UAC 或重启时才转交用户。
4. NETFXSDK 是 UE 构建 SwarmInterface 的独立依赖，不等同于 Windows SDK 或 .NET 运行时。按初始化报告检查 NETFXSDK、MSVC 与 Windows SDK；缺项使用其受控安装流程补齐，包含微软 `Microsoft.Net.Component.4.8.SDK`，安装后重新检测。不要更改引擎或声称仅 C++ 探针成功即完成 UE 构建。

## 执行

在目标机以独立安装的本 Skill 目录为 `$skillDirectory`，从已核验的初始化 ZIP 调用项目 API。工程与 SDD 目录使用对话中约定的目标机路径。首次执行会计划并部署，`-VerifyOnly` 用于已登记工程的复验。按游戏需求选用 `-Example drawbridge` 或 `-Example snake-3d`。

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$remoteArchive = (Get-ChildItem -LiteralPath (Join-Path $skillDirectory 'assets') -Filter 'playablerelay-init-*.zip').FullName
$expectedSha256 = ([IO.File]::ReadAllText($remoteArchive + '.sha256') -split '\s+')[0]
$deploy = Join-Path $skillDirectory 'scripts/Invoke-RelayRemoteDeployment.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $deploy `
  -SkillArchive $remoteArchive -ExpectedSha256 $expectedSha256 `
  -ProjectDirectory $confirmedProject -SddSpace $confirmedSdd `
  -EvidenceDirectory $remoteEvidence -Example drawbridge
```

追加参数根据脚本实际参数类型传入；复验追加 `-VerifyOnly`。保留脚本返回的退出码、结构化结果、报告路径和日志。阅读 `status`、`stage`、`checks`、`nextAction` 和 `playtest`，并按所用初始化包的 `docs/project-api.md` 解释结果。`planned` 不是部署完成；`restart-required` 待重启后续跑；`engine-required` 定位正确引擎；`failed` 根据日志处理具体问题；不可盲目循环重试。

部署失败后先归档原始尝试。用 `scripts/Get-RelayDeploymentIncident.ps1 -DeploymentReport <这次的报告> -EvidenceDirectory <证据目录>` 查找可核实的错误签名。在[远端问题台账](remote-incidents.md)按阶段查到对应修复，记录实际采取的动作、安装器退出码及重新验证的证据。保留首轮报告，下一次运行会创建新的尝试目录。导出失败事件时可用 `-IncidentReport` 附上诊断摘要。

线上 SDD 返回 `sdd-sync-required` 时，用当前客户端对用户指定空间创建或更新规格和验收任务，读回并与本地文件核对，再按照初始化包的 API 形成包含空间、文档链接与 SHA-256 的回执并复验。连接器不可用或用户未完成授权时停在未完成状态，不伪造回执。

## 验收与交接

- 核对报告对应的目标机、工程、SDD、同一 ZIP SHA、引擎版本、构建结果与实际 PIE 测试和截图。打开截图检查其为目标画面而非黑帧；启动请求、编译通过、真实进入 PIE 与画面各有独立证据。
- 检查本机私有 Git 仓库和 Git LFS 的真实推送、独立重新克隆、LFS 对象取回与一致性证据。仅有提交或 LFS 指针不证明本体可恢复。
- 核验 Memory MCP 实际读回任务记忆，以及 Editor MCP 实际连接目标工程并查询关卡。先在当前客户端发现工具并读取动作 schema；配置文件存在不等于服务可用。记录客户端支持范围和可复查结果。
- 用户指定 GitHub、云端空间或其他外部服务时，按其显式授权验证相应连接；这些可选项不能冒充或取代本机必需证据。

从脚本运行摘要的 `provisionReport` 和 `verifyReport` 取得实际报告路径，再调用本 Skill 自带导出器；不要猜测报告文件名：

```powershell
$export = Join-Path $skillDirectory 'scripts/Export-RelayDeploymentEvidence.ps1'
$restore = Join-Path $skillDirectory 'scripts/Test-RelayPrivateGitRestore.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $restore -VerifyReport $verifyReport -EvidenceDirectory $remoteEvidence
if ($LASTEXITCODE) { throw 'Inspect the Git/LFS recovery report before marking the project ready.' }
& $ps -NoProfile -ExecutionPolicy Bypass -File $export `
  -ProvisionReport $provisionReport -VerifyReport $verifyReport -EvidenceDirectory $remoteEvidence `
  -CandidateArchive $remoteArchive -ExpectedSha256 $expectedSha256
```

检查导出结果、文件存在性及可访问性。向用户报告目标工程、SDD、包摘要、各项实际结果、证据位置与剩余阻断；不泄露凭据、私有 IP 或机器专属配置。`VerifyOnly` 沿用该工程已完成的 provision 报告，与本次 verify 报告配对导出；找不到原报告时标明缺失，不能声称完整交付。

## 用户指定远端 WorkBuddy 桌面时

吊桥的导出证据应包含 `PlayableRelay.Drawbridge.Play` 的三条引擎 Info，分别覆盖角色走过不可见桥面、走过可见桥面、A/B 时机与重试。完整部署同时需要同一工程的 provision 和 verify 报告均为 `ready`。若用户要求部署后复验，保留额外那次 `project.test` 的独立报告和引擎截图。若用户要试玩，将游戏入口和按键交给玩家，由玩家操作。

在已授权的远端控制会话核对目标设备与 WorkBuddy 窗口。通过远端 Computer Use 打开一个新的本地任务，选择空工程目录，沿用 UI 显示的默认模型。将独立初始化 Skill 放在该客户端可访问的位置，在对话中引用它并给出项目、SDD 和玩法要求。记录 Skill 读取或调用、脚本退出码、工程提交、UE 测试名与结果。设备侧的空目录、模型回复或进程启动只能说明相应步骤。若工具仍在执行，观察同一任务并读取其新报告。

要验证从空工作区开始的对话，先将已核验的初始化 Skill 解压到工作区旁边，在 WorkBuddy 中正常打开空目录。首条对话直接给出该 Skill 的绝对路径、独立工程与 SDD 目录，让默认模型依次调用 `plan-project`、`provision-project` 和 `verify-project`。若已有非空目录触发信任提示，保留原目录与客户端设置，另外准备一个空目录。编译期间查看原调用的进度和阶段日志，避免重复启动同一部署。

验证 WorkBuddy 原生安装时，进入「专家·技能·连接器」的「技能」，选择「添加技能 → 上传技能」，选取交付的本地 Skill 包。在「已安装」核对名称，在新任务中调用并记录实际执行。WorkBuddy 5.11.3 远端实测看到了「上传技能」入口和会话中的 `/` 提示。从解压目录读取 `SKILL.md` 的验收应单列。[WorkBuddy 官方技能指南](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)

工程创建后，让同一客户端从项目里读取任务记忆并执行已登记的 SOP。关卡手调应从已保存资产读回。默认本地 Memory 可在无 LLM 时使用。远端 Hub 连接及 `memory_task_sync` 单独验收。遇到上游 `task_hub_required` 时保留本地检查点，向调用者返回连接状态。

## 验证开发工具和编辑器在断网时可用

在需要保持远控的 Windows 开发机上使用 AppContainer。准备 UE 5.9、MSVC、Git/LFS 和锁定的离线材料，先用待发布 ZIP 运行维护测试 `tests/acceptance.ps1`。将它输出的验收目录和离线材料目录传给运维包里的脚本。示例使用初始化 Skill 安装的 Python。

```powershell
$python = Join-Path $env:LOCALAPPDATA 'PlayableRelay/runtimes/python-3.11.9/python.exe'
& $python -I (Join-Path $skillDirectory 'scripts/offline-sandbox/verify.py') `
  --acceptance-directory $acceptanceDirectory --installer-directory $installerDirectory
```

脚本只使用验收生成的独立种子，默认在公共文档目录创建一次性工程副本，可用 `--evidence-directory` 指定现有的测试父目录。它先从宿主验证同一外部 TCP 目标和本机监听可达，再以无网络能力的 AppContainer 身份执行原版工具脚本与项目 MCP 的 `project.find_object`。UE 5.9 使用沙箱自己的文件缓存和离屏模式，编辑器 Python 必须读回已保存的方块位置与材质。查看 `sandbox-result.json` 的 `hostControl`、`isolation`、`toolPython`、`editorPython`、`runId` 和结果摘要。首次失败的阶段、MCP 回执与 UE 日志留在本次证据目录，AppContainer 配置由脚本回收。云端无引擎的 Windows 运行器另用临时的进程防火墙规则验证工具端。两种做法都保持远控联网。

使用已配置的专用测试工程，先在材料目录备齐工具 Python 锁文件指定的 ZIP。可在联网时用 `scripts/Test-RelayOfflineProject.ps1 -Mode Rehearsal -Project <工程.uproject> -InstallerDirectory <材料目录> -EvidenceDirectory <证据目录>` 验证准备情况。演练的返回状态为 `rehearsed`。

目标机进入独立的断网测试环境后，以同一组参数运行 `-Mode Disconnected`。脚本在四个阶段记录活动非环回网卡数。发现活动接口时返回 `network_connected`。脚本核验工程运行时清单，检查缺材料错误能点名所需 ZIP，再从离线 ZIP 安装专用工具 Python。编辑器端发现并运行本工程的 `project.snapshot_asset_state`，在真实 UE 进程中读取已保存的 `/Game/Maps/RelayStart`。两侧均保留解释器版本，编辑器收据含引擎版本、运行编号与摘要。成功状态为 `passed`。脚本只观察网络状态，断开与恢复网络由测试环境控制。

## 只有聊天通道时回传证据

可直接传 ZIP 时核对导出器给出的文件长度和 SHA-256。目标机与接收机之间没有共享文件夹时，Agent 可用本 Skill 的 `scripts/Transfer-RelayEvidence.ps1`。先在目标机运行 `-Action Describe -Archive <证据.zip>`，记下字节数、摘要、总片数。随后对从 1 开始的每个序号单独运行 `-Action ReadChunk -Archive <证据.zip> -Index <序号>`。每次命令会返回一行；用支持独立保留每项输出的授权通道传送，各行在接收端专属目录内分别保存为文本文件。缺少某片只补该片。

接收端运行 `-Action JoinChunks -ChunkDirectory <分片目录> -OutputArchive <目标.zip> -ExpectedSha256 <源摘要> -ExpectedBytes <源长度>`。返回成功后再解开摘要和截图。连接端展示的进度通知、截断片段或发送端声称“已发送”都不能作为已收到全包的凭据。

## WorkBuddy 项目级入口

用户选择工作区时，可用本 Skill 的 `scripts/Install-RelayWorkBuddyProjectSkill.ps1` 在该工作区放置独立初始化 Skill。先确认该工作区、目标机器可访问的初始化 ZIP 和可信 SHA-256；脚本需 Windows PowerShell 5.1，不要求系统 Git、Python 或 uv。示例：

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$install = Join-Path $skillDirectory 'scripts/Install-RelayWorkBuddyProjectSkill.ps1'
& $ps -NoProfile -ExecutionPolicy Bypass -File $install `
  -WorkspaceDirectory $confirmedWorkspace -SkillArchive $remoteArchive -ExpectedSha256 $expectedSha256
```

脚本只安装 `playablerelay-init`，先核验 ZIP 摘要、结构和内部发布包，再在同一工作区卷内原子放置。相同内容重跑返回 `reused`；已有不同文件或本地修改返回 `conflict`、退出码 2，保留原文件。错误返回 JSON 的 `errorCode` 和 `recovery`。腾讯文档定义项目 Skill 位于 [`.codebuddy/skills/`](https://cloud.tencent.com/document/product/1831/137016)，每项包含 `SKILL.md`。

在新任务的技能选择器查找并调用项目 Skill。若选择器未列出且已核验项目文件，可在对话中引用 `.codebuddy/skills/playablerelay-init/SKILL.md` 继续计划和部署，记录实际调用方式。输入框里的 `/` 用于命令补全。[WorkBuddy 任务栏](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Task-Bar)

跨客户端交接时，第一客户端把本次工程、实际 UE 运行 ID、测试名、参数来源和读值写入 `project_shared` 的任务记录。第二客户端只接收工程与任务名，从该工程 Memory 读取原记录，按其中的选择条件重新读取实例。交互编辑器可用时，直接使用 `project.record_actor_properties` 和 `project.compare_actor_properties`。若监听端口属于另一工程，用目标工程自己的 `project.test` 另行取得测试报告，以不同运行 ID、地图身份、实测字段和关卡摘要比对。重验已保存值时，在重开后读回。两次报告都应保留。

生成原生 Memory 写入请求时，使用 `operation=record`、`record_kind=validation_result`、`scope=project_shared`、同一 `task_id` 和 `distill=false`。把运行 ID、完整用例名、三项断言与证据摘要放在 `content_markdown`，可省略可选的 `tags` 字段。收到标签错误时保留该回执，用上述字段重试。第二客户端用 `memory_read` 的 `search_records` 按任务定位记录，随后用 `get` 读取正文；比较记录 ID、成功与失败数及独立 UE 报告的断言。

`installed` 或 `reused` 只证明本地文件已就位；输出的 `clientDiscovery=not-verified` 和 `playtest=not-verified` 表明不能据此声称 WorkBuddy 已发现 Skill 或游戏已完成。已有工程工作区也可安装，安装过程保留现有工程和用户文件；创建新游戏时仍按 `plan-project` 确认适合的新工程目录。打开目标工作区后，通过该客户端实际发现和调用 Skill，再以项目 API 和真实测试证据分别验收。尚无该客户端或远端证据时明确报告缺口。

## 用新人对话测试自带模板

1. 记录清理对象、归属、字节数和删除结果。保留共享服务、独有证据和活动工程。新建空工作区时，另记已安装并复用的工具，供读者判断本轮是否覆盖首次装机。
2. 在远端 WorkBuddy 默认模型输入玩家真正会说的话。保存首条原话和实际追问。运维侧的脚本、路径、工具名和诊断保存在验收记录里。
3. 初始化返回 `ready` 后，查实际地图与玩家。用户要求自带第三人称跑酷时，目标为 Third Person 的 Platforming 变体。检查工程 MCP 能否找到对应模板动作，保存第一次结果。若需升级运行时，另记候选清单 SHA-256、调用方和重试结果。
4. 通过工程 UEEditor MCP 在该地图进入 PIE。保存地图、玩家 Pawn、游戏输入、画面和同轮日志。幸存者用例分别检查移动与跳跃、怪物追击与自动攻击、经验拾取与升级选择、一分钟胜利及失败后的重开。每项写实际观测结果；种子工程的成功报告归在部署检查。
5. 完成开发验收后交付游戏所在位置、版本、启动方法和操作。由玩家亲自开始一局。交付时保留可进入的关卡或开始界面。若玩家之后主动反馈手感、难度或喜好，将其原话连同版本记入工程。
