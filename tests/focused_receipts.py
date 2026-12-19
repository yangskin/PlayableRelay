"""Exercise focused evidence checks and native inspection without launching UE."""
from pathlib import Path
import sys
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from ue_inspect import compare_evidence, inspect_live
from sop_definition import parse_sop


class Focused(unittest.IsolatedAsyncioTestCase):
    def test_managed_reference_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', directory], check=True)
            (root / '.gitattributes').write_bytes((ROOT / 'offline/skills.gitattributes').read_bytes())
            names = [p.relative_to(ROOT / 'skills').as_posix()
                     for p in (ROOT / 'skills').glob('unreal-*/references/*.md')]
            output = subprocess.check_output(['git', '-C', directory, 'check-attr', 'text', '--', *names],
                                             text=True).splitlines()
            self.assertEqual(output, [name + ': text: unset' for name in names])

    def test_compare(self):
        with TemporaryDirectory() as folder:
            project = Path(folder) / 'Neutral.uproject'
            before = Path(folder) / 'before.json'
            after = Path(folder) / 'after.json'
            before.write_text('{"slot":["M"],"value":false}')
            after.write_text('{"slot":["M"],"value":0}')
            request = dict(before=before.name, after=after.name,
                           checks=[{'path': ['slot', 0]}, {'path': ['value'], 'expected': 0}])
            self.assertTrue(compare_evidence(project, request)['ok'])
            del request['checks'][1]['expected']
            request['checks'].append({'path': ['absent']})
            self.assertEqual(compare_evidence(project, request)['failed'], 2)
            for path in ('../before.json', str(before), 'report.txt'):
                with self.assertRaises(ValueError):
                    compare_evidence(project, dict(request, before=path))

    async def test_reads(self):
        calls = []
        mode, pid = 'read', 17
        asset = '/Game/Test/BP_X.BP_X'
        async def call(session, name, args):
            action = args['action_id']
            if name == 'ue_actions_schema':
                return {'success': True, 'id': action}
            self.assertEqual(name, 'ue_actions_run')
            params = args['params']
            reply = {'provider': 'epic-unreal-mcp', 'pid': pid, 'success': True}
            if action == 'project.native_search':
                op = params['query']
                group = {'GetDefaultObject': 'BlueprintToolsets.BlueprintToolset',
                         'GetProperties': 'EditorToolset.ObjectToolset',
                         'GetCurrentLevel': 'EditorToolset.LevelToolset'}.get(op, 'MVVMToolset.MVVMToolset')
                return dict(reply, tools=[{'tool': group + '.' + op}])
            tool = params['tool']
            if action == 'project.native_schema':
                return dict(reply, tool=tool, schema={'annotations': {'accessMode': mode}, 'inputSchema': {}})
            self.assertEqual(action, 'project.native_call')
            self.assertEqual(params['access'], 'read')
            calls.append(params)
            value = {'GetDefaultObject': {'refPath': 'fresh-default'}, 'GetProperties': '{"Count":3}',
                     'GetCurrentLevel': '/Game/L_Test'}.get(tool.split('.')[-1], [])
            return dict(reply, tool=tool, access='read', nativeResult={'returnValue': value})

        async def inspect(kind, **args):
            return await inspect_live(None, call, 17, dict(kind=kind, **args))
        self.assertEqual((await inspect('level'))['level'], '/Game/L_Test')
        self.assertEqual((await inspect('blueprint', asset=asset, properties=['Count']))['properties'], {'Count': 3})
        self.assertEqual(calls[-1]['arguments']['instance']['refPath'], 'fresh-default')
        self.assertEqual((await inspect('material', asset=asset, properties=['Count']))['object'], asset)
        self.assertEqual((await inspect('bindings', asset=asset))['ListWidgetViewBindings']['count'], 0)
        count = len(calls)
        mode = 'write'
        with self.assertRaises(PermissionError):
            await inspect('level')
        pid = 33
        with self.assertRaises(RuntimeError):
            await inspect('level')
        with self.assertRaises(ValueError):
            await inspect('level', tool='Other')
        self.assertEqual(len(calls), count)

    def test_entry_points(self):
        root = (ROOT / 'seed/AGENTS.md').read_text('utf-8')
        entries = list((ROOT / 'skills').glob('unreal-*/SKILL.md'))
        print('Creator guide words:', len(root.split()))
        print('UE entry words:', sum(len(p.read_text('utf-8').split()) for p in entries))
        self.assertLessEqual(len(root.split()), 900)
        for path in entries:
            self.assertIn('.agents/skills/' + path.parent.name + '/SKILL.md', root)
            self.assertLessEqual(len(path.read_text('utf-8').split()), 520, path)
        flow = (ROOT / 'workflows/editor-regression.lisp').read_text('utf-8')
        self.assertNotIn('package-playtest', flow)
        parse_sop(flow)


if __name__ == '__main__':
    unittest.main()
