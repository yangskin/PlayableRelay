---
name: unreal-editor
description: Verify the live editor, open a map, inspect an instance or run PIE.
---

# unreal-editor

Use `mcp-status` with `{"check_editor":true,"inspect":{"kind":"level"}}` for the map and PID. If offline use `project.open_editor` and recheck. Match the project and both editor PIDs. Build, test and entry checks handle PIE and saving. `project.play` leaves PIE open. Plain `project.capture_gameplay` requires stopped PIE. Inspect live state before ending your own session. Preserve other sessions.

Start with `project.native_status`, compare its PID to the live editor and check missingFab. Search with a query such as `{"query":"CompileBlueprint"}` and page through results with offset and limit. Inspect the exact tool with `{"tool":"BlueprintToolsets.BlueprintToolset.CompileBlueprint"}`. Send tool, arguments and matching access to `project.native_call`. Check the provider, nativeResult and editor state after execution. For Fab use [unreal-fab](../unreal-fab/SKILL.md).

Search by result and synonyms even for legacy aliases. Combine native operations. Use `ue_actions_search` and `ue_actions_schema` for an identified gap only. Distinguish missing capabilities, disabled plugins and denied access. Never replay failed, denied or uncertain attempts through another provider.

Use `project.development_status` for entry or process problems, `project.check_game_start` for a fresh PIE map, mode and player check, and `project.close_editor` with the bound PID to save and close. See [levels](references/levels.md) and [diagnostics](references/diagnostics.md).
