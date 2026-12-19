---
name: unreal-ui-assembly
description: Build or revise runtime Unreal UI, HUDs, menus and prototypes as editable UMG Widget Blueprints with C++ ViewModels and MVVM bindings. Use for component reuse, layout, controller navigation, texture replacement and matching an approved reference through repeated PIE captures.
---

# Build a screen the creator can edit

Apply this to game UI, including whiteboxes. Editor-only tools may use Slate. For review alone use [visual review](../unreal-visual-review/SKILL.md) without changing assets.

## Decide who owns each change

| Responsibility | Edit here |
| --- | --- |
| Visible hierarchy, child widgets, slots, anchors, styles, focus appearance and transitions | Widget Blueprint Designer and its animations |
| Presentation data and commands | C++ `UMVVMViewModelBase` with FieldNotify fields and callable actions |
| Binding paths, conversions and forwarding button events | WBP View Bindings and small Blueprint event graphs |
| Persistent state, validation and gameplay decisions | Existing C++ model, controller or subsystem |

**Keep the whole screen editable in Designer.** Do not paint it in a C++ HUD, assemble a page in Slate, rebuild the static tree in Construct or `RebuildWidget`, or bake a screen into a single image. Dynamic lists use Designer-authored entries. If a required control is missing, implement a reusable C++ UWidget or UUserWidget with exposed properties, events and a useful Designer preview. Place, size and style that control in the WBP. Keep custom drawing internal to that control.

## Before editing

- Identify the production entry point, local player, page states, data ownership and expected input. Inspect existing pages, shared components and manual overrides. Read [layout and input](references/layout-and-input.md) for assembly, cleanup, localization or art changes.
- **If implementing an approved visual target**, start the [reference loop](references/reference-loop.md) now. Freeze the target before editing and run it through recapture without waiting for a second request.
- Follow [Blueprint](../unreal-blueprint/SKILL.md) and [C++](../unreal-cpp/SKILL.md) for asset and code changes. Use UE 5.9 project stdio MCP, verify editor identity, discover schemas and use Epic tools first for each supported operation. New projects enable `ModelViewViewModel` and `EnhancedInput` at runtime and `BlueprintToolsets` and `MVVMToolset` for the editor. Preserve existing projects' plugin choices.
- Search for Widget Blueprint, `ListClassBindableFields`, `AddViewModelToWidget`, `CreateViewBinding`, `ListWidgetViewModels` and `ListWidgetViewBindings` by intent. Confirm actual signatures. Without an existing asset baseline stop that edit. If a write is unavailable, continue independent design work and list unwired paths. If readback fails after a write, report the uncertain state and do not repeat it.

## Wire an actual MVVM flow

1. Trace one state transition from its authoritative model to a visible field. Choose how the WBP gets the ViewModel. Create an instance for local presentation, or assign the owning player's instance explicitly when opened. Set initial data, retain it for the correct lifetime, and detach subscriptions on close. Avoid global state across players.
2. Expose typed `UPROPERTY(BlueprintReadOnly, FieldNotify)` fields with a category. Update via `UE_MVVM_SET_PROPERTY_VALUE`. Notify dependent computed fields when their inputs change. Expose commands with `UFUNCTION(BlueprintCallable)`. Build through the bound project and confirm reflected names before binding.
3. Assemble the WBP, then add its ViewModel source and bind in View Bindings. Default to one-way ViewModel to view. For example, bind `StatusText` (FText) to a TextBlock's Text. Forward the Retry button's OnClicked in Blueprint to the ViewModel's Retry command. Use two-way updates only for genuinely editable values with validation and feedback-loop protection. Avoid polling, repeated SetText calls and conflicting property bindings.
4. Compile, save only changed assets, reopen and read back widget slots, source creation mode, field paths, conversions and direction. Confirm designer tweaks survive reopening and runtime refresh.
5. Enter the real page in PIE. Check that the source instance exists even when the binding is enabled and compiles. For a manual source, assign the instance via `UMVVMView::SetViewModel` using the declared source name and check the result. Verify both the field and visible control at startup, after a model change and after reset. Designer placeholder text can mask a missing source. Test input back to the model and close/reopen without duplicate callbacks. Check relevant empty, disabled and failure states. With a reference, repeat the comparison after fixes and retest shared consumers.

Hand off the WBP path and exact Designer controls to adjust, C++ class and binding map, evidence for compilation, runtime updates, input and appearance, plus unresolved items. Keep these results separate.
