"""Exercise real PowerShell workflow from a project with a long runtime path."""
import hashlib
from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile

repo = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('relay_workflows', repo / 'tools/ue_mcp_workflows.py')
workflows = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflows)

@contextmanager
def long_temp():
    path = tempfile.mkdtemp(prefix='relay-long-host-')
    try:
        yield path
    finally:
        shutil.rmtree(workflows.extended_path(path))

with long_temp() as temp:
    folder = Path(temp)
    while len(str(folder)) < 200:
        folder /= 'long_project_component_1234567890'
    workflows.extended_path(folder).mkdir(parents=True)
    project = folder / 'Fixture.uproject'
    workflows.extended_path(project).write_text('{"FileVersion":3,"EngineAssociation":"5.9"}', encoding='utf-8')
    runtime = folder / '.playablerelay/runtime'
    scripts = runtime / 'scripts'
    workflows.extended_path(scripts).mkdir(parents=True)
    files = {}
    for name in ('editor-workflow.ps1', 'engine.ps1'):
        data = (repo / 'scripts' / name).read_bytes()
        workflows.extended_path(scripts / name).write_bytes(data)
        files['scripts/' + name] = hashlib.sha256(data).hexdigest()
    workflows.extended_path(runtime / 'release-manifest.json').write_text(json.dumps({'files': files}), encoding='utf-8')
    for action in ('build', 'open-editor'):
        result = workflows.run_workflow(project, action, {'EngineRoot': str(folder / 'missing-engine')})
        assert not result['success'], result
        assert 'Missing UE 5.9 editor' in result.get('stdout', ''), result
    for invalid in ('../outside', '/rooted', '\\rooted', 'C:relative', 'a//b', 'a/../b'):
        bad = dict(files)
        bad[invalid] = hashlib.sha256(b'bad').hexdigest()
        workflows.extended_path(runtime / 'release-manifest.json').write_text(json.dumps({'files': bad}), encoding='utf-8')
        result = workflows.run_workflow(project, 'build', {'EngineRoot': str(folder / 'missing-engine')})
        assert result.get('error') == 'project_workflow_unavailable', result
        assert 'Invalid runtime manifest path' in result.get('message', ''), result
print('LONG_WORKFLOW_MISSING_ENGINE_OK')
