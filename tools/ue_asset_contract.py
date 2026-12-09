"""Named operations on saved Unreal assets, exposed by the project MCP server."""
from pathlib import Path
import re
import sys


TEXT = {'type': 'string', 'minLength': 1, 'maxLength': 1024}
PACKAGE = {'type': 'string', 'pattern': r'^/Game/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+$'}
TIME = {'type': 'number', 'minimum': 0}
PROPERTIES = {
    'manifest': dict(TEXT, description='Absolute path to the AssetCustoms asset.json produced by prepare.py.'),
    'manifest_sha256': {'type':'string', 'pattern':'^[0-9a-f]{64}$'},
    'apply': {'type':'boolean', 'default':False},
    'asset': PACKAGE,
    'EngineRoot': TEXT, 'map': PACKAGE, 'destination': PACKAGE, 'skeleton': PACKAGE,
    'skeletal_mesh': PACKAGE, 'source_fbx': TEXT, 'bone': TEXT, 'sample_time': TIME,
    'run_id': {'type':'string','pattern':'^[0-9a-f]{32}$'},
    'mode': {'type':'string','enum':['inspect','apply']},
    'observed_sha256': {'type':'string','pattern':'^[0-9a-f]{64}$',
                        'description':'Copy the digest from recovery inspection of this same run.'},
    'include_lights': {'type': 'boolean'}, 'find_mesh_instances': {'type':'boolean'},
    'assets': {'type': 'array', 'maxItems': 128, 'items': PACKAGE},
    'actors': {'type': 'array', 'maxItems': 128, 'items': TEXT},
    'slot_mapping': {'type': 'object', 'maxProperties': 128, 'additionalProperties': TEXT,
                     'description':'Map every incoming FBX material slot name to its original saved slot name.'},
    'animation_samples': {'type': 'array', 'maxItems': 128, 'items': {
        'type': 'object', 'additionalProperties': False, 'required': ['asset','bone','time'],
        'properties': {'asset': PACKAGE, 'bone': TEXT, 'time': TIME}}},
}

# Each parameter is checked again by the fixed backend against actual engine state.
OPERATIONS = {
    'assetcustoms-import': ('Plan or create a static mesh, material and DirectX PBR textures in a new /Game folder. Set apply only after inspecting the plan.',
        ('manifest','manifest_sha256','destination'), ('apply',), 'assetcustoms.py', 'import_bundle'),
    'assetcustoms-export': ('Export a saved static mesh to a new FBX and its material textures to TGA in the operation report directory.',
        ('asset',), (), 'assetcustoms.py', 'export_bundle'),
    'snapshot-asset-state': ('Read saved assets, level instances, materials and optional bone samples.',
        (), ('map','assets','actors','include_lights','find_mesh_instances','animation_samples'), 'snapshot_assets.py', 'snapshot'),
    'reimport-static-mesh': ('Replace one saved mesh from FBX and validate its slots and level instance settings.',
        ('source_fbx','destination','map','actors'), ('slot_mapping',), 'static_mesh_reimport.py', 'reimport_static_mesh'),
    'import-skeletal-mesh': ('Create a new skeletal mesh and its skeleton from a local FBX.',
        ('source_fbx','destination'), (), 'animation_reimport.py', 'import_skeletal'),
    'import-animation': ('Import a new animation for an existing skeletal mesh and verify a bone sample.',
        ('source_fbx','destination','skeleton','skeletal_mesh','bone','sample_time'), (), 'animation_reimport.py', 'import_animation'),
    'reimport-animation': ('Replace a saved animation while preserving its skeletal mesh and skeleton.',
        ('source_fbx','destination','skeleton','skeletal_mesh','bone','sample_time'), (), 'animation_reimport.py', 'reimport_animation'),
    'recover-asset-operation': ('Inspect an interrupted asset write. Apply the reported recovery with its observed hash.',
        ('run_id',), ('mode','observed_sha256'), None, 'recover'),
}


def schema(action):
    _, required, optional, _, _ = OPERATIONS[action]
    fields = {key:PROPERTIES[key] for key in ('EngineRoot', *required, *optional)}
    if 'source_fbx' in fields:
        fields['source_fbx'] = dict(TEXT, description='Absolute path to the FBX on the computer running this project.')
    if 'actors' in fields:
        fields['actors'] = dict(fields['actors'], description='Saved actor labels or full object paths in the selected map.')
    if action == 'reimport-static-mesh':
        fields['actors'] = dict(PROPERTIES['actors'], uniqueItems=True,
            description='List all loaded actors using this mesh, including an empty list when none are loaded. Obtain full paths with snapshot_asset_state and find_mesh_instances=true.')
    return {'type':'object', 'additionalProperties':False, 'required':list(required),
            'properties':fields}


def validate(action, params):
    contract = schema(action)
    if not isinstance(params, dict) or set(params) - contract['properties'].keys():
        raise ValueError('Unexpected asset operation parameter.')
    for key in contract['required']:
        if key not in params:
            raise ValueError('Missing parameter: ' + key)
    def check(value, spec, field):
        kind = spec['type']
        if kind == 'string':
            if not isinstance(value, str) or not value.strip() or len(value) > 1024 or '\x00' in value:
                raise ValueError('Expected nonempty text for ' + field)
            if 'pattern' in spec and not re.fullmatch(spec['pattern'], value):
                raise ValueError('Invalid format for ' + field)
            if 'enum' in spec and value not in spec['enum']:
                raise ValueError('Invalid choice for ' + field)
        elif kind == 'number':
            if type(value) not in (int, float) or not 0 <= value <= sys.float_info.max:
                raise ValueError('Expected a nonnegative finite time for ' + field)
        elif kind == 'boolean':
            if type(value) is not bool:
                raise ValueError('Expected a boolean for ' + field)
        elif kind == 'array':
            if not isinstance(value, list) or len(value) > spec['maxItems']:
                raise ValueError('Invalid list for ' + field)
            for item in value:
                check(item, spec['items'], field)
        elif field == 'slot_mapping':
            if not isinstance(value, dict) or len(value) > 128:
                raise ValueError('Invalid slot_mapping.')
            for name, target in value.items():
                check(name, TEXT, field)
                check(target, TEXT, field)
            if len(set(value.values())) != len(value):
                raise ValueError('slot_mapping must map each incoming slot to a distinct old slot.')
        else:
            if not isinstance(value, dict) or set(value) != set(spec['required']):
                raise ValueError('Invalid animation sample.')
            for name, item in value.items():
                check(item, spec['properties'][name], name)
    for key, value in params.items():
        check(value, contract['properties'][key], key)
    if action == 'assetcustoms-import':
        source = Path(params['manifest'])
        if not source.is_absolute() or source.name != 'asset.json' or not source.is_file():
            raise ValueError('Expected an absolute path to asset.json.')
        if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,47}', params['destination'].split('/')[-1]):
            raise ValueError('End destination with the asset name.')
    if 'source_fbx' in params:
        source = Path(params['source_fbx'])
        if not source.is_absolute() or source.suffix.lower() != '.fbx' or not source.is_file():
            raise ValueError('source_fbx must name an existing absolute local FBX file.')
    if action == 'snapshot-asset-state' and not (params.get('assets') or params.get('actors') or params.get('include_lights')):
        raise ValueError('Select assets, actors or include_lights for the snapshot.')
    selected = set(params.get('assets', ()))
    if any(sample['asset'] not in selected for sample in params.get('animation_samples', ())):
        raise ValueError('Include every sampled animation package in assets.')
    if action == 'reimport-static-mesh':
        actors = params['actors']
        if len(set(actors)) != len(actors) or any(not name.startswith('/Game/') or ':' not in name for name in actors):
            raise ValueError('List the unique full actor paths returned by the saved-map snapshot.')
    if params.get('find_mesh_instances') and not params.get('assets'):
        raise ValueError('find_mesh_instances requires one or more mesh packages in assets.')
    if action == 'recover-asset-operation' and params.get('mode') == 'apply' and not params.get('observed_sha256'):
        raise ValueError('Apply requires observed_sha256 from recovery inspection.')
