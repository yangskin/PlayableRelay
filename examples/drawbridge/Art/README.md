# Drawbridge art sources and evidence

`Drawbridge_Source.blend` is an editable local Blender 5.2 project with one `Hinge` bone at the origin. The bridge deck is 6 m long along +X and 2 m wide along Y; Z is up. The local hinge rotation axis is Y. The wooden/iron and stone/brass variants are independent meshes in the same file. `source-manifest.json` records the units, axis and action frames.

`Exports/` contains two static GLBs for offline web use, two static FBXs and two skeletal FBXs. `deck-action.fbx` and `deck-action-v2.fbx` contain only the skeleton/action, with middle key angles −60° and −45° respectively. `blender-preview-v1.png` and `blender-preview-v2.png` are Blender renders, not Unreal or PIE screenshots. `blender-validation.json` records the actual source checks and export hashes. Rebuild with Blender and `../Tools/Art/make_bridge.py`, and validate with `../Tools/Art/Test-BridgeBlender.py` in Blender.

The UE asset folder `../Content/Bridge/Art/` uses stable paths `/Game/Bridge/Art/SM_Deck`, `SM_Deck_V1`, `SM_Deck_V2`, `SK_Deck`, `SK_Deck_Skeleton`, and `AN_Deck`, with four material assets. `SM_Deck` is the same reference used in the mesh reimport test; it retains the creator-tuned wood/iron material while the geometry is updated to the second version. Attach the static mesh to a hinge component at relative identity. The separate skeletal asset and animation support testing and animation workflows.

`ue-validation.json` is the independent UE 5.9 headless import/reimport report. It records the same asset path, 240→288 triangles, preserved material, collision mode and instance position, and different sampled hinge poses after an action-only import. It also records a directional light. `ue-snapshot-second-project.json` is the installed Skill's readback from a second blank UE 5.9 project, including persisted materials, skeleton, animation sample, instance and light. These do not establish the appearance of materials in a rendered UE scene or actual PIE playback; retain separate evidence for those checks.

`ue-preview-v1.png` and `ue-preview-v2.png` are actual UE 5.9 editor renders at 1280×720. `ue-visual-comparison.json` records the same actor, location, fixed camera and static light for both; the test switches between the already imported `SM_Deck_V1` and `SM_Deck_V2` references. This is an appearance comparison, not proof of same-reference reimport or PIE. `ue-image-validation.json` records the hashes and sampled pixel differences; `ue-visual-automation.json` records a successful test with four warnings, including two new screenshots without approved golden baselines.

From a deployed example directory, run `Tools/Art/Invoke-BridgeImportCheck.ps1 -EngineRoot <UE directory>` for a cold import and reimport in a newly created temporary project, or `Tools/Art/Invoke-BridgeVisualCheck.ps1 -EngineRoot <UE directory>` for the two-view editor render and image checks. Neither operates on the user's open project. The installed `unreal-asset-reimport` Skill supplies its own general before/after snapshot script.

All shapes, materials and actions here were produced locally; this run uploaded no source data and incurred no external service charges. Online generators are optional: before using one, inspect that service's current upload, licensing, privacy and pricing terms and obtain any required access or approval.

## Local candidate API

The maintainer migration `../Editor/ensure_skeletal_material_usage.py` enables the SkeletalMesh usage flag on the shipped wood and iron base materials. Run it in the selected UE project with `-ExecutePythonScript=<absolute forward-slash script path> -EnablePlugins=PythonScriptPlugin`. It saves only materials whose flag changes. A JSON receipt records before, after, changed, and status under `Saved/PlayableRelay/Reports/material-usage/`, or at `RELAY_MATERIAL_USAGE_REPORT` when set. Failures are recorded and rethrown so the editor exits nonzero. Reopen the project to verify persistence, then recook and inspect the packaged game's warnings and image.

Run `../Tools/Art/New-BridgeCandidate.ps1` with a new `-OutputDirectory` for each candidate. It refuses an existing destination and preserves any partial result for inspection. Three explicit actions are supported:

- `-Action placeholder -BlenderExe <blender.exe>` produces a simple editable box proxy and interchange exports.
- `-Action existing -ExistingDirectory <candidate-directory>` copies a complete existing source and its known exports without editing them.
- `-Action generated -BlenderExe <blender.exe> -Brief "深色木桥"` builds new editable procedural geometry and selects a color from supported descriptors: 木/wood, 石/stone, 灰/gray, 金/gold, 暖/warm, 深/dark. Unsupported descriptions fail; this is a deterministic local rule, not an AI interpretation of arbitrary prose. Alternatively pass `-ReferenceImage <local PNG or JPEG>` to sample image colors and apply the average to the first variant. The image influences color only; it is not reconstructed into geometry. A supplied image takes precedence over the brief.

For example, from the repository root in Windows PowerShell:

```powershell
.\examples\drawbridge\Tools\Art\New-BridgeCandidate.ps1 -Action generated `
  -BlenderExe 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' `
  -Brief '深色木桥' -OutputDirectory 'C:\Temp\bridge-candidate-01'
```

Each result contains an editable `.blend`, exports, `source-manifest.json`, and `candidate-result.json` with SHA-256. Generated/placeholder candidates retain `candidate-input.local.json` containing the local prompt or reference path; treat it as local working data. Failed generation returns nonzero and retains its separate directory. The API never connects to a service and does not modify an existing Unreal asset. `candidate-validation.json` records the actual local four-case test; its generated candidates were temporary fixtures, not shipped assets.
