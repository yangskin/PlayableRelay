---
name: unreal-gameplay
description: Design, implement or debug game rules, actions, AI, progression and multiplayer authority.
---

# Build a gameplay change

For first gameplay in a new project, before source, config or asset edits read [brief decisions](references/first-game.md). Require `review-brief` to report `implementation-started` for the approved revision. Setup, samples and earlier approvals of another revision are insufficient.

Write a short contract in the task record or existing spec. For example, "While the round is active, the first eligible player to reach the switch locks it until reset. A second press has no effect." Specify who can act, the preconditions, the state change, what each player observes, and what interruption or reset does. Keep unanswered design choices visible.

1. Trace the real trigger through its consumers. Check the map's GameMode override, selected pawn and controller classes, Blueprint overrides, component defaults, data and placed instances. Compare these with the C++ defaults. Check possession and the actual local player's input contexts.
2. Find all writers and readers of the affected value. Capture one timeline from intent through validation, state mutation, event and display. Narrow a regression to the first incorrect value or missing transition. Fix that boundary before adding retries, delays, duplicate checks or extra cached state.
3. Reuse the existing engine or project entry point that performs the complete operation. Trace its side effects first. For example, changing a pawn pointer alone skips possession work. Prefer the smallest change that preserves saved content, existing input and designer tuning.

Choose one authoritative writer. If ownership is changing or uncertain read [lifetime and state](references/ownership.md). For input, sustained actions, cancellation or UI feedback see [implementation checks](references/actions.md).

Read [networked play and abilities](references/network-and-abilities.md) when the change involves replicated state, a client request, prediction, Gameplay Tags or the Gameplay Ability System (GAS). Use [the contested switch example](references/round-switch.md) for competing actions, repeated input or stale callbacks.

If a designer should control a gameplay value, follow the [Blueprint default workflow](../unreal-blueprint/SKILL.md#verify-a-gameplay-default). Trace the configured Blueprint class to the live instance. Prove a different target changes the result, then restore the intended value. A test of the built-in sample alone cannot establish the new behavior.

## Prove the change

Select checks that can distinguish the old behavior from the new behavior.

1. Assert initial state, a rejected attempt with no side effects, a successful transition and its observable result. Include repeat, boundary value, cancellation, reset or load where relevant. Count costs, grants and notifications when duplicates matter.
2. Build the affected target, compile changed Blueprints and check saved overrides after reopening. In actual PIE, use the intended input or AI path on the target map. Check the state owner and the player's feedback separately. Repeat after restart, respawn or travel when the feature crosses that boundary.
3. For multiplayer, record the authority and each affected client's observations, including late join when applicable. Check which session types the bound tools can run. Report any unsupported setup as untested. A standalone run covers only standalone behavior.
4. Follow [validation](../unreal-validation/SKILL.md). Record the contract, owner, changed paths, target, test names, map, inputs, expected and observed values, evidence and remaining gaps in the project's task record. Distinguish automated checks, visual inspection and player feedback.
