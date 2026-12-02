"""UE Python automation: two real rendered views of one actor in one level.

This switches two existing static mesh references; it does not claim reimport.
"""
import json
import os
import tempfile
import unreal

output = os.environ['RELAY_BRIDGE_RENDER_OUTPUT']
state = {}


@unreal.AutomationScheduler.add_latent_command
def compare_views():
    unreal.EditorLevelLibrary.new_level('/Game/Bridge/Art/ComparisonFixture')
    mesh_a = unreal.load_asset('/Game/Bridge/Art/SM_Deck_V1')
    mesh_b = unreal.load_asset('/Game/Bridge/Art/SM_Deck_V2')
    assert mesh_a and mesh_b
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0,0,100))
    actor.set_actor_label('ComparisonDeck')
    component = actor.static_mesh_component
    component.set_static_mesh(mesh_a)
    light = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0,0,800))
    light.set_actor_rotation(unreal.Rotator(-45,-35,0), False)
    light_component = light.get_component_by_class(unreal.DirectionalLightComponent)
    light_component.set_editor_property('intensity', 10.0)
    sky = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0,0,800))
    camera = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(1000,-900,650))
    target = unreal.Vector(300,0,100)
    camera.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(camera.get_actor_location(), target), False)
    camera.camera_component.set_editor_property('field_of_view', 42.0)
    rotation = camera.get_actor_rotation()
    state.update(actor=actor.get_path_name(), location=[0,0,100], camera_location=[1000,-900,650],
                 camera_rotation=[rotation.roll,rotation.pitch,rotation.yaw], fov=42.0,
                 light_class='DirectionalLight', light_intensity=10.0, skylight=sky.get_class().get_name(),
                 variants=[])
    # Give the unchanged world and materials time to settle before each capture.
    for label, mesh in [('v1',mesh_a),('v2',mesh_b)]:
        component.set_static_mesh(mesh)
        for _ in range(120):
            yield
        # The automation controller derives an artifact path from this name.
        # Keep it short enough for Windows PowerShell 5.1/UE path limits.
        filename = os.path.join(tempfile.gettempdir(), 'BR' + os.path.basename(os.path.dirname(output))[-8:] + label + '.png')
        assert not os.path.exists(filename), 'Temporary screenshot already exists'
        task = unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, filename, camera=camera)
        assert task.is_valid_task(), 'Screenshot request was rejected'
        for _ in range(3600):
            if task.is_task_done():
                break
            yield
        assert task.is_task_done(), 'Screenshot request timed out'
        assert os.path.isfile(filename) and os.path.getsize(filename) > 1000, 'Screenshot missing'
        destination = os.path.join(output, 'ue-preview-' + label + '.png')
        assert not os.path.exists(destination), 'Comparison output already exists'
        os.rename(filename, destination)
        state['variants'].append({'name':label,'mesh':mesh.get_path_name(),
                                  'materials':[component.get_material(i).get_path_name() for i in range(component.get_num_materials())],
                                  'file':os.path.basename(destination)})
    assert actor.get_actor_location() == unreal.Vector(0,0,100)
    state['status'] = 'passed'
    with open(os.path.join(output,'ue-visual-comparison.json'), 'w', encoding='utf-8') as f:
        json.dump(state, f, indent=2)
