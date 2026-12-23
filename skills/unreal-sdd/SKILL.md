---
name: unreal-sdd
description: Explore requirements, maintain design briefs, implement accepted changes and archive verified work under the project’s SDD conventions.
---

# unreal-sdd

For an OpenSpec project, explore the request, propose a change with acceptance scenarios, update it when decisions change, then apply the accepted tasks. At delivery attach the implementation and evidence, synchronize approved specification changes, and archive the verified change. Use the workspace's own artifact names and conventions.

Read the creator-selected SDD space and the corresponding project rules. Keep exploration read-only when the creator asks to think. For a first implementation, review the confirmed one-page brief and the creator’s instruction to begin. For a later change, record the behavior, scope, acceptance scenarios and affected systems. Keep small fixes proportional.

For a multi-step first game, reuse the bound tasks.md. List a few playable outcomes including delivery inside `<!-- relay:plan FULL_SHA256 -->` (use briefSha256) and `<!-- /relay:plan -->` as `- [ ]` lines. Preserve other sections. No new approval for the same scope. Use Blocked: only while blocked.

Use task-record with the current outcomeId only after evidence proves that item. Check plan.progress and continue the next outcome. If missing or stale, reconcile the actual board. Reopen affected items on regression. Check the original request before delivery. Small edits need no board.

Use the project’s existing OpenSpec layout when present. Inspect the installed CLI help before using its commands. With a file-based workflow, maintain the agreed documents directly. An online space requires an actual write and readback. Record decisions, completed tasks, evidence and open questions before archiving a change.
