---
name: unreal-sdd
description: Explore requirements, maintain design briefs, implement requested changes and archive verified work under the project’s SDD conventions.
---

# unreal-sdd

For an OpenSpec project, explore the request, propose a change with acceptance scenarios, update it when decisions change, then apply the requested tasks. At delivery attach the implementation and evidence, synchronize the requested specification changes, and archive the verified change. Use the workspace's own artifact names and conventions.

Use the bound SDD space and project rules. Keep discussion and review requests read-only. For implementation, state assumptions briefly and continue immediately. Design notes, proposals and changes are reminders only. Incorporate mid-task requests directly, preserving unaffected progress. Record behavior, scope, acceptance scenarios and affected systems. Keep small fixes proportional.

For multi-step work, reuse the bound tasks.md. List playable outcomes including delivery inside `<!-- relay:plan -->` and `<!-- /relay:plan -->` as `- [ ]` lines. An existing `<!-- relay:plan FULL_SHA256 -->` marker also works across brief revisions. Keep one block and preserve other sections. If one item is blocked, note the dependency and advance independent tasks. Put a runnable item first before refreshing the plan. Clear Blocked: when resolved.

Use task-record with the current outcomeId only after evidence proves that item. Check plan.progress and continue the next outcome. For untracked or stale plans, reconcile the actual board and refresh with task-resume in develop mode. Never repeat a verified write to fix the board. Reopen affected items on regression. Check the original request before delivery. Small edits need no board.

Use the project’s existing OpenSpec layout when present. Inspect the installed CLI help before using its commands. With a file-based workflow, maintain the agreed documents directly. An online space requires an actual write and readback. Record decisions, completed tasks, evidence and open questions before archiving a change.
