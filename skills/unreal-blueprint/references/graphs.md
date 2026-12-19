## Capture the baseline

For an existing asset read the full relevant structure before mutation. For a new asset check collisions, create and compile the skeleton, then read it back. Record interfaces, variables, component hierarchy, functions, macros, dispatchers, graph names, node counts and topology. Preserve pin identifiers, types, links, defaults, comments and positions across the edit boundary. Include widget hierarchy, slot values, ViewModel sources and bindings for WBP work.

An empty graph DSL export is inconclusive. Cross-check counts and affected nodes with structural reads. Resolve contradictions before replacing or disconnecting anything. If the required baseline is unavailable, stop that edit.

## Patch in dependency order

- Edit the named asset in place. Keep creator-tuned values, inherited overrides and unrelated graph regions. Never recreate, overwrite, delete or save unrelated assets as a recovery tactic.
- Define final names, types, components, functions and events before adding callers. Resolve functions on the actual class and inspect reflected pins. Wire execution, then data and defaults. Preserve links crossing a moved selection. Keep latent work in a graph that supports it.
- Validate a patch when available. Treat batches as non-atomic. On failure inspect partial results, re-read the affected nodes and reconcile state before a corrected call. Stop on uncertain writes.
- Lay out only the changed flow left to right. Keep related logic together. Route crossing wires around nodes, separate overlaps and add short responsibility comments in the team's language after layout.
