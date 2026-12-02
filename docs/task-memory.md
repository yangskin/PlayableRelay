# 工程任务记忆

PlayableRelay 使用工程配置的 Memory MCP 保存本地记录；未连接远端时不启动或假装任务 Hub。通过 `memory_write` 的 `record` 和 `checkpoint` 保存已确认的决定、尝试、证据及下一步，用 `memory_read` 的 `task_context`、`search_records` 和 `get` 读回。正文是原生结构化记忆，不是 Hub 任务状态。已有 `.playablerelay/memory/` 交接可通过 `relay.cmd handoff` 读取；迁移时保留旧记录，将确认的内容按原生记录写入并读回，注明来源，不删除旧文件。

`tools/task_memory.py` 提供原生 MCP 透传：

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
