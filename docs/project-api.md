# 工程部署 API

## 进入已验证的工程

开发用 `task-begin` 和 `task-resume` 返回 `workspace` 导航。只有本机、工程、描述文件、独立验收回执及已记录的安装绑定匹配时，`setup` 才为 `verified`。编辑器状态 `unchecked` 表示尚未探测实时连接，不影响首装状态。首次开发仍需按简报原文和版本确认授权。只读历史查询保留原格式。

已登记工程的计划、续装和复验可省略 `-SddSpace`。显式参数指向 SDD 根目录，子目录 `game-…` 用于本工程规格。绑定冲突时不会改写原绑定。独立验证的 `setupTasks` 记录中性工程的初装完成情况，开发计划中无需重复勾选空地图检查。

原生输入期间旧世界被销毁时，`input_interrupted` 保留原始错误和不确定的输入结果。`transition=world_changed_player_ready` 仅表示同一工程和编辑器上的新世界已有本地玩家控制角色。核对重置和后续交互，禁止重发不确定的输入。

## 建模与 AssetCustoms（dev18）

[英文建模技能](../skills/unreal-model-generation/SKILL.md) 包含可选的 Blender Lab MCP 安装、WorkBuddy 配置、腾讯云生成、Web GLB 转换和整套导入命令。本地转换只需要 Blender。云端调用通过本机 TokenHub Key 授权，默认预演。真实提交需要显式的 `--submit`，UE 写入另用 `--apply`。

在工程绑定的 UEEditor MCP 上先查询 schema。关闭目标工程编辑器后，用 `project.assetcustoms_import` 传入 `manifest` 绝对路径、`manifest_sha256` 与 `destination`，默认返回 `planned`。确认范围后以相同参数和 `apply=true` 创建静态网格、材质、BaseColor、DirectX 法线与 ORM。只支持单材质、不透明的静态资产和空目标目录。已有物体继续使用原重导流程。用 `project.assetcustoms_export` 指定 `asset`，返回新的 FBX、材质槽、直接材质所用的二维贴图 TGA 和文件摘要。材质实例只记录引用。编译和预览需要可用的渲染环境。

用户在对话中确认工程目录和 SDD 空间。Agent 从已激活 Skill 的 `scripts/initialize.ps1` 调用 API。独立包的 `relay.cmd` 使用相同动作名与参数。建好工程后，可使用工程内的 `.playablerelay/runtime/relay.cmd`。

| 动作 | 行为 | 成功状态 |
| --- | --- | --- |
| `plan-project` | 检查目录及已有工程的归属，列出拟执行步骤。可在只有 Windows PowerShell 的机器运行。 | `planned` |
| `provision-project` | 准备开发工具、中性的验证工程、Skills、MCP 和私有仓库，推送工程，构建并运行环境探针。中断后先核实进程与回执，再从同一工程及 SDD 空间恢复。 | `ready` |
| `verify-project` | 在已登记的工程上复查规格、Skills、Git 和两项 MCP，重新构建并运行工程 PIE 检查。 | `ready` |

内存紧张时，首装和独立验证都可传 `-BuildMode serial`，按顺序在本机执行构建动作并关闭 UBA，仅影响本次调用。默认仍强制构建并使用引擎的并行策略。已失败的工程须先读 `project.development_status`。只有回执建议 `nextBuildMode=serial` 时才以此切换模式复测一次。

部署报告中的 `playtest` 字段记录引擎自动化检查。日常验证按改动选择编译、自动化测试或编辑器试玩（PIE）。保存、同步和普通试玩默认不打包。只有明确要求打包、发布游戏或交付独立试玩版时，才使用 `package-playtest` 并提供版本、启动入口和按键。玩家自己操作后提供的反馈才记入玩家试玩记录。

### Setup completion

A successful provision returns `ready` and `nextAction: verify-project`. Independent verification returns `ready` and `nextAction: null`. Use `projectDirectory`, `projectFile` and the successful checks to hand the workspace to the creator. The receipt includes `release` and `runtimeManifestSha256` for comparison with the installed client package. A setup-only request ends here; the following actions are available for a later development request.

### Creator decisions after environment readiness

Use `-ProjectDirectory DIR` with each action and optionally `-ReportPath FILE`. The checks in the local readiness receipt must match this checkout and machine. Confirm and start use the shared project Memory MCP with LLM disabled by default. Each decision refers to the SHA-256 of the exact UTF-8 file bytes in `Design/GameBrief.md`. Changing the file requires review and confirmation of its new digest.

| Action | Input | Result |
| --- | --- | --- |
| `review-brief` | The creator's one-page design with player goal, actions and feedback, first iteration scope and observable acceptance. Preserve the four HTML section markers when localizing headings. | Returns the text, digest and missing sections. A complete design is `awaiting-confirmation` until the creator approves it. |
| `confirm-brief` | `-BriefSha256 SHA -CreatorStatement TEXT` quoting the creator's approval of the reviewed revision. | Returns `confirmed`, or the already-started status on replay. |
| `start-implementation` | The confirmed digest and a separate explicit instruction from the creator to begin. | Returns `implementation-started` and the project Memory task. The agent may now implement the approved scope. |

A conversation-only agent can prepare a scoped UTF-8 JSON request and give it to a Windows executor authorized by the creator. The executor chooses the local workspace and invokes the matching named action with `-ArgsFile FILE`. The action, schema and fields must match. The executor returns the resulting JSON to the conversation. Obtain each human decision in the creator's own language. The digest comes from review and the statement comes from the creator.

```json
{"schema":1,"action":"review-brief"}
```

Confirmation and start requests additionally include `briefSha256` and `creatorStatement`. A mismatch returns `brief_revision_changed`. Missing local readiness returns `environment_required`. Repeating a decision on the same revision reuses its Memory record. Native MCP clients use the project-bound server for subsequent editor operations. Routine environment, review and removal commands need no model API key.

已初始化工程的 `sop-validate`、`sop-run` 和 `sop-status` 让客户端按定义运行同一组脚本并从 Memory MCP 续接。原生调用入口为 `task-memory -Project "<描述文件>" -MemoryTool memory_read -ArgsFile "<请求.json>"`。后端返回的错误码和任务权威状态保留给调用方。[Lisp SOP](lisp-sop.md)

工程 UEEditorMCP 提供 `project.record_actor_properties` 和 `project.compare_actor_properties`。记录动作接收 `task`、`map`、`actor` 和 `properties`，将已打开关卡里的实例值存入工程 Memory，返回 `recorded`。比较动作只接收同一个 `task`，所有选中值及类型一致时返回 `matched`，有变化时返回 `changed`、原值和现值。CLI 可用 `record-actor-properties -Project "<描述文件>" -Name "<任务>" -ArgsFile "<请求.json>"` 和 `compare-actor-properties -Project "<描述文件>" -Name "<任务>"`。CLI 的请求文件含地图、实例和属性三个字段，变化会产生非零退出码。[MCP 请求示例](../skills/unreal-editor/SKILL.md)

部署报告中，`taskMemory.recordId` 是由另一个本地 Memory 进程读回的记录。默认部署将 `taskMemory.remoteTaskSync` 标为 `not-tested`。团队已绑定 Hub 时，可以单独发起远端验收，按上游的 `status`、`authoritative` 和远端读回结果报告。

在候选包运行 `plan-mcp-runtime -Project <描述文件> -InstallerDirectory <已校验的源码 ZIP 目录>`。跨锁迁移需要两个版本的编辑器源码 ZIP、目标 Memory 源码 ZIP 与其中固定的 SDK wheels。用相同参数执行 `update-mcp-runtime`，通过 `rollback-mcp-runtime` 撤销。升级会比对旧插件源码，并保留原依赖目录供回滚。变更插件后通过项目 MCP 的 `project.build` 重新编译，再重新连接并检查动作 schema。未完成的事务使用原动作续跑。


UE 工程操作通过工程绑定的 UEEditor MCP stdio 通道执行。提供原生 MCP 的 Agent 读取工程内的 `.playablerelay/mcp/stdio.json`，仅有命令行的 Agent 可用 `relay.cmd editor-mcp` 调用同一服务。用 `ue_actions_search`、`ue_actions_schema` 发现安装版本的动作，随后用 `ue_actions_run` 执行。视觉任务保留引擎视口图像和同一次运行的日志。[视觉证据](visual-evidence.md)

### 检查原生 Unreal MCP 和 Fab

先读取 `project.discover_editor_tools` 的 schema。dev26 的默认调用列出该工程可发现的工具集和详细参数，报告写到 `Saved/PlayableRelay/native-editor-tools.json` 或指定的 `ReportPath`。顶层工具数、工具集数和子工具数分别记作 `toolCount`、`toolsetCount` 和 `nativeToolCount`。目录只证明可发现性，`probes` 才记录实际调用。

可选参数 `Probe` 为 `local` 时，运行固定的本地只读检查。指定 `fab-public` 时还会联网查询 Fab 公开商品和卖家。未指定时不会调用这些检查。示例为 `relay.cmd discover-editor-tools -Project "<工程.uproject>" -Probe fab-public -ReportPath "<报告.json>"`。缺少工具、参数不匹配或结果校验失败时保留逐项记录并返回失败。该入口不会登录、读取私人库、接受许可、购买或安装资产。

需要虚幻自带第三人称跑酷地图时，先查询 `project.install_platforming_template_assets` 的 schema。该动作首次加入开发候选，已发布的 dev13 尚未提供。它接受可选的 `EngineRoot`，从目标机的 UE 5.9 安装取得蓝图版跑酷地图、角色、输入和共享资产。首次成功返回 `installed`，内容相同返回 `reused`，遇到同名但内容不同的资产返回 `template_asset_conflict` 和相对路径。用回执中的 `map` 在工程 MCP 打开地图或指定地图试玩，再核对实际控制的 Pawn。工程的默认地图、输入配置和玩法绑定由工程作者维护。

开发候选的 `project.test` 接受可选的 `TestName`，如 `PlayableRelay.Seed.Win`。省略时运行原有预设试玩。指定时精确运行一个已编译的测试；其名称由点分隔的 ASCII 字母、数字和下划线组成，最长 200 字符。工程 CLI 对应 `relay.cmd test -Project "<工程.uproject>" -TestName "<名称>"`。通过回执含 `test`、`durationSeconds` 和原始 `report` 路径；该用例自行产出截图时提供 `screenshot`，否则该字段为空。测试名和截图分别证明各自覆盖的内容。

`ue_actions_search` 和 `ue_actions_schema` 可发现 `project.capture_gameplay` 与 `project.capture_editor_viewport`。两者接受可选 `map` 和 `reportDir`；前者还接受整数 `duration`（2–90 秒）、`frameRate`（1–30）及内联 `inputs`、`logCategories`、`expectedLogEvents`。输入按时间排序，例如 `{"at":1.0,"key":"E","event":"press"}`；预期日志项为 `{"category":"LogExample","contains":"started"}`，类别须列入 `logCategories`。调用返回执行结果和包含收据路径的输出；失败时保留诊断。采集会使用工程绑定的同一个 UEEditorMCP 会话和已校验运行时，不接受任意命令。

本机原生 MP4 编码曾出现彩块；供审阅的视频采用引擎实采 PNG 序列及其请求时间编码，收据记录帧和时间，不能将请求频率当作实际采样率。底层 `capture.*` 动作仍可单独发现和使用。

每个动作接收 `-ProjectDirectory` 和 `-SddSpace`。新工程使用独立空目录。相对 SDD 目录以工程根为起点；规格及验收清单写入 SDD 空间中本工程专属的子目录，绝对路径分别由 `specification` 和 `acceptanceTasks` 返回。使用线上空间时传 `https://…` 或 `page://…`，工作副本位于 `Design/SDD`。

`-EngineRoot` 指向包含 `Engine/Build/Build.version` 的 UE 5.9 安装。用 `-Offline -InstallerDirectory <目录>` 可复用离线材料。stdout 返回 UTF-8 JSON，版本为 `schema=1`。可用 `-ReportPath <文件>` 保存结果，在 `log` 指向的文件中查看详细日志。

两个 UE 安装即使均为 5.9，也可能使用不同 BuildId。编辑器模块加载失败时，对照所选引擎的 `Engine/Build/Build.version` 和 `Engine/Binaries/Win64/UnrealEditor.modules`，再检查工程 `Binaries/Win64/UnrealEditor.modules` 与 UEEditorMCP 插件的对应文件。BuildId 不一致时选择原来构建这些模块的引擎，或用目标引擎重新构建工程及插件；保留工程 `Saved/Logs` 供诊断，不要仅按版本号认定二者兼容。

维护者在独立测试工程显式传入 `-ValidationFixture -Example <name>` 可使用下列验收案例。创作者引导默认使用环境探针。已有案例工程沿用登记的类型。

| `-Example` | 工程玩法 | `relay.cmd test` 的验收名称 |
| --- | --- | --- |
| `none`（默认） | 空关卡，仅检查 PIE 启动与截图 | `PlayableRelay.Seed.Play` |
| `snake-3d` | 三轴贪吃蛇 | `PlayableRelay.Snake3D.Play` |
| `drawbridge` | 先试玩浏览器里的两种吊桥时机，再进入 UE 关卡操作同一机关 | `PlayableRelay.Drawbridge.Play` |

| 退出码 | `status` | Agent 如何继续 |
| --- | --- | --- |
| 0 | `planned`、`ready` | 执行已确认的部署，或根据 `checks` 和 `playtest` 交付。 |
| 2 | `restart-required` | 告知用户 Windows 请求重启，重启后续跑。 |
| 2 | `engine-required` | 读取 `detail`，定位正确的 5.9 安装，加 `-EngineRoot` 续跑。 |
| 2 | `prerequisites-required` | `verify-project` 检测到 VC++ x64 运行库版本低于引擎自带安装包。执行同一工程的 `provision-project`，它会验证微软签名、静默安装并复查。 |
| 2 | `sdd-sync-required` | 通过用户所选空间的连接器写入并读回两份文档，传回执复验。 |
| 1 | `failed` | 根据 `stage`、`error`、`log` 处理具体缺项，再调用报告的 `nextAction`。 |

失败结果另带 `problem.code`、`stage`、`action`、`retryable`、`recovery` 和本次 `log`。例如 `project_busy` 可在同一工程锁释放后重试，`project_directory_in_use` 需要改用接入已有工程的流程。Agent 先按错误码选择动作，需进一步诊断时再读取日志。

线上 SDD 使用当前 Agent 的空间连接器。先读已有内容，在用户指定的空间创建或更新本工程的规格与验收清单。再次读取并核对各自与本地 Markdown 一致后，生成 UTF-8 JSON 回执，传给 `verify-project -SddReceipt <文件>`。回执包含用户确认的 `space`、可打开的 `specUrl` 和 `tasksUrl`，以及两个已核对文件的 `specSha256` 和 `tasksSha256`。工具将这项结果标记为 `client-readback`。

3D 贪吃蛇用 W/S、A/D、Q/E 分别控制 X、Y、Z 方向，R 重开。各工程的操作说明保存在 `Design/Gameplay.md`。MCP 客户端路径和缓存保存在当前设备。协作规则、插件源码和团队共享的项目记忆随工程提交到本地私有 Gitea。

## 交付独立 Windows 试玩版

调用 `relay.cmd package-playtest -Project "<描述文件>" -Revision "<Git 提交或标签>" -Destination "<新的 ZIP>"`。工具在独立临时克隆检出该提交，取回 LFS 本体，构建编辑器目标并用 UE 5.9 的 AutomationTool 构建、烘焙及打包 Win64 游戏。当前工作区可保留未提交改动。

多个 Agent 同时打包时，由引擎的 UBT 和 AutomationTool 互斥量排列构建顺序。发布工具让 MSVC 在游戏日志宏中嵌入相对源文件名，调试记录中只保留 PDB 文件名。生成 ZIP 前会检查游戏 EXE 是否含当前用户、工程或临时构建目录。失败时保留 `PLAYTEST_BUILD_LOG` 给出的日志，目标 ZIP 只在检查通过后写入。

每次选一个新的 ZIP 文件名。可选 `-ControlsFile "Design/Playtest.md"` 指定该提交内相对工程根的玩家说明，默认使用 `Design/Gameplay.md`。`-Map /Game/Maps/L_Empty` 指定需要烘焙的地图，默认采用工程配置。控制台先给出本次构建日志，成功后返回 ZIP 路径、SHA-256、完整提交和启动文件。接收者解压整个 ZIP 后阅读 `PLAYTEST.md` 并启动游戏。`playtest-manifest.json` 可用于核对每个运行文件。收到试玩反馈后记录对应提交、实际操作、观察与期望，再生成下一版。
### 接续正在启动的编辑器

`project.open_editor` 默认 Mode=auto，复用当前会话，冷启动采用离屏模式。请求 Mode=window 或 project.play 时，受管离屏会话会先保存再以窗口模式打开。可见窗口不会因自动化请求降级。成功时返回编辑器 PID、模式和工程。多个客户端同时打开时，`editor_open_in_progress` 表示另一客户端正在启动。若 UE 进程已存在而监听尚未就绪，`editor_start_pending` 会在能唯一识别进程时返回 PID。稍后对同一工程重试该动作，并用 `editor.get_project_identity` 核对身份。`editor_port_in_use` 表示端口上已有别的工程或进程，`editor_build_id_mismatch` 提示按选定引擎重新编译对应模块。

### C++ navigation on UE 5.9

### Project builds and recovery

On an interactive Windows desktop, submit `project.build` with `Execution=background` or `relay.cmd build -Project <file> -Async`. A project-bound worker owns checkpoint, editor exit, UBT, restore and load verification. Synchronous callers keep the original default. A matching pending request joins its ID. A conflicting one reports busy.

Read `project.development_status` with `operationId` and `waitSeconds` (0–55), or `relay.cmd build-status -Project <file> -OperationId <id> -WaitSeconds 45`. With a wait and no ID this finds the latest build. Query success means the receipt exists. Wait through queued/running and inspect succeeded/failed/unknown. The detailed local record in `Saved/PlayableRelay/Development/builds/<id>.json` retains input digest, parameters, phases, logs and module evidence beyond recent history. Unknown outcomes require inspection. A terminal process exit 5 or 9666 without source diagnostics permits one background serial recovery. Unrelated source edits cannot reset a repeated failure.

Use `details=true` or `build-status -Details` to inspect phase durations. Editor milestones are cumulative offsets from restore start. Listener availability, map load and verified map are distinct. The driver dialog estimate requires matching log markers and is included in wall time. Missing fields mean no observation.

Ordinary builds skip clangd checks and database generation. For diagnostics with an active editor, request `CppPreflight=clangd` or `build -Async -CppPreflight clangd` in auto mode. A private MSVC snapshot is advisory. Only a verified database can gate a .cpp-only syntax error. Explicit `project.prepare_cpp_index` can change shared UBT responses on UE 5.9. With that index, definition lookups on one file reuse clangd within one stdio host for up to 90 idle seconds. Changes to other source inputs, build ID or index invalidate the session.

A stale build may report changedInputs. Recognized map choices invalidate play evidence independently of code. Recognized Recast runtime settings can request a reload without UBT. Unknown configuration changes stay conservative. Use the same bound build entry and inspect the result.

For a single definition use `project.locate_cpp_definition` with a project-relative `SourceFile`, one-based integer `Line` and identifier `Symbol`. It reuses a matching database or generates one for that source and returns the clangd executable and version, resolved declaration paths and lines. Existing clients can still call `project.generate_cpp_database` for a single translation unit.

## 多工程和既有工程

新建中性工程从游戏目录名生成描述文件、模块和目标，实际路径见回执的 `projectFile`。旧的 `create -PrepareOnly` 入口可用 `-Name HarborGame` 指定 C++ 模块名。既有工程先 `inspect`，再 `attach -Project <文件> -TestName Game.Acceptance.Play`。随后用独立的 SDD 目录运行 `provision-project` 和 `verify-project`。在版本库内的 `.playablerelay/project.json` 维护相对的 `projectFile` 和完整的 `TestName`。改名后应更新登记并重新 Configure。指定测试的截图由测试本身生成，验收回执记录实际报告和可用截图。

编辑器启动时由 Windows 分配环回端口。插件把端口和 PID 写入当前检出目录的 `.playablerelay/mcp/editor-endpoint.json`。使用 `project.open_editor` 并核对 `editor.get_project_identity`。工程内 `.playablerelay/mcp/stdio.json` 是通用客户端绑定。Configure 同时导出 Claude、Cursor 和 CodeBuddy 格式，保留已有定制配置。WorkBuddy 可在连接器中导入通用绑定，并通过原生技能上传入口安装候选包的 `clients/playablerelay-workbuddy-<version>.zip`。

`project.install_template_assets` 接受 `Template`，例如 `TP_FirstPersonBP`、`TP_TopDownBP` 或 `TP_VehicleAdvBP`。它读取本机 UE 5.9 模板及其基础共享包，返回实际复制、复用的数量和地图列表。仍可调用 `project.install_platforming_template_assets` 获取跑酷变体。

## Gameplay continuation

Resume a verified project from its task and readiness receipts. Track the original operation until it finishes or needs intervention. A missing observation limits the corresponding claim. Continue authorized work that is independent of it. For gameplay captures, `requestedInputs` records the requested sequence and `inputs` records returned events. Check handling, actual state change and visible feedback separately. A failed capture does not establish a gameplay failure. A successful recording alone does not establish playability.

## Focused receipts

Use the project relay with `-Project` and `-ArgsFile`. These options are additive. Existing clients retain full task results.

- Use `mode: develop` for task-begin or task-resume. Quote the creator's project-safe reason in user_goal and creator_reason when supplied. Use `mode: recall` for read-only task-resume. Omitting mode preserves legacy semantics. Long decision previews surface remaining work and verified evidence first.
- For an approved first game, workspace.plan links handles by project and brief revision. The [SDD format](../skills/unreal-sdd/SKILL.md) exposes the first open item, count and optional blocker. An unmatched or external online board needs direct review. A compact checkpoint omits internal context. Checkpoint and finish receipts refresh a bound plan. recorded describes the write. verified on a finish means decision readback only. Review the user's outcome independently.
- Input captures include inputSummary and worldTransition. Controller handling can differ from later game logic. Use reloadKey only for an expected replacement world. A sampled world_changed alone has no causal attribution. reload_not_tracked and reload_unconfirmed do not establish failure. Verify state and the next interaction, including in-place resets. Aligned motion.lastSample reports xyz in cm, target and camera yaw in degrees, and world seconds.

- Add `"view":"compact"` to task-begin or task-resume to receive up to five history previews of at most 240 characters each, with truncation flags and no brief. Only the local handle stores the allowed record locations and hashes. Use task-read with handle and id to retrieve one complete unchanged record through project Memory. Refresh a changed record with task-resume. A preview does not establish the original reason.
- For live mcp-status set check_editor to true and pass inspect with kind level, blueprint, material or bindings. Use a full asset object path except for level. For blueprint and material include 1–12 reflected properties. Every native read checks the live PID, provider and schema. A truncated view needs full native inspection before editing. Readback cannot prove the visible or runtime effect.
- compare-evidence takes before and after project-relative JSON reports up to 16 MiB and checks, a list of 1–32 path arrays wrapped as objects with optional expected values. A path contains literal keys or nonnegative indices. Missing paths fail. With no expected value, compare for equality including JSON types. The receipt lists up to four mismatches and both report hashes. This only checks selected fields.

For a clean committed revision the bundled `workflows/editor-regression.lisp` runs build and test without producing a game package.
