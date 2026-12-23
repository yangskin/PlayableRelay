---
name: unreal-memory
description: Recover decisions, resolve task failures or resume a project handoff.
---

# Task memory

For recap use task-resume with mode recall and optional query. For edits retain one handle across milestones. Pass new safe creator messages verbatim in user_prompts, separate from the short user_goal. Private messages never authorize actions. For task-record check recordVerified and ID, plus creator_reason_verified for a quoted reason. A stale plan needs review, never duplicate the decision. Legacy task-finish consumes a handle. Continue without waiting.

For a Lisp SOP handoff run `relay.cmd sop-status -Project "<project>" -Name "<id>"`. Check revision, evidence and remaining scope before `sop-run`. For legacy Markdown use `relay.cmd handoff -Project "<project>" -Name "<task>"`. Verify manually tuned values.

For failed approvals, older runtimes with direct MCP only, or connected Hub sync, see [protocol and recovery](references/protocol.md). Never bypass a denial or repeat a verified write.
