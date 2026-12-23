# Clang and definition lookup

Setup checks x64 Clang, its resource headers and clangd. On an older workstation with a missing compiler, inspect `relay.cmd install-toolchain -PlanOnly` and use the setup workflow to install missing components before retrying the project index.

Use `project.locate_cpp_definition` for a call site. Pass a project-relative `.cpp` as `SourceFile`, a one-based integer `Line` and the identifier as `Symbol`. Select a line containing exactly one occurrence. Specify `Target` when the project has multiple Editor targets. Inspect the returned file and line in the matching project or engine installation. The action generates its own target-specific database and starts clangd over LSP. A missing compiler database or language server returns recovery instructions.

Normal builds skip cold clangd checks. For a suspected syntax problem request `CppPreflight=clangd` on an auto build. MSVC snapshots are advisory. For IDE setup request project.prepare_cpp_index once after structural changes settle. Explicit generation may invalidate shared UBT responses. With a matching index, repeat lookups in the same MCP session and file can reuse clangd for 90 seconds of idle time.
