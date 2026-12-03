"""Bounded static mesh reimport for an isolated UEEditorMCP worker process.

Input is PLAYABLERELAY_ASSET_REQUEST. Only the named map, mesh and all loaded
instances are supported. References from other saved assets block slot reorder.
"""
import json
import importlib.util
import os
from pathlib import Path
import re
import traceback

import unreal


class ReimportError(ValueError):
    def __init__(self, code, message, recovery):
        super().__init__(message)
        self.code = code
        self.recovery = recovery


def object_path(obj):
    return obj.get_path_name() if obj else None


def game_file(name, suffix):
    package = name.split('.', 1)[0]
    if not re.fullmatch(r'/Game/[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*', package):
        raise ValueError('Expected an absolute /Game package path without traversal.')
    return Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / (package[6:] + suffix)


def slot_names(mesh):
    return [str(slot.get_editor_property('imported_material_slot_name')) for slot in mesh.get_editor_property('static_materials')]


def resolve_slot_order(old, incoming, mapping):
    effective = mapping if mapping is not None else {name: name for name in old}
    if (not incoming or len(incoming) != len(set(incoming)) or set(incoming) != set(effective)
            or len(set(effective.values())) != len(effective) or set(effective.values()) != set(old)):
        raise ReimportError('slot_mapping_required', 'Incoming imported slots differ.',
                            'Inspect imported and existing slot names and supply a complete one-to-one slot_mapping.')
    return effective, [old.index(effective[name]) for name in incoming]


def reject_external_packages(content_dir, map_package):
    map_relative = map_package.split('.', 1)[0][6:]
    for kind in ('__ExternalActors__', '__ExternalObjects__'):
        if (content_dir / kind / map_relative).exists():
            raise ReimportError('external_actor_packages_unsupported', 'The map has external actor or object packages.',
                                'Preserve the map and use a separately verified workflow for external packages.')


def capture_instance(actor, component):
    transform = actor.get_actor_transform()
    position, rotation, scale = transform.translation, transform.rotation, transform.scale3d
    return {'actor': object_path(actor), 'component': object_path(component),
            'location': [float(position.x), float(position.y), float(position.z)],
            'rotation': [float(rotation.x), float(rotation.y), float(rotation.z), float(rotation.w)],
            'scale': [float(scale.x), float(scale.y), float(scale.z)],
            'collisionProfile': str(component.get_collision_profile_name()),
            'overrides': [object_path(x) for x in component.get_editor_property('override_materials')]}


def execute(request):
    required = {'output', 'run_id', 'operation', 'source_fbx', 'destination', 'map', 'actors'}
    if set(request) - (required | {'slot_mapping'}) or not required <= set(request):
        raise ValueError('Unexpected or missing request fields.')
    if request['operation'] != 'reimport_static_mesh' or not re.fullmatch(r'[0-9a-fA-F]{32}', request['run_id']):
        raise ValueError('Invalid operation or run ID.')
    source = Path(request['source_fbx'])
    if not source.is_absolute() or source.suffix.lower() != '.fbx' or not source.is_file():
        raise ValueError('source_fbx must name an existing absolute FBX file.')
    if not isinstance(request['actors'], list) or not request['actors'] or len(set(request['actors'])) != len(request['actors']) or not all(isinstance(a, str) and a for a in request['actors']):
        raise ValueError('actors must contain distinct full instance paths.')
    asset_file = game_file(request['destination'], '.uasset')
    map_file = game_file(request['map'], '.umap')
    if not asset_file.is_file() or not map_file.is_file():
        raise ValueError('Existing saved mesh and map are required.')
    content_dir = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    reject_external_packages(content_dir, request['map'])
    if not unreal.EditorLoadingAndSavingUtils.load_map(request['map']):
        raise RuntimeError('Could not load the saved target map.')
    mesh = unreal.load_asset(request['destination'])
    if not isinstance(mesh, unreal.StaticMesh):
        raise ValueError('Target must be an existing static mesh.')
    original_path = object_path(mesh)
    names = slot_names(mesh)
    if not names or len(names) != len(set(names)):
        raise ReimportError('slot_mapping_required', 'Old imported slots are empty or ambiguous.',
                            'Inspect and repair the saved slot names before retrying.')
    mapping = request.get('slot_mapping')
    if mapping is not None and (not isinstance(mapping, dict) or not all(isinstance(k, str) and isinstance(v, str) and k for k, v in mapping.items()) or len(set(mapping.values())) != len(mapping) or set(mapping.values()) != set(names)):
        raise ReimportError('slot_mapping_required', 'slot_mapping must map every new slot one-to-one to existing slot names.',
                            'Inspect old and incoming slots and supply a complete one-to-one mapping.')
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    components = []
    for actor in actors:
        for component in actor.get_components_by_class(unreal.StaticMeshComponent):
            if component.get_editor_property('static_mesh') == mesh:
                components.append((actor, component))
    selected = set(request['actors'])
    actual = {object_path(actor) for actor, _ in components}
    if actual != selected or not components:
        raise ReimportError('mesh_instances_changed', 'The supplied actors do not match every loaded mesh instance.',
                            'Run snapshot_asset_state with find_mesh_instances and supply all returned actor paths.')
    before = [capture_instance(a, c) for a, c in components]
    old_materials = [mesh.get_material(i) for i in range(len(names))]
    if any(material is None for material in old_materials):
        raise ValueError('Every existing slot must have a material before reimport.')
    old_overrides = [list(c.get_editor_property('override_materials')) for _, c in components]
    body = mesh.get_editor_property('body_setup')
    old_collision = body.get_editor_property('collision_trace_flag') if body else None
    static_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    old_simple = static_editor.get_simple_collision_count(mesh)
    if old_simple:
        raise ReimportError('simple_collision_unsupported', 'The mesh has simple collision geometry.',
                            'Preserve the asset and use a separately verified simple-collision workflow.')
    unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    task = unreal.AssetImportTask()
    task.filename = str(source)
    package = request['destination'].split('.', 1)[0]
    task.destination_path, task.destination_name = package.rsplit('/', 1)
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = False
    options = unreal.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.import_as_skeletal = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    options.import_materials = False
    options.import_textures = False
    options.static_mesh_import_data.auto_generate_collision = False
    task.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset(request['destination'])
    if not mesh or object_path(mesh) != original_path or not task.imported_object_paths:
        raise RuntimeError('Reimport did not preserve the selected asset reference.')
    incoming = slot_names(mesh)
    effective, order = resolve_slot_order(names, incoming, mapping)
    if order != list(range(len(names))):
        registry = unreal.AssetRegistryHelpers.get_asset_registry()
        opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
        references = {str(x) for x in registry.get_referencers(package, opts)}
        map_package = request['map'].split('.', 1)[0]
        outside = references - {map_package}
        if outside:
            raise ReimportError('external_referencers', 'Slot order changed and other saved assets reference the mesh: ' + ', '.join(sorted(outside)),
                                'Preserve the project and inspect all referring assets before using a separately verified workflow.')
    helper_spec = importlib.util.spec_from_file_location('relay_slot_helper', Path(__file__).with_name('remap_imported_slots.py'))
    helper = importlib.util.module_from_spec(helper_spec)
    helper_spec.loader.exec_module(helper)
    for (_, component), overrides in zip(components, old_overrides):
        restored = {name: (old_materials[old_index], overrides[old_index] if old_index < len(overrides) else None)
                    for name, old_index in zip(incoming, order)}
        helper.restore_static_mesh_materials_by_imported_slot(mesh, component, restored)
    new_body = mesh.get_editor_property('body_setup')
    if old_collision is not None and new_body:
        new_body.set_editor_property('collision_trace_flag', old_collision)
    if (str(new_body.get_editor_property('collision_trace_flag') if new_body else None) != str(old_collision)
            or static_editor.get_simple_collision_count(mesh) != old_simple):
        raise RuntimeError('Collision settings or geometry changed; original files will be restored.')
    after = [capture_instance(a, c) for a, c in components]
    for (actor, component), prior, current in zip(components, before, after):
        if (object_path(component.get_editor_property('static_mesh')) != original_path or
                any(prior[k] != current[k] for k in ('actor', 'component', 'location', 'rotation', 'scale', 'collisionProfile'))):
            raise ReimportError('mesh_instances_changed', 'Instance reference, transform or collision profile changed: before=%r after=%r' % (prior, current),
                                'Inspect the instance and the restored files before retrying.')
    for index, old_index in enumerate(order):
        if object_path(mesh.get_material(index)) != object_path(old_materials[old_index]):
            raise RuntimeError('Mesh material restoration did not persist in memory.')
        for (_, component), overrides in zip(components, old_overrides):
            current = list(component.get_editor_property('override_materials'))
            actual_override = current[index] if index < len(current) else None
            expected_override = overrides[old_index] if old_index < len(overrides) else None
            if object_path(actual_override) != object_path(expected_override):
                raise RuntimeError('Instance material override restoration did not persist in memory.')
    if not unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False):
        raise RuntimeError('Saving the mesh failed.')
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError('Saving the map failed.')
    return {'status': 'passed', 'run_id': request['run_id'], 'asset': original_path,
            'oldSlots': names, 'newSlots': incoming, 'slotMapping': effective,
            'before': before, 'after': after, 'collisionTrace': str(old_collision),
            'simpleCollisionCount': old_simple,
            'scope': 'One saved map and all its listed instances; no simple collision; slot reorder refuses other saved referencers.'}

def main():
    output = None
    report = {'status': 'failed', 'error': 'invalid_request', 'recovery': 'Inspect the request and saved project before retrying.'}
    try:
        with open(os.environ['PLAYABLERELAY_ASSET_REQUEST'], encoding='utf-8-sig') as f:
            request = json.load(f)
        output = Path(request['output'])
        if not output.is_absolute() or output.exists():
            raise ValueError('output must be an unused absolute path.')
        report = execute(request)
    except Exception as exc:
        report.update(error=getattr(exc, 'code', 'reimport_failed'), message=str(exc),
                      recovery=getattr(exc, 'recovery', 'The host restores original files after the worker exits. Inspect the receipt and saved project before retrying.'),
                      detail=traceback.format_exc())
    if output is not None:
        with output.open('x', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    unreal.log('PLAYABLERELAY_STATIC_REIMPORT ' + report['status'])


if __name__ == '__main__':
    main()
