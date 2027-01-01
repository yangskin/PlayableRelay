# dev14 creator onboarding and removal

## Local Windows acceptance

The Windows host used UE 5.9.0 CL 60738873. An independent QA project passed the Git service, native C++ toolchain and local Memory checks before the deliberately unavailable engine path returned `engine_required`. Resuming with the installed engine used the same registration and private Git repository.

| Check | Observed result |
| --- | --- |
| Removal from a compiled QA project | The reviewed plan and completed receipt both reported 5,718,453,647 bytes. The executor deleted 2,109 files, including ignored precompiled headers, objects, module debug symbols, and matching managed runtime and MCP files. The map digest and Git HEAD matched before and after. Project Memory remained accessible. |
| Reinstallation and fresh verification | Provision and verify each returned `ready` with 9 passed checks. `PlayableRelay.Seed.Play` passed once with zero failures in each run. Automation report IDs were `1a64c79a1a504939bca7fd10fd7cb3e4` and `e74aa12ded3446049d61f3951682e3a2`. The editor startup check preserved an offscreen editor belonging to another QA project. After verifying that project's identity and stopped PIE state, saving its packages and requesting a non-forced MCP shutdown, the checks completed. |
| Brief decisions across two Windows clients | The initialization Skill and the project runtime exchanged scoped UTF-8 JSON, rejected premature start and stale revisions, and recovered the original Chinese fixture decisions and exact digest from project Memory. The fixture used the local server with LLM disabled. |
| Existing workflows | Eight acceptance stages passed on the integration candidate, including independent Git/LFS recovery, rebuilding and real PIE. The separate no-engine and history regressions passed. The 235-character project path regression covered Memory and the project-bound command schema. |
| Reusable Skills and release acquisition | All 13 Skill entrypoints passed format validation. Nine reusable Unreal Skills and their 14 distributed files passed the source and ZIP inventory audit. A direct comparison against 10,957 distinct named UE assets at the pinned extraction source revision found zero exact identifier matches. Independent Windows checkouts using different supported Python distributions produced matching runtime, bootstrap, initialization and operations archives. |

Use `tests/remove_environment.ps1` and `tests/managed_build_tools.ps1` for the isolated removal contracts. The dedicated Visual Studio uninstaller path used a recording fixture. The actual local Microsoft installations were pre-existing and returned `retained`. For real editor acceptance use `tests/acceptance.ps1`. The historical decision checks above apply to dev14. For current reminder checks, point `tests/creator_brief_integration.ps1` at a disposable verified workspace with its untouched seed brief. It restores the draft. Test actual task continuity with `tests/task_memory_integration.py`.

These runs cover two Windows execution clients and the portable handoff format. A conversation-only client still needs an authorized Windows executor. An actual UI run is recorded separately by client and host. Player playtesting is voluntary.

## Remote Windows acceptance

On December 3, 2026 the remote Windows operator confirmed a plan against an older drawbridge QA deployment. The removal receipt reported 20 generated compiler files totalling 5,642,607,934 bytes. The existing player project, private Git history, Gitea data, installed engine and shared Microsoft tools were retained. The machine stayed online.

Computer Use opened a new WorkBuddy workspace on the remote host. The default Hy4 flash client initially reported that its free quota was exhausted and displayed December 4 at 12:50:03 as the reset. The workspace and conversation were kept for resumption.

The operator read the reset time directly from the UI. A separate screenshot and the UI time zone were unavailable. A second, independent Windows executor used a different workspace and received the following results:

| Step | Remote receipt |
| --- | --- |
| Plan and deployment | The neutral project returned `planned`. Both provision and verification exited 1 with `editor_port_in_use` at the editor check. Port 55558 belonged to the survivor project handed to the player. Its editor stayed open. The first deployment log was `project-c24d54e07c5f4ec2a97ac03474dcbbdb.log`. |
| Independent PIE | The new project's UEEditor MCP stdio `project.test` ran `PlayableRelay.Seed.Play` on `/Game/Maps/RelayStart`. Run `d2d8f38019b24af1b027a50b02fd016b` passed one test with zero failures in 2.70 seconds. The native `index.json` and `automation.log` were retained on the test machine. |
| Creator decision | The unverified workspace returned `environment_required` on brief review. No confirmation, implementation start or cross-client Memory readback was recorded on that host. |

### WorkBuddy completion in the original workspace

The creator-style request referenced the verified initialization Skill's `SKILL.md`, asked for local version history, and deferred game design. WorkBuddy used the neutral `MyGame/RelaySeed.uproject` with UE 5.9.0 CL 60738873. During the resumed conversation the UI displayed “均衡” and recorded credit usage. The operator observed the running task through remote Computer Use without changing its model or billing settings. The UI label alone does not identify the underlying model.

| WorkBuddy receipt | Result | SHA-256 |
| --- | --- | --- |
| Plan, 09:23:48 UTC | `planned` | `77b425a6c51114e4ceb99ca2a96af6803b78213248b37ed65bafd499d5679edb` |
| First provision | `configure-mcp` failed with WinError 5 while publishing staged dependencies | `10b5901cfaa52000f558fc5975938d5dc9bb2090791397f40f4d4547ece6ef6e` |
| First retry | `editor-mcp` failed while the listener was occupied | `6772dc4875a9f82558e336cbe091d89392b10765c868abaef2209bfd825b43f9` |
| Second retry, 10:08:25 UTC | `provision-project` returned `ready`, 9/9 checks passed | `ce5b52646b7c8cd7800c82ee4b4a600041e0ae7248af328ffe6c6d4a9e8241c0` |
| Independent verification, 10:11:04 UTC | `verify-project` returned `ready`, 9/9 checks passed | `d66d19be47c864cf587902cce66d18b85c5b81c2d5737a5ebdc5025e1dc785ef` |

Both ready receipts reported successful environment, project, SDD, Skills, Memory, Git service, build, editor MCP and playtest checks. Each ran `PlayableRelay.Seed.Play` on `/Game/Maps/RelayStart` through the target project's UEEditor MCP. Each engine report recorded one success and zero failures. The remote host retained the raw UE index, automation log and PNG for both runs.

| Step | UE run ID | index.json SHA-256 |
| --- | --- | --- |
| Provision | `0b4f0a446ddf4ca693945739525954d9` | `0507a038d6a3060e4a90d2dd702f75b2baec18258b38c3d044092c45000467e0` |
| Verify | `958394ae2cc94bdf8a268eaab37d9ba1` | `ba78b6eeffe2114087f29327155dbef95d3723360c2c65b30324c07e0435d35c` |

The game brief and permission to implement remain the creator's next steps in this workspace. [C07 field receipts and evidence digests](https://github.com/yangskin/PlayableRelay/issues/3)

The remote operator also verified the field classifier SHA-256 `ecff3c893df3e2eab80d93ddf6fadbab8b35169b25891a915ee00e5a1b68de87`. Windows PowerShell 5.1 classified the original configure-MCP failure as `mcp-dependency-publish-access-denied` and its session log as SHA-256 `6ca819785eeeb73da0591ffee50596aac2e95563f101a195e308f716a8c71075`. The same script classified the completed verify report as `no-incident`. Both processes exited 0.
