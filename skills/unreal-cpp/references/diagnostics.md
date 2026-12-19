## Diagnose and verify

| Symptom | First check |
| --- | --- |
| UHT fails | First reflected declaration error, generated include, supported types and macro placement. |
| Compiler fails | First failing translation unit, direct includes, actual signature and target defines. |
| Linker fails | Missing definition, signature mismatch, module linkage, export macro and target availability. |
| Build passes but play differs | Loaded class and module, actual instance defaults, role, input path, first wrong state and duplicate bindings. |

For a runtime regression, use a focused log category and capture the expected and observed transition, actor, role and event order. Fix the first broken invariant. Reserve assertions for programmer errors, handle expected rejection explicitly and keep side effects out of assertions. Remove temporary instrumentation after reproducing and retesting.
