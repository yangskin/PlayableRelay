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

In Windows PowerShell, point `UNREAL_ASSET_SNAPSHOT_CONFIG` at this file and invoke `UnrealEditor-Cmd.exe "<Project.uproject>" -run=pythonscript "-script=<Skill目录>/scripts/snapshot_assets.py" -unattended -nop4 -nullrhi`. Inspect the output JSON `status` as well as the process exit code. Repeat with a different output path after reimport and compare the same asset and instance fields. This headless snapshot does not prove rendered appearance or playback.
