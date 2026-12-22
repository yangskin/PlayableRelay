# ViewModel sources and bindings

- Follow [Blueprint](../../unreal-blueprint/SKILL.md) and [C++](../../unreal-cpp/SKILL.md) for asset and code changes. Use UE 5.9 project stdio MCP, verify editor identity, discover schemas and use Epic tools first for each supported operation. New projects enable `ModelViewViewModel` and `EnhancedInput` at runtime and `BlueprintToolsets` and `MVVMToolset` for the editor. Preserve existing projects' plugin choices.
- Search for Widget Blueprint, `ListClassBindableFields`, `AddViewModelToWidget`, `CreateViewBinding`, `ListWidgetViewModels` and `ListWidgetViewBindings` by intent. Confirm actual signatures. Without an existing asset baseline stop that edit. If a write is unavailable, continue independent design work and list unwired paths. If readback fails after a write, report the uncertain state and do not repeat it.

## Wire an actual MVVM flow

Before the first build decide source creation, assignment and load timing together. Avoid loading UI from class defaults before its dependencies are ready. Verify saved bindings survive an editor restart when initialization order matters.

1. Trace one state transition from its authoritative model to a visible field. Choose how the WBP gets the ViewModel. Create an instance for local presentation, or assign the owning player's instance explicitly when opened. Set initial data, retain it for the correct lifetime, and detach subscriptions on close. Avoid global state across players.
2. Expose typed `UPROPERTY(BlueprintReadOnly, FieldNotify)` fields with a category. Update via `UE_MVVM_SET_PROPERTY_VALUE`. Notify dependent computed fields when their inputs change. Expose commands with `UFUNCTION(BlueprintCallable)`. Build through the bound project and confirm reflected names before binding.
3. Assemble the WBP, then add its ViewModel source and bind in View Bindings. Default to one-way ViewModel to view. For example, bind `StatusText` (FText) to a TextBlock's Text. Forward the Retry button's OnClicked in Blueprint to the ViewModel's Retry command. Use two-way updates only for genuinely editable values with validation and feedback-loop protection. Avoid polling, repeated SetText calls and conflicting property bindings.
4. Compile, save only changed assets, reopen and read back widget slots, source creation mode, field paths, conversions and direction. Confirm designer tweaks survive reopening and runtime refresh.
5. Enter the real page in PIE. Check that the source instance exists even when the binding is enabled and compiles. For a manual source, assign the instance via `UMVVMView::SetViewModel` using the declared source name and check the result. Verify both the field and visible control at startup, after a model change and after reset. Designer placeholder text can mask a missing source. Test input back to the model and close/reopen without duplicate callbacks. Check relevant empty, disabled and failure states. With a reference, repeat the comparison after fixes and retest shared consumers.

Hand off the WBP path and exact Designer controls to adjust, C++ class and binding map, evidence for compilation, runtime updates, input and appearance, plus unresolved items. Keep these results separate.

For a binding inventory use `mcp-status` with `{"check_editor":true,"inspect":{"kind":"bindings","asset":"/Game/UI/WBP_Menu.WBP_Menu"}}` and the actual resolved asset. Read full native lists when truncated. Verify live notifications separately.
