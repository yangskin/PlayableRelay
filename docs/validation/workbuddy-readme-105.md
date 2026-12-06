# WorkBuddy 1.0.5 on Windows with UE 5.9

## Inputs and isolation

The remote test used the [public README](https://github.com/yangskin/PlayableRelay/blob/0c6f19187340ae513ddbbc50c4dd8d21679e154d/README.md) and the [native WorkBuddy ZIP](https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.5/playablerelay-workbuddy-1.0.5.zip). The Windows test account already had Unreal Engine 5.9 and development tools. The operator used an empty workspace and a new conversation. The existing projects and shared toolchain stayed on disk.

| Artifact | SHA-256 |
| --- | --- |
| WorkBuddy 1.0.5 | `486de0ea61013abb6111d282e07eebb3a761d1706e1c8f4abfc6e166b8618747` |
| Embedded initialization ZIP 0.2.0.dev17 | `a3672ebe3d159d9e1bcc87d380d1265bd624d9af6c3ebb013a240f028de29062` |
| Runtime manifest | `c95c1dea7ee49a2604b47922b207d02b1bf5c52cbde4afd8d38774bbda5f113c` |

The first import over 1.0.3 passed the scan but left the older skill enabled. After the operator isolated the old test skill and verified an empty list, native import enabled 1.0.5. All seven distributed files matched the release. See the [incident record](../../skills/playablerelay-remote-deploy/references/remote-incidents.md#workbuddy-105-import-over-a-previous-installation).

## Deployment conversation

WorkBuddy 5.11.3 ran this test with Hy4 flash and default permissions. The operator checked the full model list, new-task selector, mode descriptions and custom model settings. The only visible Auto entry was in the Tencent Cloud Token Plan form for adding a model, which required an API key. The built-in modes had no confirmed Auto mapping. Auto remains untested on this installation.

The input recorded by Computer Use matched the Chinese README sentence character for character.

> 请按 https://github.com/yangskin/PlayableRelay/blob/main/INSTALL.md 在这台电脑搭好 UE 5.9 开发环境，独立验证后告诉我工程路径。

WorkBuddy detected the native skill and UE 5.9. The first provision stopped at `configure-mcp` with `project_configure_mcp_failed`. Windows returned `PermissionError: [WinError 5]` while renaming the staged dependency directory to `python-packages`. WorkBuddy attributed this to a lock, reported completing publication itself and retried within the same conversation. The exact cause and intermediate file operations remain unverified. The retry reached Memory checkpoint readback, private Git service setup and the UE build. The operator supplied no follow-up prompt or execution approval during deployment.

The UE 5.9 compiler emitted C4996 in `Source/RelaySeed/Private/SeedPlayTest.cpp` for the deprecated `APlayerController::InputKey(FInputKeyParams)` overload. The compiler recommends `FInputKeyEventArgs`. The seed uses the older overload for both simulated inputs.

The project-bound editor identified UE 5.9.0 build 60738873 and the new `RelaySeed.uproject`. WorkBuddy completed the deployment and independent verification from the single input. The separate `verify-project` receipt returned `ready` with a JSON null `nextAction`. Environment, project, SDD, skills, Memory, Git service, build, editor MCP and playtest all reported `passed`.

| Run | PIE report directory under `Saved/PlayableRelay/Reports` |
| --- | --- |
| Recovered provision | `42dd5fee3cb54793a0947c554ff3d694` |
| Independent verification | `978b578d02ca4cceb76e316047ce4bbd` |

Both runs reported an `index.json` and `PIE.png` in their respective directories. The independent run recorded one success and zero failures for `PlayableRelay.Seed.Play`. WorkBuddy returned the ready status, nine successful checks and the absolute project path in the conversation.

## Private Git and LFS round trip

The operator sent four follow-up requests through WorkBuddy in Chinese. Each request described a user action. The client chose the commands. The restore destination was a new sibling directory on the same Windows PC.

| Request | Receipt | Revision |
| --- | --- | --- |
| Add the first test record under Design, save and sync | `save-and-push` returned `pushed` | `0bf8679579244234d000ab6391e1867924b23f2d` |
| Restore from the local private repository and check the maps | `clone-project` returned `cloned` | First record |
| Write a different record in the restored copy and sync | `save-and-push` returned `pushed` | `75ead30ef7bea37ca26c66deda5194ede7d9dd0a` |
| Bring the original project up to date | `pull-project` returned `pulled` | Second record |

The restore used the loopback Gitea repository through the Git remote named `relay`. The second commit directly followed the first. Their only changes were `Design/测试记录.md` and `Design/还原副本验收记录.md`, respectively. The original checkout, restored checkout and Gitea bare repository agreed on the final revision. Neither checkout had tracked changes. The original retained untracked `.workbuddy/` and `Config/DefaultInput.ini`. These local files fall outside the committed snapshot.

The restored checkout passed `git lfs fsck`. The audit checked 23 tracked LFS paths covering 22 distinct object IDs. Their sizes and hashes matched the pointers. Independently, all 23 object IDs matched the corresponding bytes in the pinned release. The three map paths include the live project, its bundled seed and the bundled drawbridge example. The live and seed maps share an object. The live map in both checkouts measured 18,461 bytes with SHA-256 `1337db14ec98f2500373f81fc45505167ec611116993e009124caa0258d7c924`.

This exercise verified restoration of committed Git and LFS content on the same PC. The editor and PIE results above belong to the original project. The receiving machine verified the remote audit SHA-256 (`74f4f7ea8d9edf3dd0c1445cbe93c4015a5fd8747c553c6e5c4a72fcf91f8020`) and matched all 46 on-disk size and digest observations against the pinned release.
