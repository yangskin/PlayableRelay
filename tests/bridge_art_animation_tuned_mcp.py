"""Verify saved creator-tuned bridge assets via project-bound MCP actions in an isolated copy."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--project', type=Path, required=True)
parser.add_argument('--package', type=Path, required=True)
parser.add_argument('--engine', required=True)
parser.add_argument('--report', type=Path, required=True)
parser.add_argument('--source-fbx', type=Path, help='Replacement FBX; select the other version for a repeated run.')
args = parser.parse_args()
repo = Path(__file__).resolve().parents[1]
source = (args.source_fbx or repo / 'examples/drawbridge/Art/Exports/deck-action.fbx').resolve(strict=True)
if args.report.exists():
    parser.error('--report must name a new file so earlier evidence is preserved')
client = args.package / 'tools/ue_mcp_client.py'
mesh, skeleton, animation = ('/Game/Bridge/Art/SK_Deck', '/Game/Bridge/Art/SK_Deck_Skeleton', '/Game/Bridge/Art/AN_Deck')
map_path = '/Game/Maps/RelayStart'
files = ['Bridge/Art/SK_Deck.uasset', 'Bridge/Art/SK_Deck_Skeleton.uasset', 'Maps/RelayStart.umap']
records = []

def invoke(action, values):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', suffix='.json', delete=False) as stream:
        json.dump(dict(values, EngineRoot=args.engine), stream)
        request = Path(stream.name)
    try:
        process = subprocess.run([sys.executable, '-I', str(client), '--project', str(args.project), '--action',
                                  'project.' + action, '--args-file', str(request)], capture_output=True,
                                 text=True, encoding='utf-8', errors='replace', timeout=900)
        response = json.loads(process.stdout.strip().splitlines()[-1])
    finally:
        request.unlink(missing_ok=True)
    records.append({'action': action, 'response': response})
    if not response.get('success'):
        raise RuntimeError(json.dumps(response, ensure_ascii=False))
    return response['receipt']['result']

def hashes():
    return {name: hashlib.sha256((args.project.parent / 'Content' / name).read_bytes()).hexdigest() for name in files}

def animation_digest():
    path = args.project.parent / 'Content/Bridge/Art/AN_Deck.uasset'
    return hashlib.sha256(path.read_bytes()).hexdigest()

def snapshot():
    return invoke('snapshot_asset_state', {'map':map_path, 'assets':[mesh, skeleton, animation],
                  'animation_samples':[{'asset':animation, 'bone':'Hinge', 'time':0.5}]})

try:
    baseline = hashes()
    before = snapshot()
    imported = invoke('reimport_animation', {'destination':animation, 'skeleton':skeleton, 'skeletal_mesh':mesh,
                      'source_fbx':str(source), 'bone':'Hinge', 'sample_time':0.5})
    after = snapshot()
    assert hashes() == baseline
    before_mesh = next(item for item in before['assets'] if item['requested'] == mesh)
    after_mesh = next(item for item in after['assets'] if item['requested'] == mesh)
    assert before_mesh['materials'] == after_mesh['materials']
    assert [value.split('.')[0] if value else None for value in before_mesh['materials']] == imported['materials']
    assert any('M_DeckWood' in (name or '') for name in before_mesh['materials'])
    assert any('M_DeckIron' in (name or '') for name in before_mesh['materials'])
    assert imported['asset'] == animation and imported['skeleton'] == skeleton and imported['skeletal_mesh'] == mesh
    before_anim = next(item for item in before['assets'] if item['requested'] == animation)
    after_anim = next(item for item in after['assets'] if item['requested'] == animation)
    assert before_anim['skeleton'].split('.')[0] == after_anim['skeleton'].split('.')[0] == skeleton
    assert max(abs(a-b) for a,b in zip(before_anim['samples'][0]['rotation'], after_anim['samples'][0]['rotation'])) > 0.03
    result = {'status':'passed', 'baseline_hashes':baseline, 'post_animation_sha256':animation_digest(), 'records':records}
except Exception as exc:
    result = {'status':'failed', 'error':str(exc), 'records':records}
args.report.parent.mkdir(parents=True, exist_ok=True)
args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'status':result['status'],'report':str(args.report)}))
sys.exit(0 if result['status'] == 'passed' else 1)
