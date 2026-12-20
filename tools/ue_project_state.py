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
        save(project, 'operation', id=token, phase=kind, host=os.getpid(), started=time.time())
        yield
        save(project, 'operation', id=token, phase='finished')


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
    $arg='(?:^|\s)"?' + [Regex]::Escape($file) + '"?(?=\s|$)'
    $rows=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe' OR Name='dotnet.exe'" |
      Where-Object { $_.CommandLine -match $arg -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool' -and $_.CommandLine.IndexOf($file,[StringComparison]::OrdinalIgnoreCase) -ge 0) } |
      ForEach-Object {
        $p=Get-Process -Id $_.ProcessId
        $loaded=@($p.Modules | Where-Object {$_.ModuleName -like 'UnrealEditor-*.dll'} | ForEach-Object {$_.FileName})
        [ordered]@{pid=$p.Id;start=$p.StartTime.ToUniversalTime().Ticks.ToString();exe=$p.Path;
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
    for raw in log.splitlines():
        line = raw.strip()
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
    return {'issues':list(primary.values())[:6], 'diagnostics':len(errors),
            'ubaRetried':bool(re.search('retry without UBA|NoUba', log, re.I))}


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
    return dict(success=True, build=state,
                processes=[dict(pid=p['pid'], owned=read(project, 'owner').get('identity') == owner(p))
                           for p in rows], operation={k:v for k,v in last.items() if k != 'project'},
                lastBuild=read(project, 'attempt').get('summary'), lastPlay=check.get('verdict'),
                report=check.get('report'))


def rebuild(project, params, workflow, invoke, reopen):
    if not isinstance(params,dict) or not all(isinstance(v,str) for v in params.values()):
        return blocked('invalid_workflow_arguments', 'Use named build options.')
    params = dict(params)
    policy = params.pop('Restart', 'offscreen')
    if policy not in ('never', 'offscreen', 'owned') or set(params) - {'EngineRoot', 'Target'}:
        return blocked('invalid_workflow_arguments', 'Read project.build schema.')
    if params.get('Target') and not re.fullmatch('[A-Za-z_][A-Za-z_0-9]*',params['Target']):
        return blocked('invalid_target','Use an Editor target name.')
    token = uuid4().hex
    with operation(project, 'build', token):
        return build_locked(project, params, workflow, invoke, reopen, policy, token)


def build_locked(project, params, workflow, invoke, reopen, policy, token):
    before = {}
    source = fingerprint(project, inventory=before)
    previous = read(project, 'attempt')
    rows = processes(project)
    if len(rows) > 1 or any(Path(p['exe']).name.lower() != 'unrealeditor.exe' for p in rows):
        return blocked('project_busy', 'Wait for existing project operations.', pids=[r['pid'] for r in rows])
    if previous.get('blocked') and source == previous.get('source') and params == previous.get('params'):
        return blocked('unchanged_compiler_error', 'Fix the indicated source before rebuilding.',
                       receipt=previous['summary'])
    resume = read(project, 'resume')
    if rows:
        row = rows[0]
        pid = row['pid']
        if (policy == 'never' or (policy == 'offscreen' and not row['offscreen'])
                or read(project, 'owner').get('identity') != owner(row)):
            bound = [Path(p).name for p in row['loaded'] if Path(p).is_relative_to(project.parent)]
            return blocked('editor_active', 'Leave user sessions intact. Resolve the open editor first.',
                           pid=pid, loadedProjectModules=bound[:8])
        identity = invoke('editor.get_project_identity', {})
        if (not identity.get('success') or identity.get('pid') != pid
                or Path(identity.get('project_file') or '').resolve() != project
                or invoke('project.native_status', {}).get('pid') != pid):
            return blocked('identity_unknown', 'Confirm both project listeners.', pid=pid)
        if invoke('editor.get_pie_state', {}).get('state') != 'Stopped':
            return blocked('pie_active_or_unknown', 'Finish the active play session first.', pid=pid)
        level = identity.get('editor_map')
        if not level or not re.fullmatch('/Game/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+',level):
            return blocked('map_unknown', 'Save or resolve the current map.', pid=pid)
        # Epic per-object IsDirty cannot prove the absence of other unsaved packages.
        snap = workflow('snapshot-asset-state', {'map':level, 'include_lights':True})
        dirty = snap.get('receipt', {}).get('result', {}).get('dirty_packages')
        if not snap.get('success') or dirty != []:
            return blocked('unsaved_or_unknown', 'Review unsaved packages before closing.', packages=dirty, pid=pid)
        resume = dict(mode='offscreen' if row['offscreen'] else 'window', map=level)
        if invoke('editor.get_pie_state', {}).get('state') != 'Stopped':
            return blocked('pie_active_or_unknown', 'Check the active session.')
        save(project, 'resume', **resume)
        reply = invoke('editor.request_shutdown', {'expected_pid':pid, 'force':False})
        if not reply.get('success'):
            return blocked('shutdown_unconfirmed', 'Inspect the existing editor. Do not repeat shutdown.', pid=pid)
        until = time.monotonic() + 60
        while processes(project):
            if time.monotonic() >= until:
                return blocked('exit_pending', 'Check for cancellation or a save prompt.', pid=pid)
            time.sleep(.6)
    result = workflow('build', params)
    output = result.get('stdout', '')
    path = re.search(r'(?m)^BUILDING .*? log=([^\r\n]+)', output)
    if not path:
        return result
    log = Path(path[1].strip())
    if log.parent.resolve() != (project.parent / 'Saved/Logs').resolve() or not re.fullmatch(r'RelayBuild-[a-f0-9]{32}\.log', log.name):
        raise ValueError('Unexpected project build log path')
    detail = log.read_text('utf-8-sig', errors='replace') if log.is_file() else output
    summary = {'id':token, 'log':str(log), 'ok':result['success']}
    if not result['success']:
        summary.update(diagnose(detail))
        issues = summary['issues']
        prevent = any(i.get('kind') == 'source' and i.get('code') in
                      {'C4458','C2065','C2143','C2059','C2039','C2664','C2665','C2660','C2440'}
                      and i.get('file') for i in issues)
        save(project, 'attempt', summary=summary, source=source, params=params, blocked=prevent)
        return blocked('build_failed', 'Correct the first diagnostic and resolve independent blockers. See log for details.',
                       receipt=summary)
    after = {}
    if source != fingerprint(project, inventory=after):
        changes = sorted(path for path in before.keys() | after.keys() if before.get(path)!=after.get(path))
        summary.update(ok=False,changed=changes[:8],changedCount=len(changes))
        save(project, 'attempt', summary=summary)
        return blocked('changed_during_build', 'Rebuild the changed inputs before acceptance.', receipt=summary)
    engine = re.search(r'(?m)^RELAY_ENGINE=([^\r\n]+)', output)
    built = dict(id=token, source=source, modules=modules(project), engine=engine[1].strip() if engine else None,
                 completedTicks=time.time_ns() // 100 + 116444736000000000)
    save(project, 'build', **built)
    save(project, 'attempt', summary=summary)
    if resume.get('map') and policy != 'never':
        args = {'Mode':resume['mode'], 'Map':resume['map']}
        if params.get('EngineRoot'):
            args['EngineRoot'] = params['EngineRoot']
        opened = reopen(args)
        if not opened.get('success'):
            return blocked('built_editor_pending', 'Inspect the existing launch. Do not rebuild.', receipt=summary,
                           editorError=opened.get('error'))
        summary['pid'] = opened['receipt']['pid']
        summary['loaded'] = current(project, summary['pid'])
        if (summary['loaded'] != 'current' or
                invoke('editor.get_project_identity', {}).get('editor_map') != resume['map']):
            return blocked('built_load_unconfirmed', 'Confirm the loaded modules and map before play.', receipt=summary)
    save(project, 'resume')
    return dict(success=True, exitCode=0, action='build', receipt=summary, stdout='BUILT log=' + str(log))
