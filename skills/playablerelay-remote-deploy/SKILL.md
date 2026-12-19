---
name: playablerelay-remote-deploy
description: Deploy a verified PlayableRelay package on an authorized remote Windows target.
---

# Remote deployment

Identify the target, execution and transfer channel, project and SDD space. Resolve paths there. Use the pinned initialization ZIP and trusted SHA-256. Verify both machines against it before extraction. Keep credentials private. Chat-only clients need an authorized Windows executor and actual results.

Read the [deployment SOP](references/deployment-sop.md). Use `scripts/Invoke-RelayRemoteDeployment.ps1` for planning, provisioning and verification, `scripts/Test-RelayPrivateGitRestore.ps1` for independent Git/LFS recovery, and `scripts/Export-RelayDeploymentEvidence.ps1` for evidence. Windows PowerShell 5.1 can start these. Use `-VerifyOnly` for an existing registered project. An online SDD must actually be written and read back using an authorized connector.

Keep new projects neutral. If UE 5.9 is missing, guide installation and resume with the same inputs and optional `-EngineRoot`. Honor Windows prompts and restart requirements. Require independent verify-project ready with nextAction null. Report Git/LFS, Memory, editor, build and PIE separately. Follow the deployed AGENTS.md for subsequent development including brief confirmation and explicit begin.

For failures use `scripts/Get-RelayDeploymentIncident.ps1` with the report and logs. To return evidence ZIPs through chat, use `scripts/Transfer-RelayEvidence.ps1` to describe, split, reassemble and verify the original file. For offline acceptance, `scripts/offline-sandbox/verify.py` uses a network-isolated Windows AppContainer. A dedicated disconnected VM can use `scripts/Test-RelayOfflineProject.ps1`. The SOP also explains WorkBuddy project Skill placement and the distinction between installation and actual client discovery.

Retain failures and retests in the [incident ledger](references/remote-incidents.md).
