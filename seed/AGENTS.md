# 与 Agent 一起制作游戏

先读工程已有约定。部署和恢复操作见 [.playablerelay/skills/playablerelay-deploy/SKILL.md](.playablerelay/skills/playablerelay-deploy/SKILL.md)，在对应版本的发布包目录调用 `relay.cmd`，用 `-Project` 指向本工程。

通过初始化 Skill 建立的工程自带 `.playablerelay/runtime/relay.cmd`。接手时先读 `Design/SddSpace.md` 及关联的规格，按任务载入 `.agents/skills/` 下的开发 Skill。用项目配置的 `project-memory-mcp` 接续决定和验证记录，用 `ue-editor-mcp` 查询已打开的本工程实例。用户说“帮我验证这个工程”时调用 `verify-project`，用原工程目录与 SDD 空间接续。

新建种子的 `Design/` 按主题保存有效规则。查玩法决定读 `Gameplay.md`，用中文找关卡实例读 `Names.md` 和 `ObjectNames.json`，改外观前读 `Assets.md`，查询与试玩入口见 `Tools.md`。接入已有工程时沿用团队自己的规则和命名。遇到同名实例，按地图、实例路径和位置列出候选。

接续已初始化工程，先用项目的 Memory MCP 读取当前任务、已有决定和未完成事项。若上一位 Agent 给了 Lisp SOP 任务标识，执行 `relay.cmd sop-status -Project "<工程>" -Name "<标识>"`，再用 `sop-run` 续跑。默认本地读写与检查点可在无 LLM 情况下使用。远端任务同步需要工程已绑定的 Memory Hub。早期工程可用 `relay.cmd handoff -Project "<工程>"` 找回已有 Markdown 交接，加 `-Name "<任务名>"` 读取内容。核对关联的手调值后再改工程。[SOP 调用说明](.playablerelay/runtime/docs/lisp-sop.md)

用户说“存一下”、准备调整已经确认的成果、或一轮可描述的修改完成时，先核对编辑器内手调内容已保存到磁盘，再在当前个人主干保存本次相关文件。用创作者熟悉的名称写存档说明。Agent 将编译、PIE 自动化断言和截图记为开发验证，并交付玩家可自行启动的版本和操作说明。玩家亲自试玩并反馈时，再将其原话与版本记为玩家反馈。用户明确要求保留并行方案时再建分支。

局部恢复时，先把用户说的对象对应到关卡、材质或代码文件。只选相关文件恢复并检查应保留的位置、参数和引用。两个属性在同一个资产内时，从独立恢复副本读取旧值，在当前工程只修改那个属性。整版恢复前说明涉及的目录，确认范围并保住现场。

## Unreal 开发与验收

按任务查阅工程设计和已有实现；复杂或跨系统变更先明确行为、范围和可验证的验收条件。遵循工程现有 OpenSpec 流程；简单修复无需强制创建规格。区分 Runtime 与 Editor 模块，保留现有资产、插件、手调值与版本管理归属。

操作 Editor 前确认工程和实例；重启或关闭前核实 PIE 与未保存内容，不能安全确认时停下。资产改动后保存并复查引用和目标值。编译、自动化测试、实际 PIE、视觉截图和性能采样是不同证据，只报告实际完成的验证及缺口。交接记录决定、失败尝试、证据和下一步，不写入凭据或私有机器配置。
# UE 操作入口

Agent 通过本工程配置的 UEEditor MCP stdio 通道发现并调用命名动作；旧 CLI 仅是同一通道的客户端别名。动作缺失或不可用时报告缺口，不直接启动编辑器或脚本绕过。先保存创作者工作，再操作持久化资产；Git、环境和 Memory 保持各自入口。
