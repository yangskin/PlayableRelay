---
name: playablerelay-deploy
description: 在 Windows 上用 PlayableRelay 新建或接入 Unreal 工程，保存、恢复版本及更新工程工具。在切换 Agent 或设备、继续上次任务时，读取和更新工程内的任务交接。
---

从对应版本发布包根运行 `relay.cmd`。操作工程文件时，传入创作者选定的路径。若本 Skill 位于工程的 `.playablerelay` 内，命令入口在原解压包。可用 `relay.cmd help` 查看动作。

用户用中文点名关卡对象时，先读工程自己的规则和命名表，在已构建编辑器目标的工程执行 `relay.cmd find-object -Project "<工程>" -Name "<称呼>"`。可用 `-Map` 指向已保存的关卡。从结果读出实际实例、位置、网格和材质，重名时列出候选供辨认。新种子的 `Design/Names.md` 给出 World Outliner 搜索方法。

在已初始化的工程中，先从项目 Memory MCP 读取任务上下文，核对资产、手调值和上次证据。接手 Lisp SOP 时以原任务标识运行 `relay.cmd sop-status -Project "<工程>" -Name "<标识>"`。按失败记录给出的恢复方法处理后执行 `sop-run` 续跑。普通任务用本地 `memory_write` 保存决定、失败、证据和下一步，再通过 `memory_read` 读回。仅在已启用的远端 Memory Hub 上使用 `memory_task_sync` 管理团队任务。

早期工程的 Markdown 交接使用 `relay.cmd handoff -Project "<工程>"` 列出任务，加 `-Name "<任务名>"` 读取正文和修订号。交班时将已确认的决定、失败尝试、可复查的证据和下一步写入 UTF-8 文件。保留手调对象、取值和单位。

用 `relay.cmd handoff -Project "<工程>" -Name "<任务名>" -NoteFile "<临时文件>" -Revision "<刚读到的修订号>"` 发布。新任务用 `none`。遇到冲突，重新读取并整合两份记录。需要在另一台设备继续时，用工程现有的版本管理流程保存并同步 `.playablerelay/memory/<任务名>.md`。

工程已启用团队的 Memory MCP 时，用 `memory_read(operation="task_context", user_goal=..., agent_id=..., active_files=...)` 取得任务上下文，后续记忆操作复用该次返回的 `context_token`。可以把交接文件的工程相对路径作为相关文件。已有 UEEditorMCP 的工程按自身的插件配置连接编辑器。两项服务的安装方式和支持范围见各自的上游说明。[Memory MCP](https://github.com/yangskin/Memory/tree/46e1a084f1099b9f7c713bf67c610971efd58be0) · [UEEditorMCP](https://github.com/yangskin/UEEditorMCP/tree/12f8327f3fb9efc54ab99758f80febd055ae4069)

首次装机使用独立的 `playablerelay-init` Skill。已有发布包时，Agent 可直接执行 `agent-setup -PlanOnly` 和 `agent-setup`。从这两个入口都能在没有系统 Python 或 uv 的机器上起步。核对本机 Gitea 状态和 Win64 编译、链接、运行结果；遇到 `RESTART_REQUIRED` 在主机重启后续跑同一命令。UE 本体由用户维护。

1. **建工程。** 引擎尚在安装或用户只验基础工具时，先用 `relay.cmd verify` 校验包，执行 `relay.cmd create -PrepareOnly -Destination "<新目录>"` 生成工程并保存起点。需要马上编译试玩时，用 `relay.cmd check` 检测引擎，再执行 `relay.cmd create -Destination "<新目录>"`。读出 `CREATED project=` 后以该描述文件为后续 `-Project`。若创建后因缺 Git/LFS 暂停，补齐后对同一工程执行 `attach` 继续。
2. **接手已有工程。** `relay.cmd inspect -Project "<工程>"` 列出管理范围、已有规则、插件、资产数量及补入计划。核对所选工程后执行 `attach`，已有根规则和默认关卡均沿用。遇到已修改的能力文件，按计划保留定制或只选其他能力。
3. **编译与试玩。** 对选中工程依次运行 `doctor`、`build`、`play`。有缺项时使用 `install-toolchain` 并留给用户处理微软许可、系统授权或重启。选非默认关卡时传 `-Map /Game/路径/地图`。种子的无人值守验收用 `test`，保存报告及 PIE 截图。启动请求、成功编译和通过试玩分别报告。
4. **存档与找回。** 读 `history` 找出用户所指的版本。保存前核对编辑器里手调的包已落盘；编辑器仍运行时可在 Save All 后传 `-EditorSaved`。用 `save -Files "<相对路径>" -Message "<用户能认出的改动>"` 保存相关工作。多项选择用 `-PathsFile "<UTF-8 JSON 数组文件>"`。玩家明确表示已亲自试玩这一版时，才传 `-PlayerTested`（旧名 `-Playtested`）。Agent 的 PIE 结果写入开发验证记录，版本按普通存档保存。用 `restore -Revision "<提交>" -Files "<相对路径>"` 恢复目标文件。若目标属性与要保留的值同在一个资产内，在副本打开旧版提取该属性，再应用到当前资产。整版恢复先确认范围再用 `-WholeProject`。每条版本命令均带 `-Project`。
5. **更新。** 在新版包目录运行 `plan-update -Project "<工程>"`，查看将写入的文件。用 `update` 全部更新，或用 `-Capability deploy-skill`、`-Capability offline-tools` 选择能力。中断后重跑原命令；需要回到上个可用工具集时执行 `rollback`。离线解释器和包校验步骤见发布包的 `docs/offline.md`。

已有受管 MCP 工程的运行时升级单独使用候选包的 `plan-mcp-runtime`、`update-mcp-runtime` 和 `rollback-mcp-runtime`，均带 `-Project "<工程.uproject>"`。确认计划，出现定制或第三方锁冲突时保留现场；更新或回滚后重连该工程的 UEEditorMCP stdio 会话，在新服务进程核对 schema，不关闭其他工程或用户的 Editor。[工程 API](../../docs/project-api.md)
