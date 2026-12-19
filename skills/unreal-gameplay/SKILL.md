---
name: unreal-gameplay
description: Design, implement, debug or test Unreal Engine gameplay mechanics. Use for player actions, interactions, combat, abilities, inventory, objectives, spawning, match phases, AI decisions, progression, multiplayer authority or gameplay state shown in UI. Choose where rules live before editing C++ or Blueprints.
---

# Build a gameplay change

Start with the project's task and Memory instructions. Check `Design/Gameplay.md`, the active map and existing behavior. For a bug, reproduce one failing sequence before redesigning the mechanic.

## First gameplay in a newly initialized project

After `task-begin`, before changing gameplay source, config or assets, run `.playablerelay/runtime/relay.cmd review-brief -ProjectDirectory "<project folder>"` from the project root. Verify the returned status for the current `Design/GameBrief.md`. A working sample map and successful setup checks only establish the environment.

| Review status | Next step |
| --- | --- |
| `draft` | Help the creator write a one-page goal, actions and feedback, scope, and observable acceptance. Review again. |
| `awaiting-confirmation` | Present the brief and its `briefSha256`. Use `confirm-brief` only after explicit approval of that revision. |
| `confirmed` | Wait for a separate instruction to begin. Use `start-implementation` for the same digest. |
| `implementation-started` | Implement the approved scope. |

For each decision use the same runtime and folder with `-BriefSha256` and the creator's actual words in `-CreatorStatement`. Stop implementation on an error or unresolved status. Review again after a design edit. Keep ordinary maintenance and already approved work in their existing workflow.

## Trace one action

Write a short contract in the task record or existing spec. For example, "While the round is active, the first eligible player to reach the switch locks it until reset. A second press has no effect." Specify who can act, the preconditions, the state change, what each player observes, and what interruption or reset does. Keep unanswered design choices visible.

1. Trace the real trigger through its consumers. Check the map's GameMode override, selected pawn and controller classes, Blueprint overrides, component defaults, data and placed instances. Compare these with the C++ defaults. Check possession and the actual local player's input contexts.
2. Find all writers and readers of the affected value. Capture one timeline from intent through validation, state mutation, event and display. Narrow a regression to the first incorrect value or missing transition. Fix that boundary before adding retries, delays, duplicate checks or extra cached state.
3. Reuse the existing engine or project entry point that performs the complete operation. Trace its side effects first. For example, changing a pawn pointer alone skips possession work. Prefer the smallest change that preserves saved content, existing input and designer tuning.

If a designer should control a gameplay value, follow the [Blueprint default workflow](../unreal-blueprint/SKILL.md#verify-a-gameplay-default). Trace the configured Blueprint class to the live instance. Prove a different target changes the result, then restore the intended value. A test of the built-in sample alone cannot establish the new behavior.

For editor inspection or changes follow [project-bound editor access](../unreal-editor/SKILL.md). Verify the live instance, discover actions with `ue_actions_schema` and invoke through `ue_actions_run`. Search `project.native_search` by intent, inspect `project.native_schema` and use `project.native_call`. Combine available Epic tools. State the exact missing operation before using a schema-checked extension for that step. Stop on failed, denied or uncertain results. Never switch providers to retry or launch UE or scripts to bypass a gap. Read [asset conventions](../unreal-asset-naming/SKILL.md) before asset work.

## Choose ownership by lifetime

Pick one authoritative writer per fact. Use the existing class hierarchy. A small standalone mechanic may need just one actor with a few fields.

| Fact or responsibility | Usual home | Check |
| --- | --- | --- |
| Rules, spawn eligibility, phase transitions, win decision | GameMode or a server-side rules object | GameMode exists only on authority. Verify the active class and restart path. |
| Shared phase, score, clock deadline | GameState or a relevant replicated actor | Can a new observer reconstruct current play without old events? |
| Player identity, team or score that survives pawn replacement | PlayerState | Define the reset, travel and reconnect policy explicitly. |
| Player intent, possession and private interaction | PlayerController and current input component | Other clients cannot rely on having this controller. |
| Movement, damageable body, a world interaction | Pawn, Character, world actor or a reusable ActorComponent | Decide which state dies with the actor and which follows the player. |
| AI decision | Existing AIController, behavior tree or StateTree | Route AI actions through the same rule checks as player actions. Abort outstanding work on target loss. |
| World registry, per-player settings, session services | World, LocalPlayer or GameInstance subsystem, respectively | Match the scope. A GameInstance is local to its process and game instance. Keep world references out of longer-lived storage. |
| Progress across process restarts | Project save system or SaveGame | Store stable IDs and a schema version. Test load, migration and missing content. |

Read [networked play and abilities](references/network-and-abilities.md) when the change involves replicated state, a client request, prediction, Gameplay Tags or the Gameplay Ability System (GAS). Use [the contested switch example](references/round-switch.md) for competing actions, repeated input or stale callbacks.

## Implement the rule

- Put gameplay invariants, state changes and a small command/query API in [C++](../unreal-cpp/SKILL.md). Preserve working [Blueprint](../unreal-blueprint/SKILL.md) extension points for designer configuration, level wiring and feedback. Expose a pure query only if it has no side effects. Return a useful failure reason when the caller needs to distinguish outcomes.
- Keep authored definitions and per-instance state separate. Read the actual reflected fields, units, tag sources and overrides. Validate ranges, duplicate keys and references at load or authoring boundaries. Never write remaining charges into shared defaults. Use stable authored IDs or persisted instance IDs for saves and comparisons. Avoid labels, memory addresses and array positions as identity.
- For Enhanced Input, inspect the action's triggers, value type, mapping priority and consuming contexts. `Started` begins evaluation. `Triggered` can repeat while held. `Canceled` can occur before completion. A hold action must satisfy its trigger before committing. Remove only mappings and delegates owned by this feature. Handle lost possession and focus even if no release event arrives.
- For a one-step action, validate and update through one function on the game thread. For a multi-target operation, snapshot the participants, resolve conflicts in a specified order and check all prerequisites before irreversible writes. Define partial success or rollback if an external step can fail. Publish changes after state is consistent. Protect against reentrant listeners, duplicate delivery and stale work only where those can occur.
- Model sustained actions with explicit entry, completion, interruption and cleanup. Choose the intended clock for pause and time dilation. Prefer events and scoped timers for discrete changes. Use frame updates for continuous simulation, with the project's movement or physics path and a suitable time step. Never make timing depend on frame count.
- Feed the current snapshot and subsequent changes into a C++ FieldNotify ViewModel. Keep layout and bindings in a Designer-editable Widget Blueprint per [UI assembly](../unreal-ui-assembly/SKILL.md). Route UI actions back to the same commands. The mechanic must run without a viewport or widget.

## Prove the change

Select checks that can distinguish the old behavior from the new behavior.

1. Assert initial state, a rejected attempt with no side effects, a successful transition and its observable result. Include repeat, boundary value, cancellation, reset or load where relevant. Count costs, grants and notifications when duplicates matter.
2. Build the affected target, compile changed Blueprints and check saved overrides after reopening. In actual PIE, use the intended input or AI path on the target map. Check the state owner and the player's feedback separately. Repeat after restart, respawn or travel when the feature crosses that boundary.
3. For multiplayer, record the authority and each affected client's observations, including late join when applicable. Check which session types the bound tools can run. Report any unsupported setup as untested. A standalone run covers only standalone behavior.
4. Follow [validation](../unreal-validation/SKILL.md). Record the contract, owner, changed paths, target, test names, map, inputs, expected and observed values, evidence and remaining gaps in the project's task record. Distinguish automated checks, visual inspection and player feedback.
