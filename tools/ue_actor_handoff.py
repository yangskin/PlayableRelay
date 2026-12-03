"""Record and compare live editor instance properties through the project's UE and Memory MCPs."""
import argparse
import asyncio
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_mcp_session import extended_path
from run_sop import lookup, remember
from sop_definition import IDENTIFIER, SopError
from task_memory import connect as memory_session
from ue_mcp_client import call, connect as editor_session


SLOT = 'observed-actor-properties'


def comparable(prop):
    kind, value = prop['type'], prop['value']
    if kind == 'Boolean':
        return isinstance(value, bool)
    if kind in ('Byte', 'Int32', 'Int64', 'Float', 'Double'):
        # UE serializes Int64 through a double. Values at the precision boundary can collide.
        return (type(value) in (int, float) and math.isfinite(value) and
                (kind != 'Int64' or abs(value) < 2**53))
    return (kind in ('String', 'Name') or kind.startswith('Enum(')) and isinstance(value, str)


def selector(data):
    if not isinstance(data, dict) or set(data) != {'map', 'actor', 'properties'}:
        raise ValueError('Supply map, actor and properties in the request.')
    names = data['properties']
    if (not isinstance(data['map'], str) or not data['map'].startswith('/Game/') or
            not isinstance(data['actor'], str) or not data['actor'].strip() or
            not isinstance(names, list) or not names or
            not all(isinstance(n, str) and n.strip() for n in names) or len(set(names)) != len(names)):
        raise ValueError('Expected a saved /Game map, an exact actor instance name and distinct property names.')
    return dict(data, properties=sorted(names))


async def read_action(session, action, params):
    result = await call(session, 'ue_actions_run', {'action_id':action, 'params':params})
    if not result.get('success'):
        detail = result.get('error') or action
        code = result.get('error_type') or (detail if isinstance(detail, str) and detail.isidentifier() else 'editor_read_failed')
        raise SopError(code, result.get('message') or detail,
                       result.get('recovery', 'Check the bound editor and retry the named action.'))
    return result


async def observe(project, request):
    async with editor_session(project) as editor:
        identity = await read_action(editor, 'editor.get_project_identity', {})
        if Path(identity['project_file']).resolve() != project or identity['editor_map'] != request['map']:
            raise SopError('actor_world_mismatch', str(identity.get('editor_map')),
                           'Open the requested map in the bound editor and retry.')
        actors = await read_action(editor, 'editor.get_actors', {})
        matches = [a for a in actors['actors'] if a.get('name') == request['actor']]
        if len(matches) != 1:
            raise SopError('actor_ambiguous' if matches else 'actor_missing', f"Exact instance matches: {len(matches)}",
                           'Use project.find_object and provide the exact instance name in the expected map.')
        actor = await read_action(editor, 'editor.get_actor_properties', {'name':request['actor'], 'detailed':True})
        if actor.get('name') != request['actor'] or actor.get('class') != matches[0].get('class'):
            raise SopError('actor_identity_changed', request['actor'], 'Recheck the editor world and instance.')
        values = {}
        for name in request['properties']:
            props = [p for p in actor.get('properties', []) if p.get('name') == name and 'value' in p]
            if len(props) != 1:
                raise SopError('actor_property_ambiguous' if props else 'actor_property_missing', name,
                               'Check the reflected property name in the actor details.')
            if not comparable(props[0]):
                raise SopError('actor_property_not_comparable', name,
                               'Select a directly comparable scalar. Use the asset snapshot for mesh and material bindings.')
            values[name] = {'type':props[0]['type'], 'value':props[0]['value']}
        after = await read_action(editor, 'editor.get_project_identity', {})
        if any(after.get(k) != identity.get(k) for k in ('pid', 'project_file', 'editor_map')):
            raise SopError('actor_world_changed', request['actor'], 'Retry in the same editor world.')
        return {'selector':request, 'actorClass':actor['class'], 'properties':values}


async def run(args):
    project = args.project.resolve(strict=True)
    if not IDENTIFIER.fullmatch(args.task):
        raise ValueError('Use a lowercase task name with letters, numbers or hyphens.')
    if args.mode == 'record':
        if args.request_stdin:
            request = selector(json.load(sys.stdin))
        elif args.request:
            request = selector(json.loads(extended_path(args.request).read_text('utf-8-sig')))
        else:
            raise ValueError('record requires a selector with map, actor and properties.')
    elif args.request or args.request_stdin:
        raise ValueError('compare uses the selector already stored under the task name.')
    async with memory_session(project) as memory:
        if args.mode == 'record':
            baseline = await observe(project, request)
            await remember(memory, args.task, SLOT, baseline, kind='handoff')
            return {'status':'recorded', 'task':args.task, 'observation':baseline}
        prior = await lookup(memory, args.task, SLOT)
        if prior is None:
            raise SopError('actor_baseline_missing', args.task, 'Record the original instance values under this task first.')
        current = await observe(project, selector(prior['selector']))
        changes = {n:{'expected':v, 'actual':current['properties'][n]}
                   for n, v in prior['properties'].items() if v != current['properties'][n]}
        if prior['actorClass'] != current['actorClass'] or changes:
            return {'status':'changed', 'errorCode':'actor_properties_changed', 'task':args.task, 'changes':changes,
                    'expectedClass':prior['actorClass'], 'actualClass':current['actorClass'],
                    'recovery':'Review the live instance and the recorded values before editing or recording a new task.'}
        return {'status':'matched', 'task':args.task, 'observation':current}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['record','compare'])
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--task', required=True)
    request = parser.add_mutually_exclusive_group()
    request.add_argument('--request', type=Path)
    request.add_argument('--request-stdin', action='store_true')
    try:
        result = asyncio.run(run(parser.parse_args()))
    except Exception as error:
        while getattr(error, 'exceptions', None):
            error = error.exceptions[0]
        fallback = 'invalid_handoff_request' if isinstance(error, ValueError) else 'actor_handoff_failed'
        result = {'status':'failed', 'errorCode':getattr(error, 'code', fallback),
                  'message':str(error), 'recovery':getattr(error, 'recovery', 'Check the request and both project MCP connections.')}
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    return 0 if result['status'] in ('recorded','matched') else 1


if __name__ == '__main__':
    raise SystemExit(main())
