# 工程任务记忆

PlayableRelay 使用工程配置的 Memory MCP 保存本地记录；未连接远端时不启动或假装任务 Hub。通过 `memory_write` 的 `record` 和 `checkpoint` 保存已确认的决定、尝试、证据及下一步，用 `memory_read` 的 `task_context`、`search_records` 和 `get` 读回。正文是原生结构化记忆，不是 Hub 任务状态。已有 `.playablerelay/memory/` 交接可通过 `relay.cmd handoff` 读取；迁移时保留旧记录，将确认的内容按原生记录写入并读回，注明来源，不删除旧文件。

`tools/task_memory.py` 提供原生 MCP 透传：

dev46 在 task-begin 和 task-resume 支持显式 mode。开发用 develop，回顾用 task-resume 的 recall。开发时如有用户提供的项目理由，在 user_goal 和 creator_reason 中保留原话，无理由可用 null。旧请求省略 mode 时仍按原协议处理，task-begin 必须声明 creator_reason，task-resume 省略理由字段保持只读。独立读回决定后才可确认记录和所附理由。历史原文不变。

多步骤开发用 [SDD](../skills/unreal-sdd/SKILL.md) 在绑定的 tasks.md 中记录可玩目标。新清单用 `<!-- relay:plan -->` 开头，用 `<!-- /relay:plan -->` 结束。单个旧版带简报摘要的区块仍可接续。任务从一开始就绑定工程，缺少简报、变更简报或换会话不影响接续。设计只提醒，收到开发或变更请求后直接执行。旧运行时没有绑定工程的句柄，用 develop 模式的 task-resume 重新取得。手工计划、在线任务和异常格式按需查看原件。小修无需创建清单。

dev48 将用户原话、阶段证据和交付分开。开发时以简短 user_goal 描述任务，把本轮尚未记录的安全原话放入 user_prompts 字符串数组。用户消息单独保存在当前工程忽略同步的 `.playablerelay/mcp/request-log/`。只保留客户端实际传入的内容，敏感信息应在提交前省略。默认不回灌原话。task-resume 开发精简视图默认带一条最近记录，查询或回顾时再展开。

用 task-record 记录阶段成果，参数为 handle、paths、reason、evidence、remaining，确认 recordVerified、id 和所需的 creator_reason_verified。一个 handle 可以继续记录多次，内容相同的重试复用原决定。目标确实达成才带当前 plan.outcomeId。CLI 验证工程绑定、任务表和记录，勾选一个目标并附证据 ID，返回下一项。遇到 check-plan 时读取实际任务表再核对，不重复提交成功的决定。自定义表和在线任务需按工程自身流程维护。旧版 task-finish 的 verified 只说明记录已读回。task-checkpoint 仅用于真实中断。task_phase 使用内置阶段名，如 `implementation`。不要把自由文本写入该字段。

从 Memory MCP 0.5.13 起，按写入或检索回执的路径和 ID 调用 `memory_read(operation="get", path=..., record_id=...)`。按 `next_line` 和 `next_column` 续读，最后一页的 `next_line` 为 null。任务工具校验每页 ID、完整正文的 UTF-8 SHA-256 和原始决定。新会话只忽略已由工程初始化独立验证过的自检 ID 和正文，普通任务中引用或复制自检文字的记录仍可恢复。

```powershell
python tools/task_memory.py --project '<工程.uproject>' --tool memory_read --args-file '<UTF-8 JSON 文件>'
```

工具接受 `memory_read`、`memory_write` 和 `memory_task_sync`，成功的 stdout 是上游 JSON；上游 `ok=false` 时原样返回且退出 1。客户端本身出错返回 `task_memory_client_error`。可在一次进程中复用服务：

```python
from task_memory import connect
async with connect(project) as invoke:
    context = await invoke('memory_read', {'operation': 'task_context', 'user_goal': '继续任务'})
    # 按上游 schema 使用返回的 context_token 写记录，再读取核对。
```

`memory_task_sync` 通过远端 Hub 读取任务板、创建及分派任务和同步结果。默认未启用 Hub 的 `project_shared` 同步时，这些请求返回 `task_hub_required`。`outbox` 和 `outbox_dismiss` 可在本机查看队列和处理失败项。配置真实 Hub 后，保留上游返回的版本、assignment epoch、稳定的 `command_id` 和原始状态，以服务端确认和读回结果验收远端任务。普通记忆记录重试前先按操作标识读回，避免重复写入。

Hub 根据已注册设备的凭据确定操作者。新凭据位于工程的 `MCP/Memory/local/`。初始化会为该目录及旧版 `shared_memory.local.json`、`user_config.local.json`、`llm_config.local.json` 加入 Git 忽略规则。已有工程中已由 Git 跟踪的文件仍沿用原来的管理状态。

默认用户身份在当前 Windows 用户的 `%LOCALAPPDATA%/PlayableRelay/memory-user-id.txt` 中生成随机匿名标识，同机新工程和客户端复用；不进入共享工程配置。明确设置 `MEMORY_MCP_USER` 或已有上游本地用户配置时沿用已有身份。新建 Memory 配置默认关闭 LLM 能力和自动整理的 LLM gate，并优先确定性渲染；已有项目配置不覆盖。需要远端或外部模型时由用户自行明确配置和授权。

测试 `tests/task_memory_integration.py` 接收固定上游源码、已安装包目录和 CPython 3.11 路径；它复制到临时工程，验证两进程本地写读、匿名身份、不同任务和用户，以及无 Hub 的原生错误。联网任务权威能力只能在用户已授权并配置的真实远端验证。

维护者可在 Windows PowerShell 中对已取得的固定源码和依赖副本执行：

```powershell
$python = '<CPython 3.11 路径>'
& $python tests/task_memory_integration.py `
  --source '<已验证的 Memory 源目录>' `
  --packages '<工程的 python-packages 目录>' `
  --server-python $python
```

该测试不依赖桌面客户端或外部 LLM，复制测试材料并在临时目录运行；测试结束后清理自己的临时目录。需要验证工程实际配置时，`scripts/dev-mcp.ps1 -Action VerifyMemory -Project <工程.uproject>` 会报告原有 `MEMORY_MCP_DECISION_ROUNDTRIP_OK` 与任务上下文、记录、检查点及新进程读回的 `MEMORY_MCP_TASK_READY`。这些标记仅证明本地原生记忆可用，不证明远端 Hub 已连接。

固定版 Memory 源码 `servers/memory_server/memory_task_sync.py` 将未启用项目共享同步报告为 `task_hub_required`；启用但连接资料不全报告 `hub_not_ready`。已启用且请求失败可返回 `task_authority_unavailable`、`retryable=true`，调用方应保留原始结果。只有此前已确认同一个 Hub 支持任务命令，且 `report` 或 `submit` 遇到可重试传输失败时，才可能进入 outbox，返回 `status=queued`、`authoritative=false`；这不是远端接受。`create` 等其他命令不能借用该离线排队语义。连接及用户 ID 配置规则在同一版本的 `memory_config.py`、`memory_sync_config.py` 和 `memory_events.py` 中。实际错误、字段和可恢复条件以上游返回为准。

调用本地 CLI 时，项目配置或 MCP 连接故障输出 `task_memory_client_error`、`message`、`retryable` 和 `recovery`；检查项目 MCP 配置与本地运行时后再按原请求续试。该错误不表示 Hub 已拒绝或已接收任何任务。

SOP 正式入口回归使用相同源码和依赖路径：

```powershell
& $python tests/sop_integration.py --source '<已验证的 Memory 源目录>' --packages '<工程的 python-packages 目录>'
```

测试在全新临时 Git 工程中运行 `relay.cmd sop-validate`、`sop-run` 和 `sop-status`，使用独立的 Memory 服务进程，无需 UE 或 LLM；其中不可达服务检查仅访问本机回环和一次性测试凭据。它检查跨进程续跑、失败记录、游戏版本变更和证据损坏，结束后清理自己的工程。

跨设备复核时先同步已提交的 `memory-bank/` 中项目共享记录和运行所需工程；个人 journal 不应强行加入共享版本库，再为新克隆配置自己的本地 Memory MCP；不要复制旧机器 `.ai-memory/` 索引或设备私有凭据。运行 `sop-status` 前还要按交接记录传入并校验对应 `Saved/PlayableRelay/SopRuns/` 证据；缺失或哈希不符不得当作完成。集成测试在全新 clone 上先检查缺证据，再复制隔离测试证据并复查，结果以上游索引实际读回为准。

## 真实 Hub 协议的隔离验证

固定上游 [Memory 版本归档](https://github.com/yangskin/Memory/tree/3ad75fc540f6237fc1d4bb37096eb6848555c807)的 `memory_hub/` 包含独立服务端；PlayableRelay 装入工程的精简 MCP 来源只包含客户端，不会自动部署该服务。上游 [Hub 说明](https://github.com/yangskin/Memory/blob/3ad75fc540f6237fc1d4bb37096eb6848555c807/memory_hub/README.md)给出 PostgreSQL、设备注册和 Token 要求。任务状态由 Hub 的 Task Graph 权威维护，设备凭据必须具有 `events:write` 和 `context:read`，设备绑定及版本、assignment epoch 和 command ID 按服务端协议检查。实际团队部署需用户自行指定和授权远端服务及凭据；本地 SOP 无需 Hub。

维护者可手动触发 `.github/workflows/memory-hub-integration.yml`。该专用作业在临时容器中使用独立 PostgreSQL 16 服务，不映射数据库端口；校验固定源归档 SHA-256 后启动原版 Hub API，仅监听作业容器的回环 HTTPS，使用临时证书和一次性测试凭据。测试不启动 Hub worker、不调用 LLM；原生 MCP 分别在两个进程中执行 create、幂等重试、assign、claim、task、sync 和 history，并检查服务端权威响应。测试证书只对临时子进程生效，不修改宿主信任。该作业不接入团队 Hub，不发布任何服务，也不证明实际团队远端部署或跨设备网络已配置。

作业和 `tests/task_memory_hub_integration.py` 只接受专用临时数据库标识；没有相应容器和 PostgreSQL 的开发机不要将其指向现有数据库。单独的 Memory MCP 本地测试与本服务协议测试互相独立；一方通过不代表另一方也已运行。

2026-12-02 的 [隔离服务协议回归](https://github.com/yangskin/PlayableRelay/actions/runs/46828207240/job/143278463361)已通过：单台云端临时 runner 中，独立原版 Hub 使用临时 PostgreSQL 与回环 HTTPS，同一测试设备身份的两个 MCP 进程完成任务命令和后续读取。该结果只证明这次隔离环境中的真实服务协议；它不会配置或验证任何团队 Hub，也不改变本地 SOP 无需 Hub 的条件。
