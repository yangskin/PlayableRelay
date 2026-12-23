---
name: unreal-cpp
description: Change UE C++ or diagnose UHT, compiler, linker and runtime failures.
---

# Develop Unreal C++ in the target project

Batch related changes until the next useful check, such as a reflected type needed for binding or a playable path. Isolate risky compiler changes early. Keep frequently tuned layout, timing and visuals in editable defaults or assets. Validate data-only changes without a C++ rebuild when modules are current.

Trace the actual entry point and loaded class to its source, target and owning module. Check build configuration, plugin choices and engine version. Preserve Runtime and Editor boundaries. For gameplay ownership use [Gameplay](../unreal-gameplay/SKILL.md). For screen ownership use [UI assembly](../unreal-ui-assembly/SKILL.md).

- Use `project.locate_cpp_definition` for symbols. For missing definitions or IDE setup see [Clang and indexing](references/navigation.md).
- For reflected APIs, renamed fields, module dependencies or plugin exports read [compatibility](references/reflection.md). Identify serialized consumers and Blueprint dependents before changes.
- For UObject construction, delegates, tasks or teardown read [lifetime](references/lifetime.md).
- Use project.build with Execution=background. Wait on project.development_status with operationId and waitSeconds=45 until operation.outcome is succeeded, failed or unknown. Omit the ID to recover the latest build. Read the first issue and [recovery](references/diagnostics.md).

Use one authoritative write path. Name values by meaning and units. Keep brief comments for non-obvious invariants. Remove superseded paths within scope.

CLI equivalent with the same `-Project "<descriptor>"` on both calls: `relay.cmd build -Async`, then `relay.cmd build-status -OperationId <id> -WaitSeconds 45`. Query success only means the receipt was read. Confirm loaded modules, run focused assertions and [validate](../unreal-validation/SKILL.md) input, state and output in the target map. Report untested targets separately.
