"""Check the installed long-path workflow and simulated visual dispatch without Unreal."""
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

project = Path(sys.argv[1])
def extended(path):
    value = os.path.abspath(str(path))
    return Path(('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else ('\\\\?\\' + value))
module_path = extended(project.parent / '.playablerelay/mcp/ue_mcp_workflows.py')
# This test imports the installed module directly, outside launcher.py. Reproduce
# the launcher's runtime imports and require the helper from this exact project.
runtime_tools = extended(project.parent / '.playablerelay/runtime/tools')
sys.path.insert(0, str(runtime_tools))
spec = importlib.util.spec_from_file_location('long_workflows', module_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert Path(module.entry.__file__).samefile(runtime_tools / 'ue_game_entry.py')
for action in ('build', 'open-editor'):
    result = module.run_workflow(project, action, {'EngineRoot': str(project.parent / 'missing-engine')})
    assert not result['success'] and 'Missing UE 5.9 editor' in result.get('stdout', ''), result
seen = {}
def simulated_run(command, **kwargs):
    script = Path(command[command.index('-File') + 1])
    assert len(str(script)) < 240 and script.is_file()
    seen['script'] = script.name
    return SimpleNamespace(returncode=1, stdout='{"status":"failed","error":"source_unavailable"}', stderr='')
with patch.object(module.subprocess, 'run', simulated_run):
    result = module.run_capture(project, 'capture-editor-viewport', {})
assert result.get('error') == 'source_unavailable', result
assert seen['script'] == 'deploy.ps1'
print('LONG_WORKFLOW_NEGATIVES_OK capture_dispatch_simulated=true')
