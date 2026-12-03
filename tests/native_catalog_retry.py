"""Both native catalog reads retry transient editor slow tasks within a deadline."""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import ue_list_editor_tools as native

busy = {'result': {'isError': True, 'content': [{'type': 'text', 'text': 'The Editor is running a slow task.'}]}}
ready = {'result': {'content': []}}
for name in ('list_toolsets', 'describe_toolsets'):
    retries = {}
    with patch.object(native, 'request', side_effect=[(busy, None), (ready, None)]), patch.object(native.time, 'sleep'):
        assert native.read_catalog_tool('', '', name, {}, 1, float('inf'), retries) == ready
        assert retries == {name: 1}
    with patch.object(native, 'request', return_value=(busy, None)):
        assert native.read_catalog_tool('', '', name, {}, 1, 0, {}) == busy
    error = {'error': {'message': 'Unknown toolset'}}
    with patch.object(native, 'request', return_value=(error, None)) as calls:
        assert native.read_catalog_tool('', '', name, {}, 1, float('inf'), {}) == error
        calls.assert_called_once()
print('NATIVE_CATALOG_RETRY_OK')
