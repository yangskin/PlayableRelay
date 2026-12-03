# WorkBuddy 新人实测：第三人称跑酷幸存者

## 玩家接手

远端 UE 5.9 编辑器停在官方 `Lvl_Platforming` 关卡编辑状态，点击工具栏 **Play** 开始一局。工程保留官方平台角色，使用跑酷追击的 `ParkourChaseGameMode`。WASD 移动，鼠标转视角，空格跳跃，左 Shift 冲刺。靠近经验后升级，按 1、2、3 选强化。撑满 60 秒获胜，胜负后按 R 重开。

本轮远端 QA 工作区内的工程是 `workspace/SurvivorGame/RelaySeed.uproject`，玩家指南是同目录的 `如何开始玩.md`。普通开发存档 `89f4164d6a4af33740f3f7af1a301454df0b4b00` 已推送到该机私有 Gitea，分支两端提交一致，LFS 上传完成且 `git lfs fsck` 通过。交付时游戏尚未开始计时。以下是开发验证记录。

## 新人请求

使用已发布的 `0.2.0.dev13` 初始化 Skill，在远端 Windows 和 UE 5.9 上测试。机器全程无需重启。首条对话使用普通玩家的语言；操作端单独记录工具、工程及证据。

> 我没做过游戏，想试着做个像《吸血鬼幸存者》那样的小游戏。能用虚幻自带的那个第三人称跑酷模板吗？我想在平台上跑、跳，躲开一群追我的小怪，角色会自己打它们。打掉小怪能捡经验，升一级让我选个变强的办法。先做个能玩一分钟的小关卡吧，撑过去算赢，输了能再来。做好帮我试玩一下，告诉我怎么开始玩。

以上保留首次实测的原话。用户随后明确试玩由玩家亲自进行。今后同类请求的收尾改为“做好后帮我检查这些功能，告诉我从哪里开始、按什么键，我自己玩一局”。本轮的脚本输入、PIE、引擎画面和日志均按开发验证记录。手感和难度只记录玩家主动给出的实际反馈。

## 初始环境与清理

远端盘点时可用空间约 442 GiB，没有运行的 Unreal 编辑器，55558 端口空闲，本机 Gitea 正在运行。初始工作区为空。自动审批拒绝删除一个干净、可从 Gitea 重建的 dev13 临时克隆，未提供更具体的原因。原目录保留，大小为 11,688,773 字节，提交为 `0b32d4e1b838587c9e6bcd4857095e4885644c3c`。环境清理与新工作区的初态分别计量。

已删除一份 3,103,808 字节的重复 dev13 初始化 ZIP，删除前核对保留副本摘要一致。系统 Git、Visual Studio、Windows SDK 和本机 Gitea 继续供其他工程使用。本轮不是新装 Windows。

## 新人对话

远端 WorkBuddy 使用默认 Hy4 flash。通过 Computer Use 在新工作区发送上面的完整原话。WorkBuddy 找到了初始化 Skill，先询问工程与规格的保存位置，得到答复后生成了部署计划。界面显示“受限模式”，计划仍通过。首次部署复用了受管运行时。

## 模板与验收依据

Epic 将用户所说的“第三人称跑酷”列为 Third Person 的 Platforming 变体，UE 5.9 中文界面称为“平台跳跃游戏模板”。蓝图版通过模板资源的 `Variant_Platforming` 包提供关卡、角色和 GameMode；C++ 模板则在自己的 Content 目录包含各变体。本机 UE 5.9.0 CL 60738873 的两种 `Lvl_Platforming.umap` 文件具有不同摘要。核验时比对远端实际使用的同一种模板，并从同一次 PIE 读回地图与受控角色身份。仅找到安装文件无法证明游戏实际使用了它们。[Epic 模板说明](https://dev.epicgames.com/documentation/en-us/unreal-engine/variants-in-game-templates)

[模板来源检查](../../tests/platforming_template_origin.ps1) 接受 `-EngineRoot` 和 `-Project`，只读取双方的三个文件。用引擎自带 C++ 模板作为对照，三个文件均匹配，退出码为 0；用 dev13 方块验证工程作为反例，返回 `no_exact_baseline`，退出码为 2。改名或编辑过的资产另查首次工程存档和实际关卡引用。

## 已复核的工具缺口

| 观察位置 | 观察及影响 |
| --- | --- |
| dev13 初始化 Skill | `-Example` 接受方块、3D 贪吃蛇和吊桥。工程里发现的 `project template`、`feature pack` 搜索结果没有返回应用 Third Person / Platforming 模板的命名动作。其他项目创建或接入方式需要单独验证。 |
| dev13 工程 UEEditor MCP | `project.test` 的实际 schema 只接受 `EngineRoot` 和 `ReportDir`，随包实现依据登记案例选择预置的测试名。种子的 PIE 断言仅覆盖初始工程。工程 MCP 另有 `project.capture_gameplay`，支持指定地图、游戏输入、预期日志与最长 90 秒采集。 |

## 维护端的独立对照

本机在新的独立工程绑定了候选 UEEditor MCP，通过 stdio 查询 `project.install_platforming_template_assets` 的 schema，然后连续调用两次。第一次从本机引擎加入 413 个包，第二次加入 0 个、复用 413 个。Level、角色和 GameMode 的 SHA-256 都匹配蓝图版 Platforming。测试目录中的候选运行时清单 SHA-256 为 `98b8f8ae58824e392a29cf4e071004cae271ad576027e35abb18a3677c2e8a5d`。本项只计入维护端的模板检查。

## 远端游戏调试记录

- WorkBuddy 生成幸存者源码并编译。最早的两份游戏测试报告都在 `RelayStart` 运行，第一份的 W 位移断言失败，第二份的位移和计时起点断言失败。WorkBuddy 另称真实按键时能看到角色移动。两份失败报告均保留；这两次运行没有验到一分钟胜利、失败重开或官方模板。
- 维护端在远端专用目录重建并校验上述候选；工程受管更新报告 5 项变更，重新建立的工程 stdio 会话查到了模板动作。WorkBuddy 此时仍在原先的调试任务中，普通追问先进入队列，需要在构建后的安全点使用客户端的立即发送功能。
- 默认模型达到免费频率限制，界面给出北京时间 12:49:20 的恢复时间。恢复后，WorkBuddy 自己发现并调用模板安装动作，工程中随即出现 `Content/Variant_Platforming/Lvl_Platforming.umap`。

两份早期报告位于工程内 `Saved/PlayableRelay/SurvivorTests/<运行 ID>/index.json`，归档副本已逐份核对。两次的自动化名均为 `PlayableRelay.Seed.Play`。判断覆盖范围要阅读各自的断言和实际地图。

| 运行 ID | 失败项目 | index.json 的 SHA-256 |
| --- | --- | --- |
| `7b712de3ad2443c2a86df665811d4330` | W 位移 | `bc0d4bf6d82a232e508e5cf1b10931ef552a637de1fa5eac822ad063ea461bd3` |
| `b48a64ef46a742858d9978d6476ef198` | W 位移、计时起点 | `266b26fdb0e4c61606282324a821c52d3647e5f2ba7032c1d778cda69ff7d3c9` |

远端编辑器回执随后确认活动地图为 `/Game/Variant_Platforming/Lvl_Platforming`，UE 5.9 CL 60738873。该图首次 PIE 采集返回 `scene_blank`。WorkBuddy 调整工程渲染设置后，运行 `a0308f9a918d48e6baabb8af0bb19bb4` 得到可用 gameplay 画面。那一轮回执没有输入事件，也没有观察到画面变化，覆盖范围限于跑酷地图加载、PIE 与采集。

后续 WorkBuddy 接续对话在原工程加入跑酷追击模式和 HUD。维护端复核的引擎原始帧显示角色、击杀 3、等级 2、生命 125/125。缩略图中 HUD 清楚，角色和平台轮廓过暗，难以分辨平台边缘和怪物。该项按截图可见度问题交回 WorkBuddy。原始 PNG 的 SHA-256 为 `46b0f1bb5d6011133f41b3c78381c8fbab4f97d1a989a0273beea289a6f25d76`。[调整前的实帧预览](workbuddy-platforming-survivor-before.jpg)

调整关卡照明后，新的引擎帧中可分别辨认角色、红色球形敌人、平台地砖及边缘与 HUD。预览只做了缩放和 JPEG 编码。远端原始 PNG 的 SHA-256 为 `1fb655fefacf8902572ca35ecdc3321417bd7159cf967e8b456e05acebf2970f`，传回的 JPEG 为 `219a8f88f584c5a0dd52df43e6f52ea3b9e253ca39390f769ce8944ab2ff64b5`。

![调整照明后的 UE 游戏实帧](workbuddy-platforming-survivor.jpg)

## 最终工程 MCP 自动化验收

原版 `project.test` 不能选择项目自定义的胜利用例。第一次独立的 `PlayableRelay.Seed.Win` 功能报告耗时 60.608 秒，未证明 MCP 调用路径。维护端补上可选的 `TestName` 参数和精确匹配。第二个测试候选的运行时清单 SHA-256 为 `5f5c6f023bdbb45f96bf2a369f221e2cacfe495eaf44e4da0d47fd270306b4e8`。远端受管更新 7 项后，重新连接 stdio、核对 schema，在调整照明后的同一工程通过 `project.test` 复验：

| 自动化测试 | 最终运行 ID | 耗时 | 原始结果 |
| --- | --- | ---: | --- |
| `PlayableRelay.Seed.Play` | `1a84e3678fd14a378051a287996ae23a` | 15.110 秒 | passed，包含失败与重开断言 |
| `PlayableRelay.Seed.Win` | `b259b64fdc044e0d9ed68ad4747e7cbe` | 60.630 秒 | passed，真实计时到达 60 秒，测试条件保持角色存活、自动选择升级 |

两轮分别保留各自的 `index.json`、`automation.log` 和 `PIE.png`。相对于本轮远端 QA 根目录，位置为 `evidence/named-candidate/MCP-Play/<运行 ID>/` 和 `evidence/named-candidate/MCP-Win/<运行 ID>/`。
