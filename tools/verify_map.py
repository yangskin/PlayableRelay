"""Verify the deployed default world in a freshly opened UE 5.9 editor."""

from configparser import ConfigParser
from pathlib import Path

import unreal

expected = "/Game/Maps/RelayStart.RelayStart"
config = ConfigParser()
config.read(Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_config_dir())) / "DefaultEngine.ini", encoding="utf-8")
maps = config["/Script/EngineSettings.GameMapsSettings"]
if maps["EditorStartupMap"] != expected or maps["GameDefaultMap"] != expected:
    raise RuntimeError("Unexpected startup or game map in DefaultEngine.ini")

editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
world = editor.get_editor_world()
if world.get_path_name() != expected:
    raise RuntimeError(f"Unexpected loaded world: {world.get_path_name()}")

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
cubes = [actor for actor in actors if actor.get_actor_label() == "RelayCube"]
if len(cubes) != 1:
    raise RuntimeError(f"Expected one RelayCube, found {len(cubes)}")
mesh = cubes[0].static_mesh_component.static_mesh
if not mesh or mesh.get_path_name() != "/Engine/BasicShapes/Cube.Cube":
    raise RuntimeError("RelayCube is missing the engine cube mesh")
if not any(isinstance(actor, unreal.PlayerStart) for actor in actors):
    raise RuntimeError("Missing PlayerStart")
unreal.log("PLAYABLERELAY_MAP_OK: defaults, cube mesh and PlayerStart verified")
