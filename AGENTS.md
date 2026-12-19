# Maintain PlayableRelay

Read [README](README.md) and [phase one](docs/phase-one.md) first. Work from the relevant implementation, project API, tests and CI. Use separate temporary projects and SDD spaces for acceptance. Preserve user rules, assets, plugin choices, manual edits and repository ownership. Keep machine paths and private services local.

## What must keep working

- Windows PowerShell 5.1 and UE 5.9. The extracted `relay.cmd` must diagnose missing dependencies without Git, Python or uv. Git/LFS and offline checks must work without UE. Resolve the engine by parameters and project association.
- `scripts/deploy.ps1` orders actions. See `engine.ps1`, `history.ps1` and `package.ps1` for their implementations. Keep `seed-files.txt`, managed capability lists, entry points and release payloads in sync.
- [Creator rules](seed/AGENTS.md) end setup at independent verification of the pinned neutral project. A creator-authored or coauthored one-page brief, confirmation of its exact revision and explicit permission to begin precede game implementation. Use fixtures only for maintenance.
- Verify the live project and PID through project-bound stdio. For editor operations search Epic by intended result with `project.native_search`, inspect `project.native_schema` and invoke `project.native_call`. Combine native tools. Use Epic FabToolset for Fab. State the specific gap before using a UEEditorMCP extension. New extensions need a named schema and tests. Legacy CLI names are aliases. Never replay failed, denied or uncertain actions via a different provider, editor launch or script. Git, offline setup and Memory keep separate entry points.

## Read only for the affected area

- Creator onboarding uses the [plan](docs/development-plan.md) and [acceptance](docs/validation/dev14-onboarding.md). Prefer inexpensive conversation models and deterministic setup, removal and checks.
- For creator Skills or UE tooling consult [P111](docs/validation/p111-skill-migration.md). Keep installed instructions and Memory handshake in English. Verify editor or discovery changes with `tests/ue59_project_capabilities.py` on a neutral project, including engine and project definitions and actual editor evidence.
- Before creating, importing, duplicating, renaming, moving, deleting or auditing assets read [asset management](skills/unreal-asset-naming/SKILL.md). Preserve project conventions and trace purpose, source and consumers. Keep the creator guide and [asset index](seed/Design/Assets.md) linked. Run `tests/asset_naming.py` and repeat with `--project <fixture>`.
- Use `relay.cmd find-object` for saved instances and `handoff` for legacy handoffs. After [Memory](docs/task-memory.md) or [SOP](docs/lisp-sop.md) changes run `tests/task_memory_integration.py` and `tests/sop_integration.py`. Local identity defaults to LLM off. Verify remote sync separately with a connected Memory Hub.
- Add new drawbridge files to `examples/drawbridge/files.txt`. Accept browser keyboard play, UE viewport play, Blender source and UE reimport separately. [Development workflow](docs/unreal-workflows.md)

Match evidence to the change. Distinguish static checks, installation, compilation, PIE, rendering and personal play. Record gaps. Check scoped Git state for saves and syncs. After a push verify the remote SHA.

Skip packaging by default. Only package an explicitly requested deliverable. For releases, standalone delivery or archive regressions (including lookup and handoff), follow [release checks](docs/maintenance/release.md). Fetch origin and compare against origin/main before release maintenance.
