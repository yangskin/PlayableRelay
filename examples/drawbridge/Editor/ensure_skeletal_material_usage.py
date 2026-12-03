"""Repair skeletal shader usage on the two shipped drawbridge materials.

Maintainer migration for an explicitly selected project. The script writes a
structured receipt and raises on failure so Unreal exits nonzero.
"""
import json
import os
import uuid
import unreal

paths = ('/Game/Bridge/Art/M_DeckWood', '/Game/Bridge/Art/M_DeckIron')
usage = unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH
output = os.environ.get('RELAY_MATERIAL_USAGE_REPORT')
if not output:
    directory = os.path.join(
        unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()),
        'PlayableRelay', 'Reports', 'material-usage')
    os.makedirs(directory, exist_ok=True)
    output = os.path.join(directory, uuid.uuid4().hex + '.json')
output = os.path.abspath(output)
result = {'schema': 1, 'status': 'running', 'materials': [], 'report': output}
error = None
try:
    for path in paths:
        material = unreal.load_asset(path)
        if not material or not isinstance(material, unreal.Material):
            raise RuntimeError('Missing base material: ' + path)
        previous = unreal.MaterialEditingLibrary.has_material_usage(material, usage)
        if not previous:
            unreal.MaterialEditingLibrary.set_base_material_usage(material, usage, True)
            if not unreal.EditorAssetLibrary.save_loaded_asset(material, only_if_is_dirty=False):
                raise RuntimeError('Could not save skeletal usage: ' + path)
        current = unreal.MaterialEditingLibrary.has_material_usage(material, usage)
        result['materials'].append({
            'path': path, 'before': previous, 'after': current, 'changed': not previous})
        if not current:
            raise RuntimeError('Skeletal usage is still disabled: ' + path)
    result['status'] = 'passed'
except Exception as exc:
    error = str(exc)
    result['status'] = 'failed'
    result['error'] = error
finally:
    with open(output, 'w', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    unreal.log('RELAY_SKELETAL_MATERIAL_USAGE ' + json.dumps(result))
if error:
    raise RuntimeError(error)
