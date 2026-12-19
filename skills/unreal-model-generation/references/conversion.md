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
