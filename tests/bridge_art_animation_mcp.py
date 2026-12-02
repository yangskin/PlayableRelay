"""B07 integration through the bound project's named MCP actions only."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--project', type=Path, required=True)
parser.add_argument('--package', type=Path, required=True)
parser.add_argument('--engine', required=True)
parser.add_argument('--report', type=Path, required=True)
parser.add_argument('--asset-dir', default='B07QA', help='Unused /Game child folder for this run.')
args = parser.parse_args()
if not re.fullmatch(r'[A-Za-z0-9_]+', args.asset_dir):
    parser.error('--asset-dir must contain only ASCII letters, digits and underscores')
root = Path(__file__).resolve().parents[1]
exports = root / 'examples/drawbridge/Art/Exports'
client = args.package / 'tools/ue_mcp_client.py'
records = []

def invoke(action, values, expected=True):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', suffix='.json', delete=False) as stream:
        json.dump(dict(values, EngineRoot=args.engine), stream)
        request = Path(stream.name)
    try:
        result = subprocess.run([sys.executable, '-I', str(client), '--project', str(args.project), '--action',
                                 'project.' + action, '--args-file', str(request)], capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=900)
        data = json.loads(result.stdout.strip().splitlines()[-1])
    finally:
        request.unlink(missing_ok=True)
    records.append({'action': action, 'response': data})
    if bool(data.get('success')) != expected:
        raise RuntimeError(json.dumps(data, ensure_ascii=False))
    return data.get('receipt', {}).get('result', data)

def digest(relative):
    return hashlib.sha256((args.project.parent / 'Content' / relative).read_bytes()).hexdigest()

mesh = '/Game/' + args.asset_dir + '/SK_Deck'
skeleton = '/Game/' + args.asset_dir + '/SK_Deck_Skeleton'
animation = '/Game/' + args.asset_dir + '/AN_Deck'
base = {'destination': animation, 'skeleton': skeleton, 'skeletal_mesh': mesh, 'bone': 'Hinge', 'sample_time': 0.5}
try:
    imported = invoke('import_skeletal_mesh', {'source_fbx': str(exports / 'deck-v1-skeletal.fbx'), 'destination': mesh})
    assert imported['skeleton'] == skeleton and imported['asset'] == mesh
    asset_before = digest(args.asset_dir + '/SK_Deck.uasset')
    skeleton_before = digest(args.asset_dir + '/SK_Deck_Skeleton.uasset')
    first = invoke('import_animation', dict(base, source_fbx=str(exports / 'deck-action.fbx')))
    before = digest(args.asset_dir + '/AN_Deck.uasset')
    invalid = invoke('reimport_animation', dict(base, source_fbx=str(exports / 'deck-action-v2.fbx'), bone='MissingBone'), False)
    assert digest(args.asset_dir + '/AN_Deck.uasset') == before
    second = invoke('reimport_animation', dict(base, source_fbx=str(exports / 'deck-action-v2.fbx')))
    assert first['asset'] == second['asset'] == animation
    assert first['skeleton'] == second['skeleton'] == skeleton
    assert first['skeletal_mesh'] == second['skeletal_mesh'] == mesh
    assert first['materials'] == second['materials']
    assert max(abs(a-b) for a,b in zip(first['sample']['rotation'], second['sample']['rotation'])) > 0.03
    assert asset_before == digest(args.asset_dir + '/SK_Deck.uasset')
    assert skeleton_before == digest(args.asset_dir + '/SK_Deck_Skeleton.uasset')
    report = {'status':'passed', 'records':records, 'mesh_sha256':asset_before, 'skeleton_sha256':skeleton_before}
except Exception as error:
    report = {'status':'failed', 'error':str(error), 'records':records}
args.report.parent.mkdir(parents=True, exist_ok=True)
args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'status':report['status'], 'report':str(args.report)}))
sys.exit(0 if report['status'] == 'passed' else 1)
