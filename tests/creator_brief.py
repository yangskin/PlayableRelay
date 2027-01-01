"""Deterministic contract checks; no engine, project Memory service, or user project."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest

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
        self.descriptor = self.root / 'RelaySeed.uproject'

    def call(self, action, **kwargs):
        return brief.process(self.root, action, {'schema': 1, 'action': action, **kwargs})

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

    def test_navigation_never_waits_for_design(self):
        for raw, status in [(DESIGN.encode(), 'available'), (b'# Draft', 'draft'), (None, 'missing'),
                            (b'\xff', 'unreadable'), ((DESIGN + DESIGN).encode(), 'unreadable')]:
            with self.subTest(status=status):
                if raw is None:
                    self.file.unlink()
                else:
                    self.file.write_bytes(raw)
                binding = []
                state = brief.task_state(self.descriptor, binding)
                self.assertEqual(binding, ['fixture-123'])
                self.assertEqual(state['design'], status)
                self.assertNotIn('content', state)
                self.assertEqual(state['nextAction'], 'continue-request')
                self.assertTrue(state['reminder'])
                for action in brief.ACTIONS:
                    result = self.call(action)
                    self.assertEqual(result['status'], status)
                    self.assertEqual(result['nextAction'], 'continue-request')
                    self.assertTrue(result['reminder'])
                    self.assertNotIn('memoryTask', result)
        self.receipt.unlink()
        self.assertEqual(brief.task_state(self.descriptor, [])['nextAction'], 'check-environment')

    def bind_board(self):
        root = self.root / 'outside-design'
        tasks = root / 'game-fixture-123/tasks.md'
        tasks.parent.mkdir(parents=True)
        self.receipt.write_text(json.dumps(dict(self.ready, sddSpace=str(root))), encoding='utf-8')
        (self.receipt.parent / 'workspace.local.json').write_text(
            json.dumps(dict(projectId='fixture-123', sddSpace=str(root))), encoding='utf-8')
        return tasks

    def test_first_handle_follows_board_across_design_changes(self):
        tasks = self.bind_board()
        self.file.unlink()
        binding = []
        state = brief.task_state(self.descriptor, binding)
        self.assertEqual(state['plan']['status'], 'untracked')
        self.assertFalse(tasks.exists())
        tasks.write_text('<!-- relay:plan -->\n- [ ] Move\n- [ ] Reset\n<!-- /relay:plan -->', encoding='utf-8')
        def plan(update=None):
            return brief.refresh_plan(self.descriptor, binding, update)['plan']
        key = plan()['outcomeId']
        for content in (DESIGN, DESIGN.replace('\n', '\r\n'), DESIGN + '<!-- edit -->', DESIGN + 'Add reset'):
            self.file.write_bytes(content.encode())
            self.assertEqual(plan()['outcomeId'], key)
            self.assertEqual(self.call('review-brief')['plan'], plan())
        self.assertEqual(plan((key, 'mem_one'))['current'], 'Reset')
        self.assertEqual(brief.task_state(self.descriptor, [])['plan'], plan())
        self.assertEqual(brief.refresh_plan(self.descriptor, ['other'])['plan']['status'], 'check-project')
        self.receipt.unlink()
        self.assertEqual(plan()['status'], 'check-environment')

    def test_legacy_plan_preserves_manual_edits_and_evidence(self):
        tasks = self.bind_board()
        descriptor = self.descriptor
        digest = self.call('review-brief')['briefSha256']
        # Handle and board were created by a prior version.
        binding = ['fixture-123', digest]
        self.file.write_text(DESIGN + 'New requirement', encoding='utf-8')
        state = brief.task_state(descriptor, [])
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
        tasks.write_text(doc.replace(digest, 'invalid'), encoding='utf-8')
        self.assertEqual(plan()['status'], 'check-plan')
        tasks.write_text(doc+doc, encoding='utf-8')
        self.assertEqual(plan()['status'], 'check-plan')
        tasks.write_text(doc + '\n<!-- relay:plan -->\n- [ ] Other\n<!-- /relay:plan -->', encoding='utf-8')
        self.assertEqual(plan()['status'], 'check-plan')

    def test_verified_binding_must_match(self):
        local = self.receipt.parent / 'workspace.local.json'
        for bad in (dict(sddSpace='Design/SDD/game-test'), dict(projectId='other', sddSpace='Design/SDD')):
            local.write_text(json.dumps(bad), encoding='utf-8')
            self.receipt.write_text(json.dumps(dict(self.ready, sddSpace='Design/SDD')), encoding='utf-8')
            self.error('environment_required', 'review-brief')
        local.write_text(json.dumps(dict(sddSpace='Design/SDD')), encoding='utf-8')
        self.assertEqual(self.call('review-brief')['status'], 'available')

    def test_legacy_commands_are_read_only(self):
        review = self.call('review-brief')
        self.assertEqual(review['content'].replace('\r\n', '\n'), DESIGN)
        before = self.file.read_bytes()
        for action in ('start-implementation', 'confirm-brief'):
            result = self.call(action, briefSha256='0'*64, creatorStatement='fixture text')
            self.assertEqual(result['aliasFor'], 'review-brief')
            self.assertEqual(result['status'], 'available')
            self.assertEqual(result['briefSha256'], review['briefSha256'])
            self.assertIn('changed', result['reminder'])
            self.assertNotIn('fixture text', json.dumps(result))
            self.assertFalse((self.root / 'memory-bank').exists())
            self.assertEqual(self.file.read_bytes(), before)
        self.error('invalid_request', 'review-brief', extra=True)

    def test_guidance_matches_runtime(self):
        for name in ('AGENTS.md', 'seed/AGENTS.md', 'skills/playablerelay-init/SKILL.md',
                     'skills/unreal-gameplay/references/first-game.md', 'skills/unreal-sdd/SKILL.md',
                     'clients/playablerelay-start/SKILL.md', 'clients/workbuddy-expert/agents/playablerelay-creator.md'):
            text = (ROOT / name).read_text('utf-8')
            for old in ('awaiting-confirmation', 'approval of its exact SHA-256', 'separate permission to begin',
                        'confirmation of its exact', 'Wait for a separate instruction', 'confirmed one-page brief'):
                self.assertNotIn(old, text, name)
        expert = (ROOT / 'clients/workbuddy-expert/agents/playablerelay-creator.md').read_text('utf-8')
        review = (ROOT / 'clients/workbuddy-expert-review.md').read_text('utf-8')
        self.assertIn(review[review.index('### Role and scope'):review.index('## P111 ')].strip(), expert)
        self.assertIn('Apply mid-task changes without reconfirmation', expert)
        self.assertIn('Respect explicit wait or stop requests', expert)


if __name__ == '__main__':
    unittest.main()
