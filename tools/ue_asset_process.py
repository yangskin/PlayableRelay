"""Run one fixed editor asset operation from the project-bound MCP host."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from tempfile import NamedTemporaryFile
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_asset_contract import OPERATIONS, PACKAGE, validate


def digest(path):
    with path.open('rb') as stream:
        hasher = sha256()
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            hasher.update(data)
    return hasher.hexdigest()


def publish_record(path, value, *, exclusive=False):
    # Recovery must see a complete JSON record even if the host exits mid-write.
    with NamedTemporaryFile(dir=path.parent, delete=False) as stage:
        temporary = Path(stage.name)
    try:
        with temporary.open('w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        if not exclusive:
            os.replace(temporary, path)
        elif os.name == 'nt':
            # Windows rename fails if a writer in another session claimed the project.
            os.rename(temporary, path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def pending_write(pending):
    try:
        prior = json.loads(pending.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {'status':'failed','error':'asset_host_busy','retryable':True,
                'recovery':'The other write just released the project. Retry the same request.'}
    return {'status':'failed', 'error':'asset_recovery_required', 'priorRunId':prior['runId'],
            'message':'An asset write has not published its final receipt.',
            'recovery':'Wait for the active write. If it was interrupted, inspect project.recover_asset_operation with the prior run_id.'}


def missing_project_modules(log):
    if not log.is_file():
        return False
    with log.open(encoding='utf-8-sig', errors='replace') as stream:
        return any(('The game module ' in line and 'could not be found' in line) or
                   'The following modules are missing or built with a different engine version' in line
                   for line in stream)


def bundle_paths(destination):
    name = destination.rsplit('/', 1)[1]
    return {key: destination + '/' + stem for key, stem in {
        'mesh': 'SM_'+name, 'material': 'M_'+name, 'BaseColor': 'T_'+name+'_BaseColor',
        'Normal': 'T_'+name+'_Normal', 'ORM': 'T_'+name+'_ORM'}.items()}


def stage_bundle(request, directory):
    manifest = Path(request['manifest']).resolve(strict=True)
    if manifest.stat().st_size > 65536:
        raise ValueError('Oversized asset manifest.')
    raw = manifest.read_bytes()
    if sha256(raw).hexdigest() != request['manifest_sha256']:
        raise ValueError('Asset manifest digest changed.')
    data = json.loads(raw)
    if (not isinstance(data, dict) or data.get('schema') != 1 or data.get('layout') != 'ORM'
            or data.get('normal') != 'DirectX' or type(data.get('triangles')) is not int or data['triangles'] <= 0
            or data.get('name') != request['destination'].rsplit('/',1)[1]
            or not isinstance(data.get('files'), dict)
            or set(data['files']) != {'mesh.fbx','BaseColor.png','Normal.png','ORM.png'}):
        raise ValueError('Invalid AssetCustoms bundle or destination name.')
    paths = bundle_paths(request['destination'])
    for filename, expected in data['files'].items():
        src = manifest.parent / filename
        if src.resolve(strict=True) != src or not 0 < src.stat().st_size <= 512*1024*1024:
            raise ValueError('Unexpected asset input path or size.')
        target = directory / (paths[src.stem].rsplit('/',1)[1]+src.suffix)
        if request.get('apply'):
            shutil.copyfile(src, target)
        if digest(target if request.get('apply') else src) != expected:
            raise ValueError('Asset digest changed: '+filename)
    request.update(packages=paths, triangles=data['triangles'])


def original_packages(project, action, request):
    if action in ('snapshot-asset-state', 'assetcustoms-export'):
        return []
    names = [(request['destination'], '.uasset')]
    if action == 'assetcustoms-import':
        names = [(path, '.uasset') for path in bundle_paths(request['destination']).values()]
    if action == 'reimport-static-mesh':
        names.append((request['map'], '.umap'))
    if action == 'import-skeletal-mesh':
        names.append((request['destination']+'_Skeleton', '.uasset'))
    for name in ('skeleton','skeletal_mesh'):
        if name in request:
            names.append((request[name], '.uasset'))
    content = project.parent / 'Content'
    if content.resolve(strict=True) != content:
        raise ValueError('The project Content directory redirects asset writes.')
    files = set()
    for name, kind in names:
        if not isinstance(name, str) or not re.fullmatch(PACKAGE['pattern'], name):
            raise ValueError('Invalid package name in operation.')
        for suffix in (kind, '.uexp', '.ubulk', '.uptnl'):
            path = (content / (name.removeprefix('/Game/') + suffix))
            if path.resolve() != path:
                raise ValueError('A package path redirects asset writes.')
            files.add(path)
    return sorted(files)


def backup_packages(files, folder):
    originals = {}
    for index, path in enumerate(files):
        if path.exists():
            copy = folder / (str(index) + path.suffix)
            shutil.copyfile(path, copy)
            originals[path] = (copy, digest(copy))
        else:
            originals[path] = (None, None)
    (folder/'originals.json').write_text(json.dumps([
        {'path':str(path), 'backup':copy.name if copy else None, 'sha256':checksum}
        for path, (copy, checksum) in originals.items()], indent=2), encoding='utf-8')
    return originals


def restore_packages(originals):
    for path, (copy, checksum) in originals.items():
        if copy is None:
            path.unlink(missing_ok=True)
        elif not path.is_file() or digest(path) != checksum:
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
                stage = Path(temp.name)
            try:
                shutil.copyfile(copy, stage)
                if digest(stage) != checksum:
                    raise OSError('Recovery copy differs from original: ' + str(path))
                os.replace(stage, path)
            finally:
                stage.unlink(missing_ok=True)


def recover(project, base, request):
    run_id = request['run_id']
    pending = base / 'pending.json'
    if not pending.is_file():
        return {'status':'passed', 'state':'no_pending_write', 'runId':run_id}
    marker = json.loads(pending.read_text(encoding='utf-8'))
    if marker.get('runId') != run_id:
        return {'status':'failed','error':'asset_recovery_mismatch','priorRunId':marker.get('runId'),
                'recovery':'Inspect the pending run returned by the server.'}
    directory = base / run_id
    if directory.resolve() != directory or (directory/'original').resolve() != directory/'original':
        raise ValueError('Linked asset recovery state is unsupported.')
    saved = json.loads((directory/'request.json').read_text(encoding='utf-8'))
    entries = json.loads((directory/'original/originals.json').read_text(encoding='utf-8'))
    action = marker['action']
    if action not in OPERATIONS or action in ('snapshot-asset-state','recover-asset-operation'):
        raise ValueError('Unexpected pending operation.')
    expected = original_packages(project, action, saved)
    if len(expected) != len(entries):
        raise ValueError('Recovery inventory differs from the original request.')
    originals, changes = {}, []
    for i, (path, item) in enumerate(zip(expected, entries)):
        if item['path'] != str(path):
            raise ValueError('Unexpected recovery package.')
        checksum, copy = item['sha256'], None
        if checksum is not None:
            name = str(i) + path.suffix
            copy = directory / 'original' / name
            if item['backup'] != name or copy.is_symlink() or digest(copy) != checksum:
                raise ValueError('Recovery copy is missing or changed.')
        current = digest(path) if path.is_file() else None
        originals[path] = (copy, checksum)
        changes.append({'file':path.relative_to(project.parent).as_posix(),'original':checksum,'current':current})
    receipt = directory / 'receipt.json'
    prior = json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() else {}
    plan = 'retain_completed_write' if prior.get('status') == 'passed' else 'restore_original_packages'
    observed = sha256(json.dumps([run_id, plan, changes], sort_keys=True).encode()).hexdigest()
    result = {'status':'passed','runId':run_id,'plan':plan,'files':changes,'observed_sha256':observed}
    if request.get('mode', 'inspect') == 'apply':
        if request['observed_sha256'] != observed:
            return {'status':'failed','error':'asset_recovery_state_changed','runId':run_id,
                    'recovery':'Inspect again and review changed package hashes.'}
        if plan == 'restore_original_packages':
            restore_packages(originals)
        result['state'] = 'recovered'
        publish_record(directory/'recovery.json', result)
        pending.unlink()
    else:
        result['state'] = 'inspection'
    return result


def wait_live_write(pid, output):
    import _winapi
    handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, pid)
    try:
        deadline = time.monotonic() + 480
        while not output.exists():
            if _winapi.WaitForSingleObject(handle, 200) != _winapi.WAIT_TIMEOUT:
                raise RuntimeError('The bound editor exited before writing its asset receipt.')
            if time.monotonic() >= deadline:
                raise TimeoutError('The bound editor did not finish the queued import within eight minutes.')
    finally:
        _winapi.CloseHandle(handle)


def execute(project, editor, request_path, live=False):
    project = project.resolve(strict=True)
    request = json.loads(request_path.read_text(encoding='utf-8-sig'))
    action = request.pop('_relay_action')
    validate(action, request)
    request.pop('EngineRoot', None)
    _, _, _, filename, operation = OPERATIONS[action]
    run_id = uuid4().hex
    base = project.parent / 'Saved/PlayableRelay/AssetOperations'
    directory = base / run_id
    if directory.resolve() != directory:
        raise ValueError('A linked directory redirects the bound project asset evidence.')
    if action == 'recover-asset-operation':
        return recover(project, base, request)
    backend = Path(__file__).resolve().parents[1] / 'skills/unreal-asset-reimport/scripts' / filename
    pending = base / 'pending.json'
    writes = action not in ('snapshot-asset-state', 'assetcustoms-export')
    if writes and pending.exists():
        return pending_write(pending)
    directory.mkdir(parents=True)
    if action == 'assetcustoms-import':
        stage_bundle(request, directory)
        targets = original_packages(project, action, request)
        folder = targets[0].parent
        if any(p.exists() for p in targets) or (folder.exists() and any(folder.iterdir())):
            raise ValueError('AssetCustoms requires a new destination folder.')
        if not request.get('apply'):
            directory.rmdir()
            return dict(status='planned', packages=request['packages'], triangles=request['triangles'],
                        manifest_sha256=request['manifest_sha256'])
    request.update(operation=operation, run_id=run_id, output=str(directory/'editor-result.json'))
    config = directory / 'request.json'
    config.write_text(json.dumps(request, ensure_ascii=False), encoding='utf-8')
    environment = dict(os.environ, PLAYABLERELAY_ASSET_REQUEST=str(config))
    if action == 'snapshot-asset-state':
        environment['UNREAL_ASSET_SNAPSHOT_CONFIG'] = str(config)
    log = directory / 'editor.log'
    receipt = {'status':'failed', 'runId':run_id, 'action':action, 'project':str(project),
               'startedUtc':datetime.now(timezone.utc).isoformat(), 'log':str(log),
               'report':str(directory/'receipt.json')}
    backup = directory / 'original'
    backup.mkdir()
    originals = backup_packages(original_packages(project, action, request), backup)
    if writes:
        try:
            publish_record(pending, {'runId':run_id, 'action':action}, exclusive=True)
        except FileExistsError:
            return pending_write(pending)
    # This is a private worker of the project MCP server. It returns its receipt
    # over a file and must not claim another interactive editor's TCP endpoint.
    # The editor's quoted Python argument interprets backslash escapes in paths with spaces.
    command = [str(editor), str(project), '-ExecutePythonScript='+backend.as_posix(), '-abslog='+log.as_posix(),
               '-EnablePlugins=PythonScriptPlugin','-DisablePlugins=UEEditorMCP','-unattended','-nosplash','-nullrhi','-nosound',
               '-NoLiveCoding','-NoAnalytics']
    if live:
        client = Path(__file__).with_name('ue_mcp_client.py')
        command = [sys.executable, '-I', str(client), '--project', str(project), '--action',
                   'editor.run_asset_operation', '--arguments-json', json.dumps({'run_id': run_id})]
    else:
        if action in ('assetcustoms-import', 'assetcustoms-export'):
            # UE 5.9 requires a renderer for material compilation and texture evaluation.
            command.remove('-nullrhi')
            command.append('-RenderOffscreen')
        if action in ('snapshot-asset-state', 'assetcustoms-export'):
            command.append('-nowrite')
    try:
        if live and writes:
            endpoint = project.parent/'.playablerelay/mcp/editor-endpoint.json'
            pid = int(json.loads(endpoint.read_text('utf-8-sig'))['pid'])
        with log.open('ab') if live else open(os.devnull, 'wb') as console:
            child = subprocess.run(command, cwd=project.parent, env=environment, timeout=480,
                                   stdin=subprocess.DEVNULL, stdout=console, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        output = directory / 'editor-result.json'
        if live and writes and not child.returncode:
            wait_live_write(pid, output)
        result = json.loads(output.read_text(encoding='utf-8-sig')) if output.exists() else {}
        if child.returncode or result.get('status') != 'passed':
            code = result.get('error')
            receipt.update(error=code if isinstance(code, str) and code.isidentifier() else 'asset_editor_failed',
                           message=result.get('message') or code or f'Editor exited {child.returncode}. Inspect the editor log.',
                           recovery=result.get('recovery') or 'Review the selected saved assets, FBX and editor log before retrying.')
            if not result and missing_project_modules(log):
                receipt.update(error='project_build_required', message='UE could not load the compiled project modules.',
                               recovery='Call project.build for this same project and UE installation, then retry the asset action.')
        else:
            receipt.update(status='passed', result=result)
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
        receipt.update(error='asset_editor_failed', message=str(exc), recovery='Inspect the saved request and editor log.')
    if live and writes and receipt['status'] != 'passed':
        receipt.update(error='asset_recovery_required', backup=str(backup),
                       recovery='Inspect the live edit and its log. Close without saving the failed mesh and review recover_asset_operation.')
    elif receipt['status'] != 'passed':
        try:
            restore_packages(originals)
            receipt['originalPackagesRestored'] = bool(originals)
        except OSError as exc:
            receipt.update(error='asset_recovery_required', message=str(exc), backup=str(backup),
                           recovery='Use the recorded original hashes and copies before retrying this operation.')
    receipt['endedUtc'] = datetime.now(timezone.utc).isoformat()
    publish_record(directory/'receipt.json', receipt)
    if writes and receipt.get('error') != 'asset_recovery_required':
        pending.unlink()
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('project', 'request'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--editor', type=Path)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    try:
        result = execute(args.project, args.editor, args.request, args.live)
    except (KeyError, OSError, ValueError) as exc:
        result = {'status':'failed','error':'invalid_asset_request','message':str(exc),
                  'recovery':'Verify the action schema, project paths and available disk space.'}
    print(json.dumps(result, ensure_ascii=True))
    sys.exit(0 if result['status'] in ('passed','planned') else 1)
