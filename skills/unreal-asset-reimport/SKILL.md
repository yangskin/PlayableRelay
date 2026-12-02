---
name: unreal-asset-reimport
description: Import or reimport editable 3D assets and animation into Unreal while preserving existing asset references and creator-tuned scene values.
---

# Unreal asset import and reimport

Identify the selected project, source file, target asset and current editor state before changing anything. Keep the editable source alongside its interchange exports, document units, axes, pivot, skeleton and the intended material slots. Check the source license and whether an external generator uploads files or incurs charges before using it. Local Blender and locally generated geometry need neither network upload nor paid services.

For a mesh update, record the asset object path, imported material slots, collision settings and transforms of affected level instances. Make a scoped version-control save after the creator's changes have been saved. Import into an isolated project first when compatibility or axes are uncertain. Reimport the existing target rather than silently creating another asset, then compare the object path, material assignments, collision and instance transforms. If the import changes a creator-owned setting, restore it and verify rather than accepting the overwrite.

For animation-only changes, retain the existing skeleton and mesh; choose the animation asset and source explicitly, import with mesh creation disabled, then verify the same skeleton and asset reference, length and actual keyed motion. Distinguish a successful import from a visible animation test. Confirm lights, exposure and materials in the intended scene when appearance matters, and record an actual rendered image separately from headless checks.

## Capture a before/after snapshot

`scripts/snapshot_assets.py` is an Unreal Editor Python script, not a system Python script. Create a UTF-8 JSON file with an absolute `output` path and the asset paths and actor labels or full paths to inspect. `map` is optional; supplying it loads that map, so use an isolated editor process or save and confirm the current editor state first. `include_lights` records light actors and intensity. Optional `animation_samples` entries name an animation asset, bone and time in seconds. An unmatched actor or missing asset makes the snapshot fail.

```json
{"output":"C:/Temp/asset-before.json","map":"/Game/Maps/Example","assets":["/Game/Art/SM_Example"],"actors":["ExampleActor"],"include_lights":true}
```

Use the project's UEEditor MCP stdio channel to discover the supported snapshot action and its schema. Submit the selected project and this request only through a named action supported by that installation; if no snapshot action exists, report the gap rather than launching an editor script directly. Repeat with a different output path after reimport and compare the same asset and instance fields. A headless snapshot does not prove rendered appearance or playback.

## Explicit imported-slot mapping after reimport

A reimport can preserve old slot labels while changing their `imported_material_slot_name` order. Before reimport, save the project and snapshot the asset and every affected component's overrides. Inspect the incoming FBX in an isolated project and obtain the creator's explicit mapping from each incoming imported slot name to its intended existing material and component override. Do not infer semantic equivalence from array order or old slot labels.

Use a discovered, named UEEditor MCP action that provides equivalent validated slot mapping; the bundled helper documents its mapping invariants but is not a public direct-execution route. Unknown, missing or duplicate imported names must fail before assignment. Restore the saved asset, inspect the source slots, confirm a one-to-one mapping and retry in isolation. After applying an approved mapping, save the asset and affected level, then snapshot and render the same scene. If the named action is unavailable, report the gap and retain the pre-reimport save.

## PlayableRelay asset visual actions

Read each action schema on the project's UEEditor MCP. Start a static mesh import with `editor.import_static_mesh` and poll `editor.get_asset_import_status` with the returned operation ID. Check the triangle count and render a preview with `editor.render_asset_preview`. To apply a custom PNG, use `editor.set_asset_thumbnail`, then `editor.export_asset_thumbnail`. Verify persistence by reopening the project and comparing the two exported images. Import replaces an existing asset only when explicitly requested. If an action is unavailable, return the action name, installed plugin version and recovery step.
