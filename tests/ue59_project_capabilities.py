"""Exercise an initialized, neutral UE 5.9 project via its installed MCP runtime."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys


async def memory_guidance(project, output):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from project_mcp_session import bound_entry

    root = project.parent
    config = bound_entry(project, 'project-memory-mcp')
    params = StdioServerParameters(command=config['command'], args=config['args'], cwd=root,
                                  env={**os.environ, **config.get('env', {})})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            hello = await session.initialize()
            rules = (root / 'AGENTS.md').read_text('utf-8-sig')
            terms = ['task_context', 'context_token', 'task_id', 'memory_write(operation="record"', 'read the record back']
            memory = root / '.agents/skills/unreal-memory'
            protocol = (memory / 'references/protocol.md').read_text('utf-8')
            assert 'references/protocol.md' in (memory / 'SKILL.md').read_text('utf-8')
            assert all(term in hello.instructions and term in protocol for term in terms)
            assert all(action in rules for action in ('task-begin', 'task-read', 'task-resume', 'task-finish'))
            response = await session.call_tool('memory_read', {'operation': 'task_context',
                'user_goal': 'Review the installed UE 5.9 development environment'})
            context = json.loads(response.content[0].text)
            assert context.get('ok') and context.get('context_token') and context.get('task_id'), context.get('error')
    settings = json.loads((root / '.ai-memory/config.json').read_text('utf-8-sig'))
    assert settings['llm_defaults']['enabled'] is False
    skills = sorted((root / '.agents/skills').glob('*/SKILL.md'))
    runtime = root / '.playablerelay/runtime'
    required = {'unreal-ui-assembly', 'unreal-blueprint', 'unreal-gameplay', 'unreal-cpp'}
    assert required <= {s.parent.name for s in skills}
    for name in required:
        assert f'.agents/skills/{name}/SKILL.md' in rules, name
        for path in (runtime / 'skills' / name).rglob('*'):
            if path.is_file() and path.suffix in {'.md', '.py'}:
                assert path.read_bytes() == (root / '.agents' / path.relative_to(runtime)).read_bytes(), path
    assert (root / 'AGENTS.md').read_bytes() == (runtime / 'seed/AGENTS.md').read_bytes()
    assert all(skill.read_bytes() == (runtime / 'skills' / skill.parent.name / 'SKILL.md').read_bytes() for skill in skills)
    record = {'server': hello.serverInfo.name, 'protocolVersion': hello.protocolVersion, 'instructions': hello.instructions,
              'rootRulesVerified': True, 'minimalTaskContextReturnedTaskAndToken': True, 'llmEnabled': False,
              'renderers': settings['key_documents']['renderers']['prefer_order'], 'projectSkillNames': [s.parent.name for s in skills]}
    (output / 'memory-guidance.json').write_text(json.dumps(record, indent=2), encoding='utf-8')


async def check(project, output, probe=None):
    sys.path.insert(0, str(project.parent / '.playablerelay/runtime/tools'))
    from ue_mcp_client import call, connect

    output.mkdir(parents=True, exist_ok=True)
    receipts = {}

    def save():
        (output / 'project-capabilities.json').write_text(json.dumps(receipts, indent=2), encoding='utf-8')

    async with connect(project) as session:
        await memory_guidance(project, output)
        async def invoke(tool, params, label):
            result = await call(session, tool, params)
            receipts[label] = result
            save()
            if not result.get('success'):
                raise RuntimeError(f'{label}: {result}')
            return result

        async def action(name, params, label=None):
            await invoke('ue_actions_schema', {'action_id': name}, 'schema-' + name)
            return await invoke('ue_actions_run', {'action_id': name, 'params': params}, label or name)

        await invoke('list_tools', {}, 'stdio-tools')
        for query in ('capture', 'thumbnail', 'blueprint', 'material', 'niagara', 'python', 'cpp', 'import'):
            await invoke('ue_actions_search', {'query': query, 'top_k': 50}, 'search-' + query)
        checks = project.parent / 'Plugins/RelayChecks/Source/RelayChecks/Private/RelayChecks.cpp'
        empty = checks.is_file() and (project.parent / 'Content/Maps/L_Empty.umap').is_file()
        if empty:
            sample = checks
            assert not list((project.parent / 'Content').rglob('*.uasset'))
            assert not list((project.parent / 'Source').rglob('RelaySample.*'))
        else:
            modules = json.loads(project.read_text('utf-8-sig'))['Modules']
            sample, = [project.parent / 'Source' / m['Name'] / 'Private/RelaySample.cpp'
                       for m in modules if m['Type'] == 'Runtime']
        cpp = sample.relative_to(project.parent).as_posix()
        index = (await action('project.prepare_cpp_index', {}))['receipt']
        database = Path(index['database'])
        rows = json.loads(database.read_text(encoding='utf-8-sig'))
        assert index['entries'] == len(rows) and any(Path(row['file']).resolve() == project.parent / cpp for row in rows)
        assert database.parent.relative_to(project.parent).as_posix() in (project.parent / '.clangd').read_text('utf-8')
        repeat = (await action('project.prepare_cpp_index', {}, 'refresh-index'))['receipt']
        assert Path(repeat['database']) == database
        server = Path(index['clangd'])
        assert server.is_absolute() and server.is_file() and Path(repeat['clangd']) == server
        source = (project.parent / cpp).read_text('utf-8-sig').splitlines()
        definitions = [('FRelayChecksModule', 'IMPLEMENT_MODULE(FRelayChecksModule', 'RelayChecks.h'),
                       ('HasBegunPlay', 'World->HasBegunPlay()', 'World.h')] if empty else [('HasWon', 'SetCollected(HasWon())', 'RelaySample.h'),
                                         ('SetActorEnableCollision', 'SetActorEnableCollision(false)', 'Actor.h')]
        for i, (symbol, snippet, header) in enumerate(definitions):
            line = next(i for i, text in enumerate(source, 1) if snippet in text)
            found = (await action('project.locate_cpp_definition', {'SourceFile': cpp, 'Symbol': symbol, 'Line': line}, symbol))['receipt']
            assert Path(found['clangd']) == server, found
            assert found['sessionReused'] == bool(i), found
            assert any(Path(item['file']).name == header and item['line'] > 0 for item in found['locations']), found

        log = output / 'ide-clangd.log'
        with log.open('w', encoding='utf-8') as stream:
            checked = subprocess.run([found['clangd'], '--check=' + str(project.parent / cpp), '--tweaks=none'],
                                     cwd=project.parent, stdout=stream, stderr=subprocess.STDOUT, timeout=240)
        diagnostics = log.read_text('utf-8')
        receipts['ide-diagnostics'] = {'exitCode': checked.returncode, 'log': str(log)}
        save()
        assert checked.returncode == 0 and 'All checks completed, 0 errors' in diagnostics, log
        assert str(database).lower() in diagnostics.lower(), 'IDE did not discover the generated project database'

        native = output / 'native-tools.json'
        params = {'ReportPath': str(native)}
        if probe:
            params['Probe'] = probe
        await action('project.discover_editor_tools', params)
        catalog = json.loads(native.read_text('utf-8'))
        assert catalog['status'] == 'ok' and catalog['toolsetNames'] and catalog['describedToolsets']
        if probe:
            assert catalog['toolsetCount'] == len(catalog['toolsetNames'])
            assert catalog['nativeToolCount'] == sum(catalog['toolsetCounts'].values()) > 0
            assert catalog['probes'] and all(r['status'] == 'passed' for r in catalog['probes'].values())
            assert any(name.startswith('FabToolset.') for name in catalog['probes']) == (probe == 'fab-public')
        else:
            assert 'probes' not in catalog
        launch = {'Mode': 'offscreen'}
        if os.getenv('UE_5_9_ROOT'):
            launch['EngineRoot'] = os.environ['UE_5_9_ROOT']
        opened = (await action('project.open_editor', launch))['receipt']
        try:
            identity = await action('editor.get_project_identity', {})
            identity = identity.get('data', identity)
            assert identity['pid'] == opened['pid'] and identity['engine_version'].startswith('5.9.')
            state = project.parent / 'Saved/PlayableRelay/Development/build.json'
            before = state.read_bytes()
            logs = set((project.parent/'Saved/Logs').glob('RelayBuild-*.log'))
            reused = await action('project.build', {k:v for k,v in launch.items() if k=='EngineRoot'})
            assert reused['receipt']['pid']==opened['pid'] and reused['receipt']['reused'] and not reused['receipt']['ubtInvoked']
            assert state.read_bytes()==before and logs==set((project.parent/'Saved/Logs').glob('RelayBuild-*.log'))
            op = await action('project.development_status',{'operationId':reused['operationId']},'reuse-operation')
            assert op['operation']['outcome']=='succeeded'
            from mcp_tasks import probe_editor
            live = await probe_editor(project, True)
            assert live.get('ok') and live.get('pid') == opened['pid'], live
            receipts['live-mcp-status'] = live
            if empty:
                level = await probe_editor(project, True, {'kind': 'level'})
                assert level['inspection']['level'] == '/Game/Maps/L_Empty', level
                receipts['live-compact-level'] = level
            for query, group, operations in (
                    ('GetDefaultObject', 'BlueprintToolsets.BlueprintToolset', ('GetDefaultObject',)),
                    ('ObjectToolset', 'EditorToolset.ObjectToolset', ('GetProperties', 'SetProperties')),
                    ('FindActors', 'EditorToolset.LevelToolset', ('FindActors',)),
                    ('GetCurrentLevel', 'EditorToolset.LevelToolset', ('GetCurrentLevel',)),
                    ('InputToolset', 'InputToolset.InputToolset', ('ApplyInput', 'IsInputApplied')),
                    ('ListTagSources', 'GameplayTagsToolset.GameplayTagsToolset', ('ListTagSources',)),
                    ('FindAttributeSetClasses', 'GASToolsets.AttributeSetToolset', ('FindAttributeSetClasses',)),
                    ('GetGrantedAbilities', 'GASToolsets.AbilitySystemInspectorToolset', ('GetGrantedAbilities',)),
                    ('BehaviorTreeToolset', 'AIModuleToolset.BehaviorTreeToolset', ('GetRootGraphNode',)),
                    ('WidgetBlueprintEditorSubsystem', 'UMGEditor.WidgetBlueprintEditorSubsystem',
                     ('CreateWidgetBlueprint', 'CreateAndAddWidget', 'GetWidgets')),
                    ('MVVMToolset', 'MVVMToolset.MVVMToolset',
                     ('AddViewModelToWidget', 'CreateViewBinding', 'ListWidgetViewModels', 'ListWidgetViewBindings')),
                    ('CompileBlueprint', 'BlueprintToolsets.BlueprintToolset', ('CompileBlueprint',))):
                found = await action('project.native_search', {'query': query, 'limit': 100}, 'search-' + query)
                assert found['pid'] == opened['pid'] and found['provider'] == 'epic-unreal-mcp'
                for op in operations:
                    tool = group + '.' + op
                    assert tool in {row['tool'] for row in found['tools']}, tool
                    result = await action('project.native_schema', {'tool': tool}, 'native-schema-' + op)
                    assert result['pid'] == opened['pid'] and 'inputSchema' in result['schema']
            async def native_read(op, arguments):
                schema = receipts['native-schema-' + op]
                assert schema['schema']['annotations']['accessMode'] == 'read'
                data = await action('project.native_call', {
                    'tool': schema['tool'], 'access': 'read', 'arguments': arguments
                }, 'native-read-' + op)
                assert data['provider'] == 'epic-unreal-mcp' and data['pid'] == opened['pid']
                return data['nativeResult']['returnValue']

            if empty:
                assert await native_read('GetCurrentLevel', {}) == '/Game/Maps/L_Empty'
                actors = await native_read('FindActors', {'filter': {'bLoadedOnly': True}})
                # UE creates these editor subsystems and builder brush even in an empty world.
                allowed = {'WorldSettings', 'Brush_0', 'DefaultPhysicsVolume_0', 'BuoyancyManager_0',
                           'GameplayDebuggerPlayerManager_0', 'ChaosDebugDrawActor', 'AbstractNavData-Default'}
                assert all(a['actorPath'].rsplit('.', 1)[-1] in allowed for a in actors), actors
                assert isinstance(await native_read('ListTagSources', {}), list)
                assert isinstance(await native_read('FindAttributeSetClasses', {}), list)
            else:
                # Follow the Blueprint -> CDO -> reflected property chain without editing the seed.
                asset = {'refPath': '/Game/UI/WBP_RelayStatus.WBP_RelayStatus'}
                defaults = await native_read('GetDefaultObject', {'blueprint': asset})
                assert defaults['refPath'] and defaults['refPath'] != asset['refPath'], defaults
                props = await native_read('GetProperties', {
                    'instance': {'refPath': defaults['refPath']}, 'properties': ['bIsFocusable']})
                assert isinstance(json.loads(props)['bIsFocusable'], bool), props
                setter = receipts['native-schema-SetProperties']['schema']
                assert setter['annotations']['accessMode'] == 'write'
                assert setter['inputSchema']['properties']['values']['type'] == 'string'
                widget = {'widgetBlueprint': asset}
                for op, arguments in (
                        ('FindActors', {'filter': {'name': 'RelayCube', 'bLoadedOnly': True}}),
                        ('ListTagSources', {}), ('FindAttributeSetClasses', {}),
                        ('GetWidgets', widget), ('ListWidgetViewModels', widget), ('ListWidgetViewBindings', widget)):
                    value = await native_read(op, arguments)
                    if op == 'FindActors':
                        assert len(value) == 1 and value[0]['label'] == 'RelayCube' and value[0]['actorPath'], value
                    elif op == 'ListTagSources':
                        assert value and all(row['name'] and row['sourceType'] != 'Invalid' for row in value), value
                    elif op == 'FindAttributeSetClasses':
                        # A project without GAS gameplay may legitimately have no attribute sets.
                        assert isinstance(value, list) and all(row['className'] for row in value), value
                    elif op == 'GetWidgets':
                        assert any(w['widgetName'] == 'StatusLabel' and w['bIsVariable'] for w in value['widgets'])
                    elif op == 'ListWidgetViewModels':
                        expected = f'/Script/{sample.parent.parent.name}.RelayStatusViewModel'
                        assert any(vm['refPath'] == expected for vm in value), value
                    else:
                        assert any(b['sourcePath'] == 'RelayStatusViewModel.StatusText'
                                   and b['destinationPath'] == 'StatusLabel.Text'
                                   and b['bindingType'] == 'OneWayToDestination'
                                   and b['bEnabled'] and b['bCompile'] for b in value), value
            await action('capture.schema', {})
            await action('capture.worlds', {})
            captures = str(output / 'captures')
            await action('project.capture_editor_viewport', {'reportDir': captures})
            if empty:
                # Neutral fixtures intentionally have the engine default mode. Sample actual PIE without
                # implying there is a playable game or accepting an undisclosed project override.
                await invoke('ue_actions_schema', {'action_id':'editor.get_pie_runtime'},'schema-pie-runtime')
                await invoke('ue_actions_schema', {'action_id':'editor.checkpoint_packages'},'schema-checkpoint')
                await invoke('ue_actions_schema', {'action_id':'project.check_game_start'},'schema-game-start')
                startup = await call(session,'ue_actions_run',{'action_id':'project.check_game_start','params':{}})
                receipts['neutral-startup'] = startup
                save()
                probe = startup.get('receipt',{})
                assert probe.get('editorPid')==opened['pid'] and probe.get('image'), startup
                detail = json.loads(Path(probe['report']).read_text(encoding='utf-8'))
                assert detail['checkpoint']['clean'] and detail['checkpoint']['pid']==opened['pid'], detail
                assert detail.get('runId')==probe.get('runId') and not detail.get('pieStopError'), detail
                actual = probe['entry']['actual']
                assert actual['map']==identity['editor_map'] and actual['begun'] and actual['controller'], actual
                assert actual['gameMode'] and 'pawn' in actual and 'possessed' in actual
                assert (await action('editor.get_pie_state',{}))['state']=='Stopped'
                # Raw capture can lack contrast in an empty level. Verify poses independently.
                if actual['possessed']:
                    raw = await call(session,'ue_actions_run',{'action_id':'project.capture_gameplay','params':{
                        'duration':4,'frameRate':4,'observe':{'actor':'@pawn'},'gameMode':actual['gameMode'],
                        'reportDir':captures}})
                    receipts['neutral-motion'] = raw
                    save()
                    assert raw['receipt']['motion']['status']=='observed',raw
                    assert raw['receipt']['entry']['ready'],raw
            if not empty:
                # Gameplay video validation requires visible contrast and motion. Keep it on the populated fixture.
                await action('project.capture_gameplay', {'duration': 3, 'frameRate': 4, 'reportDir': captures})
        finally:
            if opened['status'] == 'started':
                await action('project.close_editor', {'pid': opened['pid']})
    print('UE59_PROJECT_CAPABILITIES_OK', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--probe', choices=('local', 'fab-public'), help='Optional read checks. fab-public uses the network.')
    args = parser.parse_args()
    asyncio.run(check(args.project.resolve(strict=True), args.output.resolve(), args.probe))
