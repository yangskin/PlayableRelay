---
name: unreal-gameplay
description: Design, implement or debug game rules, actions, AI, progression and multiplayer authority.
---

# Build a gameplay change

For first gameplay in a new project, before source, config or asset edits read [brief decisions](references/first-game.md). Require `review-brief` to report `implementation-started` for the approved revision. Setup, samples and earlier approvals of another revision are insufficient.

Plan small playable goals. State who acts, when, what changes, what the player observes and how it resets if relevant. Test the riskiest assumption early. Continue the approved scope through delivery after setup checks and checkpoints. Pause for creator decisions or blockers. Missing evidence blocks only dependent conclusions. When evidence stops changing, record the gap and investigate another cause or independent goal.

1. Trace the trigger through its consumers. Compare GameMode, pawn, controller, Blueprint, component and placed overrides with C++ defaults. Check possession and the local player's input contexts.
2. Find all writers and readers of the affected value. Capture one timeline from intent through validation, state mutation, event and display. Narrow a regression to the first incorrect value or missing transition. Fix that boundary before adding retries, delays, duplicate checks or extra cached state.
3. Reuse the operation that owns all side effects. Changing a pawn pointer alone skips possession. Preserve existing input and designer tuning.

Choose one authoritative writer. If ownership is changing or uncertain read [lifetime and state](references/ownership.md). For input, sustained actions, cancellation or UI feedback see [implementation checks](references/actions.md).

Read [networked play and abilities](references/network-and-abilities.md) when the change involves replicated state, a client request, prediction, Gameplay Tags or the Gameplay Ability System (GAS). Use [the contested switch example](references/round-switch.md) for competing actions, repeated input or stale callbacks.

If a designer should control a gameplay value, follow the [Blueprint default workflow](../unreal-blueprint/SKILL.md#verify-a-gameplay-default). Trace the configured Blueprint class to the live instance. Prove a different target changes the result, then restore the intended value. A test of the built-in sample alone cannot establish the new behavior.

## Prove the change

Verify the delivered behavior on one revision. Leave enjoyment to the creator.

1. Check initial state, the transition and its observable result. Test rejection without side effects, repeats, limits, cancellation, reset or loading when relevant. Count grants and costs when duplicates matter.
2. Build only changed code. Compile edited Blueprints. Check persistence once on a clean reload without reapplying edits. In actual PIE on the target map, verify the intended input or AI path, resulting state change and visible player feedback separately. Repeat after restart, respawn or travel when the feature crosses that boundary.
3. For multiplayer, record the authority and each affected client's observations, including late join when applicable. Check which session types the bound tools can run. Report any unsupported setup as untested. A standalone run covers only standalone behavior.
4. Follow [validation](../unreal-validation/SKILL.md). Record the contract, owner, changed paths, target, test names, map, inputs, expected and observed values, evidence and remaining gaps in the project's task record. Distinguish automated checks, visual inspection and player feedback.
