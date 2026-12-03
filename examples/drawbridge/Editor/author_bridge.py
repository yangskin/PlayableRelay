import unreal

asset_path = "/Game/Bridge/BP_Drawbridge"
map_path = "/Game/Maps/RelayStart"
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
if not assets.does_asset_exist(asset_path):
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.load_class(None, "/Script/RelaySeed.DrawbridgeActor"))
    bp = tools.create_asset("BP_Drawbridge", "/Game/Bridge", None, factory)
    if not bp:
        raise RuntimeError("Could not create drawbridge Blueprint")
    unreal.KismetEditorUtilities.compile_blueprint(bp) if hasattr(unreal, "KismetEditorUtilities") else None
    assets.save_loaded_asset(bp)
bp_class = unreal.load_class(None, asset_path + ".BP_Drawbridge_C")
if not bp_class:
    raise RuntimeError("Could not load drawbridge Blueprint class")
unreal.EditorLoadingAndSavingUtils.load_map(map_path)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for actor in actors.get_all_level_actors():
    if actor.get_actor_label() in ("Floor", "RelayCube"):
        tags = list(actor.get_editor_property("tags"))
        if "DrawbridgeDisabledSeed" not in [str(tag) for tag in tags]:
            tags.append("DrawbridgeDisabledSeed")
            actor.set_editor_property("tags", tags)
matches = [actor for actor in actors.get_all_level_actors() if actor.get_actor_label() == "BP_Drawbridge"]
if len(matches) > 1 or (matches and matches[0].get_class() != bp_class):
    raise RuntimeError("BP_Drawbridge label is duplicated or belongs to another class; preserve it for review")
if not matches:
    bridge = actors.spawn_actor_from_class(bp_class, unreal.Vector(0, 0, 0), unreal.Rotator())
    bridge.set_actor_label("BP_Drawbridge")
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
assets.save_asset(asset_path)
print("DRAWBRIDGE_AUTHORED blueprint=" + asset_path + " actor=BP_Drawbridge")
