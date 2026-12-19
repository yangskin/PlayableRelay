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

## Release and Windows QA

Release [0733daa](https://github.com/yangskin/PlayableRelay/commit/0733daa47bd0c5cc5ddd86242aa8ddeba74e20e7) carries runtime [0.2.0.dev38](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev38), [clients 1.0.30 and WorkBuddy experts 1.0.22](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.30).

| Check | Observed result |
| --- | --- |
| [Windows runtime](https://github.com/yangskin/PlayableRelay/actions/runs/50517044823) and [clients](https://github.com/yangskin/PlayableRelay/actions/runs/50517063818) | Both passed source and release jobs, including published downloads, clone fidelity, previews, recovery, task-read, Memory and Lisp SOPs. |
| [Public clean installation](https://github.com/yangskin/PlayableRelay/actions/runs/50517076988) | Passed using the public catalog in a fresh Windows container. |
| [Isolated Hub](https://github.com/yangskin/PlayableRelay/actions/runs/50517063469) | Passed with the pinned upstream and disposable PostgreSQL. |
| ChatGPT remote Windows execution | ChatGPT 26.1215.22330 reported `up_to_date` through the official updater. The host verified all 24 LFS bodies and rebuilt the matching initialization ZIP, runtime and ChatGPT plugin. The extracted plugin launcher ran plan, provision and independent verify on a new project and separate SDD space. This does not establish automatic plugin discovery. |
| UE 5.9 | Both seed play sessions and native reads passed. Independent verification returned ready with no next action. The project capability probe passed under the managed Python 3.11.9 interpreter after the incompatible Python 3.15 attempt. |
| Installed project | 58 files across 17 skills passed the audit. Asset naming, compact history, verified decision write, resume, record readback and a non-committing preview passed. |
| WorkBuddy 5.13.1 | The built-in expert manager privately upgraded the standard expert from 1.0.19 to 1.0.22. All 17 files matched the published expert archive. The old registration and files were backed up. |
| WorkBuddy project task | Pending at the workspace trust prompt. The new expert has yet to demonstrate cross-client recall, scoped document editing or recording a reason in a new conversation. |

## UE 5.9.0 recovery

All eight stages of [acceptance.ps1](../../tests/acceptance.ps1) passed against the release runtime on a second, populated fixture. This covered first save, C++ Editor build, compilation database, offline tool and editor Python, actual PIE, selective material restoration, repeated attachment and independent LFS recovery. Restoring the material left the map hash unchanged. Two attachments preserved the edited project rules and the existing commit. The fresh clone recompiled and passed play again.

| Evidence | Value |
| --- | --- |
| Runtime ZIP SHA-256 | `b21a87ecc00e6ed8716bb015368e7e7ceb16be3c42bfaa6b85dfbdd80988d08d` |
| Original eight-stage report SHA-256 | `9a6f4e93651edc1a190d35bb0d79589e69d810af0c851fbe207fc2c3726814e7` |
| Restored fixture revision | `e9bd76862c15d4d983d7b93ce64034890f4bdc6b` |
| Recovered project inspection and PIE runs | `99e8c126c5fa46f7a7444b71afef86c4` and `0b9df6e5a800476b9fef3308886c041b` |

The machine-specific reports, logs and PIE images remain with the remote fixture.

## Read-only editor checks

The neutral project returned `/Game/Maps/L_Empty` from the compact level query. Provisioning and independent verification produced separate PIE runs `a727ce60009244fa80957ebdfa720cd5` and `3f6a4b9908d54be0b02988829eb3d6bd`.

The recovered populated fixture returned all three additional inspections through project-bound stdio. The editor identity and Epic native provider agreed on the same process for all three receipts.

| Query | Observed value |
| --- | --- |
| Blueprint | `WBP_RelayStatus` resolved to its class default object. `bIsFocusable` was false. |
| Bindings | One view model and one enabled, compiled, one-way binding from `RelayStatusViewModel.StatusText` to `StatusLabel.Text`. |
| Material | `CubeColor.Parent` resolved to `/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial`. |

These reads demonstrate the stored properties and binding structure. Visual quality and live widget updates require separate evidence.
