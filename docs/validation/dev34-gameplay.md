# Gameplay and C++ guidance for UE 5.9

This local candidate uses UE 5.9.0, changelist 61469031, on Windows. It adds [Gameplay](../../skills/unreal-gameplay/SKILL.md) and expands [C++](../../skills/unreal-cpp/SKILL.md). The [project guide](../../seed/AGENTS.md) routes gameplay questions to the rules and ownership discussion before an implementation tool is chosen. The seed's gameplay, plugins and assets are unchanged from dev33.

## Engineering decisions

The source review found two identical copies of a C++ guide. Gameplay guidance was distributed across that guide, match phase design and data-driven ability documentation. The reusable parts were rewritten in English. Project classes, paths, launcher commands, network assumptions and specific game mechanics were left out.

| Decision | Application | Basis |
| --- | --- | --- |
| Separate decision, observable state and feedback | GameMode can decide a round on authority. GameState can expose its state. A local ViewModel presents it in a Widget Blueprint. Keep a small local interaction on its owning actor when that is sufficient. | [Game Mode and Game State](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine) |
| Match lifetime to the real owner | Clear timers and listeners at teardown. Replace pawn-scoped bindings on possession changes. Invalidate delayed work even when the owning player survives. | [Actor lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle) |
| Treat input as intent | Inspect trigger behavior before choosing an event. A hold can repeat, a canceled evaluation can end before completion, and input can disappear on possession loss. | Local engine header `InputTriggers.h` |
| Keep durable outcomes observable | Identify the authoritative writer, publish coherent state, initialize late observers from that state and avoid assumptions about ordering between different callbacks. | [Replicated object execution order](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine) |
| Adopt GAS when the project or design calls for it | Check the component, owner, avatar, grant handles, tags, effects and commitment point before changing an ability. Keep a basic interaction independent of GAS. | [Gameplay Ability System](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-the-unreal-engine-gameplay-ability-system), local `GameplayAbility.h` and `AbilitySystemComponent.h` |

## Checks on the instructions

- Both skill entry points passed the skill format validator. The portability audit checked 35 files across 17 skills against the runtime ZIP. It checks the English guidance, known project terms, local paths and packaged Markdown links for the portable skills.
- A separate identifier comparison examined 2,580 reference headers and identified 4,252 distinct type names by pattern. The only overlap, `EResult`, is a generic name also declared in UE runtime headers. The switch declares its own nested type and outcomes. The comparison is a lexical check.
- Independent read-only scenarios covered stale input after respawn, double rewards, late join and a proposed HUD rewrite, then a reflected component rename and a Game-target linker failure. The resulting plans separated grant counts from UI callbacks, preserved Designer ownership, checked saved subobject identity and investigated runtime dependencies. These were reasoning exercises.
- Two dev33 upgrade fixtures used `plan-update` followed by `update -Capability unreal-skills`. The stock guide acquired the navigation link. A modified guide retained its exact bytes. All four C++ and Gameplay files matched the candidate in both fixtures, the fresh project and the engine acceptance project.

## Local evidence

- `tests/environment.ps1`, `tests/package_updates.ps1`, all three `tests/history.ps1` groups and all eight bootstrap checks passed. The local Git LFS clone retained the installed Gameplay references and C++ guidance. The package comparison against dev33 found exactly three new files, all under the Gameplay skill. No content or executable game source changed.
- In a separate neutral project with its own specification space, both provisioning and independent verification passed nine checks at fixture revision `134f3e54ba0e57338bdf41cdbfdebb43e1b34ec6`. Both ran `PlayableRelay.Seed.Play` with zero errors and zero warnings. The report IDs were `836fd1f2b31a4b1fa5d20428578bc8e4` and `2831e23ba9ae47acaf16d580c537313a`.
- [Engine acceptance](../../tests/acceptance.ps1) verifies the installed [example](../../skills/unreal-gameplay/references/round-switch.md) against the release, extracts its C++ block and compiles it with [16 assertions](../../tests/gameplay_switch.inl) only in disposable projects. The first PIE log `e0c53ab68c7a45b48e8bf281604e54ef` recorded `PLAYABLERELAY_GAMEPLAY_SWITCH_OK`. The checks cover an invalid player, two identities competing, duplicate input, repeated and backward resets, stale and future requests, and a fresh winner. They execute before map load.
- All eight engine acceptance stages passed. All eight Automation logs in that suite had the switch success marker, and each test report had zero errors and warnings. The independent checkout at fixture revision `5fe79ebd240415a2bdcde5d96e92b46a088a68a1` retained the skill files, built and passed restored PIE run `8a2f80c3e15946e4b896a460a29c3227`.
- The separate PIE sequence on the seed map verifies possession, click-to-collect, visual state, FieldNotify text and restart via R. The composed frames from run `38c1a109733f4c61b54f8ba4b23e9c26` showed the cube and prompt, then the victory message with no cube, then the restored cube and prompt. The switch example is a rule test. It does not add a switch to the map.
- The project-bound C++ index resolved `HasWon` to `RelaySample.h` line 21 and `SetActorEnableCollision` to `Actor.h` line 1927. Clangd reported zero errors. The installed editor bridge separately emitted the existing C4996 deprecation warning for a rename flag in `UMGActions.cpp` line 350 during compilation.
- The four optional UI checker tests passed with regular Python 3.15.2 and 3.11.18. A separate attempt with the isolated embedded Python 3.11.9 failed the texture check because its import path excludes the sibling `verify_frames` module. Use the standard repository command `uv run --locked python tests/ui_assembly.py` for this suite. The UI checker files are unchanged from dev33.

## Native capability checks

[The UE 5.9 capability test](../../tests/ue59_project_capabilities.py) completed through the project-bound stdio connection. Discovery reported 120 toolsets, 2,357 tools and eight successful local probes. The test searched by intent, inspected 15 schemas and made six read calls through Epic Unreal MCP in the verified editor.

| Native read | Observed result |
| --- | --- |
| FindActors | One loaded target with the expected label and instance path |
| ListTagSources | Six sources, including the default INI source |
| FindAttributeSetClasses | Two engine test classes with 16 and two attributes respectively |
| GetWidgets | The expected variable text widget was present |
| ListWidgetViewModels | One project ViewModel |
| ListWidgetViewBindings | One enabled, compiled, one-way binding from `StatusText` to `StatusLabel.Text` |

The editor capture receipt was `b043ddbec8d64998a231bc704193f002` and the gameplay capture receipt was `86499cb4cc514e7c8eac61d1ecbe05ce`. The ability inspector, input injection and behavior tree operations were checked at schema level. The neutral project did not exercise a real GAS activation, networked clients, a dedicated server or a packaged Game target.

## Candidate archives

| Artifact | SHA-256 |
| --- | --- |
| Runtime 0.2.0.dev34 | `35716dda832a84223352c14efb092478b76ad378b28ab10b68fdde22b2835c3f` |
| Initialization 0.2.0.dev34 | `24143ef734158289bc41f54a9fea3694c9d1c7770e67790988ada09f4810945c` |
| WorkBuddy 1.0.26 | `2252c5350a07107ca239f56fd0110713623b5e7065708f7aa3daf406de9f64ac` |
| Standard expert 1.0.18 | `5ead2ce6010d6ced8b4cc9da2e882cd21c8c3aeca71d5966a24f084bd813664e` |
| Lite expert 1.0.18 | `5fb966ddefcef299687e2df35f5a1f96ff14ab304fafc9eb59cc8c606b9baed8` |

The release bundle test reproduced both runtime and initialization ZIPs. All 22 local client archive checks and both expert checks passed. The expert listing still warns about the existing 29-character description against a suggested 40–50 characters. The [remote WorkBuddy run](dev34-workbuddy.md) led to the [dev35 runtime](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev35) and [client 1.0.27 with expert 1.0.19](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.27). The table above records the earlier dev34 candidate.
