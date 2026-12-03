# Native client acceptance

Client 1.0.1 wraps the released init 0.2.0.dev14. The checked input SHA-256 is `99663bfd7b7c72b9d54b72f95ab130f2ee483c777e18c83fdb5be0cf81bdf7be`. The [installation guide](../../clients/README.md) identifies each output. Tests ran on 2026-12-03.

| Surface | Observed evidence |
| --- | --- |
| Codex CLI 0.173.0-alpha.4.1 | Installed from a local marketplace into an isolated profile. App-server `skills/list` returned enabled skill `playablerelay:playablerelay-start` in a fresh workspace. |
| Claude Code 2.1.335 | Validated the local marketplace and plugin, installed the plugin into an isolated profile, and returned `playablerelay-start` in the native plugin component inventory. The Claude custom-skill ZIP was checked independently for its single skill folder. Claude.ai account upload remains untested. |
| ChatGPT plugin | The ZIP passed the official portable manifest JSON Schema and the onboarding skill passed format validation. An isolated Codex runtime installed and discovered the portable plugin using only its root manifest. The chat-only request was executed on Windows. ChatGPT hosted workspace upload remains untested. |
| WorkBuddy 5.11.3 | Native upload, safe scan, enabled 1.0.1, five matching installed files and discovery in the new-task selector. The default Hy4 flash quota blocked conversational execution. See the [remote incident ledger](../../skills/playablerelay-remote-deploy/references/remote-incidents.md). |

## Windows execution

The test supplied schema-1 requests for `plan-project`, `provision-project` and `verify-project` using the published chat handoff format. Windows PowerShell 5.1 executed them from the extracted ChatGPT package using one isolated game and SDD space. The engine was UE 5.9.0 CL 60738873. Each successful engine check ran `PlayableRelay.Seed.Play` through the project's UEEditor MCP and produced a screenshot. Objective automation recorded one success and zero failures per run.

| Stage | Result | Automation report ID |
| --- | --- | --- |
| Plan | `planned`, next action `provision-project` | — |
| Provision | `ready`, all nine checks passed | `579650eaa88e4726b1d907f1b446d5ad` |
| Verify | `ready`, all nine checks passed | `c6ecabd3289c46369288890b3756a072` |

On the remote Windows QA host, the operator ran the entry point from the enabled WorkBuddy 1.0.1 installation against a fresh project. The plan returned `planned`. Provision and independent verification each returned `ready` with nine passed checks. Each UE 5.9 `PlayableRelay.Seed.Play` report counted one success and zero failures. The provision report ID was `c5dc7dccd8ce4a29b6dec699183523a1` and the verify report ID was `72a366d093404f81832d09b9c62fb0f5`. The default model's quota still blocked conversational acceptance.

The archived remote deployment receipt has SHA-256 `3b711ca3553aaba7af806430a3f6b65d24cbc2819b9019d6790e347a2b57d175`. The independent verification receipt has SHA-256 `81ca07f5f9423efd4b0f8a863c5994442e927c9b2281a90dacfb7d6018293094`.

The first 1.0.0 candidate hit a Windows PowerShell path-length limit in its unpacking directory. The same long-profile test passed after the staging path was shortened. A subsequent full provision returned `ready`, then verification returned `DESTINATION_CONFLICT`. A bytewise comparison found one extra Python bytecode file and no missing or altered original files. Client 1.0.1 uses a separate temporary verified runtime per action. The two receipts above followed this fix on the same Windows project.

The archive regression builds all four outputs a second time and compares bytes. It validates the runtime pin, native formats, execution with a restricted PATH, chat handoff, repeated planning, rejected requests and a tampered archive. The standalone bootstrap regression passed all eight checks after the shorter staging path was introduced.
