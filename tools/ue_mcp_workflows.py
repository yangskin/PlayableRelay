"""Register this project's build and validation workflows on its UEEditorMCP server."""
from functools import lru_cache, partial
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time
from types import ModuleType, SimpleNamespace
from uuid import uuid4
from contextlib import contextmanager, ExitStack
from tempfile import NamedTemporaryFile, TemporaryDirectory

sys.path.insert(0, str(Path(__file__).parent))
import ue_asset_contract
import ue_project_state as development
import ue_build_worker as worker
import ue_cpp_preflight as cpp
import ue_game_entry as entry


def extended_path(path):
    value = os.path.abspath(os.fspath(path))
    if os.name == 'nt' and not value.startswith('\\\\?\\'):
        value = ('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else ('\\\\?\\' + value)
    return Path(value)


@contextmanager
def powershell_runtime(project):
    """PS 5.1 cannot use extended paths as PSScriptRoot; stage only long roots."""
    root = project.parent / '.playablerelay/runtime'
    source = extended_path(root)
    manifest_bytes = (source / 'release-manifest.json').read_bytes()
    manifest = json.loads(manifest_bytes.decode('utf-8-sig'))
    if len(str(root / 'scripts/editor-workflow.ps1')) < 240:
        yield root, manifest
        return
    with TemporaryDirectory(prefix='relay-ue-host-') as tmp:
        target = Path(tmp)
        for name, digest in manifest.get('files', {}).items():
            if not isinstance(name, str) or not name or '\\' in name or ':' in name:
                raise ValueError('Invalid runtime manifest path')
            parts = name.split('/')
            candidate = Path(name)
            if (candidate.drive or candidate.root or any(p in ('', '.', '..') for p in parts)
                    or any(any(c in p for c in '<>|?*') or p.endswith(('.', ' ')) for p in parts)):
                raise ValueError('Invalid runtime manifest path')
            item = source.joinpath(*parts)
            if item.is_symlink():
                raise ValueError('Linked runtime files are not permitted')
            data = item.read_bytes()
            if sha256(data).hexdigest() != digest:
                raise ValueError('Installed runtime differs from the release manifest: ' + name)
            dest = target.joinpath(*parts)
            if not dest.resolve().is_relative_to(target.resolve()):
                raise ValueError('Runtime manifest path escapes staging directory')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        (target / 'release-manifest.json').write_bytes(manifest_bytes)
        yield target, manifest


def resolve_engine(project, engine):
    with powershell_runtime(project) as (root, manifest):
        script = root / 'scripts/engine.ps1'
        if manifest['files'].get('scripts/engine.ps1') != sha256(script.read_bytes()).hexdigest():
            raise ValueError('Engine resolver differs from the installed manifest.')
        shell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        result = subprocess.run([str(shell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
            '-Command', "$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.UTF8Encoding]::new(); "
            ". $env:RELAY_ENGINE_SCRIPT; (Get-RelayEngine -Project $env:RELAY_DESCRIPTOR -EngineRoot $env:RELAY_ROOT).Root"],
            env=dict(os.environ, RELAY_DESCRIPTOR=str(project), RELAY_ROOT=engine or '', RELAY_ENGINE_SCRIPT=str(script)),
            capture_output=True, encoding='utf8', timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
        return result.stdout.strip() if result.returncode==0 else None


WORKFLOWS = {
    'install-template-assets': ('Install assets and base shared packs from an installed UE Blueprint template such as TP_FirstPersonBP, TP_TopDownBP or TP_VehicleAdvBP.', ('EngineRoot','Template')),
    'install-platforming-template-assets': ('Add the installed UE 5.9 Third Person Platforming blueprint template, shared input, characters and level assets to the bound project. Returns the map and pawn paths. Preserves existing assets and game configuration.', ('EngineRoot',)),
    'build': ('Reuse or checkpoint, build and resume. Prefer Execution=background. Query project.development_status by operationId.', ('EngineRoot','Target','Restart','EnvironmentChange','BuildMode','CppPreflight')),
    'generate-cpp-database': ('Generate the UE Editor compilation database for one project C++ source file. Returns database, source and target.', ('EngineRoot','Target','SourceFile')),
    'prepare-cpp-index': ('Generate the bound Editor target compilation database for project and project plugin source. Returns its stable clangd directory, entry count and UBT log.', ('EngineRoot','Target')),
    'open-editor': ('Open or reuse the bound project editor and wait for its MCP listener.', ('EngineRoot','Mode','Map')),
    'play': ('Start verified single-player PIE and leave it open for play.', ('EngineRoot','Map')),
    'test': ('Run the preset PIE check, or one fully qualified automation test by TestName, and return the engine report.', ('EngineRoot','ReportDir','TestName')),
    'find-object': ('Find named instances in the saved map, including ambiguous matches.', ('EngineRoot','Name','Map','ReportDir')),
    'package-playtest': ('Build a Windows playtest from the specified project revision.',
                         ('EngineRoot','Revision','Destination','ControlsFile','Map')),
    'discover-editor-tools': ('Read native Unreal MCP schemas. Optional Probe=local tests read-only tools. Probe=fab-public also searches public Fab listings and sellers.', ('EngineRoot','ReportPath','Probe')),
}

OBSERVE = {'type':'object','properties':{
    'actor':{'type':'string','minLength':1,'maxLength':128,'description':'@pawn or exact unique PIE name or label.'},
    'component':{'type':'string','minLength':1,'maxLength':128}},
    'required':['actor'],'additionalProperties':False}

CAPTURE_PROPERTIES = {
    'observe': OBSERVE,
    'reloadKey': {'type':'string','minLength':1,
                  'description':'Only for a press expected to replace the world. Observe in-place resets separately.'},
    'gameMode': {'type':'string'},
    'map': {'type': 'string'}, 'reportDir': {'type': 'string'},
    'duration': {'type': 'integer', 'minimum': 2, 'maximum': 90},
    'frameRate': {'type': 'integer', 'minimum': 1, 'maximum': 30},
    'inputs': {'type': 'array', 'maxItems': 48, 'items': {
        'type': 'object', 'properties': {'at': {'type': 'number', 'minimum': 0},
          'key': {'type': 'string'}, 'event': {'type': 'string', 'enum': ['press', 'release']}},
        'required': ['at', 'key', 'event'], 'additionalProperties': False}},
    'logCategories': {'type': 'array', 'maxItems': 8, 'items': {'type': 'string'}},
    'expectedLogEvents': {'type': 'array', 'maxItems': 32, 'items': {
        'type': 'object', 'properties': {'category': {'type': 'string'}, 'contains': {'type': 'string'}},
        'required': ['category', 'contains'], 'additionalProperties': False}},
}


def run_actor_handoff(project, mode, params):
    recording = mode == 'record'
    required = {'task', 'map', 'actor', 'properties'} if recording else {'task'}
    if not isinstance(params, dict) or set(params) != required or not isinstance(params['task'], str):
        return {'success': False, 'error': 'invalid_handoff_request', 'recovery': 'Supply the fields required by the action schema.'}
    root = extended_path(project.parent / '.playablerelay/runtime')
    script = 'tools/ue_actor_handoff.py'
    try:
        manifest = json.loads((root / 'release-manifest.json').read_text('utf-8-sig'))
        if sha256((root / script).read_bytes()).hexdigest() != manifest['files'].get(script):
            raise ValueError('Installed handoff script differs from the release manifest.')
        command = [sys.executable, '-I', str(root / script), mode, '--project', str(project), '--task=' + params['task']]
        request = ''
        if recording:
            command.append('--request-stdin')
            request = json.dumps({key: params[key] for key in ('map', 'actor', 'properties')}, ensure_ascii=True)
        proc = subprocess.run(command, input=request, capture_output=True,
                              encoding='utf-8', errors='replace', timeout=180, cwd=project.parent,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        receipt = json.loads(proc.stdout)
        if not isinstance(receipt, dict) or 'status' not in receipt:
            raise ValueError('The actor handoff returned an invalid receipt.')
        success = proc.returncode == 0 and receipt['status'] == ('recorded' if recording else 'matched')
        if not success:
            receipt['error'] = receipt.get('errorCode', 'actor_handoff_failed')
        return dict(receipt, success=success)
    except (OSError, KeyError, ValueError, subprocess.TimeoutExpired) as exc:
        return {'success': False, 'error': 'actor_handoff_unavailable', 'message': str(exc),
                'recovery': 'Check the installed project runtime and both project MCP servers. Retry with the same task.'}


def run_capture(project, action, params):
    start = action in ('check-game-start','play')
    leave_open = action == 'play'
    if start:
        action = 'capture-gameplay'
    verify = action == 'verify-gameplay'
    if verify:
        if isinstance(params, dict) and params.get('route') == 'auto':
            return explore_routes(project, params)
        if (not isinstance(params, dict) or not isinstance(params.get('scenario'), str)
                or not re.fullmatch('[A-Za-z0-9_-]{1,64}', params['scenario'])
                or set(params) - {'scenario', 'route'} or type(params.get('route',0)) is not int
                or not 0 <= params.get('route',0) <= 8):
            return {'success':False, 'error':'invalid_scenario'}
        action = 'capture-gameplay'
    allowed = set(CAPTURE_PROPERTIES) if action == 'capture-gameplay' else {'map', 'reportDir'}
    if start:
        allowed = {'map','gameMode'}
    if verify:
        allowed = {'scenario','route'}
    if not isinstance(params, dict) or set(params) - allowed:
        return {'success': False, 'error': 'invalid_workflow_arguments', 'allowed': sorted(allowed)}
    if any(not isinstance(params[k], str) for k in ('map', 'reportDir') if k in params):
        return {'success': False, 'error': 'invalid_workflow_arguments'}
    for key, low, high in (('duration', 2, 90), ('frameRate', 1, 30)):
        if key in params and (type(params[key]) is not int or not low <= params[key] <= high):
            return {'success': False, 'error': 'invalid_workflow_arguments', 'field': key}
    for key in ('inputs', 'logCategories', 'expectedLogEvents'):
        if key in params and not isinstance(params[key], list):
            return {'success': False, 'error': 'invalid_workflow_arguments', 'field': key}
    inputs = params.get('inputs', [])
    categories = params.get('logCategories', [])
    expected = params.get('expectedLogEvents', [])
    if len(inputs) > 48 or len(categories) > 8 or len(expected) > 32:
        return {'success': False, 'error': 'invalid_workflow_arguments'}
    last = 0
    for step in inputs:
        if (not isinstance(step, dict) or set(step) != {'at', 'key', 'event'}
                or type(step['at']) not in (int, float) or not last <= step['at'] < params.get('duration', 6)
                or not isinstance(step['key'], str) or step['event'] not in ('press', 'release')):
            return {'success': False, 'error': 'invalid_workflow_arguments', 'field': 'inputs'}
        last = step['at']
    if (not all(isinstance(c, str) and c.isidentifier() for c in categories)
            or not all(isinstance(e, dict) and set(e) == {'category', 'contains'}
                       and e['category'] in categories and isinstance(e['contains'], str)
                       and 0 < len(e['contains']) <= 256 for e in expected)):
        return {'success': False, 'error': 'invalid_workflow_arguments', 'field': 'logCategories/expectedLogEvents'}
    stack = ExitStack()
    try:
        root, manifest = stack.enter_context(powershell_runtime(project))
        io_root = extended_path(root)
        for rel in ('scripts/deploy.ps1', 'scripts/visuals.ps1', 'tools/ue_mcp_capture.py',
                    'tools/ue_mcp_client.py', 'tools/ue_project_state.py', 'tools/ue_game_entry.py', 'tools/ue_play_checks.py', 'offline/prepare-media-tools.ps1'):
            if manifest.get('files', {}).get(rel) != sha256((io_root / rel).read_bytes()).hexdigest():
                raise ValueError(f'Installed runtime differs from the release manifest: {rel}')
        powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        command = [str(powershell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File',
                   str(root / 'scripts/deploy.ps1'), action, '-Project', str(project)]
        for key, flag in (('map', '-Map'), ('reportDir', '-ReportDir'),
                          ('duration', '-DurationSeconds'), ('frameRate', '-FrameRate')):
            if key in params:
                command.extend([flag, str(params[key])])
        with NamedTemporaryFile(mode='w', suffix='.json', encoding='utf-8', delete=False) as f:
            request = Path(f.name)
            request_data = {k: params[k] for k in ('inputs', 'logCategories', 'expectedLogEvents', 'scenario','route','observe','gameMode','reloadKey') if k in params}
            if start:
                request_data.update(checkStart=True,gameMode=params.get('gameMode'),leaveOpen=leave_open)
            json.dump(request_data, f)
        try:
            if action == 'capture-gameplay':
                command.extend(['-ArgsFile', str(request)])
            proc = subprocess.run(command, cwd=project.parent, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  encoding='utf-8', errors='replace', timeout=600,
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        finally:
            request.unlink(missing_ok=True)
        lines = proc.stdout.strip().splitlines()
        try:
            receipt = json.loads(lines[-1]) if lines else None
        except json.JSONDecodeError:
            receipt = None
        if not isinstance(receipt, dict):
            receipt = None
        success = proc.returncode == 0 and receipt is not None and receipt.get('status') == 'passed'
        result = {'success': success, 'action': action, 'exitCode': proc.returncode}
        if receipt is not None:
            if start:
                result['action'] = 'play' if leave_open else 'check-game-start'
                result['receipt'] = {k:receipt[k] for k in ('report','runId','entry','image','editorPid','map','error','message','pieStopError','repeat') if k in receipt}
                if not receipt.get('entry',{}).get('ready'):
                    result.update(success=False, exitCode=1, error='game_entry_unconfirmed')
            elif verify:
                result['action'] = 'verify-gameplay'
                result['receipt'] = {k:receipt[k] for k in ('report','runId','acceptance','capture','error','message','routeCount','scope','entry','motion','inputSummary','worldTransition','repeat') if k in receipt}
                result['success'] = success and receipt.get('acceptance',{}).get('verdict') == 'passed'
                if success and not result['success']:
                    result.update(exitCode=1, error='gameplay_' + receipt['acceptance']['verdict'])
            elif 'observe' in params:
                result['receipt'] = {k:receipt[k] for k in ('report','runId','entry','capture','motion','inputSummary','worldTransition','error','message','repeat') if k in receipt}
            else:
                result['receipt'] = receipt
            if receipt.get('runId'):
                result['operationId'] = receipt['runId']
        diagnostic = proc.stderr.strip()
        if not receipt:
            diagnostic = (diagnostic + '\n' + proc.stdout.strip()).strip()
        if diagnostic:
            result['diagnostic'] = diagnostic[-4096:]
            result['diagnosticTruncated'] = len(diagnostic) > 4096
        if not success:
            result.update(error=(receipt or {}).get('error', 'project_capture_failed'),
                          recovery=(receipt or {}).get('recovery', 'Inspect the capture receipt and log before retrying.'))
            if receipt and receipt.get('message'):
                result['message'] = receipt['message']
        return result
    except (KeyError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return {'success': False, 'error': 'project_capture_unavailable', 'message': str(exc),
                'recovery': 'Inspect project.development_status and the bound runtime before another action.'}
    finally:
        stack.close()


@lru_cache(maxsize=1)
def navigation_client(verified):
    # Staging paths may change between calls on long Windows paths.
    client = ModuleType('relay_cpp_lookup')
    exec(compile(verified,'ue_locate_cpp.py','exec'),client.__dict__)
    return client


def locate_cpp_definition(project, params):
    required = {'SourceFile', 'Line', 'Symbol'}
    if (not isinstance(params, dict) or not required <= params.keys() or params.keys() - required - {'EngineRoot', 'Target'}
            or type(params['Line']) is not int or params['Line'] < 1 or not isinstance(params['Symbol'], str)
            or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', params['Symbol'])):
        return {'success': False, 'error': 'invalid_cpp_location', 'recovery': 'Supply the project source, one-based line and one identifier.'}
    build = cpp.navigation(project, params, resolve_engine)
    if not build:
        build = run_workflow(project, 'generate-cpp-database', {k: v for k, v in params.items() if k not in ('Line', 'Symbol')})
    if not build['success']:
        return build
    try:
        receipt = build['receipt']
        with powershell_runtime(project) as (root, manifest):
            name = 'tools/ue_locate_cpp.py'
            script = extended_path(root / name)
            payload = script.read_bytes()
            if sha256(payload).hexdigest() != manifest['files'].get(name):
                raise ValueError('The installed clangd client differs from the release manifest.')
            client = navigation_client(payload)
            result = client.locate(SimpleNamespace(file=Path(receipt['source']), compile_db=Path(receipt['database']).parent,
                                                   clangd=receipt.get('clangd', 'clangd'), timeout=240,
                                                   session_key=build.get('sessionKey'),
                                                   line=params['Line'], symbol=params['Symbol']))
        return {'success': True, 'receipt': dict(result, target=receipt['target'], log=receipt['log'])}
    except (KeyError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        return {'success': False, 'error': 'cpp_navigation_failed', 'message': str(exc),
                'recovery': 'Check the source line, installed clangd and the UBT database receipt.', 'databaseReceipt': build.get('receipt')}


def run_workflow(project, action, params):
    asset = action in ue_asset_contract.OPERATIONS
    if asset:
        try:
            ue_asset_contract.validate(action, params)
        except (ValueError, OSError) as exc:
            return {'success':False, 'error':'invalid_asset_request', 'message':str(exc),
                    'recovery':'Read the action schema and correct the indicated field.'}
    else:
        keys = WORKFLOWS[action][1]
        if not isinstance(params, dict) or any(k not in keys or not isinstance(v, str) for k,v in params.items()):
            return {'success': False, 'error': 'invalid_workflow_arguments', 'allowed': list(keys)}
    stack = ExitStack()
    try:
        root, manifest = stack.enter_context(powershell_runtime(project))
        script = root / 'scripts/editor-workflow.ps1'
        rel = script.relative_to(root).as_posix()
        if manifest.get('files', {}).get(rel) != sha256(extended_path(script).read_bytes()).hexdigest():
            raise ValueError('Workflow script differs from the installed release manifest.')
        if action in ('discover-editor-tools', 'install-platforming-template-assets', 'install-template-assets'):
            worker = 'tools/ue_list_editor_tools.py' if action == 'discover-editor-tools' else 'tools/ue_platforming_template.py'
            for name in (worker, 'scripts/engine.ps1'):
                if sha256(extended_path(root / name).read_bytes()).hexdigest() != manifest['files'].get(name):
                    raise ValueError(f'{action} differs from the installed manifest: {name}')
        if asset:
            skill_dir = 'skills/unreal-asset-reimport/scripts/'
            files = ['tools/ue_live_asset.py', 'scripts/engine.ps1', 'tools/ue_asset_process.py', 'tools/ue_asset_contract.py']
            backend = ue_asset_contract.OPERATIONS[action][3]
            if backend:
                files.append(skill_dir + backend)
            if action == 'reimport-static-mesh':
                files.append(skill_dir + 'remap_imported_slots.py')
            for name in files:
                if manifest.get('files', {}).get(name) != sha256(extended_path(root / name).read_bytes()).hexdigest():
                    raise ValueError('Managed asset workflow file differs from the manifest: ' + name)
        powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
        with NamedTemporaryFile(mode='w', suffix='.json', encoding='utf-8', delete=False) as f:
            request = Path(f.name)
            json.dump(dict(params, _relay_action=action) if asset else params, f, ensure_ascii=False)
        try:
            command = [str(powershell), '-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(script),
                       '-Action','asset-workflow' if asset else action,'-Project',str(project),'-RequestPath',str(request)]
            proc = subprocess.run(command, cwd=project.parent, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  encoding='utf-8', errors='replace', timeout={'build':1200,'open-editor':220}.get(action,7100),
                                  creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        finally:
            request.unlink(missing_ok=True)
        result = {'success': proc.returncode == 0, 'action': action, 'stdout': proc.stdout, 'exitCode': proc.returncode}
        if proc.returncode:
            result.update(error='project_workflow_failed', recovery='Inspect the reported step and its log before retrying.')
        wants_receipt = (asset or action in ('open-editor', 'discover-editor-tools', 'generate-cpp-database', 'prepare-cpp-index', 'install-platforming-template-assets','install-template-assets')
                         or (action == 'test' and 'TestName' in params))
        if wants_receipt and proc.stdout.strip():
            try:
                receipt = json.loads(proc.stdout.strip().splitlines()[-1])
            except json.JSONDecodeError:
                receipt = None
            if isinstance(receipt, dict):
                result['receipt'] = receipt
                if proc.returncode:
                    for name in ('error', 'message', 'recovery', 'pid'):
                        if receipt.get(name) is not None:
                            result[name] = receipt[name]
        return result
    except subprocess.TimeoutExpired as exc:
        data = exc.stdout or ''
        return dict(success=False, error='workflow_timeout', action=action, outcome='unknown',
                    stdout=data.decode('utf8','replace') if isinstance(data,bytes) else data,
                    message=f'No terminal response within {exc.timeout}s.',
                    recovery='Inspect project.development_status. Do not repeat the pending operation.')
    except (KeyError, OSError, ValueError) as exc:
        return {'success': False, 'error': 'project_workflow_unavailable', 'action': action, 'message': str(exc),
                'recovery': 'Verify the project runtime and inspect the latest receipt.'}
    finally:
        stack.close()


def explore_routes(project, params):
    """Follow distinct, predeclared alternatives only after a complete negative observation."""
    attempts = []
    for index in range(9):
        result = run_capture(project, 'verify-gameplay', dict(params, route=index))
        row = result.get('receipt') or {}
        verdict = row.get('acceptance',{}).get('verdict')
        attempts.append({'route':index,'report':row.get('report'),'verdict':verdict})
        if index == 0:
            scope = row.get('scope')
        elif scope != row.get('scope'):
            return dict(success=False, error='exploration_scope_changed', exitCode=1, attempts=attempts)
        if (verdict != 'failed' or row.get('capture') != 'passed'
                or index + 1 >= row.get('routeCount',1)):
            break
    result['attempts'] = attempts
    return result


def await_editor_map(project, receipt, expected, invoke, seconds=60):
    """The plugin listener can be ready while UE is still showing a startup world."""
    deadline = time.monotonic()+seconds
    polls = 0
    while True:
        identity = invoke('editor.get_project_identity', {})
        if (not identity.get('success') or identity.get('pid')!=receipt.get('pid')
                or Path(identity.get('project_file') or '').resolve()!=project):
            return development.blocked('editor_identity_mismatch','Inspect the existing project listener.')
        actual = identity.get('editor_map')
        if not expected or actual==expected:
            receipt['map'] = actual
            if polls:
                receipt['mapPolls'] = polls
            return None
        if time.monotonic()>=deadline:
            return development.blocked('editor_map_mismatch','Inspect the existing map before changing levels.',
                                       pid=receipt['pid'], actual=actual, expected=expected)
        if not polls:
            receipt['initialMap'] = actual
        polls += 1
        time.sleep(.5)


def register(server, project):
    from ue_editor_mcp.registry import ActionDef
    project = Path(project).resolve(strict=True)
    if project.suffix.lower() != '.uproject':
        raise ValueError('Configure an existing .uproject as the UEEditorMCP target.')
    from ue_native_mcp import register_native
    register_native(server, project, ActionDef)
    def open_locked(params, *, restoring=False):
        if not isinstance(params,dict):
            return development.blocked('invalid_workflow_arguments','Read project.open_editor schema.')
        if (set(params)-{'EngineRoot','Map','Mode'} or params.get('Mode','auto') not in ('auto','window','offscreen')
                or not all(isinstance(v,str) and v for v in params.values())):
            return development.blocked('invalid_workflow_arguments','Check the editor mode, engine and map.')
        if 'Map' in params:
            report = entry.plan(project, params['Map'])
            if entry.startup_error(report):
                return development.blocked(entry.startup_error(report),'Select a saved UE map package.', entry=report)
            params = dict(params, Map=report['map'])
        rows = development.processes(project)
        if len(rows)>1 or any(p['role']!='editor' for p in rows):
            return development.blocked('project_busy','Inspect bound processes before launching.', pids=[p['pid'] for p in rows])
        if rows and development.read(project,'closing').get('identity') == development.owner(rows[0]):
            return development.blocked('exit_pending','Inspect the existing shutdown request.',pid=rows[0]['pid'])
        # Keep existing desktop sessions visible. An explicit window request
        # (including interactive PIE) can promote a managed offscreen editor.
        promote = bool(rows and rows[0]['offscreen'] and params.get('Mode')=='window')
        params = dict(params,Mode='window' if promote or (rows and not rows[0]['offscreen'])
                      or params.get('Mode')=='window' else 'offscreen')
        if rows and (params.get('Map') or promote):
            live = invoke('editor.get_project_identity', {})
            if not live.get('success') or live.get('pid')!=rows[0]['pid'] or not live.get('editor_map'):
                return development.blocked('editor_identity_mismatch','Check the active project listener.')
            if promote or live['editor_map']!=params['Map']:
                if promote and 'Map' not in params and live['editor_map'].startswith('/Game/'):
                    params['Map'] = live['editor_map']
                closed = development.shutdown(project,rows[0],invoke,'offscreen' if promote else 'auto')
                if not closed.get('success'):
                    return closed
        result = run_workflow(project, 'open-editor', params)
        if result.get('success'):
            receipt = result.get('receipt') or {}
            rows = development.processes(project)
            if len(rows)!=1 or rows[0]['pid']!=receipt.get('pid') or rows[0]['role']!='editor':
                return {'success': False, 'exitCode': 1, 'error': 'editor_identity_mismatch',
                        'message': 'The listener did not identify the bound project and process.'}
            pending = await_editor_map(project, receipt, params.get('Map'), invoke)
            if pending:
                return pending
            if receipt.get('status') == 'started':
                development.save(project, 'owner', identity=development.owner(rows[0]))
            receipt['mode'] = 'offscreen' if rows[0]['offscreen'] else 'window'
            if restoring:
                receipt['startTicks'] = rows[0].get('start')
        return result

    def invoke(name, args):
        if name in ('project.native_status','project.native_search','project.native_schema','project.native_call'):
            from ue_native_mcp import dispatch
            return dispatch(server, project, name.removeprefix('project.native_'), args)
        result = server._execute_action(name, args)
        if result.get('success') and isinstance(result.get('data'), dict):
            return dict(result['data'], success=True)
        return result

    def build(params):
        try:
            return development.rebuild(project, params, partial(run_workflow, project),
                                       invoke, partial(open_locked,restoring=True), resolve_engine)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
            return development.blocked('build_state_unknown', str(exc)[:350])

    def status(params):
        try:
            if 'waitSeconds' in params or params.get('details') or (params.get('operationId') and development.read(project,worker.key(params['operationId']))):
                return worker.query(project,params.get('operationId'),params.get('waitSeconds',0),params.get('details',False))
            if params.get('operationId'):
                return development.lookup(project,params['operationId'])
            queued = worker.pending(project)
            if queued:
                return dict(worker.query(project,queued['id']),buildAction='wait')
            report = development.status(project, resolve_engine)
            rows = report['processes']
            report['entry'] = entry.plan(project)
            if len(rows)==1 and rows[0]['role']=='editor':
                identity = invoke('editor.get_project_identity', {})
                if (identity.get('success') and identity.get('pid')==rows[0]['pid']
                        and Path(identity.get('project_file') or '').resolve()==project):
                    report.update(map=identity.get('editor_map'),pie=invoke('editor.get_pie_state',{}).get('state'))
                else:
                    report.update(listener='unconfirmed',buildAction='inspect')
            return report
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
            return development.blocked('state_unknown', str(exc)[:350])

    def lifecycle(op, params):
        try:
            if op=='close':
                return development.close_editor(project,params,invoke)
            with development.operation(project, op, uuid4().hex) as state:
                return development.record_result(state, run_locked(op, params))
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
            return development.blocked('editor_state_unknown', str(exc)[:350])

    def run_locked(op, params):
        if op=='open':
            return open_locked(params)
        rows = development.processes(project)
        if len(rows)==1 and rows[0]['role']=='editor' and op=='test':
            closed = development.shutdown(project,rows[0],invoke,'auto')
            if not closed.get('success'):
                return closed
            result = run_workflow(project,op,params)
            result['editor'] = closed['receipt']
            if result.get('success') and not development.processes(project):
                resume = closed['receipt']['resume']
                opened = open_locked(dict(Mode=resume['mode'], **({'Map':resume['map']} if resume['map'] else {}),
                                          **{k:v for k,v in params.items() if k=='EngineRoot'}))
                result['resumed'] = opened.get('receipt') or opened.get('error')
                if not opened.get('success'):
                    return development.blocked('tested_editor_pending','Check the existing launch.',test=result)
            return result
        if rows:
            return development.blocked('project_busy','Inspect existing project processes first.')
        return run_workflow(project, op, params)

    def game_start(params, *, interactive=False):
        if (not isinstance(params,dict) or set(params)-{'Map','EngineRoot','GameMode'}
                or not all(isinstance(value,str) and value for value in params.values())):
            return development.blocked('invalid_workflow_arguments','Read the game start schema.')
        try:
            plan = entry.plan(project, params.get('Map'))
            if plan['issues'] or not plan['map']:
                return development.blocked('game_entry_invalid','Check saved map and GameMapsSettings in DefaultEngine.ini.',
                                           entry=plan)
            state = development.status(project)
            if state['build']!='current':
                return development.blocked('build_not_current','Check project.development_status before testing.',build=state['build'])
            launch = dict(Map=plan['map'], Mode='window' if interactive else 'offscreen')
            if 'EngineRoot' in params:
                launch['EngineRoot'] = params['EngineRoot']
            opened = lifecycle('open',launch)
            if not opened.get('success'):
                return opened
            args = {'map':plan['map']}
            if params.get('GameMode'):
                args['gameMode']=params['GameMode']
            return run_capture(project,'play' if interactive else 'check-game-start',args)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
            return development.blocked('game_entry_unknown',str(exc)[:350])

    server.get_registry().register(ActionDef(id='editor.get_pie_runtime',command='relay_pie_runtime',
        tags=('editor','pie','read'),description='Sample one PIE world generation, possession and optional object and camera poses atomically.',
        input_schema={'type':'object','properties':{'observe':OBSERVE},'additionalProperties':False},risk='low'))
    server.get_registry().register(ActionDef(id='editor.checkpoint_packages',command='relay_checkpoint_packages',
        tags=('editor','save'),description='Checkpoint dirty project maps and packages in one idle editor operation.',
        input_schema={'type':'object','properties':{'expected_pid':{'type':'integer','minimum':1},
            'map':{'type':'string','minLength':1}},'required':['expected_pid','map'],'additionalProperties':False},
        risk='moderate',capabilities=('write',)))
    server.register_host_action(ActionDef(id='project.check_game_start',command='project_check_game_start',
        tags=('project','pie'),description='Check a fresh single-player PIE start and stop it. No scenario needed.',
        input_schema={'type':'object','properties':{'Map':{'type':'string'},'EngineRoot':{'type':'string'},
            'GameMode':{'type':'string','description':'Expected class path for an intentional level override.'}},
            'additionalProperties':False},risk='moderate'),game_start)
    server.register_host_action(ActionDef(id='project.close_editor', command='project_close_editor',
        tags=('project','editor'),description='Stop PIE, checkpoint project edits and close the matching editor PID.',
        input_schema={'type':'object','properties':{'pid':{'type':'integer','minimum':1}},'required':['pid'],
                      'additionalProperties':False},risk='moderate'),partial(lifecycle,'close'))
    server.register_host_action(ActionDef(id='project.development_status', command='project_development_status',
        tags=('project','build'), description='Inspect build freshness, process ownership and last operation/play.',
        input_schema={'type':'object','properties':{'operationId':{'type':'string','pattern':'^[a-f0-9]{32}$'},
                      'details':{'type':'boolean','description':'Include build phase timings.'},
                      'waitSeconds':{'type':'integer','minimum':0,'maximum':55,'description':'Wait for this ID or latest build. Check operation.outcome.'}},
                      'additionalProperties':False}, risk='low'), status)

    task = {'type': 'string', 'pattern': '^[a-z][a-z0-9-]{0,63}$', 'description': 'Shared task key used by both clients.'}
    cpp_fields = {k: {'type': 'string'} for k in ('SourceFile', 'EngineRoot', 'Target')}
    cpp_fields.update(Line={'type': 'integer', 'minimum': 1}, Symbol={'type': 'string', 'pattern': '^[A-Za-z_][A-Za-z0-9_]*$'})
    definition = ActionDef(id='project.locate_cpp_definition', command='project_locate_cpp_definition',
                           tags=('project','cpp','clangd'), description='Resolve one identifier use in a project .cpp file through UBT and clangd LSP. Line is one-based.',
                           input_schema={'type':'object','properties':cpp_fields,'required':['SourceFile','Line','Symbol'],
                                         'additionalProperties':False}, risk='low')
    server.register_host_action(definition, partial(locate_cpp_definition, project))

    server.get_registry().register(ActionDef(id='editor.run_asset_operation', command='relay_asset_run',
        tags=('editor','asset'), description='Execute the prepared project asset operation on the editor thread.',
        input_schema={'type':'object','properties':{'run_id':{'type':'string','pattern':'^[a-f0-9]{32}$'}},
                      'required':['run_id'],'additionalProperties':False}, risk='moderate'))
    for mode, fields, description in (
        ('record', {'task': task, 'map': {'type':'string', 'pattern':'^/Game/'},
                    'actor': {'type':'string', 'minLength':1, 'description':'Exact instance name in the open map.'},
                    'properties': {'type':'array', 'items':{'type':'string', 'minLength':1}, 'minItems':1, 'uniqueItems':True}},
         'Record selected live actor values in project Memory for handoff. Existing baselines are immutable.'),
        ('compare', {'task': task}, 'Compare the live actor with the task baseline in project Memory. Return changed fields and their values.')
    ):
        name = mode + '_actor_properties'
        definition = ActionDef(id='project.' + name, command='project_' + name, tags=('project','memory','handoff'),
                               description=description, input_schema={'type':'object','properties':fields,
                               'required':list(fields),'additionalProperties':False}, risk='moderate' if mode == 'record' else 'low')
        server.register_host_action(definition, partial(run_actor_handoff, project, mode))
    for action, (description, *_) in ue_asset_contract.OPERATIONS.items():
        name = action.replace('-', '_')
        definition = ActionDef(id='project.' + name, command='project_' + name, tags=('project', 'asset', name),
                               description=description, input_schema=ue_asset_contract.schema(action),
                               risk='low' if action == 'snapshot-asset-state' else 'moderate')
        server.register_host_action(definition, partial(run_workflow, project, action))
    for action, (summary, fields) in WORKFLOWS.items():
        name = action.replace('-', '_')
        schema = {'type':'object', 'properties':{f:{'type':'string'} for f in fields}, 'additionalProperties':False}
        if action == 'discover-editor-tools':
            schema['properties']['Probe'].update(enum=['local', 'fab-public'])
        if action == 'build':
            schema['properties']['CppPreflight'].update(enum=['off','clangd'],default='off',
                description='Optional cold diagnostics for auto builds. Not required for compilation.')
            schema['properties']['Execution']={'type':'string','enum':['sync','background'],
                'description':'Background returns an ID immediately. Wait in short calls until outcome is succeeded, failed or unknown.'}
            schema['properties']['BuildMode'].update(enum=['auto','force','serial'],default='auto',
                description='Use serial (one local action without UBA) only when advised. Force is for regression. Failure guards still apply.')
            schema['properties']['Restart'].update(enum=['auto','offscreen','never','owned'], default='auto',
                description='Auto includes editors opened outside the framework after project and PID verification.')
            schema['properties']['EnvironmentChange'].update(minLength=8,maxLength=240,
                description='Only after resolving an external failure. State what changed. Never retry an uncertain operation.')
        if action == 'open-editor':
            schema['properties']['Mode'].update(enum=['auto','window','offscreen'],default='auto',
                description='Auto reuses the session or opens offscreen. Use window for visible interaction.')
        if action == 'install-template-assets':
            schema['required'] = ['Template']
        if action == 'find-object':
            schema['required'] = ['Name']
        if action == 'generate-cpp-database':
            schema['required'] = ['SourceFile']
        if action == 'test':
            schema['properties']['TestName'].update(pattern=r'^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$',
                maxLength=200, description='Exact dotted automation identifier, for example PlayableRelay.Seed.Win.')
        if action == 'package-playtest':
            schema['required'] = ['Revision','Destination']
        definition = ActionDef(id='project.' + name, command='project_' + name, tags=('project', name),
                               description=summary, input_schema=schema, risk='moderate')
        handlers = {'open-editor':partial(lifecycle,'open'), 'build':build,
                    'prepare-cpp-index':partial(cpp.prepare,project,resolve_engine,partial(run_workflow,project)),
                    'play':partial(game_start,interactive=True), 'test':partial(lifecycle,'test')}
        server.register_host_action(definition, handlers.get(action, partial(run_workflow, project, action)))
    server.register_host_action(ActionDef(id='project.verify_gameplay', command='project_verify_gameplay',
        tags=('project','capture'), description='Verify a fresh PIE run from Design/Playtests/<scenario>.json.',
        input_schema={'type':'object','properties':{'scenario':{'type':'string','pattern':'^[A-Za-z0-9_-]{1,64}$'},
            'route':{'enum':[0,1,2,3,4,5,6,7,8,'auto']}}, 'required':['scenario'],'additionalProperties':False},
        risk='moderate'), partial(run_capture, project, 'verify-gameplay'))

    for action in ('capture-gameplay', 'capture-editor-viewport'):
        name = action.replace('-', '_')
        fields = CAPTURE_PROPERTIES if action == 'capture-gameplay' else {k: CAPTURE_PROPERTIES[k] for k in ('map', 'reportDir')}
        definition = ActionDef(id='project.' + name, command='project_' + name, tags=('project', 'capture'),
            description='Capture the bound project through its native UEEditorMCP viewport.',
            input_schema={'type': 'object', 'properties': fields, 'additionalProperties': False}, risk='moderate')
        server.register_host_action(definition, partial(run_capture, project, action))
