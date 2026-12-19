---
name: unreal-editor
description: Verify the live editor, open a map, inspect an instance or run PIE.
---

# unreal-editor

Use the exact project and engine. Use `mcp-status` with `{"check_editor":true,"inspect":{"kind":"level"}}` for current map and PID, or omit inspect for identity alone. If no listener exists, discover `project.open_editor` through project stdio, open only the requested project and recheck. Require matching project, editor PID and Epic native PID. Inventory alone proves no connection. Check PIE and unsaved packages before closing, restarting or changing maps. Stop if unknown. Preserve other sessions.

Start with `project.native_status`, compare its PID to the live editor and check missingFab. Search with a query such as `{"query":"CompileBlueprint"}` and page through results with offset and limit. Inspect the exact tool with `{"tool":"BlueprintToolsets.BlueprintToolset.CompileBlueprint"}`. Send tool, arguments and matching access to `project.native_call`. Check the provider, nativeResult and editor state after execution. For Fab use [unreal-fab](../unreal-fab/SKILL.md).

Search by result and synonyms even for legacy aliases. Combine native operations. Use `ue_actions_search` and `ue_actions_schema` for an identified gap only. Distinguish missing capabilities, disabled plugins and denied access. Never replay failed, denied or uncertain attempts through another provider.

For a requested new map use [level choices](references/levels.md). For catalog diagnosis or cross-client property comparison use [probes and handoff](references/diagnostics.md). For target builds use `project.build`. For PIE verify the actual map, player, session and observed result. Record any unsaved changes or unverified steps.
