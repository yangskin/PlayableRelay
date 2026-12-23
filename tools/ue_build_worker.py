"""Single-flight project builds. The desktop owns the worker, the project owns the receipt."""
import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import uuid4

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import ue_project_state as state


def key(token):
    if not isinstance(token, str) or not re.fullmatch('[a-f0-9]{32}', token):
        raise ValueError('Invalid operation ID')
    return 'builds/' + token


def store(project, record):
    (state.directory(project) / 'builds').mkdir(parents=True, exist_ok=True)
    state.save(project, key(record['id']), **{k:v for k,v in record.items() if k!='project'})


def stage(project, phase, **fields):
    active = state.read(project, 'operation')
    if active.get('kind') != 'build' or active.get('ended') or active.get('host') != os.getpid():
        return
    row = state.read(project, key(active['id']))
    now = time.time()
    if not row:
        row = dict(active, stages=[], outcome='running')
    if row['stages']:
        row['stages'][-1]['seconds'] = round(now-row['stages'][-1]['at'], 3)
    if phase != 'finished':
        row['stages'].append(dict(phase=phase, at=now))
    row.update(fields, phase=phase, host=os.getpid())
    if 'ubtSeconds' in fields:
        row.setdefault('attempts',[]).append(dict(seconds=fields['ubtSeconds'],exitCode=fields['exitCode']))
        row['ubtSeconds'] = round(sum(item['seconds'] for item in row['attempts']),3)
        row['ubtCount'] = len(row['attempts'])
    store(project, row)


def start(project, token, params):
    expected = os.environ.get('RELAY_BUILD_OPERATION')
    if expected:
        request = state.read(project, key(token))
        if (request.get('phase') != 'queued' or time.time()-request['started'] > 90
                or request['params'] != params or expected != token):
            raise RuntimeError('Stale or mismatched build request')
    stage(project, 'inspect', params=params, outcome='running')
    state.save(project, 'latest-build', id=token)


def finish(project, op):
    if op.get('kind') == 'build' and re.fullmatch('[a-f0-9]{32}',op['id']):
        stage(project, 'finished', **{k:v for k,v in op.items() if k not in ('phase','host','started')})


def latest(project):
    token = state.read(project, 'latest-build').get('id')
    return state.read(project, key(token)) if token else {}


def pending(project):
    row = latest(project)
    return row if row.get('phase') == 'queued' and time.time()-row['started'] <= 90 else {}


def editor_timing(project, pid, restore_start, start_ticks=None):
    """Best effort only. Never delay, retry or fail a build to obtain metrics."""
    result = {}
    try:
        if start_ticks:
            launched = int(start_ticks)/10_000_000 - 62135596800
            if restore_start <= launched <= time.time():
                result['processStartSeconds'] = round(launched-restore_start,3)
        # Read a bounded prefix of this launch's project log. Other PIDs,
        # rotated logs and unrecognized timestamp formats provide no evidence.
        log = project.parent/'Saved/Logs'/(project.stem+'.log')
        if log.resolve() != log or not log.is_file():
            return result
        with log.open('rb') as stream:
            lines = stream.read(3*1024*1024).decode('utf-8-sig','replace')
        if not re.search(r'WorkingDirectory[/\\]'+str(int(pid))+r'[/\\]',lines):
            return result
        warning = None
        end = time.time()
        for line in lines.splitlines():
            if not line.startswith('[') or not any(k in line for k in (
                    'Current driver is denylisted.', 'Message dialog closed,', 'warning dialog will not be shown',
                    'Server started on an assigned port', 'Engine is initialized.', 'Cmd: MAP LOAD FILE=')):
                continue
            try:
                at = datetime.strptime(line[1:24],'%Y.%m.%d-%H.%M.%S:%f').replace(tzinfo=timezone.utc).timestamp()
            except ValueError:
                continue
            if not restore_start <= at <= end:
                continue
            if 'Current driver is denylisted.' in line:
                warning = at
            elif 'warning dialog will not be shown' in line:
                warning = None
            elif 'Message dialog closed,' in line and warning is not None:
                result['driverDialogEstimateSeconds'] = round(at-warning,3)
                warning = None
            elif 'Server started on an assigned port' in line:
                result.setdefault('listenerAtSeconds',round(at-restore_start,3))
            elif 'Engine is initialized.' in line:
                result.setdefault('engineInitializedAtSeconds',round(at-restore_start,3))
            elif 'Cmd: MAP LOAD FILE=' in line:
                result['mapLoadAtSeconds'] = round(at-restore_start,3)
                break
    except (OSError, ValueError, TypeError, OverflowError, RuntimeError):
        pass
    return result


def query(project, token=None, wait=0, details=False):
    if type(details) is not bool:
        return state.blocked('invalid_details','Use a boolean for details.')
    if type(wait) is not int or not 0 <= wait <= 55:
        return state.blocked('invalid_wait', 'Wait 0–55 seconds.')
    token = token or state.read(project, 'latest-build').get('id')
    if not token:
        return state.blocked('operation_not_found', 'No project build receipt yet.')
    deadline = time.monotonic() + wait
    while True:
        row = state.read(project, key(token))
        if not row:
            return state.lookup(project, token)
        if row.get('ended'):
            break
        if row.get('phase') == 'queued':
            lost = time.time()-row['started'] > 90
        else:
            active = state.inspect_operation(project)
            lost = active.get('id') != token or active.get('state') != 'active'
        if lost:
            row = state.read(project, key(token))
            if not row.get('ended'):
                row.update(outcome='unknown', recovery='Inspect processes and the original log. Do not resubmit.')
            break
        if time.monotonic() >= deadline:
            break
        time.sleep(min(.5, max(0, deadline-time.monotonic())))
    row['seconds'] = round((row.get('ended') or time.time())-row['started'],1)
    compact = {k:row[k] for k in ('id','kind','phase','outcome','seconds','reason','diagnosis','recovery',
               'build','pid','loaded','reused','log','clangd','index','ubtSeconds','ubtCount','mode') if k in row}
    if details:
        compact['stages'] = [{k:s[k] for k in ('phase','seconds') if k in s} for s in row.get('stages',[])]
        if 'editorTiming' in row:
            compact['editorTiming'] = row['editorTiming']
    elif 'clangd' in compact:
        if compact['clangd'].get('status')=='off':
            compact.pop('clangd')
        else:
            compact['clangd'] = {k:v for k,v in compact['clangd'].items() if k!='timing'}
    return dict(success=True, operation=compact)


@contextmanager
def lease(project):
    import msvcrt
    state.directory(project).mkdir(parents=True, exist_ok=True)
    with (state.directory(project) / 'operation.lock').open('a+b') as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise BlockingIOError('Bound operation busy. Inspect project.development_status.') from exc
        yield


def launch(project, token, digest):
    root = project.parent / '.playablerelay/runtime'
    manifest = json.loads((root/'release-manifest.json').read_text('utf-8-sig'))
    for name in ('tools/ue_build_worker.py','tools/ue_mcp_client.py','tools/project_mcp_session.py','tools/ue_project_state.py'):
        if sha256((root/name).read_bytes()).hexdigest() != manifest['files'].get(name):
            raise ValueError('Installed build worker differs from its manifest: '+name)
    args = subprocess.list2cmdline(['-I', str(root/'tools/ue_build_worker.py'), str(project), token, digest])
    shell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    subprocess.run([str(shell), '-NoProfile','-NonInteractive','-STA','-Command',
                    "$ErrorActionPreference='Stop'; $h=0; $s=New-Object -ComObject Shell.Application; "
                    "$d=$s.Windows().FindWindowSW(0,0,8,[ref]$h,1); "
                    "$d.Document.Application.ShellExecute($env:RELAY_EXE,$env:RELAY_ARGS,$env:RELAY_CWD,'open',0)"],
                   env=dict(os.environ,RELAY_EXE=sys.executable,RELAY_ARGS=args,RELAY_CWD=str(project.parent)),
                   check=True, capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)


def checksum(params):
    return sha256(json.dumps(params,sort_keys=True).encode()).hexdigest()


def existing(row, params):
    if row.get('params') != params:
        return state.blocked('project_busy','Inspect this build first.',operationId=row['id'])
    return dict(success=True, operationId=row['id'], outcome=row['outcome'], joined=True)


def submit(project, params):
    token = uuid4().hex
    try:
        with lease(project):
            queued = pending(project)
            if queued:
                return existing(queued, params)
            now = time.time()
            row = dict(id=token,kind='build',params=params,phase='queued',started=now,
                       stages=[dict(phase='queued',at=now)],outcome='queued')
            store(project,row)
            state.save(project,'latest-build',id=token)
    except BlockingIOError:
        row = latest(project)
        active = state.read(project,'operation')
        if row and not row.get('ended') and (row['id']==active.get('id') or pending(project)):
            return existing(row,params)
        return state.blocked('project_busy','Inspect project.development_status.')
    try:
        launch(project,token,checksum(params))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return state.blocked('dispatch_unconfirmed','Query this ID before any further action.',
                             operationId=token,detail=str(exc)[:160])
    return dict(success=True,operationId=token,outcome='queued')


async def run(project, token, digest):
    from ue_mcp_client import call, open_session
    row = state.read(project,key(token))
    if row.get('phase')!='queued' or checksum(row['params'])!=digest:
        raise ValueError('Invalid build request')
    env = dict(UE_MCP_PROJECT=str(project),RELAY_BUILD_OPERATION=token)
    async with open_session(project,'ue-editor-mcp',environment=env,timeout_seconds=7200) as session:
        result = await call(session,'ue_actions_run',dict(action_id='project.build',params=row['params']))
        if not result.get('success') and state.read(project,key(token)).get('phase')=='queued':
            raise RuntimeError(str(result.get('error','build rejected'))[:100])


if __name__ == '__main__':
    descriptor = Path(sys.argv[1]).resolve(strict=True)
    job = sys.argv[2]
    try:
        asyncio.run(run(descriptor,job,sys.argv[3]))
    except Exception as error:
        with lease(descriptor):
            record = state.read(descriptor,key(job))
            if record.get('phase')=='queued':
                record.update(phase='finished',ended=time.time(),outcome='unknown',
                              reason=type(error).__name__,recovery='Inspect project MCP and process state before retrying.')
                store(descriptor,record)
        raise
