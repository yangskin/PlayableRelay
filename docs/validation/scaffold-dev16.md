# Windows scaffold acceptance for dev16

The release under test is `0.2.0.dev16`. WorkBuddy, Claude, the Codex and Claude Code catalog, and ChatGPT are client package version `1.0.2`. All four include the same standalone initialization ZIP. These checks used the neutral seed on December 4, 2026.

| Artifact | SHA-256 |
| --- | --- |
| Windows runtime | `f81c6d31ddbcd54516c8ef764ba319a4c337f37b34e6e8a65e95cba4c09c5db2` |
| Initialization ZIP | `1ded15bc046bcb0c50c7428ef15738e71cc5fd407bf0b8e5eaea3d230062d2d3` |
| WorkBuddy ZIP | `36b06559a0d4700bd7bb3784d5766fb275c5b76484035e2f4c2f1d7b39fba902` |
| Installed runtime manifest | `dc8fe006c355e716a0c4f464ea684ec7f029344f6d0455df84a7650ca82ae658` |

## Local Windows acceptance

Windows PowerShell 5.1 ran the entry point extracted from the WorkBuddy ZIP in a new directory outside the repository. `tests/client_workspace_handoff.py` first verified the client checksum, initialization archive, and embedded runtime version. Each action started a separate process.

| Operation | Observed result |
| --- | --- |
| Plan | Returned `planned` and left the target directory absent. |
| Provision with a missing engine | Six checks passed, including local Memory and private Git. Returned `engine-required`, an installation or location recovery instruction, and the same action to resume. No ready receipt was present. |
| Change only the installed manifest bytes | The version string still matched. Independent verification exited 1 at the project check and produced no ready receipt. |
| Change a packaged document without touching the manifest | The standalone bootstrap regression reported the offending file's SHA-256 mismatch, invalidated an existing ready marker and resumed successfully after the original bytes were restored. |
| Restore the original manifest and supply UE 5.9 | Provision resumed against the same repository. Nine checks passed. The next action was `verify-project`. Seed PIE report `d7a4980cf49b4865a6d0a58a8b90d2be` included a screenshot. |
| Independently verify the same project | Nine checks passed with the absolute project descriptor, exact manifest hash and JSON `nextAction: null`. Seed PIE report `8a27a60e68634a7fa50517e83086fdfb` included a new screenshot. The ready receipt matched the operation result, and the creator's blank brief remained byte-identical to the seed. |

Two builds produced identical release and initialization bytes. All four client imports were independently rebuilt and compared. Temporary Codex and Claude Code profiles enabled and discovered the native skill. The chat-only request format was exercised through Windows with a restricted PATH. The hosted Claude and ChatGPT upload screens were outside this run.

The separate standalone bootstrap test provisioned a fresh managed profile from local installer archives, pushed to a private loopback Gitea instance and recloned the LFS map with matching bytes. A rerun preserved the repository and the edited specification. Memory and Lisp SOP tests passed across processes. Package integrity, environment probes, version history, update conflict, rollback and bootstrap failure tests passed. A uv regression fixture initially omitted the runtime's cache ownership recorder. Including that production file allowed the no-system-uv/Python test, cache-free reuse and Windows exit-code propagation checks to pass.

The neutral project's installed UEEditor MCP also resolved project and engine definitions through clangd, rebuilt the same compile database, and passed the IDE diagnostic check with zero errors. Native Epic discovery returned 106 toolsets. The bound editor produced a viewport PNG and a PIE recording with its timeline and log. The local machine had an existing UE installation and LLVM.

The Windows release acceptance suite passed all eight stages on a second independent fixture, including preservation of hand-edited placement and material history, repeated attachment and recovery into a new Git/LFS checkout. The recovered project built its editor target and passed seed PIE, report `8a51d8328a6b437f9a5435eea86d82a0`. On the hosted runner, a long-path test had searched for obsolete readiness text. The regression now writes its own unique record and checks the same ID from another process. That check also passed locally with a 235-character project directory.

## Cold Windows dependency installation

A disposable Windows Server Core 2022 container received the WorkBuddy ZIP and the PowerShell test driver. The preflight recorded empty tool and installation-footprint lists and the WorkBuddy digest above. Its normal client entry point installed uv 0.13.10, CPython 3.11.9, Git for Windows 2.56.1.2 with LFS 3.8.1, loopback Gitea, Microsoft Build Tools, Windows SDK 10.0.26100.0 and .NET Framework SDK 4.8. MSVC 14.52.37029 compiled, linked and ran a native probe. Six project checks passed before the absent engine returned `engine-required`. This was a real installation as the container administrator. Interactive Windows desktop elevation and UE compilation with that newly installed compiler have separate evidence requirements. [Hosted run and downloadable receipts](https://github.com/yangskin/PlayableRelay/actions/runs/47273822520)

Microsoft Installer could not export the component selection for the new Build Tools instance in the container. The ownership check consequently withheld automatic removal of that instance. The container was discarded after evidence collection. The install and compiler probe succeeded.

## Distribution

The four client ZIPs, the initialization ZIP and the client checksums were downloaded from the private draft release. Independent builds matched the downloaded bytes. Tests ran on the downloads, including native Codex and Claude Code discovery. Hosted Windows regression on future matching releases downloads these same asset types before testing.

The hosted Windows regression passed on candidate source `0dacf328ed1f2ecdda66ed1b5aeab382a2299224`, including the modified-payload check, long-path Memory readback, private Git/LFS recovery and client archive comparisons. [Final candidate regression](https://github.com/yangskin/PlayableRelay/actions/runs/47275826275)

## Remote WorkBuddy conversation

The operator delivered the client ZIP through a private asset-specific download link and verified its digest. WorkBuddy's scanner reported a safe result. After the user authorized the install, the dialog had closed and the skill appeared in the installed list. All five installed files matched the client 1.0.2 ZIP, including the pinned initialization archive.

In a new workspace the creator asked in ordinary language to prepare a first Unreal project and explain where to open it. WorkBuddy kept its default Hy4 flash model, selected `playablerelay-start` and ran the plan, provision and independent verification through the conversation. The operator used Computer Use for the conversation and read the resulting files for acceptance. WorkBuddy handed over `RelaySeed.uproject` and its design document directory. There was no further implementation action.

| Check | Readback on the remote desktop |
| --- | --- |
| Independent receipt | `Saved/PlayableRelay/environment-ready.json` recorded `action=verify-project`, `release=0.2.0.dev16`, `status=ready`, JSON `nextAction=null`, the verified manifest digest above and the existing absolute project descriptor. Receipt SHA-256 was `d3a06bc110627e96e075ecafe620dc0d5cb37c19c84204f48dcbf1e84a2d6708`. |
| Nine checks | Environment, project, SDD, skills, Memory, Git service, build, editor MCP and playtest each returned `passed`. |
| UE 5.9.0 CL 60738873 | Both runs of `PlayableRelay.Seed.Play` returned one success and zero failures. Provision run `394d871252ae40a1920a1c3d8de064ea` and verify run `eac801abcf564385862793e492ed9f73` each retained an index, automation log and screenshot. |
| Independent PIE evidence | The verify run's `index.json` had SHA-256 `1a9f78073ff445d58a24fa2d4e2c02f46df23176b7b11f09f9a77723129e753f`. Its `PIE.png` had SHA-256 `d34e75019f5a8ff6b00cfede5db914baa3ce6393046b98f556c355bb83b29eb0`. |

The first evidence check looked for separate files for each action. WorkBuddy had omitted the optional `-ReportPath`. Reading the canonical project receipt resolved the gap without rerunning any operation. Plan and provision were observed in WorkBuddy activity. The independent terminal result was verified from disk. The [field SOP](../../skills/playablerelay-remote-deploy/references/deployment-sop.md) includes both evidence locations.

## Published release

The private GitHub prerelease tag `v0.2.0.dev16` resolves to tested source `0dacf328ed1f2ecdda66ed1b5aeab382a2299224`. After publication, Windows PowerShell downloaded the pinned initialization ZIP by tag, checked its hash and installed it in a fresh directory. All four client ZIPs and their checksums were downloaded again. The imports matched independent builds, and native Codex and Claude Code discovery passed. The release includes the updated field SOP and incident ledger in the `field.2` ZIP with its checksum. [Release downloads](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev16)

The release-triggered Windows regression completed successfully at the tagged commit. Its client tests downloaded the published archives. [Post-publication regression](https://github.com/yangskin/PlayableRelay/actions/runs/47282442978)
