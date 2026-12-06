"""Exercise AssetCustoms through a disposable, initialized UE 5.9 project's stdio session."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import sys


async def check(project, manifest, output, preview, export_only):
    sys.path.insert(0, str(project.parent/'.playablerelay/runtime/tools'))
    from ue_mcp_client import connect, call
    output.mkdir(parents=True, exist_ok=False)
    async with connect(project) as session:
        async def run(name, args, label, success=True):
            schema = await call(session, 'ue_actions_schema', {'action_id':name})
            assert schema.get('success'), schema
            result = await call(session, 'ue_actions_run', {'action_id':name,'params':args})
            # Shutdown acknowledgement can precede editor exit. Only retry the read-only plan.
            if label == 'plan' and not args.get('apply'):
                for attempt in range(12):
                    if result.get('error') != 'editor_session_active':
                        break
                    (output/f'waiting-{attempt}.json').write_text(json.dumps(result), encoding='utf-8')
                    await asyncio.sleep(5)
                    result = await call(session, 'ue_actions_run', {'action_id':name,'params':args})
            (output/(label+'.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
            assert result.get('success') is success, result.get('message') or result.get('error') or result
            return result.get('receipt',result)

        raw = manifest.read_bytes()
        data = json.loads(raw)
        name = data['name']
        dest = '/Game/AssetCustomsQA/'+name
        mesh = dest+'/SM_'+name
        if not export_only:
            args = dict(manifest=str(manifest), manifest_sha256=sha256(raw).hexdigest(), destination=dest)
            action = 'project.assetcustoms_import'
            plan = await run(action,args,'plan')
            assert plan['status']=='planned' and plan['packages']['mesh']==mesh
            assert not (project.parent/'Content/AssetCustomsQA'/name).exists()
            receipt = await run(action,dict(args,apply=True),'import')
            assert receipt['result']['triangles']==data['triangles']
            assert plan['packages']==receipt['result']['packages']
            for package in plan['packages'].values():
                assert (project.parent/'Content'/(package[6:]+'.uasset')).is_file()
            refused = await run(action,dict(args,apply=True),'duplicate',False)
            assert 'new destination' in refused['message']
        exported = await run('project.assetcustoms_export',dict(asset=mesh),'export')
        files = exported['result']['files']
        assert len(files)==4 and len(exported['result']['slots'])==1, exported['result']
        assert exported['result']['slots'][0]['material'].split('.')[0] == dest+'/M_'+name
        for entry in files:
            path = Path(entry['path'])
            assert sha256(path.read_bytes()).hexdigest()==entry['sha256']
            if path.suffix == '.fbx':
                assert path.read_bytes().startswith(b'Kaydara FBX Binary')
        if preview:
            opened = await run('project.open_editor',{'Mode':'offscreen'},'open')
            try:
                # On a cold remote editor even the second draw can still be gray.
                # Keep the session alive and retain each frame for visual review.
                for label in ('warmup', 'second', 'third', 'fourth', 'preview'):
                    if label != 'warmup':
                        await asyncio.sleep(5)
                    image = output/(label+'.png')
                    await run('editor.render_asset_preview',dict(asset_path=mesh,size=512,output_file=str(image)),label)
                    assert image.read_bytes().startswith(b'\x89PNG')
            finally:
                if opened['status']=='started':
                    await run('editor.request_shutdown',dict(expected_pid=opened['pid'],force=False),'close')
    print('ASSETCUSTOMS_MCP_OK', name, data['triangles'], output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('project','manifest','output'):
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--export-only',action='store_true')
    args = parser.parse_args()
    asyncio.run(check(args.project.resolve(),args.manifest.resolve(),args.output.resolve(),args.preview,args.export_only))
