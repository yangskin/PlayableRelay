# Direct Memory and Hub

Start with the current project's `project-memory-mcp`. Read its advertised tool schemas. Call `memory_read` with `operation: task_context` and the creator's goal. For task_context, keep the returned `task_id` and `context_token` together for this task. Read the relevant records before making changes.

Write a durable project decision when its outcome has been verified. Pass the returned token and task ID to `memory_write` with `operation: record`, `scope: project_shared`, `record_kind: decision`, `distill: false` and `content_markdown`. Record what changed, why, the project-relative evidence, and any remaining uncertainty. Preserve the creator’s words for stated reasons and approvals. Use `operation: checkpoint` and the phase from the live schema for interrupted work.

For `memory_write(operation="record", ...)`, read the record back independently. Check the response's `ok`, ID and path. Read the decision through a fresh connection with its path and record ID. Follow the returned page cursors and verify the ID, complete body digest and quoted reason. Before retrying a write whose outcome is uncertain, look for the existing record. Include the relevant shared journal changes in the same project commit as the work. Personal notes and machine-specific configuration stay local.

The local workflow uses a stable device-user identity and runs with LLM features disabled by default. For explicitly configured remote coordination, use `memory_task_sync` with an active Memory Hub and its returned version and assignment epoch. Treat Hub board messages as advisory. Continue local work when the Hub is unavailable and preserve the reported error.

## Client trust and recovery

On a failed check, explain the specific failing service, cause and next step in the creator's language. Check local dependencies and project binding first. For a client approval prompt guide the creator to review only project-memory-mcp and ue-editor-mcp for this trusted folder. In Codex Local or Claude Code check /mcp and project trust. In WorkBuddy use the actual connector approval card if shown or authorize the project command when requested. Never override a denial, enable global access or claim native registration from a stdio receipt. Retry the failed check after approval. If the runtime is absent or old, review the project upgrade plan and preserve custom configurations.
