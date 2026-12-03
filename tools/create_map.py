"""Maintainer fixture used to create the seed map in an empty UE 5.9 project."""

import unreal

MAP = "/Game/Maps/RelayStart"
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

if unreal.EditorAssetLibrary.does_asset_exist(MAP):
    raise RuntimeError(f"Map already exists: {MAP}")
if not levels.new_level(MAP):
    raise RuntimeError(f"Could not create {MAP}")


def mesh_actor(label, asset_path, location, scale):
    mesh = unreal.load_asset(asset_path)
    if not mesh:
        raise RuntimeError(f"Missing engine asset: {asset_path}")
    actor = actors.spawn_actor_from_object(mesh, unreal.Vector(*location))
    actor.set_actor_label(label)
    actor.set_actor_scale3d(unreal.Vector(*scale))


mesh_actor("RelayCube", "/Engine/BasicShapes/Cube", (0, 0, 50), (1, 1, 1))
mesh_actor("Floor", "/Engine/BasicShapes/Plane", (0, 0, 0), (16, 16, 1))
actors.spawn_actor_from_class(
    unreal.PlayerStart, unreal.Vector(-400, 0, 100), unreal.Rotator(0, -8, 0)
)
sun = actors.spawn_actor_from_class(
    unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, -50, -25)
)
sun.get_component_by_class(unreal.DirectionalLightComponent).set_mobility(
    unreal.ComponentMobility.MOVABLE
)
if not levels.save_current_level():
    raise RuntimeError(f"Could not save {MAP}")
unreal.log(f"PlayableRelay created {MAP}")
