"""End-to-end SOP acceptance with a copied real Memory MCP and disposable Git project.

Usage (CPython 3.11, Git/LFS, and an installed PlayableRelay tool Python required):
  python tests/sop_integration.py --source <Memory source> --packages <python-packages>
The script launches the repository's real relay.cmd; it never uses an existing project.
"""
import argparse
from contextlib import closing, contextmanager
import hashlib
import sqlite3
import stat
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from run_sop import SopError, revision

def remove_fixture(path):
    def writable(function, name, error):
        if isinstance(error[1], PermissionError) and getattr(error[1], 'winerror', None) == 32:
            raise error[1]
        os.chmod(name, stat.S_IWRITE)
        function(name)
    # A recently exited server may briefly release a SQLite handle after the
    # client exits. Retry sharing locks for a bounded interval and then fail.
    for attempt in range(15):
        try:
            shutil.rmtree(path, onerror=writable)
            return
        except FileNotFoundError:
            return
        except PermissionError as error:
            if getattr(error, 'winerror', None) != 32 or attempt == 14:
                raise
            time.sleep(1)


@contextmanager
def isolated_workspace():
    path = Path(tempfile.mkdtemp(prefix='relay-sop-independent-'))
    try:
        yield path
    finally:
        remove_fixture(path)


class SopIntegration(unittest.TestCase):
    def test_real_entry_and_recovery(self):
        with isolated_workspace() as temporary:
            root = Path(temporary)
            project = root / 'Fixture.uproject'
            project.write_text('{"FileVersion":3,"EngineAssociation":"5.9"}', encoding='utf-8')
            (root / 'Design').mkdir()
            (root / 'Design/Gameplay.md').write_text('Fixture', encoding='utf-8')
            (root / '.gitignore').write_text('Saved/\n.ai-memory/\n.ai-context/\nmemory-bank/\n.playablerelay/\n.codex/\n', encoding='utf-8')
            runtime = root / '.playablerelay/mcp'
            runtime.mkdir(parents=True)
            shutil.copytree(self.options.source, runtime / 'memory', ignore=shutil.ignore_patterns('llm_config.local.json', 'user_config.local.json', '.git', '__pycache__'))
            shutil.copytree(self.options.packages, runtime / 'python-packages')
            shutil.copy2(ROOT / 'tools/dev_mcp_launcher.py', runtime / 'launcher.py')
            shutil.copy2(ROOT / 'tools/task_memory_identity.py', runtime / 'task_memory_identity.py')
            (root / '.codex').mkdir()
            python = Path(os.environ['LOCALAPPDATA']) / 'PlayableRelay/runtimes/python-3.11.9/python.exe'
            self.assertTrue(python.is_file(), 'Run agent-setup first to install the locked tool Python')
            def toml(value):
                return json.dumps(str(value))
            args = [runtime / 'launcher.py', runtime / 'memory', runtime / 'python-packages', 'servers.memory_server', '--root', root]
            (root / '.codex/config.toml').write_text('[mcp_servers.project-memory-mcp]\ncommand = ' + toml(python) + '\nargs = [' + ', '.join(map(toml, args)) + ']\n', encoding='utf-8')
            env = dict(os.environ, PYTHONUTF8='1', MEMORY_MCP_USER='sop-integration-creator', UE_5_9_ROOT=str(root / 'missing-engine'))
            for name in ('MEMORY_LLM_API_KEY', 'OPENAI_API_KEY', 'DEEPSEEK_API_KEY'):
                env.pop(name, None)
            def git(*args):
                return subprocess.run(['git', '-C', str(root), *args], env=env, check=True, capture_output=True, text=True, encoding='utf-8')
            git('init', '-b', 'main')
            git('config', 'user.email', 'fixture@example.invalid')
            git('config', 'user.name', 'Fixture')
            git('add', '.gitignore', project.name, 'Design/Gameplay.md')
            git('commit', '-m', 'Fixture')
            def stage_shared_records():
                journal = root / 'memory-bank/archive/record-packs/journal'
                files = sorted(path.relative_to(root).as_posix()
                               for directory in journal.glob('project_shared-*')
                               for path in directory.rglob('*.md'))
                self.assertTrue(files, 'Expected project_shared native journal records')
                git('add', '-f', '--', *files)
            sop = root / 'workflow.lisp'
            sop.write_text('(sop acceptance 1 (step first (history)))', encoding='utf-8')
            changed = root / 'changed.lisp'
            changed.write_text('(sop acceptance 2 (step first (history)))', encoding='utf-8')
            broken = root / 'broken.lisp'
            broken.write_text('(sop acceptance 1 (step first (history)) (step second (build)))', encoding='utf-8')
            def relay(action, *values, success=True, client='one'):
                print(f'CHECK {action} client={client}', flush=True)
                child = dict(env, RELAY_TEST_CLIENT=client)
                proc = subprocess.run([os.environ['COMSPEC'], '/d', '/c', str(ROOT / 'relay.cmd'), action, *map(str, values)], cwd=root, env=child, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=480)
                lines = [line for line in proc.stdout.splitlines() if line.lstrip().startswith('{')]
                self.assertTrue(lines, f'{action}: missing JSON, exit {proc.returncode}: {proc.stdout} {proc.stderr}')
                data = json.loads(lines[-1])
                self.assertEqual(proc.returncode == 0, success, f'{action}: {data} {proc.stderr}')
                return data
            task_query = root / 'task-query.json'
            task_query.write_text('{"action":"sync"}', encoding='utf-8')
            no_hub = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_task_sync', '-ArgsFile', task_query, success=False)
            self.assertFalse(no_hub['ok'])
            self.assertEqual(no_hub['error'], 'task_hub_required')
            valid = relay('sop-validate', '-SopFile', sop)
            self.assertEqual(valid['status'], 'valid')
            dirty = root / 'Design/Gameplay.md'
            original = dirty.read_bytes()
            dirty.write_text('Uncommitted change', encoding='utf-8')
            denied = relay('sop-run', '-Project', project, '-Name', 'dirty-fixture', '-SopFile', sop, success=False)
            self.assertEqual(denied['errorCode'], 'project_changes_unsaved')
            self.assertIn('Design/Gameplay.md', denied['detail'])
            git('add', '--', 'Design/Gameplay.md')
            dirty.write_bytes(original)
            with self.assertRaisesRegex(SopError, 'Design/Gameplay.md'):
                revision(project)
            git('restore', '--source=HEAD', '--staged', '--worktree', '--', 'Design/Gameplay.md')
            untracked = root / 'Design/NewPreference.md'
            untracked.write_text('New preference', encoding='utf-8')
            with self.assertRaisesRegex(SopError, 'Design/NewPreference.md'):
                revision(project)
            untracked.unlink()
            # A receipt near the end of this weekly journal is outside a whole-file MCP response.
            padding_query = root / 'padding-query.json'
            for index in range(3):
                padding_query.write_text(json.dumps({'operation': 'record', 'record_kind': 'decision',
                    'scope': 'project_shared', 'distill': False,
                    'content_markdown': f'Independent history {index}\n\n' + 'Evidence. ' * 550}), encoding='utf-8')
                padding = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_write', '-ArgsFile', padding_query)
                self.assertTrue(padding['ok'])
            padding_query.write_text(json.dumps({'operation': 'get', 'path': padding['path']}), encoding='utf-8')
            limited = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_read', '-ArgsFile', padding_query)
            padding_query.unlink()
            self.assertTrue(limited['response_truncated'])
            completed = relay('sop-run', '-Project', project, '-Name', 'successful-fixture', '-SopFile', sop)
            self.assertEqual(completed['status'], 'complete')
            logs = sorted((root / 'Saved/PlayableRelay/SopRuns/successful-fixture').glob('first-*.log'))
            self.assertEqual(len(logs), 1)
            # Only committed shared records cross into a fresh clone; local index does not.
            stage_shared_records()
            git('commit', '-m', 'Share completed task memory')
            tracked = git('ls-files', '--', 'memory-bank').stdout.splitlines()
            self.assertTrue(tracked)
            self.assertTrue(all('/journal/project_shared-' in path for path in tracked), tracked)
            print('SHARED_ONLY_TRACKED ' + ', '.join(tracked), flush=True)
            clone = root.parent / (root.name + '-fresh-clone')
            try:
                subprocess.run(['git', 'clone', '--local', str(root), str(clone)], env=env, check=True, capture_output=True)
                clone_runtime = clone / '.playablerelay/mcp'
                clone_runtime.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(runtime, clone_runtime)
                (clone / '.codex').mkdir()
                clone_args = [clone_runtime / 'launcher.py', clone_runtime / 'memory', clone_runtime / 'python-packages', 'servers.memory_server', '--root', clone]
                (clone / '.codex/config.toml').write_text('[mcp_servers.project-memory-mcp]\ncommand = ' + toml(python) + '\nargs = [' + ', '.join(map(toml, clone_args)) + ']\n', encoding='utf-8')
                clone_project = clone / project.name
                clone_tracked = subprocess.run(['git', '-C', str(clone), 'ls-files', '--', 'memory-bank'], env=env, check=True, capture_output=True, text=True, encoding='utf-8').stdout.splitlines()
                self.assertEqual(clone_tracked, tracked)
                self.assertTrue(all('/journal/project_shared-' in path for path in clone_tracked), clone_tracked)
                print('CLONE_SHARED_ONLY_TRACKED ' + ', '.join(clone_tracked), flush=True)
                self.assertFalse((clone / '.ai-memory').exists(), 'Clone must not inherit the local SQL index')
                self.assertFalse((clone / 'workflow.lisp').exists(), 'Clone must not inherit the SOP source file')
                without_evidence = relay('sop-status', '-Project', clone_project, '-Name', 'successful-fixture', success=False, client='two')
                self.assertEqual(without_evidence['errorCode'], 'evidence_missing')
                shutil.copytree(root / 'Saved/PlayableRelay/SopRuns/successful-fixture', clone / 'Saved/PlayableRelay/SopRuns/successful-fixture', dirs_exist_ok=True)
                clone_status = relay('sop-status', '-Project', clone_project, '-Name', 'successful-fixture', client='two')
                self.assertEqual(clone_status['status'], 'complete')
            finally:
                if clone.exists():
                    remove_fixture(clone)
            if self.options.clone_only:
                print('SOP_CLONE_SHARED_ONLY_OK', flush=True)
                return
            sop.unlink()  # A second client has no original SOP source file.
            resumed = relay('sop-run', '-Project', project, '-Name', 'successful-fixture', client='two')
            self.assertEqual(resumed['status'], 'complete')
            self.assertEqual(sorted((root / 'Saved/PlayableRelay/SopRuns/successful-fixture').glob('first-*.log')), logs)
            self.assertEqual(relay('sop-status', '-Project', project, '-Name', 'successful-fixture', client='two')['status'], 'complete')
            conflict = relay('sop-run', '-Project', project, '-Name', 'successful-fixture', '-SopFile', changed, success=False)
            self.assertEqual(conflict['errorCode'], 'sop_definition_changed')
            failure = relay('sop-run', '-Project', project, '-Name', 'failure-fixture', '-SopFile', broken, success=False)
            self.assertEqual(failure['errorCode'], 'build_failed')
            failure_dir = root / 'Saved/PlayableRelay/SopRuns/failure-fixture'
            first_logs = sorted(failure_dir.glob('first-*.log'))
            self.assertEqual(len(first_logs), 1)
            pending = relay('sop-status', '-Project', project, '-Name', 'failure-fixture', client='two')
            self.assertEqual(pending['status'], 'pending')
            self.assertEqual(pending['next']['id'], 'second')
            last = pending['lastFailure']
            self.assertEqual((last['code'], last['step'], last['action'], last['attempt']), ('build_failed', 'second', 'build', 1))
            self.assertTrue(last['detail'])
            # A genuine shared-memory-only commit must not invalidate the game revision.
            stage_shared_records()
            git('commit', '-m', 'Save shared task memory')
            again = relay('sop-run', '-Project', project, '-Name', 'failure-fixture', success=False, client='two')
            self.assertEqual(again['errorCode'], 'build_failed')
            pending_again = relay('sop-status', '-Project', project, '-Name', 'failure-fixture', client='two')
            self.assertEqual(pending_again['lastFailure']['attempt'], 2)
            self.assertEqual(pending_again['lastFailure']['code'], 'build_failed')
            self.assertEqual(sorted(failure_dir.glob('first-*.log')), first_logs)
            (root / 'Design/Gameplay.md').write_text('Changed committed game design', encoding='utf-8')
            git('add', 'Design/Gameplay.md')
            git('commit', '-m', 'Change game design')
            changed_game = relay('sop-run', '-Project', project, '-Name', 'failure-fixture', success=False)
            self.assertEqual(changed_game['errorCode'], 'revision_changed')
            # Search the actual MCP index for task-attributed failed-attempt records.
            self.assertGreaterEqual(len(list(failure_dir.glob('second-*.log'))), 2)
            search_file = root / 'search.json'
            search_file.write_text(json.dumps({'operation':'search_records', 'query':'build_failed', 'task_id':'failure-fixture'}), encoding='utf-8')
            failures = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_read', '-ArgsFile', search_file)
            self.assertTrue(failures.get('ok') and failures.get('results'), failures)

            logs[0].write_text('modified evidence', encoding='utf-8')
            invalid = relay('sop-status', '-Project', project, '-Name', 'successful-fixture', success=False)
            self.assertEqual(invalid['errorCode'], 'evidence_changed')
            logs[0].unlink()
            missing = relay('sop-status', '-Project', project, '-Name', 'successful-fixture', success=False)
            self.assertEqual(missing['errorCode'], 'evidence_missing')
            configuration = json.loads((root / '.ai-memory/config.json').read_text(encoding='utf-8'))
            self.assertFalse(configuration['llm_defaults']['enabled'])
            self.assertFalse(configuration['shared_memory']['enabled'])
            # Only an isolated loopback address and dummy credential are used here.
            configuration['shared_memory'].update(enabled=True, server_url='http://127.0.0.1:1', project_id='sop-fixture')
            (root / '.ai-memory/config.json').write_text(json.dumps(configuration), encoding='utf-8')
            env.pop('MEMORY_HUB_TOKEN', None)
            incomplete = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_task_sync', '-ArgsFile', task_query, success=False)
            self.assertEqual(incomplete['error'], 'hub_not_ready')
            env['MEMORY_HUB_TOKEN'] = 'fixture-only-nonsecret'
            unavailable = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_task_sync', '-ArgsFile', task_query, success=False)
            self.assertEqual(unavailable['error'], 'task_authority_unavailable')
            self.assertTrue(unavailable.get('retryable'))
            self.assertNotEqual(unavailable.get('status'), 'accepted')
            # Synthetic prior capability confirmation, only in this disposable fixture.
            # No successful Hub connection or acceptance is asserted.
            outbox = root / '.ai-memory/task-command-outbox.db'
            key = hashlib.sha256(b'http://127.0.0.1:1|sop-fixture|fixture-only-nonsecret').hexdigest()
            with closing(sqlite3.connect(outbox)) as database:
                database.execute('INSERT OR REPLACE INTO outbox_state(key,value) VALUES(?,?)', ('hub_task_commands_confirmed', key))
                database.commit()
            task_query.write_text(json.dumps({'action':'report','task_id':'synthetic-task', 'command_id':'synthetic-report-1', 'expected_assignment_epoch':1, 'summary':'isolated fixture'}), encoding='utf-8')
            queued = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_task_sync', '-ArgsFile', task_query)
            self.assertEqual(queued['status'], 'queued')
            self.assertFalse(queued['authoritative'])
            queued_again = relay('task-memory', '-Project', project, '-MemoryTool', 'memory_task_sync', '-ArgsFile', task_query)
            self.assertEqual(queued_again['status'], 'queued')
            with closing(sqlite3.connect(outbox)) as database:
                self.assertEqual(database.execute('SELECT COUNT(*) FROM pending_commands WHERE command_id=?', ('synthetic-report-1',)).fetchone()[0], 1)
            print('SOP_CHECKS_OK; cleaning isolated fixture', flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--packages', type=Path, required=True)
    parser.add_argument('--clone-only', action='store_true', help='Stop after strict shared-record fresh-clone checks')
    SopIntegration.options = parser.parse_args()
    unittest.main(argv=[sys.argv[0]])
