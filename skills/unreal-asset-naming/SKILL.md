---
name: unreal-asset-naming
description: Plan, name, organize and audit Unreal content before creating, importing, duplicating, renaming, moving or removing assets. Trace a design requirement to its packages, sources, consumers and verification.
---

# Manage assets by design purpose

## Before writing

1. Read the project rules, task context and relevant design. Identify the feature owner, what the creator calls the item, the behavior it supports and who consumes it. Check existing project conventions and nearby assets first. Keep established prefixes, folder roots and exceptions. Use the defaults below only for new content without a local rule.
2. Search for reusable assets, variants, dependencies, referencers and redirectors through Epic's native asset tools first. For Fab requests read [Fab](../unreal-fab/SKILL.md). Discover each action schema before use. Distinguish a placed actor label from a reusable package. For a change to one instance, prefer a component override or a dedicated material instance. Review all consumers before editing shared content.
3. Propose the package path, asset class, source and intended consumers. Check case-insensitive collisions, including the old path of a redirector. Explain reuse versus creation. For ambiguous matches, return candidates with paths and usage. Do not overwrite, silently add a number or reorganize unrelated content.

## Names and locations

Use `Prefix_BaseName[_Descriptor][_Variant]`. Choose a stable PascalCase design noun in ASCII, for example `SM_GardenBench_Oak_01`. Keep a common stem across related assets. Reserve numbers for distinct variants. Keep dates, authors, iteration numbers and words like Final or Copy out of production names. Store revisions in version control. Keep localized labels in design records and UI.

| Asset class | Default prefixes in the same order |
| --- | --- |
| Static mesh, skeletal mesh, skeleton, physics asset, geometry collection | `SM_`, `SK_`, `SKEL_`, `PHYS_`, `GC_` |
| Material, material instance, material function, texture | `M_`, `MI_`, `MF_`, `T_` |
| Blueprint, actor component, interface, widget, animation blueprint | `BP_`, `AC_`, `BI_`, `WBP_`, `ABP_` |
| Data asset, data table, curve table, enumeration, structure | `DA_`, `DT_`, `CT_`, `E_`, `F_` |
| Animation sequence, montage, blend space, level sequence | `AS_`, `AM_`, `BS_`, `LS_` |
| Niagara system, emitter, function | `FXS_`, `FXE_`, `FXF_` |
| Sound wave, sound cue, map, level instance | `SW_`, `SC_`, `L_`, `LI_` |

Keep the texture role last, for example `T_GardenBench_Oak_01_BaseColor`, `_Normal`, `_ORM`, `_Emissive`, `_Opacity` or `_Mask`. ORM packs occlusion, roughness and metallic into red, green and blue respectively. Preserve existing channel layouts and approved short suffixes. For AssetCustoms, pass the unprefixed stem `GardenBench` in a new folder ending in `GardenBench`. Its plan generates `SM_GardenBench`, `M_GardenBench` and three textures with the full BaseColor, Normal and ORM suffixes. Compare the actual plan with the design before applying it.

- Treat `/Game` as the project's Content mount. For new projects choose a short stable project root. Group by feature and owner, for example `/Game/Studio/Garden/Props/GardenBench/SM_GardenBench`. Keep private materials and textures beside their mesh. Promote a reusable dependency into Shared only after identifying its consumers. Keep dependencies from shared content back into a single feature out of the design.
- Use Core for framework assets, Data for shared rules, Characters for character families, UI for shared widgets, Maps for playable levels and Tests for isolated fixtures. Keep test content out of production references. Create only folders the project needs.
- Keep vendor originals and plugin content in their own roots. Preserve provenance, rights and editable source files outside cooked Content in the team's source-art location. Put owned derivatives under the responsible feature. Preserve existing mount points, maps and externally managed actor packages.

## Check a proposal

Run the bundled Python script from this skill folder with project Python. It checks text only, without opening UE. Supply package paths without an extension or object suffix. Repeat `--occupied` for known packages. The result cannot establish live uniqueness or authorize a change.

```text
python scripts/check_asset_name.py --kind static_mesh --package /Game/Studio/Garden/Props/GardenBench/SM_GardenBench
python scripts/check_asset_name.py --list
```

For project-specific exceptions, use the team's rules and record the reason. A failed default check is never permission to rename an existing package.

## Change, verify and record

Use [model preparation](../unreal-model-generation/SKILL.md) and [import or reimport](../unreal-asset-reimport/SKILL.md) as appropriate. Save a scoped recovery point before a destructive change. For moves, renames or deletion, map old to new paths and review hard, soft, code, config, data and map references. Confirm destructive scope. Prefer the matching Epic tools, then schema-checked extensions for gaps. Never move or delete Unreal packages in the filesystem. If an action is missing, return the blocked step and proposed paths.

Save affected packages, reload and resolve references, and check affected maps or consumers. Fix redirectors only within the reviewed scope when all referring packages can be resaved. Report unresolved or read-only dependencies. Recheck the old and new paths. Verify appearance separately when relevant.

Update the team's asset index or `Design/Assets.md` for meaningful changes. Link the design or task, user-facing label, owner, canonical package, editable source, consumers and verification evidence. Group generated textures under their parent entry. Keep actor aliases in `Design/ObjectNames.json` when present. Record lasting decisions through [project Memory](../unreal-memory/SKILL.md) and read them back.
