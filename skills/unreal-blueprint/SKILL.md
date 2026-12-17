---
name: unreal-blueprint
description: Inspect and change Blueprint assets, components, class defaults and event graphs through the bound project editor.
---

# unreal-blueprint

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

For a graph edit, capture the affected nodes, pins, links and default values. Resolve functions against the actual parent class and check execution and data pin types before connecting. Re-read the resulting links after compilation. For UMG with MVVM, verify the view model assignment, binding direction and change notification on the live widget.

Identify the asset, parent class, references, defaults and affected instances. Preserve creator-tuned instance overrides. Search Epic BlueprintToolsets first for read, graph, compile and save operations. Use blueprint.refPath with the resolved object path for native compilation. Inspect each schema and supported node types before editing. Compile, check errors, save and reopen the asset. For behavior changes, verify the triggering event in the intended map. Report unavailable graph operations with the installed version and required action.
