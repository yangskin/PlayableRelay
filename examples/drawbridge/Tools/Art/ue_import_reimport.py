"""UE 5.9 editor Python: import and check an isolated drawbridge fixture.

RELAY_BRIDGE_PROJECT is the temporary project directory. This script writes
Art/acceptance.json there, never edits the creator's existing project.
"""
import hashlib
import json
import os
import traceback
import unreal

root = os.environ['RELAY_BRIDGE_PROJECT']
source = os.path.join(root, 'Art', 'Exports')
report_path = os.path.join(root, 'Art', 'acceptance.json')
report = {'status':'running', 'engine_version':unreal.SystemLibrary.get_engine_version(), 'steps':[]}
assets = unreal.AssetToolsHelpers.get_asset_tools()
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)


def log(step, **values):
    report['steps'].append(dict(step=step, **values))
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


def import_fbx(filename, name, kind, skeleton=None):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(source, filename)
    task.destination_path = '/Game/Bridge/Art'
    task.destination_name = name
    task.automated = True
    task.save = True
    task.replace_existing = True
    task.replace_existing_settings = False
    options = unreal.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.import_materials = True
    options.import_textures = False
    if kind == 'static':
        options.import_as_skeletal = False
        options.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        options.import_animations = False
        options.static_mesh_import_data.auto_generate_collision = True
    elif kind == 'skeletal':
        options.import_as_skeletal = True
        options.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
        options.import_animations = False
    else:
        options.import_as_skeletal = True
        options.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        options.import_mesh = False
        options.import_animations = True
        options.skeleton = skeleton
        options.import_materials = False
    task.options = options
    assets.import_asset_tasks([task])
    paths = list(task.imported_object_paths)
    log('import', source=filename, requested=name, kind=kind, paths=paths)
    result = unreal.load_asset('/Game/Bridge/Art/' + name)
    if not result or not any(p.split('.')[0] == '/Game/Bridge/Art/' + name for p in paths):
        raise RuntimeError('Missing imported asset: ' + name + ' paths=' + str(paths))
    return result


def make_material(name, color):
    mat = assets.create_asset(name, '/Game/Bridge/Art', unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError('Material creation failed: ' + name)
    node = unreal.MaterialEditingLibrary.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 0)
    node.set_editor_property('constant', unreal.LinearColor(*color, 1.0))
    unreal.MaterialEditingLibrary.connect_material_property(node, '', unreal.MaterialProperty.MP_BASE_COLOR)
    # The same materials may be assigned to the skeletal bridge. Persist the
    # usage flag before cooking so its skeletal shader permutation is present.
    usage = unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH
    unreal.MaterialEditingLibrary.set_base_material_usage(mat, usage, True)
    if not unreal.MaterialEditingLibrary.has_material_usage(mat, usage):
        raise RuntimeError('Skeletal mesh material usage was not enabled: ' + name)
    unreal.EditorAssetLibrary.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


try:
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    unreal.EditorLevelLibrary.new_level('/Game/Bridge/Art/ArtFixture')
    wood = make_material('M_DeckWood', (0.31,0.12,0.045))
    iron = make_material('M_DeckIron', (0.09,0.12,0.15))
    stone = make_material('M_DeckStone', (0.48,0.39,0.28))
    brass = make_material('M_DeckBrass', (0.63,0.38,0.09))
    v1 = import_fbx('deck-v1-static.fbx', 'SM_Deck_V1', 'static')
    v1.set_material(0, wood); v1.set_material(1, iron)
    unreal.EditorAssetLibrary.save_loaded_asset(v1, only_if_is_dirty=False)
    v2 = import_fbx('deck-v2-static.fbx', 'SM_Deck_V2', 'static')
    v2.set_material(0, stone); v2.set_material(1, brass)
    unreal.EditorAssetLibrary.save_loaded_asset(v2, only_if_is_dirty=False)
    mesh = import_fbx('deck-v1-static.fbx', 'SM_Deck', 'static')
    bounds = mesh.get_bounding_box()
    log('bounds', minimum=[bounds.min.x,bounds.min.y,bounds.min.z], maximum=[bounds.max.x,bounds.max.y,bounds.max.z])
    assert abs((bounds.max.x-bounds.min.x)-600) < 2 and abs((bounds.max.y-bounds.min.y)-200) < 2, 'Unexpected axes or scale'
    assert abs(bounds.min.x) < 2, 'Hinge is not at the local origin'
    body = mesh.get_editor_property('body_setup')
    assert body
    body.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    collision_before = str(body.get_editor_property('collision_trace_flag'))
    tuned = wood
    assert tuned
    mesh.set_material(0, tuned)
    mesh.set_material(1, iron)
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(123,456,78))
    actor.set_actor_label('ArtFixture_Deck')
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_material(0, tuned)
    pos = actor.get_actor_location()
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    unreal.EditorLevelLibrary.save_current_level()
    original_path = mesh.get_path_name()
    triangles_before = mesh.get_num_triangles(0)
    log('tuned_before', asset=original_path, triangles=triangles_before, collision_mode=collision_before, material=mesh.get_material(0).get_path_name(), position=[pos.x,pos.y,pos.z])
    mesh2 = import_fbx('deck-v2-static.fbx', 'SM_Deck', 'static')
    pos2 = actor.get_actor_location()
    after = {'asset':mesh2.get_path_name(), 'triangles':mesh2.get_num_triangles(0), 'collision_mode':str(mesh2.get_editor_property('body_setup').get_editor_property('collision_trace_flag')),
             'material':mesh2.get_material(0).get_path_name(), 'position':[pos2.x,pos2.y,pos2.z],
             'instance_mesh':comp.get_editor_property('static_mesh').get_path_name(),
             'instance_material':comp.get_material(0).get_path_name()}
    log('mesh_reimport', **after)
    assert after['asset'] == original_path and after['instance_mesh'] == original_path
    assert after['triangles'] > triangles_before, 'The new appearance geometry was not applied'
    assert after['collision_mode'] == collision_before
    assert after['material'] == tuned.get_path_name() and after['instance_material'] == tuned.get_path_name()
    assert after['position'] == [123.0,456.0,78.0]
    sk = import_fbx('deck-v1-skeletal.fbx', 'SK_Deck', 'skeletal')
    sk_bounds = sk.get_imported_bounds()
    sk_min = sk_bounds.origin - sk_bounds.box_extent
    sk_max = sk_bounds.origin + sk_bounds.box_extent
    log('skeletal_bounds', minimum=[sk_min.x,sk_min.y,sk_min.z], maximum=[sk_max.x,sk_max.y,sk_max.z])
    assert abs(sk_min.x) < 2 and abs(sk_max.x-600) < 2 and abs(sk_min.y+100) < 2 and abs(sk_max.y-100) < 2, 'Skeletal pivot or axes differ'
    sk_materials = sk.get_editor_property('materials')
    assert len(sk_materials) >= 2
    sk_materials[0] = unreal.SkeletalMaterial(material_interface=wood, material_slot_name=sk_materials[0].get_editor_property('material_slot_name'))
    sk_materials[1] = unreal.SkeletalMaterial(material_interface=iron, material_slot_name=sk_materials[1].get_editor_property('material_slot_name'))
    sk.set_editor_property('materials', sk_materials)
    assert [m.material_interface.get_path_name() for m in sk.get_editor_property('materials')][:2] == [wood.get_path_name(), iron.get_path_name()]
    unreal.EditorAssetLibrary.save_loaded_asset(sk, only_if_is_dirty=False)
    skeleton = sk.get_editor_property('skeleton')
    assert skeleton
    unreal.EditorAssetLibrary.save_loaded_asset(skeleton)
    sk_file = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), 'Bridge', 'Art', 'SK_Deck.uasset')
    with open(sk_file, 'rb') as f: sk_hash_before = hashlib.sha256(f.read()).hexdigest()
    anim = import_fbx('deck-action.fbx', 'AN_Deck', 'animation', skeleton)
    before_anim = anim.get_path_name()
    before_skeleton = anim.get_editor_property('skeleton').get_path_name()
    before_pose = unreal.AnimationLibrary.get_bone_pose_for_time(anim, 'Hinge', anim.get_play_length() / 2, False).rotation
    before_rotation = [before_pose.x, before_pose.y, before_pose.z, before_pose.w]
    anim2 = import_fbx('deck-action-v2.fbx', 'AN_Deck', 'animation', skeleton)
    after_pose = unreal.AnimationLibrary.get_bone_pose_for_time(anim2, 'Hinge', anim2.get_play_length() / 2, False).rotation
    after_rotation = [after_pose.x, after_pose.y, after_pose.z, after_pose.w]
    log('animation_reimport', asset=anim2.get_path_name(), skeleton=anim2.get_editor_property('skeleton').get_path_name(), mesh=sk.get_path_name(), before_rotation=before_rotation, after_rotation=after_rotation)
    assert anim2.get_path_name() == before_anim and anim2.get_editor_property('skeleton').get_path_name() == before_skeleton
    assert max(abs(a-b) for a,b in zip(before_rotation,after_rotation)) > 0.03, 'Animation reimport did not change the keyed pose'
    assert unreal.load_asset('/Game/Bridge/Art/SK_Deck').get_path_name() == sk.get_path_name()
    with open(sk_file, 'rb') as f: sk_hash_after = hashlib.sha256(f.read()).hexdigest()
    assert sk_hash_after == sk_hash_before, 'Animation reimport changed the skeletal mesh file'
    log('animation_mesh_unchanged', sha256=sk_hash_after)
    light = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0,0,500))
    intensity = light.get_component_by_class(unreal.DirectionalLightComponent).get_editor_property('intensity')
    log('light', kind='DirectionalLight', intensity=float(intensity))
    assert intensity > 0
    unreal.EditorLevelLibrary.save_current_level()
    report['status'] = 'passed'
    log('complete')
except Exception:
    report['status'] = 'failed'
    report['error'] = traceback.format_exc()
    log('error')
    unreal.log_error(report['error'])
