---
name: unreal-asset-reimport
description: Import, export or reimport meshes and animation while preserving references and tuning.
---

# Unreal asset import and reimport

Before import follow [asset management](../unreal-asset-naming/SKILL.md) and [editor access](../unreal-editor/SKILL.md). For a new single-material static asset see [model preparation](../unreal-model-generation/SKILL.md). Inspect the schema for `project.assetcustoms_export` only for missing native export capabilities.

Identify the selected project, source file, target asset and current editor state before changing anything. Keep the editable source alongside its interchange exports, document units, axes, pivot, skeleton and the intended material slots. Check the source license and whether an external generator uploads files or incurs charges before using it. Local Blender and locally generated geometry need neither network upload nor paid services.

For mesh changes first save the creator's work and a scoped recovery point. Take a [state snapshot](references/snapshot.md) of the target, map and affected instances. Isolate uncertain axes or compatibility in a test project. Reimport in place. Compare object path, slots, section mapping, collision, references and transforms before and after reload. Stop on unexpected differences. For changed indices, rigged meshes or external packages see [slot mapping](references/slots.md).

For animation-only changes, retain the existing skeleton and mesh. Choose the animation asset and source explicitly, import with mesh creation disabled, then verify the same skeleton and asset reference, length and actual keyed motion. Distinguish a successful import from a visible animation test. Confirm lights, exposure and materials in the intended scene when appearance matters, and record an actual rendered image separately from headless checks.

For thumbnails and scene evidence use [visual actions](references/visuals.md).
