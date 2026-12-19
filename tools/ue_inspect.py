"""Small, read-only views over project-bound Epic tools and local receipts."""
import json
import re
from hashlib import sha256
from pathlib import Path


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def bounded(value):
    raw = encode(value)
    if len(raw) <= 1600:
        return value
    return {'truncated': True, 'characters': len(raw), 'sha256': sha256(raw.encode()).hexdigest(),
            'preview': raw[:480]}


def compare_evidence(project, request):
    """Check explicit JSON paths. Missing values never count as a match."""
    if set(request) != {'before', 'after', 'checks'}:
        raise ValueError('Supply before, after and checks')
    root = project.parent.resolve(strict=True)

    def read(name):
        rel = Path(request[name])
        if rel.anchor or '..' in rel.parts or rel.suffix.lower() != '.json':
            raise ValueError('Use project-relative JSON reports')
        path = (root / rel).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size > 16_777_216:
            raise ValueError('Choose project reports up to 16 MiB')
        data = path.read_bytes()
        return json.loads(data.decode('utf-8-sig')), sha256(data).hexdigest()

    checks = request['checks']
    if not isinstance(checks, list) or not 1 <= len(checks) <= 32:
        raise ValueError('Supply 1 to 32 checks')
    before, old_sha = read('before')
    after, new_sha = read('after')
    failed = []
    for check in checks:
        if not isinstance(check, dict) or set(check) not in ({'path'}, {'path', 'expected'}):
            raise ValueError('Each check needs path and optionally expected')
        path = check['path']
        if not isinstance(path, list) or not 1 <= len(path) <= 16:
            raise ValueError('Supply a nonempty array of JSON keys and indices')
        left, right = before, after
        try:
            for key in path:
                if not ((type(key) is int and key >= 0 and isinstance(left, list) and isinstance(right, list))
                        or (isinstance(key, str) and isinstance(left, dict) and isinstance(right, dict))):
                    raise KeyError
                left, right = left[key], right[key]
        except (IndexError, KeyError):
            failed.append({'path': path, 'error': 'missing_or_wrong_type'})
            continue
        if encode(check.get('expected', left)) != encode(right):
            failed.append({'path': path, 'before': bounded(left), 'after': bounded(right)})
    return {'ok': not failed, 'scope': 'reported_fields_only', 'checked': len(checks),
            'failed': len(failed), 'differences': failed[:4],
            'more': len(failed) > 4, 'beforeSha256': old_sha, 'afterSha256': new_sha}


async def inspect_live(session, call, pid, request):
    """Called only after verifying both editor identities on this session."""
    async def action(op, params):
        name = 'project.native_' + op
        definition = await call(session, 'ue_actions_schema', {'action_id': name})
        if not definition.get('success') or definition.get('id') != name:
            raise RuntimeError('Missing schema for ' + name)
        reply = await call(session, 'ue_actions_run', {'action_id': name, 'params': params})
        if reply.get('provider') != 'epic-unreal-mcp' or reply.get('pid') != pid:
            raise RuntimeError('Native provider or PID changed. Recheck the live project.')
        if not reply.get('success'):
            raise RuntimeError(name + ' failed: ' + str(reply.get('error', 'missing success'))[:300])
        return reply

    async def read(tool, **arguments):
        query = tool.rsplit('.', 1)[-1]
        found = await action('search', {'query': query, 'limit': 100})
        if tool not in {row['tool'] for row in found['tools']}:
            raise LookupError('Inspect the live catalog for ' + tool)
        result = await action('schema', {'tool': tool})
        schema = result['schema']
        annotations = schema['annotations']
        if (result.get('tool') != tool or annotations.get('accessMode') != 'read'
                or annotations.get('readOnlyHint') is False or 'inputSchema' not in schema):
            raise PermissionError('Read schema mismatch for ' + tool)
        reply = await action('call', {'tool': tool, 'access': 'read', 'arguments': arguments})
        if reply.get('tool') != tool or reply.get('access') != 'read':
            raise RuntimeError('Unexpected read receipt')
        return reply['nativeResult']['returnValue']

    kind = request.get('kind')
    fields = {'level': {'kind'}, 'blueprint': {'kind', 'asset', 'properties'},
              'material': {'kind', 'asset', 'properties'}, 'bindings': {'kind', 'asset'}}
    if not isinstance(kind, str) or kind not in fields or set(request) != fields[kind]:
        raise ValueError('Choose level, blueprint, material or bindings and supply only its fields')
    if kind == 'level':
        level = await read('EditorToolset.LevelToolset.GetCurrentLevel')
        if not isinstance(level, str) or not level.startswith('/'):
            raise ValueError('Missing current level')
        return {'level': level}
    path = request['asset']
    if not isinstance(path, str) or not re.fullmatch(r'/(?:[\w-]+/)+[\w-]+\.[\w-]+', path):
        raise ValueError('Use a resolved full asset path with object suffix')
    ref = {'refPath': path}
    if kind == 'bindings':
        values = {'asset': path}
        for op in ('ListWidgetViewModels', 'ListWidgetViewBindings'):
            rows = await read('MVVMToolset.MVVMToolset.' + op, widgetBlueprint=ref)
            if not isinstance(rows, list):
                raise ValueError('Missing binding list for ' + op)
            values[op] = {'count': len(rows), 'items': bounded(rows)}
        return values
    props = request['properties']
    if (not isinstance(props, list) or not 1 <= len(props) <= 12
            or any(not isinstance(p, str) or not re.fullmatch(r'\w{1,128}', p) for p in props)):
        raise ValueError('Supply 1 to 12 reflected property names')
    if kind == 'blueprint':
        default = await read('BlueprintToolsets.BlueprintToolset.GetDefaultObject', blueprint=ref)
        if not isinstance(default, dict) or not default.get('refPath') or default['refPath'] == path:
            raise ValueError('Unable to resolve a distinct default object')
        ref = {'refPath': default['refPath']}
    values = await read('EditorToolset.ObjectToolset.GetProperties', instance=ref, properties=props)
    if isinstance(values, str):
        values = json.loads(values)
    if not isinstance(values, dict) or set(props) - values.keys():
        raise ValueError('Incomplete reflected property read')
    return {'asset': path, 'object': ref['refPath'], 'properties': bounded({p: values[p] for p in props})}
