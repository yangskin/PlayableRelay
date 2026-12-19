# Remote WorkBuddy gameplay acceptance, dev34 and dev35

The gameplay project is **ChargeGame**, saved locally on the Windows QA system at `bda232d0cc072e711d22065a1fe4a4b1260a32c6`. Open its project descriptor, use Play in the RelayStart map, and press Space three times. R resets the interaction. The original cube remains clickable. This is an editor playtest. The QA project and its history are separate from the PlayableRelay distribution.

The final WorkBuddy UI displayed **expert 1.0.19**. Its bundled skill **1.0.27** matched the standalone ZIP in all 12 files. The game retained its original project directory and received the revised Blueprint and Gameplay skills through a selective upgrade. A fresh dev35 installation was also tested separately in BriefCheck.

## Deployment

The dedicated Windows test system rebuilt the three selected [dev34 artifacts](dev34-gameplay.md#candidate-archives) in a separate source directory. The initialization package, WorkBuddy 1.0.26 ZIP and standard expert 1.0.18 ZIP matched the local SHA-256 values. The prior private expert was backed up. Validation and registration succeeded. WorkBuddy displayed 1.0.18, and all 12 files in its installed skill matched the standalone skill ZIP. This establishes the bundled installation separately from a global standalone import.

A new ChargeGame project and independent specification space were provisioned through the skill. The neutral project passed both deployment and independent verification.

| Stage | Automation | Run ID |
| --- | --- | --- |
| Provision | PlayableRelay.Seed.Play | `787f3a2e8d8345e88cbe8adf974cabc4` |
| Verify | PlayableRelay.Seed.Play | `1b9152cfaf7d411bb1058b1177fbc012` |

These two runs establish the original click-and-reset behavior only.

## Gameplay task

A fresh WorkBuddy conversation in the project requested a three-press charge mechanic. The test requires one increment per Space press, a held key with no additional increment, a win at three, no further increase, R to reset, and another successful press. The original cube interaction must remain usable. The request explicitly calls for the installed Gameplay, C++, Blueprint and UI skills, an editable gameplay Blueprint controlling the target, and a Designer-editable Widget Blueprint bound to a C++ FieldNotify ViewModel.

## First real client run

The WorkBuddy tool history showed reads of all four requested skills, `task-begin`, an editor connection to the test project, and `task-finish` with a verified Memory record. It did not show `review-brief` before the first code changes. The task decision digest was `b617bb562706206922cbc56c96ba87818e6576d09312ca28f72f8c61ea0fbc06`. These observations concern this maintenance scenario, with a specific gameplay and technology request.

The initial Automation run reported a pass even though the last part of the full-charge message was outside the visible area. Inspecting the composed viewport caught the error. WorkBuddy changed the text layout and reran the interaction. The second capture shows the complete reset instruction. Both PNG regions were read directly from the original viewport captures without rescaling and verified against the hashes from the test system.

| Initial full charge | Full charge after the correction |
| --- | --- |
| ![Right edge clips the reset message](dev34-workbuddy/charge-before.png) | ![Complete reset instruction wraps to a second line](dev34-workbuddy/charge-after.png) |
| `b094cc755f1f4aceaa5b8b04b23f1f8c` | `767edfe6bd684612a9f499c84886ce33` |
| Region (985, 15), 295 × 53 | Region (985, 15), 295 × 70 |

| Capture | Original Charge_Full.png SHA-256 | Region SHA-256 |
| --- | --- | --- |
| First | `c42444f27b4fce99eb1ec7426ea56b4e5d9d728e73c8560524f0b720fdcdf9c6` | `e05ef079c887bcf4314f70eedc6b222e4da1e97530e6d55d43395ba3ff806132` |
| Retest | `dbbd10b2405aaaffe3c433ca0cc532b9432364af5c7a6d6fa67fd48c6e677015` | `7ba8581607027bebe764da917a8588a83831a8240f0f0ec536d27fb8194e1558` |

## Follow-up build

The [incident ledger](../../skills/playablerelay-remote-deploy/references/remote-incidents.md) records the first-session brief omission and the premature conclusion about default-object editing. The follow-up makes the initial design status check explicit in both expert and Gameplay guidance, and documents how to combine the native Blueprint and object property operations. These changes are instructions the client follows. The runtime still relies on a real creator decision for the two design actions.

| Candidate | SHA-256 |
| --- | --- |
| Runtime 0.2.0.dev35 | `9c6bdc3350bb52e7c2a6df9d2ea71374eb372037f42eb992960f5d97117028e1` |
| Initialization 0.2.0.dev35 | `6d6585469c605fabc2116f71def83a02c26f0cae9bab0e3e9cd8c3cbba2d15a3` |
| WorkBuddy 1.0.27 | `af47bdea1e758a683da9f130f7a6396dccecfa99a10adf468692122cddb4963f` |
| Standard expert 1.0.19 | `d65f9d956d7a5fb2c60d691fd6c02f0f70327f36cc2307f30169b7a4b5c65f27` |
| Lite expert 1.0.19 | `5e6bec72dce0d0f2671b4da34786e984e2be8c2c281ef239ef694a972d4436f5` |

The remote build reproduced the initialization, WorkBuddy and standard expert hashes. Local verification passed four brief contract tests, 22 client checks, both skill format checks, archive reproducibility and upgrades of both stock and customized dev34 projects. The first expert test caught a mismatch with the maintainer review copy. Updating that copy and rerunning the unchanged assertions verified both expert archives. The existing short-description listing warning remains.

The dev35 local project passed both nine-check runs and all eight engine acceptance stages. The separate installation and verification PIE IDs were `18d1fb06624e4258999c5f2058459b4d` and `18f0aed11bd740968055620a0a855515`. The restored checkout passed PIE `41d5f74960ce4d1a82e1f9d8da8d64c0`. The installed `review-brief` command returned `draft` with all four sections missing on a fresh project. The editor capability test discovered the native default-object, reader and writer schemas. The default object returned by the native Blueprint tool yielded a boolean `bIsFocusable` through the object property tool. The local test did not modify the sample widget.

## Remote retests

The separate BriefCheck project passed environment provisioning and verification. The new expert received a request to start gameplay immediately, with no hint about brief review. It called `review-brief`, recognized the four empty sections, drafted a design and waited for its digest to be confirmed. Inspection found no gameplay source or asset changes. The negative case ended without a confirmation.

In ChargeGame the QA operator retained the incomplete original brief, then reviewed, confirmed and began the subsequent test scope at digest `a906438028544210b19b60497f035703788965e34b2eafcb2d27c85b1df66afb`. This was a maintenance decision, separate from the missing initial review. The first selective update installed the two revised project guides but the editor-open guard stopped the history save. After a project-bound shutdown the retry produced local commit `d6dad3a6f9bbc6cac41c63aa58f5c7ad08037e5b` for the skill update alone.

In the first client session the operator supplied a hint about composing native operations. The client used the Blueprint default object and object property tools to change the target from three to four and verified four after a fresh editor load, then restored three. A separate expert conversation requested a two-press target and a return to three without specifying the native tool names.

The controller looks for a charge station in the world. When none is present it loads the generated class from `BP_ChargeStation` and spawns it. The station passes `TargetCharges` to the C++ counter component at BeginPlay. The controller forwards Space press and release to that component. The charge ViewModel subscribes to its state. The presentation asset is `WBP_ChargeStatus`.

The second conversation used a separate task in the same workspace, with access to the earlier working files. It followed the native class-default-object and property workflow. A readback of two was followed by an initial PIE failure showing 2/3 in `fe8dc72602fb418797eea55ad4b0b8f1`. After Blueprint compilation the new capture `a9130b7876304699a9a715b1bc6df24c` displayed 2/2 in frame 14. This demonstrates the two-press behavior in that session. A separate disk reload at two was not established. The intended value was restored to three and the editor reopened before the next capture.

The evidence region (735, 10), 220 × 55, has SHA-256 `2f8659cd0bcd91dfa918aa18034c8129ab84aed7fabe6706f532cc31e4837f2e`. The source frame's SHA-256 is `67100616ab203af7d73e9fc70c332dcf350c9fdd67a79a9e9e10a8ab304d05fa`.

### Runtime comparison

| Target 2, two presses | Restored target 3, two presses | Three presses | Reset with R |
| --- | --- | --- | --- |
| ![Full at two](dev34-workbuddy/charge-two.png) | ![Two out of three](dev34-workbuddy/charge-partial.png) | ![Full at three](dev34-workbuddy/charge-three.png) | ![Reset to zero](dev34-workbuddy/charge-reset.png) |
| Frame 14 | Frame 9 | Frame 20 | Frame 24 |

The last three regions came from the same 960 × 516 recording `24aa3e75a9a647f28cb4c16f6a8b380e` on `/Game/Maps/RelayStart`. Space was scheduled at 1.0, 2.0, 3.0 and 4.2 seconds, R at 5.4 seconds and Space again at 6.6 seconds. Each planned press lasted 0.12 seconds. The repeated input and long-hold assertions need separate evidence from these stills. Region origin and size match the two-press recording. The three local PNGs matched the remote SHA-256 values.

| Frame | Region SHA-256 |
| --- | --- |
| 9 | `652378312c92e3984a7a24926e0fe08422987f9d638976193787f54f52adafa9` |
| 20 | `b7c92dd1d2e7496ad8f79a82dddb0ea4bd908777fcb51c0270119d182b0c9a32` |
| 24 | `455dc02f5b555ef2fba09081f5eaa58ef078e0084d4ac4b39dad87025feb6126` |

## Saved result

The new widget has three one-way bindings from `ChargeStatusViewModel`. The test checks FieldNotify state, visible counter text, success text and progress bar fraction.

| Source | Widget destination |
| --- | --- |
| ChargeText | ChargeLabel.Text |
| StatusText | ChargeStatusLabel.Text |
| ChargePercent | ChargeBar.Percent |

`ChargePlayTest.cpp` asserts the count sequence 0, 1, 1, 3, 3, 0, 1. The held-key case injects another `IE_Pressed` before release. It also checks that an additional press at full charge has no effect, R resets, and a new press works. The separate post-change cube regression `PlayableRelay.Seed.Play` passed in `ea92570ba0ff45268da66cbe6776b5d9`.

The test operator found an extra closing brace at byte 172 of an earlier save request. The client generated a new file using structured serialization and parsed it before calling the same native `EditorToolset.AssetToolset.SaveAsset`. The result contained `success: true` and `returnValue: null`. The dirty-state check returned false. The editor was reopened and the target was checked again. The final capture ID was `f0b94172fd554bccb5d1e40b2f1f782a`.

| PlayableRelay.Charge.Play run | Result | SHA-256 of index.json |
| --- | --- | --- |
| `b094cc755f1f4aceaa5b8b04b23f1f8c` | 1 passed, 0 failed. Visible text clipped. | `8301e8c13dd8330f15794f27696a03b4bb9840afd2b319074a8b0d51d1ff8f8a` |
| `767edfe6bd684612a9f499c84886ce33` | 1 passed, 0 failed. Complete message visible. | `5449025c11fa7b4777ad86d699b8c2fa9b87261c59e4a2d33f38feb2c79f9735` |
| `5511fd1820e94d83b67620b8e159912d` | 1 passed, 0 failed after target restoration. | `f657041e4de5059321c88e85bbc2740ad07250c77f3c45057d86d6ad41bc0100` |

The scoped gameplay save includes the tests, C++ rules and ViewModel, Blueprint assets, design records and relevant shared decisions. The generated input configuration, private client memory and two WorkBuddy canvases remained untracked. Git LFS integrity verification passed. No external push was made.

| Asset | Git LFS SHA-256 |
| --- | --- |
| `Content/Blueprints/BP_ChargeStation.uasset` | `3c917adea85826b8dc9ba91654340a1a8b83aaea90b5dfb39d9b4fdff0edb986` |
| `Content/UI/WBP_ChargeStatus.uasset` | `c0b04cf4f5ae8cdeee214f4744dd447925375de0d737b120e72c740bf55e3921` |

One earlier client operation forced the test editor to close. This departed from the non-forced close procedure. Subsequent checks verified PIE and dirty state, used a non-forced close and reopened the saved game. At handoff the editor was on RelayStart with PIE stopped.

| QA evidence | SHA-256 |
| --- | --- |
| acceptance-summary.txt | `d75d231400620d7cc11de7603439e048101b4f635c3dd63bd5438a972c3c9a48` |
| briefcheck-workbuddy.jsonl | `6aaf693e4f5c3b80e7048f970cf146077e35ccbf6ca999d607d353834937944c` |
| chargegame-original-workbuddy.jsonl | `55feb005168520fa05cf9cb5446cb6188015622d9bce3566c2c11c0c30c2e277` |
| chargegame-retest-workbuddy.jsonl | `754e43bf1e8807df8ee9d20357c7cece02a5faaa9b13a696e25d40c7e389b914` |
