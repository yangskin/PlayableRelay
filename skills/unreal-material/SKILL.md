---
name: unreal-material
description: Edit Unreal materials and material instances while preserving assigned slots and artist overrides.
---

# unreal-material

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

For a graph change record the output pin, consuming property and referenced texture or function asset path. Inspect type and sampler expectations. Read the compiler diagnostics for the intended feature level. A successful save alone does not establish shader compilation or appearance.

Identify the material, parent, instances, parameter names and consuming mesh or component. Read the original values and determine whether the edit belongs on the parent or an instance. Use the named material actions discovered in the bound project MCP, then check compile and shader diagnostics, save and reopen. Compare the intended surface under the same lighting, exposure and camera, and verify the slot and instance assignments. Record any unavailable action.

For a focused reflected read use `mcp-status` with `{"check_editor":true,"inspect":{"kind":"material","asset":"/Game/Art/MI_Stone.MI_Stone","properties":["Parent"]}}`. Substitute verified names. Check inherited parameters, consumers and pixels separately.
