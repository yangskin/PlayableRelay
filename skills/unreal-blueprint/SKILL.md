---
name: unreal-blueprint
description: Inspect or patch Blueprint graphs, component templates, class defaults and widget bindings.
---

# Edit Blueprints with the creator

Resolve the exact asset, parent, loaded class and consumers. For live work follow [editor access](../unreal-editor/SKILL.md). Search Epic by intended outcome and inspect schemas. A different tool name alone is no gap. Stop on ambiguous ownership or an incomplete baseline.

- Before graph, function, component or input edits read [baseline and patch order](references/graphs.md). An empty graph export is inconclusive. Preserve manual layout, links and unrelated values. Check each result of a batch.
- For a Widget Blueprint use [UI assembly](../unreal-ui-assembly/SKILL.md) for the screen and [widget checks](references/widgets.md) for hierarchy or binding operations.

## Verify a gameplay default

Identify the effective owner first. Class defaults, component templates and placed instance overrides differ. For a class edit follow [default object readback](references/defaults.md). Inspect type, range and existing value before an authorized write. Compile, save only affected assets, reload and resolve the generated default object again. Compare the persisted property with the live instance and prove behavior in PIE. Restore temporary tuning and verify again.

## Verify and hand off

Compile dependents in order. Inspect structured errors, warnings and relevant MCP diagnostics. Re-read pins, links, defaults, hierarchy and bindings. Save only affected packages, reopen and compare to the intended change. Exercise the actual event in PIE, including input release or repeated entry where relevant. Verify a live ViewModel change reaches its widget. Report paths, affected graph regions, compilation, persistence, runtime evidence and open gaps separately.
