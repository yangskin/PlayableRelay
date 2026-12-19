---
name: unreal-editor
description: Open or reuse a project editor, build an Editor target and inspect or hand off editor state through UEEditor MCP.
---

# unreal-editor

## Start with an empty level

Keep a new workspace empty until the creator requests content. A blank PIE viewport is expected. Never add a floor, sky, lights, player start, controller, HUD, input bindings or gameplay just to demonstrate readiness. Do not clear an existing level to make it match a new workspace.

When asked for a level, respect the requested UE **File > New Level** preset or build only the requested content in a new map. Verify the actual presets available in the installed engine. Search for the intended result and inspect the live schema first. A bare `CreateLevel` creates an empty level, with optional World Partition. It cannot select a populated template. If no native tool can apply the selected preset, report the missing capability and identify the preset in the New Level dialog for the creator. Preserve existing maps and unsaved edits. Change the startup or game default only when requested. Reopen and verify the saved result.

Use the project startup receipt in AGENTS.md. Check mcp-status with check_editor=true for live operations and require the selected descriptor and a PID. Guide the creator through required trust or approval, respect disabled plugins and retry after resolution.

Establish the project, engine and workspace through the project stdio service. Inspect each named action with `ue_actions_schema` before `ue_actions_run`. Read `editor.get_project_identity` on an active listener. Check pending saves, PIE state and build locks before closing or restarting the identified editor. Track asynchronous operations by ID until terminal.

Use `project.open_editor`, `project.build` and the named playback or test action as appropriate. Shell clients use the matching `relay.cmd` client. Record the action, result and recovery for a missing capability. Leave player input to the player when opening a game for them.

## Choose the provider

Use Epic Unreal MCP first through the project-bound stdio channel. After verifying the live editor, search `project.native_search`, inspect `project.native_schema` and invoke `project.native_call`. Use UEEditorMCP extensions only for missing capabilities. Never retry a failed, denied or uncertain operation through another provider.

Start with `project.native_status`, compare its PID to the live editor and check missingFab. Search with a query such as `{"query":"CompileBlueprint"}` and page through results with offset and limit. Inspect the exact tool with `{"tool":"BlueprintToolsets.BlueprintToolset.CompileBlueprint"}`. Send tool, arguments and matching access to `project.native_call`. Check the provider, nativeResult and editor state after execution. For Fab use [unreal-fab](../unreal-fab/SKILL.md).

Apply this to every operation, even if an example names a legacy action. Search by intent, try synonyms and inspect the relevant toolset before declaring a gap. For example, for `editor.set_actor_transform`, search for `FindActors` and `SetActorTransform`. Resolve the intended instance, inspect both schemas and use its exact reference. Stop on ambiguous matches. Use native tools for every supported step of a larger task.

Only then use `ue_actions_search` for a specific missing capability. State the gap, inspect the extension schema and use it only for that step. If needed, add a named UEEditorMCP extension for that gap. A name mismatch alone is inconclusive. Report disabled plugins, unavailable services and denied access separately.

For a separate diagnostic catalog, discover `project.discover_editor_tools` through the project stdio binding. Omit `Probe` for discovery only. When the schema supports it, use `Probe=local` to check fixed read operations. Use `Probe=fab-public` only for an authorized online test of public Fab listings and sellers. Check the individual results in `probes`. A listing match does not establish ownership, licensing or successful installation. Report missing capabilities without connecting to another editor.

For an instance handoff, find the exact instance with `project.find_object`. Call `project.record_actor_properties` with the task identifier, saved map, selected actor and property names discovered in this project. Another client uses `project.compare_actor_properties` with the same task. Inspect original and observed values on `changed`. Reopen the saved map to verify persisted values and preserve the creator’s adjustments.
