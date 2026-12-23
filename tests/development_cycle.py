"""Windows CI contracts for interrupted builds, stale evidence and gameplay verdicts."""
from pathlib import Path
import asyncio
from contextlib import nullcontext
import subprocess
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import ue_project_state as dev
import ue_game_entry as entry
import ue_play_checks as play
import ue_mcp_capture as capture

def pose(seconds, yaw, camera=0, **other):
    fields = dict(generation=1,world='A',actor='A.O',target='A.C',pawn='A.P',
                  frameOffset=.03,seconds=seconds,object=[0,0,0,0,yaw,0],camera=[0,0,0,0,camera,0])
    return dict(pose={**fields, **other})


turn = [pose(0,170),pose(.5,-170),pose(1,-150)]
assert play.motion(turn)['yawPerSecond']==40 and play.motion(turn)['cameraYaw']==0
moving_view = play.motion([pose(i,0,i*30) for i in range(3)])
assert moving_view['yaw']==0 and moving_view['cameraYaw']==60
for mismatch in (dict(generation=2),dict(world='B'),dict(pawn='P2'),dict(target='A.Other'),
                 dict(issue='unbound_component'),dict(frameOffset=.9)):
    assert play.motion(turn+[pose(2,-120,**mismatch)])['status']=='inconclusive'
assert play.motion(turn[:1]*5)['status']=='inconclusive'
assert play.motion(turn+turn)['status']=='inconclusive'
assert play.motion(turn)['lastSample'] == dict(xyz=[0,0,0], yaw=-150, cameraYaw=0, seconds=1)
assert 'lastSample' not in play.motion(turn+turn)
partial = dict(status='failed', report='r', requestedInputs=[{}]*4,
               inputs=[dict(handled=True),dict(handled=False),dict(handled=None)])
capture.capture_result(SimpleNamespace(), partial, {})
assert partial['inputSummary'] == dict(requested=4, acknowledged=3, handled=1, unhandled=1)
assert partial['status']=='failed' and 'acceptance' not in partial
assert partial['worldTransition']=='reload_not_tracked'
travel = dict(requestedInputs=[dict(key='X',event='press')],inputs=[dict(handled=False)], worldChanges=[9])
assert capture.transition_summary(travel)=='world_changed'
travel['reloadKey']='X'
assert capture.transition_summary(travel)=='reload_unconfirmed'
travel['reloads']=[dict(inputIndex=0,previousGeneration='a',worldGeneration='b',playerReady=True)]
assert capture.transition_summary(travel)=='reload_confirmed'
travel['reloads'][0]['playerReady']=False
assert capture.transition_summary(travel)=='reload_unconfirmed'

with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    project = root/'Reuse.uproject'
    project.write_text('{}')
    cfg = root/'Config/DefaultEngine.ini'
    cfg.parent.mkdir()
    def configure(level):
        cfg.write_text('[/Script/EngineSettings.GameMapsSettings]\nGameDefaultMap=/Game/'+level)
    configure('A')
    source,assets = dev.fingerprint(project),dev.fingerprint(project,True)
    configure('B')
    assert source==dev.fingerprint(project) and assets!=dev.fingerprint(project,True)
    reload_before = dev.reload_config(project)
    cfg.write_text(cfg.read_text()+'\n\n[/Script/NavigationSystem.RecastNavMesh]\nRuntimeGeneration=Dynamic\n')
    assert source==dev.fingerprint(project) and dev.reload_config(project)!=reload_before
    cfg.write_text(cfg.read_text()+'UnknownRule=True\n')
    assert source!=dev.fingerprint(project)
    configure('B')
    for name in ('Build/Build.version','Binaries/Win64/UnrealEditor.exe','Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll'):
        f = root/'Engine'/name
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(b'engine')
    dll = root/'Binaries/Win64/UnrealEditor-Reuse.dll'
    dll.parent.mkdir(parents=True)
    dll.write_bytes(b'module')
    (dll.parent/'UnrealEditor.modules').write_text(json.dumps({'Modules':{'Reuse':dll.name}}))
    dev.save(project,'build',source=source,modules=dev.modules(project),engine=str(root),id='original',
             completedTicks=14,context=dev.build_context(project,root,None))
    dev.save(project,'attempt',summary={'ok':True})
    editor = dict(pid=101, start='16', exe=str(root/'Engine/Binaries/Win64/UnrealEditor.exe'),
                  role='editor',offscreen=True,loaded=[str(dll)])
    def unchanged(name, args):
        assert name=='editor.get_project_identity'
        return dict(pid=101,success=True,project_file=str(project))
    def resolve(*args):
        return root
    with patch.object(dev,'processes',return_value=[editor]):
        def attempt(**args):
            return dev.rebuild(project, args, None, unchanged, None, resolve)
        reused = attempt()
        assert reused['success'], reused
        assert reused['receipt']['id']=='original' and reused['receipt']['reused']
        assert dev.lookup(project,reused['operationId'])['operation']['outcome']=='succeeded'
        assert dev.status(project,resolve)['buildAction']=='reuse'
        assert attempt(Restart='never',BuildMode='force')['error']=='editor_active'
        assert attempt(Restart='never',Target='Different')['error']=='editor_active'
        assert dev.status(project,resolve)['operation']['outcome']=='failed'
        dev.save(project,'operation',kind='open',id='lost',phase='open')
        assert attempt()['success']
        assert dev.lookup(project,'lost')['operation']['outcome']=='unknown'
        dev.save(project,'operation',kind='build',id='lost-build',phase='build')
        assert dev.lookup(project,'lost-build')['operation']['state']=='interrupted_check_processes'
        for _ in range(2):
            assert attempt()['error']=='interrupted_build'
        assert attempt(Restart='never',EnvironmentChange='UBT confirmed exited')['error']=='editor_active'
        config = cfg.read_text()
        cfg.write_text(config,encoding='utf-16')
        assert source==dev.fingerprint(project)
        with patch.object(dev,'processes',return_value=[]):
            assert attempt()['receipt']['loaded']=='disk_ready'
        dll.write_bytes(b'changed')
        assert attempt(Restart='never')['error']=='editor_active'

with subprocess.Popen([sys.executable,'-c','import sys;sys.stdin.read()'],stdin=subprocess.PIPE) as child:
    with dev.watch_exit(child.pid) as exited:
        assert not exited(0)
        child.stdin.close()
        assert exited(10000)

failure = r"""
Compile action will retry without UBA
C:\Games\Module\Pawn.cpp(35,63): error C4458: same name as member
UbaSessionServer - ERROR opening file UnrealEditor-Example.dll for write (being used by another process)
LINK : fatal error LNK1104: UnrealEditor-Example.dll
"""
diagnosis = dev.diagnose(failure)
assert diagnosis['ubaRetried'] and diagnosis['issues'][0]['line']==35
assert [i['kind'] for i in diagnosis['issues']]==['source','file_in_use','link']
assert not dev.diagnose('OtherCompilationError 5')['issues']
assert dev.diagnose('LINK : error LNK2019: missing FThing')['issues'][0]['kind']=='symbol'

retry = """Found Visual Studio toolchain (Version=14.44, Error=False)
Link [x64] Editor.lib: Exited with error code 9666. This action will retry without UBA
Link [x64] Editor.lib [NoUba]: Exited with error code 5 . The build will fail.
Result: Failed (OtherCompilationError)"""
report = dev.diagnose(retry)
assert report['issues'][0]['exitCode']==5 and report['issues'][0]['stage']=='link'
assert report['processExits'][0]['retry'] and report['result']=='Failed (OtherCompilationError)'
assert len(dev.diagnose(retry.replace('Link','Compile'))['processExits'])==2
assert len(report['issues'])==1 and report['ubaRetried']
assert not dev.diagnose('Compile [NoUba]: Exited with error code 5')['ubaRetried']
assert dev.diagnose('Example.cpp(2): fatal error C3859: Failed to create virtual memory')['issues'][0]['kind']=='resources'
assert dev.diagnose('Example.cpp(2): fatal error C1083: missing header')['issues'][0]['kind']=='source'
denied = 'Example.cpp(2): fatal error C1083: Cannot open Example.cpp.obj: Permission denied'
assert dev.diagnose(denied)['issues'][0]['kind']=='access_denied'

with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    project = root/'Demo.uproject'
    project.write_text('{}')
    level = '/Game/Maps/Entry'
    config = root/'Config'
    config.mkdir()
    mode = '/Script/Demo.MyMode'
    settings = '[/Script/EngineSettings.GameMapsSettings]\n'
    (config/'DefaultGame.ini').write_text(settings+'GlobalDefaultGameMode='+mode)
    (config/'DefaultEngine.ini').write_text(settings+'GameDefaultMap='+level+'.Entry')
    assert [item['code'] for item in entry.plan(project)['issues']]==['wrong_config_file','map_not_found']
    assert entry.startup_error(entry.plan(project,'C:/PortableGit/Game/Maps/Entry'))=='invalid_map_package'
    assert entry.package('/Game/../foreign') is None and entry.package('/Game/Maps/Entry.Other') is None
    (root/'Content/Maps').mkdir(parents=True)
    (root/'Content/Maps/Entry.umap').touch()
    (config/'DefaultEngine.ini').write_text(settings+'GameDefaultMap='+level+'\nGlobalDefaultGameMode='+mode)
    assert not entry.plan(project)['issues']
    row = dict(project=str(project),pid=42,world='PIE',package='/Game/Maps/UEDPIE_0_Entry',
               gameMode=mode, controller='PlayerController',pawn='Pawn',begun=True,possessed=True,local=True)
    assert entry.evaluate(project,42,level,row)['ready']
    for key,value in dict(pid=1,project='elsewhere',world='',package='/Game/Other',gameMode='/Script/Engine.GameModeBase',
                          pawn='',controller='',begun=False,possessed=False,local=False).items():
        assert not entry.evaluate(project,42,level,{**row,key:value})['ready'],key
    assert entry.evaluate(project,42,level,dict(row,gameMode='Override'),'Override')['ready']
    log = root/'Saved/Logs'/('RelayBuild-'+'1'*32+'.log')
    log.parent.mkdir(parents=True)
    log.write_text(retry)
    def failed(*args):
        return dict(success=False,stdout='BUILDING project=demo log='+str(log))
    with patch.object(dev,'processes',return_value=[]):
        def attempt(params={}, runner=failed):
            return dev.rebuild(project,params,runner,None,None)
        original = attempt()
        assert original['receipt']['reason']=='process_exit' and original['receipt']['nextBuildMode']=='serial'
        assert attempt()['error']=='unchanged_build_failure'
        assert attempt({'BuildMode':'force'})['error']=='unchanged_build_failure'
        def serial(name, params):
            assert name=='build' and params=={'BuildMode':'serial'}
            return failed()
        limited = attempt({'BuildMode':'serial'}, serial)
        assert limited['receipt']['mode']=='serial' and 'nextBuildMode' not in limited['receipt']
        assert attempt({'BuildMode':'serial'})['error']=='unchanged_build_failure'
        old = dev.lookup(project,original['operationId'])['operation']
        assert old['diagnosis']['first']['exitCode']==5 and old['recovery']==original['recovery']
        log.write_text(denied+'\n'+retry)
        access = attempt({'EnvironmentChange':'Repaired compiler installation'})['receipt']
        assert access['reason']=='access_denied' and 'nextBuildMode' not in access
        assert attempt({'BuildMode':'serial'})['error']=='unchanged_build_failure'
        log.write_text('Enqueued tasks')
        assert attempt({'EnvironmentChange':'Linker repaired'})['receipt']['reason']=='interrupted'
        assert attempt({'EnvironmentChange':'Linker repaired'})['error']=='unchanged_build_failure'
        project.write_text('{"updated":true}')
        assert attempt(runner=lambda *_:dict(success=False,error='workflow_timeout'))['error']=='build_timeout'
        assert attempt({'BuildMode':'serial'})['error']=='unchanged_build_failure'
        assert attempt()['error']=='unchanged_build_failure'
        assert dev.close_editor(project,{'pid':42},None)['error']=='editor_identity_mismatch'
        def incomplete(*args):
            return dict(success=True, stdout='BUILDING project=demo log='+str(log))
        project.write_text('{}')
        log.unlink()
        assert attempt(runner=incomplete)['receipt']['reason']=='missing_log'
        log.write_text('Result: Succeeded')
        assert attempt({'EnvironmentChange':'Log restored'}, incomplete)['error']=='build_unconfirmed'
        assert dev.current(project)=='no_build_receipt'

with TemporaryDirectory() as root:
    root = Path(root).resolve()
    project = root/'Demo.uproject'
    project.write_text('{}')
    cpp = root/'Source/Pawn.cpp'
    cpp.parent.mkdir()
    cpp.write_text('a')
    before = dev.fingerprint(project)
    xml = root/'Saved/UnrealBuildTool/BuildConfiguration.xml'
    xml.parent.mkdir(parents=True)
    empty = '<?xml version="1.0" encoding="utf-8" ?>\r\n<Configuration xmlns="https://www.unrealengine.com/BuildConfiguration">\r\n</Configuration>'
    xml.write_bytes(empty.encode('utf-8-sig'))
    assert before == dev.fingerprint(project)
    xml.write_text(empty.replace('</Configuration>', '<BuildConfiguration><bAllowUBAExecutor>false</bAllowUBAExecutor></BuildConfiguration></Configuration>'))
    assert before != dev.fingerprint(project)
    xml.write_text('<Configuration')
    assert before != dev.fingerprint(project)
    xml.unlink()
    log = root/'Saved/Logs'/('RelayBuild-'+'a'*32+'.log')
    log.parent.mkdir(parents=True)
    log.write_text(failure)
    attempts = []
    def workflow(name,params):
        attempts.append(name)
        if len(attempts)>1:
            xml.write_text(empty)
            log.write_text('Result: Succeeded')
        return dict(stdout='BUILDING project=test selector=default log='+str(log),success=len(attempts)>1)
    def no_action(*args):
        raise AssertionError(args)
    with patch.object(dev, 'processes', return_value=[]):
        def build():
            return dev.rebuild(project,{},workflow,no_action,no_action)
        assert build()['error']=='build_failed'
        assert build()['error']=='unchanged_compiler_error' and len(attempts)==1
        assert dev.rebuild(project,dict(EngineRoot='',BuildMode='force'),workflow,None,None)['error']=='unchanged_compiler_error'
        assert dev.rebuild(project,dict(BuildMode='serial'),workflow,None,None)['error']=='unchanged_compiler_error'
        cpp.write_text('b')
        dll = root/'Binaries/Win64/UnrealEditor-Demo.dll'
        dll.parent.mkdir(parents=True)
        dll.write_bytes(b'compiled')
        (dll.parent/'UnrealEditor.modules').write_text(json.dumps({'Modules':{'Demo':dll.name}}))
        assert build()['success']
        assert dev.current(project)=='current'
        editor = dict(pid=42,start=str(2**62),exe='UnrealEditor.exe',offscreen=True,loaded=[str(dll)])
        assert dev.current(project,42,[editor])=='current'
        assert dev.current(project,42,[dict(editor,start='1')])=='editor_predates_build'
        assert dev.current(project,42,[dict(editor,loaded=[])])=='loaded_modules_unconfirmed'
        editor.update(role='editor',offscreen=False)
        calls = []
        playing = True
        def invoke(name,params):
            global playing
            calls.append(name)
            tool = 'EditorToolset.EditorAppToolset.StopPIE'
            if name=='project.native_call':
                assert params==dict(tool=tool,access='write',arguments={})
                playing=False
            if name=='editor.request_shutdown':
                assert not playing and params==dict(expected_pid=42,force=False)
            if name=='editor.checkpoint_packages':
                assert not playing and params==dict(expected_pid=42,map='/Game/Test')
                return dict(success=True,pid=42,map='/Game/Test',clean=True,saved=2,backup='copy')
            return dict(success=True,pid=42,editor_map='/Game/Test',project_file=str(project),
                        state='Playing' if playing else 'Stopped',provider='epic-unreal-mcp',tools=[dict(tool=tool)],
                        schema=dict(annotations=dict(accessMode='write')),tool=tool,access='write',nativeResult={})
        with patch.object(dev,'processes',return_value=[editor]):
            for policy in ('never','owned','offscreen'):
                assert dev.rebuild(project,{'Restart':policy},no_action,invoke,no_action)['error']=='editor_active'
            assert dev.close_editor(project,{'pid':41},invoke)['error']=='editor_identity_mismatch'
            assert not calls
            def denied(name, params):
                if name=='project.native_call':
                    return dict(success=False)
                return invoke(name,params)
            assert dev.rebuild(project,{},no_action,denied,no_action)['error']=='pie_stop_unconfirmed'
            assert 'editor.checkpoint_packages' not in calls and 'editor.request_shutdown' not in calls
            def unsaved(name,params):
                if name=='editor.checkpoint_packages':
                    return dict(success=False,error='read only')
                return invoke(name,params)
            playing=False
            assert dev.close_editor(project,{'pid':42},unsaved)['error']=='save_unconfirmed'
            assert 'editor.request_shutdown' not in calls
        playing=True
        calls.clear()
        with patch.object(dev,'processes',side_effect=[[editor],[editor],[]]), \
                patch.object(dev,'watch_exit',return_value=nullcontext(lambda ms: True)):
            closed = dev.close_editor(project,{'pid':42},invoke)
            assert closed['success'] and closed['receipt']['adopted'] and closed['receipt']['stoppedPIE']
            assert closed['receipt']['saved']==2 and closed['receipt']['backup']=='copy'
            assert calls.index('project.native_call')<calls.index('editor.checkpoint_packages')<calls.index('editor.request_shutdown')
        with patch.object(dev,'processes',side_effect=[[editor],[dict(editor,start='7')]]):
            assert dev.close_editor(project,{'pid':42},invoke)['error']=='session_changed'
            assert calls.count('editor.request_shutdown')==1
        with patch.object(dev,'processes',return_value=[editor]), \
                patch.object(dev,'watch_exit',return_value=nullcontext(lambda ms: False)):
            assert dev.close_editor(project,{'pid':42},invoke)['error']=='exit_pending'
            assert dev.close_editor(project,{'pid':42},invoke)['error']=='exit_pending'
            assert calls.count('editor.request_shutdown')==2
        dev.save(project,'play',build=dev.read(project,'build')['id'],assets=dev.fingerprint(project,True),verdict='passed')
        assert dev.status(project)['lastPlay']=='passed'
        cpp.write_text('c')
        assert dev.current(project)=='source_changed' and dev.status(project)['lastPlay']=='stale'
        cpp.write_text('b')
        dll.write_bytes(b'replaced')
        assert dev.current(project)=='modules_changed_or_unknown'

spec = dict(map='/Game/Test',profile='normal',category='LogGame',duration=5,initial={'alive':True},
            always={'speed':120},steps=[{'score':1},{'score':2}],inputs=[{'at':0,'key':'W','event':'press'}])
play.validate(spec)
assert 'active PIE' in capture.capture_recovery('active_pie', {})
assert 'unverified' in capture.capture_recovery('scene_blank', {})
assert 'operationId' in capture.capture_recovery('scene_blank', {}, pending=True)
request = {'requestedInputs': spec['inputs']}
assert 'No input acknowledged' in capture.capture_recovery('native_capture_failed', request)
request['inputs'] = spec['inputs']
assert 'No input acknowledged' not in capture.capture_recovery('native_capture_failed', request)
with TemporaryDirectory() as root:
    root = Path(root).resolve()
    project = root/'Game.uproject'
    project.write_text('{}')
    scenarios = root/'Design/Playtests'
    scenarios.mkdir(parents=True)
    (scenarios/'move.json').write_text(json.dumps(spec))
    dev.save(project,'build',id='current-build')
    opts = SimpleNamespace(project=project,spec=spec,scenario='move',scenario_hash=play.load(project,'move')[1])
    opts.expected_mode,opts.observe,opts.check_start = None,None,False
    for n,route in enumerate([0,0,1]):
        item = dict(report=f'run{n}',route=route,scope={'build':'current-build','scenario':opts.scenario_hash},
                    status='failed',error='game_entry_mismatch',entry={'ready':False,'issues':['wrong_game_mode']})
        with dev.operation(project,'capture',str(n)) as state:
            capture.capture_result(opts,item,state)
        assert ('repeat' in item)==(n==1)
        receipt = dev.lookup(project,str(n))['operation']
        assert receipt['phase']=='finished' and receipt['outcome']=='failed' and receipt['issues']==['wrong_game_mode']
    run = dict(editorPid=3)
    async def probe(session, name, params):
        if name == 'editor.get_project_identity':
            return dict(project_file=str(project),pid=3,editor_map=spec['map'])
        assert name=='project.snapshot_asset_state' and params['map']==spec['map']
        return {'receipt':{'result':{'dirty_packages':[]}}}
    with patch.object(play,'current',return_value='current'):
        for stage in ('before','after'):
            asyncio.run(play.verify_scope(probe,None,opts,run,stage))
        assert run['scope']['build']=='current-build'
        (scenarios/'move.json').write_text(json.dumps(dict(spec,duration=9)))
        try:
            asyncio.run(play.verify_scope(probe,None,opts,run,'after'))
        except ValueError as exc:
            assert 'inputs changed' in str(exc)
        else:
            raise AssertionError('A mid-run scenario edit must invalidate play')
def event(**fields):
    return {'category':'LogGame','message':'RelayState '+json.dumps(dict({'speed':120},**fields))}
record = dict(inputs=[{}], clockConfirmed=True)
events = [event(alive=True),event(score=1),event(score=2)]
def verdict(rows=events,run=record,**override):
    return play.assess(dict(spec,**override),rows,run)['verdict']
assert verdict()=='passed' and verdict(events[:-1])=='failed'
assert verdict([event(alive=False)]*113)=='inconclusive'
assert verdict(events+[event(speed=10)])=='invalid'
assert verdict(profile='assisted')=='assisted'
motion_rules = dict(observe={'actor':'@pawn'},motion={'minAbsYaw':30,'maxAbsCameraYaw':1})
play.validate(dict(spec,**motion_rules))
assert verdict(run=dict(record,motion=play.motion(turn)),**motion_rules)=='passed'
assert verdict(run=dict(record,motion=moving_view),**motion_rules)=='failed'
assert verdict(**motion_rules)=='inconclusive'
assert verdict(reloadKey='R')=='inconclusive'
restart_input = [dict(key='R',event='press')]
reload_proof = dict(previousGeneration='a', worldGeneration='b', playerReady=True, inputIndex=0)
assert verdict(run=dict(record,inputs=restart_input,reloads=[reload_proof]),reloadKey='R')=='passed'
for bad in ({}, dict(reload_proof, playerReady=False), dict(reload_proof, inputIndex=1), dict(reload_proof, worldGeneration='a')):
    assert verdict(run=dict(record,inputs=restart_input,reloads=[bad]),reloadKey='R')=='inconclusive'
assert verdict([event(alive=True),event(alive=True)],steps=[{'alive':True}])=='inconclusive'
assert verdict(run=dict(record,clockConfirmed=False))=='inconclusive'
assert verdict(routes=['gate'])=='failed' and verdict(events+[event(checkpoint='gate')], routes=['gate'])=='passed'
assert verdict(run=dict(record,checks=[dict(ok=False)]))=='invalid'
assert 'dark' in play.visual([bytes(300)])['review']
print('DEVELOPMENT_CYCLE_OK')
