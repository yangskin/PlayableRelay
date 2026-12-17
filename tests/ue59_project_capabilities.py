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
            assert all(term in hello.instructions and term in rules for term in terms)
            response = await session.call_tool('memory_read', {'operation': 'task_context',
                'user_goal': 'Review the installed UE 5.9 development environment'})
            context = json.loads(response.content[0].text)
            assert context.get('ok') and context.get('context_token') and context.get('task_id'), context.get('error')
    settings = json.loads((root / '.ai-memory/config.json').read_text('utf-8-sig'))
    assert settings['llm_defaults']['enabled'] is False
    skills = sorted((root / '.agents/skills').glob('*/SKILL.md'))
    runtime = root / '.playablerelay/runtime'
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
        modules = json.loads(project.read_text('utf-8-sig'))['Modules']
        sources = [project.parent / 'Source' / m['Name'] / 'Private/RelaySample.cpp'
                   for m in modules if m['Type'] == 'Runtime']
        sample, = [path for path in sources if path.is_file()]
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
        for symbol, snippet, header in [('HasWon', 'Player->HasWon()', 'RelaySample.h'),
                                         ('SetActorEnableCollision', 'SetActorEnableCollision(false)', 'Actor.h')]:
            line = next(i for i, text in enumerate(source, 1) if snippet in text)
            found = (await action('project.locate_cpp_definition', {'SourceFile': cpp, 'Symbol': symbol, 'Line': line}, symbol))['receipt']
            assert Path(found['clangd']) == server, found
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
        opened = (await action('project.open_editor', {'Mode': 'offscreen'}))['receipt']
        try:
            identity = await action('editor.get_project_identity', {})
            identity = identity.get('data', identity)
            assert identity['pid'] == opened['pid'] and identity['engine_version'].startswith('5.9.')
            from mcp_tasks import probe_editor
            live = await probe_editor(project, True)
            assert live.get('ok') and live.get('pid') == opened['pid'], live
            receipts['live-mcp-status'] = live
            actors = await action('editor.get_actors', {})
            assert actors.get('data', actors)['actors']
            await action('capture.schema', {})
            await action('capture.worlds', {})
            for capture, params in [('project.capture_editor_viewport', {}), ('project.capture_gameplay', {'duration': 3, 'frameRate': 4})]:
                await action(capture, dict(params, reportDir=str(output / 'captures')))
        finally:
            if opened['status'] == 'started':
                await action('editor.request_shutdown', {'expected_pid': opened['pid'], 'force': False})
    print('UE59_PROJECT_CAPABILITIES_OK', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--probe', choices=('local', 'fab-public'), help='Optional read checks. fab-public uses the network.')
    args = parser.parse_args()
    asyncio.run(check(args.project.resolve(strict=True), args.output.resolve(), args.probe))
