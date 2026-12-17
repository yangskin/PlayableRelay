---
name: unreal-cpp
description: Implement Unreal C++ gameplay, modules and plugins, or diagnose an Editor target build.
---

# unreal-cpp

Setup checks x64 Clang, its resource headers and clangd. On an older workstation with a missing compiler, inspect `relay.cmd install-toolchain -PlanOnly` and use the setup workflow to install missing components before retrying the project index.

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

Find existing call sites and check module dependencies in the Build.cs file. Keep editor-only dependencies in Editor modules. Account for UObject lifetime, reflection, asset references and compatible saved data.

Use `project.locate_cpp_definition` for a call site. Pass a project-relative `.cpp` as `SourceFile`, a one-based integer `Line` and the identifier as `Symbol`. Select a line containing exactly one occurrence. Specify `Target` when the project has multiple Editor targets. Inspect the returned file and line in the matching project or engine installation. The action generates its own target-specific database and starts clangd over LSP. A missing compiler database or language server returns recovery instructions.

For an IDE with clangd, call `project.prepare_cpp_index` after adding modules or changing build rules. The seed's `.clangd` points at the returned database under `Intermediate/PlayableRelay/clangd`. Enable the IDE's clangd client and use the installed LLVM or Visual Studio clangd executable. The index covers project translation units and project plugins built for the chosen target. Generated headers and engine includes follow UBT's compile commands. For one translation unit only, `project.generate_cpp_database` returns an isolated database and its UBT log.

For a runtime regression, establish the expected state and owning system, add narrow diagnostic logging if needed, reproduce through the bound editor, and remove temporary instrumentation before delivery.

Build through `project.build` or its `relay.cmd build -Project "<descriptor>"` client. Record the target, exit code and compiler diagnostics. Verify runtime behavior in the target map.
