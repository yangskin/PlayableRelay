"""Exercise Unreal MCP response handling without an engine or a network."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import ue_list_editor_tools as native


def reply(text):
    return {'result': {'content': [{'type': 'text', 'text': text}]}}


class NativeToolsTest(unittest.TestCase):
    @patch.object(native.time, 'sleep')
    def test_wait_for_late_registration_and_compare_names(self, sleep):
        responses = iter(['- A.B', '- A.B\n- C.D', '- A.B\n- Python.E', '- Python.E\n- A.B'])
        report = {}
        names = native.discover_toolsets(lambda *_: reply(next(responses)), report, float('inf'))
        self.assertEqual(set(names), {'A.B', 'Python.E'})
        self.assertEqual(report['toolsetSamples'], [1, 2, 2, 2])
        self.assertEqual(sleep.call_count, 3)
        with self.assertRaisesRegex(RuntimeError, 'deadline'):
            native.discover_toolsets(lambda *_: reply(''), {}, 0)

    def test_catalog_ignores_description_bullets(self):
        names = ['A.B', 'foo.bar.Baz']
        text = '- A.B: description\n- Node: not a toolset\n- Pin: value\n- Graph: value\n- foo.bar.Baz\n- A.B'
        self.assertEqual(native.toolset_names(reply(text)), names)
        for entries in (dict.fromkeys(names), [{'name': n} for n in names]):
            answer = {'result': {'structuredContent': {'toolsets': entries}}}
            self.assertEqual(native.toolset_names(answer), names)

    def test_read_contract(self):
        tool = {'annotations': {'accessMode': 'read'}, 'inputSchema': {
            'type': 'object', 'properties': {'sellerName': {'type': 'string'}}, 'required': ['sellerName']}}
        args = {'SellerName': 'Quixel'}
        self.assertEqual(native.read_arguments(tool, args), {'sellerName': 'Quixel'})
        with self.assertRaises(ValueError):
            native.read_arguments(tool, {})
        with self.assertRaises(ValueError):
            native.read_arguments(tool, {'SellerName': 1})
        for annotations in ({}, {'accessMode': 'write'}, {'accessMode': 'execute'},
                            {'accessMode': 'read', 'readOnlyHint': False}):
            with self.assertRaises(ValueError):
                native.read_arguments(dict(tool, annotations=annotations), args)

    def test_public_search_requires_opt_in_and_matching_results(self):
        group = 'FabToolset.FabToolset'
        name = group + '.SearchFabListings'
        listing = {'listingId': 'test', 'free': True}
        entry = {'name': name, 'annotations': {'accessMode': 'read'}, 'inputSchema': {
            'type': 'object', 'properties': {'keywords': {'type': 'string'}, 'bFreeOnly': {'type': 'boolean'},
                                             'count': {'type': 'integer'}}}}
        catalog = {group: {'tools': [entry, dict(entry, name=group + '.InstallFabListing')]}}
        calls = []

        def invoke(method, args):
            calls.append((method, args))
            return reply(json.dumps({'returnValue': json.dumps({'results': [listing]})}))

        local = native.run_probes(catalog, 'local', invoke)
        self.assertFalse(calls)
        self.assertNotIn(name, local)
        checked = native.run_probes(catalog, 'fab-public', invoke)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1]['tool_name'], 'SearchFabListings')
        self.assertEqual(checked[name]['matches'], 1)
        self.assertEqual(checked[group + '.SearchFabSellers']['status'], 'unavailable')
        for invalid in ([], [{'free': True}], [{'listingId': 'a', 'free': False}], [listing] * 4):
            with self.assertRaises(ValueError):
                native.summarize_read(name, {'results': invalid})

    def test_failures_are_not_measurements(self):
        for data in ({'error': {'code': -1}}, {'result': {'isError': True}}, reply('not JSON')):
            with self.assertRaises(ValueError):
                native.json_content(data)
        with self.assertRaises(ValueError):
            native.summarize_read('PerfToolset.MemoryToolset.GetProcessMemory', {'returnValue': {}})


if __name__ == '__main__':
    unittest.main()
