---
name: unreal-model-generation
description: Model with Blender Lab MCP, generate static meshes with Tencent TokenHub Hy3D or Tripo, convert Web 3D GLB to FBX, organize PBR textures and import or export Unreal assets through AssetCustoms.
---

# Model generation and AssetCustoms

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

Before naming a source or choosing a destination, follow [asset naming and management](../unreal-asset-naming/SKILL.md). Check the design owner and planned package names before generating or importing.

Start with a local source when one exists. Establish the target dimensions, triangle budget, approved source rights, normal convention and destination. Preserve editable originals and use a new output folder per revision. Run commands from this skill directory with Python 3.11+ or PlayableRelay tool Python. Local conversion works without an API key or MCP add-on.

## Blender Lab and WorkBuddy

On Windows x64 check installed Blender versions first. Local conversion was tested with 5.2 LTS and 5.3.0. For optional modeling setup check the [official release list](https://www.blender.org/releases/) against the tested pin. With authorization to install and enable, run `python scripts/blender_mcp.py install`. This downloads the pinned Windows portable 5.3.0 ZIP with SHA-256 verification if absent and installs the [official Blender Lab server and add-on](https://www.blender.org/lab/mcp-server/) under %LOCALAPPDATA%/PlayableRelay/modeling, using Git and uv. Upstream [source and license](https://projects.blender.org/lab/blender_mcp) stay separate. Never silently replace a newer version or the artist's profile.

For WorkBuddy run `python scripts/blender_mcp.py workbuddy` with permission to add the local connector, then reload WorkBuddy. Use its blender-lab stdio entry. Check tool discovery and call get_objects_summary. An SDK test alone does not establish desktop discovery. Each connection has a disposable background scene and a private Blender profile. Save approved editable sources before disconnecting. The local loopback add-on can run arbitrary Python with user permissions. Use only trusted instructions, prefer read-only tools and keep secrets and unrelated projects out of the session. Use an isolated machine for untrusted inputs. The profile is not an OS sandbox. Avoid GUI-only tools in background mode.

If a chat cannot see the tools, check the exact local command and enabled tools in WorkBuddy's connector manager. Start a fresh task in the same project and verify native get_objects_summary and execute_blender_code calls in the task history. Record any scripted stdio fallback separately. For generated artwork, reopen the saved BLEND, check UVs and packed images, and inspect the embedded GLB colors before importing.

## Web modeling and one-pass delivery

For a browser editor use its native self-contained GLB download with textures. In Three.js use [GLTFExporter](https://threejs.org/docs/pages/GLTFExporter.html) from the same release as the editor. Export the chosen static mesh with `await new GLTFExporter().parseAsync(mesh, {binary:true, onlyVisible:true})` and save the ArrayBuffer as a GLB Blob. Use one opaque MeshStandardMaterial, UV0 and baked texture transforms. For a site offering FBX plus textures, extract the authorized download to a dedicated directory and supply --textures. Web access does not grant upload or redistribution rights.

Use the trusted project's managed Python for the pipeline. Its MCP dependencies include native modules built for that interpreter. Verify the configured command points to the expected Python executable before running it.

```powershell
$project = 'D:/Game/RelaySeed.uproject'
$config = Join-Path (Split-Path $project) '.playablerelay/mcp/stdio.json'
$python = (Get-Content -Raw -Encoding UTF8 $config | ConvertFrom-Json).mcpServers.'ue-editor-mcp'.command
$blender = "$env:LOCALAPPDATA/PlayableRelay/modeling/blender-5.3.0-windows-x64/blender.exe"
& $python scripts/pipeline.py --blender $blender --project $project --destination /Game/Art/Stool --work D:/Art/Run1 --source D:/Art/Stool.glb
```

This produces bundle/mesh.fbx, three PNG maps, asset.json and a bound MCP plan. For explicitly authorized new targets add --apply on the initial run. To apply an existing plan use the manifest directly as described below. For cloud generation replace --source and its value with `-- --model hy-3d-3.1 --faces 5000 --prompt "A wooden stool"`. This only previews the request. Put --apply before the separator and --submit after it for an authorized end-to-end run. Use -- --resume with the same work directory for an incomplete cloud job. If model.glb already exists reuse it as --source. Never resubmit to repair a downstream conversion failure.

## Optional online generation

Use the creator's TokenHub account. Check [Hy3D](https://cloud.tencent.com/document/product/1823/137181), [Tripo](https://cloud.tencent.com/document/product/1823/137074) and [current billing](https://cloud.tencent.com/product/tokenhub) before a paid run. Both routes use TOKENHUB_API_KEY in the local process, or a hidden interactive prompt with --ask-key. Never put a key in chat, source control, arguments or receipts. Direct Tripo credentials and Tencent Cloud SecretId/SecretKey are separate products.

```powershell
python scripts/generate.py --model hy-3d-3.1 --faces 5000 --prompt "A wooden stool" --output D:/Art/StoolJob
```

This plans offline. After authorization for cost and any upload, add --submit once. Model choices are hy-3d-3.1, hy-3d-3.0, tripo-3d-3.1, tripo-3d-p1 and tripo-3d-p2. For a single image replace --prompt with --front HTTPS_URL or Hy3D --image LOCAL_FILE. For multiple views add --left, --right or --back HTTPS_URL to --front. Use distinct views of the same object. Hy3D needs 3000 to 1500000 faces, P1 accepts 50 to 20000 and P2 accepts 48 to 50000. Requested face counts are estimates.

With a saved job ID, use `python scripts/generate.py --resume --output D:/Art/StoolJob`. If submission is unconfirmed, inspect provider history before attempting another charge. On HTTP 402 check billing and quota. Downloaded model.glb is a source file. Inspect actual geometry, maps and dimensions before use.

## Local preparation

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/prepare.py -- --source D:/Art/StoolJob/model.glb --name Stool --output D:/Art/StoolV1 --max-size 2048
```

Use an absolute Blender executable for $blender. Use one opaque static material with UV0 per bundle. Split multi-material assets first. For FBX supply --textures DIRECTORY for external maps. It also overrides GLB maps. Use suffixes BaseColor, Normal, AO, Roughness, Metallic, ORM or MRO. Individual channels override packed channels. ORM means occlusion, roughness, metallic in RGB. MRO reverses red and blue. Review source maps in asset.json. Absent maps can yield flat defaults. Inspect normal orientation and use --normal directx for DirectX input. OpenGL input is converted by default. Set --scale to adjust dimensions and --max-faces to reject over-budget geometry. Inspect the FBX, material channels and manifest SHA-256 before import.

## Bound project actions

Read each schema through the project's UEEditor MCP. These saved-asset operations require a closed project editor. Preserve edits first. Call `project.assetcustoms_import` with the absolute manifest path, manifest_sha256 and a new destination folder ending in the same asset name, such as /Game/Art/Stool. Review returned targets and triangle count. Repeat those parameters with apply=true for the requested creation. Existing folders are protected. For replacement see [reimport](../unreal-asset-reimport/SKILL.md). Inspect the saved mesh, material and texture paths. Use editor.render_asset_preview in the bound editor for separate appearance evidence.

Call `project.assetcustoms_export` with asset=/Game/Art/Stool/SM_Stool. Read the receipt for the fresh FBX, slots, material paths, direct Material 2D textures in TGA and file hashes. Material instances retain their reference in the slot report. Shader networks and instance overrides are outside FBX. For round trips use --textures with the export folder and --normal directx. Compare dimensions, triangles and all three normalized PNG hashes.

Early previews can be blank or gray during compilation. Repeat the render in the same verified editor session a few times, several seconds apart. Inspect the final image against the source. If color is still missing, check the assigned slot and exported maps, then use material.get_summary with the loaded material's exact short name to inspect the graph.
