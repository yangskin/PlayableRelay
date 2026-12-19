---
name: unreal-model-generation
description: Prepare local Blender or GLB models and PBR maps, or run approved cloud generation.
---

# Model generation and AssetCustoms

Start with a local source when one exists. Establish the target dimensions, triangle budget, approved source rights, normal convention and destination. Preserve editable originals and use a new output folder per revision. Run commands from this skill directory with Python 3.11+ or PlayableRelay tool Python. Local conversion works without an API key or MCP add-on.

Choose the path for this request. Commands in references run from the skill root.

- For interactive Blender setup or connector issues use [Blender Lab](references/blender.md).
- For browser GLB to FBX and three PBR maps use [conversion](references/conversion.md).
- For Tencent TokenHub Hy3D or Tripo read [generation](references/cloud.md). Plan offline first. Require explicit approval of uploads and cost before submission. Resume a saved job ID. Never submit again to resolve an uncertain result.
- For single opaque material static meshes read [local preparation and AssetCustoms](references/assetcustoms.md). Review the destination and plan before applying. Keep the editor closed for offline processing.

Before creating packages follow [asset management](../unreal-asset-naming/SKILL.md). For UE use [editor access](../unreal-editor/SKILL.md) and check native coverage before invoking `project.assetcustoms_import` for a gap. Preserve existing targets with [reimport](../unreal-asset-reimport/SKILL.md). Verify geometry, scale, normals, assigned slots and lit appearance separately.
