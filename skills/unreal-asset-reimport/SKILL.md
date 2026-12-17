---
name: unreal-asset-reimport
description: Import or reimport editable 3D assets and animation into Unreal while preserving existing asset references and creator-tuned scene values.
---

# Unreal asset import and reimport

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

First apply [asset naming and management](../unreal-asset-naming/SKILL.md). Check the design, package path and consumers. Preserve the existing asset identity for reimports.

For new single-material static assets, use [AssetCustoms](../unreal-model-generation/SKILL.md) to prepare and verify PBR inputs. Discover `project.assetcustoms_import` for a plan and creation or `project.assetcustoms_export` for saved FBX and texture output. Use the separate reimport workflow below to preserve existing references.

Identify the selected project, source file, target asset and current editor state before changing anything. Keep the editable source alongside its interchange exports, document units, axes, pivot, skeleton and the intended material slots. Check the source license and whether an external generator uploads files or incurs charges before using it. Local Blender and locally generated geometry need neither network upload nor paid services.

For a mesh update, record the asset object path, imported material slots, collision settings and transforms of affected level instances. Make a scoped version-control save after the creator's changes have been saved. Import into an isolated project first when compatibility or axes are uncertain. Reimport the existing target rather than silently creating another asset, then compare the object path, material assignments, collision and instance transforms. If the import changes a creator-owned setting, restore it and verify rather than accepting the overwrite.

The worker preserves simple collision geometry and empty material assignments. For maps with external packages or assets with other saved references it keeps the original mesh slot indices and remaps imported sections. With an interactive editor open, use the current map and save edits to the target mesh before reimport. Live snapshots read the current editor state. Review the operation receipt and the before/after values.

For animation-only changes, retain the existing skeleton and mesh; choose the animation asset and source explicitly, import with mesh creation disabled, then verify the same skeleton and asset reference, length and actual keyed motion. Distinguish a successful import from a visible animation test. Confirm lights, exposure and materials in the intended scene when appearance matters, and record an actual rendered image separately from headless checks.

## Capture a before/after snapshot

Select the saved map, asset packages and actor labels or full paths to inspect. `include_lights` records light actors and intensity. Optional `animation_samples` entries name an animation asset, bone and time in seconds. An unmatched actor or missing asset makes the snapshot fail.

```json
{"map":"/Game/Maps/Example","assets":["/Game/Art/SM_Example"],"actors":["ExampleActor"],"include_lights":true}
```

Read the schema for `project.snapshot_asset_state` on the project's UEEditor MCP. Send the selected `assets`, `map`, `actors`, and optional `animation_samples` or `include_lights`. To resolve a mesh to its saved level instances, send its package in `assets` with `find_mesh_instances=true`. The service allocates a new report for each call and returns its path. Compare the same saved assets and instances before and after reimport. For rendered appearance or playback, use the project's visual capture actions.

## Explicit imported-slot mapping after reimport

A reimport can preserve old slot labels while changing their `imported_material_slot_name` order. Before reimport, save the project and snapshot the asset and every affected component's overrides. Inspect the incoming FBX in an isolated project and obtain the creator's explicit mapping from each incoming imported slot name to its intended existing material and component override. Do not infer semantic equivalence from array order or old slot labels.

Call `project.reimport_static_mesh` with the source FBX, existing mesh package, saved map, and full instance paths from the snapshot. If slot names changed, supply `slot_mapping` from each incoming name to its previous name. Read the returned reference, collision, material and transform checks. Keep the operation log and take a new snapshot of the same saved scene.

In an open editor, the live operation copies geometry onto the selected mesh and saves it. Unreal can mark a referencing Blueprint or map as modified during the update. Inspect the package names in `additionalDirtyPackages` before deciding whether to save other editor changes. Live snapshots include the current `dirty_packages` list.

For rigged assets, use `project.import_skeletal_mesh` to create a mesh and skeleton. Use `project.import_animation` for a new sequence or `project.reimport_animation` for an existing sequence. Send the expected skeleton, mesh, bone and sample time in seconds. Check the pose, duration and references after the import. The operations run in the saved project and report a busy editor session when the project is open. Save creator edits before requesting a safe close through the bound MCP.

## PlayableRelay asset visual actions

Read each action schema on the project's UEEditor MCP. Start a static mesh import with `editor.import_static_mesh` and poll `editor.get_asset_import_status` with the returned operation ID. Check the triangle count and render a preview with `editor.render_asset_preview`. To apply a custom PNG, use `editor.set_asset_thumbnail`, then `editor.export_asset_thumbnail`. Verify persistence by reopening the project and comparing the two exported images. Import replaces an existing asset only when explicitly requested. If an action is unavailable, return the action name, installed plugin version and recovery step.
