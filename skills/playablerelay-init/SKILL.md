---
name: playablerelay-init
description: 在 Windows 上通过对话创建可开发的 UE 5.9 工程，绑定 SDD 空间、工程 Skills、编辑器与记忆 MCP、本地 Git/LFS，并用小游戏验收。也支持只准备开发环境。
---

用户说“开始做一个 Unreal 游戏”时，先确认两个位置：**工程要建在哪里，需求、设计和验收记录放在哪个 SDD 空间**。给新手一个可选默认值，例如文档目录下的 `MyGame` 和工程内的 `Design/SDD`。用户已给出的路径直接沿用。SDD 可以是已有目录或用户选定的线上空间。询问通过客户端对话完成，命令、安装、报告读取与必要重试由你执行。

从本 Skill 旁的 `scripts/initialize.ps1` 调用发布工具。Windows 自带 PowerShell 5.1 足以启动。对新工程按顺序调用以下动作，两个位置在整个流程中使用相同的值。

按用户描述选择案例。3D 贪吃蛇使用 `-Example snake-3d`，吊桥时机或可触发的过桥机关使用 `-Example drawbridge`。在计划、创建动作传入同一案例。其他游戏从通用种子接续开发。

1. `plan-project` 校验目标并返回步骤。看到 `status=planned` 且路径符合用户确认的选择，就继续。
2. `provision-project` 按需安装工具，在目标目录建立工程、项目规则、可发现的 Skills、SDD 文档、工程级 MCP 配置和本地私有 Git。它随后构建 UE 5.9 编辑器目标、读回记忆决定、查询真实关卡，并运行小游戏 PIE 验收。安装器要求 Windows 授权或重启时，把具体系统请求告诉用户；恢复后用原参数重跑。已有工程里的文件按 `inspect/attach` 的工作流处理。
3. 读取返回 JSON 的 `status`、`checks`、`stage`、`nextAction` 和日志位置。缺引擎时核对当前机器的 UE 5.9 `Build.version` 和编辑器，再加 `-EngineRoot` 续跑。需要单独复验已创建工程时使用 `verify-project`。若用户选了线上 SDD，使用客户端对应的空间工具实际写入并读回规格与验收清单，向用户给出可打开的文档链接。
4. 读取工程内的 `Design/Gameplay.md`。向玩家交付可玩的版本、启动方式、目标和按键。Agent 负责构建和自动化功能验收，报告实际断言、截图和日志。玩家自己试玩。用户说“打开试玩”时，通过工程内的 `.playablerelay/runtime/relay.cmd` 调用 `play -Project "<描述文件>"`，窗口就绪后将操作交给玩家。玩家主动反馈时，按原意记入工程交接。

有 Lisp SOP 时先调用 `sop-validate -SopFile "<定义>"`。再以 `sop-run -Project "<描述文件>" -Name "<任务标识>" -SopFile "<定义>"` 执行。接手时用同一标识调用 `sop-status`，按最近失败的 `recovery` 排错，再调用 `sop-run` 续跑。工程自带的 Memory MCP 使用稳定的本机用户 ID，默认可离线保存和读回。只有已经绑定远端 Memory Hub 的项目才执行远端任务分派或上报。[Lisp SOP](assets/runtime/docs/lisp-sop.md)

吊桥工程的浏览器试玩入口是工程内的 `Prototype/index.html`。需要供另一台 Windows 电脑运行的试玩版时，先保存此次工程版本，再从工程 runtime 调用 `package-playtest -Project "<描述文件>" -Revision "<提交>" -Destination "<新的 ZIP>"`。返回的 ZIP 含游戏、操作和对应提交。使用者可以在对话里描述实际操作、反馈和版本，由 Agent 存入工程交接。

下面是供 Agent 调用的 API 示例。脚本入口路径随 Skill 的安装位置解析。

```powershell
$ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$entry = Join-Path $skillDirectory 'scripts/initialize.ps1'
$inputs = @('-ProjectDirectory', $confirmedProject, '-SddSpace', $confirmedSdd)
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action plan-project @inputs
& $ps -NoProfile -ExecutionPolicy Bypass -File $entry -Action provision-project @inputs
```

用户明确只要求装机时，调用 `-Action agent-setup -PlanOnly`，需要安装就去掉 `-PlanOnly`。此模式可在尚未安装 UE、Git、Python 或 uv 时启动。离线材料通过 `-Offline -InstallerDirectory "<材料目录>"` 指定。[项目 API](assets/runtime/docs/project-api.md)
