"""Run a prepared, project-bound asset operation on the Unreal editor thread."""
import json
import os
from pathlib import Path
import re
import runpy

import unreal


def execute(run_id):
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Invalid live asset request")
    root = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
    folder = root / "Saved/PlayableRelay/AssetOperations" / run_id
    config = folder / "request.json"
    output = folder / "editor-result.json"
    request = json.loads(config.read_text("utf-8-sig"))
    if (config.resolve() != config or output.resolve() != output or output.exists()
            or Path(request["output"]) != output or request["run_id"] != run_id):
        raise ValueError("Unexpected asset request location")
    scripts = root / ".playablerelay/runtime/skills/unreal-asset-reimport/scripts"
    if request["operation"] == "reimport_static_mesh":
        # MCP can dispatch while Unreal pumps GameThread tasks during Mass processing.
        # Importing and saving in that stack would change entity composition reentrantly.
        def on_tick(_seconds):
            unreal.unregister_slate_post_tick_callback(handle)
            perform(request, scripts, config, output)

        handle = unreal.register_slate_post_tick_callback(on_tick)
    else:
        perform(request, scripts, config, output)


def perform(request, scripts, config, output):
    try:
        if unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor():
            raise ValueError("Stop PIE before running a live asset operation.")
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if request.get("map") and world.get_path_name().split(".")[0] != request["map"]:
            raise ValueError("Open the requested map in the editor before running this live operation.")
        if request["operation"] == "snapshot":
            key = "UNREAL_ASSET_SNAPSHOT_CONFIG"
            previous = os.environ.get(key)
            try:
                os.environ[key] = str(config)
                runpy.run_path(str(scripts / "snapshot_assets.py"), init_globals={"live_editor": True})
            finally:
                if previous is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = previous
            return
        if request["operation"] != "reimport_static_mesh":
            raise ValueError("Unsupported live asset operation")
        def dirty_packages():
            saving = unreal.EditorLoadingAndSavingUtils
            return {package.get_name() for packages in (saving.get_dirty_map_packages(), saving.get_dirty_content_packages())
                    for package in packages}

        before = dirty_packages()
        if request["destination"] in before:
            raise ValueError("Save the target mesh before live reimport.")
        flag = "Interchange.FeatureFlags.Import.FBX"
        previous = unreal.SystemLibrary.get_console_variable_int_value(flag)
        try:
            result = runpy.run_path(str(scripts / "static_mesh_reimport.py"))["execute"](request, live=True)
        finally:
            unreal.SystemLibrary.execute_console_command(world, f"{flag} {previous}")
        result["additionalDirtyPackages"] = sorted(dirty_packages() - before)
    except Exception as exc:
        result = {"status": "failed", "error": getattr(exc, "code", "live_asset_failed"), "message": str(exc)}
    temporary = output.with_suffix(".partial")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False)
    temporary.replace(output)
