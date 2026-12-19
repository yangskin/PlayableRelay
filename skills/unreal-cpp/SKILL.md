---
name: unreal-cpp
description: Change UE C++ or diagnose UHT, compiler, linker and runtime failures.
---

# Develop Unreal C++ in the target project

Trace the actual entry point and loaded class to its source, target and owning module. Check build configuration, plugin choices and engine version. Preserve Runtime and Editor boundaries. For gameplay ownership use [Gameplay](../unreal-gameplay/SKILL.md). For screen ownership use [UI assembly](../unreal-ui-assembly/SKILL.md).

- Use `project.locate_cpp_definition` for symbols. For missing definitions or IDE setup see [Clang and indexing](references/navigation.md).
- For reflected APIs, renamed fields, module dependencies or plugin exports read [compatibility](references/reflection.md). Identify serialized consumers and Blueprint dependents before changes.
- For UObject construction, delegates, tasks or teardown read [lifetime](references/lifetime.md).
- For failures start with the first actionable diagnostic in the affected target. See [failure checks](references/diagnostics.md) for UHT, translation units, linking or behavior differing in play.

Use one authoritative write path. Name values by meaning and units. Keep brief comments for non-obvious invariants. Remove superseded paths within scope.

Build through `project.build` or its `relay.cmd build -Project "<descriptor>"` client. For reflected layout, constructor defaults or module changes, verify a full target build and fresh load. Check PIE and unsaved work before closing or restarting through the bound workflow. Record target, exit code and diagnostics. Run focused Automation assertions, then [validate](../unreal-validation/SKILL.md) the actual input, state and output in the target map. Report untested targets separately.
