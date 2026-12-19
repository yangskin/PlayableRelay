---
name: unreal-memory
description: Recover decisions, resolve task failures or resume a project handoff.
---

# Task memory

Use the task commands in AGENTS.md. For a decision or recap use task-resume with query and omit creator_reason to prevent writes. Compact history previews may be incomplete. Read the relevant full records before acting. Include only related shared journal files in a save.

For a Lisp SOP handoff run `relay.cmd sop-status -Project "<project>" -Name "<id>"`. Check revision, evidence and remaining scope before `sop-run`. For legacy Markdown use `relay.cmd handoff -Project "<project>" -Name "<task>"`. Verify manually tuned values.

For failed approvals, older runtimes with direct MCP only, or connected Hub sync, see [protocol and recovery](references/protocol.md). Never bypass a denial or repeat a verified write.
