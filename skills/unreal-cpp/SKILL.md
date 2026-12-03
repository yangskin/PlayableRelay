---
name: unreal-cpp
description: Implement Unreal C++ gameplay, modules and plugins, or diagnose an Editor target build.
---

# unreal-cpp

Find existing call sites and check module dependencies in the Build.cs file. Keep editor-only dependencies in Editor modules. Account for UObject lifetime, reflection, asset references and compatible saved data.

Use the bound MCP action `project.generate_cpp_database` with a project-relative `.cpp` in `SourceFile` and an explicit `Target` when there are multiple Editor targets. Its receipt identifies the compilation database, source, target and log. With the project tool Python run `tools/ue_locate_cpp.py --compile-db "<database directory>" --file "<source>" --line <one-based line> --symbol <name>` to look up the actual declaration. Select a line with one matching call. Supply `--clangd` for an installed binary outside PATH.

Build through `project.build` or its `relay.cmd build -Project "<descriptor>"` client. Record the target, exit code and compiler diagnostics. Verify runtime behavior in the target map.
