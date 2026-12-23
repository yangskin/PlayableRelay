"""Bound UBT database cache and bounded, conservative translation-unit diagnostics."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import time
from uuid import uuid4

import ue_project_state as state


def rules_key(files, context, units=False):
    rules = {p:h for p,h in files.items() if p.lower().endswith(('.cs','.uproject','.uplugin','.xml','.ini'))}
    if units:
        rules.update({p:None for p in files if p.lower().endswith(('.cpp','.cc','.cxx'))})
    return sha256(json.dumps([context,rules],sort_keys=True).encode()).hexdigest()


def signature(path):
    stat = path.stat()
    return [stat.st_size,stat.st_mtime_ns]


def freeze_responses(database, project, context):
    """MSVC and GenerateClangDatabase overwrite the same Shared.rsp in UE 5.9."""
    entries = json.loads(database.read_text('utf-8-sig'))
    copies = {}
    visiting = set()
    roots = (project.parent.resolve(), Path(context['engine']).resolve())
    target = database.parent/'responses'
    pattern = re.compile(r'(?<!\S)(?P<prefix>@"|"@|@)(?P<path>[^"\r\n]+?\.rsp)(?P<end>"?)(?=\s|$)',re.I)
    for entry in entries:
        def replace(match):
            source = Path(match['path'])
            if not source.is_absolute():
                source = Path(entry['directory'])/source
            source = source.resolve(strict=True)
            if not any(source.is_relative_to(root) for root in roots):
                raise ValueError('Unbound compiler response file')
            if source not in copies:
                if source in visiting or len(visiting)>=16:
                    raise ValueError('Cyclic or deeply nested compiler response files')
                visiting.add(source)
                # UE emits command -> .cpp.obj.rsp -> .Shared.rsp. Hash from
                # the leaves so even the indirect includes stay immutable.
                raw = source.read_bytes()
                encoding = ('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff'))
                            else 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8')
                data = pattern.sub(replace,raw.decode(encoding)).encode(encoding)
                visiting.remove(source)
                digest = sha256(data).hexdigest()
                target.mkdir(parents=True,exist_ok=True)
                item = target/(digest+'.rsp')
                if not item.is_file() or state.digest(item)!=digest:
                    temporary = item.with_suffix('.'+uuid4().hex+'.tmp')
                    temporary.write_bytes(data)
                    temporary.replace(item)
                copies[source] = item
            return match['prefix']+copies[source].as_posix()+match['end']

        if 'arguments' in entry:
            entry['arguments'] = [pattern.sub(replace,a) for a in entry['arguments']]
        if 'command' in entry:
            entry['command'] = pattern.sub(replace,entry['command'])
    if copies:
        temporary = database.with_suffix('.'+uuid4().hex+'.tmp')
        temporary.write_text(json.dumps(entries,ensure_ascii=False),'utf8')
        temporary.replace(database)
    return sorted({item.stem for item in copies.values()})


def cached(project, files, context):
    index = state.read(project,'cpp-index')
    if not context or index.get('rules')!=rules_key(files,context,True):
        return None
    receipt = index['receipt']
    db = project.parent/'Intermediate/PlayableRelay/clangd/compile_commands.json'
    if index.get('responseVersion')!=2:
        return None
    for digest in index['responses']:
        if not re.fullmatch('[a-f0-9]{64}',digest):
            return None
        copy = db.parent/'responses'/(digest+'.rsp')
        if not copy.is_file() or state.digest(copy)!=digest:
            return None
    clang = Path(receipt['clangd']).resolve()
    roots = [Path(os.environ['ProgramFiles'])/'LLVM']
    if os.getenv('LLVM_PATH'):
        roots.append(Path(os.environ['LLVM_PATH']))
    for var in ('ProgramFiles','ProgramFiles(x86)'):
        if os.getenv(var):
            roots.extend((Path(os.environ[var])/'Microsoft Visual Studio').glob('*/*/VC/Tools/Llvm/x64'))
    if (not any(clang==(root/'bin/clangd.exe').resolve() for root in roots)
            or not clang.is_file() or signature(clang)!=index['clang']
            or Path(receipt['database'])!=db or not db.is_file() or state.digest(db)!=index['digest']):
        return None
    return dict(receipt,reused=True)


def generate(project,params,files,context,workflow):
    receipt = cached(project,files,context)
    if receipt:
        return dict(success=True,action='prepare-cpp-index',receipt=receipt,exitCode=0)
    result = workflow('prepare-cpp-index',params)
    if result.get('success') and context:
        receipt = result['receipt']
        responses = freeze_responses(Path(receipt['database']),project,context)
        state.save(project,'cpp-index',rules=rules_key(files,context,True),receipt=receipt,
                   digest=state.digest(Path(receipt['database'])),clang=signature(Path(receipt['clangd'])),
                   responses=responses,responseVersion=2)
    return result


def prepare(project,resolve,workflow,params):
    try:
        if (not isinstance(params,dict) or set(params)-{'Target','EngineRoot'}
                or not all(isinstance(v,str) for v in params.values())):
            return state.blocked('invalid_workflow_arguments','Read project.prepare_cpp_index schema.')
        files = {}
        state.fingerprint(project,inventory=files)
        context = state.build_context(project,resolve(project,params.get('EngineRoot')),params.get('Target'))
        return generate(project,params,files,context,workflow)
    except (OSError,KeyError,TypeError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
        return state.blocked('cpp_index_unavailable',str(exc)[:200])


def after_build(project,files,context):
    """Never run GenerateClangDatabase on the normal compiler's hot path.

    Installed UE 5.9 forces the default intermediate environment even in GCD
    mode. A different OutputDir only relocates the JSON, not the MSVC inputs.
    """
    started = time.monotonic()
    try:
        status = 'reused' if cached(project,files,context) else 'deferred'
    except (OSError,KeyError,TypeError,ValueError,RuntimeError,subprocess.SubprocessError):
        status = 'unavailable'
    return dict(status=status,seconds=round(time.monotonic()-started,2))


def compiled_unit(project, context, source, token):
    """Build a private one-file clangd view from a real non-unity MSVC compile.

    No UBT invocation or writes to the build tree. Ambiguous/stale inputs skip
    the check. Never use the editor IDE database as a scratch file.
    """
    root = project.parent.resolve()
    engine = Path(context['engine']).resolve()
    relative = source.relative_to(root)
    base = root
    if relative.parts[0] == 'Plugins':
        base = next(p.parent for p in source.parents if p.name == 'Source')
    elif relative.parts[0] != 'Source':
        return None
    folder = base/'Intermediate/Build/Win64'
    # Limit discovery to the installed Editor's Development output.
    candidates = []
    for file in folder.glob('*/UnrealEditor/Development/*/*.cpp.obj.rsp'):
        if file.name.lower() != (source.name+'.obj.rsp').lower() or file.resolve() != file:
            continue
        raw = file.read_bytes()
        encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        lines = raw.decode(encoding).splitlines()
        if not lines or Path(lines[0].strip().strip('"')) != source:
            continue
        if not any(line.startswith('/Yu') for line in lines):
            continue
        candidates.append(file)
    if len(candidates) != 1:
        return None
    servers = []
    for var in ('ProgramFiles','ProgramFiles(x86)'):
        if os.getenv(var):
            servers.extend((Path(os.environ[var])/'Microsoft Visual Studio').glob('*/*/VC/Tools/Llvm/x64/bin/clangd.exe'))
    if os.getenv('LLVM_PATH'):
        servers.append(Path(os.environ['LLVM_PATH'])/'bin/clangd.exe')
    servers.append(Path(os.environ['ProgramFiles'])/'LLVM/bin/clangd.exe')
    server = next((p for p in sorted(servers,reverse=True)
                   if p.is_file() and p.with_name('clang-cl.exe').is_file()), None)
    if not server or not re.fullmatch('[a-f0-9]{32}',token):
        return None
    directory = state.directory(project)/'builds'/(token+'.check')
    directory.mkdir(parents=True,exist_ok=True)
    if not directory.resolve().is_relative_to(root):
        return None
    db = directory/'compile_commands.json'
    # /Y- disables consumption of MSVC's binary PCH. The same UBT-generated /FI
    # headers and module definitions remain available for clang to parse.
    entry = dict(file=str(source), directory=str(engine/'Engine/Source'),
                 command=f'"{server.with_name("clang-cl.exe")}" @"{candidates[0]}" /Y-')
    db.write_text(json.dumps([entry]),encoding='utf-8')
    freeze_responses(db, project, context)
    return dict(database=str(db),clangd=str(server),origin='msvc_snapshot')


def units(receipt):
    rows = json.loads(Path(receipt['database']).read_text('utf-8-sig'))
    return {Path(r['file']).resolve() for r in rows}


def navigation(project,params,resolve):
    try:
        relative = params['SourceFile'].replace('\\','/')
        if not re.fullmatch(r'(Source/|Plugins/.+/Source/)[^:]+\.cpp',relative,re.I):
            return None
        source = (project.parent/relative).resolve(strict=True)
        if not source.is_relative_to(project.parent) or source.relative_to(project.parent).as_posix()!=relative:
            return None
        files = {}
        state.fingerprint(project,inventory=files)
        context = state.build_context(project,resolve(project,params.get('EngineRoot')),params.get('Target'))
        receipt = cached(project,files,context)
        if receipt and source in units(receipt):
            # didChange covers this translation unit. Other inputs and UHT
            # output changes require a fresh language server.
            files.pop(relative,None)
            inputs = [context,files,state.read(project,'build').get('id'),state.read(project,'cpp-index').get('digest')]
            epoch = sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()
            return dict(success=True,receipt=dict(receipt,source=str(source)),sessionKey=epoch)
    except (OSError,KeyError,TypeError,ValueError,RuntimeError,AttributeError,subprocess.SubprocessError):
        pass
    return None


def diagnostic(output, relative):
    errors = re.findall(r'^E\[.*?\]\s+\[([^\]]+)\]\s+Line (\d+):\s*(.+)$',output,re.M)
    # Do not infer syntax from include failures or partial ASTs after UHT changes.
    if not errors or 'All checks completed' not in output:
        return None
    code, line, message = errors[0]
    if not re.fullmatch(r'expected_(?:expression|semi(?:_after_.*)?|unqualified_id|rbrace|rparen|identifier)',code):
        return None
    if any(re.search('include|file_not_found|preamble|pp_|module',e[0]) for e in errors):
        return None
    return dict(kind='syntax',file=relative,line=int(line),code=code,detail=message[:150])


def check_timing(output):
    """Extract only observed milestones. clangd timestamps wrap at midnight."""
    stamps = {}
    for match in re.finditer(r'^I\[(\d\d):(\d\d):(\d\d\.\d+)\] (Building preamble|Building AST|All checks completed)',output,re.M):
        h,m,s,label = match.groups()
        stamps[label] = int(h)*3600 + int(m)*60 + float(s)
    result = {}
    preamble = re.search(r'Built preamble of size (\d+).*? in (\d+(?:\.\d+)?) seconds',output)
    if preamble:
        result.update(preambleBytes=int(preamble[1]),preambleSeconds=float(preamble[2]))
    if 'Building AST' in stamps and 'All checks completed' in stamps:
        result['astAndDiagnosticsSeconds'] = round((stamps['All checks completed']-stamps['Building AST'])%86400,3)
    return result


def check(project,params,files,built,resolve,token):
    start = time.monotonic()
    report = dict(status='unavailable',checked=0)
    try:
        changed = sorted(p for p in files.keys() | built['inputs'].keys() if built['inputs'].get(p)!=files.get(p))
        candidates = [p for p in changed if p in files and p.lower().endswith('.cpp')]
        if not candidates:
            report['status']='no_changed_cpp'
            return report
        context = state.build_context(project,resolve(project,params.get('EngineRoot')),params.get('Target'))
        receipt = cached(project,files,context)
        if not receipt and (built.get('context') != context or
                            rules_key(files,context,True)!=rules_key(built['inputs'],context,True)):
            report['status']='index_deferred'
            return report
        available = units(receipt) if receipt else set()
        report.update(status='not_indexed',changed=len(candidates))
        # One cold UE preamble can already cost more than an incremental UBT
        # invocation. Bound the work to the most recently edited indexed unit.
        for relative in sorted(candidates,key=lambda p:(project.parent/p).stat().st_mtime_ns,reverse=True):
            source = (project.parent/relative).resolve(strict=True)
            if not source.is_relative_to(project.parent):
                continue
            selected = receipt if source in available else compiled_unit(project, context, source, token)
            if not selected:
                continue
            receipt = selected
            report['origin'] = receipt.get('origin','clang_database')
            report['file'] = relative
            log = state.directory(project)/'builds'/f'{token}-{report["checked"]}.clangd.log'
            with log.open('wb') as stream:
                proc = subprocess.run([receipt['clangd'],'--check='+str(source),'--tweaks=none','--check-locations=false',
                                       '--compile-commands-dir='+str(Path(receipt['database']).parent)],
                                      cwd=project.parent,stdout=stream,stderr=subprocess.STDOUT,
                                      creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=75)
            output = log.read_text('utf8',errors='replace')
            report['timing'] = check_timing(output)
            report['checked']+=1
            if (str(receipt['database']).casefold() not in output.casefold()
                    or 'All checks completed' not in output or 'fallback command' in output.lower()):
                report['status']='unconfirmed'
                break
            issue = diagnostic(output,relative)
            if (proc.returncode and issue and report['origin']=='clang_database'
                    and all(p.lower().endswith('.cpp') for p in changed)):
                report.update(status='syntax_error',first=issue)
                break
            if proc.returncode or 'All checks completed, 0 errors' not in output:
                report['status']='advisory'
                break
            report['status']='clean'
            break
    except subprocess.TimeoutExpired:
        report['status']='timeout'
    except (OSError,KeyError,TypeError,ValueError,RuntimeError,subprocess.SubprocessError):
        report['status']='unavailable'
    finally:
        report['seconds']=round(time.monotonic()-start,2)
    return report
