## Local preparation

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/prepare.py -- --source D:/Art/StoolJob/model.glb --name Stool --output D:/Art/StoolV1 --max-size 2048
```

Use an absolute Blender executable for $blender. Use one opaque static material with UV0 per bundle. Split multi-material assets first. For FBX supply --textures DIRECTORY for external maps. It also overrides GLB maps. Use suffixes BaseColor, Normal, AO, Roughness, Metallic, ORM or MRO. Individual channels override packed channels. ORM means occlusion, roughness, metallic in RGB. MRO reverses red and blue. Review source maps in asset.json. Absent maps can yield flat defaults. Inspect normal orientation and use --normal directx for DirectX input. OpenGL input is converted by default. Set --scale to adjust dimensions and --max-faces to reject over-budget geometry. Inspect the FBX, material channels and manifest SHA-256 before import.

## Bound project actions

Read each schema through the project's UEEditor MCP. These saved-asset operations require a closed project editor. Preserve edits first. Call `project.assetcustoms_import` with the absolute manifest path, manifest_sha256 and a new destination folder ending in the same asset name, such as /Game/Art/Stool. Review returned targets and triangle count. Repeat those parameters with apply=true for the requested creation. Existing folders are protected. For replacement see [reimport](../../unreal-asset-reimport/SKILL.md). Inspect the saved mesh, material and texture paths. Use editor.render_asset_preview in the bound editor for separate appearance evidence.

Call `project.assetcustoms_export` with asset=/Game/Art/Stool/SM_Stool. Read the receipt for the fresh FBX, slots, material paths, direct Material 2D textures in TGA and file hashes. Material instances retain their reference in the slot report. Shader networks and instance overrides are outside FBX. For round trips use --textures with the export folder and --normal directx. Compare dimensions, triangles and all three normalized PNG hashes.

Early previews can be blank or gray during compilation. Repeat the render in the same verified editor session a few times, several seconds apart. Inspect the final image against the source. If color is still missing, check the assigned slot and exported maps, then use material.get_summary with the loaded material's exact short name to inspect the graph.
