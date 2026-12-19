# PlayableRelay development guide

## Everyday development

Match verification to the change. Check instructions and links for documentation, run focused tests for logic, compile affected targets and use PIE for runtime behavior. Report actual evidence and gaps. For saves and syncs check the relevant files and Git state. After a push, read back the remote commit.

Skip packaging by default. Routine development, verification, playtesting, saving, commits and pushes do not require cooking a game, building distribution ZIPs or running archive-dependent tests. Only package the requested deliverable when explicitly asked to package, release or provide a standalone build. Reuse matching archives for archive checks. Publishing PlayableRelay does not require packaging a game.

## Repository conventions

Before creating, importing, duplicating, renaming, moving, deleting or auditing Unreal assets, read [Asset naming and management](skills/unreal-asset-naming/SKILL.md). Follow the target project's conventions and trace each change to its design purpose, source and consumers. Keep the [project guide](seed/AGENTS.md) and [asset index](seed/Design/Assets.md) linked to the installed skill. Run `tests/asset_naming.py` for the defaults and repeat with `--project <fixture>` for the deployed checker.

For the staged creator workflow, read the [development plan](docs/development-plan.md) and [dev14 acceptance record](docs/validation/dev14-onboarding.md). Use inexpensive models for conversation and deterministic scripts for installation, removal and verification.

For changes to creator skills or UE 5.9 tooling, consult the [P111 migration and capability audit](docs/validation/p111-skill-migration.md). Keep the creator rules, Memory handshake and installed skills in English. For changes to editor behavior or capability discovery, verify the published index, engine and project definitions, and editor evidence on a neutral fixture with `tests/ue59_project_capabilities.py`.

The development, project creation and engine acceptance baseline is UE 5.9. First read [README](README.md) and the [phase-one acceptance record](docs/phase-one.md). Work as a general repository agent: inspect existing implementation, project API, tests and CI, continue the requested development, and report actual evidence and gaps. Use independent projects and SDD spaces for tests.

Use Epic Unreal MCP first through the project-bound stdio channel. After verifying the live editor, search `project.native_search`, inspect `project.native_schema` and invoke `project.native_call`. Even when a skill or earlier conversation names a legacy action, search by the intended result. Combine native tools where needed. Use or add a UEEditorMCP extension only for the specific step Epic lacks, and state that gap. Never retry a failed, denied or uncertain operation through another provider. Use Epic FabToolset for Fab. A new UEEditorMCP extension should cover a documented gap and include a named schema and tests. Legacy CLI commands are client aliases for that channel. Report missing or unavailable actions; do not bypass them by launching the editor or running scripts. Git, offline environment and Memory retain their own entry points. Judge migrating capabilities by actual MCP integration results.

This repository delivers an extract-and-run Windows package. The core entry points and first-stage Git/LFS and non-engine checks must work without UE. Creator rules come from [seed/AGENTS.md](seed/AGENTS.md). Creator onboarding starts with the matching pinned initialization package and ends at independent verification of the neutral environment. Later game implementation requires a creator-authored or coauthored confirmed brief and explicit permission to begin implementation. Fixtures are for maintenance validation only; see the initialization Skill.

- `relay.cmd` uses Windows PowerShell 5.1 and must report missing dependencies without Git, Python or uv. Resolve the engine through parameters and project association.
- `scripts/deploy.ps1` controls action order; engine integration, history, package validation and updates live in `engine.ps1`, `history.ps1` and `package.ps1`. Update release entry points and Skills together.
- Keep `seed-files.txt` in sync with the seed file list. Preserve user rules, assets, plugins and version-control ownership; build acceptance fixtures in temporary directories.
- Newcomer installation, editor compilation, actual PIE and material visuals require separate evidence. The package manifest defines release versions. Keep user machines, private project paths and dedicated service configuration local.
- Use `relay.cmd find-object` for saved level objects and `relay.cmd handoff` for task handoffs. See `seed/Design/` for conventions.
- Project Memory MCP stores tasks, checkpoints and Lisp SOPs with a local identity and LLM disabled by default. Run `tests/task_memory_integration.py` and `tests/sop_integration.py` after Memory or SOP changes to verify independent-process reads, writes, resumption and failure recovery. Remote task synchronization requires separate acceptance with a connected Memory Hub. [Task memory](docs/task-memory.md) · [Lisp SOP](docs/lisp-sop.md)
- Add new drawbridge files to `examples/drawbridge/files.txt`. Accept browser keyboard play, UE viewport play, Blender source and UE reimport separately. [Development workflow](docs/unreal-workflows.md)

## Explicit packaging and release tasks only

For a requested standalone Windows playtest, use a committed game revision and record the ZIP digest, version and actual execution. Provide launch steps and controls. Attribute voluntary player feedback to the version played.

For PlayableRelay distribution, select only the checks relevant to the requested artifacts.

Before release maintenance, fetch origin and compare the selected worktree with origin/main. Integrate outstanding changes on the latest main, give new artifacts their own versions, and rerun local acceptance on those exact bytes. Read back the remote main SHA after an authorized push.

- Retrieve Git LFS maps before building the runtime with `uv run --locked python tools/package.py`. For environment changes run `tests/environment.ps1` against the candidate ZIP and check the local archives and C++ probe. For deployment or version changes use `tests/history.ps1` and relevant package regressions. Use `tests/acceptance.ps1` for engine integration.
- For WorkBuddy, Claude, Codex and ChatGPT, build the [client imports](clients/README.md) from the exact released init ZIP. Run `tests/client_skills.py` against the resulting archives. Record native skill discovery, Windows execution and hosted UI acceptance separately.
- First-install delivery is `dist/skills/playablerelay-init-<version>.zip`. Test the extracted standalone Skill outside the repository, including startup without system uv/Python, silent installation of missing dependencies, and Git/LFS push and reclone from a local private Gitea repository. System components use standard Windows authorization.
- Remote acceptance uses the [operations Skill](skills/playablerelay-remote-deploy/SKILL.md) and [deployment SOP](skills/playablerelay-remote-deploy/references/deployment-sop.md). Record every real remote failure and retest in the [incident ledger](skills/playablerelay-remote-deploy/references/remote-incidents.md). `uv run --locked python tools/package_remote_skill.py` packages the matching initialization ZIP, SOP and acceptance scripts.
- For an operations-only follow-up to a published initialization release, run `uv run --locked python tools/package_remote_skill.py --field-revision N` at the follow-up commit. Check the embedded initialization ZIP against the published SHA-256 and publish the distinctly named field ZIP and its checksum together.
- For naming or lookup changes run `tests/object_lookup.ps1 -Archive <candidate ZIP>` in an independent UE project, checking Chinese aliases, multiple candidates, missing objects, instance paths and project file state.
- Run `tests/handoff.ps1 -Archive <candidate ZIP>` for concurrency and cross-clone continuation; add `-TunedFixture <Restored Game from acceptance.ps1> -EngineRoot <UE directory>` to recheck manual values in two new clones.
