# PlayableRelay 开发指南

当前开发、项目创建和引擎验收基线为 UE 5.9。新手从 `skills/playablerelay-init/scripts/initialize.ps1` 的 `plan-project`、`provision-project`、`verify-project` 三个入口开始；仅环境初始化继续使用 `agent-setup`。维护代码时保持调用参数、JSON 状态与 `docs/project-api.md` 一致。测试时使用独立工程与 SDD 空间。

所有 UE 工程操作通过该工程配置的 UEEditor MCP stdio 通道发现 schema 并调用命名动作；旧 CLI 入口只能作为该通道的客户端别名。动作缺失或不可用时报告缺口，不通过直接启动编辑器或执行脚本绕过。第一阶段的 Git、离线环境和 Memory 仍使用各自入口。迁移中的能力须以实际 MCP 联调结果为准。

这个仓库交付可解压运行的 Windows 部署包。第一阶段验收本地 Git/LFS 和引擎之外的开发环境，核心入口能在没有 UE 的机器上运行。创作者工程里的协作规则来自 `seed/AGENTS.md`。第一次接手时先读 [使用说明](README.md) 和 [阶段一验收记录](docs/phase-one.md)。

- `relay.cmd` 调用 Windows PowerShell 5.1。保持解压入口在尚未安装 Git、Python、uv 的机器上也能报告缺项。通过参数和工程关联解析引擎。
- `scripts/deploy.ps1` 管理动作顺序。引擎接入、版本管理、包校验和更新逻辑分别在 `engine.ps1`、`history.ps1`、`package.ps1`。发布入口和 Skill 中的命令应一起更新。
- 调整种子内容时更新 `seed-files.txt`。地图由 Git LFS 管理，打包前取回本体。保持用户工程的规则、资产、插件和版本控制归属；在临时目录构造验收样例。
- 使用 `uv run --locked python tools/package.py` 构建发布包。环境改动用待发布 ZIP 运行 `tests/environment.ps1`，独立验证本地存档与 C++ 探针。部署或版本管理改动运行 `tests/history.ps1` 与包回归。引擎联调使用 `tests/acceptance.ps1`。以实际运行的报告、提交和截图记录结果。
- 新人安装、编辑器编译、实际进入 PIE、材质画面各有独立证据。发布版本以包中清单为准。用户机器、私有工程路径和专用服务配置留在本地。
- Agent 负责自动化功能验收，交付可玩版本、启动入口与按键。试玩由玩家亲自操作，玩家主动提供的反馈按原意关联到对应版本。
- 首次装机的交付物是 `dist/skills/playablerelay-init-<版本>.zip`。测试已解压的独立 Skill 时，将工作目录放到仓库之外，覆盖无系统 uv/Python 的启动、缺项静默安装、Gitea 本机私有仓库的 Git/LFS 推送与重新克隆。系统级组件沿用 Windows 标准授权。
- 远端验收使用 [运维 Skill](skills/playablerelay-remote-deploy/SKILL.md) 和[部署 SOP](skills/playablerelay-remote-deploy/references/deployment-sop.md)。每个真实远端故障记录到 [实测台账](skills/playablerelay-remote-deploy/references/remote-incidents.md)，保留首次失败和复验结果。`uv run --locked python tools/package_remote_skill.py` 将对应的初始化 ZIP、SOP 和验收脚本一起交付。
- 第二阶段的工程约定放在 `seed/Design/`。查询已保存的关卡对象从 `relay.cmd find-object` 进入。改动对象命名或查询时，用 `tests/object_lookup.ps1 -Archive <待发布 ZIP>` 在独立 UE 工程检查中文别名、多候选、找不到对象、按实例路径复查和工程文件状态。
- 工程内按任务交接从 `relay.cmd handoff` 进入。用 `tests/handoff.ps1 -Archive <待发布 ZIP>` 检查并发和跨克隆接续；要复查手调值，追加 `-TunedFixture <acceptance.ps1 生成的 Restored Game> -EngineRoot <UE 目录>`，测试会在两个新克隆中读取关卡。
- 新建工程的任务记录、检查点和 Lisp SOP 使用项目 Memory MCP，默认配置本机用户标识并关闭 LLM。变更后用 `tests/task_memory_integration.py` 和 `tests/sop_integration.py` 验证独立进程的读写、续跑与失败恢复。远端任务同步单独验收，需要已连接的 Memory Hub。[任务记忆](docs/task-memory.md) · [Lisp SOP](docs/lisp-sop.md)
- 吊桥案例的新增文件要列入 `examples/drawbridge/files.txt`。网页键盘试玩、UE 视口试玩、Blender 源与 UE 重导入分别验收。Windows 试玩包从工程的已提交版本构建，记录 ZIP 摘要、版本和实际运行结果。[开发工作流](docs/unreal-workflows.md)
