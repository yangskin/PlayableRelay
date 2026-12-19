---
name: unreal-asset-naming
description: Check ownership, reuse, names, moves or deletion before Unreal asset changes.
---

# Manage assets by design purpose

Read project conventions and the relevant design first. Identify the feature owner, creator label, source rights and consumers. Search Epic assets for variants, dependencies, referencers and redirectors. Distinguish placed instances from packages. Prefer an override for one instance. Before changing shared content inspect every consumer. Return candidates on ambiguity.

Follow existing prefixes, mounts and exceptions. For new content without local rules use `Prefix_BaseName[_Descriptor][_Variant]`, a stable ASCII PascalCase design noun and a shared stem. Reserve numbers for variants. See [locations and texture roles](references/locations.md) for new roots, PBR or AssetCustoms.

From this skill folder use project Python. List defaults only when needed. Repeat `--occupied` for known packages.

```text
python scripts/check_asset_name.py --kind static_mesh --package /Game/Studio/Garden/Props/GardenBench/SM_GardenBench
python scripts/check_asset_name.py --list
```

This is a proposal only. Check live paths and collisions case-insensitively including redirectors. Never overwrite or silently renumber.

Before destructive changes confirm scope, save a scoped recovery point and map old to new paths. Check code, config, hard and soft references, maps and data. Never move or delete packages in the filesystem. Fix redirectors only when all affected packages can be resaved. Save, reload and check old and new paths, consumers and unresolved dependencies. Verify appearance separately.

Update the team's index or `Design/Assets.md` with task, label, owner, package, editable source, consumers and evidence. Keep actor aliases in `Design/ObjectNames.json` when present.
