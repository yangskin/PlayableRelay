"""Check the packaged project workflow registration contract without Unreal."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import json
import hashlib
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
module_spec = importlib.util.spec_from_file_location('relay_workflows', root / 'tools/ue_mcp_workflows.py')
workflows = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(workflows)

class ActionDef:
    def __init__(self, **values):
        self.__dict__.update(values)

class Server:
    def __init__(self):
        self.actions = {}
    def get_registry(self):
        return self
    def register(self, definition):
        self.actions[definition.id] = definition
    def register_host_action(self, definition, handler):
        self.actions[definition.id] = definition
        setattr(definition, 'handler', handler)

package = types.ModuleType('ue_editor_mcp')
package.__path__ = []
registry = types.ModuleType('ue_editor_mcp.registry')
registry.ActionDef = ActionDef
sys.modules['ue_editor_mcp'] = package
sys.modules['ue_editor_mcp.registry'] = registry
with tempfile.TemporaryDirectory() as temp:
    project = Path(temp).resolve() / 'Game.uproject'
    project.write_text('{}', encoding='utf-8')
    def observe(pid,level):
        return dict(success=True,project_file=str(project),pid=pid,editor_map=level)
    def probe(*args):
        assert args==('editor.get_project_identity',{})
        return next(observations)
    with patch.object(workflows.time,'sleep'):
        observations = iter([observe(42,'/Temp/Untitled_0'),observe(42,'/Game/Test')])
        launch = dict(pid=42)
        pending = workflows.await_editor_map(project,launch,'/Game/Test',probe)
        assert pending is None, pending
        assert launch['mapPolls']==1 and launch['map']=='/Game/Test'
        observations = iter([observe(42,''),observe(43,'/Game/Test')])
        assert workflows.await_editor_map(project,dict(pid=42),'/Game/Test',probe)['error']=='editor_identity_mismatch'
        observations = iter([observe(42,'/Game/Elsewhere')])
        assert workflows.await_editor_map(project,dict(pid=42),'/Game/Test',probe,0)['error']=='editor_map_mismatch'
    server = Server()
    workflows.register(server, project)
    discovery = server.actions['project.discover_editor_tools']
    assert discovery.input_schema['properties']['Probe']['enum'] == ['local', 'fab-public']
    assert not discovery.input_schema.get('required')
    assert discovery.handler({'tool_name': 'InstallFabListing'})['error'] == 'invalid_workflow_arguments'
    template = server.actions['project.install_platforming_template_assets']
    assert set(template.input_schema['properties']) == {'EngineRoot'}
    assert not template.input_schema['additionalProperties']
    assert template.handler({'source': 'user-path'})['error'] == 'invalid_workflow_arguments'
    named_test = server.actions['project.test']
    assert named_test.input_schema['properties']['TestName']['maxLength'] == 200
    assert 'TestName' not in named_test.input_schema.get('required', [])
    record_actor = server.actions['project.record_actor_properties']
    compare_actor = server.actions['project.compare_actor_properties']
    assert record_actor.input_schema['required'] == ['task', 'map', 'actor', 'properties']
    assert record_actor.input_schema['properties']['properties']['uniqueItems']
    assert compare_actor.input_schema['required'] == ['task']
    assert not compare_actor.input_schema['additionalProperties']
    assert compare_actor.handler({'task':'timing', 'project':'other.uproject'})['error'] == 'invalid_handoff_request'
    assert record_actor.handler({'task':'timing'})['error'] == 'invalid_handoff_request'
    cpp = server.actions['project.generate_cpp_database']
    assert cpp.input_schema['required'] == ['SourceFile'] and not cpp.input_schema['additionalProperties']
    assert cpp.handler({'Command':'anything'})['error'] == 'invalid_workflow_arguments'
    location = server.actions['project.locate_cpp_definition']
    assert location.input_schema['required'] == ['SourceFile','Line','Symbol']
    assert location.handler({'SourceFile':'Source/Game.cpp','Line':True,'Symbol':'GetWorld'})['error'] == 'invalid_cpp_location'
    assert set(server.actions['project.prepare_cpp_index'].input_schema['properties']) == {'Target','EngineRoot'}
    schema = server.actions['project.package_playtest'].input_schema
    assert schema['required'] == ['Revision', 'Destination']
    assert 'ControlsFile' in schema['properties']
    assert schema['additionalProperties'] is False
    assert server.actions['project.find_object'].input_schema['required'] == ['Name']
    capture = server.actions['project.capture_gameplay']
    verify = server.actions['project.verify_gameplay']
    assert 'project.development_status' in server.actions
    assert server.actions['editor.get_pie_runtime'].input_schema['properties']['observe']==capture.input_schema['properties']['observe']
    assert 'operationId' in server.actions['project.development_status'].input_schema['properties']
    assert server.actions['project.build'].input_schema['properties']['BuildMode']['enum']==['auto','force','serial']
    assert server.actions['editor.checkpoint_packages'].input_schema['required']==['expected_pid','map']
    assert server.actions['project.build'].input_schema['properties']['Restart']['default']=='auto'
    assert server.actions['project.build'].input_schema['properties']['CppPreflight']['default']=='off'
    assert server.actions['project.open_editor'].input_schema['properties']['Mode']['default']=='auto'
    assert server.actions['project.development_status'].input_schema['properties']['details']['type']=='boolean'
    assert server.actions['project.close_editor'].input_schema['required']==['pid']
    start = server.actions['project.check_game_start']
    assert start.input_schema['additionalProperties'] is False
    assert start.handler({'Map':'/Game/Missing'})['error']=='game_entry_invalid'
    assert start.handler({'Map':'C:/Git/Game/Bad'})['error']=='game_entry_invalid'
    assert not verify.handler({'scenario':'../other'})['success']
    assert not verify.handler({'scenario':'gate','route':9})['success']
    def route_result(verdict):
        return {'success':verdict=='passed','receipt':dict(acceptance=dict(verdict=verdict),
                routeCount=3,capture='passed',scope={'build':'same'})}
    for sequence in (['failed','passed'], ['invalid'], ['inconclusive'], ['assisted']):
        with patch.object(workflows,'run_capture',side_effect=[route_result(v) for v in sequence]) as invoked:
            explored = workflows.explore_routes(project,{'scenario':'gate','route':'auto'})
            assert [item.args[-1]['route'] for item in invoked.call_args_list]==list(range(len(sequence)))
            assert explored['success']==(sequence[-1]=='passed')
    assert capture.input_schema['properties']['inputs']['items']['required'] == ['at', 'key', 'event']
    assert server.actions['project.capture_editor_viewport'].input_schema['additionalProperties'] is False
    assert not capture.handler({'command': 'unexpected'})['success']
    assert not capture.handler({'inputs': [{'at': 0, 'key': 'E', 'event': 'bogus'}]})['success']
    assert not capture.handler({'inputs': [{'at': -0.5, 'key': 'E', 'event': 'press'}]})['success']
    runtime = project.parent / '.playablerelay/runtime'
    files = ('scripts/deploy.ps1', 'scripts/visuals.ps1', 'tools/ue_mcp_capture.py',
             'tools/ue_mcp_client.py', 'tools/ue_project_state.py', 'tools/ue_game_entry.py', 'tools/ue_play_checks.py', 'offline/prepare-media-tools.ps1')
    for file in files:
        path = runtime / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(file, encoding='utf-8')
    (runtime / 'release-manifest.json').write_text(json.dumps({'files': {
        file: hashlib.sha256((runtime / file).read_bytes()).hexdigest() for file in files}}), encoding='utf-8')
    seen = {}
    def fake_run(command, **kwargs):
        seen['command'] = command
        assert '-NonInteractive' in command and kwargs['stdin'] == workflows.subprocess.DEVNULL
        seen['request'] = json.loads(Path(command[command.index('-ArgsFile') + 1]).read_text(encoding='utf-8'))
        return types.SimpleNamespace(returncode=0, stdout='{"status":"passed","report":"receipt.json"}', stderr='x' * 10000)
    request = {'duration': 4, 'frameRate': 10, 'inputs': [{'at': 1, 'key': 'E', 'event': 'press'}],
               'logCategories': ['LogTest'], 'expectedLogEvents': [{'category': 'LogTest', 'contains': 'started'}]}
    with patch.dict('os.environ', {'SystemRoot': 'C:/Windows'}), patch.object(workflows.subprocess, 'run', fake_run):
        result = capture.handler(request)
        assert result['success'] and result['receipt']['report'] == 'receipt.json'
        assert len(result['diagnostic']) == 4096 and result['diagnosticTruncated']
        with patch.object(workflows.subprocess, 'run', return_value=types.SimpleNamespace(
                returncode=1, stdout='{"status":"failed","error":"source_unavailable","recovery":"Enable capture"}', stderr='error')):
            failed = capture.handler({})
            assert not failed['success'] and failed['error'] == 'source_unavailable' and failed['recovery'] == 'Enable capture'
        with patch.object(workflows.subprocess, 'run', return_value=types.SimpleNamespace(returncode=0, stdout='invalid', stderr='')):
            assert not capture.handler({})['success']
    assert seen['request']['inputs'] == request['inputs']
    assert seen['command'][seen['command'].index('-DurationSeconds') + 1] == '4'
    script = runtime / 'scripts/editor-workflow.ps1'
    script.write_text('workflow', encoding='utf-8')
    manifest = json.loads((runtime / 'release-manifest.json').read_text(encoding='utf-8'))
    manifest['files']['scripts/editor-workflow.ps1'] = hashlib.sha256(script.read_bytes()).hexdigest()
    (runtime / 'release-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    def fake_workflow(command, **kwargs):
        assert '-NonInteractive' in command and kwargs['stdin'] == workflows.subprocess.DEVNULL
        log = project.parent/'Saved/Logs'/('RelayBuild-'+'a'*32+'.log')
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text('Result: Succeeded')
        dll = project.parent/'Binaries/Win64/UnrealEditor-Game.dll'
        dll.parent.mkdir(parents=True, exist_ok=True)
        dll.write_bytes(b'compiled')
        (dll.parent/'UnrealEditor.modules').write_text(json.dumps({'Modules':{'Game':dll.name}}))
        return types.SimpleNamespace(returncode=0, stdout='BUILDING project=Demo selector=default log='+str(log))
    with patch.dict('os.environ', {'SystemRoot': 'C:/Windows'}), patch.object(workflows.subprocess, 'run', fake_workflow), patch.object(workflows.development, 'processes', return_value=[]):
        assert server.actions['project.build'].handler({})['success']
    pending = {'status':'failed','error':'editor_start_pending','pid':4242,'message':'Listener warming','recovery':'Retry on the same project'}
    result = types.SimpleNamespace(returncode=1,stdout=json.dumps(pending))
    with patch.dict('os.environ', {'SystemRoot':'C:/Windows'}), patch.object(workflows.subprocess,'run',return_value=result), patch.object(workflows.development,'processes',return_value=[]):
        response = server.actions['project.open_editor'].handler({})
        assert response['error'] == pending['error'] and response['pid'] == 4242 and response['receipt'] == pending
    editor = dict(pid=42,start='15',exe='Editor',role='editor',offscreen=True)
    with patch.object(workflows, 'run_workflow',return_value=dict(success=False,error='probe')) as run, \
            patch.object(workflows.development,'processes',return_value=[]) as rows, \
            patch.object(workflows.development,'shutdown',return_value=dict(success=True)) as close, \
            patch.object(server,'_execute_action',create=True,return_value=observe(42,'/Game/Test')):
        open_editor = server.actions['project.open_editor'].handler
        assert open_editor({})['error']=='probe'
        assert run.call_args.args[2]['Mode']=='offscreen'
        rows.return_value = [dict(editor,offscreen=False)]
        open_editor({'Mode':'offscreen'})
        assert run.call_args.args[2]['Mode']=='window'
        rows.return_value = [editor]
        open_editor({})
        assert run.call_args.args[2]['Mode']=='offscreen' and not close.called
        open_editor({'Mode':'window'})
        assert close.call_args.args[-1]=='offscreen'
        assert run.call_args.args[2]==dict(Mode='window',Map='/Game/Test')
    (runtime / files[0]).write_text('tampered', encoding='utf-8')
    assert capture.handler({})['error'] == 'project_capture_unavailable'
print('WORKFLOW_SCHEMA_OK')
