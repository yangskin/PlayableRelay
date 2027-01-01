# Direct Memory and Hub

For direct access only, start with the current project's `project-memory-mcp`. Inspect the schema. Call `memory_read` with `operation: task_context` and the project-safe goal. Keep `task_id` and `context_token` together. Read relevant records before edits.

The project CLI handles the protocol. For a milestone send task-record with handle, paths, reason, evidence and remaining (strings), plus outcomeId only for an evidenced current item. Keep the handle for the next item. Include new project-safe messages in user_prompts as a private list. On interruption use task-checkpoint with handle and task_phase. Choose exploration, plan_confirmed, implementation, test_failed, test_passed, stable_pattern_found or task_done. Keep free-text context in remaining. A draft or changed brief requires no checkpoint.

For direct MCP only, write a verified project decision via `memory_write` with `operation: record`, `scope: project_shared`, `record_kind: decision`, `distill: false` and `content_markdown`. Include the reason, project-relative paths, evidence and gaps. Use `operation: checkpoint` only for interrupted work.

For `memory_write(operation="record", ...)`, read the record back independently. Check the response's `ok`, ID and path. Read the decision through a fresh connection with its path and record ID. Follow the returned page cursors and verify the ID, complete body digest and quoted reason. Before retrying a write whose outcome is uncertain, look for the existing record. Include the relevant shared journal changes in the same project commit as the work. Personal notes and machine-specific configuration stay local.

The local workflow uses a stable device-user identity and runs with LLM features disabled by default. For explicitly configured remote coordination, use `memory_task_sync` with an active Memory Hub and its returned version and assignment epoch. Treat Hub board messages as advisory. Continue local work when the Hub is unavailable and preserve the reported error.

## Client trust and recovery

On a failed check, explain the specific failing service, cause and next step in the creator's language. Check local dependencies and project binding first. For a client approval prompt guide the creator to review only project-memory-mcp and ue-editor-mcp for this trusted folder. In Codex Local or Claude Code check /mcp and project trust. In WorkBuddy use the actual connector approval card if shown or authorize the project command when requested. Never override a denial, enable global access or claim native registration from a stdio receipt. Retry the failed check after approval. If the runtime is absent or old, review the project upgrade plan and preserve custom configurations.
