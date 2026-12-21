# UE 5.9 project upgrade and serial setup

[Runtime dev43](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev43) and [clients 1.0.35 with WorkBuddy expert 1.0.27](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.35) come from `e411b106bc6c0a4ed0c5c060341ef85a69adb950`.

## Reproduced problems and checks

| Problem | Change | Evidence |
| --- | --- | --- |
| The dev42 skill updater missed an unchanged AGENTS.md from dev41. | Recognize the previous published guides after normalizing line endings. Preserve edited rules, staged changes and client guides. | The [Windows release run](https://github.com/yangskin/PlayableRelay/actions/runs/50877172496) exercised actual dev41 and dev42 packages. Both returned PROJECT_NAVIGATION_UPGRADE_OK. The remote control project updated its guide and 14 runtime files. A fresh stdio session listed serial in project.build. |
| A low-memory installation required a project-specific UBT configuration. An intermediate candidate accepted the serial option only through some entry points. | Forward `-BuildMode serial` from the public installer, start-project, initialize and relay to the bound build. The default remains force for independent setup verification. | The Windows bootstrap regression checks the default on first install and serial on resume. The released init ZIP passed provisioning and independent verify-project with the serial option through initialize.ps1 on a Windows UE 5.9 host. Both ran Seed.Play. |
| One project had two local actions added to the managed workflow module. | Keep the customization guard. Tell gameplay agents to leave managed tools intact. | The original plan identified the changed module. Its source and the local diff were preserved. No claim is made about who created it or whether either action was used. |

The [clean Windows install](https://github.com/yangskin/PlayableRelay/actions/runs/50877177364) and [isolated Memory Hub run](https://github.com/yangskin/PlayableRelay/actions/runs/50877183627) passed. The post-publication regressions downloaded and checked the [runtime](https://github.com/yangskin/PlayableRelay/actions/runs/50881524971) and [client assets](https://github.com/yangskin/PlayableRelay/actions/runs/50881554110). The remote machine reproduced the init ZIP, client catalog, WorkBuddy skill and standard expert hashes. Its local expert installation matched all 17 files and the UI showed 1.0.27. A version shown in the expert list does not establish the instructions inside a previously running conversation.

## Distinguish entry from gameplay

An earlier blinded game snapshot compiled on the original dev41 host in a separate directory with a one-action project limit. The previous 9666 and 5 exit sequence did not reproduce. Directory, host context and parallelism all differed, so the cause remains unresolved. The expected map, game mode and possessed pawn were present. An end screen was already visible at spawn. A restart and forward-input trial produced 11 samples with no pawn movement. The startup receipt succeeded and the gameplay check failed.

The active game workspace later produced evidence of four pickups. The first was recorded immediately after reset at the spawn position. Directional input and changing coordinates accompanied later pickups. These were separate versions and runs. Do not combine them into one acceptance result.

The earlier snapshot reused its existing build after the upgrade. The capture required the game map, while the active editor still held the neutral map. The request returned map_mismatch before input. There is no paired gameplay result for that snapshot.

## Independent test before the agent resumed

All 264 selected files matched before and after copying. A clean project binding used the released dev43 runtime, without the original project's customized MCP module. The serial build succeeded. No game source changes were made for this check.

- Run ef877173 recorded 1/5 before player input and 4/5 after holding W for about 2.8 seconds. The pose samples could not be aligned, so no precise distance is reported.
- Run 04e028f2 recorded forward input, a collision with the tail after reversing, the failure screen, restart with R, the automatic pickup at spawn and another progression to 4/5. The gameplay log corroborated the collision, reset and pickup sequence.
- The trial did not establish a fifth pickup, victory or a restart after victory. Enjoyment and control feel were outside this engineering check.

## Regression after an apparent win

The agent resumed the same conversation with a request to finish its next planned goal. Its earlier game log recorded five pickups, a win and a reset. A subsequent managed build on the original dev41 installation failed with exit 9666 followed by 5. Later edits and direct build attempts changed the files again. The winning frames cannot certify that later source.

We froze the later 264-file snapshot, verified the copy and ran a clean dev43 serial build (`16e0a6e1`). In actual PIE (`ef54f73a`), two forward runs separated by a restart both failed on the second pickup. In each case the pickup and collision appeared in the same frame. The game calculated a new segment's age from the segment count. It considered the segment active while the character was still inside it.

### Isolated repair control

Only a separate game copy changed. It enabled each new segment's collision after the character first left its volume. No specific gameplay rules were added to the framework or sent to the agent. Build `48b1d77f` passed. Run `662ec436` reached four pickups, recorded a real collision after reversing into a cleared segment, restarted and reached four again. Normal player inputs drove these runs with the game's test probe disabled.

Two turns missed the fifth pickup. On the same build, run `8deb93f9` used W, D and S to reach it from the side. The game logged five segments, zero remaining pickups and a frozen victory state. R reset the game and W brought the count back to four. The first pickup still occurred automatically at spawn. These two runs validate both endings and restarts for the repaired copy only. They do not establish a continuously following tail or an autonomous pass for the original agent.
