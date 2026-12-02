"""UE automation regression for explicit source-slot remapping after reimport."""
import importlib.util
import json
import os
import tempfile

import unreal

helper_spec = importlib.util.spec_from_file_location(
    'relay_slot_remap', os.environ['RELAY_SLOT_HELPER']
)
slot_helper = importlib.util.module_from_spec(helper_spec)
helper_spec.loader.exec_module(slot_helper)
project_root = os.environ['RELAY_JOINT_ROOT']
evidence_dir = os.path.join(project_root, 'Evidence')
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def import_variant(variant):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(project_root, 'Source', 'deck-' + variant + '-static.fbx')
    task.destination_path = '/Game/Bridge/Art'
    task.destination_name = 'SM_Joint'
    task.automated = True
    task.save = True
    task.replace_existing = True
    task.replace_existing_settings = False
    options = unreal.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.import_as_skeletal = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    options.import_materials = False
    options.import_textures = False
    options.static_mesh_import_data.auto_generate_collision = True
    task.options = options
    asset_tools.import_asset_tasks([task])
    mesh = unreal.load_asset('/Game/Bridge/Art/SM_Joint')
    assert mesh and task.imported_object_paths
    return mesh


@unreal.AutomationScheduler.add_latent_command
def joint_reimport():
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    assert unreal.EditorLevelLibrary.load_level('/Game/Maps/RelayStart')
    mesh = import_variant('v1')
    wood = unreal.load_asset('/Game/Bridge/Art/M_DeckWood')
    iron = unreal.load_asset('/Game/Bridge/Art/M_DeckIron')
    assert wood and iron
    mesh.set_material(0, wood)
    mesh.set_material(1, iron)
    body = mesh.get_editor_property('body_setup')
    body.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.StaticMeshActor, unreal.Vector(0, 0, 100)
    )
    actor.set_actor_label('JointReimportDeck')
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_material(1, iron)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False)
    unreal.EditorLevelLibrary.save_current_level()
    lights = []
    for level_actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if level_actor.get_component_by_class(unreal.LightComponent):
            lights.append({'actor': level_actor.get_actor_label(), 'class': level_actor.get_class().get_name()})
    assert lights, 'RelayStart has no light actors'
    camera = unreal.EditorLevelLibrary.spawn_actor_from_class(
        unreal.CameraActor, unreal.Vector(1000, -900, 650)
    )
    camera.set_actor_rotation(
        unreal.MathLibrary.find_look_at_rotation(camera.get_actor_location(), unreal.Vector(300, 0, 100)), False
    )
    camera.camera_component.set_editor_property('field_of_view', 42.0)
    result = {
        'map': '/Game/Maps/RelayStart', 'actor': actor.get_path_name(),
        'asset': mesh.get_path_name(), 'lights': lights,
        'camera_location': [1000, -900, 650], 'camera_fov': 42.0, 'variants': []
    }
    for variant in ('v1', 'v2'):
        if variant == 'v2':
            mesh = import_variant('v2')
            before_materials = [mesh.get_material(index).get_path_name() for index in range(2)]
            try:
                slot_helper.restore_static_mesh_materials_by_imported_slot(
                    mesh, component, {'Unknown': (wood, None)}
                )
                raise AssertionError('Unknown slots were accepted')
            except ValueError as error:
                assert 'restore' in str(error).lower()
                assert [mesh.get_material(index).get_path_name() for index in range(2)] == before_materials
            slot_helper.restore_static_mesh_materials_by_imported_slot(
                mesh, component, {'Deck_Stone': (wood, None), 'Deck_Brass': (iron, iron)}
            )
            unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False)
        assert component.get_editor_property('static_mesh').get_path_name() == result['asset']
        assert mesh.get_path_name() == result['asset']
        imported_slots = [
            str(slot.get_editor_property('imported_material_slot_name'))
            for slot in mesh.get_editor_property('static_materials')
        ]
        surface_name = 'Deck_Planks' if variant == 'v1' else 'Deck_Stone'
        trim_name = 'Deck_Iron' if variant == 'v1' else 'Deck_Brass'
        surface_index = imported_slots.index(surface_name)
        trim_index = imported_slots.index(trim_name)
        assert mesh.get_material(surface_index).get_path_name() == wood.get_path_name()
        assert component.get_material(trim_index).get_path_name() == iron.get_path_name()
        collision = str(mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag'))
        assert collision == str(unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        assert actor.get_actor_location() == unreal.Vector(0, 0, 100)
        for _ in range(120):
            yield
        screenshot = os.path.join(tempfile.gettempdir(), 'RelayJoint' + variant + '.png')
        assert not os.path.exists(screenshot)
        screenshot_task = unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, screenshot, camera=camera)
        assert screenshot_task.is_valid_task()
        for _ in range(3600):
            if screenshot_task.is_task_done():
                break
            yield
        assert screenshot_task.is_task_done() and os.path.isfile(screenshot)
        os.rename(screenshot, os.path.join(evidence_dir, 'joint-' + variant + '.png'))
        result['variants'].append({
            'name': variant, 'triangles': mesh.get_num_triangles(0),
            'asset': mesh.get_path_name(),
            'instance_mesh': component.get_editor_property('static_mesh').get_path_name(),
            'imported_slots': imported_slots,
            'surface_material': mesh.get_material(surface_index).get_path_name(),
            'trim_override': component.get_material(trim_index).get_path_name(),
            'surface_index': surface_index, 'trim_index': trim_index,
            'collision': collision, 'position': [0, 0, 100]
        })
    assert result['variants'][0]['triangles'] != result['variants'][1]['triangles']
    result['status'] = 'passed'
    with open(os.path.join(evidence_dir, 'joint.json'), 'w', encoding='utf-8') as report_file:
        json.dump(result, report_file, indent=2)
