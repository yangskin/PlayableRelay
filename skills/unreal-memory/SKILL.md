---
name: unreal-memory
description: Recover a project task, save a verified decision or checkpoint, and hand off evidence through the project's Memory MCP.
---

# Task memory

Follow AGENTS.md on every development request. Use the project runtime's task-begin or task-resume to check both MCP services and read prior decisions. Pass the project-safe request and its exact motivating words as user_goal and creator_reason. Use JSON null when the creator supplied no reason. Check the echoed quote before edits. A read-only task-resume can omit the field. On a named continuation pass query. Cross-task reads use the context token without the new task ID. Pause edits if Memory fails, explain the specific setup or approval step and retry after resolution. After every completed change, including documentation and work left for review, use task-finish and require independent verification. For a supplied reason, also require creator_reason_verified=true. When explaining past work, recover the specific recorded reason for each decision. The commands implement the protocol below. Do not write twice.

Start with the current project's `project-memory-mcp`. Read its advertised tool schemas. Call `memory_read` with `operation: task_context` and the creator's goal. Keep the returned `task_id` and `context_token` together for this task. Read the relevant records before making changes.

Write a durable project decision when its outcome has been verified. Pass the returned token and task ID to `memory_write` with `operation: record`, `scope: project_shared`, `record_kind: decision`, `distill: false` and `content_markdown`. Record what changed, why, the project-relative evidence, and any remaining uncertainty. Preserve the creator’s words for stated reasons and approvals. Use `operation: checkpoint` and the phase from the live schema for interrupted work.

Check the response's `ok`, ID and path. Read the decision through a fresh connection with its path and record ID. Follow the returned page cursors and verify the ID, complete body digest and quoted reason. Before retrying a write whose outcome is uncertain, look for the existing record. Include the relevant shared journal changes in the same project commit as the work. Personal notes and machine-specific configuration stay local.

The local workflow uses a stable device-user identity and runs with LLM features disabled by default. For explicitly configured remote coordination, use `memory_task_sync` with an active Memory Hub and its returned version and assignment epoch. Treat Hub board messages as advisory. Continue local work when the Hub is unavailable and preserve the reported error.
