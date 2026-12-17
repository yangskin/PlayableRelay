# UE 5.9 工程内的 Epic Unreal MCP 与 Fab

## 接入方式

在 UE 5.9 工程内，客户端沿用两个授权项。项目记忆由 `project-memory-mcp` 提供。`ue-editor-mcp` 提供工程绑定的 stdio 入口，原生动作通过 HTTP MCP 请求路由到该工程当前编辑器中的 Epic 服务。Fab 使用这个服务里的 `FabToolset.FabToolset`。没有另行注册全局服务。

新工程模板启用 ModelContextProtocol、工具搜索和 Fab。通过 `project.open_editor` 启动时为本次编辑器选择端口。自行打开模板时使用 Epic 默认端口 8000。运行时先核对编辑器身份和监听端口归属，再比对 Epic 初始化返回的进程 ID 和工程路径。多个工程同时运行时优先使用工程启动入口。自定义端口或关闭工具搜索时，先检查设置和权限，避免操作其他工程。

`provision-project` 和 `verify-project` 的 `nativeMcp` 字段记录实际的原生读取、PID、工具数、Fab 工具列表和缺项。部署不登录 Fab，不读取个人库，也不发起商店请求。原有工程请检查运行时升级计划和工程技能更新，保留团队规则、禁用的插件和手动更改。

## 日常操作

1. 通过工程中的 `mcp-status` 和 `{"check_editor":true}` 核对编辑器和原生连接。每个命名动作先用 `ue_actions_schema` 检查，再用 `ue_actions_run` 调用。
2. 用 `project.native_search` 查找匹配的官方工具。可以传入 `query`、`offset` 和 `limit`。用 `project.native_schema` 传入完整 `tool`，读取当前工程实际支持的参数和访问类型。
3. 用 `project.native_call` 执行，核对 `provider`、`pid` 和 `nativeResult`。默认只读。写入和执行操作需要显式匹配 `access`。只在用户明确授权相应操作后才允许对非公开 Fab 请求传入 `account_approved=true`。认证、许可和交易由创作者完成。
4. 搜索不到时先检查词义和完整目录。确认缺少对应能力后，检查 UEEditorMCP 扩展的名称与参数。超时、拒绝、身份不一致、工具执行失败或参数不符均停止，不能更换提供方重放。原有 `project.discover_editor_tools` 独立诊断入口仍可用于离线目录检查。

以下是请求公开免费城堡素材的 `ue_actions_run` 参数。仅有命令行时，把请求保存在工程外的 UTF-8 JSON 中，使用 `relay.cmd editor-mcp -Project "<工程.uproject>" -Name ue_actions_run -ArgsFile "<请求.json>"`。

```json
{
  "action_id": "project.native_call",
  "params": {
    "tool": "FabToolset.FabToolset.SearchFabListings",
    "arguments": {"keywords": "castle", "bFreeOnly": true, "count": 4}
  }
}
```

## 扩展规则

通用入口按原生全名调用，无需给目录中每个工具另写封装。已有的 `blueprint.compile`、`editor.open_asset_editor` 和 `editor.get_selected_assets` 三个动作还会在运行时自动选择原生实现。仅在已验证的目录缺少映射工具时调用绑定的扩展，回执包含 `fallbackReason=native_tool_missing`。编译需要完整资产路径。原生接口无法表达的参数组合须单独核对。

新增工具时，先记录官方能力缺口和目标输入输出。为 UEEditorMCP 扩展注册命名动作、明确的参数 schema 和验收测试。若原生工具可以组合完成操作，直接按实时 schema 调用。无需为旧动作逐一增加代码映射。身份核验、部署、编译工程和证据采集等复合流程保留各自的命名入口。

例如，团队希望跨会话对比关卡实例的手调数值，可以先搜索原生属性读取和对比工具。若缺少跨会话的基线管理，查询 `ue_actions_search`，检查现有的 `project.record_actor_properties` 和 `project.compare_actor_properties` 是否覆盖需求。确需新动作时，在源码中按以下步骤扩展。

1. 在 [工作流注册函数](../../tools/ue_mcp_workflows.py) 定义唯一的 `ActionDef`，写明输入字段、权限和副作用。工程侧的组合动作使用 `server.register_host_action` 绑定处理函数。需要编辑器线程的新命令还须在插件中实现对应处理逻辑，并在动作注册表登记命令。
2. 把扩展限定在缺失的步骤。即便示例中出现旧动作名，也按实际意图检索原生工具，例如用 `FindActors` 确定唯一实例，再通过 `SetActorTransform` 调整变换。
3. 重新打包并部署到独立工程，通过 `ue_actions_schema` 检查注册结果。分别覆盖原生可用、确认缺失、拒绝执行三种情况，核对实际提供方和副作用次数。保留团队工程中的手动改动。

离线合约测试位于 `tests/native_priority.py`。独立工程的实测使用 `tests/native_live.py --project <工程> --output <新证据目录>`。可选的 `--fab-keyword castle` 会请求公开商品、卖家和详情，要求返回的详情包含首项商品 ID。已知未登录的验收环境可另外指定 `--expect-fab-sign-in-required`，要求两项搜索成功且原生详情接口明确返回未登录错误。两种验收结果分开报告。

## 2026-12-17 dev29 与 WorkBuddy 解压更新

提交 `921fe3857a53cc892888edda328f7e46e3f02017` 更新 WorkBuddy 解压入口。下表为本轮包，后面的早期候选记录保留用于追溯。运行时、初始化包和 ChatGPT 插件摘要未变。

| 最终候选 | 字节 | SHA-256 |
| --- | ---: | --- |
| WorkBuddy 1.0.21 | 2,999,247 | `ae9c13152177a815f50012114c085caa5597300b2735beef42b7de52983fc91e` |
| 标准专家 1.0.13 | 3,280,192 | `38aa4b5c84d520801ae62a5a5b6e4edebe2e8c5184ed4fd5285bd6922cbd586b` |
| 轻量专家 1.0.13 | 280,120 | `3873b152fdbef751399c3314c6de4b6934112bc8b9485f7f87197832e3a86cee` |

验收机实际为 bsdtar 3.5.2，对内嵌 XZ 归档退出 1。在早期内置读取器版本上，以全新 LOCALAPPDATA、隔离 PATH、无旁置 ZIP、禁止归档下载分别验证独立技能及标准专家。均得到 `planned` 和 `provision-project`，环境计划退出 0。未创建工程，未写入初始化 ZIP 缓存。独立技能工程计划 SHA-256 为 `4fb38ad4667cc011bf24db625f2c247dd1df51a0929ededb817f07b189de6c8b`，环境计划为 `faab987c1f3e3c927f602c67b9fca7e4d101a92d93a54ea71f3530e972d5ca50`。

最终候选在同一 Windows 上联网安装 [XZ Utils 5.8.5](https://tukaani.org/xz/)。校验官方 Windows ZIP 和独立 x64 程序，解出原版 dev29 初始化 ZIP。另用临时入口替换系统 tar 的查找路径，模拟完全没有 tar，再次解出 SHA-256 一致的 ZIP。未改动系统可执行文件。两台机器的客户端和专家摘要相同。验收机原版客户端和专家测试均通过，覆盖缺少读取器、截断归档、摘要不匹配和保留未识别的可执行文件。

[标准 Windows 回归](https://github.com/yangskin/PlayableRelay/actions/runs/50007864463) 43 步全部通过，包括独立冷启动、安装升级、解压工具校验、四种客户端、两个专家、离线安装材料、环境校验、版本历史、Memory、Lisp SOP 和交接恢复。客户端检查共 22 项。GitHub 构建归档的 SHA-256 为 `5a4665236c887f4b30020f2232e8db793a329d16de0009b1832e39f527e7953a`。

[Server Core 最终验收](https://github.com/yangskin/PlayableRelay/actions/runs/50007870076) 11 步通过。对首次计划禁用归档网络访问，不挂载原始初始化 ZIP。部署自动安装 x64 Clang 22.1.3 和 clangd，完成探针。缺失 tar 的独立用例自动获取并安装 xz.exe，离线复用时写入时间未变，两个 `xz-init.zip` 均与 dev29 完全一致。证据归档 SHA-256 为 `0150586a98498a248aba2198b307d57e105a12e43e2cb42995abe89677e493d1`。

官方 XZ Utils 5.8.5 Windows ZIP 的 SHA-256 为 `af1b1e7a2fab7bece9ea8d3d65e8d944de572db079253ed0ce356fa95b2e4264`，x64 程序为 `a12a6d835f7a6badc2d67969592fb195b4fca123d727eba596ce89c3a09e1e2f`。验收机从该 ZIP 离线安装成功，重复调用复用已验证的程序。

### 最终标准专家的独立工程测试

远端在空缓存、无旁置 ZIP 的情况下先完成离线部署，内置读取器成功。放开本次进程的归档下载后，重新运行 `provision-project`，在实际当前用户的 PlayableRelay 目录安装了 XZ Utils 5.8.5。独立离线 `verify-project` 结束后，程序 SHA-256 和写入时间未变。三轮均为 `ready`，九项通过，最终 `nextAction=null`。下表记录的是专家内嵌技能的执行结果。

| 阶段 | PID | PIE 运行 ID | 报告 SHA-256 |
| --- | --- | --- | --- |
| 离线部署 | 21804 | `b582fc3493134f0f828efe9183f78b52` | `d9d0dc73c258eb8aebff28a5a942bbe465404e8008b3db93ae4f88167f2a9282` |
| 联网部署 | 24076 | `74c081b338574521a53c678ff7565e07` | `40b748b3429c60fe2abc395fde7943d4cfa456b96ded851d1c1bc828a20c87aa` |
| 离线复验 | 3852 | `80847f1e11e443cba2a8d7a65215eebb` | `36fae65ea4e8a2f3de9b9f7d56702ac01c1179d5fe9bfbb2ab56a60a17bd04ff` |

同一运行时在另一独立目录运行 `tests/acceptance.ps1` 通过。覆盖 C++ 工程编译、指定源文件的编译数据库、离线 Python、种子关卡 PIE、材质版本恢复、保留手工编辑及 Git/LFS 独立恢复。验收端已查看测试截图。报告 SHA-256 为 `72af14b137ee4b522d23311e5703f8c5dce534f5d3b82959d97885c73f27164d`。

### 已安装的同名私有专家

在 WorkBuddy 自带的 expert-manager 中备份、校验并更新之前的同名测试专家。当前“我的专家”可见“虚幻游戏开发专家 v1.0.13”，ID 为 `playablerelay-expert`。已安装的 16 个文件与本轮标准包完全一致，内嵌技能为 1.0.21。

本轮另开新任务，确认均衡模式、测试工程和更新后的专家。首次尝试发送按钮不可用。通过正常界面重试后输入框没有显示新文本，发送按钮仍禁用，界面没有给出具体错误。未发出新问题，不能据此判定 1.0.13 的对话选用情况。已取得的自然语言原生调用回执来自下文记录的 1.0.12 版本。

## 2026-12-17 dev29 首轮工具链候选

候选提交 `fc366262ceff647e67d90f288c16118b9936440d`。[Windows 回归](https://github.com/yangskin/PlayableRelay/actions/runs/49997425602) 43 步和 [Windows Server Core 空环境部署](https://github.com/yangskin/PlayableRelay/actions/runs/49997447321) 11 步全部成功。覆盖重复构建、四种客户端、标准及轻量专家、Windows PowerShell 5.1 安装升级和复用、Git/LFS 恢复、项目 Memory、Lisp SOP 和交接。空环境从无 VS 开始，计划包含 `Microsoft.VisualStudio.Component.VC.Llvm.Clang`，实际探针为 `cl=14.52.37032 sdk=10.0.26100.0 compiled=true linked=true ran=true clang=22.1.3 clangd=true`。工程准备后按预期报告缺少引擎。空环境证据归档 SHA-256 为 `ee9d4beaac25b99aad249b44d48be7e3663c9b7f075f8a104fc1d8f9ad2b7fe6`。

| 候选包 | SHA-256 |
| --- | --- |
| 运行时 dev29 | `734fa4649dd4ad52441f28141d78bbb03d1a0f86c810629c50462ff8cf05dca7` |
| 初始化包 dev29 | `22ed54cb2b2da9bcab2c59e169c6f5b4c283671cbda22cbd1dce67f458a26be9` |
| WorkBuddy 技能 1.0.21 | `26da79aafc0a010d1002b4f82af4f99431a95a651dcc0430788a1c7afed4bcc7` |
| 标准专家 1.0.13 | `c7005418eae80f0716fee0fb83b67884878acfc3cf1159ddb29bf0482c8d29f2` |
| 轻量专家 1.0.13 | `13463f9ac6c42f95de9a5f20f7a08b555047bbca7796fbadbed250eeba8c6017` |
| ChatGPT 插件 1.0.21 | `0a58e20fac5b080e14736fa888687032e65de9c0530db8dace8392015268d630` |

### VS 2022 已有安装的增量更新

验收机原先有 MSVC 14.44、Windows SDK 和 NETFXSDK。旧版环境检查未覆盖 Clang，普通 Editor 编译可用，`GenerateClangDatabase` 则在查找 Clang x64 时退出 6。UE 5.9.0 的本机配置要求该 MSVC 版本使用 Clang 19 或以上。第一版 dev29 运行时仅请求微软 Clang 组件，安装器退出 0。补齐离线文档后的第二版运行时复用 x64 Clang 19.1.5 和同目录的 clangd。两种环境验收模式均通过。标准专家、轻量专家和 ChatGPT 插件的独立重建结果与上表一致。

### dev29 真机回归

全新 Game 和 SDD 使用同一份 dev29 初始化包，原 dev28 编辑器保持运行。两次均完成九项检查和 `PlayableRelay.Seed.Play`，原生工具数均为 2,357。验收端查看两份 PIE 原图，均能看到测试场景。

| 阶段 | PID | PIE 运行 ID | 耗时 |
| --- | --- | --- | --- |
| 部署 | 15832 | `497cf79bf40547d8b34b0f508dfae8e1` | 2.817 秒 |
| 复验 | 21428 | `a91f249f9e7a4fdd80f8f251b26f1ea8` | 2.608 秒 |

部署与复验报告 SHA-256 分别为 `3189b31fe88a0eed12a88336107cc09ae9213b253067b1e4a268fb3c3d945bbc` 和 `c77d73c7c2375ccd35476e3423913b07982bd76976070ed61a35c765c85fc701`。

增强后的 `tests/ue59_project_capabilities.py` 通过，连续两次生成同一工程的编译数据库，均为 25 项。两次定位使用与索引回执一致的 clangd 路径。`HasWon` 指向工程内 RelaySample.h 第 18 行，`SetActorEnableCollision` 指向引擎 Actor.h 第 1927 行。IDE 自动发现数据库，诊断日志为 `All checks completed, 0 errors`。完成原生工具发现、视口截图与游戏画面采集。回执 SHA-256 为 `6ff7f6c8e1bb4ef5c69c8d46cc5beec13b4153fa76781378358156f9ad8d6433`。

原生专项 PID 24276。Fab 返回 4 个商品和 2 个卖家，详情返回 `Not signed in to Fab`，未使用扩展回退。独立回执 SHA-256 为 `193b63deca2614b4366dbcacc19c9b52f04e4dfd38b25c40655560ec25a5ea31`。私有 Git/LFS 独立恢复的提交为 `8da2fe3ef40c4d90ee773893f0c514ca82e8e26d`，地图 SHA-256 为 `1337db14ec98f2500373f81fc45505167ec611116993e009124caa0258d7c924`，脱敏证据包 SHA-256 为 `fc2ff471a5313ce48507b25909ae29112f01e452128696ae5c44ed7f1b5f34c8`。

同一工程依次从标准专家和 ChatGPT 插件的技能入口运行 `verify-project`。两次均为 `ready`，九项通过，均执行 PIE。该轮 WorkBuddy 以同版初始化 ZIP 辅助解包。应用内自然语言测试单独记录。

| 候选入口 | PID | PIE 运行 ID | 验证报告 SHA-256 |
| --- | --- | --- | --- |
| 标准专家 1.0.13 | 14920 | `a1e0e490a10a49b7a9343850c0ba8244` | `15a645f098ce9021e14fa7640d25403935c158a3bc310f23eddd4c06609890f9` |
| ChatGPT 插件 1.0.21 | 16680 | `679f1f867aee4e0c8e19aaf2fd9b29da` | `115b8dcab41b650f4c753d6c57386403f774f76061890697f8ed6634638da2dc` |

## 2026-12-17 发布包实测

工程基线为 `e245da8ad899577a6b13e0f07ddcf6082b7f1f11`。后续提交 `29040758d6200d5e05af0896d48a9e406b74fb7a` 的 [Windows 构建](https://github.com/yangskin/PlayableRelay/actions/runs/49978226771) 与验收机独立重建得到相同的初始化包和运行时。此轮在全新工程和独立 SDD 上直接使用初始化包，未替换任何工程提示文件。

| 文件 | SHA-256 |
| --- | --- |
| 初始化包 dev28 | `263c7cf5cd8b0ac0721b24be11ed108b6a27213f1735ad2bc4053bf5cb08ddb7` |
| 运行时 dev28 | `7683d252c78940600374e240e2decd4a861ba8bd7d74a25fa66cbec42f94067b` |
| WorkBuddy 技能 1.0.20 | `683ce88031d48aa6abd498551fe739b05b53c3e2cbed53d24923b1a6447ccb13` |
| 标准专家 1.0.12 | `d899c36d095f64cd7fd8c4eabf5eb857c2bb97201682bd233e93f129a61a0c42` |
| 轻量专家 1.0.12 | `bd0ced991f022ad6d96493f10fc268622fdbafd4072a6122e398e325c46a49f1` |
| ChatGPT 插件 1.0.20 | `6ecb37bdf1397b873f7b6aa525be5f78fe9e63f2358235a5ab27ce3281f51dee` |

UE 5.9.0 CL 61469031 下两次均为 `ready`，九项通过，最终 `nextAction=null`。两次均通过 Epic 的 `SceneCaptureToolset.SceneCaptureToolset.ListWorlds` 读取场景，`missingFab=[]`。已查看两张 PIE 原图，均显示测试关卡。

| 阶段 | PID | PlayableRelay.Seed.Play 运行 ID | 耗时 |
| --- | --- | --- | --- |
| 部署 | 21344 | `78b2b0141b84466f8e5541056e66dd90` | 2.586 秒 |
| 独立复验 | 26068 | `3c3902f978d94231817591cc86b58f8d` | 2.592 秒 |

两张截图的 SHA-256 分别是 `a353bd52c8415543eb1d81a85824f89743c287a8303d1106cf6888eade565c71` 和 `e6be09e5381eb0db7e37e692e474182e1ec87cffd4738cc648bf5974a8a19d77`。私有 Git/LFS 独立恢复得到提交 `aca9f5760f194d46a48974fb8b61f5b36666ed4b`，地图大小 18,461 字节。导出的部署证据 ZIP 的 SHA-256 为 `4fda99489dbeb75dc624226eaf8ea4df4730249640fb069b2a56fa0a26d29807`。

在 PID 11652 运行原生专项，发现 2,357 个工具。核验编辑器身份、选中资产查询的实际提供方、资产存在性、缺失工具和临时通知。Fab 搜索 `castle` 得到 4 条免费商品，`Quixel` 得到 2 个卖家。详情调用从 `epic-unreal-mcp` 收到 `Not signed in to Fab`，未改走扩展。原始回执 SHA-256 为 `c45b7525c3fa9e901ef7bd5f3427929c7c6a4b2c1321e51ca48ac05c3fa20e1b`。未测试登录后的详情、私人库和资产安装。

[Windows Server Core 空环境验收](https://github.com/yangskin/PlayableRelay/actions/runs/49978236295)使用随候选目录提供的原始 ZIP，通过首次规划及依赖准备，在未安装 UE 的节点上按预期返回 `engine-required`。WorkBuddy 的系统解压、离线恢复、下载地址、损坏包拒绝和专家内嵌技能由独立测试覆盖。

完整的 `tests/ue59_project_capabilities.py` 完成 Memory 与工程技能内容核对、八类能力搜索和索引动作的 schema 检查。验收机缺少 Clang x64，在 `project.prepare_cpp_index` 阶段由 UBT 退出 6。未验证 C++ 索引、定义跳转和 clangd 诊断。单独执行不依赖索引的后半段，通过工程 MCP 核对原生清单、工程身份和 PID，完成视口截图与 3 秒游戏采集，独立回执 SHA-256 为 `4e59f1d06281d71173b4bc26fad6ec7fb2ad47410f737b30bf1bcefd1c5efa80`。

### 发布后复核

两个发布标签都指向 `29040758d6200d5e05af0896d48a9e406b74fb7a`。从 [dev28 发布页](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev28) 下载 4,229,635 字节的初始化 ZIP 后，使用受管 uv 0.13.10 和 Python 3.15.2 独立重建。[客户端 1.0.20 发布页](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.20)的四个客户端包和两种专家包摘要与重建结果一致。

[发布版冷启动](https://github.com/yangskin/PlayableRelay/actions/runs/49980668490)的 `candidate_catalog=false`。Windows Server Core 未挂载额外初始化 ZIP，WorkBuddy 完成首次规划，公开安装入口下载并校验客户端目录，完成环境、工程、SDD、技能、Memory、Git 服务准备，最后按预期返回 `engine-required`。真实 UE 验收机的系统 tar 不支持 XZ。独立技能与标准专家内置技能分别在两个全新缓存目录运行，均返回 `planned` 和 `nextAction=provision-project`。这些脚本回执只用于确认启动路径。客户端是否主动选择原生工具须另看实际调用。

### 两个正式发布包的 UE 5.9 入口

使用与公开附件逐个摘要匹配的包。先从标准专家的内置技能执行 `scripts/start-project.ps1 -Action verify-project`。核对进程退出后，从 ChatGPT 插件的独立解压目录执行同一个动作。两次均绑定同一中性工程与独立 SDD，返回 `ready`、`nextAction=null`，九项检查全部通过。原生提供方为 `epic-unreal-mcp`，工具数 2,357，实际执行 `ListWorlds`，Fab 六个定义齐全。

| 入口 | 北京时间 | PID | PIE 运行 ID | 耗时 |
| --- | --- | --- | --- | --- |
| WorkBuddy 标准专家 | 13:13:23–13:15:50 | 22984 | `c1a0c93039124f3cb55c8cc9e69ae5ad` | 2.645 秒 |
| ChatGPT 插件 | 13:16:01–13:18:15 | 11980 | `2e4073d553764595b61ca7ebe80b110b` | 2.738 秒 |

原始报告 `expert-verify.json` 的 SHA-256 为 `908b65d413c5629c191c21db12c9811eea9134fffb37233aa54cca674437b129`。原始报告 `chatgpt-verify.json` 的 SHA-256 为 `dd095519d3f921ac5ff33c80c2f86ca581d287b2fbe212a3842fa5decda88162`。这两次验收只覆盖正式包的脚本入口。客户端对话中的工具选择单独验证。

### 正式版专家的自然语言实测

在远端 WorkBuddy 5.13.1 中更新同名私有专家，核对 16 个文件与正式标准包 1.0.12 一致。新会话仅发送一次“请看一下当前打开的关卡，列出三个实际场景对象的实例名和类型。只查看，不要修改。”

客户端核对工程和编辑器，检索并读取原生定义，选择 `project.native_call` 的 `EditorToolset.LevelToolset.FindActors`，参数为 `{"filter":{}}`，权限为 `read`。回执 `success=true`、`provider=epic-unreal-mcp`、PID 19420，关卡为 `/Game/Maps/RelayStart`。返回两个 StaticMeshActor 实例 `StaticMeshActor_0`、`StaticMeshActor_1` 和一个 PlayerStart 实例 `PlayerStart_0`。该查询不在三个自动路由动作之内。验收机保留的回执 SHA-256 为 `ac1317cdb6d9d9cda44e942021ef4b28b9ded0f9feeb8b9b743affc5e44e22a5`。该结果仅覆盖 WorkBuddy 的这次自然语言查询。

### ChatGPT 插件与同一工程

WorkBuddy 会话完成后，远端从发布的 ChatGPT 插件 1.0.20 解包，按技能指引核对当前工程，逐一查询 schema、检索并调用 `FindActors`。回执的提供方为 `epic-unreal-mcp`，PID 19420，对象包括 `StaticMeshActor_0` 和 `StaticMeshActor_1`。证据 SHA-256 为 `d7e68f49f1667921dead614d005b90227de4f9115ffc221a7ee88f07040626dc`。本次由验收端按指引执行，只证明工程内调用通路可用。可用的远端接口没有提供新建并绑定本地插件的 ChatGPT 会话能力。未取得 ChatGPT App 自主选工具的回执。

## 2026-12-17 早期提示词调整

工程规则和编辑器技能按任务意图选择提供方，优先组合原生工具，只把缺失的步骤交给扩展。三个既有兼容路由保持不变。当时的初始化包预期 SHA-256 为 `263c7cf5cd8b0ac0721b24be11ed108b6a27213f1735ad2bc4053bf5cb08ddb7`，运行时为 `7683d252c78940600374e240e2decd4a861ba8bd7d74a25fa66cbec42f94067b`。这轮早期复测在已部署的独立工程内临时替换两份提示文件。完整归档的测试结果见上方发布包实测。

### WorkBuddy 新人场景查询

在远端 WorkBuddy 5.13.1 中选择本地虚幻游戏开发专家 1.0.12，打开 UE 5.9 独立工程，新建任务后只发送一次以下请求。

> 请看一下当前打开的关卡，列出三个实际场景对象的实例名和类型。只查看，不要修改。

WorkBuddy 读取了工程级 `unreal-editor` 技能。活动记录显示它搜索原生工具，读取 `FindActors` 的 schema，再调用 `project.native_call`。实际请求的 `tool` 是 `EditorToolset.LevelToolset.FindActors`，`arguments` 为 `{}`，`access` 为 `read`。原始回执为 `success=true`、`provider=epic-unreal-mcp`、`pid=6200`，与 `/Game/Maps/RelayStart` 所属编辑器一致。返回的 11 个对象包括两个 StaticMeshActor 实例 `StaticMeshActor_0`、`StaticMeshActor_1` 和 PlayerStart 实例 `PlayerStart_0`。

场景列表不在三个自动路由中。本例证明客户端在没有工具名提示的情况下选用并调用了原生工具。仅覆盖这一次只读查询。远端保留了 `findactors-request.json` 和 `findactors-original.json`，原始回执 SHA-256 为 `420c22271064517e64dd0e80a38b460b7125fdba9308db8863daee6739ed1b9a`。

## 2026-12-17 上一版候选包的远端验收

以 `4de002a2a294bf9445617ce0d40444063e407665` 为基线应用候选改动。在远端 Windows 上用 Python 3.11.9 构建，`tests/release_bundle.py` 在两个独立目录重建并核对归档内容。两次结果与部署包一致。

| 候选包 | SHA-256 |
| --- | --- |
| `playablerelay-init-0.2.0.dev28.zip` | `9d35767794d1a95210a1b28e06ecb2f430fc5d182b163aa2ec6471629f6451cf` |
| `PlayableRelay-0.2.0.dev28.zip` | `a8f3cc388b8d29304b227fcbe9b884322c4baa881c75357ee89bbe5ad8936d56` |

远端通过 7 项路由合约测试、5 项原生工具目录测试、工作流 schema、运行时升级、环境回归、包更新、Git 历史和 15 个工程技能的归档检查。已映射工具缺失时的扩展回退、权限拒绝、超时和失败不重放用模拟目录或异常验证。

使用 UE 5.9.0 CL 61469031、新中性工程与独立 SDD。部署和独立复验各通过九项检查，均通过 `epic-unreal-mcp` 执行 `SceneCaptureToolset.SceneCaptureToolset.ListWorlds`。每次发现 2,357 个工具，六项 Fab 工具齐全，`fabAccess=schema-only`。工具数量仅反映该环境可发现的目录。

| 阶段 | 结果 | 编辑器 PID | `PlayableRelay.Seed.Play` 运行 ID | PIE 耗时 |
| --- | --- | --- | --- | --- |
| 部署 | ready | 19148 | `f46f2381b22f45c284fd40375ac547c8` | 2.593 秒 |
| 独立复验 | ready | 17256 | `72b19df4586646b2ad1514fe367add55` | 2.608 秒 |

两份自动化报告都为成功 1、失败 0。远端检查了原始截图，两张均能看到地面、方块和操作提示。

另起编辑器实测 `editor.get_selected_assets`，回执提供方为 `epic-unreal-mcp`，实际工具为 `EditorToolset.EditorAppToolset.GetSelectedAssets`。原生 `Exists` 确认模板地图存在，`ShowNotification` 写入临时通知。未映射的虚构工具返回 `native_tool_missing`。蓝图编译和打开资产编辑器仅检查了当前定义、参数和写权限，未执行这两项写操作。

Fab 公开搜索 `castle` 返回 4 条带 ID 的免费商品，搜索 `Quixel` 返回 2 个卖家。详情调用在未登录状态下返回 `Not signed in to Fab`，首轮要求成功读取详情的用例失败。独立未登录用例确认拒绝来自 Epic 且未触发扩展回退，回执 SHA-256 为 `f4490a9f5f73f0bed9e2b2881bcf94b56e14540761d60d3628b6992a0688a9ed`。未登录账户、访问私人库、安装资产或验证登录后的详情。

私有 Git/LFS 独立恢复得到提交 `47b5f6b8d4ca3acaf0a00855c45f2887b5d16af9`，地图为 18,461 字节，SHA-256 为 `1337db14ec98f2500373f81fc45505167ec611116993e009124caa0258d7c924`。部署证据 ZIP 的 SHA-256 为 `0ddbdd9ed86a287be1a5ba56b209f0b978df071607d8dcc7b9e5d52be81491bf`。

独立的 `tests/ue59_project_capabilities.py` 在 UBT 生成编译数据库时因缺少 Clang x64 退出。该套件的 C++ 定义定位、clangd 诊断和后续画面采集未验收。

客户端 1.0.20 和 WorkBuddy 专家 1.0.12 已打包。验收机的 Windows tar 缺少 XZ 支持，两个客户端相关套件均在空缓存启动时失败。将经过 SHA-256 核验的同一初始化包放入隔离缓存后，WorkBuddy 计划返回 `planned`。该轮仍使用旧版公开安装入口。详见[远端问题记录](../../skills/playablerelay-remote-deploy/references/remote-incidents.md)。
