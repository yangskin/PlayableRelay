# Public one-sentence onboarding

The public installation guide targets a Windows agent. It pins the installer to Git revision `7fc346656e0bb9e8805ee18eb69bf02e9750f4de` and SHA-256 `b88bd95ff558bc91a7eb83f4f5d07db07074eb3ead59a5f473d7a2f21683b4de`. The installer consumes the existing client catalog 1.0.2, SHA-256 `d1ade5e69a1f4e9ff155253db514cdafc93de2cd31f1e8437bc68751bd24ba59`, with runtime 0.2.0.dev16. [Public guide](../../INSTALL.md) · [Release and license](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev16)

## Windows acceptance on December 4, 2026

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
