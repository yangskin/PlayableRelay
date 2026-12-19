---
name: unreal-ui-assembly
description: Assemble editable UMG screens, HUDs, menus and prototypes in Designer with MVVM.
---

# Build a screen the creator can edit

Apply to game UI including prototypes. Keep the complete screen editable in Widget Blueprint Designer. Do not generate a screen in C++, Slate, Canvas or runtime Blueprint code. Place reusable C++ controls in Designer only for missing capabilities. Preserve manual edits and existing plugin choices.

| Responsibility | Edit here |
| --- | --- |
| Visible hierarchy, child widgets, slots, anchors, styles, focus appearance and transitions | Widget Blueprint Designer and its animations |
| Presentation data and commands | C++ `UMVVMViewModelBase` with FieldNotify fields and callable actions |
| Binding paths, conversions and forwarding button events | WBP View Bindings and small Blueprint event graphs |
| Persistent state, validation and gameplay decisions | Existing C++ model, controller or subsystem |

- Identify the production entry point, local player, page states, data ownership and expected input. Inspect existing pages, shared components and manual overrides. Read [layout and input](references/layout-and-input.md) for assembly, cleanup, localization or art changes.
- **If implementing an approved visual target**, start the [reference loop](references/reference-loop.md) now. Freeze the target before editing and run it through recapture without waiting for a second request.
- For data, events or binding changes read [MVVM wiring](references/bindings.md). Use FieldNotify, verify the live ViewModel source, paths and notifications. Report missing plugins and unwired paths.
- For a hierarchy-only edit inspect the existing tree first. Change the smallest subtree. Reopen after compile and save, compare layout, styles, slots and bindings. Test the real page in PIE with the target input method.

Hand off the WBP path and exact Designer controls to adjust, C++ class and binding map, evidence for compilation, runtime updates, input and appearance, plus unresolved items. Keep these results separate.
