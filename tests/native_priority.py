"""Exercise provider selection on synthetic catalogs without a real editor."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import ue_native_mcp as native


def entry(mode='read', fields=None):
    return {'annotations': {'accessMode': mode}, 'inputSchema': {
        'type': 'object', 'properties': fields or {}, 'additionalProperties': False}}


class Priority(unittest.TestCase):
    def setUp(self):
        self.project = Path('Test.uproject').resolve()
        self.epic = Mock()
        self.epic.call.return_value = {'returnValue': []}
        self.catalog = {native.SELECTED: entry()}
        self.epic.catalog.return_value = self.catalog
        self.registry = {name: SimpleNamespace(id=name, input_schema={'type': 'object'}, command=name)
                         for name in native.ROUTES}
        self.extension = Mock(return_value={'success': True})
        self.server = SimpleNamespace(_host_handlers={}, get_registry=lambda: self.registry,
                                      _send_command=self.extension)
        self.server.register_host_action = lambda item, handler: self.server._host_handlers.update({item.id: handler})
        native.register_native(self.server, self.project, SimpleNamespace)

        @contextmanager
        def live(server, project):
            yield self.epic, 42

        fake = patch.object(native, 'connected', live)
        fake.start()
        self.addCleanup(fake.stop)

    def run_action(self, name, **params):
        return self.server._host_handlers[name](params)

    def test_legacy_alias_prefers_epic(self):
        res = self.run_action('editor.get_selected_assets')
        self.assertEqual(res['provider'], native.PROVIDER)
        self.epic.call.assert_called_once_with(native.SELECTED, {})
        self.extension.assert_not_called()

    def test_input_travel_preserves_error_and_never_replays(self):
        self.catalog[native.APPLY_INPUT] = entry('write')
        before = dict(success=True, world='same', worldGeneration='a'*32, project=str(self.project), pid=42,
                      begun=True, local=True, possessed=True, pawn='Hero')
        after = dict(before, worldGeneration='b'*32)
        self.epic.call.side_effect = RuntimeError('The target world was destroyed while this hold was pending.')
        for sample, expected in [(after, 'world_changed_player_ready'), (before, 'unconfirmed'),
                                 (dict(after, pid=43), 'unconfirmed'), (dict(after, possessed=False), 'unconfirmed'),
                                 (dict(after, project='other.uproject'), 'unconfirmed'), (dict(success=False), 'unconfirmed')]:
            self.server._execute_action = Mock(side_effect=[before]+[sample]*5)
            self.epic.call.reset_mock()
            with patch.object(native.time, 'sleep'):
                result = self.run_action('project.native_call', tool=native.APPLY_INPUT, access='write')
            self.epic.call.assert_called_once_with(native.APPLY_INPUT, {})
            self.assertFalse(result['success'])
            self.assertEqual(result['outcome'], 'unknown')
            self.assertEqual(result['transition'], expected)
        self.epic.call.side_effect = RuntimeError('unrelated')
        self.server._execute_action = Mock(return_value=before)
        result = self.run_action('project.native_call', tool=native.APPLY_INPUT, access='write')
        self.assertEqual(result['error'], 'native_request_failed')
        self.assertNotIn('transition', result)
        self.extension.assert_not_called()

    def test_only_absence_can_fallback(self):
        self.catalog.clear()
        result = self.run_action('project.native_call', tool=native.SELECTED)
        self.assertEqual(result['provider'], 'ue-editor-mcp')
        self.assertEqual(result['fallbackReason'], 'native_tool_missing')
        self.extension.assert_called_once_with('editor.get_selected_assets', None)
        self.epic.call.assert_not_called()
        self.registry.clear()
        self.assertEqual(self.run_action('project.native_call', tool=native.SELECTED)['error'], 'native_tool_missing')
        self.assertFalse(self.run_action('project.native_call', tool='Missing.Tool.Read')['success'])
        self.extension.assert_called_once()

    def test_fail_closed(self):
        for problem in [TimeoutError(), RuntimeError('denied'), ValueError('malformed reply')]:
            self.epic.call.side_effect = problem
            self.assertFalse(self.run_action('editor.get_selected_assets')['success'])
        self.epic.catalog.side_effect = RuntimeError('partial discovery')
        self.assertFalse(self.run_action('editor.get_selected_assets')['success'])
        self.assertEqual(self.epic.call.call_count, 3)
        self.extension.assert_not_called()

    def test_account_and_write_guards(self):
        for leaf, access in [('SearchFabMyLibrary', 'read'), ('InstallFabListing', 'write'), ('FabSignIn', 'write')]:
            tool = native.FAB + '.' + leaf
            self.catalog[tool] = entry(access)
            self.assertFalse(self.run_action('project.native_call', tool=tool, access=access)['success'])
        self.assertFalse(self.run_action('project.native_call', tool=tool, account_approved=True)['success'])
        self.assertFalse(self.run_action('project.native_call', tool=tool, account_approved=True, access='read')['success'])
        self.epic.call.assert_not_called()
        self.extension.assert_not_called()

    def test_compile_converts_path_and_never_replays_failure(self):
        self.catalog[native.COMPILE] = entry('write', {'blueprint': {'type': 'object'}})
        self.assertFalse(self.run_action('blueprint.compile', blueprint_name='BP_A')['success'])
        self.epic.call.return_value = {'success': False, 'error': 'compiler rejected graph'}
        self.assertFalse(self.run_action('blueprint.compile', blueprint_name='/Game/BP_A')['success'])
        self.epic.call.assert_called_once_with(native.COMPILE, {'blueprint': {'refPath': '/Game/BP_A.BP_A'}})
        self.extension.assert_not_called()

    def test_search_schema_and_public_query(self):
        tool = native.FAB + '.SearchFabListings'
        self.catalog[tool] = entry('read', {'keywords': {'type': 'string'}})
        self.assertEqual(self.run_action('project.native_search', query='fab')['total'], 1)
        self.assertEqual(self.run_action('project.native_schema', tool=tool)['schema'], self.catalog[tool])
        self.epic.call.return_value = {'returnValue': '{"results":[{"listingId":"example"}]}'}
        result = self.run_action('project.native_call', tool=tool, arguments={'keywords':'castle'})
        self.assertEqual(result['fab']['results'][0]['listingId'], 'example')
        self.assertFalse(self.run_action('project.native_call', tool=tool, arguments={'Keywords':'bad'})['success'])
        self.epic.call.assert_called_once_with(tool, {'keywords': 'castle'})

    def test_identity_required(self):
        identity = {'pid': 42, 'project_file': str(self.project)}
        for pid, path in [(41, str(self.project)), (42, 'other.uproject'), (42, '')]:
            with self.assertRaises(ValueError):
                native.check_identity(self.project, identity, {'processId': pid, 'projectFile': path})


if __name__ == '__main__':
    unittest.main()
