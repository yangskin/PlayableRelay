"""Per-project build and play receipts. No model, daemon or Git dependency."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from uuid import uuid4
from xml.etree import ElementTree


def directory(project):
    return project.parent / 'Saved/PlayableRelay/Development'


def read(project, key):
    try:
        row = json.loads((directory(project) / (key + '.json')).read_text('utf8'))
        return row if row.get('project') == str(project) else {}
    except FileNotFoundError:
        return {}


def save(project, key, **row):
    root = directory(project)
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / (uuid4().hex + '.tmp')
    tmp.write_text(json.dumps(dict(row, project=str(project)), ensure_ascii=True), 'utf8')
    os.replace(tmp, root / (key + '.json'))


@contextmanager
def operation(project, kind, token):
    """OS releases the lease after a crash. Keep the last unfinished phase for inspection."""
    import msvcrt
    directory(project).mkdir(parents=True, exist_ok=True)
    with (directory(project) / 'operation.lock').open('a+b') as lease:
        lease.seek(0)
        try:
            msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError('Bound operation busy. Inspect project.development_status.') from exc
        fields = dict(id=token, kind=kind, host=os.getpid(), started=time.time())
        save(project, 'operation', phase=kind, **fields)
        try:
            yield
        except BaseException:
            save(project, 'operation', phase='interrupted', ended=time.time(), **fields)
            raise
        else:
            save(project, 'operation', phase='finished', ended=time.time(), **fields)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def default_ubt_config(path):
    # UE 5.9 creates an empty configuration on first invocation. It supplies no
    # overrides. Treat malformed, populated and foreign XML as ordinary inputs.
    try:
        root = ElementTree.parse(path).getroot()
    except ElementTree.ParseError:
        return False
    return (root.tag == '{https://www.unrealengine.com/BuildConfiguration}Configuration'
            and not root.attrib and not len(root) and not (root.text or '').strip())


def fingerprint(project, assets=False, *, inventory=None):
    """Include new untracked source. Ignore generated output and other projects."""
    root = project.parent
    plugins = root / 'Plugins'
    descriptors = sorted(plugins.rglob('*.uplugin'))
    paths = [project, *descriptors]
    bases = [root, *(p.parent for p in descriptors)]
    for base in bases:
        for sub in (('Content', 'Config') if assets else ('Source', 'Shaders')):
            for item in (base / sub).rglob('*'):
                if item.is_file():
                    paths.append(item)
    if not assets:
        config = root / 'Saved/UnrealBuildTool/BuildConfiguration.xml'
        if config.is_file() and not default_ubt_config(config):
            paths.append(config)
        engine = root / 'Config/DefaultEngine.ini'
        if engine.is_file():
            paths.append(engine)
    h = hashlib.sha256()
    for item in sorted(set(paths)):
        h.update(item.relative_to(root).as_posix().encode())
        h.update(b'\0')
        # Bound I/O for large content trees. Package save/replacement changes its stamp.
        if assets and item.suffix.lower() in ('.umap', '.uasset', '.ubulk', '.uexp'):
            st = item.stat()
            value = f'{st.st_size}:{st.st_mtime_ns}:{st.st_ino}'
        else:
            value = digest(item)
        if inventory is not None:
            inventory[item.relative_to(root).as_posix()] = value
        h.update(value.encode() + b'\0')
    return h.hexdigest()


def modules(project):
    root = project.parent
    result = {}
    for folder in [root, *(x.parent for x in (root / 'Plugins').rglob('*.uplugin'))]:
        manifest = folder / 'Binaries/Win64/UnrealEditor.modules'
        if manifest.is_file():
            entries = json.loads(manifest.read_text('utf-8-sig'))['Modules']
            for name, dll in entries.items():
                if Path(dll).name != dll:
                    raise ValueError('Unexpected module path')
                path = manifest.parent / dll
                if path.is_file():
                    result[str(path.relative_to(root))] = digest(path)
    return result


def processes(project):
    # No user values interpolated into the script. Compare the complete quoted argument.
    script = r"""
    $ErrorActionPreference='Stop'
    [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
    $file=$env:RELAY_BOUND_PROJECT
    $arg='(?:^|\s)"?(?:-Project="?)?' + [Regex]::Escape($file) + '"?(?=\s|$)'
    $rows=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='dotnet.exe' OR Name='UnrealBuildTool.exe'" |
      Where-Object { $_.CommandLine -and $_.CommandLine.Replace('/','\') -match $arg -and
        ($_.Name -ne 'dotnet.exe' -or $_.CommandLine -match 'UnrealBuildTool') } |
      ForEach-Object {
        $p=Get-Process -Id $_.ProcessId
        $loaded=@($p.Modules | Where-Object {$_.ModuleName -like 'UnrealEditor-*.dll'} | ForEach-Object {$_.FileName})
        $role = if ($_.Name -match 'dotnet|UnrealBuildTool') {'build'} elseif ($_.CommandLine -match '(?:^|\s)-game(?:\s|$)') {'game'} elseif ($_.Name -match '-Cmd' -or $_.CommandLine -match '(?:^|\s)-run=') {'commandlet'} else {'editor'}
        [ordered]@{pid=$p.Id;start=$p.StartTime.ToUniversalTime().Ticks.ToString();exe=$p.Path;role=$role;
            offscreen=[bool]($_.CommandLine -match '(?:^|\s)-RenderOffscreen(?:\s|$)');loaded=$loaded}
      })
    ConvertTo-Json -InputObject $rows -Compress -Depth 4
    """
    if os.name != 'nt':
        return []
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    proc = subprocess.run([str(shell), '-NoProfile', '-NonInteractive', '-Command', script],
                          env=dict(os.environ, RELAY_BOUND_PROJECT=str(project)), capture_output=True,
                          encoding='utf8', timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        raise RuntimeError('Cannot establish project process ownership. Inspect the editor and UBT.')
    return json.loads(proc.stdout)


def owner(process):
    return {key: process[key] for key in ('pid', 'start', 'exe', 'offscreen')}


def current(project, pid=None, running=None):
    built = read(project, 'build')
    if not built:
        return 'no_build_receipt'
    if built['source'] != fingerprint(project):
        return 'source_changed'
    files = modules(project)
    if not files or files != built['modules']:
        return 'modules_changed_or_unknown'
    if pid is not None:
        rows = processes(project) if running is None else running
        if len(rows) != 1 or rows[0]['pid'] != pid:
            return 'editor_unconfirmed'
        row = rows[0]
        if int(row['start']) < built['completedTicks']:
            return 'editor_predates_build'
        expected = {project.parent / path for path in files if Path(path).parts[0] == 'Binaries'}
        if not expected:
            expected = {project.parent / path for path in files if 'UEEditorMCP' in path}
        loaded = {Path(name) for name in row['loaded']}
        if not expected or not expected.issubset(loaded) or any('patch_' in p.name.lower() for p in loaded):
            return 'loaded_modules_unconfirmed'
        if built.get('engine') and Path(row['exe']) != Path(built['engine']) / 'Engine/Binaries/Win64/UnrealEditor.exe':
            return 'engine_mismatch'
    return 'current'


def diagnose(log):
    """Keep independent compiler and linker failures, not UBT's repeated summaries."""
    errors, seen = [], set()
    exits = {}
    result = None
    for raw in log.splitlines():
        line = raw.strip()
        if line.startswith('Result:'):
            result = line[7:].strip()[:140]
        exit_match = re.search(r'\b(Compile|Link)\b.*?Exited with error code\s+(-?\d+)', line, re.I)
        if exit_match:
            retry = 'retry without uba' in line.lower()
            stage = exit_match[1].lower()
            number = int(exit_match[2])
            key = (stage, number, retry)
            if key not in exits:
                exits[key] = dict(kind='process_exit', stage=stage, exitCode=number,
                                  retry=retry, count=0, detail=line[:280])
            exits[key]['count'] += 1
            continue
        code = re.search(r'\b(?:C\d{4}|LNK\d{4}|MSB\d{4}|CS\d{4}|UHT\d+)\b', line)
        if not re.search(r'\b(?:fatal error|error|exception)\b|错误|cannot open file|being used by another process', line, re.I) and not code:
            continue
        loc = re.search(r'([^:\r\n]*?\.(?:cpp|h|hpp|cs|inl))\((\d+)(?:,\d+)?\)', line, re.I)
        dll = re.search(r'UnrealEditor-[^\\/"\s:]+\.dll', line, re.I)
        if 'being used by another process' in line or '其他进程' in line:
            kind = 'file_in_use'
        elif re.search(r'out of memory|paging file|disk full|insufficient disk', line, re.I):
            kind = 'resources'
        elif code and code[0].startswith('LNK'):
            kind = 'symbol' if code[0] in ('LNK2001', 'LNK2019') else 'link'
        elif re.search(r'toolchain|Windows SDK|Visual Studio.*required', line, re.I):
            kind = 'toolchain'
        elif re.search(r'UnrealHeaderTool|\bUHT|UFUNCTION|UPROPERTY|generated\.h', line):
            kind = 'reflection'
        elif loc or code:
            kind = 'source'
        else:
            kind = 'unknown'
        row = {'kind':kind, 'detail':line[:280]}
        if loc:
            row.update(file=loc[1].strip(), line=int(loc[2]))
        if code:
            row['code'] = code[0]
        if dll:
            row['module'] = dll[0]
        key = (kind, row.get('file'), row.get('line'), row.get('code'), row.get('module'))
        if key not in seen:
            seen.add(key)
            errors.append(row)
    errors.sort(key=lambda e: e['kind'] == 'unknown')
    primary = {}
    for row in errors:
        primary.setdefault(row['kind'], row)
    # Keep the last actual process failure separate from UBA's earlier retry notice.
    terminal = [row for row in exits.values() if not row['retry']]
    issues = list(primary.values())
    if terminal:
        issues.insert(0 if not issues or issues[0]['kind']=='unknown' else 1, terminal[-1])
    report = {'issues':issues[:6], 'diagnostics':len(errors)+len(terminal),
              'ubaRetried':bool(re.search('retry without UBA|NoUba', log, re.I))}
    if exits:
        report['processExits'] = list(exits.values())[-6:]
    if result:
        report['result'] = result
    return report


def blocked(code, recovery, **fields):
    return dict(success=False, exitCode=1, error=code, recovery=recovery, **fields)


def status(project):
    rows = processes(project)
    last = read(project, 'operation')
    check = read(project, 'play')
    state = current(project, rows[0]['pid'] if rows else None, rows)
    if check.get('name'):
        path = project.parent / 'Design/Playtests' / (check['name'] + '.json')
        if (not re.fullmatch('[A-Za-z0-9_-]{1,64}', check['name']) or
                not path.is_file() or digest(path) != check.get('scenario')):
            check['verdict'] = 'stale'
    if check and (check.get('build') != read(project, 'build').get('id')
                  or check.get('assets') != fingerprint(project, True) or state != 'current'):
        check['verdict'] = 'stale'
    if last.get('phase') not in (None,'finished'):
        import msvcrt
        with (directory(project) / 'operation.lock').open('a+b') as lease:
            lease.seek(0)
            try:
                msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                last['state'] = 'active'
            else:
                last['state'] = 'interrupted_check_processes'
    if last.get('started'):
        last['seconds'] = round((last.get('ended') or time.time()) - last['started'], 1)
    startup = read(project,'start')
    if startup and (state!='current' or startup.get('build') != read(project,'build').get('id')
                    or startup.get('assets')!=fingerprint(project,True)):
        startup['status']='stale'
    return dict(success=True, build=state,
                lastStart={k:startup.get(k) for k in ('status','report','entry')} if startup else None,
                processes=[dict(pid=p['pid'], role=p.get('role','editor'), owned=read(project, 'owner').get('identity') == owner(p))
                           for p in rows], operation={k:v for k,v in last.items() if k != 'project'},
                lastBuild=read(project, 'attempt').get('summary'), lastPlay=check.get('verdict'),
                report=check.get('report'))


def rebuild(project, params, workflow, invoke, reopen):
    if not isinstance(params,dict) or not all(isinstance(v,str) for v in params.values()):
        return blocked('invalid_workflow_arguments', 'Use named build options.')
    params = dict(params)
    policy = params.pop('Restart', 'auto')
    if policy not in ('auto', 'never', 'offscreen', 'owned') or set(params) - {'EngineRoot', 'Target', 'EnvironmentChange'}:
        return blocked('invalid_workflow_arguments', 'Read project.build schema.')
    if params.get('Target') and not re.fullmatch('[A-Za-z_][A-Za-z_0-9]*',params['Target']):
        return blocked('invalid_target','Use an Editor target name.')
    token = uuid4().hex
    with operation(project, 'build', token):
        return build_locked(project, params, workflow, invoke, reopen, policy, token)


def build_locked(project, params, workflow, invoke, reopen, policy, token):
    change = params.pop('EnvironmentChange', '').strip()
    if change and not 8 <= len(change) <= 240:
        return blocked('invalid_environment_change','Describe the resolved external blocker in 8–240 characters.')
    before = {}
    source = fingerprint(project, inventory=before)
    previous = read(project, 'attempt')
    rows = processes(project)
    if len(rows) > 1 or any(p.get('role','editor')!='editor' or Path(p['exe']).name.lower() != 'unrealeditor.exe' for p in rows):
        return blocked('project_busy', 'Wait for existing project operations.', pids=[r['pid'] for r in rows])
    same = source == previous.get('source') and params == previous.get('params')
    if previous.get('blocked') and same:
        if previous.get('reason','source') == 'source':
            return blocked('unchanged_compiler_error', 'Fix the indicated source before rebuilding.',
                           receipt=previous['summary'])
        if not change or change == previous.get('change'):
            return blocked('unchanged_build_failure',
                           'Inspect the last log. Change the inputs or document a resolved external cause in EnvironmentChange.',
                           receipt=previous['summary'])
    resume = read(project, 'resume')
    if rows:
        closed = shutdown(project, rows[0], invoke, policy, remember=True)
        if not closed.get('success'):
            return closed
        resume = closed['receipt']['resume']

    def failure(summary, reason, error, recovery):
        summary.update(ok=False, reason=reason)
        count = previous.get('consecutive', 0)+1 if same and not change else 1
        prevent = reason in ('source','process_exit','timeout','interrupted','missing_log') or count>=2
        summary.update(consecutive=count, retryBlocked=prevent)
        save(project,'attempt', summary=summary, source=source, params=params, consecutive=count,
             blocked=prevent, reason=reason, change=change)
        return blocked(error, recovery, receipt=summary)

    try:
        result = workflow('build', params)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        result = dict(success=False, error='build_interrupted', message=str(exc)[:240])
    output = result.get('stdout', '')
    path = re.search(r'(?m)^BUILDING .*? log=([^\r\n]+)', output)
    if not path or result.get('error')=='workflow_timeout':
        timeout = result.get('error')=='workflow_timeout'
        summary = dict(id=token, detail=(result.get('message') or output or result.get('error') or '')[-400:])
        if path:
            summary['log'] = path[1].strip()
        return failure(summary, 'timeout' if timeout else 'missing_log',
                       'build_timeout' if timeout else 'build_unconfirmed',
                       'Inspect project.development_status and UBT processes. Do not relaunch an uncertain build.')
    log = Path(path[1].strip())
    if log.parent.resolve() != (project.parent / 'Saved/Logs').resolve() or not re.fullmatch(r'RelayBuild-[a-f0-9]{32}\.log', log.name):
        raise ValueError('Unexpected project build log path')
    detail = log.read_text('utf-8-sig', errors='replace') if log.is_file() else output
    summary = {'id':token, 'log':str(log), 'ok':result['success']}
    if rows:
        summary['editor'] = closed['receipt']
    if not result['success']:
        summary.update(diagnose(detail))
        issues = summary['issues']
        source_error = any(i.get('kind') == 'source' and i.get('code') in
                      {'C4458','C2065','C2143','C2059','C2039','C2664','C2665','C2660','C2440'}
                      and i.get('file') for i in issues)
        if source_error:
            reason = 'source'
        elif any(row['kind']=='process_exit' for row in issues):
            reason = 'process_exit'
        elif not issues and not summary.get('result'):
            reason = 'interrupted'
            summary['detail'] = 'No terminal UBT result or compiler diagnostic. Inspect the active process and log.'
        else:
            reason = 'diagnostic'
        recovery = ('Inspect the terminal exit and toolchain before changing source. Do not repeat the same build.'
                    if reason in ('process_exit','interrupted') else
                    'Correct the first diagnostic and resolve independent blockers. See log for details.')
        return failure(summary, reason, 'build_failed', recovery)
    if not log.is_file() or not log.stat().st_size:
        return failure(summary, 'missing_log', 'build_unconfirmed',
                       'The build returned without a project log. Check UBT before rebuilding.')
    artifacts = modules(project)
    if not artifacts:
        return failure(summary, 'interrupted', 'build_unconfirmed',
                       'No built editor modules found. Inspect the target and log.')
    after = {}
    if source != fingerprint(project, inventory=after):
        changes = sorted(path for path in before.keys() | after.keys() if before.get(path)!=after.get(path))
        summary.update(ok=False,changed=changes[:8],changedCount=len(changes))
        save(project, 'attempt', summary=summary)
        return blocked('changed_during_build', 'Rebuild the changed inputs before acceptance.', receipt=summary)
    engine = re.search(r'(?m)^RELAY_ENGINE=([^\r\n]+)', output)
    built = dict(id=token, source=source, modules=artifacts, engine=engine[1].strip() if engine else None,
                 completedTicks=time.time_ns() // 100 + 116444736000000000)
    save(project, 'build', **built)
    save(project, 'attempt', summary=summary)
    if resume.get('mode') and policy != 'never':
        args = {'Mode':resume['mode']}
        if resume.get('map'):
            args['Map'] = resume['map']
        if params.get('EngineRoot'):
            args['EngineRoot'] = params['EngineRoot']
        opened = reopen(args)
        if not opened.get('success'):
            summary['pending'] = {k:opened[k] for k in ('error','pid','actual','expected') if k in opened}
            save(project, 'attempt', summary=summary)
            return blocked('built_editor_pending', 'Inspect the existing launch. Do not rebuild.', receipt=summary,
                           editorError=opened.get('error'))
        summary.update({k:opened['receipt'][k] for k in ('pid','map','initialMap','mapPolls') if k in opened['receipt']})
        summary['loaded'] = current(project, summary['pid'])
        live = invoke('editor.get_project_identity', {})
        save(project, 'attempt', summary=summary)
        if (summary['loaded'] != 'current' or
                live.get('pid')!=summary['pid'] or Path(live.get('project_file') or '').resolve()!=project or
                (resume.get('map') and live.get('editor_map') != resume['map'])):
            return blocked('built_load_unconfirmed', 'Confirm the loaded modules and map before play.', receipt=summary)
    save(project, 'resume')
    return dict(success=True, exitCode=0, action='build', receipt=summary, stdout='BUILT log=' + str(log))


def stop_play(pid, invoke):
    """Resolve Epic's tool and check its response on the same bound editor."""
    tool = 'EditorToolset.EditorAppToolset.StopPIE'
    def native(op, **params):
        result = invoke('project.native_'+op, params)
        if result.get('success') and result.get('provider')=='epic-unreal-mcp' and result.get('pid')==pid:
            return result
        return {}
    if tool not in {r['tool'] for r in native('search', query='StopPIE').get('tools',[])}:
        return False
    schema = native('schema', tool=tool).get('schema', {})
    if schema.get('annotations',{}).get('accessMode')!='write':
        return False
    reply = native('call', tool=tool, arguments={}, access='write')
    if reply.get('tool')!=tool or reply.get('access')!='write' or 'nativeResult' not in reply:
        return False
    until = time.monotonic()+25
    while time.monotonic()<until:
        if invoke('editor.get_pie_state',{}).get('state')=='Stopped':
            return True
        time.sleep(.25)
    return False


@contextmanager
def watch_exit(pid):
    """Pin the original Windows process before requesting exit. No terminate access."""
    import _winapi
    handle = _winapi.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    try:
        yield lambda ms: _winapi.WaitForSingleObject(handle, ms)==_winapi.WAIT_OBJECT_0
    finally:
        _winapi.CloseHandle(handle)


def shutdown(project, row, invoke, policy, *, remember=False):
    pid = row['pid']
    if (policy == 'never' or (policy == 'offscreen' and not row['offscreen'])
            or (policy != 'auto' and read(project, 'owner').get('identity') != owner(row))):
        bound = [Path(p).name for p in row['loaded'] if Path(p).is_relative_to(project.parent)]
        return blocked('editor_active', 'Leave user sessions intact. Resolve the open editor first.',
                       pid=pid, loadedProjectModules=bound[:8])
    if read(project,'closing').get('identity') == owner(row):
        return blocked('exit_pending', 'Shutdown already requested. Inspect the original editor.', pid=pid)
    identity = invoke('editor.get_project_identity', {})
    if (not identity.get('success') or identity.get('pid') != pid
            or Path(identity.get('project_file') or '').resolve() != project):
        return blocked('identity_unknown', 'Inspect the project listener and active process.', pid=pid)
    native = invoke('project.native_status', {})
    if native.get('pid') not in (None, pid):
        return blocked('identity_changed', 'Inspect the project and Epic listeners.', pid=pid)
    state = invoke('editor.get_pie_state', {}).get('state')
    if not state or (state != 'Stopped' and not stop_play(pid, invoke)):
        return blocked('pie_stop_unconfirmed', 'Check PIE state and the native StopPIE receipt.', pid=pid)
    level = identity.get('editor_map')
    if not level:
        return blocked('map_unknown', 'Inspect the bound map and save destination.', pid=pid)
    check = invoke('editor.checkpoint_packages', {'expected_pid':pid, 'map':level})
    level = check.get('map') or ''
    if (not check.get('success') or check.get('pid')!=pid or not check.get('clean')
            or not re.fullmatch(r'/Game/(?:\w+/)*\w+|/Temp/Untitled\w*|/Engine/Maps/Entry',level)):
        return blocked('save_unconfirmed', 'Editor retained. Inspect package paths and write permissions.',
                       pid=pid, detail=check.get('message') or check.get('error'))
    resume = dict(mode='offscreen' if row['offscreen'] else 'window', map=level if level.startswith('/Game/') else '')
    latest = processes(project)
    if (len(latest)!=1 or owner(latest[0])!=owner(row)
            or invoke('editor.get_pie_state', {}).get('state')!='Stopped'):
        return blocked('session_changed','Inspect the current editor session before continuing.')
    recovery = dict(resume=resume, stoppedPIE=state!='Stopped', saved=check.get('saved',0),
                    adopted=read(project, 'owner').get('identity')!=owner(row))
    if check.get('backup'):
        recovery['backup'] = check['backup']
    with watch_exit(pid) as exited:
        if remember:
            save(project, 'resume', **resume)
        save(project, 'closing', identity=owner(row), **recovery)
        reply = invoke('editor.request_shutdown', {'expected_pid':pid, 'force':False})
        if not exited(90000 if reply.get('success') else 5000):
            return blocked('exit_pending' if reply.get('success') else 'shutdown_unconfirmed',
                           'Inspect the shutdown receipt. Do not repeat the request.', pid=pid)
    # Path and module information becomes incomplete while the process is exiting.
    # Use the signalled handle as proof of exit and inspect new project work separately.
    remaining = processes(project)
    if remaining:
        return blocked('project_busy','The original editor exited. Wait for new project work.',
                       exitedPid=pid, pids=[p['pid'] for p in remaining])
    save(project, 'closing')
    save(project, 'owner')
    if not remember:
        save(project, 'resume')
    return dict(success=True, receipt=dict(status='closed', pid=pid, **recovery))


def close_editor(project, params, invoke):
    if not isinstance(params, dict) or set(params) != {'pid'} or type(params['pid']) is not int:
        return blocked('invalid_pid','Supply the exact project editor PID.')
    with operation(project, 'close', uuid4().hex):
        rows = processes(project)
        if len(rows)!=1 or rows[0]['pid']!=params['pid'] or rows[0].get('role')!='editor':
            return blocked('editor_identity_mismatch','Check project.development_status before closing.')
        return shutdown(project, rows[0], invoke, 'auto')
