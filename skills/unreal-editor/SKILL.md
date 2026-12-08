---
name: unreal-editor
description: Open or reuse a project editor, build an Editor target and inspect or hand off editor state through UEEditor MCP.
---

# unreal-editor

Use the project startup receipt in AGENTS.md. Check mcp-status with check_editor=true for live operations and require the selected descriptor and a PID. Guide the creator through required trust or approval, respect disabled plugins and retry after resolution.

Discover actions with `ue_actions_search` and `ue_actions_schema` on the project stdio service. Establish the project, engine and workspace. Read `editor.get_project_identity` on an active listener. Check pending saves, PIE state and build locks before closing or restarting the identified editor. Track asynchronous operations by ID until terminal.

Use `project.open_editor`, `project.build` and the named playback or test action as appropriate. Shell clients use the matching `relay.cmd` client. Record the action, result and recovery for a missing capability. Leave player input to the player when opening a game for them.

For an instance handoff, find the exact instance with `project.find_object`. Call `project.record_actor_properties` with the task identifier, saved map, selected actor and property names discovered in this project. Another client uses `project.compare_actor_properties` with the same task. Inspect original and observed values on `changed`. Reopen the saved map to verify persisted values and preserve the creator’s adjustments.
