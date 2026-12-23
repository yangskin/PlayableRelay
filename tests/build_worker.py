"""Offline Windows contracts for queued, resumed and incremental project builds."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ue_project_state as dev
import ue_build_worker as worker
import ue_cpp_preflight as cpp


with TemporaryDirectory() as root:
    root = Path(root).resolve()
    project = root/'Test.uproject'
    project.write_text('{}')
    source = root/'Source/A.cpp'
    source.parent.mkdir()
    source.write_text('int n;')
    request = dict(Execution='background')
    with patch.object(worker,'launch') as launch:
        def submit(**params):
            return dev.rebuild(project,dict(request,**params),None,None,None)
        token = submit()['operationId']
        assert submit()['operationId']==token and launch.call_count==1
        assert submit(Target='OtherEditor')['error']=='project_busy'
        assert submit(Target='../bad')['error']=='invalid_target'
        assert submit(CppPreflight='always')['error']=='invalid_preflight'
        assert submit(CppPreflight='clangd',BuildMode='force')['error']=='invalid_preflight'
        assert worker.query(project)['operation']['outcome']=='queued'
        assert not worker.query(project,token,120)['success']
        try:
            with dev.operation(project,'open','conflict'):
                raise AssertionError('queue did not hold the lease')
        except RuntimeError:
            pass
    logs = root/'Saved/Logs'
    logs.mkdir()
    (logs/'Test.log').write_text(
        'WorkingDirectory/4242/tmp\n'
        '[2025.01.01-00.00.01:500]Current driver is denylisted.\n'
        '[2025.01.01-00.00.03:500]Message dialog closed, result: No\n'
        '[2025.01.01-00.00.04:200]Server started on an assigned port\n'
        '[2025.01.01-00.00.07:000]Engine is initialized.\n'
        '[2025.01.01-00.00.07:100]Cmd: MAP LOAD FILE=Map\n')
    assert worker.editor_timing(project,4242,1735689600)==dict(driverDialogEstimateSeconds=2,
        listenerAtSeconds=4.2,engineInitializedAtSeconds=7,mapLoadAtSeconds=7.1)
    assert not worker.editor_timing(project,424,1735689600)
    assert not worker.editor_timing(project,4242,1735689700)
    assert cpp.check_timing('I[23:59:59.800] Building AST...\nI[00:00:01.200] All checks completed\n'
                            'Built preamble of size 10 for file in 2.4 seconds') == dict(
        astAndDiagnosticsSeconds=1.4,preambleBytes=10,preambleSeconds=2.4)
    calls = []
    def fail(action,params):
        calls.append(params)
        assert action=='build'
        assert worker.query(project,token)['operation']['phase']=='ubt'
        log = logs/('RelayBuild-'+str(len(calls))*32+'.log')
        log.write_text('Compile [x64] A.cpp: Exited with error code 9666. This action will retry without UBA\n'
                       'Compile [x64] A.cpp [NoUba]: Exited with error code 5\nResult: Failed (OtherCompilationError)')
        return dict(success=False,exitCode=1,stdout='BUILDING project=demo log='+str(log))
    with patch.object(dev,'processes',return_value=[]):
        with patch.dict(os.environ,RELAY_BUILD_OPERATION=token):
            result = dev.rebuild(project,{},fail,None,None)
        assert result['error']=='build_failed'
        assert calls==[{},dict(BuildMode='serial')],calls
        record = worker.query(project,token)['operation']
        assert 'clangd' not in record and 'stages' not in record
        detail = worker.query(project,token,details=True)['operation']
        assert detail['clangd']['status']=='off' and len(detail['stages'])>2
        assert record['outcome']=='failed' and record['ubtCount']==2 and record['mode']=='serial',record
        source.write_text('int n = 2;')
        assert dev.status(project)['buildAction']=='fix_failure'
        assert dev.rebuild(project,{},fail,None,None)['error']=='unchanged_build_failure'
        assert len(calls)==2
        for i in range(27):
            with dev.operation(project,'open',str(i)):
                pass
        assert dev.lookup(project,token)['operation']['diagnosis']['first']['exitCode']==5
    files = {'Source/A.cpp':'one','Source/X.Build.cs':'old'}
    changed = {**files,'Source/A.cpp':'two'}
    context = {'engine':'A'}
    assert cpp.rules_key(files,context,True)==cpp.rules_key(changed,context,True)
    assert cpp.rules_key(files,context,True)!=cpp.rules_key({**files,'Source/B.cpp':'b'},context,True)
    assert cpp.rules_key(files,context)!=cpp.rules_key({**files,'Source/X.Build.cs':'new'},context)
    assert cpp.rules_key(files,context)!=cpp.rules_key(files,{'engine':'B'})
    db = root/'Intermediate/PlayableRelay/clangd/compile_commands.json'
    db.parent.mkdir(parents=True)
    rsp = root/'Editor Shared.rsp'
    rsp.write_bytes(b'-clang')
    obj = root/'A.cpp.obj.rsp'
    obj.write_bytes(f'"A.cpp"\r\n@"{rsp}"\r\n/FIA.h'.encode('utf-8-sig'))
    db.write_text(json.dumps([dict(file=str(source),command=f'clang-cl @"{obj}"'),
                              dict(file=str(source),arguments=['clang-cl','@'+str(obj)])]))
    clangd = root/'LLVM/bin/clangd.exe'
    clangd.parent.mkdir(parents=True)
    clangd.touch()
    def generate(action,params):
        assert action=='prepare-cpp-index'
        return dict(success=True,receipt=dict(clangd=str(clangd),database=str(db)))
    syntax = 'E[12:14:01.003] [expected_expression] Line 1: Expected expression\nAll checks completed, 1 errors'
    assert not cpp.diagnostic('E[1] [pp_file_not_found] Line 1: X\n'+syntax,'file')
    assert not cpp.diagnostic(syntax.splitlines()[0],'file')
    assert cpp.diagnostic(syntax,'file')['line']==1
    with patch.dict(os.environ,LLVM_PATH=str(root/'LLVM')),patch.object(dev,'build_context',return_value=context):
        assert cpp.after_build(project,files,context)['status']=='deferred'
        assert cpp.generate(project,{},files,context,generate)['success']
        rsp.write_bytes(b'-MSVC')
        frozen = json.loads(db.read_text())
        top = Path(frozen[1]['arguments'][1][1:])
        assert top.as_posix() in frozen[0]['command'] and top!=obj
        copy = Path(top.read_text('utf-8-sig').splitlines()[1][2:-1])
        assert copy!=rsp and copy.read_bytes()==b'-clang'
        assert len(dev.read(project,'cpp-index')['responses'])==2
        assert cpp.after_build(project,changed,context)['status']=='reused'
        assert cpp.after_build(project,{**files,'Source/B.cpp':'b'},context)['status']=='deferred'
        def check(command,**options):
            assert '--check-locations=false' in command and options['timeout']==75
            options['stdout'].write((str(db)+'\n'+syntax).encode())
            return type('Result',(),{'returncode':1})
        with patch.object(cpp.subprocess,'run',check):
            report = cpp.check(project,{},changed,dict(inputs=files),lambda *_:root,token)
            assert report['status']=='syntax_error',report
        copy.write_bytes(b'changed')
        assert cpp.cached(project,changed,context) is None
        copy.write_bytes(b'-clang')
        db.write_text('[]')
        assert cpp.cached(project,changed,context) is None
        obj.write_bytes(f'@"{obj}"'.encode('utf-16'))
        db.write_text(json.dumps([dict(file=str(source),command=f'clang-cl @"{obj}"')]))
        assert cpp.after_build(project,files,context)['status']=='deferred'
        try:
            cpp.generate(project,{},files,context,generate)
            raise AssertionError('cyclic response accepted')
        except ValueError:
            pass
        compiled = root/'Intermediate/Build/Win64/x64/UnrealEditor/Development/Game/A.cpp.obj.rsp'
        compiled.parent.mkdir(parents=True)
        compiled.write_text(f'"{source}"\n@"{rsp}"\n/Yu"Headers.h"\n', encoding='utf-8')
        before = [(p.read_bytes(),p.stat().st_mtime_ns) for p in (rsp,compiled)]
        clangd.with_name('clang-cl.exe').touch()
        view = cpp.compiled_unit(project,context,source,token)
        assert view['origin']=='msvc_snapshot' and Path(view['database'])!=db
        assert [(p.read_bytes(),p.stat().st_mtime_ns) for p in (rsp,compiled)] == before
        assert cpp.compiled_unit(project,context,root/'Source/B.cpp',token) is None

print('Background build, serial guard, durable history, clangd and cache contracts passed.')
