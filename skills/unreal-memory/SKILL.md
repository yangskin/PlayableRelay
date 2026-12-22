---
name: unreal-memory
description: Recover decisions, resolve task failures or resume a project handoff.
---

# Task memory

Use AGENTS.md. For recall use task-resume with mode recall and optional query. For edits resume with mode develop. Keep the same approved plan across handles. Expand truncated decisions with task-read. A finish verifies one decision. For further edits begin a fresh handle without waiting for another request. Save only related shared records.

For a Lisp SOP handoff run `relay.cmd sop-status -Project "<project>" -Name "<id>"`. Check revision, evidence and remaining scope before `sop-run`. For legacy Markdown use `relay.cmd handoff -Project "<project>" -Name "<task>"`. Verify manually tuned values.

For failed approvals, older runtimes with direct MCP only, or connected Hub sync, see [protocol and recovery](references/protocol.md). Never bypass a denial or repeat a verified write.
