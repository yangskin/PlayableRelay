"""Test the installed commands in a disposable copy, without changing the source checkout."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib


def check(source):
    with tempfile.TemporaryDirectory(prefix='relay-mcp-test-') as temp:
        root = Path(temp) / 'MCP QA'
        root.mkdir()
        project = root / source.name
        shutil.copyfile(source, project)
        for name in ('.playablerelay/mcp', '.playablerelay/runtime'):
            shutil.copytree(source.parent / name, root / name, ignore=shutil.ignore_patterns('__pycache__', 'session-*.json'))
        config = root / '.codex/config.toml'
        config.parent.mkdir()
        original = (source.parent / '.codex/config.toml').read_text('utf-8')
        settings = original.replace(json.dumps(str(source.parent))[1:-1], json.dumps(str(root))[1:-1])
        assert settings != original
        config.write_text(settings, 'utf-8')
        args = Path(temp) / 'request.json'
        relay = root / '.playablerelay/runtime/relay.cmd'

        def invoke(action, request, expected=True):
            args.write_text(json.dumps(request), 'utf-8')
            child = subprocess.run([str(relay), action, '-Project', str(project), '-ArgsFile', str(args)],
                                   capture_output=True, encoding='utf-8', timeout=180)
            assert (child.returncode == 0) == expected, (action, child.stdout, child.stderr)
            data = json.loads(child.stdout)
            assert data['ok'] == expected, data
            print(action, data.get('id', ''), data['ok'], flush=True)
            return data

        status = invoke('mcp-status', {})
        assert status['ueEditor']['live_editor'] == 'unchecked' and status['native_client'] == 'unverified'
        expected = {}
        for reason in ('Bilingual prompt needs time', 'Approach from above needs visibility'):
            begin = invoke('task-begin', {'user_goal': 'Change the parameter. ' + reason, 'creator_reason': reason})
            assert begin['ueEditor']['ok']
            assert begin['memory']['creator_reason'] == reason
            handle = begin['memory']['handle']
            invoke('task-checkpoint', {'handle': handle, 'task_phase': 'implementation'})
            request = dict(handle=handle, paths='Design/Test.md', reason='Applied the requested value', verified='checked', remaining='none')
            finish = invoke('task-finish', request)
            assert finish['verified'] and finish['creator_reason_verified'] and not finish['reused']
            retry = invoke('task-finish', request)
            assert retry['reused'] and retry['id'] == finish['id']
            invoke('task-finish', dict(request, reason='different'), False)
            expected[finish['id']] = reason
        resume = invoke('task-resume', {'user_goal': 'Continue', 'query': 'Bilingual'})
        assert len(expected) == 2
        for rid, reason in expected.items():
            assert reason in resume['memory']['history'][rid]
        invoke('task-finish', {'handle': '0' * 32}, False)
        key = '[mcp_servers.project-memory-mcp]'
        config.write_text(settings.replace(key, key + '\nenabled = false'), 'utf-8')
        refused = invoke('task-begin', {'user_goal': 'No access'}, False)
        assert refused['memory']['error'] == 'PermissionError' and refused['ueEditor']['ok']
        args0 = tomllib.loads(settings)['mcp_servers']['project-memory-mcp']['args']
        config.write_text(settings.replace(json.dumps(args0[-1]), json.dumps(temp)), 'utf-8')
        assert 'another project' in invoke('task-begin', {'user_goal': 'Wrong root'}, False)['memory']['message']
        config.write_text(settings.replace(json.dumps(str(project)), json.dumps(str(source))), 'utf-8')
        result = invoke('task-begin', {'user_goal': 'Document only', 'creator_reason': None})
        assert not result['ueEditor']['ok'] and result['memory']['ok']
        print('PROJECT_MCP_TASKS_OK')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--project', required=True, type=Path)
    check(cli.parse_args().project.resolve(strict=True))
