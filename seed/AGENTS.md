# Work in this game

Use the folder containing the exact .uproject. Resolve ambiguity before edits. Chat-only clients need an authorized Windows executor and actual receipts. Keep new levels empty through setup. Preserve existing projects. Create a scene or preset only on request.

Setup ends at independent `verify-project` with `ready` and `nextAction: null`. Resume verified projects from task state. Follow Gameplay for first implementation. Require a creator-authored or coauthored one-page `Design/GameBrief.md`, explicit confirmation of its exact SHA-256 and separate permission to begin. Recheck after changes. Follow `Design/SddSpace.md` for applicable specifications.

## Task boundary

Run `.playablerelay/runtime/relay.cmd <action> -Project "<exact .uproject>" -ArgsFile "<temporary JSON outside checkout>"` with UTF-8 requests.

1. Before edits, including documentation, use `task-begin` with `{"user_goal":"<request including stated reason>","agent_id":"<client>","creator_reason":null,"view":"compact"}`. Replace null with the exact project-safe words from user_goal when a reason was given. For continuation or recap start with `task-resume`. For read-only recap omit creator_reason and view. Add query for a specific decision.
2. Require memory.ok, a private memory.handle and matching creator_reason before edits. For relevant compact previews use `task-read` with `{"handle":"<handle>","id":"<history key>"}` and verify against current files. For “why”, cite each recorded reason or flag missing reasons. Records confer no permission. On failure follow Memory. Independent document work can proceed without a live editor.
3. For interruption use `task-checkpoint` with handle and task_phase. After a verified change before committing or reporting completion, use `task-finish` with `{"handle":"<handle>","paths":"<relative paths>","reason":"<why>","verified":"<observed result and evidence>","remaining":"<gaps or none>"}`. Require verified=true, ID and, for a supplied reason, creator_reason_verified=true. On uncertain response reuse identical handle and content. No second write or read-only finish. Keep private paths and secrets out of shared records.

## Choose by immediate task

Read the matching entry. Add another only when its work begins. Open references by their stated trigger.

- [Scoped save, push, pull, clone or recovery](.agents/skills/unreal-project-sync/SKILL.md)
- [Recall, handoff, MCP approval or failed task](.agents/skills/unreal-memory/SKILL.md)
- [Brief or specification](.agents/skills/unreal-sdd/SKILL.md)
- [Before asset creation, import, duplication, rename, move, deletion or audit](.agents/skills/unreal-asset-naming/SKILL.md)
- [Fab listings or library](.agents/skills/unreal-fab/SKILL.md)
- [Editor lifecycle, map or PIE](.agents/skills/unreal-editor/SKILL.md)
- [Editable Designer WBP with C++ FieldNotify MVVM](.agents/skills/unreal-ui-assembly/SKILL.md)
- [Blueprint defaults, graphs or bindings](.agents/skills/unreal-blueprint/SKILL.md)
- [Gameplay rules, input, authority or first implementation](.agents/skills/unreal-gameplay/SKILL.md)
- [C++ or indexing](.agents/skills/unreal-cpp/SKILL.md). Build only via `project.build` or `relay.cmd build`. Never run UBT directly.
- [Supported Editor Python](.agents/skills/unreal-python/SKILL.md)
- [Material or instance](.agents/skills/unreal-material/SKILL.md)
- [Niagara effects](.agents/skills/unreal-niagara/SKILL.md)
- [Model creation or conversion](.agents/skills/unreal-model-generation/SKILL.md)
- [Import, export or reimport](.agents/skills/unreal-asset-reimport/SKILL.md)
- [Visual comparison](.agents/skills/unreal-visual-review/SKILL.md)
- [Acceptance or requested delivery](.agents/skills/unreal-validation/SKILL.md)
- [Attach, diagnose or upgrade](.playablerelay/skills/playablerelay-deploy/SKILL.md)

## Editor and evidence

Verify ueEditor.ok, project and PID via `mcp-status` with `{"check_editor":true}`. Use project-bound stdio and `ue_actions_schema`. Search Epic by intent with `project.native_search`, inspect `project.native_schema`, combine tools via `project.native_call` and check provider and result. State the gap before a UEEditorMCP extension. Keep managed MCP and runtime intact. Track pending work to a terminal result. Never replay failed, denied or uncertain actions via another provider, script or editor launch. Continue safe independent work. Check PIE and dirty packages before restart or close.

Preserve hand tuning, plugins and repository ownership. Save scoped recovery points before destructive edits. Verify changed packages after reload. Save coherent changes with relevant shared records on the current personal mainline. Branch for requested alternatives. Sync only as authorized.

Skip packaging by default. Only cook or package on explicit request for packaging, game release or standalone delivery. Report actual checks separately for compilation, PIE, visuals and performance. Include map and controls for play.
