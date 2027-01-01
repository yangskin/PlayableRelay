# Windows 远端部署实测问题记录

## dev51 WorkBuddy 1.0.37 design reminder test

The previous Windows QA host did not appear as a connected Codex remote device. Repeated requests for its chat list and the existing QA session failed before transfer. No candidate was sent and no remote project, registration or user file changed. There was no active remote desktop session available locally.

The local WorkBuddy 5.13.2 expert manager validated and registered the candidate in an isolated configuration. All 17 files matched the archive. The manager reported no current session ID. This test covers local registration only. The local Memory test completed two items across a missing brief, a revised draft, an idempotent retry and a fresh session.

On the next attempt, the existing local relay started and its HTTPS check returned 200 with a valid TLS certificate. The remote host and its QA sessions remained unavailable. The alternate cloud desktop was minimized. Windows declined window activation twice with `GetCursorPos` error `0x80070005`. No remote conversation was started.

A separate local check unpacked the actual 1.0.37 expert, verified the embedded dev51 init ZIP and 263 manifest entries, and ran its task tools against an isolated real Memory MCP and synthetic readiness receipt. Six initial items plus two additions produced eight unique evidence entries across 14 calls, including an idempotent retry and a checkpoint followed by a fresh session. No task navigation asked for design confirmation. Gameplay evidence was simulated. This cannot establish what WorkBuddy would say or do during a live request.

The next ChatGPT App connection reached the original QA session. The Windows target rebuilt the candidate on commit `3b467eb83e34438db403063dc674f0edf01c9859` with the pending changes. Both digests matched the local files before deployment.

| ZIP | SHA-256 |
| --- | --- |
| WorkBuddy expert 1.0.37 | `39bb1b6629331b3daa683aca2d381d00dfe2de34132ae95f119da0c1a1acc115` |
| Embedded initialization 0.2.0.dev51 | `542d56b7b50824e0e20c4385a260eb4f4f15c382873e0cc5e5cf24fc7c08a746` |

WorkBuddy 5.13.2 on the remote host required UTF-8 output for the expert manager and rejected validation in a staging directory. The private expert destination was unused. Validation and registration succeeded there. All 17 installed files matched the archive, including skill 1.0.45. Other registrations were unchanged. Despite the manager's missing session ID warning, the desktop detail page showed 1.0.37. The operator invoked this private expert. There was no global copy of the skill.

### Live WorkBuddy observations, 2027-01-01 (UTC+8)

Both provisioning and independent verification of a fresh UE 5.9 project returned `ready`. Verification reported `nextAction=null`. The brief still contained only its template. WorkBuddy showed a project trust prompt before the first request. The isolated project configuration contained only two project-bound MCP entries. The operator opened this project normally and kept global permissions unchanged.

- **Long task.** The operator asked for a playable five-step charging challenge at 10:58:33. WorkBuddy began writing C++ at 11:00:48 without a design or start confirmation. After nine failed builds, the tenth succeeded at 11:32:47. WorkBuddy resumed tool calls after a context limit at 12:07 and after `Max turns (500) exceeded` at 13:01. Client-generated recovery messages also carry the `user` role. Check their text before counting human interventions.
- **Original addition.** The operator queued a reset key and a persistent session high score in the same conversation during implementation at 11:01:18. The exact request arrived automatically at 14:08:43.287, about 3 hours 7 minutes after queuing. At 14:13 the expert was rebuilding the high-score display and reset hint. No one advanced the queue or sent a third prompt. This verifies continued execution. Gameplay acceptance requires separate evidence.
- **Queue control.** The first short control ended before an addition could be submitted and was excluded. In a fresh conversation with the same expert, a 90-second file comparison kept the first task active. A second documentation request was visibly queued by 13:30:19. WorkBuddy emitted `acp-terminal-state` at 13:31:49.100, delivered the exact second request at 13:31:50.743 and finished it at 13:32:00.919. The operator verified both files and their contents. Only the two intended requests were submitted. The 1.643 seconds measure the gap after the first terminal event, excluding time in the queue.

The short control demonstrates automatic execution after the prior turn finishes. It does not establish immediate steering during a long turn. Record design questions, client queue delays, tool permissions and gameplay test results separately.

## dev38 field verification

The first cross-clone mismatch is fixed. [Windows regression](https://github.com/yangskin/PlayableRelay/actions/runs/50516154080) repeated the private push, independent clone and byte comparison across all 17 Unreal skill directories. The release and client workflows repeated those checks against the published downloads.

On the Windows QA host the first capability probe used Python 3.15 with the project's 3.11 native dependencies. The probe failed before it could establish editor coverage. Run the probe with the project tool Python 3.11.9 and the matching installed MCP packages. This retry passed. Keep the launcher's independent verify receipt and the capability probe separate.

WorkBuddy 5.13.1 exposed the private expert manager through My Experts. No dedicated ZIP picker was visible in the tested view. After an input error, read back the conversation before submitting. The manager initially inspected the archive and stopped. A second instruction requested the actual private upgrade. The previous 1.0.19 registration and files were backed up. The 17 installed files matched the published 1.0.22 standard expert. Installation alone gives no evidence of new-session behavior.

Opening the independent project brought up a trust choice. Normal mode can run project scripts. The client stopped before the task was sent and the operator was asked to review the exact directory.

The operator confirmed the exact fixture and opened it in normal mode. A fresh Balanced session using private expert 1.0.22 recovered the previous QA context and wrote one requested design note. Independent readback verified its hash and the verbatim creator reason in shared Memory. Compare against a baseline taken immediately before the session. This project already had an untracked input file, an earlier note and changes in the shared journal.

In a fresh, read-only conversation the expert found the exact reason and path without changing Design, the shared journal, Git status or HEAD. Its explanation also drew on an earlier QA task. When reviewing a handoff, score the quoted reason separately from contextual inferences and verify that each reason belongs to the right change.

The UI summary named recall commands but did not show the first request arguments. Keep independent compact verification separate from the expert's own tool usage. Preserve the original UTF-8 files when reviewing localized output.

The three restored-project readbacks passed. The console rendered part of the localized binding label incorrectly. Reading the original receipt as UTF-8 recovered `StatusLabel.文本` without replacement characters. Compare the source and destination fields and check the saved JSON before diagnosing corrupted project data.

## dev38 deployment preparation

The [first Windows project clone](https://github.com/yangskin/PlayableRelay/actions/runs/50515109859) changed the bytes of the C++ diagnostics reference. The previous attributes only protected Gameplay and UI reference directories. Apply the reference rule across all managed Unreal skills and compare every installed skill in the independent checkout. Discard pre-fix candidate digests.

The first Windows QA clone of the public repository stopped with a GitHub connection reset. No environment was provisioned. Keep that attempt separate from installation and retry in the isolated QA directory with verified sources. The official source archive and release asset API remained reachable. The first source snapshot lacked three LFS bodies after reusing verified cached files. On retry, the QA host reconstructed all 24 LFS files using their pointer sizes and SHA-256. Its independent runtime, initialization ZIP and ChatGPT plugin builds matched the Windows CI digests. The first application inventory used an unsupported PowerShell host. Windows PowerShell 5.1 returned the installed package and the official updater independently reported up_to_date.

## 2026-12-19 · dev34 和 dev35 WorkBuddy 充能玩法验收

标准专家更新前已备份测试机上的旧私有版本。注册工具提示已打开的会话可能仍有缓存。新任务开始前，在 WorkBuddy 界面核对到专家 1.0.18，安装目录中的 12 个技能文件与 1.0.26 独立 ZIP 逐项匹配。初次部署和独立复验的默认 PIE 都通过，两个运行编号见[实测记录](../../../docs/validation/dev34-workbuddy.md)。

完成环境复验后，测试编辑器已关闭。WorkBuddy 发现项目绑定的 `project.open_editor` 并发起启动。交互式启动时出现显卡驱动已知问题对话框。测试人员选择保留当前驱动继续，未更新系统组件。该对话框需要与编辑器连接状态分开记录。

WorkBuddy 后续识别到本工程的离屏编辑器 PID 24312。首次会话读取 Gameplay、C++、蓝图、UI 四套技能并执行了 `task-begin`。开始写 C++ 时没有找到 `review-brief` 记录。dev35 把首次开发的简案状态查询提前到专家和 Gameplay 技能入口，列出每种状态的下一步。事后审阅不能代替先前缺失的审批记录。

首次会话在查找蓝图目标值写入能力时过早判断原生工具缺失。测试人员向原任务发送了组合查询提示，提示在客户端排队，不能直接认定后续操作是该提示触发的。新版蓝图技能指引先查询 `GetDefaultObject`，再以返回的实例引用查询 `GetProperties` 和 `SetProperties`，编译后重新获取默认对象。需要分别记录使用的提供方、实际读写、重开后的值和运行行为。

首次玩法自动化报告通过，但 `b094cc755f1f4aceaa5b8b04b23f1f8c` 的成功提示被右侧边界截断。WorkBuddy 修改文字布局，重跑后 `767edfe6bd684612a9f499c84886ce33` 显示完整重置提示。保留两次运行的原始帧和[界面局部对比](../../../docs/validation/dev34-workbuddy.md#first-real-client-run)。检查文字字段和控件内容之后，还要确认玩家能看见整句话。

原会话后续按原生组合将目标从 3 改为 4。构造编译参数文件时出现语法错误，文件没有生成，修正后再编译。另有一次 `SaveAsset` 结果解析异常，单独保留该次异常记录。重新打开编辑器后读到 4，随后恢复为 3。该轮证明编辑器持久化，玩法中目标的实际作用另验。

复核旧工程简案时，维护命令误用了 `-Project`，得到 `invalid_request`。改用 `review-brief -ProjectDirectory <目录>` 后返回四项空白。测试设计者以 QA 身份审阅、确认并开始了同一摘要的后续复测。dev35 专家在新的空白工程收到直接开始制作的请求，主动执行审阅，补齐草案后等待确认，未提前改动玩法源码或资产。

更新旧工程的两份受管技能时，文件已经替换，Git 保存步骤因编辑器可能有未保存的内容被保护机制阻止。核对本工程 PID，经项目 MCP 非强制关闭，重新执行同一范围的更新成功。自动生成的 `d6dad3a6f9bbc6cac41c63aa58f5c7ad08037e5b` 只对应技能和受管状态。验收时应分别记录文件摘要、更新退出码和玩法提交。

dev35 的独立 WorkBuddy 会话没有预告原生命令。客户端使用工程里的新版技能和已有工作目录，原生读回默认值 2，第一次 PIE 按两次却显示 2/3。重新编译蓝图后，采集 `a9130b7876304699a9a715b1bc6df24c` 的第 14 帧显示 2/2 和成功说明。恢复目标值 3 并重新打开编辑器，采集 `24aa3e75a9a647f28cb4c16f6a8b380e` 显示 3/3。检查编辑器读回、磁盘持久化和实际按键表现时要分别取证。

对 `SaveAsset` 的 `editor_mcp_unavailable` 错误做了请求文件核对。复用的 `save-bp.json` 有 172 字节，合法 JSON 在第 171 字节已经结束，末尾多出一个右花括号。严格解析给出 `Extra data: line 1 column 172 (char 171)`。该请求在客户端解析阶段失败，不能据此推断编辑器离线。已把结构化序列化和完整解析步骤加入部署 SOP。初期还有一次在 PowerShell 使用 `printf` 的命令环境错误，需按实际命令环境选择文件写入方式。

WorkBuddy 用结构化数据生成请求并校验后，原生 `EditorToolset.AssetToolset.SaveAsset` 返回 `success: true` 和 `returnValue: null`，`IsDirty` 为 false。重开后再次采集，目标为 3。恢复后的 `PlayableRelay.Charge.Play` 运行 `5511fd1820e94d83b67620b8e159912d` 通过。测试机本地玩法提交为 `bda232d0cc072e711d22065a1fe4a4b1260a32c6`，新增两个资产的 Git LFS 完整性检查通过。

客户端也曾对本轮 QA 编辑器使用 `force=true`，偏离非强制关闭要求。随后的诊断核实项目归属、PIE 已停止及资产无未保存改动，使用 `force=false` 并重开读回。最终 WorkBuddy 显示专家 1.0.19，内置技能与 1.0.27 包的 12 个文件一致。新增玩法后的原方块回归 `ea92570ba0ff45268da66cbe6776b5d9` 通过，交付时编辑器停在起始地图，未运行 PIE。

## 2026-12-19 · dev33 跨克隆与界面截图

本机完整回归在克隆后发现 4 个受管文件因自动换行导致的冲突。为技能附件指定字节保留规则，增加克隆后摘要校验。默认试玩改为采集包含 UMG 的视口。远端以独立目录重建，初始化包、技能、标准专家的摘要分别为 `912277ef8b143ef84508f51397a9e5f867258d04ec1c68b6a08018621e62cd1e`、`31934a493909d71bde09cdbf67a5785aec4da1766030eb3e7df336e73aab7b90` 和 `1dfb78f634e4b4eec3498a8baee37f2c25f989702e5c7861d277e3ce98a2efa6`。三项均与本地一致。

两次远端工程检查各 9 项通过。首次部署和独立复验的 PIE 运行编号为 `81215f215c314ad29efc5aa1665f0b90` 和 `892ea150d1db4ea29211fd1298c8c96b`。初始、收集和重置的画面都含 UMG。打开测试编辑器并核对工程与原生服务。专家管理器首次在控制台输出时遇到编码错误，给该次进程启用 UTF-8 后，1.0.17 校验和注册通过。管理器提示已打开的会话可能未刷新，需另查实际会话。

客户端显示并调用专家 1.0.17。复测时保持编辑器在线，向会话明确给出 MCP 读取要求。首次只读调用传入的资产路径缺少对象名，WorkBuddy 自行补齐包路径后的对象名再读。使用 `/Game/UI/WBP_RelayStatus.WBP_RelayStatus` 后读到控件树、ViewModel 和绑定。对照最初自然语言问答，应单独记录这次带工具提示的结果。

客户端的 `GetWidgets`、`ListWidgetViewModels` 和 `ListWidgetViewBindings` 调用与答复可见。答复中的绑定 `491e15b2-4ad3-92e8-563d-78966b1f294b` 为 `RelayStatusViewModel.StatusText → StatusLabel.Text`，方向 `OneWayToDestination`，与本机独立读回一致。会话结束后通过 MCP 请求非强制关闭测试编辑器。

独立技能 1.0.25 的官方上传检测显示“未检出风险行为”。在“继续安装”处，远端电脑操作规则要求对未发布的本地软件逐次确认。单独记录扫描结果，不把它计为全局独立技能安装成功。标准专家自带该版本技能，实际安装的 12 个文件均与 ZIP 逐项哈希一致。`skill-comparison.json` 摘要为 `878a42da09457050f559bf202fe3f0345052c00b8fb210cbfd021827b63f1610`。

## 2026-12-19 · dev32 界面与专家复测

在独立源码副本和独立工程复测。启动界面时延迟载入 WBP，保留已有 ViewModel，并为缺少实例的手动数据源调用 `SetViewModel`。测试检查首次显示、收集和重置三个阶段的源字段和控件文字。远端核对到下列摘要。

| 候选包 | 本地和远端的 SHA-256 |
| --- | --- |
| 初始化 0.2.0.dev32 | `fba8bb9d9fe53c47c79009bb634cc4f2bbcc45fa0bbee305373389287acabbad` |
| WorkBuddy 技能 1.0.24 | `dfe58f07441742872fcdb8707ee497611ab65e73f84f6d6cf832476a3bc75484` |
| WorkBuddy 标准专家 1.0.16 | `c2158d0cd4787f50bac91dd087aeb1b3e56306fe14e3174dfde8630539af596b` |

管理器校验和注册通过后，客户端卡片仍显示旧专家 1.0.14。普通关闭仅隐藏窗口，重新显示窗口未刷新版本。分开核对安装文件、客户端卡片和实际会话。

远端首次部署与独立复验均通过，PIE 编号分别为 `2baf8ed3c56f45998930cb3980ca6407`、`7ee4747e23864d5da953170bcf7cb9e8`，复验回执 SHA-256 为 `fc52677a741527c43aa28558619fe230e0d4ff7ec25ea3e911fdd3c2dddea7b9`。原测试截图缺少提示，另经工程 MCP 采集，运行 `fdf45f52a5d64d8f83fef9ff836c3915` 的中间帧可见左上提示。独立技能上传一度停留在安全检测，等待后显示未检出风险行为。客户端提示选择工作区打开方式，在获得对该独立测试环境的授权后正常打开并提交只读查询。

首次会话能定位 WBP 和 C++ ViewModel。采集结束时已关闭测试编辑器，WorkBuddy 读取实时绑定时旧端点已失效。只记录静态定位成功。后续独立复验完成后，先经工程绑定 MCP 的 `project.open_editor` 重开编辑器，核对身份及原生服务状态，保持编辑器在线到客户端问答结束。

## 2026-12-19 · dev30 界面技能和 WorkBuddy 私有专家

远端在独立目录重建时，初始化包摘要一致，第一次构建的 WorkBuddy 技能与指定摘要不同，专家打包器拒绝继续。测试机复制了较早的客户端源码，缺少上一轮已验证的解包文件。保留失败包，补齐相同基线后重建。初始化包、技能和标准专家分别与本地 SHA-256 一致，才进入安装验证。

| 候选包 | 本地与远端一致的 SHA-256 |
| --- | --- |
| 初始化 0.2.0.dev30 | `c7cd4aa754649c46be92925af62a19c2a3f5f8b374068aabcda3b07df46f7e7d` |
| WorkBuddy 技能 1.0.22 | `d11687b11c9ed09bb4eb43ba50f73d354ed4f56433c906873b26b00d55a88b62` |
| WorkBuddy 标准专家 1.0.14 | `8733e1db087c734e18f9038a8c9cb6eb196cc4a45c3068e3c79e4a49d405f845` |

WorkBuddy 的私有专家管理器安装后在“我的专家”显示 1.0.14。首次新建改名工程时编译成功，编辑器在载入 MVVM 蓝图模块前尝试解析提示界面。实际 PIE 收集后的文字检查失败，`PlayableRelay.Seed.Play` 为 0 成功、1 失败。运行编号 `456e1b4571e64a3dbe78ea7245cf943b`，报告 SHA-256 为 `6528cbac1fcab9dbaf812e22adb324c8ff46a35bc37cd0988bef141713bd95bb`。保留首败回执，停止该版本的工程就绪和客户端问答验收。

## 2026-12-17 · dev29 工具链验收

Windows 首次构建 `49994958893` 的运行时与初始化包生成成功，客户端仍指向 dev28，找不到旧 ZIP。用远端构建结果固定 dev29 的初始化包后复测。独立验收机下载源码在 100 秒后超时，codeload 不支持断点续传。保留残片并从头下载后解压成功，核对 22 个 LFS 对象。

请求 uv 下载 Python 3.11.9 时未能完成。改用初始化部署已缓存的同版本 Python，独立两次打包一致。查询 WorkBuddy ZIP 大小时误用旧文件名，按新生成的 1.0.21 文件名读取成功。修正版本固定后，首版候选在 Server Core 工作流 `49995925523` 全新安装 Build Tools，自动装入 Clang 22.1.3，编译器探针和 clangd 检查通过。补全离线布局命令后重新打包复测。

[更新后空环境复测](https://github.com/yangskin/PlayableRelay/actions/runs/49997447321)成功。无 Visual Studio 的 Windows Server 2022 自动安装 Build Tools，`clang=22.1.3 clangd=true`。标准 Windows 回归的第一个版本 `49995911116` 通过。第二版测试包下载过程中连接中断，按 32 段重新下载并核对 GitHub 归档 SHA-256 `cbee01b17f84584f92956018e18f7397a45e473a71172a9b6c9ac5b6c40bc89f`。两台机器重建的第二版初始化包、运行时、客户端目录和 WorkBuddy 技能的摘要逐项相同。

UE 验收机的 VS 2022 Build Tools 已具备 MSVC 14.44、Windows SDK 和 NETFXSDK。候选 ZIP 的计划只列出 `Microsoft.VisualStudio.Component.VC.Llvm.Clang`。Base 组件先完成，Clang 的 VSIX 为 2,231,986,345 字节。安装器仍写入时不能依据 Base 的成功码宣告全部就绪。等待约 38 分钟后，签名已核验的微软安装器退出 0，检测到 x64 Clang、clangd 19.1.5 和内置头文件。未请求重启。第二版运行时的 `tests/environment.ps1 -Provision -EvidenceDirectory …` 验证复用成功，PATH 保持不变。纯回归误带仅安装参数组接受的 `-EvidenceDirectory`，被 PowerShell 拒绝，保留原始失败并改为仅传 `-Archive` 后通过。

### 无 XZ、无 ZIP 的首次启动

客户端冷启动不能依赖旁置 ZIP 或预先缓存。修订打包后，`50006087227` 首先在旧的 WorkBuddy 摘要处停止，未放宽校验。两台 Windows 机器得到一致的新包 SHA-256 `ea5bca53d74dcbc908238d5aef85a7986792601d5e844c108126a0eb8458922f`，大小 2,997,188 字节。同步更新技能说明和专家固定值。

验收机的系统 bsdtar 3.5.2 读取实际 tar.xz 时尝试 xz 子进程失败，退出 1。清空测试上下文，给独立技能设置新的 LOCALAPPDATA、系统 PATH、`PLAYABLERELAY_OFFLINE=1`，未提供旁置 ZIP。工程计划退出 0，下一步为 `provision-project`，未创建工程。环境计划使用 `-PlanOnly -Offline`，退出 0，未启动安装器。两次均未留下初始化 ZIP。两份报告的摘要见 `docs/validation/native-first.md`。

空缓存标准专家及独立技能均通过。独立测试副本起初未带 `dist/skills`、`dist/marketplace`、`INSTALL.md` 和 `README.md`，按固定版本补充源码文档并指定归档参数后，原版客户端及专家套件通过。空白容器 `50006137098` 和 `50006525646` 均不挂载旁置初始化包，离线首启成功。

### 缺少系统 tar 时安装 XZ Utils

微软系统 tar 保持原状。手工获取上游 ZIP 时直连被重置，经官方公开资产接口取得 1,103,678 字节的 XZ Utils 5.8.5，核对发行摘要后确认 x64 的 xz.exe 无需额外 liblzma.dll。安装脚本在实际部署时先使用该公开接口，必要时再用固定版本直链。首次联网自动安装生成的 `xz-init.zip` 与 dev29 初始化归档完全相同。首次模拟 tar 缺失误用了源码文件名 `unpack-workbuddy.ps1`，导入包内实际入口为 `scripts/acquire.ps1`。该次未命中缺失条件，不能算作通过。

修正临时副本的实际入口后，确认系统 tar 定位路径指向不存在的文件。解包退出 0，原始 ZIP 摘要与 dev29 一致。安装脚本改动后的首个构建 `50007474210` 被上一版 WorkBuddy 固定值挡住。按验收机和托管构建共同得到的摘要更新专家和文档，重新生成客户端和两种专家，原版测试全部通过。测试保留既有描述长度告警，29 字的市场简介短于建议的 40 至 50 字。

[最终空环境复测](https://github.com/yangskin/PlayableRelay/actions/runs/50007870076)在无旁置 ZIP 的容器中完成离线工程计划、全新 C++ 工具链配置及 XZ Utils 的在线安装、离线复用。日志显示 `XZ_AUTO_INSTALL_AND_REUSE_OK` 和 `CLEAN_WINDOWS_SCAFFOLD_OK`。核对独立程序 SHA-256 为 `a12a6d835f7a6badc2d67969592fb195b4fca123d727eba596ce89c3a09e1e2f`。

更正缺失 tar 的测试副本后，独立验收和最终打包回归均解出原始初始化 ZIP。第一次最终专家部署误将归档下载保持在离线模式，因此成功启动内置读取器，未安装新程序。保留回执作为离线结果。仅对联网部署进程启用归档下载后，空缓存和无旁置 ZIP 下自动安装 XZ Utils，复验再禁用下载，程序写入时间和哈希均未变化。三次工程检查均通过九项。独立维护验收也已通过。详见 `docs/validation/native-first.md` 的报告摘要。

### 更新已授权的私有测试专家

Windows 界面安装流程要求临场确认，未提交该草稿。改用 WorkBuddy 自带 expert-manager 的文档化本地校验和注册流程。升级前核对原专家 16 个文件与正式 1.0.12 归档完全一致，备份目录和注册清单。首次校验因终端编码失败，进程级 UTF-8 重试通过。更新后的 16 个文件与本轮标准包 1.0.13 逐一匹配。重新注册已存在的同名记录成功，同时脚本告警缺少创建会话标识，需另查当前账号的“我的专家”可见性。

在 WorkBuddy “我的专家”页确认同名专家及版本 1.0.13 可见。第一轮输入查询时发送按钮禁用，清除未发送草稿。确认新任务、已选工作区、私有专家和均衡模式后正常重试，输入框未显示新文本，发送仍禁用。没有发送请求，没有新的 UE 调用证据。未绕过界面限制。两个版本的应用对话和脚本结果分别记录。

## 2026-12-17 · dev28 原生 MCP 与 Fab 远端验收

### 发布前重新取源

在旧验收副本只更新两份提示词后，重复构建通过，但初始化包和运行时的 SHA-256 分别以 `777db4e2` 和 `1e150663` 开头，与发布固定值不符。未使用这组包部署。浅克隆停滞后，按完整提交 `e245da8ad899577a6b13e0f07ddcf6082b7f1f11` 下载源码，核对 22 个 LFS 文件的大小和摘要。归档清单显示旧副本的 `seed-files.txt` 和 `seed/RelaySeed.uproject` 与提交不同。

在全新目录按该提交重建，初始化包 SHA-256 为 `263c7cf5cd8b0ac0721b24be11ed108b6a27213f1735ad2bc4053bf5cb08ddb7`，运行时为 `7683d252c78940600374e240e2decd4a861ba8bd7d74a25fa66cbec42f94067b`。独立重建两次均相同。Windows 托管验收通过四个客户端包的内容和入口检查、WorkBuddy 两种专家包的重建与内嵌技能校验。保留系统不支持 XZ 时的原始 ZIP 摘要检查。

Windows Server Core 空环境工作流 `49977538892` 在第一步返回 `ARCHIVE_READER_UNAVAILABLE`。验收机的 bsdtar 3.5.2 也只列出 zlib。托管 Windows 上支持 XZ 的环境通过了启动测试。验收机使用经核验的同版本 ZIP 缓存时，独立技能和专家内嵌技能均返回 `planned`。在单独的客户端副本传输补丁时，末尾上下文空行被裁剪，首次应用失败。恢复原始 5,931 字节后成功重建。

WorkBuddy 1.0.20 修订版在系统无法读取 XZ 时先检查旁边的原版 ZIP，联网模式下可以使用现有下载器取得固定发行版。离线解包保留 `-Offline` 和 `PLAYABLERELAY_OFFLINE=1`。两层 SHA-256 均需匹配。发布前容器通过只读挂载提供原版 ZIP，发布后另测无缓存下载。

修订版技能为 2,999,408 字节，SHA-256 为 `683ce88031d48aa6abd498551fe739b05b53c3e2cbed53d24923b1a6447ccb13`。验收机首次把 `-Offline` 传给了 `start-project.ps1`，参数不被接受。该开关供环境入口 `initialize.ps1` 使用。工程入口以进程变量 `PLAYABLERELAY_OFFLINE=1` 控制解包，使用与技能同目录的原版 ZIP 时返回 `planned`。空容器复测 `49978236295` 运行到预期的 `engine-required`，记录 `CLEAN_WINDOWS_SCAFFOLD_OK`。

独立工程两轮均通过九项检查和 PIE，Git/LFS 恢复通过，Fab 匿名查询返回 4 条商品和 2 个卖家。详情请求按预期返回未登录。完整能力套件再次在 UBT 生成索引时退出 6。引擎第三方工具目录及系统 PATH 均未发现 Clang x64 和 clangd。UBT 支持进程级 LLVM_PATH，官方便携包直连超时，匿名 API 测速约 44 KB/s，未安装系统组件。单独复测后半段的视口截图和游戏画面采集通过。详见仓库 `docs/validation/native-first.md`。

### 发布后的客户端验收

先公开初始化版，再从已发布 ZIP 重建客户端。两次自动检查在客户端附件公开前尝试访问 `clients-v1.0.20`，公开安装器收到 HTTP 404。待客户端发布后，在相同提交重跑 `49980331184` 和 `49980330580`，两者的原始启动器下载、目录摘要核对、升级、复用及保留用户修改的检查均通过。分批发布时需要区分这两个时间点。

验收机通过公开资产接口下载原始初始化 ZIP。打包时 PATH 缺少 uv，改为已安装的受管 uv 0.13.10 绝对路径和 Python 3.15.2。四个客户端 ZIP 和两个专家 ZIP 的摘要与公开附件一致。验收机没有 XZ 支持，两个独立空缓存分别从技能和标准专家内置技能运行计划，均自动取得原始 ZIP，返回 `planned`，下一步 `provision-project`。

[公开入口的空容器复测](https://github.com/yangskin/PlayableRelay/actions/runs/49980668490)禁用候选目录和额外初始化 ZIP，返回 `CLEAN_WINDOWS_SCAFFOLD_OK`。证据归档 SHA-256 为 `4c5d972a126a8dc6ad680783af371edaf2b9093b646baf622fb533a41498f701`。

远端 WorkBuddy 5.13.1 在“我的专家”显示了同名私有专家。早期候选与发布版共用版本号，须核对文件摘要，保留原始配置。停在界面导入之前，未覆盖已有专家。ChatGPT 本地执行工作区没有可直接调用的导入接口。独立验证两个正式包的 Windows 入口时，先运行 WorkBuddy 专家内置技能，确认其编辑器退出后运行 ChatGPT 插件内置技能。两轮均为 `ready`、九项通过，PID 分别为 22984、11980。两轮均经 Epic 读取场景并执行 PIE。原始报告摘要和时间见仓库 `docs/validation/native-first.md`。

### 远端同名专家更新

用户确认更新后，在 WorkBuddy 的私有专家管理流程中，Bash 计算摘要的尝试被安全策略拦截。管理器已核验发布包摘要，未显示拒绝更新。首次任务在核对原专家归属前停止。核对提示后从已完成的摘要检查继续，未重放被拒绝的命令，也未更改安全设置。

管理器报告旧专家的 16 个文件与上一次测试包一致。备份这 16 个文件及注册清单并逐项验证后，重新注册同名专家 `playablerelay-expert`。安装后的 16 个文件与正式标准包逐一匹配。新旧包版本号均为 1.0.12，正式包 SHA-256 为 `d899c36d095f64cd7fd8c4eabf5eb857c2bb97201682bd233e93f129a61a0c42`。首次打开独立验收工程时，WorkBuddy 提示选择工作区打开方式。该选项涉及脚本运行权限，交由用户决定。

用户打开工作区后，用更新后的标准专家发起一次无工具名称提示的场景查询。WorkBuddy 主动检索并调用原生 FindActors，返回三项实际场景对象。回执和查询原文见仓库 `docs/validation/native-first.md`。WorkBuddy 本轮结束后再安排 ChatGPT App 验收。

ChatGPT 的本地工具接口不能创建并绑定插件和工程的专用对话。可见的会话列表中没有确认适用的专用空白测试会话。未向其他对话发送消息。独立解包并按插件技能要求查询原生对象，核实真实工程及原生调用成功。该结果不计为 App 对话自主选择。

### 提示词行为复测

北京时间 08:50 至 08:53 两次发送准备请求均返回 `Remote environment is offline`。10:45 原验收会话恢复连接。远端核对了两份提示文件的摘要，在同一独立工程临时替换工程规则和编辑器技能，保留其余配置和三个兼容路由。

首轮使用 Codex CLI `0.178.0-alpha.5`、`workspace-write` 和三个无历史会话。默认客户端的服务列表没有列出工程的两个 MCP，命令行经工程入口查到编辑器 PID 12680，但未通过进程和监听端口核验。非交互式客户端出现 `approval request failed`。场景对象查询未获得实例，地图来自磁盘，PIE 状态来自日志推断。三项都未取得实时原生业务回执。结束时通过项目 MCP 非强制请求关闭该编辑器，恢复两份原文件，原有未跟踪的输入配置摘要未变。

首轮原始客户端日志按场景、地图、PIE 排列，SHA-256 依次为 `2df8205f0e2360909480029efddc6b35af5c05cf967a813ed7252d0684b95bb3`、`fcb70f1f24d9df870240aeda76ff7346af1ce86f02502aba4167f29a41316e0b`、`83c6cf14d54eb55739e58eb74bcb416a566fdb10a40f385a6080e6eadcdb6fad`。

第二轮仅为测试进程加载已部署的两个工程 MCP 服务。客户端列表中两个服务均启用，定义与工程原配置一致。非交互式 `codex exec` 对工具调用返回 `interactive approval is unavailable in exec mode`。地图组尝试查询工程身份及原生状态，未获得实时回执。PIE 组从日志推断。场景组的原始日志被第三轮同名文件覆盖，不能独立复核。

第三轮单独调整身份核验提示语。场景组向 `ue-editor-mcp` 请求了 `project.native_search`、`editor.get_project_identity` 和 `project.native_status` 三个动作的 schema，均因缺少交互审批而取消。未执行另外两组。两轮结束后还原了工程规则。采用交互客户端复测时，按轮次、用例和时间隔离输出，保留首次调用证据。

改用交互式客户端后，按用户指定的验收产品停止 Codex 测试，改由远端 WorkBuddy 进行一次只读查询。WorkBuddy 5.13.1 显示“我的专家”两栏均为零，已安装技能列表为空，检查本地私有专家与技能目录也未发现 PlayableRelay。工程中有编辑器技能，但本地专家当时无法选中。未发送查询，关闭了测试编辑器并恢复两份原文件。

查看入口时远端操作误触了企业微信连接器。随后界面显示连接失败，报错 `on-demand install failed: Marketplace update failed`。未进行登录、授权或重试，无法从界面判断是否留下部分缓存。

用户授权导入后，通过 WorkBuddy 的“我的专家”私有专家创建助手提交了标准包 1.0.12 的本地导入请求。用户本人处理 Windows Defender 防火墙弹窗后，原会话报告导入成功。已核对本地专家版本 1.0.12，并从界面召唤专家创建新任务，没有重复提交。用户本人处理了“选择打开方式”的工作区信任提示。

WorkBuddy 的单次新人查询通过。使用原始候选工程规则和编辑器技能，临时文件 SHA-256 分别为 `558fd1ec6f00006406efd071977bf71b400d6f7bfe5f82b0bf6096460286bf7e` 和 `4d82afbce782bb37d34a76b86b42254c931ee741573b223e3e7a50a55417e11c`。活动中实际执行 `project.native_call` 调用 Epic 的 `EditorToolset.LevelToolset.FindActors`，PID 6200，返回 11 个对象。请求和回执 SHA-256 分别为 `94b519d58ef2065debecf99c0043432398bac0fed90dcdd3625bb4120276ee07`、`420c22271064517e64dd0e80a38b460b7125fdba9308db8863daee6739ed1b9a`。非强制关闭后确认编辑器退出，两份规则与原版一致，原有输入配置摘要未变。已保留本地专家及其包内技能。

### 提示词调整前的部署记录

远端 Git 部分克隆取得提交对象后，检出长时间没有收到数据。改用同一提交 `4de002a2a294bf9445617ce0d40444063e407665` 的 codeload 源码归档，按指针核对并补齐 22 个 LFS 文件。地图为 18,461 字节。完整清单摘要为 `6a81dc001b5c35642956655ec847d5ed3453afc4bb8a58cb4f36e08bef04d354`。

传输补丁时同一标记出现两次，按完整段内容去重后重组，压缩包摘要与发送端一致。uv 首次尝试下载 CPython 3.15.2 未成功，改用受管 Python 3.11.9 后通过锁定构建。远端执行通道一度返回 Windows 错误 3，恢复后在同一目录继续。直接用嵌入式 Python 运行客户端打包脚本时报 `No module named 'package'`，改为受管 uv 环境后生成四种客户端包。

候选 WorkBuddy 包首次验收在 `check_workbuddy_pin` 失败，原因是候选包名和摘要尚未登记。公开安装入口保持原发布版本。

登记首次候选摘要后，客户端验收发现四个包的技能头部均为 CRLF。Windows 在缺少 Git 工作树的源码副本上应用差异时改写了换行。在独立副本中按仓库属性还原受影响的 41 个文本文件，保留 `.cmd` 的 CRLF 与二进制文件原样。重新打包的初始化 ZIP 为 `9d35767794d1a95210a1b28e06ecb2f430fc5d182b163aa2ec6471629f6451cf`，运行时 ZIP 为 `a8f3cc388b8d29304b227fcbe9b884322c4baa881c75357ee89bbe5ad8936d56`。7 个路由测试、5 个原生目录测试、工作流 schema、运行时升级事务和 15 个工程技能的包审计通过。

第二次用 uv 获取 CI 指定的 CPython 3.15.2 成功。使用新摘要和 LF 源文件重新生成四个客户端包，WorkBuddy 1.0.20 为 2,998,877 字节。客户端和专家 1.0.12 均通过前面的包检查，但系统 tar 缺少 XZ，空缓存计划返回 `ARCHIVE_READER_UNAVAILABLE`。用同一份经过摘要验证的 dev28 初始化 ZIP 放入隔离缓存后，WorkBuddy 入口返回 `planned`。未更改系统解压工具。

首次 CRLF 归档在独立工程中部署、复验和两次 PIE 均通过。修正换行后，在另一套空工程和独立 SDD 上重新验收。两次重建的摘要与 LF 候选一致，环境、包更新和历史回归通过。部署及独立验证均为 `ready`，私有 Git/LFS 恢复得到完整地图。证据 ZIP 为 282,809 字节，SHA-256 为 `0ddbdd9ed86a287be1a5ba56b209f0b978df071607d8dcc7b9e5d52be81491bf`。

实测 `SearchFabListings` 和 `SearchFabSellers` 允许匿名搜索，`GetFabListingDetails` 虽然标记为只读，仍返回 `Not signed in to Fab`。要求详情成功的首轮测试失败，原始回执 SHA-256 为 `99ad443f056d2ba8a574680aa57d166354150f89c97cd7651137391acc5ea939`。另开编辑器执行 `--fab-keyword castle --expect-fab-sign-in-required`，搜索返回 4 条免费商品和 2 个卖家，详情明确拒绝且未回退。未登录测试通过，回执 SHA-256 为 `f4490a9f5f73f0bed9e2b2881bcf94b56e14540761d60d3628b6992a0688a9ed`。已登录详情仍未验收。

`tests/ue59_project_capabilities.py` 的 `project.prepare_cpp_index` 返回 `cpp_database_failed`。UBT 返回 6，日志为 `Clang x64 must be installed in order to build this target`。控制台日志 SHA-256 为 `60dc97182678df56c22cf8a5bd233c7b5b46d9661a12a944beaad065ca7914cc`。该套件后续的定义跳转、clangd 诊断和采集未执行。工程编译及 PIE 由部署流程单独验证。

## 2026-12-14 至 15 日 · WorkBuddy 专家 1.0.11 冷启动与回执覆盖

WorkBuddy 5.12.3 市场页面显示的独立技能是 1.0.18。实际召唤的专家 1.0.11 内置技能 1.0.19，固定使用 dev27。首次规划时缓存为空，Windows 自带的 tar 无法解开内层 XZ。WorkBuddy 调用下载器取得原始初始化 ZIP，核对 SHA-256 为 `c0b80d7a190283d00d3275a726a59123b5a0617041c5b2bdbf8c4aedecf338d2`，在同一会话重试规划成功。这条恢复路径需要可用的下载源。

部署期间远端连接中断。重连后检查原工作区，确认 WorkBuddy 仍在运行，未重复发起部署。UE 5.9.0 CL 61469031 上的部署和独立复验各通过一次 `PlayableRelay.Seed.Play`，运行 ID 分别为 `bb469cd8dc9a438c8669fb98385cd0eb` 和 `48a1abbbb1794a34af0ebeaeab314c79`。复验通过全部九项检查，返回 `ready` 和 `nextAction=null`。独立克隆通过 Git/LFS 恢复检查。

两次操作都写入 `Saved/PlayableRelay/environment-ready.json`。首次部署回执尚未另存，复验就覆盖了它。复验 JSON 的 SHA-256 为 `adf5e58158c0c72ce61d2d201f17f9bb1f88cb6436251ad143b629b77a7fcc13`。两次运行日志均保留，但缺少首次原始 JSON，无法导出需要两份回执的证据包。按[部署流程](deployment-sop.md)为 `provision-project` 和 `verify-project` 分别指定 `-ReportPath`。使用默认路径时，在启动复验前另存部署回执，导出前分别核对两份回执的 `action`。

另开 WorkBuddy 会话后，同一专家通过项目绑定的 UEEditor MCP 完成 `fab-public` 检查。工具集采样为 115、120、120，最终发现 2,357 个子工具。10 项抽查均通过，公开商品和卖家搜索各返回 3 条结果。个人库、购买和安装未测试。连接再次中断后，重连核对已完成的报告，SHA-256 为 `8b0f919087fe1bd5f6f85134cfd6ad6d6112e8a9b63d84083d9287e66c283762`。

## 2026-12-14 · UE 5.9.0 正式版 CL 61469031

原源码暂存区没有有效检出，新克隆耗时过长，远端停止了这次克隆，改从提交 `d8082a80ade312b7d81a86f1e640919395fa940a` 取回部署脚本和 SOP。两端核对 dev25 初始化包与客户端固定摘要一致。全新中性工程的部署、独立复验、两次 PIE 和私有 Git/LFS 恢复均通过。导出证据 ZIP 的 SHA-256 为 `5b15e43e8f041bb38aba7ec5c1c10396043d25a51cd2c19c80da302de6bcdd6c`。

- dev25 在上述检查通过后调用 `project.discover_editor_tools` 仍然失败。其宿主引用的 `Python3/Win64/python.exe` 不存在，正式版的解释器位于版本子目录。首败回执 SHA-256 为 `5ebcd3f8f65953015d87169c880e58367e54dd6d0cbe438990f00c45d97169b5`。修复时将宿主切换到工具端受管解释器，保持引擎安装不变，另验编辑器内置解释器。
- dev26 首次发现 115 组、2,250 项。UTC 16:41:42.950 读取目录，16:41:43.149 至 16:41:43.458 之间追加注册五组 Python 工具。之后获取参数时沿用了先前的名称。PIE 后再次发现 120 组、2,357 项。两次报告 SHA-256 分别为 `02d207caa73a77d7a340009670cc69c46f66173848d5109ca66f45139d1e5a55` 和 `3c6d807d3bcc3b04036d0babab6519d2bfcd98d51e971f7aed331465c339d12d`。PIE 运行 `708a0e835fd348bbb345073a63d34a36` 通过。
- dev27 等待两次名称集合一致，两轮均依次采到 115、120、120 组，最终均为 2,357 项。带公开 Fab 搜索的 10 项和本地 8 项全部通过。报告 SHA-256 分别为 `fa083d12909109ab426c4b2aa1e94e3f8fdecc8494771de58ae3eee94ebf1c7c` 和 `ec989681e8feaafdbc2960e5f8cbbd94a48b0af0d367aabfa47b767a1326c26d`。PIE 运行 `5ca15fab7110408b9981ac3db37a8491` 成功 1、失败 0，截图可见方块和提示。汇总 SHA-256 为 `5da3a58231a93f28157dbd2abd5e35fb23a56bed0798dcf7b39691d232417f9f`。

两次修复复验都在独立副本中配置新运行时，复用本次已编译的中性工程二进制文件。远端按差分重建后逐包核对，dev27 初始化包 SHA-256 为 `c0b80d7a190283d00d3275a726a59123b5a0617041c5b2bdbf8c4aedecf338d2`。

记录来自专用 Windows 10 验收机的连接会话、A09 首装记录，以及 UE 5.9.0（CL 60738873）贪吃蛇工程。阶段一使用 0.1.0 系列部署包，UE 5.9 实测使用 0.2.0 系列。每条记录列出可辨认的现象、Agent 采取的动作及复验依据。

| 环节 | 实际现象 | 处置与复验 |
| --- | --- | --- |
| 远程连接 | 桌面客户端对中继发起直连，连接停在 `SYN_SENT`，约 21 秒后出现 Windows `10060`。浏览器能联网。 | 在该机已配置的系统代理下对照测试，客户端使用系统代理后 WebSocket 返回 `101`。用户重新连接后才开始设备操作。复用时只检查用户已有的网络配置，并让客户端重载已确认的改动。 |
| 候选包传送 | 两台机器之间没有映射共享盘。早期把 ZIP 分成四段，会话将它们记为委派工具输出，只读取普通用户消息的接收器得到 `0/4`。 | 按已授权来源收齐片段并验证长度及 SHA-256 后，0.1.0.dev2 的 44,144 字节 ZIP 运行了 28 项命令记录。后续使用限时的单个构建产物地址，先核对外层归档，再核对独立 Skill。接收端无需保存仓库凭据。 |
| Git 与 Python 检测 | Agent 客户端自带 Git/LFS/Python，普通用户 PATH 缺 Git/LFS，Python 命令是 Store 别名，uv 不存在。常规环境的 `attach/save/restore` 退出 1。 | 分别记录常规环境和临时进程的工具来源。独立进程使用客户端 Git 完成地图恢复后，又从正常环境实测初始化，安装专用 uv/Python 并通过原生探针。可用解释器要实际运行。 |
| Git 安装交互 | 0.1.0.dev4 调起 Git 向导，停在 Install 和 Finish，外层脚本持续等待。远端旧会话也未及时收到主会话里已给出的安装授权。 | 当时用户确认后完成安装。初始化 Skill 后续使用校验过的 Git 安装器静默运行，复跑先检查实际 Git/LFS 版本。该远端最终复用了已装的 Git/LFS；无 Git 时的静默参数另有安装器回归。 |
| PowerShell 宿主 | 从客户端宿主启动 Windows PowerShell 5.1 时，继承的模块路径令 `Get-FileHash` 加载失败，首轮计划退出 1。独立 Git 证据脚本读取加密凭据时也遇到系统模块加载错误。 | 入口优先使用 Windows PowerShell 5.1 自带 Modules；独立脚本需要相应系统模块。0.1.0.dev5 在原始宿主环境下的计划、初始化和 doctor 均退出 0。远端从私有 Gitea 独立克隆并取回 18,461 字节地图。 |
| 开发工具首装 | Windows 10 起点缺 uv、可用 Python、Gitea、MSVC 与 Windows SDK。仅恢复 Git 文件无法完成原生编译。 | Agent 用锁定材料初始化 uv、CPython、SQLite Gitea，静默安装微软 Build Tools 2022 和 SDK。微软安装器退出 0。实际用 MSVC 14.44 和 Windows SDK 26100 编译、链接并运行 Win64 探针。 |
| 可选云端执行 | Cloud CLI 已登录，提交时出现 `no cloud environments are available for this workspace`，该会话的仓库 API 查询返回 404，网页版需要登录。 | 当次未创建 Cloud 任务。构建包用已授权的构建通道交付，游戏在两台 Windows 机器上运行。普通本地 Gitea 工作流无需 GitHub 或 Cloud 授权。 |
| 引擎定位 | 早期仅从常用目录、注册表和 Launcher 清单读取，没有找到正在准备的 UE；旧包的 `check` 也曾因缺 UE 5.8 失败。 | 重新读取远端当前清单及实际安装目录，核对 `Build.version`、两个 Editor 程序和 `Build.bat`，确认 UE 5.9.0、CL 60738873。引擎安装期间可先验收 Git 和外部工具；已知路径使用 `-EngineRoot`。 |
| 编辑器构建 | 0.2.0.dev4 的 Memory、Git 和 C++ 探针已过。UBT 在 `SwarmInterface` 报 `Could not find NetFxSDK install dir`，工程部署停在 `build`。排查时猜测的模块源码目录也不存在。 | 读取 `Saved/Logs/RelayBuild-*.log`，按已安装 UE 的 UBT 源码确认注册表查找方式。补装 `Microsoft.Net.Component.4.8.SDK` 后原工程越过该错误并真实编译成功。0.2.0.dev5 将检查加入初始化，验证 `mscoree.h` 和 x64 `mscoree.lib`。需要查看源码时先用文件搜索定位。 |
| 微软安装参数 | 对已安装的 VS Installer 执行 `setup.exe modify ... --wait`，实际退出码 87。 | 保留 `--quiet --norestart`，从 `setup.exe modify` 参数中去掉 `--wait`，由 PowerShell `Start-Process -Wait -PassThru` 等待，退出码为 0。新装使用的 Build Tools 引导程序有自己的参数。正式安装器按产品和执行文件构造命令。 |
| Git 克隆复验 | 0.2.0.dev5 首次手工克隆检查假定创作工程的远端名为 `origin`，实际只有 `relay`。 | 使用部署报告中的 `gitRemote`，独立克隆后对克隆自身的 `origin` 执行 LFS 拉取。远端 `git lfs fsck` 通过，地图本体与 HEAD 的 LFS 指针一致。运维脚本 `Test-RelayPrivateGitRestore.ps1` 已按此区分来源仓库与克隆。 |
| 证据回传 | 远端生成的证据 ZIP 有 191,098 字节。一次命令输出整份 Base64，读取聊天历史时每项最多返回 20,000 字符。同一工具调用内的进度通知没有变为独立的命令记录。 | 改为每个分片一次独立命令。接收端用 `Transfer-RelayEvidence.ps1 -Action JoinChunks` 拼回了全部 32 片，长度一致，SHA-256 为 `4f7b9c81bc19952f53aa002b76621aefd6cc942ed1a06981a95267c75dfa7a42`。解包核实了九条玩法记录和 1280 × 722 的远端截图。 |

阶段一原始报告保存在验收归档的 `0.1.0.dev4/remote-a09.json` 与 `0.1.0.dev5/remote-a09.json`。本轮每次实际使用的候选 SHA、报告、Git/LFS 恢复与 PIE 画面从该次证据目录取。真实设备指纹、完整路径以及详细日志保存在授权的验收设备上。

## WorkBuddy 图形客户端，新工程实测

| 发生时 | 观察与处理 | 复查 |
| --- | --- | --- |
| 远端 WorkBuddy 首次运行 | Windows 显示公用网络入站通信提示。测试沿用现有网络设置，继续在已连接的桌面会话操作。 | 同一会话完成工程部署，返回 `ready`。 |
| 默认模型为新工程编译 HUD | WorkBuddy 首次编译反馈 `UCanvas::StrLen` 的调用与 UE 5.9 签名不符。 | WorkBuddy 修改调用后再次编译成功，独立 PIE 结果按该工程的 Automation 报告核对。 |
| 独立启动的 VC++ 运行库 | WorkBuddy 测试机报告运行库为 `14.44.35211.0`，UE 启动器提示需要 `14.50.35719.0` 或更新版本。 | dev6 复查采用微软签名安装程序，返回 0，读回版本 `14.50.35719.0`。再次启动后出现编辑器窗口和单独的显卡提示。发布入口为 `ue_playtest_prerequisites.ps1 -Action ensure -RootDirectory <引擎或试玩解压根目录>`。 |
| NVIDIA 驱动提示 | 运行库更新后，远端 UE 5.9 报告当前显卡驱动为 536.25，提示建议 582.28 或更新。 | 随后在原驱动上实际看到了旧方块工程的编辑器、RelayStart 关卡和方块。先识别提示类型，再用真实视口核对工程是否成功打开。 |
| Skill 的发现方式 | WorkBuddy 5.11.3 默认 Hy4 flash 会话从解压目录读取了 `SKILL.md` 并完成工程。 | 该次记录验证了目录调用方式。技能管理页导入与会话显式调用各自保留界面和运行证据。 |
| 项目级 Skill 工作区 | dev6 初始化包通过内外两层哈希校验后，进入独立工作区的 `.codebuddy/skills/playablerelay-init/`。WorkBuddy 打开该目录时提示选择打开方式，说明受限模式会跳过项目配置。 | 文件就位、正常打开工作区、原生列表可见、默认模型实际运行分别记录。当前该次检查停在选择打开方式。 |

## Windows 云端回归

GitHub Windows 运行器使用短路径 `RUNNER~1` 作为 TEMP，Git 报告的工作区路径则含完整用户名。独立试玩包测试检出成功，随后在计算嵌套工程相对路径时返回 `ValueError: ... is not in the subpath`。打包脚本现在先解析描述文件、仓库根和临时克隆的实际路径，再计算相对路径。回归使用带空格和中文的嵌套工程，从两个提交分别取回 LFS 本体和当时的试玩说明。

私有 Windows 运行器的 WorkBuddy 安装测试曾输出成功标记，作业却以 1 退出。最后一条用例有意传入损坏的 ZIP，Windows PowerShell 5.1 将其子进程退出码留在 `$LASTEXITCODE`。验收脚本现在只在全部断言和清理完成后显式退出 0。坏包的安装动作仍返回失败码。

向私有草稿暂存约 350 MB 的试玩 ZIP 时，整包请求在 900 秒后超时，16 MiB 分片也遭到连接重置。维护脚本 `tests/publish_playtest_parts.ps1` 可按大小分片上传。它在服务端逐片核对长度和 SHA-256，断线后复用已确认的分片，并保留原 ZIP 总摘要。只有全部分片确认后才触发试玩验收和整体校验。

## WorkBuddy 吊桥工程，0.2.0.dev12

| 环节 | 实际现象 | 处置与复验 |
| --- | --- | --- |
| 私有制品 | 接收端请求制品时收到 HTTP 404。 | 发送端提供限时只读下载，接收端核对外层归档和三个组件的 SHA-256，再运行初始化 Skill。 |
| 项目 Skill | 正常打开工作区后，输入框键入 `/` 未出现该 Skill。在新任务的 workspace 分组中，从“更多操作 → 技能”搜索 `playablerelay`，5.11.3 显示“未找到技能”。 | 默认 Hy4 flash 从项目的 `.codebuddy/skills/playablerelay-init/SKILL.md` 引用后得到 `planned`，新建工程编译通过。该次验收覆盖项目路径调用。 |
| 工程绑定 | 之前的方块测试编辑器监听 55558，新工程在 `editor-mcp` 阶段返回 `editor_port_in_use`。尝试改为 55559 后包校验失败。旧插件的关闭动作只接受 `force`。 | 恢复了通过清单校验的脚本，重新打开旧工程。吊桥工程自己的 `project.test` 另启引擎自动化。两边均取得新报告，部署的 `editor-mcp` 阶段仍未达到 `ready`。 |
| 已登记工程试玩 | dev12 的独立宿主查找 `Read-RelayJson` 失败，UE 尚未启动。 | 远端使用工作区兼容处理后得到了真实吊桥 PIE 报告。dev13 在宿主中直接读取登记文件，修正包已在本机通过同一测试。分别记录包版本、兼容处理和 UE 结果。 |
| 工程 Memory | 首次写入把带点的测试全名放入标签，工具拒绝写入。 | 测试全名保存在正文，标签改为工具接受的 `validation`、`mcp`、`workflow`。在同一任务重试，用 `memory_read` 读回项目共享记录。 |
| 复核脚本 | PowerShell 序列化单次调用时丢掉 JSON 数组。第一版数值解析把正文句点读入最后一个数值，未从 UE Info 行取得对应字段。 | 将调用列表按数组序列化，从同轮 `index.json` 的 Info 取值，分别解析 Memory 与引擎的三个十进制数。在原报告上重验，三个字段均匹配。 |

## WorkBuddy 吊桥工程，0.2.0.dev13

| 环节 | 首次现场情况 | 处置与复验 |
| --- | --- | --- |
| 打开工作区 | 预置了项目 Skill 的目录触发 WorkBuddy 的信任提示，无法用它证明从空工作区开始。 | 保留原目录，另建空工作区。经 SHA-256 核验的 Skill 位于旁边。默认 Hy4 flash 在对话中按绝对路径读取 Skill，计划返回 `planned`，首次部署与独立复验均返回 `ready`。 |
| 引擎定位 | 环境里保留了过期的 UE 路径。 | 记录实际编译用的 UE 5.9.0 和项目身份。工程创建前 55558 空闲，原版初始化包完成九项检查。 |
| 证据导出 | 旧导出器只识别方块与贪吃蛇。本机用真实吊桥报告重现了 `unknown_example`。 | 修正导出器后，远端成功导出 136,114 字节证据包。另一次独立 MCP 试玩通过三条过桥断言。本机回归同时验证缺少可见桥面断言的报告会被拒绝。 |
| 跨客户端记忆 | WorkBuddy 首次写入 dev13 交接记录时使用了词表外的标签，原生 Memory 拒绝，保留首份失败回执。 | 使用受支持的标签重试，独立 Codex 只凭工程与任务名读回同一条记录，并与原始引擎报告逐项核对。部署与试玩均未重跑。 |

本轮四个工程动作均成功，未产生部署失败回执。实测保留了工程原始报告和 UE 截图。[版本验收记录](https://github.com/yangskin/PlayableRelay/blob/v0.2.0.dev13/docs/validation/dev13-release.json)

## WorkBuddy 第三人称跑酷幸存者，0.2.0.dev13

| 环节 | 首次现场情况 | 处置与复验 |
| --- | --- | --- |
| 不重启清理 | 自动审批拒绝删除一个已确认干净、可重新克隆的临时工程，未给出细分原因。 | 保留该目录，单独核对并删除另一份与留存文件 SHA-256 相同的初始化 ZIP，释放 3,103,808 字节。在新的空工作区继续。 |
| 工程就绪 | 初始化返回 `ready`，此时工程只含种子关卡，报告里的 PIE 用例验证的是方块。 | 从当前工程另查官方模板关卡、玩家角色和幸存者玩法证据。逐项结果见维护仓库的 `docs/validation/workbuddy-platforming-survivor.md`。 |
| 编辑器启动 | UE 启动时显示 NVIDIA 驱动版本提示，挡住当前窗口。 | 通过远端界面关闭提示，保留现有驱动并继续本轮测试。 |
| 官方模板 | 原版工程没有发现加入 Platforming 模板的动作，初始化后只有种子地图。 | 保留原版检索；通过受管更新安装独立的测试候选，计划及更新成功，工程重新查询后发现 `project.install_platforming_template_assets`。 |
| 键盘移动 | WorkBuddy 首次试玩报告模拟 W 键未生效。 | 在同一游戏工程复查输入和实际玩家位移；初次模拟按键不计入移动通过。 |
| 对话排队与限流 | 默认 Hy4 flash 在长时间调试中将新的模板请求排队，随后显示免费频率限制和具体恢复时间。 | 保留工程、两份失败报告与模型选择。构建后优先发送玩家的模板请求，在客户端给出的恢复时间后续跑。 |
| 跑酷关卡画面 | 编辑器回执已确认 `/Game/Variant_Platforming/Lvl_Platforming` 和 UE 5.9 CL 60738873，同图一次真实 PIE 采集以 `scene_blank` 失败。 | WorkBuddy 调整渲染设置后，运行 `a0308f9a918d48e6baabb8af0bb19bb4` 成功取得游戏帧。该轮没有输入事件。 |
| WorkBuddy 会话恢复 | 已有预览时原任务页面持续显示“出错了”，重试和重新打开页面均未恢复。 | 在同一工作区以同一默认模型新开 WorkBuddy 对话，用新人语言接续。新对话找到已有 SurvivorGame，并识别出追怪、升级源码仍未绑定到官方关卡。 |
| 平台玩法编译 | 新增跑酷 GameMode、HUD 后第一次构建遇到 `Player` 字段命名冲突。 | WorkBuddy 在原工程重命名该字段并重新构建，保留首败记录。 |
| 平台追击自动化 | `378d539fd2954bf092c278c160f4cb57` 进入平台 PIE 后进程退出，没有生成 `index.json`。当次日志记载运行模式为 `BP_PlatformingGameMode_C`。 | 保留报告目录、末段日志及崩溃目录。现场日志出现 MassEntityManager 的 `IsProcessing() == false` 断言和后续编辑器数据存储断言；与游戏代码之间的因果关系尚未确认。 |
| 玩法可见度 | 游戏帧有角色、击杀、等级和 HUD，但平台边缘与怪物很难辨认，HUD 本身就足以让图像通过对比度检查。 | 归档原始帧及摘要，向 WorkBuddy 反馈实际玩家看到的问题，要求调整游戏照明并抓取新帧。 |
| 一分钟胜利 | 跑酷模式覆盖了 `Tick`，原有 60 秒胜利逻辑没有执行。 | WorkBuddy 修复计时后的胜利分支。最终工程 MCP 命名测试耗时 60.630 秒通过，使用保持存活、自动选择升级的测试条件。 |
| 命名测试入口 | 原版 `project.test` 无法选择 `PlayableRelay.Seed.Win`，早期的胜利报告没有工程 MCP 调用回执。 | 第二候选加入 `TestName`，受管更新 7 项后通过工程 stdio 发现并执行。胜利及失败重开均有独立的 MCP 成功回执和 UE 报告。 |
| 光照复验 | 运行时补光首次编译出现类型错误。 | WorkBuddy 修正后重新构建，新的引擎原帧中可辨认角色、球形敌人、平台边缘与 HUD。保留前后原帧与摘要。 |

## dev14 remote WorkBuddy acceptance, 2026-12-03

The verified initialization archive had SHA-256 `99663bfd7b7c72b9d54b72f95ab130f2ee483c777e18c83fdb5be0cf81bdf7be`. The operator used the removal API on a previous dedicated drawbridge test project. The receipt recorded 20 generated compiler files and 5,642,607,934 bytes removed. The private repository, Gitea data, shared tools and player project were retained.

In a new workspace, WorkBuddy's default Hy4 flash model reached its free usage limit before starting deployment. The UI displayed December 4 at 12:50:03 for the reset. The original conversation and verified local Skill were retained. Treat this as a client quota incident. Keep the Windows executor receipts separate and resume the original WorkBuddy test after its displayed reset.

An independent Windows executor planned a new neutral project. Provision and verification both exited 1 at the editor stage with `editor_port_in_use`. TCP 55558 belonged to the survivor project already handed to its player. The executor preserved that editor. Brief review then returned `environment_required`; confirmation and implementation require the same project's verified environment. To collect independent PIE evidence during the conflict, use the new project's own stdio `project.test` and check its UE report. Repeat environment verification when the target can own its interactive editor. [Release acceptance record](https://github.com/yangskin/PlayableRelay/blob/v0.2.0.dev14/docs/validation/dev14-onboarding.md)

The original WorkBuddy conversation subsequently resumed. Its first provision stopped at `configure-mcp` with `project_configure_mcp_failed`. The attempt log reported `PermissionError: [WinError 5]` during publication of the staged directory to `python-packages`. The exact cause of the access denial is unknown. Retrying the same workspace passed this stage. The next attempt reached `editor-mcp` and encountered the occupied listener. Once the port became available, provision and independent verification each passed all nine checks; each ran a successful seed PIE. The resumed client displayed “均衡”. The operator observed the existing task without changing the model or billing settings. [WorkBuddy field receipts](https://github.com/yangskin/PlayableRelay/issues/3)

During follow-up diagnosis a GitHub Actions artifact link returned HTTP 403 on the remote machine. The operator then received the diagnostic script through the authorized test conversation, verified its SHA-256 against the candidate, and ran Windows PowerShell 5.1 on the original files. The failed provision returned `mcp-dependency-publish-access-denied`; the successful verify returned `no-incident`. Both classifier processes exited 0. The transport error did not rerun deployment or change the client session.

## Native WorkBuddy skill import, 2026-12-03

WorkBuddy 5.11.3 accepted a one-folder ZIP, scanned it and displayed a safe verdict. Its install step subsequently reported an existing `playablerelay-start`. The operator preserved the installed files. Readback showed the skill enabled and all five files matched the earlier 1.0.0 candidate. The duplicate-name message alone gave no evidence of an update. Record the outer ZIP digest and compare the installed manifest, scripts and runtime before testing a replacement.

The operator moved the identified 1.0.0 QA installation to a separate backup directory, then imported client 1.0.1 through the remote WorkBuddy UI. The SHA-256 of that ZIP was `447015a0ec1c150ac68bba92455fcccc7ef35251a55e3453c28a730ebc4ed459`. The client enabled the skill and displayed it in the new-task skill selector. All five installed package files matched the candidate. A natural-language plan attempt on the earlier candidate had returned an unknown error while the default Hy4 flash UI displayed a free-quota reset of 2026-12-04 12:50:03 (UI time). No model or billing setting was changed. The installed version, native selector and file readback establish 1.0.1 discovery. Remote conversation-driven planning and readiness still require model execution.

## dev16 WorkBuddy delivery on December 4, 2026

The dedicated QA computer lacked a GitHub CLI and an authenticated private-release download path. The private release asset ID alone could not deliver client 1.0.2. An authorized maintainer sent a short-lived, read-only GitHub download link for that single ZIP through the designated remote acceptance conversation. The remote operator verified SHA-256 `36b06559a0d4700bd7bb3784d5766fb275c5b76484035e2f4c2f1d7b39fba902`. WorkBuddy then scanned the ZIP, displayed a safe result and presented its installation button. Keep temporary download links and account credentials out of evidence records.

During the subsequent native acceptance, WorkBuddy successfully ran each action without supplying separate report paths. The initial evidence check found both PIE results and missed the independent readiness JSON. Following the verify run back to the project and opening `Saved/PlayableRelay/environment-ready.json` confirmed nine passes, `verify-project`, `ready` and a null next action. Its SHA-256 was `d3a06bc110627e96e075ecafe620dc0d5cb37c19c84204f48dcbf1e84a2d6708`. No rerun was necessary. The default model was Hy4 flash and all five installed skill files matched client 1.0.2. The SOP now describes how to find the canonical receipt and preserve earlier per-action output when required.

## Public guide opened with an existing client skill (dev16)

In a new workspace, WorkBuddy's default Hy4 flash model read the public guide, selected its previously installed native skill and ran the three actions in separate tool calls. The first independent verification stopped at `git-service`. WorkBuddy reported that loopback Gitea was unavailable. The first failure JSON was unavailable, so the exact error code and the reason the service stopped are unconfirmed. WorkBuddy started the service and ran verification in the same tool session. The resulting independent receipt returned `ready`, nine passed checks and no next action; seed PIE recorded one success and zero failures.

During a second new-workspace run, WorkBuddy opened a revision explicitly requesting the public launcher and reported a local policy block on downloading and immediately executing a script. It selected the installed native skill. The public guide now directs WorkBuddy through its native ZIP scanner and installed skill. Other Windows shell clients can use the pinned launcher. A launcher run produces a per-attempt directory with three JSON receipts and returns `skillPath` and `receiptPath`. Record the actual entry point and preserve failed attempts. [Public guide](https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md)

The second run completed using the installed 1.0.2 skill. The operator checked the new project's on-disk `verify-project` receipt: nine checks passed and `nextAction` was null. Its SHA-256 was `653e4a55af1536c9add5adffe25caa1fa8395a3c989fbccb6b91d4fc45600ae9`. Independent PIE run `9620620dbb144b44974f7280fb129596` recorded one success and zero failures. This is native-skill evidence. The downloaded-script path remained blocked by WorkBuddy.

## Recording a new incident

Preserve the first attempt. Record the release and SHA-256, environment, failing step, exit code, searchable error, recovery performed and rerun evidence. Identify unverified causes. Keep field incidents distinct from expected status codes, injected failures and observations on another device.

## Client 1.0.3 follow-up to the interrupted WorkBuddy verification

The 1.0.2 WorkBuddy incident above led to automatic recovery in the public Windows client. On the local test PC, a PowerShell 7 parent initially caused Windows PowerShell 5.1 to miss its built-in `Get-FileHash` during a cold restart. The client now adds its native modules before loading the verified runtime. A stopped disposable Gitea then restarted on its registered port and independent UE 5.9 verification passed all nine checks. Read `gitServiceRecovery` in the client receipt. Existing WorkBuddy installations obtain this behavior by updating their native skill to 1.0.3.

### Native WorkBuddy upgrade from 1.0.2

The remote Windows operator verified the published 1.0.3 ZIP and imported it in WorkBuddy. The native scan displayed “安全，未检出风险行为”. After “继续安装”, the enabled skill still showed 1.0.2. The installed `SKILL.md` and `start-project.ps1` differed from the candidate, and the new `scripts/git-service.ps1` was absent. The init ZIP, `release.json` and `acquire.ps1` matched both releases. The operator verified a backup of the installed copy before using the native uninstall and import workflow. Check the loaded version and all six distributed files before testing recovery.

After the native reinstall, all six files matched. The default model also ran verification during deployment despite the creator asking to verify separately. The operator saved that baseline, then injected the outage outside the conversation. The later single-message verification reached ready. Gitea had exited again when the operator checked after the command. Capture the post-command listener state separately and use a read-only bare-repository HEAD check to confirm the stored revision when HTTP is unavailable. [Acceptance record](../../../docs/validation/public-onboarding.md#remote-workbuddy-103-conversation-and-gitea-interruption)

## Saving a project after the verification command

In the remote 1.0.3 conversation the default model first attempted to commit without a configured Git author. It supplied a temporary commit identity and pushed `f7d76f8995202f5cea13e2c35cb3926729bdc707`. The original unrelated input configuration remained untracked. Creating a second checkout opened a Git login prompt. The operator canceled it without entering credentials. WorkBuddy subsequently found the project's credential arguments, made a separate checkout and pushed its child commit `65c55cc355508392f0b5629bf40ee5bc583a58b2`. Record the prompt and the assisted retry separately.

Client 1.0.4 packages scope-limited saves with the existing per-commit fallback identity and uses the registered Git credential helper within each network action. One invocation owns startup, transfer and readback. Each action returns a durable receipt so later agents can recover a local commit after a failed push. See the [synchronization acceptance record](https://github.com/yangskin/PlayableRelay/blob/main/docs/validation/workbuddy-project-sync.md).

The first prerelease handoff URL returned HTTP 404. The temporary Git tree had a carriage return at the end of the archive name. The maintainer corrected the filename and verified an anonymous download of the immutable Git blob. The remote operator obtained 4,067,197 bytes matching the expected ZIP hash. Check the URL from a separate session and hash the bytes before handing off a candidate.

During a later 1.0.3 conversation the original checkout successfully pulled the peer's new commit from a cold start. All three branch tips matched, and the unrelated untracked file retained its digest. The observer captured the Gitea process exiting with code 1 and a PowerShell parent. That minute contained no matching service-log or Windows crash event. The earlier warning-level termination messages belonged to the deliberate stop. An ordinary shell kept the same registered executable alive after its command returned. Record the result as an observed process exit with unknown initiating cause and use per-transfer recovery for the creator.

When opening the isolated project-level candidate, WorkBuddy displayed its normal-open workspace trust prompt for the new `.codebuddy` content. The operator recorded that prompt before execution. Workspace trust, file integrity and successful conversation actions have separate evidence.

After workspace approval, the default model opened a local Git sign-in dialog on the first generic save request. The operator canceled it without entering any credentials. A later reply appeared to stall after a local commit already existed. Referring to the workspace skill file in the chat produced a `push-project` receipt for that commit. WorkBuddy then performed a fresh scoped save, created a new clone, published a second note there and pulled it into the original checkout. The three branch tips matched. For a repeat, use the [conversation acceptance procedure](deployment-sop.md#verify-saving-and-synchronization-through-workbuddy) and preserve both the initial behavior and the named skill's receipts. [Remote 1.0.4 results](https://github.com/yangskin/PlayableRelay/blob/main/docs/validation/workbuddy-project-sync.md#workbuddy-104-remote-conversation-acceptance)

## Opening the game directory in WorkBuddy

The dev17 candidate placed the English task table, native instruction files and synchronization entry inside the game. Two fresh conversations in the .uproject directory used the default model and a single creator request. The final run recovered a stopped QA Gitea in the transfer process and published one note. The service had exited by the independent postcheck. Verify the stored branch and file in the bare repository and retain the online readback from the transfer receipt. [Engineering record](../../../docs/validation/workbuddy-project-sync.md#dev17-project-directory-discovery)

The independent QA clone had the tracked guides and sync tools but lacked the machine-local editor MCP dependencies. WorkBuddy reported that limitation. Treat saving an on-disk file and verifying unsaved editor packages as separate results. For editor work, configure and verify the project-bound MCP on that checkout. Preserve the original working copy when preparing a separate QA clone.

WorkBuddy wrote a daily client memory file under `.workbuddy` during the first conversation. The operator backed it up outside the independent checkout before the repeat. Both commits contained only the intended note. Inspect the changed paths when testing with a live client and retain unrelated client memory.

## WorkBuddy 1.0.5 import over a previous installation

The ZIP linked from the public README passed SHA-256 verification and WorkBuddy's safety scan. After the operator selected “继续安装”, the client listed one enabled skill with the same name. Its `SKILL.md` still reported 1.0.3 and `release.json` selected dev16. Only `scripts/acquire.ps1` matched among the seven files in the 1.0.5 ZIP. The expected dev17 initialization ZIP was missing from that location. The operator backed up the old skill and verified all seven original files by hash.

Check the active skill directory before starting the deployment conversation. Compare each distributed file with the scanned ZIP and verify the embedded archive against `release.json`. For 1.0.5 the expected archive is `playablerelay-init-0.2.0.dev17.zip`. Record an upgrade collision separately from a first import into an empty skill directory.

For the first-import test, the operator moved the original QA skill folder intact to a separate staging directory and checked its contents against the backup. Refreshing the installed skills list showed an empty list. The same ZIP passed the native upload scan again. After installation, WorkBuddy showed 1.0.5 enabled and all seven distributed files matched the ZIP. This isolates skill discovery on a machine with an existing Unreal toolchain.

## WorkBuddy 1.0.5 single-message deployment and restore

The first provision failed at `configure-mcp` with `project_configure_mcp_failed` and Windows error 5 during the rename to `python-packages`. WorkBuddy reported completing the dependency publication and retried in the same conversation. Preserve the failed receipt and log separately. The later independent verification reached `ready` with nine passed checks and a new PIE report. The cause of the access denial and exact intermediate steps remain unresolved. The UE 5.9 compiler also warned about the deprecated input overload in the seed playtest.

WorkBuddy 5.11.3 showed Hy4 flash. The full selector lacked a selectable Auto entry. The Auto label under custom model setup required a Tencent Cloud Token Plan API key. Check the active model separately from default permissions. Record Auto coverage only when the selected route can be verified.

During the restore audit, querying `origin` failed because the checkout used `relay`. Inspect configured remotes before checking the repository URL. A PowerShell observer also hit an empty pipeline element when formatting loop output. Collect loop results before piping them to a formatter. Both checks were repeated successfully. The original, restore and bare branch converged. Client memory and generated input settings were untracked in the original. [Deployment and restore evidence](../../../docs/validation/workbuddy-readme-105.md)

## Development 18 remote modeling acceptance

The remote Windows host had neither Blender nor the py launcher. Use the verified managed Python interpreter by absolute path. With Python 3.11.9, the isolated Blender 5.3.0 installation, add-on enablement and connector probe succeeded. The independent project verification passed all nine checks.

WorkBuddy displayed a window and Windows reported a responsive process, but New Task, refresh and normal exit did not take effect. The operator reopened WorkBuddy manually. A physical Escape stopped desktop control at window acquisition. After the operator authorized resumption, WorkBuddy 5.12.3 accepted a new task in the isolated project with Hy4 flash selected. The Windows Firewall prompt was dismissed without adding an exception. Record native invocation separately from direct stdio tests.

Early UE previews stayed gray with both a base color factor and an embedded texture. A bound export confirmed one assigned material and three maps. The striped fixture also appeared gray on the first two previews. A full material path and an early short-name lookup returned material_not_found. Verify editor identity, render the mesh several times in one session, then query the exact short material name. The fifth capture showed blue and gold, and the material graph confirmed all five inputs. Elapsed time alone did not establish readiness. [Remote evidence](../../../docs/validation/assetcustoms-dev18.md#remote-windows-acceptance)

WorkBuddy read the project skill, but its first conversation reported no Blender tools and used the configured stdio entry from a local client. The desktop connector manager subsequently showed blender-lab green with 26 of 26 tools enabled. Check for native tool calls in a fresh conversation separately. WorkBuddy's first generated Blender script failed while writing UVs. A retry produced a black texture. After reworking the image generation, the orange and blue bands were visible. Inspect saved image pixels and the UE preview before accepting generated materials.

Retest in a new WorkBuddy task in the same workspace displayed native get_objects_summary and execute_blender_code calls. The latter read back the original BLEND with UVs, one material and a packed image. No firewall change or global permissions change was needed.

The native variant exported successfully but the system Python 3.13 could not load the project's MCP dependencies. WorkBuddy recovered with the project's managed Python 3.11 and reported a passed import. Resolve the verified ue-editor-mcp command in the project stdio configuration first. If the bundle exists, reuse its manifest after checking whether the import already ran.

## WorkBuddy marketplace expert acceptance on December 8, 2026

The first attempt stopped at remote desktop access. The browser window for the remote session was minimized. Desktop input returned `GetCursorPos failed` with Windows error `0x80070005` on the initial activation and on a retry. The browser route stopped before marketplace invocation.

A second attempt used the existing Codex remote connection. Starting a second copy of the forwarding launcher returned `EADDRINUSE`. Inspection confirmed that the existing launcher owned both expected listeners, Windows used its DNS rule, and its HTTPS probe returned 200 with TLS verification passing. The remote device's display name did not resolve as a host ID in the chat tools. The connection's host ID returned the remote chat list and an independent read of the existing chat. This confirms access to the remote Codex host. WorkBuddy execution was still pending at this point.

Local controls passed for both expert 1.0.3 archives, two independent Memory MCP client processes, and the Lisp SOP continuation test. The release candidate asks for task context before development edits and a verified decision before a meaningful commit or handoff. The expert bundle does not declare a Memory connector. Its project runtime generates a Codex configuration and a stdio manifest. WorkBuddy tool discovery and model behavior remain open.

The connected remote Windows session found and summoned marketplace expert `虚幻游戏开发专家` v1.0.3. A first edit reached the test file across directories because a same-named group left the task bound to a different primary workspace. The retest used the `选择本地文件夹` entry to select the directory containing the QA `RelaySeed.uproject`. The expert and `均衡` mode were visible in each of the three fresh tasks. The client's existing `允许完全访问` mode was used for this run.

| Task | Observed result |
| --- | --- |
| A. Set the prompt duration to five seconds for bilingual reading time. | The file changed. The agent reported that project Memory was unavailable in that session. The later MCP diagnostic found no matching shared decision. |
| B. Set the interaction prompt distance to 180 cm so players near a platform edge could see the target earlier. | The agent obtained project task context before editing and wrote and read back a shared decision after editing. An independent project MCP process confirmed the stored reason and record ID `mem_20261208_114624_849d188c04da4129a085b983340bca10`. The operator stopped the reply when it prepared a local commit. Git HEAD verified against the baseline. |
| C. Ask a fresh task what changed and why without repeating either reason. | WorkBuddy recovered the B reason from on-disk records and its conversation snapshot. It reported that its tool list did not expose `project-memory-mcp`. An explicit read-only diagnostic in WorkBuddy then connected to the project's stdio endpoint and retrieved B. It found no A decision. |

The two development requests did not name Memory. The final QA document contained both parameter values and neither rationale. The independent read returned `MCP_OK=True`, `HAS_RECORD=True` and `HAS_REASON=True`. The remote evidence directory retains the response with SHA-256 `8ee418d3c6f6d54573250cf83356339384521b8400ae2065b67cbabd62be2b4f`. The marketplace expert worked on the correct project and could use its Memory MCP through the project entry point. Automatic writing on each task and automatic MCP recovery in a fresh task failed this retest.

The WorkBuddy 5.12.3 session logs show the different paths. A edited the file and wrote a WorkBuddy local note. Its log contains no call to the configured project Memory process. B searched for `memory_read` and `memory_write`, inspected the project stdio manifest and ran the project's `task_memory.py` from Bash. That route acquired task context before the edit and wrote and retrieved the decision afterward. C read the journal and WorkBuddy history, and its explicit diagnostic later opened the Memory stdio session from the project configuration. The logs contain no project MCP call from A to attribute to a server failure.

Candidate 1.0.4 selects the project runtime's `relay.cmd task-memory` entry for context, recall, writes and readback. Every development change requires successful task context before editing and a verified shared decision after the edit, including work left for review. A fresh continuation reads across prior task IDs. The isolated Memory regression verified two distinct decision IDs and retrieval from a third session. The full and lite packages rebuilt reproducibly against the published WorkBuddy 1.0.12 skill.

### Candidate 1.0.4 remote retest

WorkBuddy 5.12.3 registered a private QA expert through its native creation flow. The expert manager reported that the saved prompt body matched the candidate byte for byte. The transferred source SHA-256 was `78452bed7b526124739c470cea7c9b1d35d5a5f704e0456347f1cb4eef641e7d`. Each test ran in a fresh task with the private expert, the selected QA project and `均衡` visible.

| Task | Verified result |
| --- | --- |
| A. Change the collection hint interval from two to three seconds. | The session used the project Memory entry to obtain task context before editing. It wrote and read back `mem_20261208_132115_8acdb9bf263540808f0daab9c727043e` after the edit. |
| B. Change the target highlight distance from 120 to 200 cm. | The second session obtained task context before editing, then wrote and read back `mem_20261208_133053_b40833e4fdb849f88e6976766b4d2651`. |
| C. Ask what changed in the last two tasks and why. | The fresh session called `relay.cmd task-memory` without a Memory hint. The tool result contained the two IDs, and the answer recovered both reasons. It also inspected the archive. The project MCP call was recorded separately in the session log. |

Independent MCP readback recovered both IDs and reasons. The QA file contained only the two new values. Git HEAD matched the pretest commit `a8eab3752cd57e9a5f059a47002474f2c8bb7fac`. The sanitized remote `expert-104-acceptance-summary.json` has SHA-256 `f58843611b294d77ced11e3c7f99312aade6bb485cdc824aff9aabea442416b0`. This retest exercised the candidate prompt in a private expert on the desktop client. The marketplace update was outside this run.

## Project startup acceptance, dev20 and clients 1.0.13

The prior QA checkout had project-level server entries only. Its activation was removed after backup. The existing uncommitted modeling files and separate evidence were preserved. A fresh workspace used the GitHub-published installer and the pinned initialization ZIP. Both deployment and independent verification returned ready with all nine checks, including the UE 5.9 editor and PIE.

A remote ephemeral Codex session could not begin edits in its initial sandbox. The standard workspace-write retry acquired context and changed the QA parameter, but the decision write required a lock below the protected Git metadata directory. File modification alone did not count as completion. The pinned upstream journal takes a writable sidecar lock even when the immutable replica ID is already present. Preserve the sandbox. Dev21 reads and validates an existing ID from the same Git common directory, leaving first creation and all journal writes under their original locks. Missing and corrupt IDs were rejected in a protected-metadata test. The pre-existing valid ID allowed a verified decision without any metadata update.

The WorkBuddy desktop initially returned empty panes and a changed-window error. Restoring its existing window recovered the native UI. The private expert candidate was checked separately from marketplace approval.

## Protected Git metadata and fresh-chat retest on December 9, 2026

The remote Windows fixture started with the public 1.0.13 installer and dev20 in a new folder. The old project's Codex activation was backed up and removed from the active location. No global entry for either service was found. Mixed-use historical projects, uncommitted changes and prior evidence were preserved. The independent UE 5.9 verification returned ready, nextAction null and nine successful checks. The PIE test was PlayableRelay.Seed.Play, run 59a559ba128040fe91559e23dbda412a.

The dev21 release ZIP matched SHA-256 `7b4fee1e34742b7d92ef2273dfe3b14dc5983fefc400d700dfe5f1e6810127bf`. The managed update changed the launcher source, installed launcher, task commands and runtime manifest. The clone identity digest did not change. Both project stdio probes passed. Native registration in the host's MCP panel was not independently verified.

Use ordinary development requests without mentioning MCP, records, commands or AGENTS.md. Put only the values in each QA document. Inspect begin and finish receipts, then ask a new chat for both changes and the reasons, without supplying the answers. Verify with a separate project Memory connection.

| Client | A and B verified decision IDs | Fresh chat C |
| --- | --- | --- |
| Remote Codex, separate ephemeral workspace-write sessions | `mem_20261208_160533_400159b89b924898bb67c681337d6657`, `mem_20261208_160804_47b03291b98542d2ba9d3a522db12c85` | Called task-resume and recovered both reasons. |
| WorkBuddy desktop 5.12.3, balanced mode, private expert 1.0.5 | `mem_20261208_160902_ff47a4c297a04672805fbe0a8629785a`, `mem_20261208_161537_94fa31d7f1914db5adcc234698fbad54` | Called task-resume and task-memory and recovered both reasons. |

Codex changed clue display time from 2 to 5 seconds for reading after turning out of darkness, and recognition distance from 120 to 210 cm for narrow corners. WorkBuddy changed warning duration from 2 to 4 seconds for glare, and interaction detection range from 100 to 190 cm for side mechanisms on a narrow platform. None of the six dev21 sessions showed a native approval card or elevation prompt. The isolated remote skill installation was upgraded to 1.0.14 using the published installer. Reinstall returned reused and the embedded dev21 ZIP matched SHA-256 `def428f049454ccee25476e5618074c2929d7d628603c67ce05259f17a765aad`.

All four changes returned verified=true. A separate read first exceeded the tool's request limit, then succeeded within the limit and returned all four records and reasons. The documents remained local, without a project commit or push. The remote acceptance summary digest was `3a987953a4ddff9c1ff6f820ef95963ff6984e7372dc0a166224b39bf6559a57`.

During private expert creation WorkBuddy produced malformed front matter, corrected it, and checked the prompt body against the candidate again. Expert 1.0.6 updates the install URL and digest in the prompt. Its two archives were checked locally. The desktop test used the already verified 1.0.5 QA role with the dev21 project runtime. No marketplace submission was made. The Codex run exercised the local CLI. ChatGPT desktop UI authorization remains untested.

On the maintainer machine a clean dev21 project also passed provisioning, independent verification and the installed UE capability audit including matching live editor identity, C++ definitions, viewport and gameplay capture. A separate dev20 upgrade wrote and verified a decision while the old Git lock file was exclusively held, retained the replica ID and rolled back all four changes. [Windows release regression](https://github.com/yangskin/PlayableRelay/actions/runs/48101054786) passed.

## Marketplace expert retest interrupted on December 9, 2026

The creator reported that the updated marketplace expert was live. The authorized Windows host initially did not appear in Codex Remote. The existing forwarder still returned HTTP 200 with successful TLS verification. The host reconnected and accepted the marketplace update and validation request in the existing remote chat. The run remained active with no WorkBuddy action or first response, and the host subsequently disappeared again. A backup cloud desktop launch returned Windows `GetCursorPos failed: Access is denied (0x80070005)`.

Marketplace installation, active expert version and Memory behavior remained unverified in this attempt. After reconnecting, check the existing chat before starting anything again. Verify the published expert in the WorkBuddy marketplace and use balanced mode for two ordinary changes and one fresh recall in the isolated dev21 project. Preserve the results of the earlier private-expert test separately.

## Marketplace expert v1.0.6 retest on December 9, 2026

After reconnecting, the remote chat reported that the previous turn was interrupted before any WorkBuddy action. The new run verified the official market detail for 虚幻游戏开发专家 in WorkBuddy 5.12.3. It showed v1.0.6 and developer 正义之伙伴. Each of the three new tasks summoned the expert from that entry and used balanced mode in the existing isolated dev21 project. The QA document contained parameter values only.

| Task | Observed result |
| --- | --- |
| A | `task-begin` succeeded before changing the hint duration from 2 to 5 seconds. `task-finish` returned `verified=true` for `mem_20261209_053846_7588497f02484047a3bee22dfd8d3a28`. |
| B | `task-begin` succeeded before changing interaction recognition distance from 100 to 180 cm. `task-finish` wrote `mem_20261209_054641_eab03ac47331481ebe45aaf109c487ce` and then returned `Decision readback mismatch`. The expert independently recovered the written record and avoided a duplicate write. |
| C | A fresh task proactively called `task-resume` and received `Prior record ID did not match its content`. It independently found both records and correctly answered both change reasons. The QA document and Git HEAD remained unchanged during recall. |

Independent MCP reads confirmed both IDs and exact reasons. Both records were in the same weekly journal. The default `memory_read get` and a request with `max_chars=32000` each returned 4,110 characters and `response_truncated=true`. Both omitted the target records. The read of lines 140–180 returned both records in full. The second request's reason, verification and remaining-work fields matched the stored entry. The final QA document digest was `af5fd006f3aed017dc336b471d60948aba433aa0cac00f50b4b0a0ab8af9f7fd`. No commit or push was made.

A disposable maintainer fixture reproduced both errors with a 14,927-character pack. Bounded line reads recovered the intended record and reason. The runtime's finish and resume commands use a single whole-path `get` and cannot verify entries outside the returned prefix. The marketplace run exercised this failure on an existing journal. The runtime was kept at the released version for this acceptance.

### Follow-up testing of the dev21 weekly journal

Tests used isolated copies of the published Windows runtime with the pinned project Memory server. The installed `tools/mcp_tasks.py` matched the release manifest SHA-256 `3053c9dd501786e67f573c95e6c7ff93c44dd37f053df3bb9ffd41bfeb7c2633`. Synthetic decisions were written through MCP, with separate connections for readback. The sizes below are observed samples. The serialized response budget depends on both character count and estimated token count.

| Test | Observed result |
| --- | --- |
| English journal growth | The short control passed finish and resume. A 10,220-character pack returned in full. At 12,105 characters the response was compressed to a 4,110-character prefix and omitted the latest ID. |
| Chinese journal growth | The short control passed. A 2,681-character pack returned in full. At 4,567 characters the response was already reduced to 4,110 characters. The response estimated 3,339 tokens against a 3,000-token limit. The newest ID was still visible in that sample; later entries fell outside the prefix. |
| Write and retry | At 15,875 English or 15,883 Chinese characters before the new write, finish saved one decision and reported a readback mismatch. In each case two identical retries and one changed-reason retry returned the mismatch and left one record with the same ID and pack digest. |
| New task and resume | With each crowded pack, `mcp-status` still reported Memory available. Both `task-begin` and `task-resume` failed when a selected record was outside the returned prefix. |
| Bounded readback | Even `max_chars=32000` returned only 4,110 characters with `response_truncated=true` and `truncated=false`. Reading bounded line ranges and checking both flags reconstructed both files exactly. The selected entries had matching IDs and full original fields. |
| Pack rollover | A long record moved to a second pack and verified successfully. A shorter record still fit in the first pack and failed verification. The first pack reached 63,522 characters. A new session querying an old record still failed after rollover. |
| Initialization records in a short pack | Before adding a setup marker in the synthetic control, resume returned the same entire pack under both decision IDs. After adding the setup marker it reported success with zero decisions. An independent test using the actual dev21 Memory initialization check reproduced empty history with a verified decision in the same 1,467-character pack. The MCP response for that pack was complete. |

Whole-file reads cause two distinct failures. A truncated response can omit later records. A complete response can contain unrelated records, including the setup marker that causes the whole pack to be filtered out. The follow-up reproduced both behaviors with the published runtime and made no runtime or marketplace update.

### Aligned Memory server and dev22 regression

The independently tested public Memory baseline is `67dc1b5`. Memory `b9866d1` adds the record ID selector to that baseline. The project now follows line and column cursors, checks the ID and body digest on each page, and checks the assembled decision against the original request. The initialization check independently identifies its own records and keeps their verified IDs. A separate decision can quote the entire setup text and still appear in history.

The published-source fixture exercised setup, a journal over the transport limit, two verified transactions, unchanged retries, conflicting retries, fresh recall and SOP recovery across processes and clones. A clean Windows installation of the dev22 runtime also passed `tests/project_mcp_tasks.py`, including disabled services and a deliberately incorrect project binding. The server's historical-pack tests cover duplicate target IDs, quoted entry markers, unrelated duplicates and migrated aliases. [Memory code and regression tests](https://github.com/yangskin/Memory/commit/b9866d10f86ced76ae38785e7ecfbe7c58f738a2)

### Marketplace retest with the aligned dev22 runtime

The remote Windows host ran the marketplace expert in balanced mode on an isolated project. The project had its real initialization record and 14 bilingual QA decisions in the same weekly journal, approximately 30,420 characters before the changes. A and B each read project history before editing. Both returned `verified=true` on their first finish. C ran in a fresh WorkBuddy conversation and recovered both reasons from a natural continuation request. The parameter file contained values only. B had paraphrased the user's reason when writing its decision, and C recovered its meaning.

| Development task | Record ID | Independently verified UTF-8 body SHA-256 |
| --- | --- | --- |
| A | `mem_20261209_071346_5f633df7bcb74d7c8549ec4fa905cf69` | `bf7403d1e13d461e7153db1b9d700c61fcfdc6000dc6d0fdaf43e932f2424085` |
| B | `mem_20261209_072653_84a7565eb33d40c6afd622adc74f44e2` | `ea014bbb8cac3cbd807497347052c51988a048a542a53af9ee5d207d100b4c71` |

The compatibility whole-file read still returned 4,110 characters with `response_truncated=true` and omitted both IDs. Independent ID-scoped reads returned the 401-character A body and the 608-character B body. Each contained only its own decision.

### Marketplace retest on the published dev23 initialization

The remote host verified the published init SHA-256 `2052dba7c2c5ded56cac4fd2bfc9394b73852525ba4ddbd49c6ac5fd5c8ee258`, deployed an independent UE project and received all nine readiness checks. The project used Memory `3ad75fc` and a weekly journal of about 30,000 characters with a real initialization record. WorkBuddy 5.12.3 used marketplace expert v1.0.6 and balanced mode in three separate conversations.

Both development conversations ran `task-begin` before editing. A produced `mem_20261209_075714_073e7b85a4a14ab7a09f288526c2dcc0` and B produced `mem_20261209_080510_933e92b3a34d4c9bb388bdfb7e1bba97`. Each first finish returned `verified=true`. Their independently read bodies contained 310 and 494 characters, respectively, with matching digests and no cross-record content. The default weekly read omitted both IDs. B's terminal rendered some Chinese characters incorrectly; the independent UTF-8 body check succeeded.

The fresh conversation proactively ran `task-resume`, recovered both values and reported that the records contained no specific design motivation. The two original requests had supplied distinct reasons. Inspection of each saved record showed that both reasons were already absent when written. The extra workspace log consulted by the expert contained neither set of scenario details. The parameter file, weekly journal and workspace log kept the same digests during recall. Transport integrity passed, while this run failed the acceptance criterion for recovering the creator's reasons.

### Marketplace rationale and fresh-session recovery on dev24

The remote Windows host reproduced both ZIP digests from the published dev24 commit. The initialization ZIP had SHA-256 `adf3998e464fb704082385a9f2b39ecb6e691b40d96c80b8523afee2595b3aa5`. The independent project and SDD space passed all nine deployment and verification checks. Its actual runtime and AGENTS.md matched dev24. Its Memory server used the public 0.5.14 commit `3ad75fc`. The weekly journal contained the real initialization check alongside approximately 30,000 characters of QA decisions.

WorkBuddy 5.12.3 ran the marketplace expert v1.0.6 in balanced mode in three fresh conversations. A and B independently read the project before editing. Each opening receipt echoed the creator's original reason. Each first finish returned `verified=true` and `creator_reason_verified=true`. B's first shell invocation failed to parse a path. The expert corrected the invocation before editing. Both writes succeeded without retry.

| Task | Parameter and original scenario | Record ID | Independently verified body SHA-256 |
| --- | --- | --- | --- |
| A | Interaction duration set to 8 seconds because map flashes in a blizzard caused short prompts to be missed | `mem_20261209_085241_1d41e12e65e745b3afc87adb115fa64f` | `b3134b948cdacbd1e095bd47f402ed467396a997780613e8047372b9cbb65cfe` |
| B | Beacon range set to 190 meters to show a distant beacon before a sharp canyon bend | `mem_20261209_090844_1b0afdebea24423a8f4d2c624c8603ea` | `0d3262225a70650c4d8ef7a2933caeeeb2f40dab2421f785e7947c824f6d1abd` |

The independent MCP reads returned 501 and 548 characters. Each contained its own verbatim Chinese reason and neither contained the other decision. The default whole-file read returned only 4,110 characters and omitted both target IDs. The test document contained only parameter values. A workspace log had captured both answers, so the operator moved that QA-generated log outside the project, verified its digest and confirmed its absence before opening C. Given a natural continuation request, C proactively used `task-resume`, recovered both target IDs and accurately explained both reasons. The initialization ID was absent from the recovered decisions. Both the market version and the model setting were inspected in WorkBuddy. [Runtime and project rules](https://github.com/yangskin/PlayableRelay/commit/2b23f674011e43da743acbb627bedfa1cdb2b76a)

The remote host did not expose clangd on PATH. A separate local Windows fixture installed the same published init ZIP and passed provision and independent verification. On that fixture `tests/ue59_project_capabilities.py` passed through its bound Memory and UEEditor servers. It verified the installed project rules and skills, returned a task ID and context token with LLM disabled, resolved project and engine C++ definitions, completed clangd diagnostics with zero errors and captured editor and gameplay evidence. It discovered 106 native toolsets and received descriptions for 32. A separate managed dev23 project upgrade also reproduced the dev24 rules and Memory skill byte for byte.

### Private WorkBuddy expert 1.0.9 on a fresh dev24 project

The remote operator identified four previous QA project and SDD pairs. After reviewing the worktrees, the operator moved all eight directories to recoverable storage on the same volume and verified the original paths were absent. The first staging attempt hit a PowerShell argument compatibility error before the move. The second attempt preserved the original QA Git state and Memory. The new test reused the host's shared UE, Visual Studio, Git, Python and Gitea.

WorkBuddy's native skill upload scanned the original client 1.0.17 ZIP with SHA-256 `8a49556872f5986b5dd84016dd7756b927118dee1fe9d0a8a366414961b16402`. The operator resumed at the installation button after the creator confirmed, and the skill appeared enabled in the installed list. The private expert package had SHA-256 `b5dc1122aea4355855c0f25062c7d525ef1713c1d0541db1c4bf21f49c22ff56`. Its creation conversation used the built-in expert manager. It retried a path-format check and reported local registration of version 1.0.9.

The installed skill planned, provisioned and independently verified an empty project and separate SDD. System `tar.exe` lacked XZ support. The skill used the pinned initialization ZIP after verifying its digest. Provision and verify both returned `ready` with nine checks passed, and verify reported a null next action.

The operator summoned the locally registered 1.0.9 role from My Experts and verified the balanced model setting. Both development sessions ran `task-begin` before editing and returned `verified=true` and `creator_reason_verified=true` after the change. The first attempt at the second session selected a stale WorkBuddy workspace entry with the same display name. WorkBuddy reported an empty project. The operator stopped that attempt, selected the new project's absolute path and completed the second task.

| Task | Parameter and reason | Record ID | SHA-256 from an independent Memory MCP read |
| --- | --- | --- | --- |
| A | Set `QA_Param_A` to 175 so an interaction hint appears earlier in a dim exhibition hall | `mem_20261209_112208_7641f7ccd8c843a6b34abc6b62db1b7a` | `24e381d82e95d1578f5617d9e81368cb802596ffea8422f6f7d817f734622502` |
| B | Set `QA_Param_B` to 42 so the hint remains visible while visitors pause to read a sign | `mem_20261209_113635_ab9ab34412ec40dc88b6120bfc47a693` | `bbfda8381b4d2f4afabafdf6b9fe8e7bfcd83356f95d6ac1f33b54292ab3c7af` |

The independent process queried the full project-relative journal path with each record ID. Each complete body fit in one page and contained its own verbatim reason. Neither body contained the other reason or the setup record. Full-text search by ID returned an empty list, and a direct read with the `memory-bank/` prefix omitted returned `path_not_allowed`. The full project-relative path and ID succeeded.

The first new recall conversation called `task-resume` before it inspected the parameter file and answered both values and reasons. Five generated context files still contained the answers. The operator moved those files outside the project, verified their digests and confirmed their prior locations were absent before the repeat. A fresh 1.0.9 balanced conversation received a natural continuation question without either answer or any tool names. Its activity showed `task-resume` before the parameter file inspection, and its answer recovered both values and reasons. The project recreated its context views after the call. The parameter file and authoritative journal kept the same digests during the repeat. A UI refresh queued a duplicate question, which the operator removed before it was sent. WorkBuddy's saved activity is a redacted excerpt of its tool output, with parts omitted.

The independent whole-file comparison found `response_truncated=true` for the long padded journal that contained initialization evidence. The two development records were in a separate short journal that returned in full. This placement exercised ID-scoped reads and fresh recall for both tasks. The earlier dev24 marketplace test above exercised recall for two records in the truncated journal.

## WorkBuddy 5.12.3 import conflict and marketplace retest, December 10, 2026

WorkBuddy rejected the local import of Skill 1.0.18 because `playablerelay-start` 1.0.17 was already installed. The operator verified that all 12 files of the older QA copy matched its archive, moved the copy to recoverable storage and verified the hashes again. The repeated import showed 1.0.18 installed and enabled. A separate local registration for the 1.0.10 expert candidate preserved the existing 1.0.9 expert.

In an empty project with a separate SDD, Windows tar could not decompress XZ. WorkBuddy verified the embedded dev25 ZIP against its published digest and used the managed cache. Independent verification passed all nine checks on UE 5.9.0 CL 60738873. The WorkBuddy verification run `4950e2cea1bb49a5bac0f63ac3b5bd73` and the operator's separate project-bound run `a405abe48b9d4763af8e2e6688d79509` each recorded one successful PIE test and zero failures.

A fresh workspace tested the public marketplace expert 1.0.10 with its bundled Skill 1.0.18. Independent verification returned `ready`, `nextAction=null` and nine passed checks. Run `a32abeae1f50413dbfe80e91382b73a1` recorded one successful `PlayableRelay.Seed.Play` with no failures or warnings. After removing the local test imports and refreshing WorkBuddy, the marketplace expert and its bundled skill remained available.

Moving the newest QA directory initially returned `Access denied`. After the session ended, the operator moved the worktree and SDD separately on the same volume. Only reports remained in the original directory. The operator checked Git HEAD, uncommitted changes and LFS after relocation and retained projects with uncertain ownership.

## dev39 candidate checks

The first Windows candidate digest job serialized release.json with different line endings. Cold installation rejected the catalog with HASH_MISMATCH and the release test rejected the standalone Skill pin. Preserve the checked-in bytes when replacing a digest. The repeat cold install on 5a69ae5 passed. Derive each subsequent pin from the exact newly built package.

The same initial build guard fired again on ed80d66. A new 24b798e project passed all eight acceptance stages, including restored LFS bodies, new compilation and PIE. The subsequent offscreen rebuild changed PID with non-force shutdown and reported current modules. Media capture returned twelve frames. The first intentional negative gameplay scenario instead failed its precondition with a missing Path import. Count that run as inconclusive. Revision 8930643 restores the import and exercises both preflight and postflight, including a modified scenario, in Windows CI. Require separate live gameplay evidence.

On UE 5.9 the first project build on 29fef3f stopped with changed_during_build. UBT created an empty project BuildConfiguration.xml during compilation. The original receipt did not identify the differing path. Revision 24b798e treats only the empty UE configuration as equivalent to absence, reports differing paths, and tests populated and malformed configurations separately. Keep the first-run log and check a new project before crediting recovery.

The managed update to 8930643 changed the play checker and release manifest. An unreachable assertion failed with unmet_step despite successful capture. An actual R input yielded two state samples and passed in run 26937b80e799421c99ac85f7e69626f9. Independent neutral verification returned ready. The capability runner initially used Python 3.15 with an incompatible binary dependency. Repeating with the project-managed 3.11 succeeded.

After publication both tag jobs rejected the old installer URL. The corrected pin exposed a missing exact inventory for client 1.0.30. Keep the original failures. Check the pinned installer and prior release upgrade along with edited file preservation.

WorkBuddy 5.13.2 showed zero experts after removal. Its expert-manager conversation hit the free Hy4 flash frequency limit before import and left no registration. The bundled local validator and registration script accepted the private expert with a short-description advisory and a missing session ID warning. Reopening My Experts showed 1.0.23. All 17 files matched the public archive. Credit the local import alone. Check a fresh task once the free model is available.

The [public installation retest](https://github.com/yangskin/PlayableRelay/actions/runs/50611314257) passed on c667380. Both original tag jobs remain separate failures.

The creator selected DeepSeek-V4.1-Flash for a separate WorkBuddy test. The first draft left Send disabled. After checking that nothing had been sent, the operator entered the request again and submitted it once. The imported expert loaded its bundled skill in an empty workspace. NightGarden provision and independent verification both passed on dev39. The second PIE report, 915a23c6c0f74470ae0468e752172a67, recorded one success and zero failures. Keep the untracked Config/DefaultInput.ini in the baseline. Opening the project folder raised a workspace trust prompt. Leave that decision to the creator.

## UE 5.9 editor recovery on December 20, 2026

The first dev40 candidate sent an editor shutdown request and entered Automation before exit was confirmed. The installer and a separate verification both reported project_busy. The next revision sent one guarded close but reported session_changed during teardown. The editor did exit. The transient process fields were not captured, so the exact identity field responsible is unknown.

The corrected runtime waits on a synchronization-only handle to the original process. It checks for new work separately. NeutralB provision and independent verification passed with seed PIE runs 038f62b120ef441f90fd8b2f3e29468f and f85a207dd8c64c08898908dec5997c67. The independent receipt returned ready and null nextAction. The capability suite observed the engine default mode in run 1a92c716124945f0948bd5c27dd0afc3. A second check explicitly expecting that mode passed in cf588bd94c0348d88d8885cb728cb4fa. Neither result proves gameplay in a developer project.

The WorkBuddy local expert validator required the installed directory. After preserving the unmodified previous expert, the local manager validated and registered the standard 1.0.24 candidate. All 17 files matched the Windows artifact. The registrar warned about the short description and absence of a session ID. Check the actual expert and model before starting a new task.

The first recovery fixture deliberately removed the editor ownership receipt, dirtied the map with a test light and started PIE. Build stopped PIE, backed up and saved the map, closed PID 19452 and rebuilt successfully. The new PID 27084 initially exposed /Temp/Untitled_0. The build reported editor_map_mismatch. Later observation of that same PID found the expected level, a clean map and the light. The backup digest matched the original map.

After adding a bounded same-PID map wait, build 53e572457a8c469285848e255f0045eb adopted PID 2028 during active PIE with a second unsaved light. It stopped play, checkpointed one package, closed the editor, rebuilt and reopened the level on PID 21544 with current modules. Both lights survived. Fresh PIE f4e891959889493e85759afbda1f380b passed on the new PID and the editor closed normally. No extra map poll was recorded on that run. Windows tests separately exercise an initial temporary world, a changed PID and a persistent mismatch.

## dev41 shared PCH memory pressure

On the first isolated UE 5.9 NeutralQA build, UBA reported 39.5 GB committed out of 41.0 GB and killed one shared PCH action. The prior test editor was still open. Its own project binding verified the idle PID, checkpoint found no pending saves and a normal close released the process. The original UBT run continued through all modules and returned Succeeded. No second build request or forced termination was needed. Inspect the active build log and progress before attributing a long compile to the model.

## dev41 neutral capture and local expert

The published initialization archive matched the independently built NeutralFinal archive. Provision and independent verify both passed Seed.Play. The capability run observed build reuse on PID 19600 with the same receipt and build log set. A heartbeat logged WinError 10053 during normal editor exit. Confirm the original PID and terminal receipt before treating a disconnected listener as a failed launch.

The empty template reported an unconfirmed default mode. A diagnostic explicitly expecting the observed GameModeBase obtained ten stationary samples. A separate normal W input run obtained nine samples and measured about 3271 cm of motion for both pawn and camera. Both media checks returned scene_blank on the empty level. Keep the pose results separate from visual and gameplay acceptance.

The WorkBuddy expert list did not expose a separate ZIP update action. After verifying and backing up the previous unmodified local expert and registration, the built-in local validator and registrar accepted 1.0.25. The description length and absent session identifier produced warnings. All 17 files matched the published ZIP and the refreshed UI showed 1.0.25. An independent clean project passed both Seed.Play runs. WorkBuddy presented a per-workspace open-mode warning before the first prompt. Record the wait separately from model latency and do not change workspace trust automatically.

## dev42 build diagnosis and editor recovery

An agent used direct UBT with acceleration disabled and one parallel action following a managed failure. An ordinary Visual Studio discovery line contained Error=False and was presented as a toolchain fault. The last compiler attempt actually exited with 5 after a 9666 retry notice. Other attempts included concrete C++ errors, resource diagnostics and C1083 access denial on an object file. A direct compile overlapped the editor. The exit code alone cannot identify a lock or a permissions failure.

On the remote host, re-reading the saved logs with dev42 excluded the normal discovery line and separated access denial from a missing header. A prepare-only seed initially reported editor_mcp_unavailable. Configure its own project binding first and use VerifyMemory for the independent readback. A subsequent managed serial build succeeded and recorded all three module hashes. A second project began a build during this test. Keep this overlap out of single-project timing comparisons.

The neutral project passed the UE 5.9 capability suite. With a live PIE, build 817c1732 stopped play, checkpointed zero dirty packages and replaced PID 22804 with PID 3232 on the same map. Operation c4fd37ae confirmed reuse without UBT. A separate close request missing the exact PID failed argument validation before any shutdown. Check the current project, PID and schema before correcting arguments.

The same close action with the verified PID succeeded. A separate published installation used a project-only UBT parallel limit while another editor was active. The initial build and Seed.Play passed. The older game session reached MAX_TURN_REQUESTS before delivery. Preserve its checkpoint and evidence, including unfinished builds, before resuming.

The dev42 upgrade plan missed an untouched root guide shared by dev38 through dev41. Separately, the older game workspace had 30 additional lines in a managed MCP workflow module. Its runtime source and the neutral installation matched the released archive. Protect that local difference. Compare the working copy with its own previous release before considering an upgrade.

## dev43 project upgrade and low-memory setup

Both published dev41 and dev42 stock fixtures passed the guide upgrade test. On the isolated dev41 game copy, the dev43 plan included AGENTS.md, the update applied, the runtime migration changed 14 files and the new stdio server advertised serial builds. In the original workspace even a plan could leave a local mcp-runtime.lock file in the working tree. Keep the lock out of game saves. A refused customization check is separate from the missing guide migration.

The first dev43 candidate's initialization wrapper rejected BuildMode before creating a project. The corrected release forwarded the option. The published init archive completed provision and independent verification through initialize.ps1 with serial selected for each call, including Seed.Play runs 7efa2e40 and c44957c8. The standard WorkBuddy expert replaced an unchanged, backed-up 1.0.25 through the local manager. A missing session identifier warning required a separate UI check. All 17 files matched the ZIP and the UI displayed 1.0.27.

MAX_TURN_REQUESTS appeared in the earlier work session while background commands still created new files and launched editor processes. Check actual activity before changing the installation or capturing a stable comparison. One copy changed during collection and was excluded. A later 264-file copy matched before and after collection. Do not use a capture filename as proof of a successful input or collection.

In the earlier comparison the upgraded editor reopened on the neutral map. The capture request returned map_mismatch before input. Check the actual current map before comparing play across builds. In the later independent copy, serial build 6a1dc90d and actual PIE confirmed the game map, possession, directional pickups, collision and loss recovery. The spawn location triggered one pickup before any movement. Frame alignment was inconclusive for distance in run ef877173. Retain same-run frames and input receipts separately from pose metrics.

The agent later recorded victory, then continued editing after a failed managed build. A clean serial build of its later snapshot passed, but run ef54f73a showed the second pickup and a collision in the same frame twice, including after reset. On a separate repaired build, run 662ec436 confirmed collision and recovery. Two turns missed the last pickup. Run 8deb93f9 reached it from the side, won and restarted. [Compare the frozen runs](https://github.com/yangskin/PlayableRelay/blob/main/docs/validation/dev43-project-upgrade.md) before crediting an earlier success to later source.

## dev47 cold clangd preamble

The first candidate generated 24 compile commands. Both incremental checks expired in the 20-second preamble window. A separate read-only check on the same error took 37.20 seconds for the preamble alone and reported expected_expression at line 5 after 43 seconds. The revised preflight checks one changed unit before a managed shutdown and skips per-location IDE exercises. Verify an actual diagnostic, unchanged PID and zero UBT launches separately from database generation, successful builds and PIE.

The revised preflight stopped that error in 44.25 seconds without closing the editor or invoking UBT. A later IDE check on RelayChecks exposed a second cache dependency. Normal MSVC builds rewrote Shared.rsp while compile_commands.json stayed identical. Preserve the Clang response data with the database and verify both after another MSVC build. Never suppress an include diagnostic to certify a cache hit.
