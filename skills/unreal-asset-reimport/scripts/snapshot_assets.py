"""Read-only UE Editor Python snapshot; configuration is supplied in an environment variable."""
import json
import os
import traceback
import unreal

config_file = os.environ['UNREAL_ASSET_SNAPSHOT_CONFIG']
with open(config_file, encoding='utf-8-sig') as f:
    config = json.load(f)
output = os.path.abspath(config['output'])
report = {'status':'failed', 'assets':[], 'actors':[], 'lights':[]}


def path(obj):
    return obj.get_path_name() if obj else None


def vector(v):
    return [float(v.x), float(v.y), float(v.z)]


try:
    if config.get('map'):
        if not unreal.EditorLoadingAndSavingUtils.load_map(config['map']):
            raise RuntimeError('Map could not be loaded')
    static_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for name in config.get('assets', []):
        asset = unreal.load_asset(name)
        if not asset:
            raise RuntimeError('Asset not found: ' + name)
        item = {'requested':name, 'path':path(asset), 'class':asset.get_class().get_name()}
        if isinstance(asset, unreal.StaticMesh):
            bounds = asset.get_bounding_box()
            item.update(bounds={'min':vector(bounds.min),'max':vector(bounds.max)},
                        materials=[path(x.material_interface) for x in asset.get_editor_property('static_materials')])
            body = asset.get_editor_property('body_setup')
            item['collision_mode'] = str(body.get_editor_property('collision_trace_flag')) if body else None
            if static_editor:
                item['simple_collision_count'] = static_editor.get_simple_collision_count(asset)
        elif isinstance(asset, unreal.SkeletalMesh):
            item['skeleton'] = path(asset.get_editor_property('skeleton'))
            item['materials'] = [path(x.material_interface) for x in asset.get_editor_property('materials')]
        elif isinstance(asset, unreal.AnimSequence):
            item['skeleton'] = path(asset.get_editor_property('skeleton'))
            item['length_seconds'] = float(asset.get_play_length())
            item['samples'] = []
            for sample in config.get('animation_samples', []):
                if sample.get('asset') == name:
                    pose = unreal.AnimationLibrary.get_bone_pose_for_time(asset, sample['bone'], float(sample['time']), False)
                    q = pose.rotation
                    item['samples'].append({'bone':sample['bone'],'time':float(sample['time']),
                                            'translation':vector(pose.translation),'rotation':[q.x,q.y,q.z,q.w]})
        report['assets'].append(item)
    actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actors = actor_subsystem.get_all_level_actors() if actor_subsystem else unreal.EditorLevelLibrary.get_all_level_actors()
    names = config.get('actors', [])
    for query in names:
        found = [a for a in actors if a.get_path_name() == query or a.get_actor_label() == query]
        if not found:
            raise RuntimeError('Actor not found: ' + query)
        for actor in found:
            transform = actor.get_actor_transform()
            rotation = transform.rotation.rotator()
            item = {'query':query, 'label':actor.get_actor_label(), 'path':path(actor),
                    'location':vector(transform.translation), 'scale':vector(transform.scale3d),
                    'rotation':[float(rotation.roll),float(rotation.pitch),float(rotation.yaw)], 'components':[]}
            for comp in actor.get_components_by_class(unreal.MeshComponent):
                component = {'class':comp.get_class().get_name(), 'path':path(comp),
                             'materials':[path(comp.get_material(i)) for i in range(comp.get_num_materials())],
                             'collision_profile':str(comp.get_collision_profile_name())}
                if isinstance(comp, unreal.StaticMeshComponent):
                    component['mesh'] = path(comp.get_editor_property('static_mesh'))
                if isinstance(comp, unreal.SkeletalMeshComponent):
                    component['mesh'] = path(comp.get_editor_property('skeletal_mesh_asset'))
                item['components'].append(component)
            report['actors'].append(item)
    if config.get('include_lights', False):
        for actor in actors:
            if isinstance(actor, unreal.Light):
                light = actor.get_component_by_class(unreal.LightComponent)
                if light:
                    report['lights'].append({'path':path(actor), 'class':actor.get_class().get_name(),
                                             'intensity':float(light.get_editor_property('intensity'))})
    report['status'] = 'passed'
except Exception:
    report['error'] = traceback.format_exc()
    unreal.log_error(report['error'])
finally:
    with open(output, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    unreal.log('UNREAL_ASSET_SNAPSHOT status=' + report['status'] + ' output=' + output)
