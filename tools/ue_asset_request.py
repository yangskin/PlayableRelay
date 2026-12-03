"""Dispatch one named asset request through the project's UEEditorMCP server."""
import argparse
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import os
import shutil
import struct
import sys
import tempfile
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_mcp_client import call, connect
from project_mcp_session import extended_path


ACTIONS = {
    'import-mesh': ('editor.import_static_mesh', ('input', 'destination', 'name', 'replace')),
    'render-asset-preview': ('editor.render_asset_preview', ('asset', 'size', 'output')),
    'set-asset-thumbnail': ('editor.set_asset_thumbnail', ('asset', 'input')),
    'export-asset-thumbnail': ('editor.export_asset_thumbnail', ('asset', 'output')),
}


def save_new(source, output):
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        partial = Path(tmp.name)
    try:
        shutil.copyfile(source, partial)
        if os.name == 'nt':
            partial.rename(output)
        else:
            os.link(partial, output)
    finally:
        partial.unlink(missing_ok=True)


async def execute(opts):
    project = Path(opts.project).resolve(strict=True)
    request = extended_path(opts.args_file).resolve(strict=True)
    run_id = uuid4().hex
    run = extended_path(opts.report_dir or project.parent / 'Saved/PlayableRelay/AssetVisuals') / run_id
    run.mkdir(parents=True)
    operation, fields = ACTIONS[opts.action]
    receipt = run / 'receipt.json'
    record = {'schema':2, 'status':'failed', 'provider':'ue-editor-mcp', 'action':opts.action,
              'mcpAction':operation, 'runId':run_id, 'report':str(receipt),
              'startedUtc':datetime.now(timezone.utc).isoformat()}
    try:
        user_args = json.loads(request.read_text(encoding='utf-8-sig'))
        if not isinstance(user_args, dict) or user_args.keys() - set(fields):
            raise ValueError('Expected a JSON object with fields for the selected asset action.')
        params = {'_evidence_id':run_id}
        if opts.action == 'import-mesh':
            params['operation_id'] = run_id
        export = None
        for key in fields:
            if key == 'output':
                if key in user_args:
                    export = (request.parent / user_args[key]).resolve()
                    if export.exists() or export.suffix.lower() != '.png' or not export.parent.is_dir():
                        raise ValueError('output must be a new .png in an existing directory.')
                params['output_file'] = str(run / 'image.png')
            elif key == 'input':
                params['input_file'] = str((request.parent / user_args[key]).resolve(strict=True))
            elif key == 'replace':
                if type(user_args.get(key,False)) is not bool:
                    raise ValueError('replace must be boolean.')
                params[key] = user_args.get(key,False)
            elif key == 'size':
                size = user_args.get(key,256)
                if type(size) is not int or not 16 <= size <= 2048:
                    raise ValueError('size must be an integer between 16 and 2048.')
                params[key] = size
            else:
                if not isinstance(user_args.get(key),str) or not user_args[key].strip():
                    raise ValueError('Missing string field: ' + key)
                params['asset_path' if key == 'asset' else key] = user_args[key]
        async with connect(project) as session:
            result = await call(session, 'ue_actions_run', {'action_id':operation, 'params':params})
            if result.get('success') and result.get('status') == 'pending' and opts.action == 'import-mesh':
                operation_id = result.get('operation_id')
                if not isinstance(operation_id, str) or operation_id.lower() != run_id:
                    raise ValueError('UEEditorMCP returned a different import operation ID.')
                record['operationId'] = operation_id
                deadline = asyncio.get_running_loop().time() + 300
                while result.get('success') and result.get('status') == 'pending':
                    if asyncio.get_running_loop().time() >= deadline:
                        raise TimeoutError('Import still pending. Query editor.get_asset_import_status using the recorded operationId.')
                    await asyncio.sleep(0.5)
                    result = await call(session,'ue_actions_run',{'action_id':'editor.get_asset_import_status',
                                                                 'params':{'operation_id':operation_id}})
            record['editorResult'] = result
            completed = result.get('success') and result.get('status') != 'failed'
            if not completed:
                record.update(error=result.get('error_type') or result.get('error','mcp_action_failed'),
                              message=result.get('error'), recovery=result.get('recovery','Check the action schema and the target project.'))
            logs = await call(session, 'ue_actions_run',
                              {'action_id':'editor.get_logs','params':{'count':200,'category':'LogMCP'}})
            lines = [line for line in logs.get('lines',[]) if 'UE_EVIDENCE ' + run_id + ' ' in line.get('message','')]
            if lines:
                log = run / 'editor-log.json'
                log.write_text(json.dumps(lines,ensure_ascii=False,indent=2),encoding='utf-8')
                record.update(editorLog=str(log),logSha256=sha256(log.read_bytes()).hexdigest())
            if completed:
                markers = [line['message'] for line in lines]
                submitted = any(' begin ' in m for m in markers) and any(' end ' in m for m in markers)
                finished = not record.get('operationId') or any(' terminal ' in m and ' completed ' in m for m in markers)
                if not submitted or not finished:
                    record.update(error='evidence_log_incomplete',recovery='Check editor.get_logs for this run before retrying a write.')
                else:
                    if 'output_file' in params:
                        img = Path(params['output_file'])
                        data = img.read_bytes()
                        if len(data) < 24 or data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
                            raise ValueError('UEEditorMCP returned an invalid PNG.')
                        width,height = struct.unpack('>II',data[16:24])
                        if (width,height) != (result.get('width'),result.get('height')):
                            raise ValueError('UEEditorMCP image dimensions disagree with the PNG.')
                        record.update(image=str(img),imageSha256=sha256(data).hexdigest(),width=width,height=height)
                        if export:
                            save_new(img,export)
                            record['export'] = str(export)
                    record['status'] = 'passed'
    except Exception as exc:
        while getattr(exc,'exceptions',None):
            exc = exc.exceptions[0]
        record.update(error='visual_request_failed',message=str(exc),
                      recovery='Check the request and the configured project editor. Read existing outputs before repeating a write.')
    record['endedUtc'] = datetime.now(timezone.utc).isoformat()
    receipt.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=sorted(ACTIONS))
    parser.add_argument('--project',required=True)
    parser.add_argument('--args-file',required=True)
    parser.add_argument('--report-dir',type=Path)
    try:
        result = asyncio.run(execute(parser.parse_args()))
    except (OSError, ValueError) as error:
        result = {'status':'failed','error':'visual_request_failed','message':str(error),
                  'recovery':'Check the descriptor, request and writable output directory.'}
    print(json.dumps(result,ensure_ascii=True))
    sys.exit(0 if result['status'] == 'passed' else 1)
