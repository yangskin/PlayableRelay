"""Build and inspect edit history in the disposable acceptance project only."""

import os
from pathlib import Path

import unreal


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    root = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
    sentinel = root / "Saved" / "relay-acceptance-fixture"
    require(sentinel.is_file(), "Expected an acceptance project prepared by tests/acceptance.ps1")
    action = sentinel.read_text(encoding="ascii").strip()
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    cube, = [actor for actor in actors if actor.get_actor_label() == "RelayCube"]
    library = unreal.MaterialEditingLibrary
    asset = "/Game/RelayEdits/CubeColor"
    if action == "red":
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "CubeColor", "/Game/RelayEdits", unreal.MaterialInstanceConstant,
            unreal.MaterialInstanceConstantFactoryNew(),
        )
        parent = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
        library.set_material_instance_parent(material, parent)
        cube.modify()
        cube.static_mesh_component.modify()
        cube.static_mesh_component.set_material(0, material)
    else:
        material = unreal.load_asset(asset)
    require(material is not None, "Missing CubeColor material instance")
    if action in ("red", "blue"):
        names = list(library.get_vector_parameter_names(material))
        require(len(names) == 1, f"Expected one cube tint parameter, found {names}")
        tint = unreal.LinearColor(1, 0, 0, 1) if action == "red" else unreal.LinearColor(0, 0, 1, 1)
        # UE 5.8 updates the instance but leaves this setter's result false.
        library.set_material_instance_vector_parameter_value(material, names[0], tint)
        applied_tint = library.get_material_instance_vector_parameter_value(material, names[0])
        require(all(abs(getattr(applied_tint, ch) - getattr(tint, ch)) < .01 for ch in ("r", "g", "b")),
                f"Expected {tint} for {names[0]}, saw {applied_tint}")
        if action == "blue":
            cube.modify()
            cube.set_actor_location(unreal.Vector(0, 65, 65), False, True)
        require(unreal.EditorAssetLibrary.save_loaded_asset(material, only_if_is_dirty=False), "Save material failed")
        require(unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level(), "Save map failed")
    elif action == "inspect":
        location = cube.get_actor_location()
        require((location - unreal.Vector(0, 65, 65)).length() < 0.1, f"Lost hand-tuned location {location}")
        applied = cube.static_mesh_component.get_material(0)
        require(applied and applied.get_path_name() == material.get_path_name(), "Lost material reference")
        param, = library.get_vector_parameter_names(material)
        color = library.get_material_instance_vector_parameter_value(material, param)
        require(color.r > .99 and color.g < .01 and color.b < .01, f"Expected restored red, saw {color}")
    else:
        raise ValueError(action)
    unreal.log(f"RELAY_ACCEPTANCE_EDIT_OK {action}")


main()
