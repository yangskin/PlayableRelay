# Public one-sentence onboarding

## WorkBuddy download verification on December 8, 2026

The [installation guide](../../INSTALL.md) linked to WorkBuddy 1.0.12 but still quoted the digest of 1.0.11. The downloaded 1.0.12 ZIP matched the [release checksums](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.12/SHA256SUMS) and GitHub's asset digest. The correction leaves the released ZIPs unchanged.

The four client ZIPs reproduced byte for byte from the published [dev19 initialization ZIP](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev19). The Windows client tests checked the WorkBuddy download links and digest, local planning, tamper rejection, marketplace metadata and Codex discovery. The public installer passed installation, upgrade, reuse and edit preservation checks. This run did not exercise the WorkBuddy or hosted client interfaces.

## Windows acceptance on December 4, 2026

The public installation guide targets a Windows agent. It pins the installer to Git revision `7fc346656e0bb9e8805ee18eb69bf02e9750f4de` and SHA-256 `b88bd95ff558bc91a7eb83f4f5d07db07074eb3ead59a5f473d7a2f21683b4de`. The installer consumes the existing client catalog 1.0.2, SHA-256 `d1ade5e69a1f4e9ff155253db514cdafc93de2cd31f1e8437bc68751bd24ba59`, with runtime 0.2.0.dev16. [Public guide](../../INSTALL.md) · [Release and license](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev16)

| Check | Observed result |
| --- | --- |
| Public distribution | GitHub reported public visibility and SPDX license MIT. Anonymous requests fetched the repository, guide, license, exact installer and release catalog. |
| First installation | An isolated profile using Windows PowerShell 5.1 with only System32 on PATH installed the skill, reused identical files and planned without creating the target project. A damaged ZIP was rejected and a modified installed skill was preserved. |
| Clean Windows Server Core | A disposable Windows Server 2022 container reported empty tool and installation-footprint lists. The public launcher downloaded the catalog anonymously, provisioned the native toolchain and passed environment, project, SDD, skills, Memory and Git service checks. With no UE installed, the receipt returned `engine-required` and `provision-project` as the next action. [Hosted run and evidence](https://github.com/yangskin/PlayableRelay/actions/runs/47321259259) |
| Missing engine and resume | A deliberately missing UE root returned `engine-required`. Reusing the same registered project with UE 5.9 returned a fresh independent ready receipt, with nine passed checks and no next action. Seed PIE run `95dcefa2ea9647ea809e249bf0dd9a97` recorded one success and zero failures. |
| Codex conversation | A fresh local Codex CLI session using GPT-6.1 Terra at low reasoning effort received one Chinese sentence containing the public link and a new project path. It downloaded the launcher, installed the skill, deployed the project, independently verified all nine checks and handed back the correct `.uproject` and receipt. Seed PIE run `bdd39ccb88c949a997e0fda993cb774e` recorded one success and zero failures. |
| Remote WorkBuddy conversation | On two separate new projects, default Hy4 flash read the public guide and used its already installed native 1.0.2 skill. The first run recovered a stopped loopback Git service and verified successfully. In the second, the client reported a policy block on executing the downloaded launcher and completed the native route. Its on-disk independent receipt recorded nine passed checks, `ready` and no next action. Seed PIE run `9620620dbb144b44974f7280fb129596` recorded one success and zero failures. |

The second WorkBuddy receipt has SHA-256 `653e4a55af1536c9add5adffe25caa1fa8395a3c989fbccb6b91d4fc45600ae9`. New WorkBuddy users obtain the native ZIP through its scan and install dialog. The [earlier native import](scaffold-dev16.md) tested the identical bytes. Anonymous downloading was rechecked after public release. [Incident and recovery](../../skills/playablerelay-remote-deploy/references/remote-incidents.md)

A separate Codex app-server process loaded the completed workspace and returned `playablerelay-start` as an enabled user skill from the installed personal directory. The clean Windows run's evidence archive has SHA-256 `034da02dc89944f5d64622a91c078dba670cce89388942b97fc0cb6d6a66bcda`.

The [Windows release regression](https://github.com/yangskin/PlayableRelay/actions/runs/47321205099) passed on the same launcher and runtime. The four client ZIPs reproduced the released bytes. This run exercised local Codex and remote WorkBuddy conversations. Hosted ChatGPT and Claude UI sessions were outside this run. Copilot testing was excluded by request.

The Codex project's canonical ready receipt has SHA-256 `b2ac52ebc2403ad656d025eea872ca2f96c873a9c10ef3b9692b8456774851be`. The separate recovery fixture receipt has SHA-256 `583b979ddb36700364e7c4a0a1ae01ca409741f39291bbec5cf70db82f12da9d`. Both Windows desktop tests reused installed development tools and UE 5.9.

The recovery project's native UEEditor MCP exposed 106 engine toolsets, resolved project and engine C++ definitions, passed clangd diagnostics with zero errors, and produced viewport and recorded PIE evidence. Project Memory returned its guidance with LLM integration disabled. UE also generated an untracked `Config/DefaultInput.ini` on its first editor run in both new projects.

The restricted-PATH run exposed an unavailable `Get-FileHash` command. The public installer now uses .NET SHA-256 directly. A hosted Windows run also exposed equivalent short and long TEMP paths. The regression compares the installed file's identity across both representations. Two independent package builds reproduced the original dev16 initialization digest after the public README and offline runtime guide were separated.

## Managed Git recovery in client 1.0.3

The distributed WorkBuddy ZIP was extracted and exercised through its Windows PowerShell 5.1 entry point in disposable Windows profiles. The client's bundled init ZIP matched the published dev16 SHA-256. The native Codex catalog install and skill discovery checks passed. WorkBuddy's remote UI evidence above applies to 1.0.2.

| Injected condition | Observed result |
| --- | --- |
| Original service stopped before independent verification | The client started one process on the registered port. Git returned the original branch tip and a fresh LFS cache fetched the map with SHA-256 `1337db14ec98f2500373f81fc45505167ec611116993e009124caa0258d7c924`. Independent UE 5.9 verification returned nine passes and a null next action. Seed PIE run `5f82da9b730b4a18b075c7eab18c0e3c` recorded one success and zero failures. |
| Service exited during verification | In a separate fixture the test terminated the isolated Gitea process after the healthy preflight. The same client invocation retained the first connection error and log, started the original instance and rechecked Git/LFS. The deliberately missing engine returned its own `engine-required` result. |
| Healthy service or two concurrent clients after a stop | A healthy call reused the PID. Two independent processes converged on one PID and reported a total of one restart. |
| Occupied port, missing database, changed listen address or different remote | The client returned `gitea_port_conflict`, `gitea_storage_incomplete`, `gitea_config_mismatch` or `gitea_remote_mismatch` with zero startup attempts. The other listener remained available. The missing database stayed missing. |
| Local unpublished commit | Verification reported divergent tips. The test read back both original revisions and observed zero restart attempts. |

For reproduction, run `tests/project_bootstrap.ps1` with a fresh fixture and `-EvidencePath`, then run `tests/client_gitea_recovery.py --archive <WorkBuddy ZIP> --bootstrap-evidence <evidence.json>`. Pass `--engine-root <UE 5.9 root>` to include build, editor MCP and PIE. Schedule editor-equipped fixtures sequentially on the same host. Concurrent editor startup in this run returned `editor_open_in_progress` after Git had passed.

## Remote WorkBuddy 1.0.3 conversation and Gitea interruption

On December 4, 2026, WorkBuddy 5.11.3 loaded the released 1.0.3 skill in its native UI. The six installed files matched the ZIP. A new conversation in an empty workspace used the default Hy4 flash model. WorkBuddy deployed the UE 5.9 neutral project and also verified it during the initial conversation. The operator retained that first readiness receipt before injecting the outage.

| Observation | Evidence |
| --- | --- |
| Controlled stop outside the conversation | The test instance was already down after initial deployment. The operator started it, matched the registered endpoint and live Git HEAD to the project, then stopped it. The owning process exited and its registered port had no listener. |
| Single verification request | The operator sent exactly **帮我验证工程** to the same WorkBuddy conversation. WorkBuddy showed `outcome=restarted` and `attempts=1`. There was no operator restart after fault injection. |
| Independent readiness | The second on-disk receipt reported `action=verify-project`, `status=ready`, `nextAction=null` and nine passed checks. Its Git revision matched the live HEAD recorded immediately before the stop. |
| Actual PIE | `PlayableRelay.Seed.Play` ran with one success and zero failures. The recovery run ID was `6a2396e0eca8439ea9baf4068d98e98a`. |
| After the WorkBuddy command | The managed instance was stopped again. A separate HTTP Git read could no longer connect. A read-only check of the bare repository on disk returned the same HEAD as the pre-stop live read and the verification receipt. The cause of service exit was not established. |

The restart count comes from WorkBuddy's displayed response. The canonical project JSON records readiness, Git revision and the PIE report. The activity view did not provide a separate client JSON or full stdout containing the restart count.

The initial and post-outage project receipts have SHA-256 `6e5a9ec2abee31113ff87df40a5b369d0357b23611e128480af48cb8ea95d540` and `8ac8f050debd63acbc211b4412385268608a7945acb6da8f00ee1cddb45a9141`. The recovered run's PIE index has SHA-256 `0051b1f4746e2b1c64def815efa526b2af300da667d76ab2c74ce05752944b14`. The project receipt and PIE index were independently checked against their original remote digests. See the [native upgrade incident](../../skills/playablerelay-remote-deploy/references/remote-incidents.md#native-workbuddy-upgrade-from-102).

Later project saves, independent checkouts, Git LFS transfers and Gitea process observations are recorded in [WorkBuddy project saves and synchronization](workbuddy-project-sync.md).
