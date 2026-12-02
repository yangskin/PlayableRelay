"""Exercise engine errors and registered gameplay selection through the PowerShell MCP host."""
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
    # Exercise the standalone host with no global modules. The command editor is absent
    # so we can check test selection before any real engine process is launched.
    engine = project.parent / 'engine'
    version = engine / 'Engine/Build/Build.version'
    version.parent.mkdir(parents=True)
    version.write_text('{"MajorVersion":5,"MinorVersion":9,"PatchVersion":0}', encoding='utf-8')
    editor = engine / 'Engine/Binaries/Win64/UnrealEditor.exe'
    editor.parent.mkdir(parents=True)
    editor.touch()
    registration = runtime.parent / 'project.json'
    for example, expected in [('drawbridge', 'Drawbridge'), ('snake-3d', 'Snake3D'), ('', 'Seed')]:
        registration.write_text(json.dumps({'example': example}), encoding='utf-8')
        result = workflows.run_workflow(project, 'test', {'EngineRoot': str(engine)})
        assert not result['success'], result
        assert 'TESTING PlayableRelay.' + expected + '.Play log=' in result['stdout'], result
print('SHORT_WORKFLOW_MISSING_ENGINE_OK REGISTERED_PLAYTEST_SELECTION_OK')
