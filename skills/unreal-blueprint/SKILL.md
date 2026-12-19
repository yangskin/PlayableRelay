---
name: unreal-blueprint
description: Create, inspect and edit Unreal Blueprints, K2 graphs, components, defaults, Enhanced Input, Widget Blueprints and UMG MVVM bindings through UE 5.9 project MCP. Compile, save and verify the affected behavior.
---

# Edit Blueprints with the creator

For game UI, start with [UI assembly](../unreal-ui-assembly/SKILL.md). Keep the view and MVVM bindings in a Designer-editable WBP, with gameplay and the ViewModel in C++. For new assets, check [naming and ownership](../unreal-asset-naming/SKILL.md).

## Resolve the target and capabilities

1. Follow the [editor workflow](../unreal-editor/SKILL.md). Verify the project, PID and `project.native_status` on the bound UEEditor MCP stdio service. Discover each action with `ue_actions_schema` before `ue_actions_run`.
2. Search `project.native_search` by intent, page through related tools and inspect each `project.native_schema`. Invoke `project.native_call` with the exact tool, argument types and matching access. Check the provider and native result. For native compilation use the resolved Blueprint object path in `blueprint.refPath` when the schema specifies it.
3. Combine native reads and writes. For a specific missing operation only, state the gap and discover an extension with `ue_actions_search` and its schema. A denied, failed or uncertain call cannot be retried through a different provider. Report unavailable actions. Never launch UE, execute an ad hoc script or parse binary assets to get around a gap.
4. Scope searches by package root, class and name. Resolve parent class, components, inherited defaults, referenced assets, placed overrides and dirty packages. Stop on ambiguity. Confirm the input action, trigger phase, mapping context, local player and priority before changing Enhanced Input.

## Capture the baseline

For an existing asset read the full relevant structure before mutation. For a new asset check collisions, create and compile the skeleton, then read it back. Record interfaces, variables, component hierarchy, functions, macros, dispatchers, graph names, node counts and topology. Preserve pin identifiers, types, links, defaults, comments and positions across the edit boundary. Include widget hierarchy, slot values, ViewModel sources and bindings for WBP work.

An empty graph DSL export is inconclusive. Cross-check counts and affected nodes with structural reads. Resolve contradictions before replacing or disconnecting anything. If the required baseline is unavailable, stop that edit.

## Patch in dependency order

- Edit the named asset in place. Keep creator-tuned values, inherited overrides and unrelated graph regions. Never recreate, overwrite, delete or save unrelated assets as a recovery tactic.
- Define final names, types, components, functions and events before adding callers. Resolve functions on the actual class and inspect reflected pins. Wire execution, then data and defaults. Preserve links crossing a moved selection. Keep latent work in a graph that supports it.
- Validate a patch when available. Treat batches as non-atomic. On failure inspect partial results, re-read the affected nodes and reconcile state before a corrected call. Stop on uncertain writes.
- Lay out only the changed flow left to right. Keep related logic together. Route crossing wires around nodes, separate overlaps and add short responsibility comments in the team's language after layout.

## Verify a gameplay default

1. Distinguish a class default from a component template or placed instance override. Trace the exact class the game loads, spawns or places. Check the reflected property name, type, allowed range and initial value. Preserve unrelated overrides.
2. Search Epic's catalog for **GetDefaultObject**, **GetProperties** and **SetProperties** separately. Inspect each schema. On UE 5.9, pass the Blueprint asset reference to `BlueprintToolsets.BlueprintToolset.GetDefaultObject`. Use its returned `returnValue.refPath` as `instance.refPath` for `EditorToolset.ObjectToolset.GetProperties`. Request just the relevant property names. Never guess the generated path.
3. For an authorized edit use `EditorToolset.ObjectToolset.SetProperties` on the same verified default object if supported. Where the schema types `values` as a string, serialize the property map as JSON once. Check the operation result and read back the property. A missing dedicated setter name alone does not establish a capability gap. On failure or uncertainty, resolve the current state before taking any further action. Never switch providers to retry.
4. Compile and save the affected Blueprint. Compilation can replace the generated class. Resolve its default object again after reloading, and compare the persisted value with the effective live instance. In a disposable test, choose a value different from the C++ default, exercise the changed behavior, restore the intended value, and repeat the check.

## Widget and binding edits

Search for Widget Blueprint, widget hierarchy, slot, ViewModel and binding operations separately. Create containers before children, then set parent-specific slots and expose bindable targets. Compile the C++ class before resolving its reflected fields. Assign the intended ViewModel instance, bind the correct direction and types, then re-read the tree, sources and binding paths. A plain property binding or a Tick update does not implement MVVM.

## Verify and hand off

Compile dependents in order. Inspect structured errors, warnings and relevant MCP diagnostics. Re-read pins, links, defaults, hierarchy and bindings. Save only affected packages, reopen and compare to the intended change. Exercise the actual event in PIE, including input release or repeated entry where relevant. Verify a live ViewModel change reaches its widget. Report paths, affected graph regions, compilation, persistence, runtime evidence and open gaps separately.
