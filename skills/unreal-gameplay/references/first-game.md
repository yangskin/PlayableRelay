## First gameplay in a newly initialized project

After `task-begin`, before changing gameplay source, config or assets, run `.playablerelay/runtime/relay.cmd review-brief -ProjectDirectory "<project folder>"` from the project root. Verify the returned status for the current `Design/GameBrief.md`. A verified workspace already passed independent setup. An offline editor or an old setup checklist does not invalidate it.

| Review status | Next step |
| --- | --- |
| `draft` | Help the creator write a one-page goal, actions and feedback, scope, and observable acceptance. Review again. |
| `awaiting-confirmation` | Present the brief and its `briefSha256`. Use `confirm-brief` only after explicit approval of that revision. |
| `confirmed` | Wait for a separate instruction to begin. Use `start-implementation` for the same digest. |
| `implementation-started` | For a multi-step game, follow [SDD](../../unreal-sdd/SKILL.md) to plan before implementation. Continue through play and delivery. |

For each decision use the same runtime and folder with `-BriefSha256` and the creator's actual words in `-CreatorStatement`. Stop implementation on an error or unresolved status. Review again after a design edit. Keep ordinary maintenance and already approved work in their existing workflow.
