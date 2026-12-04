# WorkBuddy project saves and synchronization

The WorkBuddy 1.0.4 candidate SHA-256 is `59fef7b3c123b3aaa580615ea24a6f617028c7c45dceff8fbef591ca64d74190`. The bundled 0.2.0.dev16 initialization archive has SHA-256 `1ded15bc046bcb0c50c7428ef15738e71cc5fd407bf0b8e5eaea3d230062d2d3`.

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

The remote operator verified the complete 1.0.4 candidate archive and staged its contents in an isolated project-level WorkBuddy workspace. Opening that workspace displayed a trust prompt. The 1.0.4 conversation and independent file readback are pending at this checkpoint.

On the same remote machine an independent Windows shell found the registered service stopped and its port free. The documented `git-service -ServiceAction setup` started the instance. A separate observer retained the process handle across the end of the setup command and a subsequent status check found the same process running. The original observation JSON has SHA-256 `0fd6dd3233bbb61e55298f4126bb8620c5da36b40616f52952c59bb214fdd621`. This control establishes that the executable can outlive its launching shell on the test machine. Attribution of the earlier WorkBuddy exit requires evidence from the WorkBuddy process itself.

The remote postmortem matched the December 4 21:22:12–13 Gitea shutdown entries (remote local time) to the deliberately injected verification outage. Neither Windows Application Error nor Windows Error Reporting contained a Gitea entry in the relevant window. The WorkBuddy evidence retained for that call records successful recovery followed by an absent service. It contains no specific cleanup event for the service PID. The exit time and exit code of that natural stop remain unknown. The redacted postmortem SHA-256 is `78b56b21a08a6e9f41971c161ac36fae8ee39939e4e5cb13cc884f2ecb919bb2`.
