import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from types import SimpleNamespace

project = Path(sys.argv[1])
def extended(path):
    value = os.path.abspath(str(path))
    return Path(('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else ('\\\\?\\' + value))
module_path = extended(project.parent / '.playablerelay/mcp/ue_mcp_workflows.py')
spec = importlib.util.spec_from_file_location('long_workflows', module_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
for action in ('build', 'open-editor'):
    result = module.run_workflow(project, action, {'EngineRoot': str(project.parent / 'missing-engine')})
    expected_errors = {'build': 'project_workflow_failed', 'open-editor': 'editor_open_failed'}
    assert result.get('error') == expected_errors[action], result
    assert 'not recognized as the name of a script' not in result['stdout'], result
seen = {}
def simulated_run(command, **kwargs):
    script = Path(command[command.index('-File') + 1])
    assert str(script).startswith('\\\\?\\') and script.is_file()
    seen['script'] = script.name
    return SimpleNamespace(returncode=1, stdout='{"status":"failed","error":"source_unavailable"}', stderr='')
with patch.object(module.subprocess, 'run', simulated_run):
    result = module.run_capture(project, 'capture-editor-viewport', {})
assert result.get('error') == 'source_unavailable', result
assert seen['script'] == 'deploy.ps1'
print('LONG_WORKFLOW_NEGATIVES_OK capture_dispatch_simulated=true')
