"""Integration test against a copied fixed upstream Memory MCP and its installed packages.

Run with CPython 3.11: task_memory_integration.py --source <memory-source> --packages <packages> --server-python <python.exe>
Creates isolated temporary projects and two separate client processes. Never touches the source project.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class MemoryIntegration(unittest.TestCase):
    def test_two_processes_and_missing_hub(self):
        options = self.options
        with tempfile.TemporaryDirectory(prefix='relay-memory-isolated-') as directory:
            root = Path(directory)
            runtime = root / '.playablerelay/mcp'
            runtime.mkdir(parents=True)
            shutil.copytree(options.source, runtime / 'memory', ignore=shutil.ignore_patterns('llm_config.local.json', 'user_config.local.json', '.git', '__pycache__'))
            shutil.copytree(options.packages, runtime / 'python-packages')
            shutil.copy2(ROOT / 'tools/dev_mcp_launcher.py', runtime / 'launcher.py')
            shutil.copy2(ROOT / 'tools/task_memory_identity.py', runtime / 'task_memory_identity.py')
            (root / '.codex').mkdir()
            project = root / 'fixture.uproject'
            project.write_text('{"FileVersion":3}', encoding='utf-8')
            def toml(value):
                return json.dumps(str(value))
            config = '[mcp_servers.project-memory-mcp]\ncommand = ' + toml(options.server_python) + '\nargs = [' + ', '.join(map(toml, [runtime / 'launcher.py', runtime / 'memory', runtime / 'python-packages', 'servers.memory_server', '--root', root])) + ']\n'
            (root / '.codex/config.toml').write_text(config, encoding='utf-8')
            env = dict(os.environ, LOCALAPPDATA=str(root / 'local'), PYTHONUTF8='1')
            for key in ('MEMORY_MCP_USER', 'MEMORY_LLM_API_KEY', 'OPENAI_API_KEY', 'DEEPSEEK_API_KEY'):
                env.pop(key, None)
            args_file = root / 'args.json'
            def invoke(tool, arguments, expected=0, user=None):
                args_file.write_text(json.dumps(arguments), encoding='utf-8')
                child = dict(env)
                if user:
                    child['MEMORY_MCP_USER'] = user
                result = subprocess.run([sys.executable, str(ROOT / 'tools/task_memory.py'), '--project', str(project), '--tool', tool, '--args-file', str(args_file)], env=child, capture_output=True, text=True, encoding='utf-8', timeout=90)
                self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
                return json.loads(result.stdout)
            first = invoke('memory_write', {'operation':'record', 'record_kind':'decision', 'scope':'personal', 'task_id':'task-alpha', 'content_markdown':'relay-alpha-marker decision and next step'})
            second = invoke('memory_write', {'operation':'record', 'record_kind':'decision', 'scope':'personal', 'task_id':'task-beta', 'content_markdown':'relay-beta-marker second task'})
            self.assertEqual(first['author'], second['author'])
            self.assertTrue(first['author'].startswith('creator-'))
            search = invoke('memory_read', {'operation':'search_records', 'query':'relay-alpha-marker'})
            self.assertTrue(any(first['id'] == row['id'] for row in search['results']))
            other = invoke('memory_write', {'operation':'record', 'record_kind':'decision', 'scope':'personal', 'task_id':'task-alpha', 'content_markdown':'relay-other-marker'}, user='other-creator')
            self.assertNotEqual(first['author'], other['author'])
            alpha = invoke('memory_read', {'operation':'search_records', 'query':'relay-alpha-marker'})
            beta = invoke('memory_read', {'operation':'search_records', 'query':'relay-beta-marker'})
            self.assertTrue(any(row['id'] == first['id'] for row in alpha['results']))
            self.assertFalse(any(row['id'] == second['id'] for row in alpha['results']))
            self.assertTrue(any(row['id'] == second['id'] for row in beta['results']))
            # Verify attribution and separate personal journal paths for different creators.
            self.assertNotEqual(first['path'].split('/')[4], other['path'].split('/')[4])
            hub = invoke('memory_task_sync', {'action':'sync'}, expected=1)
            self.assertEqual(hub['error'], 'task_hub_required')
            config_data = json.loads((root / '.ai-memory/config.json').read_text(encoding='utf-8'))
            self.assertEqual(config_data['key_documents']['auto_team_settlement']['llm_gate'], 'off')
            self.assertFalse(config_data['llm_defaults']['enabled'])
            invalid = invoke('memory_read', {'operation':'search_records', 'query':'relay-alpha-marker', 'limit':1}, expected=1)
            self.assertEqual(invalid['error'], 'task_memory_client_error')
            self.assertFalse(invalid['retryable'])
            self.assertIn('Input validation error', invalid['message'])
            shared = invoke('memory_write', {'operation':'record', 'record_kind':'decision', 'scope':'project_shared', 'task_id':'task-alpha', 'content_markdown':'relay-shared-marker', 'distill':False})
            self.assertIn('/journal/project_shared-', shared['path'])
            self.assertIn('/journal/personal-', first['path'])
            decision_reasons = {}
            for session, goal, reason in (
                ('first', 'Change a document timing value', 'Bilingual readers need more time.'),
                ('second', 'Change a document distance value', 'Players approaching from above need an earlier cue.'),
            ):
                task = invoke('memory_read', {'operation': 'task_context', 'user_goal': goal,
                    'agent_id': 'workbuddy', 'client_session_id': session, 'brief_use_llm': False})
                context = {'task_id': task['task_id'], 'context_token': task['context_token']}
                decision = invoke('memory_write', {'operation': 'record', 'record_kind': 'decision',
                    'scope': 'project_shared', 'distill': False, 'content_markdown': f'{goal}. {reason}', **context})
                readback = invoke('memory_read', {'operation': 'get', 'path': decision['path'], **context})
                self.assertIn(reason, readback['content'])
                self.assertIn(decision['id'], readback['content'])
                decision_reasons[decision['id']] = reason
            self.assertEqual(len(decision_reasons), 2)
            resume = invoke('memory_read', {'operation': 'task_context', 'user_goal': 'Review recent work',
                'agent_id': 'workbuddy', 'client_session_id': 'third', 'brief_use_llm': False})
            latest = invoke('memory_read', {'operation': 'latest_memories', 'include_scopes': ['project_shared'],
                'top_k': 10, 'context_token': resume['context_token']})
            recent = {record['id']: record for record in latest['latest_memories']}
            self.assertTrue(decision_reasons.keys() <= recent.keys(), latest)
            for record_id, reason in decision_reasons.items():
                previous = invoke('memory_read', {'operation': 'get', 'path': recent[record_id]['path'],
                    'context_token': resume['context_token']})
                self.assertIn(reason, previous['content'])
            print('MEMORY_EXPERT_ROUNDTRIP_OK two decisions, per-task readback, fresh-session recall')
            # Simulate a protected Git metadata directory without changing ACLs.
            # A non-directory at the lock root makes attempts to create locks fail.
            git = root / '.git'
            git.mkdir()
            (git / 'HEAD').write_text('ref: refs/heads/main\n', encoding='ascii')
            (git / '.ai-memory').write_text('protected', encoding='ascii')
            replica = git / 'memory-replica-id'
            attempt = {'operation': 'record', 'scope': 'project_shared', 'record_kind': 'decision',
                       'distill': False, 'content_markdown': 'Read-only Git identity verification'}
            self.assertEqual(invoke('memory_write', attempt, expected=1)['error'], 'replica_identity_failed')
            self.assertFalse(replica.exists())
            replica.write_text('invalid', encoding='ascii')
            self.assertEqual(invoke('memory_write', attempt, expected=1)['error'], 'replica_identity_failed')
            self.assertEqual(replica.read_text(), 'invalid')
            replica.write_text('a'*32 + '\n', encoding='ascii')
            protected = invoke('memory_write', attempt)
            self.assertIn('a'*32, protected['path'])
            self.assertIn(protected['id'], invoke('memory_read', {'operation':'get','path':protected['path']})['content'])
            self.assertEqual((git / '.ai-memory').read_text(), 'protected')
            self.assertEqual(replica.read_text(), 'a'*32 + '\n')
            print('MEMORY_PROTECTED_GIT_OK existing ID read only, absent or invalid ID refused')
            # A dead server is surfaced as parseable UTF-8 JSON, not an anyio traceback.
            dead_config = '[mcp_servers.project-memory-mcp]\ncommand = ' + toml(options.server_python) + "\nargs = ['-c', 'import sys; sys.exit(3)']\n"
            (root / '.codex/config.toml').write_text(dead_config, encoding='utf-8')
            disconnected = invoke('memory_read', {'operation':'search_records', 'query':'relay-alpha-marker'}, expected=1)
            self.assertEqual(disconnected['error'], 'task_memory_client_error')
            self.assertTrue(disconnected.get('recovery') and disconnected.get('message'))
            print('MEMORY_NATIVE_OFFLINE_OK two processes, stable identity, two tasks, explicit user, no Hub')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--packages', type=Path, required=True)
    parser.add_argument('--server-python', type=Path, required=True)
    args = parser.parse_args()
    MemoryIntegration.options = args
    unittest.main(argv=[sys.argv[0]])
