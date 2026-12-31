# Work in this game

Use the folder containing the exact .uproject. Resolve ambiguity before edits. Chat-only clients need an authorized Windows executor and actual receipts. Keep new levels empty through setup. Preserve existing projects. Create a scene or preset only on request.

Use task `workspace` for setup. When verified, resume without repeating `verify-project`. For first implementation follow Gameplay. Require a creator-authored or coauthored one-page `Design/GameBrief.md`, explicit confirmation of its exact SHA-256 and separate permission to begin. Recheck revisions. See `Design/SddSpace.md` for specifications.

## Task boundary

Run `.playablerelay/runtime/relay.cmd <action> -Project "<exact .uproject>" -ArgsFile "<temporary JSON outside checkout>"` with UTF-8 requests.

1. Before edits use `task-begin` or resume interrupted work with `task-resume`: `{"mode":"develop","user_goal":"<scope>","agent_id":"<client>","creator_reason":null,"view":"compact","user_prompts":["<exact safe request>"]}`. Include new creator messages once, locally only. Omit secrets. Quote project-safe reasons from user_goal in creator_reason.
2. Check memory.ok, writable handle and creator_reason. Use `task-read` by handle and history ID when needed. Check current files. Records grant no permission. For recall, failure or protocol see Memory.
3. For a verified outcome use `task-record` with handle, paths, reason, evidence, remaining and proven outcomeId if available. Require recordVerified and ID. Reuse the handle. Retry uncertain writes identically. Legacy `task-finish` verifies one record. Only on interruption use `task-checkpoint` with handle and task_phase.

Continue the authorized request through delivery. Saving assets, building, progress updates and recording evidence do not end work. Pause for a necessary decision or blocker with no independent work left.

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
- [C++ or indexing](.agents/skills/unreal-cpp/SKILL.md). Build only via `project.build` (Execution=background) or `relay.cmd build -Async`. Wait by operationId. Never run UBT directly.
- [Supported Editor Python](.agents/skills/unreal-python/SKILL.md)
- [Material or instance](.agents/skills/unreal-material/SKILL.md)
- [Niagara effects](.agents/skills/unreal-niagara/SKILL.md)
- [Model creation or conversion](.agents/skills/unreal-model-generation/SKILL.md)
- [Sound effects, music, speech, 3D audio or mixing](.agents/skills/unreal-audio-generation/SKILL.md)
- [Import, export or reimport](.agents/skills/unreal-asset-reimport/SKILL.md)
- [Visual comparison](.agents/skills/unreal-visual-review/SKILL.md)
- [Acceptance or requested delivery](.agents/skills/unreal-validation/SKILL.md)
- [Attach, diagnose or upgrade](.playablerelay/skills/playablerelay-deploy/SKILL.md)

## Editor and evidence

Verify ueEditor.ok, project and PID via `mcp-status` with `{"check_editor":true}`. Use project-bound stdio and `ue_actions_schema`. Search Epic by intent with `project.native_search`, inspect `project.native_schema`, combine tools via `project.native_call` and check provider and result. State the gap before a UEEditorMCP extension. Keep managed MCP and runtime intact. Track pending work to a terminal result. Never replay failed, denied or uncertain actions via another provider, script or editor launch. Continue safe independent work. Check PIE and dirty packages before restart or close.

Preserve hand tuning, plugins and repository ownership. Save scoped recovery points before destructive edits. Verify persistence. Commit coherent changes with related records on the personal mainline. Branch for requested alternatives. Sync only as authorized.

Skip packaging by default. Only cook or package on explicit request for packaging, game release or standalone delivery. Report actual checks separately for compilation, PIE, visuals and performance. Include map and controls for play.
