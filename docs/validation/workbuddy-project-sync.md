# WorkBuddy project saves and synchronization

The WorkBuddy 1.0.4 ZIP used for acceptance has SHA-256 `59fef7b3c123b3aaa580615ea24a6f617028c7c45dceff8fbef591ca64d74190`. The bundled 0.2.0.dev16 initialization archive has SHA-256 `1ded15bc046bcb0c50c7428ef15738e71cc5fd407bf0b8e5eaea3d230062d2d3`.

## Local Windows regression

The distributed skill ran under Windows PowerShell 5.1 against a disposable private Gitea and independent Git checkouts. The test disabled interactive Git authentication and cleared the test checkout's author identity. A third, previously absent checkout was created through the distributed skill.

| Case | Observed result |
| --- | --- |
| Save and push after stopping Gitea | The scoped save succeeded locally with the fallback commit identity. Push restarted Gitea and the online and bare branch tips both matched `e6d71821ef2ed70b4902338b2d911153ab3925e6`. An unrelated staged file stayed staged. |
| Clone from a cold start | The skill restarted Gitea, fetched the branch including LFS and created the requested checkout. Repeating the clone to the same path returned `git_clone_destination`. |
| Publish from a second checkout and pull into the first | The second checkout used the remote name `origin`. From a stopped service it saved and pushed `75a5d5ad3405c8886a9433f3977fbefd56392861`. The original checkout pulled it after another stop. The new text and random 4 KiB LFS asset matched the writer's bytes. The unrelated staged edit survived. |
| Repeat a save after success | The receipt reported `unchanged` and the remote tip stayed at the same commit. |
| Divergence and a mismatched push URL | A rejected push retained the new local commit. The following fast-forward-only pull preserved both tips. A mismatched push URL returned `gitea_remote_mismatch`. |

To reproduce, run `tests/project_bootstrap.ps1` against the pinned init ZIP in a dedicated profile. Pass its evidence JSON and the WorkBuddy ZIP to `tests/client_git_transfer.py --bootstrap-evidence <json> --archive <zip>`. The test prints the path to the complete action receipts. Run `tests/client_gitea_recovery.py` on the same bootstrap fixture to exercise verification, missing storage, port conflicts and concurrent recovery.

A second run cloned the private repository with an empty local LFS cache after publishing a new random binary. The checkout contained the original binary bytes at commit `7d1a6ccfad797fa5d6519eca46038d3a115592e8`. In a separate process the field observer captured a test-injected graceful shutdown with exit code 0. The observer record identifies the service PID, parent PID and UTC exit time.

## Remote WorkBuddy field run

In the released 1.0.3 baseline, WorkBuddy used the default Hy4 flash model. It pushed `f7d76f8995202f5cea13e2c35cb3926729bdc707` from the original checkout. A separate checkout pushed `65c55cc355508392f0b5629bf40ee5bc583a58b2` with the first commit as its parent. The first save encountered a missing Git identity. The initial clone opened an interactive credential dialog. Both observations are in the [incident ledger](../../skills/playablerelay-remote-deploy/references/remote-incidents.md#saving-a-project-after-the-verification-command).

After the operator stopped the registered QA service, the original conversation received exactly **帮我把原工程的最新改动拉下来**. WorkBuddy recovered the service and pulled the second commit. Independent checks found the incoming note in the original project and the same full revision in both checkouts and the bare repository. The original untracked `Config/DefaultInput.ini` remained untracked with SHA-256 `61e3fb622f7ba0121c8036ac599acc7122bb3987a97b02b25ad13c56d5ce8e3a`. The independent observer retained the Gitea process handle and recorded exit code 1 on December 5 at 00:33:52 (UTC+08). The completed transfer remained present after the process exited.

The observer identified a PowerShell parent. Gitea started at 00:33:38.786 and exited at 00:33:52.772. The service log and Windows Application Error/WER contained no matching event during 00:33:30–00:34:30, and no available WorkBuddy record identifies a cleanup action for that PID. The shutdown entries at 00:32:25–26 match the earlier controlled stop. WorkBuddy displayed 1 minute 16 seconds for the operation. Its exact tool return timestamp is unavailable. The original observer and baseline acceptance JSON were transferred back and verified by SHA-256 (`b74d9a6b5a24a975b7fba2c1581c79b97d0e0950a11be8925e0eb32712528d93` and `fcb52798f281d73f5cf9610d422d94a9e00fd01e941d77885d0546117cfae0ed`, respectively).

On the same remote machine an independent Windows shell found the registered service stopped and its port free. The documented `git-service -ServiceAction setup` started the instance. A separate observer retained the process handle across the end of the setup command and a subsequent status check found the same process running. The original observation JSON has SHA-256 `0fd6dd3233bbb61e55298f4126bb8620c5da36b40616f52952c59bb214fdd621`. This control establishes that the executable can outlive its launching shell on the test machine. Attribution of the earlier WorkBuddy exit requires evidence from the WorkBuddy process itself.

The remote postmortem matched the December 4 21:22:12–13 Gitea shutdown entries (remote local time) to the deliberately injected verification outage. Neither Windows Application Error nor Windows Error Reporting contained a Gitea entry in the relevant window. The WorkBuddy evidence retained for that call records successful recovery followed by an absent service. It contains no specific cleanup event for the service PID. The exit time and exit code of that natural stop remain unknown. The redacted postmortem SHA-256 is `78b56b21a08a6e9f41971c161ac36fae8ee39939e4e5cb13cc884f2ecb919bb2`.

## WorkBuddy 1.0.4 remote conversation acceptance

On December 5, 2026, WorkBuddy opened the authorized test workspace containing the hash-verified project-level skill. The default Hy4 flash model received conversation requests. The test service was stopped before the first request.

A generic save request opened a Git sign-in dialog. The operator canceled the dialog without entering credentials. The model eventually pushed a change, but there was no candidate receipt for that attempt. A subsequent response appeared to stall and was interrupted after a commit had already been made. Explicitly referring to the workspace's installed `playablerelay-start/SKILL.md` let WorkBuddy push that commit. The operator asked for a different note to exercise a new save.

| Operation performed through the conversation | Independently checked result |
| --- | --- |
| Save one new note and sync the original project | The 1.0.4 `save-and-push` receipt reported `pushed`. The new commit was `e6a110f030090c091d3c52eeb38ae4da775a7014`. |
| Create a new working copy, then save and sync a different note from it | A `clone-project` receipt reported `cloned`. The copy's `save-and-push` receipt reported `pushed`. Its commit `51c26296f7854fb01dd244e2c77f59c72449a812` has the original project's new commit as its parent. |
| Pull the incoming change into the original project after Gitea stopped | The `pull-project` receipt reported `pulled`, `outcome=restarted` and one restart attempt. Both checkouts and the bare repository pointed to `51c26296f7854fb01dd244e2c77f59c72449a812`. The pulled note contained **这是另一份工程的交接记录。** The original `Config/DefaultInput.ini` remained untracked at its original SHA-256. |

Each of the four network action receipts recorded a cold restart, one startup attempt and one transfer attempt. For each save, the local commit matched the remote readback. The pull advanced from the first new commit to its child. The maintainer checked the original receipts against the independent summary after transferring the evidence bundle. The bundle SHA-256 is `58db452f5bc351a38b957ad541ae4f1ad20199fa83e6af63a7e9350aedfa9e2a`. The summary SHA-256 is `cc86a56cda1f5146c4838a7a48c19d7f2161d277c0bcaaec633dd14ced3218fa`.

## dev17 project directory discovery

On December 5, 2026 the operator opened the directory containing the .uproject in remote WorkBuddy 5.11.3. The registered game checkout had the stock dev16 runtime and received the candidate's project instructions and skills through `update -Capability unreal-skills`. The operator synchronized the upgrade commit, prepared one new on-disk design note and verified the registered test service was stopped. In a fresh conversation the creator's entire prompt was **帮我保存并同步**. The model remained at its default, Hy4 flash.

The first candidate passed the unassisted conversation. Local testing subsequently identified a Windows PowerShell 5.1 JSON array handling issue for multi-file saves. The final candidate also protects staged project guides during an upgrade. A second fresh conversation repeated the same single-message test with different content and the final candidate bytes.

| Final WorkBuddy check | Observed result |
| --- | --- |
| Tested runtime ZIP SHA-256 | `842e9751a174675c60365243aa7062cea7edfd1505990b6a320ebd6df1604b7d` |
| Baseline and new commit | `4ec867679516394d2aa1f0b5908e4e6f582a3903` was the direct parent of `ed7a98a8d49a4c08e1ac4bfeb7e60f82540be906`. |
| Scope | The only committed path was `Design/QA-navigation-final-20261205.md`. |
| Receipt | `save-and-push`, `pushed`, one service restart, one transfer attempt, matching local and remote revisions, and a null problem. The receipt SHA-256 was `2e36f2e47a49308676b9e01d0aa50d8a4f1157f2474221e04e63332f4738790c`. |
| Independent readback | The bare repository's main ref matched the checkout. The note's Git blob was `3122ac6c10d2398da49eefea4a6c68b3413c230a` in both places. Gitea had stopped again after the transfer, so the online readback was recorded by the action itself. |
| Editor scope | The clone lacked its local editor MCP dependencies. WorkBuddy disclosed that it could only verify the on-disk work. |

The operator observed WorkBuddy reading the project script. Its visible activity did not expose every command-line argument. No sign-in dialog appeared. A WorkBuddy daily memory note from the first run stayed outside the game commit. The maintainer received the original two summary JSONs and final transfer receipt, verified their individual digests and verified the ZIP SHA-256 `841b61f7893fb34dc61588269ad486b048cc9bfbfeaf2d10f6ba51a8ce04ff8e`.

The independent Windows bootstrap regression exercises a stopped, isolated Gitea using the final skill from a fresh clone, a two-path JSON selection and an unrelated untracked file. It checks the commit scope, parent and upstream revision. The native Codex discovery regression uses an empty profile to enumerate the twelve skills from the actual deployed project, including the exact project sync file. The four packaged client imports also passed layout, integrity, restricted-PATH and Windows handoff tests. Only WorkBuddy ran this conversational save-and-sync acceptance.

In the local test the final init ZIP produced a new neutral UE 5.9 project. Independent verification returned `ready` with all nine checks passed. The project-bound capability audit verified Memory instructions, clangd diagnostics, editor identity, viewport and gameplay capture. The previous-release upgrade regression rejected a staged rule edit, preserved a creator-owned Claude instruction file and verified that repeating the update left the commit unchanged.
