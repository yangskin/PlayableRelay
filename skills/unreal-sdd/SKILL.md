---
name: unreal-sdd
description: Explore requirements, maintain design briefs, implement accepted changes and archive verified work under the project’s SDD conventions.
---

# unreal-sdd

For an OpenSpec project, explore the request, propose a change with acceptance scenarios, update it when decisions change, then apply the accepted tasks. At delivery attach the implementation and evidence, synchronize approved specification changes, and archive the verified change. Use the workspace's own artifact names and conventions.

Read the creator-selected SDD space and the corresponding project rules. Keep exploration read-only when the creator asks to think. For a first implementation, review the confirmed one-page brief and the creator’s instruction to begin. For a later change, record the behavior, scope, acceptance scenarios and affected systems. Keep small fixes proportional.

For a multi-step first game, reuse the bound tasks.md before coding. List a few playable outcomes including final verification. No new approval for the same scope. In the scaffold wrap those lines between `<!-- relay:plan FULL_SHA256 -->` (substitute briefSha256) and `<!-- /relay:plan -->`. Use `- [ ]`, mark proven items `- [x]`, keep evidence beside them. Add a `Blocked:` line only while blocked. Preserve other sections and custom workflows.

Resume the first open outcome using current files. Check remaining work against the request even when all boxes are checked. Read the actual board for online, custom or unmatched plans. Skip this structure for small edits.

Use the project’s existing OpenSpec layout when present. Inspect the installed CLI help before using its commands. With a file-based workflow, maintain the agreed documents directly. An online space requires an actual write and readback. Record decisions, completed tasks, evidence and open questions before archiving a change.
