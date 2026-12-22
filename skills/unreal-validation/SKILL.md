---
name: unreal-validation
description: Collect project-bound build, Unreal Automation, PIE, visual or performance evidence and hand it to another agent.
---

# unreal-validation

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

Skip packaging by default. For routine development, verification, playtesting, saves and syncs, use focused checks or PIE. Only cook or package a game when the creator explicitly requests packaging, a game release or a standalone build. Inspect SOP steps before running or resuming them. Use `windows-playtest` or any SOP containing `package-playtest` only for such a request.

Use `project.check_game_start` for entry alone. For player control, verify input and the matching state change in the same PIE. A startup image proves neither. Use `project.test` with the exact `TestName` when supported. Track the original run to its terminal result. Record the revision, engine, map, tests, assertions and evidence. Separate build success, runtime assertions and player feedback.

Use `project.capture_editor_viewport` or `project.capture_gameplay` for media. See [observation and project.verify_gameplay](references/play.md) for motion or state checks. Review matching inputs, frames and logs. Separate assisted evidence. For performance record hardware, resolution, sample interval and frame-time distribution. Identify measured Game, Render and GPU data separately.

Keep project-relative evidence, failed attempts and next actions in project Memory. For repeated build and test of a clean committed revision use `workflows/editor-regression.lisp` in the runtime. See the runtime’s `docs/lisp-sop.md` for revision checks and recovery. Use `sop-run` and `sop-status` for an installed Lisp SOP or the project’s existing handoff for legacy workspaces. Player feedback belongs to the version the player actually tried.
