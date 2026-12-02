"""Fixed editor-side fixtures, installed only into a disposable acceptance project."""
import json
import os
from pathlib import Path
import runpy
import unreal

root = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
folder = root / 'Saved' / 'RelayAcceptanceFixed'
request = json.loads((folder / 'request.json').read_text(encoding='utf-8'))
run_id = (folder / 'run-id.txt').read_text(encoding='ascii').strip()
if set(request) != {'runId', 'mode'} or request['runId'] != run_id or len(run_id) != 32 or any(c not in '0123456789abcdef' for c in run_id):
    raise RuntimeError('Invalid disposable acceptance run ID')
mode = request['mode']
if mode not in ('none', 'offline', 'map', 'red', 'blue', 'inspect'):
    raise RuntimeError('Invalid fixed acceptance mode')
if mode == 'offline':
    os.environ['RELAY_TEST_PROBE'] = str(folder / 'check_editor.py')
    runpy.run_path(str(folder / 'offline_probe.py'), run_name='__main__')
elif mode == 'map':
    runpy.run_path(str(folder / 'verify_map.py'), run_name='__main__')
elif mode in ('red', 'blue', 'inspect'):
    (root / 'Saved' / 'relay-acceptance-fixture').write_text(mode, encoding='ascii')
    runpy.run_path(str(folder / 'editor_fixture.py'), run_name='__main__')
(folder / 'receipt.json').write_text(json.dumps({'runId': run_id, 'mode': mode, 'status': 'passed'}), encoding='utf-8')
