"""Project-bound Epic Unreal MCP client and native-first action routing."""
from contextlib import contextmanager
from functools import partial
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import time

FAB = 'FabToolset.FabToolset'
FAB_PUBLIC = {'SearchFabListings', 'SearchFabSellers', 'GetFabListingDetails'}
FAB_EXPECTED = FAB_PUBLIC | {'SearchFabMyLibrary', 'FabSignIn', 'InstallFabListing'}
PROVIDER = 'epic-unreal-mcp'
APPLY_INPUT = 'InputToolset.InputToolset.ApplyInput'
TOOL_ID = r'^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+){2,}$'


def listener(pid):
    # Read only the identified process. Never scan other projects or take a caller URL.
    if type(pid) is not int or pid < 1:
        raise ValueError('Invalid editor PID')
    script = (
        "$ErrorActionPreference='Stop';"
        f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId={pid}';"
        "if($p.Name -ine 'UnrealEditor.exe'){throw 'Expected UnrealEditor.exe'};"
        "$port=8000;"
        "if($p.CommandLine -match '(?:^|\\s)-ModelContextProtocolPort=(\\d+)\\b'){$port=[int]$Matches[1]};"
        "if(!(Get-NetTCPConnection -State Listen -LocalPort $port -OwningProcess $p.ProcessId "
        "-ErrorAction SilentlyContinue)){throw 'Native MCP listener unavailable for this PID'};"
        "Write-Output $port"
    )
    ps = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    proc = subprocess.run([str(ps), '-NoProfile', '-NonInteractive', '-Command', script],
                          capture_output=True, timeout=15, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if proc.returncode:
        raise RuntimeError('Native MCP listener unavailable. Check this project and use project.open_editor.')
    port = int(proc.stdout.strip())
    if not 1 <= port <= 65535:
        raise ValueError('Invalid Epic MCP port')
    return port


def check_identity(project, identity, instance):
    if (not identity.get('pid') or identity['pid'] != instance.get('processId')
            or Path(identity.get('project_file') or '').resolve() != project
            or Path(instance.get('projectFile') or '').resolve() != project):
        raise ValueError('Epic MCP and project binding must identify the same editor PID and .uproject')


class Epic:
    """A short-lived session on the same live editor. Never retry a dispatched call."""
    def __init__(self, port):
        self.port = port
        self.session = None
        self.seq = 0
        self.deadline = time.monotonic() + 75
        self.methods = set()

    def request(self, method, params=None):
        headers = {'Accept': 'application/json, text/event-stream', 'Content-Type': 'application/json'}
        if self.session:
            headers['Mcp-Session-Id'] = self.session
        data = {'jsonrpc': '2.0', 'method': method}
        if params is not None:
            data['params'] = params
        if method and not method.startswith('notifications/'):
            self.seq += 1
            data['id'] = self.seq
        # No redirects or proxy environment settings for project-local RPC.
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=90 if method else 3)
        try:
            conn.request('POST' if method else 'DELETE', '/mcp', json.dumps(data) if method else None, headers)
            res = conn.getresponse()
            if not method:
                return
            if res.status not in (200, 202, 204):
                raise RuntimeError(f'Epic MCP HTTP {res.status} for {method}')
            if method == 'initialize':
                self.session = res.getheader('Mcp-Session-Id')
                if not self.session:
                    raise RuntimeError('Epic MCP did not return a session ID')
            raw = res.read().decode('utf-8')
            if 'id' not in data:
                return
            if res.getheader('Content-Type', '').startswith('text/event-stream'):
                raw = '\n'.join(line[5:].strip() for line in raw.splitlines() if line.startswith('data:'))
            reply = json.loads(raw)
            if reply.get('id') != self.seq or 'error' in reply or 'result' not in reply:
                raise RuntimeError('Invalid Epic MCP reply: ' + str(reply.get('error', 'response ID mismatch'))[:400])
            return reply
        finally:
            conn.close()

    def initialize(self, project, identity):
        hello = self.request('initialize', {'protocolVersion': '2025-11-25', 'capabilities': {},
                                'clientInfo': {'name': 'PlayableRelay', 'version': '1'}})['result']
        check_identity(project, identity, hello.get('_meta', {}).get('com.epicgames.unrealengine/instance', {}))
        self.request('notifications/initialized')
        cursor = None
        while True:
            page = self.request('tools/list', {'cursor': cursor} if cursor else {})['result']
            self.methods.update(entry['name'] for entry in page['tools'])
            cursor = page.get('nextCursor')
            if not cursor:
                break
        if not {'list_toolsets', 'describe_toolsets', 'call_tool'} <= self.methods:
            raise RuntimeError('Epic MCP tool search unavailable. Check bEnableToolSearch in this project.')

    def invoke(self, name, args):
        while True:
            reply = self.request('tools/call', {'name': name, 'arguments': args})
            result = reply['result']
            if not result.get('isError'):
                return reply
            msg = str(result.get('content', ''))[:500]
            if name not in ('list_toolsets', 'describe_toolsets') or 'slow task' not in msg.lower() or time.monotonic() >= self.deadline:
                raise RuntimeError(f'Epic {name} failed: {msg}')
            time.sleep(2)

    def catalog(self, selected=None):
        from ue_list_editor_tools import discover_toolsets, json_content
        groups = discover_toolsets(self.invoke, {}, self.deadline)
        if selected:
            groups = [group for group in groups if group == selected]
        if not groups:
            return {}
        details = json_content(self.invoke('describe_toolsets', {'toolset_names': groups, 'include_schemas': True}))
        if details.get('errors') or set(details['toolsets']) != set(groups):
            raise ValueError('Incomplete Epic toolset descriptions')
        tools = {}
        for group, value in details['toolsets'].items():
            for entry in value['tools']:
                name = entry['name']
                if '.' not in name:
                    name = group + '.' + name
                if not name.startswith(group + '.') or name in tools:
                    raise ValueError('Ambiguous Epic schema for ' + name)
                tools[name] = entry
        return tools

    def call(self, tool, arguments):
        group, leaf = tool.rsplit('.', 1)
        reply = self.invoke('call_tool', {'toolset_name': group, 'tool_name': leaf, 'arguments': arguments})
        data = reply['result']
        if data.get('structuredContent') is not None:
            return data['structuredContent']
        blocks = data['content']
        if len(blocks) == 1 and blocks[0].get('type') == 'text':
            try:
                return json.loads(blocks[0]['text'])
            except json.JSONDecodeError:
                return blocks[0]['text']
        return blocks


@contextmanager
def connected(server, project):
    identity = server._execute_action('editor.get_project_identity', {})
    if not identity.get('success'):
        raise RuntimeError('Check the live editor with project.open_editor before native operations')
    identity = identity.get('data', identity)
    if Path(identity['project_file']).resolve() != project:
        raise ValueError('UEEditorMCP belongs to a different project')
    client = Epic(listener(identity['pid']))
    try:
        client.initialize(project, identity)
        yield client, identity['pid']
    finally:
        if client.session:
            try:
                client.request(None)
            except (OSError, http.client.HTTPException):
                pass


def check_args(schema, args, path='arguments'):
    """Check JSON value types and the exact parameter spelling before dispatch."""
    types = {'string': (str,), 'integer': (int,), 'boolean': (bool,), 'number': (int, float),
             'object': (dict,), 'array': (list,), 'null': (type(None),)}
    kind = schema.get('type')
    if (isinstance(kind, str) and kind in types and type(args) not in types[kind]) or (
            'enum' in schema and args not in schema['enum']):
        raise ValueError('Invalid value at ' + path)
    if isinstance(args, dict):
        fields = schema.get('properties', {})
        missing = set(schema.get('required', [])) - args.keys()
        if missing or (schema.get('additionalProperties') is False and args.keys() - fields.keys()):
            raise ValueError(f'Check {path} against its schema. Required missing: {sorted(missing)}, unknown: {sorted(args.keys()-fields.keys())}')
        for key in args.keys() & fields.keys():
            check_args(fields[key], args[key], path + '.' + key)
    if isinstance(args, list) and isinstance(schema.get('items'), dict):
        for item in args:
            check_args(schema['items'], item, path + '[]')


def execute(epic, entry, params):
    name = params['tool']
    mode = entry['annotations']['accessMode']
    if mode not in ('read', 'write', 'execute') or params.get('access', 'read') != mode:
        raise PermissionError('Read the native schema and explicitly match accessMode before invoking ' + name)
    if mode == 'read' and entry['annotations'].get('readOnlyHint') is False:
        raise PermissionError('Native read annotations conflict')
    group, leaf = name.rsplit('.', 1)
    if group == FAB and leaf not in FAB_PUBLIC and params.get('account_approved') is not True:
        raise PermissionError('Obtain explicit creator approval for this Fab account operation first')
    args = params.get('arguments', {})
    check_args(entry['inputSchema'], args)
    answer = epic.call(name, args)
    payload = answer.get('returnValue', answer) if isinstance(answer, dict) else answer
    if group == FAB and isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            pass
    failed = any(isinstance(item, dict) and (item.get('success') is False or item.get('error'))
                 for item in (answer, payload))
    result = {'success': not failed, 'tool': name, 'access': mode, 'nativeResult': answer}
    if group == FAB:
        result['fab'] = payload
    if failed:
        result['error'] = 'native_operation_failed'
    return result


# Extend only with semantically equivalent actions. Never guess by fuzzy name,
# pass native arguments to a different API, or let a caller choose arbitrary code.
COMPILE = 'BlueprintToolsets.BlueprintToolset.CompileBlueprint'
OPEN = 'EditorToolset.EditorAppToolset.OpenEditorForAsset'
SELECTED = 'EditorToolset.EditorAppToolset.GetSelectedAssets'
ROUTES = {'blueprint.compile': (COMPILE, 'write'),
          'editor.open_asset_editor': (OPEN, 'write'),
          'editor.get_selected_assets': (SELECTED, 'read')}


def native_args(tool, params):
    if tool == COMPILE:
        ref = params['blueprint_name']
        if not ref.startswith('/'):
            raise ValueError('Resolve blueprint_name to its full asset path before native compilation')
        if '.' not in ref:
            ref += '.' + ref.rsplit('/', 1)[-1]
        return {'blueprint': {'refPath': ref}}
    if tool == OPEN:
        if params.get('focus', True) is not True:
            raise ValueError('Epic OpenEditorForAsset does not support focus=false')
        return {'assetPath': params['asset_path']}
    return params


def extension_args(tool, args):
    if tool == COMPILE and set(args) == {'blueprint'} and isinstance(args['blueprint'], dict):
        if set(args['blueprint']) == {'refPath'}:
            return {'blueprint_name': args['blueprint']['refPath']}
    if tool == OPEN and set(args) == {'assetPath'}:
        return {'asset_path': args['assetPath']}
    if tool == SELECTED and not args:
        return {}
    raise ValueError('No equivalent extension parameters for this request')


def fallback(server, request, alias=None, original=None):
    tool = request['tool']
    for action, (native, mode) in ROUTES.items():
        if tool != native:
            continue
        definition = server.get_registry().get(action)
        if not definition:
            break
        if request.get('access', 'read') != mode:
            raise PermissionError('Action access does not match the extension')
        params = original if alias == action else extension_args(tool, request.get('arguments', {}))
        check_args(definition.input_schema, params)
        result = server._send_command(definition.command, params or None)
        return dict(result, provider='ue-editor-mcp', action=action, tool=tool, fallbackReason='native_tool_missing')
    return {'success': False, 'error': 'native_tool_missing', 'tool': tool,
            'recovery': 'Find a matching registered UEEditorMCP extension or add a named extension for this capability.'}


FIELDS = {
    'tool': {'type': 'string', 'pattern': TOOL_ID, 'description': 'Fully qualified Epic tool name from native_search.'},
    'arguments': {'type': 'object', 'description': 'Exact native inputSchema parameters.'},
    'access': {'type': 'string', 'enum': ['read', 'write', 'execute'], 'default': 'read'},
    'account_approved': {'type': 'boolean', 'description': 'Only after explicit approval of this private Fab or installation operation.'},
    'query': {'type': 'string', 'description': 'Filter by words in tool names or descriptions.'},
    'offset': {'type': 'integer', 'minimum': 0},
    'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100},
}
ACTIONS = {
    'status': ('Check the current Epic Unreal MCP and Fab toolset without contacting the store.', ()),
    'search': ('Search Epic native editor tools first, including Blueprint, material and Fab.', ('query', 'offset', 'limit')),
    'schema': ('Inspect one live native Epic tool, parameters and access mode.', ('tool',)),
    'call': ('Use Epic MCP first. Only a confirmed absent tool can use a mapped UEEditorMCP extension.',
             ('tool', 'arguments', 'access', 'account_approved')),
}


def pie_sample(server, project, pid):
    # Epic ApplyInput does not identify the world generation or the replacement
    # player. Only use the existing read-only, project-bound game-thread probe.
    try:
        response = server._execute_action('editor.get_pie_runtime', {})
        sample = response.get('data', response)
        if (response.get('success') and sample.get('pid') == pid
                and Path(sample['project']).resolve() == project and sample.get('world')
                and re.fullmatch(r'[0-9a-fA-F]{32}', sample.get('worldGeneration', ''))):
            return sample
    except (AttributeError, KeyError, TypeError, ValueError, RuntimeError, OSError):
        pass
    return None


def interrupted_input(server, project, pid, before, message):
    result = dict(success=False, provider=PROVIDER, tool=APPLY_INPUT, pid=pid,
                  error='input_interrupted', nativeError='native_request_failed', message=message[:600],
                  outcome='unknown', transition='unconfirmed',
                  recovery='Inspect PIE identity, generation and possession. Do not repeat the input.')
    if not before:
        return result
    result['previousGeneration'] = before['worldGeneration']
    # Bounded observations only. Travel may still be constructing the controller.
    for delay in (0, .1, .25, .5, 1):
        if delay:
            time.sleep(delay)
        after = pie_sample(server, project, pid)
        if not after or after['worldGeneration'] == before['worldGeneration']:
            continue
        if all(after.get(k) is True for k in ('begun', 'local', 'possessed')) and after.get('pawn'):
            result.update(transition='world_changed_player_ready', worldGeneration=after['worldGeneration'],
                          world=after['world'], recovery='Observe reset state and the next interaction. Do not repeat the input.')
            break
    return result


def dispatch(server, project, operation, params, *, alias=None):
    try:
        original = params
        if alias:
            tool, mode = ROUTES[alias]
            check_args(server.get_registry().get(alias).input_schema, original)
            params = {'tool': tool, 'access': mode}
        fields = ACTIONS[operation][1]
        if not isinstance(params, dict) or set(params).difference(fields):
            raise ValueError('Unexpected action parameters')
        check_args({'type': 'object', 'properties': FIELDS}, params)
        name = params.get('tool')
        if 'tool' in fields and not re.fullmatch(TOOL_ID, name or ''):
            raise ValueError('Expected a fully qualified Epic tool name')
        offset, limit = params.get('offset', 0), params.get('limit', 30)
        if offset < 0 or not 1 <= limit <= 100:
            raise ValueError('Expected offset >= 0 and limit 1..100')
        with connected(server, project) as (epic, pid):
            result = {'success': True, 'provider': PROVIDER, 'pid': pid}
            catalog = epic.catalog(name.rsplit('.', 1)[0] if name else None)
            if operation == 'status':
                fab = {key.rsplit('.', 1)[1] for key in catalog if key.startswith(FAB + '.')}
                return dict(result, toolCount=len(catalog), fabTools=sorted(fab), missingFab=sorted(FAB_EXPECTED - fab))
            if operation == 'search':
                words = params.get('query', '').casefold().split()
                matches = [key for key in sorted(catalog) if all(word in
                           (key + ' ' + catalog[key].get('description', '')).casefold() for word in words)]
                rows = [{'tool': key, 'access': catalog[key].get('annotations', {}).get('accessMode')}
                        for key in matches[offset:offset + limit]]
                return dict(result, total=len(matches), tools=rows)
            if name not in catalog:
                if operation == 'call':
                    return dict(result, **fallback(server, params, alias, original))
                return dict(result, success=False, error='native_tool_missing', tool=name)
            if operation == 'schema':
                return dict(result, tool=name, schema=catalog[name])
            if alias:
                params['arguments'] = native_args(name, original)
            before = pie_sample(server, project, pid) if name == APPLY_INPUT else None
            try:
                return dict(result, **execute(epic, catalog[name], params))
            except RuntimeError as exc:
                if name == APPLY_INPUT and 'the target world was destroyed while this hold was pending' in str(exc).lower():
                    return interrupted_input(server, project, pid, before, str(exc))
                raise
    except (TypeError, ValueError, KeyError, PermissionError, RuntimeError, OSError,
            subprocess.SubprocessError, http.client.HTTPException) as exc:
        return {'success': False, 'provider': PROVIDER, 'error': 'native_request_failed',
                'message': str(exc)[:600], 'recovery': 'Inspect identity, schema, permissions and the last result. Do not replay via an extension.'}


def register_native(server, project, definition):
    for operation, (description, fields) in ACTIONS.items():
        schema = {'type': 'object', 'properties': {k: FIELDS[k] for k in fields}, 'additionalProperties': False}
        if 'tool' in fields:
            schema['required'] = ['tool']
        item = definition(id='project.native_' + operation, command='project_native_' + operation,
                          tags=('native', 'epic', 'fab', operation), description=description, input_schema=schema,
                          capabilities=('write',) if operation == 'call' else ('read',),
                          risk='moderate' if operation == 'call' else 'safe')
        server.register_host_action(item, partial(dispatch, server, project, operation))
    # The pinned unified server rejects duplicate ActionDefs. Reuse existing
    # schemas and its single-action host dispatch, which also blocks raw ue_batch.
    if hasattr(server, '_host_handlers'):
        for alias in ROUTES:
            if server.get_registry().get(alias):
                server._host_handlers[alias] = partial(dispatch, server, project, 'call', alias=alias)
