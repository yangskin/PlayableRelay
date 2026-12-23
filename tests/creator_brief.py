"""Deterministic contract checks; no engine, project Memory service, or user project."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import project_brief as brief

DESIGN = '''# Creator fixture
## 玩家目标 <!-- relay:goal -->
玩家探索漂浮岛并找回遗失的灯。
## 主要玩法 <!-- relay:loop -->
移动、跳跃、寻找线索，点亮灯塔后获得反馈。
## 首版范围 <!-- relay:scope -->
一个岛、一座灯塔和一个可重复的挑战。
## 验收与试玩 <!-- relay:acceptance -->
玩家能启动游戏，完成挑战并看到明确的结果。
'''


class BriefContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='relay-brief-unit-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        (self.root / 'Design').mkdir()
        (self.root / '.playablerelay').mkdir()
        (self.root / 'Saved/PlayableRelay').mkdir(parents=True)
        self.file = self.root / 'Design/GameBrief.md'
        self.file.write_text(DESIGN, encoding='utf-8')
        (self.root / 'RelaySeed.uproject').write_text('{}', encoding='utf-8')
        for name in ('.playablerelay/runtime/relay.cmd', '.playablerelay/mcp/python-packages/.relay-complete', '.codex/config.toml'):
            dependency = self.root / name
            dependency.parent.mkdir(parents=True, exist_ok=True)
            dependency.touch()
        (self.root / '.playablerelay/project.json').write_text(json.dumps({'id': 'fixture-123', 'seeded': True}), encoding='utf-8')
        self.receipt = self.root / 'Saved/PlayableRelay/environment-ready.json'
        self.ready = {'status': 'ready', 'action': 'verify-project', 'nextAction': None, 'projectId': 'fixture-123',
                      'projectDirectory': str(self.root), 'hostName': os.environ.get('COMPUTERNAME', socket.gethostname()),
                      'checks': {key: 'passed' for key in brief.CHECKS}}
        self.receipt.write_text(json.dumps(self.ready), encoding='utf-8')
        self.records = {}

        @asynccontextmanager
        async def connect(_project):
            yield object()

        async def lookup(_invoke, task, slot):
            return self.records.get((task, slot))

        async def remember(_invoke, task, slot, data, *, kind):
            self.records[(task, slot)] = {'payload': data, 'kind': kind}

        for name, replacement in [('connect', connect), ('lookup', lookup), ('remember', remember)]:
            p = patch.object(brief, name, replacement)
            p.start()
            self.addCleanup(p.stop)

    def call(self, action, **kwargs):
        return asyncio.run(brief.process(self.root, action, {'schema': 1, 'action': action, **kwargs}))

    def error(self, code, action, **kwargs):
        with self.assertRaises(brief.BriefError) as raised:
            self.call(action, **kwargs)
        self.assertEqual(raised.exception.problem['code'], code)

    def test_readiness_is_bound_to_host_and_checkout(self):
        self.receipt.unlink()
        self.error('environment_required', 'review-brief')
        for key, value in [('projectDirectory', str(self.root / 'copy')), ('projectId', 'other'), ('hostName', 'different-host'),
                           ('action', 'provision-project'), ('nextAction', 'verify-project'), ('runtimeManifestSha256', 'stale')]:
            bad = {**self.ready, key: value}
            self.receipt.write_text(json.dumps(bad), encoding='utf-8')
            self.error('environment_required', 'review-brief')

    def test_task_navigation_is_advisory_and_revision_bound(self):
        def state():
            return asyncio.run(brief.task_state(self.root / 'RelaySeed.uproject', object()))
        self.assertEqual(state()['design'], 'awaiting-confirmation')
        self.assertNotIn('content', state())
        args = dict(briefSha256=brief.read_brief(self.root)['briefSha256'], creatorStatement='fixture')
        self.call('confirm-brief', **args)
        self.assertEqual(state()['design'], 'confirmed')
        self.call('start-implementation', **args)
        self.assertEqual(state(), dict(setup='verified', design='implementation-started', nextAction='implement-approved-scope'))
        self.file.write_text(DESIGN + 'Changed.', encoding='utf-8')
        self.assertEqual(state()['design'], 'awaiting-confirmation')
        self.file.write_text('# Draft', encoding='utf-8')
        self.assertEqual(state()['design'], 'draft')
        self.receipt.unlink()
        self.assertEqual(state()['setup'], 'unverified')

    def test_plan_follows_approved_revision_not_task_wording(self):
        descriptor = self.root / 'RelaySeed.uproject'
        root = self.root / 'outside-design'
        tasks = root / 'game-fixture-123/tasks.md'
        tasks.parent.mkdir(parents=True)
        self.receipt.write_text(json.dumps(dict(self.ready, sddSpace=str(root))), encoding='utf-8')
        (self.receipt.parent / 'workspace.local.json').write_text(
            json.dumps(dict(projectId='fixture-123', sddSpace=str(root))), encoding='utf-8')
        digest = brief.read_brief(self.root)['briefSha256']
        args = dict(briefSha256=digest, creatorStatement='fixture')
        self.call('confirm-brief', **args)
        self.assertNotIn('plan', asyncio.run(brief.task_state(descriptor, object(), [])))
        self.call('start-implementation', **args)
        binding = []
        state = asyncio.run(brief.task_state(descriptor, object(), binding))
        self.assertEqual(state['plan']['status'], 'check-plan')
        self.assertFalse(tasks.exists())
        doc = (f'- [ ] Old task\n<!-- relay:plan {digest} -->\n- [x] Entry\n- [ ] Move\n'
               '- [ ] Reset\nBlocked: waiting for assets\n<!-- /relay:plan -->\n- [ ] Other')
        tasks.write_text(doc, encoding='utf-8')
        def plan():
            return brief.refresh_plan(descriptor, binding)['plan']
        key = plan()['outcomeId']
        self.assertEqual(plan(), dict(scope=state['plan']['scope'], status='open', outcomeId=key,
                                     current='Move', remaining=2, blocker='waiting for assets'))
        def advance(oid):
            return brief.refresh_plan(descriptor, binding, (oid, 'mem_one'))['plan']
        tasks.write_bytes((doc + '\nmanual').encode())
        self.assertEqual(advance(key)['progress'], 'check-plan')
        self.assertTrue(tasks.read_text().endswith('manual'))
        tasks.write_bytes(b'\xef\xbb\xbf' + doc.replace('\n','\r\n').encode())
        key = plan()['outcomeId']
        self.assertEqual(advance(key)['current'], 'Reset')
        updated = tasks.read_bytes()
        self.assertTrue(updated.startswith(b'\xef\xbb\xbf- [ ] Old task\r\n'))
        self.assertIn(b'- [x] Move <!-- relay:evidence ', updated)
        self.assertEqual(advance(key)['remaining'], 1)
        self.assertEqual(tasks.read_bytes(), updated)
        self.assertEqual(advance(plan()['outcomeId'])['status'], 'review-evidence')
        tasks.write_text(doc.replace('- [ ]','- [X]').replace('Blocked: waiting for assets',''), encoding='utf-8')
        self.assertEqual(plan()['status'], 'review-evidence')
        tasks.write_text(doc.replace(digest, '0'*64), encoding='utf-8')
        self.assertEqual(plan()['status'], 'check-plan')
        tasks.write_text(doc+doc, encoding='utf-8')
        self.assertEqual(plan()['status'], 'check-plan')
        self.file.write_text(DESIGN+'Changed', encoding='utf-8')
        self.assertEqual(plan(), {'status':'review-brief'})

    def test_verified_binding_must_match(self):
        local = self.receipt.parent / 'workspace.local.json'
        for bad in (dict(sddSpace='Design/SDD/game-test'), dict(projectId='other', sddSpace='Design/SDD')):
            local.write_text(json.dumps(bad), encoding='utf-8')
            self.receipt.write_text(json.dumps(dict(self.ready, sddSpace='Design/SDD')), encoding='utf-8')
            self.error('environment_required', 'review-brief')
        local.write_text(json.dumps(dict(sddSpace='Design/SDD')), encoding='utf-8')
        self.assertEqual(self.call('review-brief')['status'], 'awaiting-confirmation')

    def test_empty_and_incomplete_draft(self):
        self.file.write_text('# Empty\n', encoding='utf-8')
        review = self.call('review-brief')
        self.assertEqual(review['status'], 'draft')
        self.assertEqual(set(review['missingSections']), set(brief.SECTIONS))
        self.error('brief_incomplete', 'confirm-brief', briefSha256=review['briefSha256'], creatorStatement='fixture')
        self.file.unlink()
        self.error('brief_missing', 'review-brief')

    def test_explicit_order_digest_idempotence_and_second_client(self):
        review = self.call('review-brief')
        self.assertEqual(review['status'], 'awaiting-confirmation')
        self.assertEqual(review['content'].replace('\r\n', '\n'), DESIGN)
        self.assertIn('## 主要玩法 <!-- relay:loop -->', review['content'])
        sha = review['briefSha256']
        self.error('brief_revision_changed', 'confirm-brief', briefSha256='', creatorStatement='fixture')
        self.error('creator_statement_required', 'confirm-brief', briefSha256=sha, creatorStatement='  ')
        self.error('brief_confirmation_required', 'start-implementation', briefSha256=sha, creatorStatement='请开始制作。')
        confirm = '我确认这份设计，请保留原文。'
        start = '请现在开始制作这个游戏。'
        self.assertEqual(self.call('confirm-brief', briefSha256=sha, creatorStatement=confirm)['status'], 'confirmed')
        self.assertEqual(self.call('confirm-brief', briefSha256=sha, creatorStatement=confirm)['status'], 'confirmed')
        self.assertEqual(len(self.records), 1)
        self.assertEqual(next(iter(self.records.values()))['payload']['creatorStatement'], confirm)
        self.error('creator_statement_required', 'start-implementation', briefSha256=sha, creatorStatement='')
        self.assertEqual(self.call('start-implementation', briefSha256=sha, creatorStatement=start)['status'], 'implementation-started')
        self.assertEqual(self.call('start-implementation', briefSha256=sha, creatorStatement=start)['status'], 'implementation-started')
        self.assertEqual(len(self.records), 2)
        self.assertTrue(any(value['payload']['creatorStatement'] == start for value in self.records.values()))
        # A fresh review call emulates another client, using only durable shared records.
        self.assertEqual(self.call('review-brief')['status'], 'implementation-started')
        self.file.write_text(DESIGN + '\n新决定。\n', encoding='utf-8')
        self.error('brief_revision_changed', 'start-implementation', briefSha256=sha, creatorStatement=start)
        changed = self.call('review-brief')
        self.assertNotEqual(changed['briefSha256'], sha)
        self.assertEqual(changed['status'], 'awaiting-confirmation')
        self.error('brief_confirmation_required', 'start-implementation', briefSha256=changed['briefSha256'], creatorStatement=start)

    def test_memory_failure_does_not_approve(self):
        @asynccontextmanager
        async def broken(_project):
            raise OSError('fixture Memory unavailable')
            yield
        with patch.object(brief, 'connect', broken):
            with self.assertRaisesRegex(OSError, 'Memory unavailable'):
                self.call('review-brief')
        self.assertEqual(self.records, {})


if __name__ == '__main__':
    unittest.main()
