"""Check the initial map of a freshly provisioned, unmodified workspace."""
from configparser import ConfigParser
from pathlib import Path

import unreal

expected = "/Game/Maps/L_Empty.L_Empty"
config = ConfigParser()
config.read(Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_config_dir())) / "DefaultEngine.ini", encoding="utf-8")
maps = config["/Script/EngineSettings.GameMapsSettings"]
if any(maps[key] != expected for key in ("EditorStartupMap", "GameDefaultMap")) or "GlobalDefaultGameMode" in maps:
    raise RuntimeError("Unexpected startup map or game mode")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if world.get_path_name() != expected:
    raise RuntimeError(f"Unexpected loaded world: {world.get_path_name()}")
allowed = {"WorldSettings", "DefaultPhysicsVolume", "BuoyancyManager", "GameplayDebuggerPlayerManager", "AbstractNavData"}
placed = [a.get_actor_label() for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
          if a.get_class().get_name() not in allowed and a.get_name() not in {"Brush_0", "ChaosDebugDrawActor"}]
if placed:
    raise RuntimeError(f"Unexpected placed actors: {placed}")
unreal.log("PLAYABLERELAY_MAP_OK: empty editor and game defaults verified")
