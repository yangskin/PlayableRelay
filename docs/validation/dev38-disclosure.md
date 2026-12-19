# dev38 focused instructions and receipts

The starting revision was [dev37](https://github.com/yangskin/PlayableRelay/tree/v0.2.0.dev37). The creation rules changed from 1,884 to 538 whitespace-separated words. Together the 17 Unreal SKILL.md files changed from 9,457 to 3,891 words including metadata. These counts exclude linked references. They measure text available at an entry point. Actual context depends on the client, which files it loads and the tool responses.

## What to exercise

| Request | First entry | Load more when needed |
| --- | --- | --- |
| Explain an earlier change | Memory, read-only task-resume | Retrieve one original decision with task-read for a compact result. No completion write. |
| Change one Blueprint default | Blueprint, default object readback | Query the effective class and reflected fields. A graph edit needs graph checks. Confirm persistence and play separately. |
| Adjust HUD spacing | UI assembly, layout and input | Bindings for data changes. Reference loop for an approved target. |
| Diagnose a missing symbol | C++ diagnostics | Load navigation or reflection when the first error points there. |
| Save selected work | Project sync, preview | Read the scoped recovery guide only for restoration. Preview never refreshes remote refs. |
| Verify the same revision again | Validation | Use editor-regression for a clean committed build and test. Standalone delivery requires explicit scope. |

## Evidence and limits

- [Windows source checks](https://github.com/yangskin/PlayableRelay/actions/runs/50515080783) cover linked files, focused native read contracts, refusal of wrong-PID and write schemas, and JSON report comparisons. The initial word-budget check caught a long gameplay entry. The revised entry removed redundant examples.
- [Reproducible builds](https://github.com/yangskin/PlayableRelay/actions/runs/50515982877) checked the runtime, initialization ZIP and all 58 reusable files. An independent Windows QA host reconstructed the LFS payload and matched the first candidate digests. A Windows clone then exposed a line-ending mismatch. The rebuilt version preserves reference bytes for every managed skill. The clone test now compares all 17 directories.
- [Memory Hub](https://github.com/yangskin/PlayableRelay/actions/runs/50515109840) exercises task synchronization with the pinned upstream and a disposable database.
- The [project API](../project-api.md) describes request limits and evidence scope. Schema tests cannot establish live Blueprint, material or binding behavior. The neutral fixture checks the map. Use a populated fixture to check actual defaults and bindings.
- Keep tests on clean Windows, project deployment, live UE, native client discovery and personal play separate. No model-specific token or task success rate is inferred from these runs.
