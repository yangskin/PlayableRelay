---
name: unreal-gameplay
description: Design, implement or debug game rules, actions, AI, progression and multiplayer authority.
---

# Build a gameplay change

For first gameplay in a new project, before source, config or asset edits read [brief decisions](references/first-game.md). Require `review-brief` to report `implementation-started` for the approved revision. Setup, samples and earlier approvals of another revision are insufficient.

Group work by playable outcome. Check the riskiest assumption early. Collect independent issues in one play session, fix them together and continue through delivery. Missing evidence blocks only dependent conclusions. If evidence stalls, investigate another cause or proceed independently.

1. Trace the trigger through its consumers. Compare GameMode, pawn, controller, Blueprint, component and placed overrides with C++ defaults. Check possession and the local player's input contexts.
2. Find all writers and readers of the affected value. Capture one timeline from intent through validation, state mutation, event and display. Narrow a regression to the first incorrect value or missing transition. Fix that boundary before adding retries, delays, duplicate checks or extra cached state.
3. Reuse the operation that owns all side effects. Changing a pawn pointer alone skips possession. Preserve existing input and designer tuning.

Choose one authoritative writer. If ownership is changing or uncertain read [lifetime and state](references/ownership.md). For input, sustained actions, cancellation or UI feedback see [implementation checks](references/actions.md).

Read [networked play and abilities](references/network-and-abilities.md) when the change involves replicated state, a client request, prediction, Gameplay Tags or the Gameplay Ability System (GAS). Use [the contested switch example](references/round-switch.md) for competing actions, repeated input or stale callbacks.

If a designer should control a gameplay value, follow the [Blueprint default workflow](../unreal-blueprint/SKILL.md#verify-a-gameplay-default). Trace the configured Blueprint class to the live instance. Prove a different target changes the result, then restore the intended value. A test of the built-in sample alone cannot establish the new behavior.

## Prove the change

At delivery, reuse evidence from the current revision. Retest affected behavior after changes. Leave enjoyment to the creator.

1. Check initial state, the transition and its observable result. Test rejection without side effects, repeats, limits, cancellation, reset or loading when relevant. Count grants and costs when duplicates matter.
2. Batch C++ until a consumer needs it. Compile edited Blueprints. Verify persistence once. One target-map PIE run can show input or AI, state change and visible feedback together. Repeat after restart, respawn or travel only when relevant.
3. For multiplayer, record the authority and each affected client's observations, including late join when applicable. Check which session types the bound tools can run. Report any unsupported setup as untested. A standalone run covers only standalone behavior.
4. Use [validation](../unreal-validation/SKILL.md) for remaining gaps. Record meaningful outcomes, evidence and limitations together. Distinguish automation, inspection and player feedback.
