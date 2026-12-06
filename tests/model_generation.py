"""Network-free provider contract, recovery, download and AssetCustoms boundary checks."""
from pathlib import Path
import hashlib
import io
import json
import struct
import sys
import tempfile
from unittest.mock import patch, Mock

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root/'skills/unreal-model-generation/scripts'), str(root/'tools')]
import generate as g
import ue_asset_process as host


def fails(fn, *args):
    try:
        fn(*args)
    except (ValueError, FileExistsError, TimeoutError):
        return
    raise AssertionError('Expected refusal')


with tempfile.TemporaryDirectory() as work:
    base = Path(work)
    target = base/'job'
    def options(*args):
        return g.parse(['--output',str(target),*args])

    front = 'https://example.org/front.png'
    left = 'https://example.org/left.png'
    for model, bounds in g.MODELS.items():
        req = g.payload(options('--model',model,'--front',front,'--left',left))
        if model.startswith('hy'):
            assert req['face_count']==5000 and req['enable_pbr']
            assert req['multi_view_images']==[dict(view_type='left',view_image_url=left)]
        else:
            assert req['face_limit']==5000 and req['pbr'] and req['texture']
            assert req['inputs']==[{'front':front},{'left':left}]
        for n in (bounds[0]-1,bounds[1]+1):
            fails(g.payload,options('--model',model,'--prompt','stool','--faces',str(n)))
    fails(g.payload,options('--front','http://example.org/insecure'))
    fails(g.payload,options('--prompt','stool','--back',left))
    submit = options('--prompt','stool','--submit','--model','tripo-3d-3.1')
    with patch.dict(g.os.environ,{'TOKENHUB_API_KEY':''}), patch.object(g,'post') as api:
        assert g.run(options('--prompt','stool'))['status']=='planned'
        fails(g.run,submit)
        assert not target.exists() and not api.called

    url = 'https://example.cos.ap-guangzhou.tencentcos.cn/result.glb?signature=private'
    body = struct.pack('<4sII',b'glTF',2,16)+b'data'
    with patch.dict(g.os.environ,{'TOKENHUB_API_KEY':'test-secret'}), patch.object(g,'post') as api:
        api.side_effect = [dict(id='job_1',status='queued'),TimeoutError()]
        fails(g.run,submit)
        fails(g.run,submit)
        assert api.call_count==2
        api.side_effect = [dict(status='completed',output={'model_url':url},credits_consumed=25)]
        with patch.object(g.urllib.request,'build_opener') as build:
            build.return_value.open.return_value = io.BytesIO(body)
            receipt = g.run(options('--resume'))
            build.return_value.open.assert_called_once_with(url,timeout=90)
        assert api.call_args.args[:2]==('query',{'id':'job_1','model':'tripo-3d-3.1'})
        assert receipt['sha256']==hashlib.sha256(body).hexdigest() and receipt['credits']==25
        record = (target/'job.json').read_text()
        assert 'test-secret' not in record and 'signature' not in record
        fails(g.download,'https://example.org/result.glb',base/'outside')
        fails(g.download,'https://myqcloud.com.evil.org/result.glb',base/'outside')
        with patch.object(g.urllib.request,'build_opener') as build:
            build.return_value.open.return_value = io.BytesIO(b'bad')
            fails(g.download,url,base/'bad')
            assert not (base/'bad').exists()

    (base/'Content').mkdir()
    project = base/'Fixture.uproject'
    project.write_text('{}')
    manifest = base/'asset.json'
    files = {}
    for file in ('mesh.fbx','Normal.png','BaseColor.png','ORM.png'):
        (base/file).write_bytes(file.encode())
        files[file] = hashlib.sha256(file.encode()).hexdigest()
    manifest.write_text(json.dumps(dict(schema=1,layout='ORM',normal='DirectX',name='Box',triangles=12,files=files)))
    request = dict(_relay_action='assetcustoms-import',manifest=str(manifest),
                   manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),destination='/Game/Art/Box')
    config = base/'config.json'
    config.write_text(json.dumps(request))
    with patch.object(host.subprocess,'run') as launch:
        plan = host.execute(project,None,config)
        assert plan['status']=='planned' and len(plan['packages'])==5
        (base/'ORM.png').write_bytes(b'changed')
        fails(host.execute,project,None,config)
        config.write_text(json.dumps(dict(request,manifest_sha256='0'*64,apply=True)))
        fails(host.execute,project,None,config)
        assert not launch.called
    assert not list((base/'Content').iterdir())
print('MODEL_GENERATION_CONTRACT_OK')
