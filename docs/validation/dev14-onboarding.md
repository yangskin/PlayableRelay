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

Use `tests/remove_environment.ps1` and `tests/managed_build_tools.ps1` for the isolated removal contracts. The dedicated Visual Studio uninstaller path used a recording fixture. The actual local Microsoft installations were pre-existing and returned `retained`. For real editor acceptance use `tests/acceptance.ps1`. For the real Memory decision check, point `tests/creator_brief_integration.ps1` at a disposable, verified workspace with its untouched seed brief. It restores the draft and leaves test decision records in that project's Memory.

These runs cover two Windows execution clients and the portable handoff format. A conversation-only client still needs an authorized Windows executor. An actual UI run is recorded separately by client and host. Player playtesting is voluntary.

## Remote Windows acceptance

On December 3, 2026 the remote Windows operator confirmed a plan against an older drawbridge QA deployment. The removal receipt reported 20 generated compiler files totalling 5,642,607,934 bytes. The existing player project, private Git history, Gitea data, installed engine and shared Microsoft tools were retained. The machine stayed online.

Computer Use opened a new WorkBuddy workspace on the remote host. The default Hy4 flash client reported its free quota was exhausted and displayed December 4 at 12:50:03 as the reset. The original conversation remains available for resumption. A dev14 deployment, PIE or creator decision in that WorkBuddy conversation has yet to be verified.

The operator read the reset time directly from the UI. A separate screenshot and the UI time zone were unavailable. A second, independent Windows executor used a different workspace and received the following results:

| Step | Remote receipt |
| --- | --- |
| Plan and deployment | The neutral project returned `planned`. Both provision and verification exited 1 with `editor_port_in_use` at the editor check. Port 55558 belonged to the survivor project handed to the player. Its editor stayed open. The first deployment log was `project-c24d54e07c5f4ec2a97ac03474dcbbdb.log`. |
| Independent PIE | The new project's UEEditor MCP stdio `project.test` ran `PlayableRelay.Seed.Play` on `/Game/Maps/RelayStart`. Run `d2d8f38019b24af1b027a50b02fd016b` passed one test with zero failures in 2.70 seconds. The native `index.json` and `automation.log` were retained on the test machine. |
| Creator decision | The unverified workspace returned `environment_required` on brief review. No confirmation, implementation start or cross-client Memory readback was recorded on that host. |
