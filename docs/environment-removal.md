# Remove a development environment

Run the external initialization Skill or unpacked release on the Windows host. Keeping the entry point outside the target allows the executor to remove the target runtime and report the result.

| Action | What to expect |
| --- | --- |
| `plan-remove-environment -Scope Project -ProjectDirectory DIR` | Compare the project runtime with the trusted release manifest and inventory registered MCP dependencies. In a registered project with a matching Unreal Header Tool manifest, identify ignored Win64 object files, precompiled headers and module debug symbols. Report eligible paths, retained changes and byte totals. |
| `plan-remove-environment -Scope UserTools` | Inspect this Windows user's managed tools. Other local projects may need to provision these tools again. |
| `remove-environment` | Pass the same scope and directory and the reviewed `-PlanSha256`. Check `deletedBytes`, retained files and errors. Replan after changes or an interrupted cleanup. |
| `plan-remove-build-tools` | Identify the dedicated Build Tools instance created by a fresh online Relay installation, matching its recorded instance ID, version, location and exported Microsoft configuration. Existing or modified installations remain under their owner's control. |
| `remove-build-tools -PlanSha256 DIGEST -AcceptSharedImpact` | After explicit agreement, run the Microsoft uninstaller for that instance. It handles shared components and can request elevation or a restart. Review the result before continuing. |

Use an independently verified original release as `-ReferenceDirectory` with its `-ReferenceManifestSha256` when cleaning an older managed runtime. Obtain the manifest from the digest-verified published ZIP. A trusted reference can identify matching files in some older deployments. Unrecorded third-party caches, private Gitea data, local history, Memory and creator content stay with their owner. Space figures cover eligible file contents. Microsoft Installer manages component sharing, so its final disk impact is host dependent.

To use the project again, obtain the pinned initialization package and run `provision-project` with its original paths, then `verify-project`. Keep the cleanup and new verification reports for a deployment regression. The system installer operations use Microsoft's documented configuration export and instance-specific uninstall. [Microsoft command-line reference](https://learn.microsoft.com/en-us/visualstudio/install/use-command-line-parameters-to-install-visual-studio?view=visualstudio)


For UserTools scope, add `-IncludeDownloads` to include cached files matching the release locks, and `-StopGitService` to request shutdown of the reviewed private Gitea PID. Pass the same switches and plan digest to execution. The separately recorded standalone Python installation appears in the plan when its ownership inventory is available. Private repositories, configuration and service credentials stay on disk.
