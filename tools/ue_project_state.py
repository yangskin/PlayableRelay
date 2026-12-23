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
import ue_build_worker as worker
import ue_cpp_preflight as cpp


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
    # A short status read on Windows can briefly hold the destination without delete sharing.
    for attempt in range(6):
        try:
            os.replace(tmp, root / (key + '.json'))
            break
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.02)


def record_result(state, result):
    state.update(outcome='succeeded' if result.get('success') else 'failed')
    if result.get('error'):
        state['reason'] = str(result['error'])[:100]
        if state['reason'] in ('workflow_timeout', 'exit_pending', 'shutdown_unconfirmed',
                               'build_timeout', 'build_unconfirmed', 'built_editor_pending',
                               'tested_editor_pending', 'launch_pending', 'editor_start_pending', 'save_unconfirmed'):
            state['outcome'] = 'unknown'
    receipt = result.get('receipt') or {}
    if receipt.get('id'):
        state['build'] = receipt['id']
        if receipt.get('log'):
            state['log'] = receipt['log']
        if not result.get('success'):
            # attempt.json gets replaced. Keep the actual advice with its operation,
            # never the full build output or environment.
            state['diagnosis'] = {k:receipt[k] for k in ('reason','retryBlocked','mode','nextBuildMode')
                                  if k in receipt}
            if receipt.get('issues'):
                state['diagnosis']['first'] = receipt['issues'][0]
            state['recovery'] = result.get('recovery','')[:280]
    if receipt.get('pid'):
        state['pid'] = receipt['pid']
    if result.get('recovery'):
        state['recovery'] = result['recovery'][:280]
    result['operationId'] = state['id']
    return result


def remember(project, row):
    history = read(project, 'history')
    recent = history.get('recent', [])
    pending = history.get('pending', [])
    entry = {k:v for k,v in row.items() if k != 'project'}
    if row['outcome'] == 'unknown':
        pending = (pending + [entry])[-8:]
    save(project, 'history', recent=(recent + [entry])[-24:], pending=pending)


def inspect_operation(project):
    last = read(project,'operation')
    if last and not last.get('ended'):
        import msvcrt
        with (directory(project)/'operation.lock').open('a+b') as lease:
            lease.seek(0)
            try:
                msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                last['state'] = 'active'
            else:
                last = read(project,'operation')
                if not last.get('ended'):
                    last.update(state='interrupted_check_processes',outcome='unknown')
    if last.get('started'):
        last['seconds'] = round((last.get('ended') or time.time()) - last['started'], 1)
    return last


def lookup(project, token):
    last = inspect_operation(project)
    history = read(project, 'history')
    for row in [last, *history.get('recent', []), *history.get('pending', [])]:
        if row.get('id') == token:
            return dict(success=True, operation={k:v for k,v in row.items() if k!='project'})
    if isinstance(token,str) and re.fullmatch('[a-f0-9]{32}', token) and read(project,worker.key(token)):
        return worker.query(project,token)
    return blocked('operation_not_found', 'Check the original receipt or project history.')


@contextmanager
def operation(project, kind, token):
    """OS releases the lease after a crash. Keep the last unfinished phase for inspection."""
    with worker.lease(project):
        pending = worker.pending(project)
        if pending and pending['id']!=token:
            raise RuntimeError('Build queued. Inspect project.development_status '+pending['id'])
        if os.getenv('RELAY_BUILD_OPERATION') and (not pending or pending['id']!=token):
            raise RuntimeError('Expired build request')
        last = read(project, 'operation')
        if last and not last.get('ended'):
            remember(project, dict(last, phase='interrupted', outcome='unknown'))
        fields = dict(id=token, kind=kind, host=os.getpid(), started=time.time())
        save(project, 'operation', phase=kind, **fields)
        try:
            yield fields
        except BaseException:
            fields.update(phase='interrupted', outcome='unknown')
            raise
        else:
            fields.update(phase='finished')
            fields.setdefault('outcome', 'unknown')
        finally:
            fields['ended'] = time.time()
            worker.finish(project,fields)
            save(project, 'operation', **fields)
            remember(project, fields)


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


ENTRY_SETTINGS = {'editorstartupmap','gamedefaultmap','globaldefaultgamemode','serverdefaultmap',
                  'globaldefaultservergamemode','transitionmap'}
RELOAD_SETTINGS = {'averagelayerspertile','avglayerspertile','runtimegeneration'}


def build_config(path, *, reload_only=False):
    # Keep unrecognized sections and keys in the conservative build fingerprint.
    lines = []
    section = ''
    pending = None
    data = path.read_bytes()
    try:
        text = data.decode('utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')
    except UnicodeDecodeError:
        return hashlib.sha256(data).hexdigest()
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.strip().startswith('['):
            section = line.strip().lower()
            pending = None
            if section in ('[/script/enginesettings.gamemapssettings]', '[/script/navigationsystem.recastnavmesh]'):
                pending = line
                continue
        key, separator, _ = line.partition('=')
        key = key.strip().lower()
        if separator and section == '[/script/enginesettings.gamemapssettings]' and key in ENTRY_SETTINGS:
            continue
        reload_setting = bool(separator and section == '[/script/navigationsystem.recastnavmesh]' and key in RELOAD_SETTINGS)
        if reload_setting != reload_only:
            continue
        if pending:
            lines.append(pending)
            pending = None
        lines.append(line)
    return hashlib.sha256('\n'.join(lines).encode()).hexdigest()


def reload_config(project):
    path = project.parent/'Config/DefaultEngine.ini'
    return build_config(path, reload_only=True) if path.is_file() else None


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
            value = build_config(item) if not assets and item == engine else digest(item)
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
        # Process start is DateTime.Ticks. Older receipts used Windows FILETIME.
        completed = built['completedTicks']
        if 116444736000000000 <= completed < 504911232000000000:
            completed += 504911232000000000
        if int(row['start']) < completed:
            return 'editor_predates_build'
        expected = {project.parent / path for path in files if Path(path).parts[0] == 'Binaries'}
        if not expected:
            expected = {project.parent / path for path in files if 'UEEditorMCP' in path}
        loaded = {Path(name) for name in row['loaded']}
        if not expected or not expected.issubset(loaded) or any('patch_' in p.name.lower() for p in loaded):
            return 'loaded_modules_unconfirmed'
        if built.get('engine') and Path(row['exe']) != Path(built['engine']) / 'Engine/Binaries/Win64/UnrealEditor.exe':
            return 'engine_mismatch'
        if 'reloadConfig' in built and built['reloadConfig'] != reload_config(project):
            config = project.parent/'Config/DefaultEngine.ini'
            if config.is_file() and int(row['start']) < config.stat().st_mtime_ns // 100 + 621355968000000000:
                return 'runtime_config_changed'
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
        # UBT prints Error=False for every *healthy* MSVC installation.
        diagnostic = re.sub(r'\bError\s*=\s*(?:false|0)\b', '', line, flags=re.I)
        code = re.search(r'\b(?:C\d{4}|LNK\d{4}|MSB\d{4}|CS\d{4}|UHT\d+)\b', diagnostic)
        if not re.search(r'\b(?:fatal error|error|exception)\b|错误|cannot open file|being used by another process|permission denied|access is denied|拒绝访问|out of memory|paging file|disk full|insufficient disk', diagnostic, re.I) and not code:
            continue
        loc = re.search(r'([^:\r\n]*?\.(?:cpp|h|hpp|cs|inl))\((\d+)(?:,\d+)?\)', line, re.I)
        dll = re.search(r'UnrealEditor-[^\\/"\s:]+\.dll', line, re.I)
        if 'being used by another process' in line or '其他进程' in line:
            kind = 'file_in_use'
        elif re.search(r'permission denied|access is denied|拒绝访问', line, re.I):
            kind = 'access_denied'
        elif re.search(r'out of memory|paging file|disk full|insufficient disk|\bC(?:3859|1076)\b', line, re.I):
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
              'ubaRetried':bool(re.search('retry without UBA', log, re.I))}
    if exits:
        report['processExits'] = list(exits.values())[-6:]
    if result:
        report['result'] = result
    return report


def blocked(code, recovery, **fields):
    return dict(success=False, exitCode=1, error=code, recovery=recovery, **fields)


def build_context(project, engine, target):
    if not engine or json.loads(project.read_text('utf-8-sig')).get('AdditionalPluginDirectories'):
        return None
    root = Path(engine).resolve()
    files = [root / 'Engine' / name for name in ('Build/Build.version',
             'Binaries/Win64/UnrealEditor.exe', 'Binaries/DotNET/UnrealBuildTool/UnrealBuildTool.dll')]
    if not all(p.is_file() for p in files):
        return None
    # Installed toolchains and user overrides can change without a project edit.
    for base in (root/'Engine/Saved', Path.home()/'Documents/Unreal Engine',
                 Path(os.environ.get('APPDATA', Path.home()))):
        files.append(base / 'UnrealBuildTool/BuildConfiguration.xml')
    for var in ('ProgramFiles','ProgramFiles(x86)'):
        if os.environ.get(var):
            base = Path(os.environ[var])
            files.extend((base/'Microsoft Visual Studio').glob('*/*/VC/Tools/MSVC/*/bin/Hostx64/x64/cl.exe'))
            files.extend((base/'Windows Kits/10/bin').glob('*/x64/rc.exe'))
    signature = [(str(p), digest(p) if p.suffix in ('.version','.xml') else
                  (p.stat().st_size, p.stat().st_mtime_ns)) for p in sorted(files) if p.is_file()]
    env = [os.getenv(k) for k in ('VCToolsInstallDir','WindowsSdkDir','WindowsSDKVersion','VSINSTALLDIR','UE_SDKS_ROOT')]
    return dict(engine=str(root), target=target or '-TargetType=Editor', platform='Win64',
                configuration='Development', tools=hashlib.sha256(json.dumps([signature,env]).encode()).hexdigest())


def decision(project, rows, state, params, resolve):
    if len(rows)>1 or any(r.get('role','editor')!='editor' for r in rows):
        return 'wait'
    if rows and read(project, 'closing').get('identity') == owner(rows[0]):
        return 'wait'
    if state in ('editor_unconfirmed','loaded_modules_unconfirmed','engine_mismatch'):
        return 'inspect'
    built = read(project, 'build')
    if state not in ('current','editor_predates_build','runtime_config_changed') or not built.get('context') or not resolve:
        return 'build'
    engine = resolve(project, params.get('EngineRoot'))
    if not engine:
        return 'inspect'
    if built['context'] != build_context(project, engine, params.get('Target')):
        return 'build'
    if state in ('editor_predates_build','runtime_config_changed'):
        return 'reload'
    return 'reuse' if rows else 'disk_ready'


def status(project, resolve=None):
    rows = processes(project)
    last = inspect_operation(project)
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
    startup = read(project,'start')
    if startup and (state!='current' or startup.get('build') != read(project,'build').get('id')
                    or startup.get('assets')!=fingerprint(project,True)):
        startup['status']='stale'
    pending = read(project, 'history').get('pending', [])
    attempt = read(project, 'attempt')
    plan = 'wait' if last.get('state')=='active' else decision(project, rows, state, {}, resolve)
    if last.get('outcome')=='unknown' and last.get('kind')=='build':
        plan = 'inspect'
    if (plan!='wait' and attempt.get('blocked') and not attempt.get('params',{}).get('Target')):
        inventory = {}
        if (attempt.get('source')==fingerprint(project,inventory=inventory)
                or attempt.get('crashScope')==cpp.rules_key(inventory,attempt.get('params',{}))):
            plan = 'fix_failure'
    detail = {}
    if state == 'source_changed':
        previous = read(project,'build').get('inputs',{})
        if previous:
            now = {}
            fingerprint(project, inventory=now)
            changed = sorted(p for p in previous.keys() | now.keys() if previous.get(p)!=now.get(p))
            detail = dict(changedInputs=changed[:4], changedCount=len(changed))
    return dict(success=True, build=state, buildAction=plan, **detail,
                uncertain=[row['id'] for row in pending],
                lastStart={k:startup.get(k) for k in ('status','report','entry')} if startup else None,
                processes=[dict(pid=p['pid'], role=p.get('role','editor'), owned=read(project, 'owner').get('identity') == owner(p))
                           for p in rows], operation={k:v for k,v in last.items() if k != 'project'},
                lastBuild=read(project, 'attempt').get('summary'), lastPlay=check.get('verdict'),
                report=check.get('report'))


def rebuild(project, params, workflow, invoke, reopen, resolve=None):
    if not isinstance(params,dict) or not all(isinstance(v,str) for v in params.values()):
        return blocked('invalid_workflow_arguments', 'Use named build options.')
    params = dict(params)
    execution = params.pop('Execution','sync')
    if execution not in ('sync','background'):
        return blocked('invalid_execution','Use sync or background.')
    mode = params.pop('BuildMode', 'auto')
    if mode not in ('auto','force','serial'):
        return blocked('invalid_build_mode','Use auto, force or serial.')
    preflight = params.pop('CppPreflight', 'off')
    if preflight not in ('off','clangd') or (preflight=='clangd' and mode!='auto'):
        return blocked('invalid_preflight','Request clangd only with an automatic build.')
    policy = params.pop('Restart', 'auto')
    if policy not in ('auto', 'never', 'offscreen', 'owned') or set(params) - {'EngineRoot', 'Target', 'EnvironmentChange'}:
        return blocked('invalid_workflow_arguments', 'Read project.build schema.')
    if params.get('Target') and not re.fullmatch('[A-Za-z_][A-Za-z_0-9]*',params['Target']):
        return blocked('invalid_target','Use an Editor target name.')
    if params.get('EnvironmentChange') and not 8 <= len(params['EnvironmentChange'].strip()) <= 240:
        return blocked('invalid_environment_change','Describe the resolved external blocker in 8–240 characters.')
    request = dict(params,BuildMode=mode,Restart=policy)
    if preflight!='off':
        request['CppPreflight'] = preflight
    if execution=='background':
        return worker.submit(project,request)
    token = os.getenv('RELAY_BUILD_OPERATION') or uuid4().hex
    with operation(project, 'build', token) as op:
        worker.start(project,token,request)
        result = build_locked(project, dict(params), workflow, invoke, reopen, policy, token, resolve, mode, preflight)
        initial = result.get('receipt') or {}
        if (os.getenv('RELAY_BUILD_OPERATION') and mode=='auto' and result.get('error')=='build_failed'
                and initial.get('nextBuildMode')=='serial' and read(project,'attempt').get('crashScope')
                and not processes(project) and fingerprint(project)==read(project,'attempt')['source']):
            worker.stage(project,'serial_recovery',firstAttempt={k:initial[k] for k in ('log','issues','result')})
            result = build_locked(project, dict(params), workflow, invoke, reopen, policy, token, resolve, 'serial')
        receipt = result.get('receipt') or {}
        worker.stage(project,'record',**{k:receipt[k] for k in ('loaded','reused','mode','pending','map','ubtInvoked') if k in receipt})
        return record_result(op,result)


def build_locked(project, params, workflow, invoke, reopen, policy, token, resolve, mode, preflight='off'):
    change = params.pop('EnvironmentChange', '').strip()
    if change and not 8 <= len(change) <= 240:
        return blocked('invalid_environment_change','Describe the resolved external blocker in 8–240 characters.')
    before = {}
    source = fingerprint(project, inventory=before)
    worker.stage(project,'plan',source=source,mode=mode)
    previous = read(project, 'attempt')
    rows = processes(project)
    if len(rows) > 1 or any(p.get('role','editor')!='editor' or Path(p['exe']).name.lower() != 'unrealeditor.exe' for p in rows):
        return blocked('project_busy', 'Wait for existing project operations.', pids=[r['pid'] for r in rows])
    # Spelling an optional engine selector differently is not a compiler fix.
    same = (source == previous.get('source') and
            (params.get('Target') or '').casefold()==(previous.get('params',{}).get('Target') or '').casefold())
    if same and previous.get('params')!=params and previous.get('reason')!='source':
        same = (not resolve or resolve(project,params.get('EngineRoot'))==
                resolve(project,previous.get('params',{}).get('EngineRoot')))
    # Compiler crashes with no source diagnostic survive unrelated source edits.
    # Scope this guard to the target, build rules and engine, not the .cpp content.
    scope = cpp.rules_key(before,params)
    crash = previous.get('crashScope') == scope
    if crash and not (change and change!=previous.get('change')):
        same = True
    serial_probe = (mode=='serial' and previous.get('summary',{}).get('nextBuildMode')=='serial')
    if previous.get('blocked') and same and not serial_probe:
        if previous.get('reason','source') == 'source':
            return blocked('unchanged_compiler_error', 'Fix the indicated source before rebuilding.',
                           receipt=previous['summary'])
        if not change or change == previous.get('change'):
            return blocked('unchanged_build_failure',
                           previous.get('recovery') or 'Inspect the original log. Do not replay the failed action.',
                           receipt=previous['summary'])
    prior = next((r for r in reversed(read(project,'history').get('recent',[]))
                  if r['kind']=='build' and r.get('reason')!='interrupted_build'), None)
    if prior and prior.get('phase')=='interrupted' and not change:
        return blocked('interrupted_build','Inspect processes and the original UBT log. Record the resolved cause in EnvironmentChange.',
                       previousOperationId=prior['id'])
    resume = read(project, 'resume')
    built = read(project, 'build')
    plan = 'build'
    if rows and read(project,'closing').get('identity')==owner(rows[0]):
        return blocked('exit_pending','Inspect the original editor before continuing.')
    if built.get('context') and not change and previous.get('summary',{}).get('ok'):
        state = current(project, rows[0]['pid'] if rows else None, rows)
        plan = decision(project, rows, state, params, resolve)
        if plan in ('wait','inspect') or (resume.get('mode') and not rows and mode!='force'):
            return blocked('build_state_pending','Check project.development_status and the existing editor.', build=state)
        if mode in ('force','serial'):
            plan = 'build'
        if plan in ('reuse','disk_ready','reload'):
            summary = dict(id=built['id'], ok=True, reused=True, ubtInvoked=False,
                           completedTicks=built['completedTicks'], loaded=state if rows else 'disk_ready')
            if rows:
                identity = invoke('editor.get_project_identity', {})
                if (not identity.get('success') or identity.get('pid')!=rows[0]['pid']
                        or Path(identity.get('project_file') or '').resolve()!=project):
                    return blocked('identity_unknown','Check the bound listener and project.')
                summary['pid'] = rows[0]['pid']
            if plan != 'reload':
                if resume.get('mode') and rows and (not resume.get('map') or identity.get('editor_map')==resume['map']):
                    save(project,'resume')
                return dict(success=True, exitCode=0, action='build', receipt=summary,
                            stdout='REUSED build='+built['id']+' '+plan)
    # Starting a cold checker in a build worker cannot reuse the interactive LSP.
    if (plan=='build' and preflight=='clangd' and resolve and built.get('context')
            and built.get('inputs') and rows and mode=='auto'):
        worker.stage(project,'preflight')
        check = cpp.check(project,params,before,built,resolve,token)
        worker.stage(project,'checked',clangd=check)
        if check['status']=='syntax_error':
            return blocked('clangd_syntax_error','Correct the indicated syntax. Use force for a confirmed clangd mismatch.',
                           receipt=dict(id=token,issues=[check['first']],ubtInvoked=False))
    elif plan=='build' and not (mode=='serial' and worker.latest(project).get('firstAttempt')):
        reason = ('off' if preflight=='off' else 'cold' if not built.get('inputs')
                  else 'no_editor' if not rows else 'unavailable')
        worker.stage(project,'checked',clangd=dict(status=reason,checked=0,seconds=0))
    if rows:
        worker.stage(project,'checkpoint',previousPid=rows[0]['pid'])
        closed = shutdown(project, rows[0], invoke, policy, remember=True)
        if not closed.get('success'):
            return closed
        resume = closed['receipt']['resume']

    if plan == 'reload':
        return resume_build(project, summary, resume, params, policy, invoke, reopen, 'RELOADED build='+built['id'])

    def failure(summary, reason, error, recovery):
        summary.update(ok=False, reason=reason, mode=mode)
        count = previous.get('consecutive', 0)+1 if same and not change else 1
        prevent = reason in ('source','process_exit','timeout','interrupted','missing_log',
                             'access_denied','file_in_use','resources') or count>=2
        summary.update(consecutive=count, retryBlocked=prevent)
        terminal = (reason=='process_exit' and str(summary.get('result','')).lower().startswith('failed')
                    and any(i.get('exitCode') in (5,9666) and not i['retry'] for i in summary.get('processExits',[])))
        save(project,'attempt', summary=summary, source=source, params=params, consecutive=count,
             crashScope=scope if terminal else None,
             blocked=prevent, reason=reason, change=change, recovery=recovery)
        return blocked(error, recovery, receipt=summary)

    worker.stage(project,'ubt')
    started = time.monotonic()
    try:
        result = workflow('build', dict(params, BuildMode='serial') if mode=='serial' else params)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        result = dict(success=False, error='build_interrupted', message=str(exc)[:240])
    worker.stage(project,'verify',ubtSeconds=round(time.monotonic()-started,3),ubtInvoked=True,
                 exitCode=result.get('exitCode'))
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
    summary = {'id':token, 'log':str(log), 'ok':result['success'], 'mode':mode}
    if rows:
        summary['editor'] = closed['receipt']
    if not result['success']:
        summary.update(diagnose(detail))
        issues = summary['issues']
        kinds = {i['kind'] for i in issues}
        if any(i.get('kind') in ('source','reflection') and i.get('file') for i in issues):
            reason = 'source'
        elif 'access_denied' in kinds:
            reason = 'access_denied'
        elif 'file_in_use' in kinds:
            reason = 'file_in_use'
        elif 'resources' in kinds:
            reason = 'resources'
        elif 'process_exit' in kinds and not kinds.intersection(('link','symbol','toolchain','reflection','source')):
            reason = 'process_exit'
        elif not issues and not summary.get('result'):
            reason = 'interrupted'
            summary['detail'] = 'No terminal UBT result or compiler diagnostic. Inspect the active process and log.'
        else:
            reason = 'diagnostic'
        if (reason in ('process_exit','resources') and mode!='serial'
                and not re.search(r'disk full|insufficient disk',detail,re.I)
                and str(summary.get('result','')).lower().startswith('failed')
                and not kinds.intersection(('source','reflection','link','symbol','toolchain'))):
            summary['nextBuildMode'] = 'serial'
            recovery = ('Terminal failure. Try project.build once with BuildMode=serial on the same target. '
                        'It manages the editor and limits UBT to one local action. Never run UBT directly.')
        elif reason in ('access_denied','file_in_use'):
            recovery = ('Inspect the named file, its owner and active processes. Do not change permissions. '
                        'Only after resolving the cause, report it in project.build EnvironmentChange.')
        elif reason in ('process_exit','resources','interrupted'):
            recovery = ('Stop. Inspect the failed process, memory and log. Do not edit source for an exit code '
                        'or switch to direct UBT. Report an unresolved blocker.')
        else:
            recovery = 'Correct the first diagnostic. Recheck via project.build only. See the project log.'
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
                 reloadConfig=reload_config(project), completedTicks=time.time_ns() // 100 + 621355968000000000)
    built['context'] = build_context(project, built['engine'], params.get('Target'))
    built['inputs'] = before
    save(project, 'build', **built)
    worker.stage(project,'index',modules=artifacts,context=built['context'])
    if built['context'] and resolve:
        indexed = cpp.after_build(project,before,built['context'])
        worker.stage(project,'indexed',index=indexed)
    summary.update(ubtInvoked=True, reused=False)
    save(project, 'attempt', summary=summary)
    return resume_build(project, summary, resume, params, policy, invoke, reopen, 'BUILT log=' + str(log))


def resume_build(project, summary, resume, params, policy, invoke, reopen, message):
    if resume.get('mode') and policy != 'never':
        args = {'Mode':resume['mode']}
        if resume.get('map'):
            args['Map'] = resume['map']
        if params.get('EngineRoot'):
            args['EngineRoot'] = params['EngineRoot']
        worker.stage(project,'restore',expectedMap=resume.get('map'))
        restore_start = time.time()
        opened = reopen(args)
        # Slow startup can outlive the launcher's listener window. Observe only
        # the already returned PID. Never issue another launch here.
        if (os.getenv('RELAY_BUILD_OPERATION') and opened.get('error')=='editor_start_pending'
                and opened.get('pid')):
            expected = opened['pid']
            worker.stage(project,'listener',pid=expected)
            deadline = time.monotonic()+120
            while time.monotonic()<deadline:
                rows = processes(project)
                if len(rows)!=1 or rows[0]['pid']!=expected or rows[0].get('role')!='editor':
                    break
                identity = invoke('editor.get_project_identity',{})
                if identity.get('success'):
                    if identity.get('pid')!=expected or Path(identity.get('project_file') or '').resolve()!=project:
                        break
                    level = identity.get('editor_map')
                    if not resume.get('map') or level==resume['map']:
                        opened = dict(success=True,receipt=dict(pid=expected,map=level,startTicks=rows[0].get('start')))
                        save(project,'owner',identity=owner(rows[0]))
                        break
                time.sleep(2)
        if not opened.get('success'):
            summary['pending'] = {k:opened[k] for k in ('error','pid','actual','expected') if k in opened}
            save(project, 'attempt', summary=summary)
            return blocked('built_editor_pending', 'Inspect the existing launch. Do not rebuild.', receipt=summary,
                           editorError=opened.get('error'))
        summary.update({k:opened['receipt'][k] for k in ('pid','map','initialMap','mapPolls') if k in opened['receipt']})
        verified = round(time.time()-restore_start,3)
        timing = worker.editor_timing(project,summary['pid'],restore_start,opened['receipt'].get('startTicks'))
        timing.update(mode=resume['mode'],mapVerifiedAtSeconds=verified)
        worker.stage(project,'ready',pid=summary['pid'],editorTiming=timing)
        summary['loaded'] = current(project, summary['pid'])
        live = invoke('editor.get_project_identity', {})
        save(project, 'attempt', summary=summary)
        if (summary['loaded'] != 'current' or
                live.get('pid')!=summary['pid'] or Path(live.get('project_file') or '').resolve()!=project or
                (resume.get('map') and live.get('editor_map') != resume['map'])):
            return blocked('built_load_unconfirmed', 'Confirm the loaded modules and map before play.', receipt=summary)
    save(project, 'resume')
    return dict(success=True, exitCode=0, action='build', receipt=summary, stdout=message)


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
            worker.stage(project,'close',checkpoint=recovery)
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
    with operation(project, 'close', uuid4().hex) as op:
        rows = processes(project)
        if len(rows)!=1 or rows[0]['pid']!=params['pid'] or rows[0].get('role')!='editor':
            return record_result(op, blocked('editor_identity_mismatch','Check project.development_status before closing.'))
        return record_result(op, shutdown(project, rows[0], invoke, 'auto'))
