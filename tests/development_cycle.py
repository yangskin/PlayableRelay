"""Windows CI contracts for interrupted builds, stale evidence and gameplay verdicts."""
from pathlib import Path
import asyncio
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import ue_project_state as dev
import ue_play_checks as play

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
        return dict(stdout='BUILDING project=test selector=default log='+str(log),success=len(attempts)>1)
    def no_action(*args):
        raise AssertionError(args)
    with patch.object(dev, 'processes', return_value=[]):
        def build():
            return dev.rebuild(project,{},workflow,no_action,no_action)
        assert build()['error']=='build_failed'
        assert build()['error']=='unchanged_compiler_error' and len(attempts)==1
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
        with patch.object(dev,'processes',return_value=[editor]):
            assert build()['error']=='editor_active'
            dev.save(project,'owner',identity=dev.owner(editor))
            def invoke(name,params):
                assert name!='editor.request_shutdown'
                return dict(success=True,pid=42,editor_map='/Game/Test',project_file=str(project),state='Stopped')
            dirty=lambda *a: dict(success=True,receipt=dict(result=dict(dirty_packages=['/Game/Work'])))
            assert dev.rebuild(project,{},dirty,invoke,no_action)['error']=='unsaved_or_unknown'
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
with TemporaryDirectory() as root:
    root = Path(root).resolve()
    project = root/'Game.uproject'
    project.write_text('{}')
    scenarios = root/'Design/Playtests'
    scenarios.mkdir(parents=True)
    (scenarios/'move.json').write_text(json.dumps(spec))
    dev.save(project,'build',id='current-build')
    opts = SimpleNamespace(project=project,spec=spec,scenario='move',scenario_hash=play.load(project,'move')[1])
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
assert verdict(reloadKey='R')=='inconclusive'
assert verdict(run=dict(record,inputs=[dict(key='R',event='press')],reloads=[{}]),reloadKey='R')=='passed'
assert verdict([event(alive=True),event(alive=True)],steps=[{'alive':True}])=='inconclusive'
assert verdict(run=dict(record,clockConfirmed=False))=='inconclusive'
assert verdict(routes=['gate'])=='failed' and verdict(events+[event(checkpoint='gate')], routes=['gate'])=='passed'
assert verdict(run=dict(record,checks=[dict(ok=False)]))=='invalid'
assert 'dark' in play.visual([bytes(300)])['review']
print('DEVELOPMENT_CYCLE_OK')
