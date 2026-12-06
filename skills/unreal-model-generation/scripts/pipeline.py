"""Prepare one source and plan or create its Unreal assets via project stdio."""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


async def deliver(opts, manifest):
    sys.path.insert(0, str(opts.project.parent/'.playablerelay/runtime/tools'))
    from ue_mcp_client import connect, call
    name = 'project.assetcustoms_import'
    params = dict(manifest=str(manifest),manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
                  destination=opts.destination)
    async with connect(opts.project) as session:
        schema = await call(session,'ue_actions_schema',dict(action_id=name))
        if not schema.get('success'):
            raise RuntimeError('Missing project.assetcustoms_import. Check the installed MCP runtime.')
        for apply in ([False,True] if opts.apply else [False]):
            result = await call(session,'ue_actions_run',dict(action_id=name,params=dict(params,apply=apply)))
            receipt = result.get('receipt',result)
            print(json.dumps(receipt),flush=True)
            if not result.get('success') or receipt.get('status') != ('passed' if apply else 'planned'):
                raise RuntimeError('AssetCustoms stopped. Inspect the receipt before retrying.')
            if not apply and (receipt['manifest_sha256'] != params['manifest_sha256'] or
                              receipt['packages']['mesh'] != opts.destination+'/SM_'+opts.destination.split('/')[-1]):
                raise RuntimeError('Unexpected plan. Review the target and source digest.')


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('--project',type=Path,required=True)
    p.add_argument('--blender',type=Path,required=True)
    p.add_argument('--destination',required=True)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--source',type=Path)
    p.add_argument('--textures',type=Path)
    p.add_argument('--normal',choices=('directx','opengl'),default='opengl')
    p.add_argument('--scale',type=float,default=1)
    p.add_argument('--max-faces',type=int)
    p.add_argument('--apply',action='store_true')
    p.add_argument('cloud',nargs=argparse.REMAINDER)
    opts = p.parse_args()
    opts.project = opts.project.resolve(strict=True)
    if opts.project.suffix.lower() != '.uproject' or not (opts.project.parent/'.playablerelay/mcp/stdio.json').is_file():
        p.error('Select an initialized project.')
    if not opts.blender.is_file() or not re.fullmatch('/Game/(?:[A-Za-z0-9_]+/)*[A-Za-z][A-Za-z0-9_]{0,47}',opts.destination):
        p.error('Check the Blender executable and destination folder.')
    work = opts.work.resolve()
    bundle = work/'bundle'
    if bundle.exists():
        p.error('Bundle exists. Use the saved manifest with the bound import action.')
    if opts.source:
        if opts.cloud:
            p.error('Select local source or cloud generation.')
        source = opts.source.resolve(strict=True)
    else:
        if not opts.cloud or opts.cloud[0] != '--' or any(arg.startswith('--out') for arg in opts.cloud):
            p.error('Pass generation options after --. The job directory is managed by --work.')
        source = work/'job/model.glb'
        subprocess.run([sys.executable,'-B',str(HERE/'generate.py'),*opts.cloud[1:],
                        '--output',str(source.parent)],check=True)
        if not {'--submit','--resume'}.intersection(opts.cloud):
            return
        source = source.resolve(strict=True)
    os.environ.pop('TOKENHUB_API_KEY',None)
    command = [str(opts.blender.resolve()),'--background','--factory-startup','--disable-autoexec',
               '--python-exit-code','1','--python',str(HERE/'prepare.py'),'--','--source',str(source),
               '--output',str(bundle),'--name',opts.destination.split('/')[-1],
               '--scale',str(opts.scale),'--normal',opts.normal]
    if opts.textures:
        command.extend(['--textures',str(opts.textures.resolve(strict=True))])
    if opts.max_faces is not None:
        command.extend(['--max-faces',str(opts.max_faces)])
    subprocess.run(command,check=True)
    asyncio.run(deliver(opts,bundle/'asset.json'))


if __name__=='__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(f'Source processing stopped with exit code {error.returncode}. Inspect existing job and bundle files.')
