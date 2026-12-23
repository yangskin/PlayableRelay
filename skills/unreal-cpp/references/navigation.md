# Clang and definition lookup

Setup checks x64 Clang, its resource headers and clangd. On an older workstation with a missing compiler, inspect `relay.cmd install-toolchain -PlanOnly` and use the setup workflow to install missing components before retrying the project index.

Use `project.locate_cpp_definition` for a call site. Pass a project-relative `.cpp` as `SourceFile`, a one-based integer `Line` and the identifier as `Symbol`. Select a line containing exactly one occurrence. Specify `Target` when the project has multiple Editor targets. Inspect the returned file and line in the matching project or engine installation. The action generates its own target-specific database and starts clangd over LSP. A missing compiler database or language server returns recovery instructions.

Normal builds reuse or defer the IDE index. A private MSVC snapshot can give advisory diagnostics without rewriting UBT inputs. For IDE setup request project.prepare_cpp_index once after structural changes settle. The seed's .clangd points to Intermediate/PlayableRelay/clangd. Explicit database generation can invalidate shared UBT responses on installed engines. Do not regenerate for routine builds.
