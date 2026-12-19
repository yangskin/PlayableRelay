---
name: unreal-cpp
description: Implement or review Unreal Engine C++ classes, components, reflection, delegates, module and plugin boundaries, or diagnose UHT, UBT, linker and runtime failures. Use alongside unreal-gameplay when changing game rules.
---

# Develop Unreal C++ in the target project

For mechanics, first use [Gameplay](../unreal-gameplay/SKILL.md) to identify the behavior, lifetime, authority and acceptance cases. Start from an existing call site and the project's nearest equivalent class. Check the actual engine headers and target build rules before choosing an API.

For game UI, first follow [UI assembly](../unreal-ui-assembly/SKILL.md). Implement gameplay, commands and a FieldNotify ViewModel in C++. Keep layout and MVVM bindings in the editable Widget Blueprint, including prototypes. Wrap missing control behavior in a reusable Designer component. Never use a C++ HUD, Slate page or runtime widget tree as a substitute for the screen.

## Establish the source and target

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

Setup checks x64 Clang, its resource headers and clangd. On an older workstation with a missing compiler, inspect `relay.cmd install-toolchain -PlanOnly` and use the setup workflow to install missing components before retrying the project index.

Use `project.locate_cpp_definition` for a call site. Pass a project-relative `.cpp` as `SourceFile`, a one-based integer `Line` and the identifier as `Symbol`. Select a line containing exactly one occurrence. Specify `Target` when the project has multiple Editor targets. Inspect the returned file and line in the matching project or engine installation. The action generates its own target-specific database and starts clangd over LSP. A missing compiler database or language server returns recovery instructions.

For an IDE with clangd, call `project.prepare_cpp_index` after adding modules or changing build rules. The seed's `.clangd` points at the returned database under `Intermediate/PlayableRelay/clangd`. Enable the IDE's clangd client and use the installed LLVM or Visual Studio clangd executable. The index covers project translation units and project plugins built for the chosen target. Generated headers and engine includes follow UBT's compile commands. For one translation unit only, `project.generate_cpp_database` returns an isolated database and its UBT log.

## Define a small public surface

- Prefer the engine's complete operation over copying a subset of its internals. Check callers, overrides, broadcasts, replication and teardown. Keep deterministic calculations in plain values or functions. Introduce a UObject for reflection, managed lifetime or a specific engine contract.
- Match local naming, module exports and include order. Include the matching header first in its source file and direct dependencies where used. Keep the generated header last among header includes. Use forward declarations only where a complete type is unnecessary. Never edit generated files.
- Add a dependency to the owning module's Build.cs. Use a public dependency when consumers of a public header need it, otherwise keep it private. Check plugin dependencies in the descriptor. Keep editor tools in Editor modules. Guard editor-only code and serialized editor-only data with the appropriate `WITH_EDITOR` and `WITH_EDITORONLY_DATA` conditions. Check a non-Editor target when changing a runtime boundary.
- Use `USTRUCT` for reflected values, `UENUM` for named states and `UCLASS` for reflected objects. Give fields safe initial values. Choose the narrowest edit scope and Blueprint access. Separate tunable defaults, instance overrides and transient runtime state. Give designers units, categories and usable bounds. Validate externally supplied values in code.
- For a reflected rename or type change, inventory derived Blueprints, saved maps, data, config and saves first. Preserve serialized enum values and default subobject names. Plan Core Redirects for compatible renames and an explicit conversion for incompatible data. Compile dependents and reopen representative content to verify previous values and references.

## Match lifetime to ownership

- Use constructors for stable defaults and `CreateDefaultSubobject` with a stable name. Constructors also run for class defaults. Defer world, player and service access to an appropriate initialization or possession hook. Construction can repeat in the editor. Keep it safe to rerun.
- Use `NewObject` with an appropriate outer for runtime UObjects, and the world's spawn path for actors. Register dynamically created components when needed. Keep a GC-visible strong reference such as a `UPROPERTY` `TObjectPtr` on a reachable owner when required. Outer alone does not guarantee retention. Use weak references for observers and soft references for assets that should load on demand.
- Pair each bind with cleanup at the same lifetime boundary. For native multicast delegates retain the `FDelegateHandle` and remove that registration. For dynamic delegates use a matching reflected handler and remove the exact binding. Rebinding on possession must detach the prior source. Clear owned timers and cancel work on teardown, including `EndPlay` or unregistration as appropriate. Preserve the superclass lifecycle calls.
- Avoid raw captures that can outlive the object. Move plain data to workers, return UObject and world mutations to the game thread and check both the weak owner and the request's current generation there. A still-live owner can already have a different pawn or world.

## Diagnose and verify

| Symptom | First check |
| --- | --- |
| UHT fails | First reflected declaration error, generated include, supported types and macro placement. |
| Compiler fails | First failing translation unit, direct includes, actual signature and target defines. |
| Linker fails | Missing definition, signature mismatch, module linkage, export macro and target availability. |
| Build passes but play differs | Loaded class and module, actual instance defaults, role, input path, first wrong state and duplicate bindings. |

For a runtime regression, use a focused log category and capture the expected and observed transition, actor, role and event order. Fix the first broken invariant. Reserve assertions for programmer errors, handle expected rejection explicitly and keep side effects out of assertions. Remove temporary instrumentation after reproducing and retesting.

Build through `project.build` or its `relay.cmd build -Project "<descriptor>"` client. For reflected layout, constructor defaults or module changes, verify a full target build and fresh load. Check PIE and unsaved work before closing or restarting through the bound workflow. Record target, exit code and diagnostics. Run focused Automation assertions, then [validate](../unreal-validation/SKILL.md) the actual input, state and output in the target map. Report untested targets separately.
