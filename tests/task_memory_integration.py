"""Integration test against a copied fixed upstream Memory MCP and its installed packages.

Run with CPython 3.11: task_memory_integration.py --source <memory-source> --packages <packages> --server-python <python.exe>
Creates isolated temporary projects and two separate client processes. Never touches the source project.
"""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from task_memory import record_body

class MemoryIntegration(unittest.TestCase):
    def test_refuses_invalid_record_pages(self):
        digest = sha256(b'first\nsecond').hexdigest()
        first = dict(ok=True, record_id='target', start_line=1, start_column=0, next_line=2,
                     next_column=0, truncated=False, content='first\n', body_sha256=digest)
        last = dict(first, start_line=2, next_line=None, content='second')
        for change in (dict(record_id='neighbor'), dict(truncated=True), dict(response_truncated=True),
                       dict(start_line=1), dict(next_line=2), dict(content='missing'),
                       dict(body_sha256=sha256(b'another version').hexdigest())):
            with self.subTest(change=change):
                pages = [first, dict(last, **change)]
                async def invoke(tool, args):
                    self.assertEqual((tool, args['record_id']), ('memory_read', 'target'))
                    self.assertTrue(pages, 'client followed an invalid page')
                    return pages.pop(0)
                with self.assertRaises(RuntimeError):
                    asyncio.run(record_body(invoke, 'weekly.md', 'target'))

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
            # Exercise the same bootstrap and transaction entry points as a shell-capable agent.
            verify = subprocess.run([sys.executable, str(ROOT / 'tools/dev_mcp_verify.py'),
                str(runtime / 'python-packages'), str(runtime / 'launcher.py'), str(runtime / 'memory'),
                'unused-editor', str(options.server_python), str(project), 'memory'],
                env=env, capture_output=True, text=True, encoding='utf-8', timeout=120)
            self.assertEqual(verify.returncode, 0, verify.stderr + verify.stdout)
            self.assertIn('MEMORY_MCP_TASK_READY', verify.stdout)
            setup_id = verify.stdout.split('MEMORY_MCP_TASK_READY ')[1].split('id=')[1].split()[0]
            setup_body = 'PlayableRelayTaskMemoryReadinessV2\n\nTask-scoped memory is available. Read the current project rules before continuing development.'
            quotation = invoke('memory_write', {'operation': 'record', 'record_kind': 'decision',
                'scope': 'project_shared', 'task_id': 'documentation-example', 'content_markdown': setup_body, 'distill': False})
            self.assertNotEqual(quotation['id'], setup_id)
            def transaction(action, arguments, expected=0):
                args_file.write_text(json.dumps(arguments), encoding='utf-8')
                child = subprocess.run([sys.executable, str(ROOT / 'tools/mcp_tasks.py'), action,
                    '--project', str(project), '--args-file', str(args_file)], env=env, capture_output=True,
                    text=True, encoding='utf-8', timeout=150)
                self.assertEqual(child.returncode, expected, child.stdout + child.stderr)
                return json.loads(child.stdout)
            remembered = {}
            creator_reason = '夜间试玩时，闪烁的提示让玩家看不清台阶。'
            absent = transaction('task-begin', {'user_goal': 'Change A'}, expected=1)
            self.assertIn('creator_reason', absent['memory']['message'])
            explicit = transaction('task-resume', {'user_goal':'Continue', 'mode':'develop', 'view':'compact',
                'user_prompts':['继续。','保留这一版', 'token=do-not-store']})['memory']
            self.assertFalse(explicit['read_only'])
            self.assertLessEqual(len(explicit['history']), 1)
            request_log = project.parent / '.playablerelay/mcp/request-log'
            private = [json.loads(p.read_text('utf-8')) for p in request_log.glob('*.json')]
            self.assertIn(['继续。','保留这一版','[redacted]'], [e['prompts'] for e in private])
            self.assertNotIn('保留这一版', json.dumps(explicit, ensure_ascii=False))
            point = transaction('task-checkpoint', {'handle':explicit['handle'], 'task_phase':'implementation'})
            self.assertEqual(point['recorded'], 'checkpoint')
            self.assertNotIn('task_context', point)
            readonly = transaction('task-resume', {'user_goal':'Recap', 'mode':'recall', 'creator_reason':None})['memory']
            self.assertTrue(readonly['read_only'])
            milestone = dict(handle=explicit['handle'], paths=['Design/Brief.md'], reason='Playtest',
                             evidence='Entry checked', remaining='Movement')
            recorded = transaction('task-record',milestone)
            self.assertTrue(recorded['recordVerified'])
            self.assertEqual(transaction('task-record',milestone)['id'], recorded['id'])
            next_record = transaction('task-record',dict(milestone, evidence='Movement checked', remaining='none'))
            self.assertNotEqual(next_record['id'],recorded['id'])
            transaction('task-record',dict(milestone,handle=readonly['handle']), expected=1)
            transaction('task-record',dict(milestone,outcomeId='bad'), expected=1)
            transaction('task-checkpoint', {'handle':readonly['handle'], 'task_phase':'implementation'}, expected=1)
            transaction('task-resume', {'user_goal':'Change', 'mode':'invalid'}, expected=1)
            invalid = transaction('task-begin', {'user_goal': 'Change B', 'creator_reason': creator_reason}, expected=1)
            self.assertIn('quote', invalid['memory']['message'])
            for label, reason in [('A', 'Preserve a reference to PlayableRelayTaskMemoryReadinessV2.'),
                                  ('B', '延长提示以便阅读。' * 410)]:
                start = {'user_goal': f'Change {label}', 'creator_reason': None}
                if label == 'B':
                    start.update(user_goal=f'Change B. {creator_reason}', creator_reason=creator_reason)
                begin = transaction('task-begin', start)['memory']
                self.assertEqual(begin['creator_reason'], start.get('creator_reason'))
                self.assertNotIn(setup_id, begin['history'])
                if label == 'A':
                    self.assertEqual(begin['history'][quotation['id']], setup_body)
                if label == 'B':
                    self.assertTrue(remembered.items() <= begin['history'].items())
                handle = begin['handle']
                if label == 'B':
                    transaction('task-checkpoint', {'handle': handle, 'task_phase': 'implementation'})
                request = dict(handle=handle, paths=f'Design/{label}.md', reason=reason,
                               verified=f'{label} checked', remaining='check reset' if label=='B' else 'none')
                saved = transaction('task-finish', request)
                self.assertEqual(saved['recorded'], 'decision')
                self.assertTrue(saved['verified'] and not saved['reused'])
                self.assertEqual(saved['creator_reason_verified'], label == 'B')
                fields = [f'{key}: {request[key]}' for key in ('paths', 'reason', 'verified', 'remaining')]
                if label == 'B':
                    fields.insert(0, f'creator_reason: {creator_reason}')
                body = 'RelayDecision' + handle + '\n\n' + '\n\n'.join(fields)
                remembered[saved['id']] = body
                retry = transaction('task-finish', request)
                self.assertEqual((retry['id'], retry['reused']), (saved['id'], True))
                conflict = transaction('task-finish', dict(request, reason=reason[:-2]), expected=1)
                self.assertIn('readback mismatch', conflict['message'])
                if label == 'A':
                    for i in range(3):
                        pad = invoke('memory_write', {'operation': 'record', 'record_kind': 'decision',
                            'scope': 'project_shared', 'content_markdown': f'Padding {i}\n\n' + 'Evidence. ' * 550,
                            'distill': False})
                        self.assertEqual(pad['path'], saved['path'])
            raw = invoke('memory_read', {'operation': 'get', 'path': saved['path']})
            self.assertTrue(raw['response_truncated'])
            self.assertNotIn(saved['id'], raw['content'])
            setup = invoke('memory_read', {'operation': 'get', 'path': saved['path'], 'record_id': setup_id})
            self.assertTrue(setup['content'].startswith('PlayableRelayTaskMemoryReadinessV2\n'))
            recall = transaction('task-resume', {'user_goal': 'Continue the project'})['memory']
            self.assertTrue(recall['read_only'])
            denied = transaction('task-finish', dict(request, handle=recall['handle']), expected=1)
            self.assertIn('read-only recall', denied['message'])
            resumed = recall['history']
            self.assertNotIn(setup_id, resumed)
            self.assertTrue(remembered.items() <= resumed.items())
            compact = transaction('task-resume', {'user_goal': 'Find an earlier decision', 'view': 'compact'})['memory']
            self.assertTrue(compact['read_only'])
            self.assertIsNone(compact['brief'])
            rid = next(iter(remembered))
            preview = compact['history'][saved['id']]['preview']
            self.assertLessEqual(len(preview), 240)
            self.assertIn('remaining: check reset', preview)
            self.assertIn('verified: B checked', preview)
            self.assertLessEqual(len(compact['history'][rid]['preview']), 240)
            retrieve = {'handle': compact['handle'], 'id': rid}
            self.assertEqual(transaction('task-read', retrieve)['content'], remembered[rid])
            transaction('task-read', dict(retrieve, id='unlisted'), expected=1)
            print('MEMORY_WEEKLY_RECALL_OK actual setup, two isolated decisions, paged Unicode, idempotent retry')
            # A synthetic setup receipt isolates task continuity from actual engine readiness.
            from project_brief import CHECKS
            with tempfile.TemporaryDirectory(prefix="relay-task-sdd-") as space:
                project_id = "fixture-brief"
                def fixture(path, **fields):
                    path.parent.mkdir(exist_ok=True, parents=True)
                    path.write_text(json.dumps(fields), encoding="utf-8")
                config_dir = root / "Saved/PlayableRelay"
                fixture(runtime.parent / "project.json", id=project_id, seeded=True)
                fixture(config_dir / "workspace.local.json", projectId=project_id, sddSpace=space)
                fixture(config_dir / "environment-ready.json", status="ready", action="verify-project",
                        nextAction=None, projectId=project_id, projectDirectory=str(root),
                        hostName=os.environ["COMPUTERNAME"], sddSpace=space,
                        checks={k:"passed" for k in CHECKS})
                (runtime.parent / "runtime").mkdir(exist_ok=True)
                (runtime.parent / "runtime/relay.cmd").touch()
                (runtime / "python-packages/.relay-complete").touch()
                request = dict(mode="develop", view="compact", user_goal="Create movement and reset")
                started = transaction("task-begin", request)
                self.assertEqual(started["workspace"]["design"], "missing")
                self.assertEqual(started["workspace"]["nextAction"], "continue-request")
                handle = started["memory"]["handle"]
                board = Path(space) / ("game-" + project_id) / "tasks.md"
                board.parent.mkdir()
                board.write_text("<!-- relay:plan -->\n- [ ] Move\n- [ ] Reset\n<!-- /relay:plan -->\n", encoding="utf-8")
                design = root / "Design/GameBrief.md"
                design.parent.mkdir(exist_ok=True)
                design.write_text("# Draft", encoding="utf-8")
                plan = transaction("task-checkpoint", dict(handle=handle, task_phase="implementation"))["plan"]
                self.assertEqual(plan["current"], "Move")
                design.write_text("# Draft changed during implementation", encoding="utf-8")
                move = dict(milestone, handle=handle, outcomeId=plan["outcomeId"], evidence="Move verified")
                first = transaction("task-record", move)
                self.assertTrue(first["recordVerified"])
                self.assertEqual(first["plan"]["progress"], "recorded")
                self.assertEqual(first["plan"]["current"], "Reset")
                self.assertEqual(transaction("task-record", move)["id"], first["id"])
                continued = transaction("task-resume", dict(request, user_goal="Also update the reset timing"))
                self.assertEqual(continued["workspace"]["nextAction"], "continue-request")
                self.assertEqual(continued["workspace"]["plan"]["current"], "Reset")
                reset = dict(milestone, handle=continued["memory"]["handle"], remaining="none",
                             outcomeId=continued["workspace"]["plan"]["outcomeId"], evidence="Reset verified")
                self.assertEqual(transaction("task-record", reset)["plan"]["remaining"], 0)
                self.assertEqual(board.read_text(encoding="utf-8").count("<!-- relay:evidence "), 2)
                print("REMINDER_CONTINUITY_OK missing brief, changed draft, same handle, retry and resume")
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
