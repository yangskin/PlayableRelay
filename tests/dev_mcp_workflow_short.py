"""Exercise real PowerShell host workflows with a missing engine and a short project path."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile

repo = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('relay_workflows', repo / 'tools/ue_mcp_workflows.py')
workflows = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflows)
with tempfile.TemporaryDirectory(prefix='relay-short-') as temporary:
    project = Path(temporary) / 'Fixture.uproject'
    project.write_text('{"FileVersion":3,"EngineAssociation":"5.9"}', encoding='utf-8')
    runtime = project.parent / '.playablerelay/runtime'
    scripts = runtime / 'scripts'
    scripts.mkdir(parents=True)
    for name in ('editor-workflow.ps1', 'engine.ps1'):
        shutil.copyfile(repo / 'scripts' / name, scripts / name)
    digest = hashlib.sha256((scripts / 'editor-workflow.ps1').read_bytes()).hexdigest()
    (runtime / 'release-manifest.json').write_text(json.dumps({'files': {'scripts/editor-workflow.ps1': digest}}), encoding='utf-8')
    for action in ('build', 'open-editor'):
        result = workflows.run_workflow(project, action, {'EngineRoot': str(project.parent / 'missing-engine')})
        assert not result['success'], result
        assert 'Missing UE 5.9 editor' in result.get('stdout', ''), result
print('SHORT_WORKFLOW_MISSING_ENGINE_OK')
