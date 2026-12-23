## Diagnose and verify

| Symptom | First check |
| --- | --- |
| UHT fails | First reflected declaration error, generated include, supported types and macro placement. |
| clangd_syntax_error | Check the file and line before restarting. For a confirmed false positive use BuildMode=force. Skipped or advisory diagnostics leave UBT authoritative. |
| Client disconnects | Read the same operation. A queued or running build still owns the project. For unknown outcomes inspect processes and logs before acting. |
| Compiler fails | First failing translation unit, direct includes, actual signature and target defines. |
| Process exits without a source error | Inspect the terminal result. Only if nextBuildMode is serial, use project.build with BuildMode=serial once on the same target. If it still fails, report the operation ID and log. |
| Access denied or file in use | Check the named file, editor and compiler processes. Only report a verified external fix in EnvironmentChange. Never change permissions to force a build. |
| Linker fails | Missing definition, signature mismatch, module linkage, export macro and target availability. |
| Build passes but play differs | Loaded class and module, actual instance defaults, role, input path, first wrong state and duplicate bindings. |

For a runtime regression, use a focused log category and capture the expected and observed transition, actor, role and event order. Fix the first broken invariant. Reserve assertions for programmer errors, handle expected rejection explicitly and keep side effects out of assertions. Remove temporary instrumentation after reproducing and retesting.
