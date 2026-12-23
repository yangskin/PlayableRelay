"""Upgrade an existing managed project runtime without changing client configuration."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import stat
import sys
import tempfile
import tomllib

def extended(path):
    value = os.path.abspath(path)
    if os.name == 'nt' and not value.startswith('\\\\?\\'):
        value = ('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else ('\\\\?\\' + value)
    return value


def checked(root, parts):
    path = extended(root)
    for part in [None, *parts]:
        if part is not None:
            if not part or part in ('.', '..') or part[-1] in '. ' or any(c in part for c in '\\:*?"<>|/'):
                raise ValueError('invalid managed path component')
            path = os.path.join(path, part)
        if os.path.lexists(path):
            info = os.lstat(path)
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                raise ValueError('linked managed path requires inspection')
    return path

SIDECARS = {
    'launcher.py': 'tools/dev_mcp_launcher.py',
    'task_memory_identity.py': 'tools/task_memory_identity.py',
    'ue_project_state.py': 'tools/ue_project_state.py',
    'ue_build_worker.py': 'tools/ue_build_worker.py',
    'ue_cpp_preflight.py': 'tools/ue_cpp_preflight.py',
    'ue_mcp_workflows.py': 'tools/ue_mcp_workflows.py',
    'ue_asset_contract.py': 'tools/ue_asset_contract.py',
    'ue_native_mcp.py': 'tools/ue_native_mcp.py',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_name(name):
    if not isinstance(name, str) or not name or '\\' in name or ':' in name:
        raise ValueError('invalid release manifest path')
    parts = name.split('/')
    if any(not p or p in ('.', '..') or p[-1] in '. ' or any(c in p for c in '<>|?*') for p in parts):
        raise ValueError('invalid release manifest path')
    return parts


def read(root, parts):
    with open(checked(root, parts), 'rb') as stream:
        return stream.read()


def maybe(root, parts):
    path = checked(root, parts)
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as stream:
        return stream.read()


def manifest(root):
    raw = read(root, ['release-manifest.json'])
    data = json.loads(raw.decode('utf-8-sig'))
    if data.get('schema') != 1 or not isinstance(data.get('files'), dict):
        raise ValueError('invalid release manifest')
    seen = set()
    for name, sha in data['files'].items():
        parts = valid_name(name)
        if name.casefold() in seen or not isinstance(sha, str) or len(sha) != 64:
            raise ValueError('invalid or duplicate release manifest entry')
        seen.add(name.casefold())
        if digest(read(root, parts)) != sha.lower():
            raise ValueError('managed runtime conflict or damaged package: ' + name)
    return data, raw


def atomic(path, data):
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.relay-', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


@contextmanager
def project_lock(root):
    import msvcrt
    path = checked(root, ['.playablerelay', 'state', 'mcp-runtime.lock'])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'a+b') as stream:
        stream.seek(0)
        stream.write(b'0')
        stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise ValueError('project MCP runtime is busy; retry after the active update') from exc
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def same_bound_file(configured, expected):
    if not isinstance(configured, str) or not os.path.isabs(configured):
        return False
    try:
        # An existing Windows workspace can have a long, short or redirected root path.
        return os.path.samefile(extended(configured), extended(expected))
    except OSError:
        return False


def check_binding(root, project, lock):
    binding = maybe(root, ['.playablerelay', 'mcp', 'stdio.json'])
    if binding is None:
        servers = tomllib.loads(read(root, ['.codex', 'config.toml']).decode('utf-8-sig'))['mcp_servers']
    else:
        servers = json.loads(binding.decode('utf-8-sig'))['mcpServers']
    editor = servers.get('ue-editor-mcp', {})
    memory = servers.get('project-memory-mcp', {})
    if not same_bound_file(editor.get('env', {}).get('UE_MCP_PROJECT'), project):
        raise ValueError('project MCP binding is missing or belongs to another project; run managed configuration first')
    launcher = checked(root, ['.playablerelay', 'mcp', 'launcher.py'])
    for server in (editor, memory):
        args = server.get('args', [])
        if not isinstance(args, list) or not args or not same_bound_file(args[0], launcher):
            raise ValueError('project MCP client configuration is not managed; preserve it and reconcile manually')
    rev = lock['editor']['revision']
    marker = read(root, ['Plugins', 'UEEditorMCP', '.playablerelay-revision']).decode('utf-8-sig').strip()
    if marker not in (rev + ':ue59-support', rev + ':project-port-v1', rev + ':project-port-v2', rev + ':project-port-v3', rev + ':project-port-v4'):
        raise ValueError('editor plugin is not the compatible managed version; preserve it and reconcile manually')
    for kind in ('editor', 'memory'):
        name = kind + '-' + lock[kind]['revision']
        active = maybe(root, ['.playablerelay', 'mcp', 'generation.json'])
        prefix = ['.playablerelay','mcp']
        if active:
            key = json.loads(active)['generation']
            if not re.fullmatch(r'[0-9a-f]{64}', key):
                raise ValueError('Invalid active MCP generation')
            prefix += ['generations', key]
        marker = read(root, [*prefix, name, '.relay-complete']).decode('utf-8-sig').strip()
        if marker != lock[kind]['revision']:
            raise ValueError('managed MCP source marker does not match the installed lock')


def prepare_migration(root, package, old_lock, new_lock, cache, publish):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import dev_mcp_sources as sources

    def archive(entry):
        name, = valid_name(entry['filename'])
        path = cache / name
        if not path.is_file() or digest(path.read_bytes()) != entry['sha256']:
            raise ValueError('Supply the verified source ZIP in -InstallerDirectory: ' + str(path))
        return path

    key = digest(new_lock)
    old, new = (json.loads(lock.decode('utf-8-sig')) for lock in (old_lock, new_lock))
    base = Path(checked(root, ['.playablerelay','mcp']))
    final = Path(checked(base, ['generations', key]))
    changes = []
    with tempfile.TemporaryDirectory(prefix='.upgrade-', dir=base) as scratch:
        temp = Path(scratch)
        stage = temp / 'generation'
        for kind in ('memory','editor'):
            entry = new[kind]
            if not re.fullmatch(r'[a-f0-9]{40}', entry['revision']):
                raise ValueError('Expected a pinned source revision.')
            folder = stage / (kind + '-' + entry['revision'])
            folder.mkdir(parents=True)
            sources.extract(archive(entry), folder, kind)
            (folder / '.relay-complete').write_text(entry['revision'], 'ascii')
        plugin = Path(checked(root, ['Plugins','UEEditorMCP']))
        before_marker = read(plugin, ['.playablerelay-revision']).decode().strip()
        expected, candidate = temp / 'previous', temp / 'candidate'
        expected.mkdir()
        candidate.mkdir()
        sources.extract(archive(old['editor']), temp / 'old-editor', 'editor')
        sources.plugin(temp / 'old-editor', expected, before_marker)
        suffix = ':project-port-v4' if (Path(package)/'tools/ue_pie_generation.inl').is_file() else ':project-port-v3' if (Path(package)/'tools/ue_pie_observe.inl').is_file() else ':project-port-v2' if (Path(package)/'tools/ue_game_entry.inl').is_file() else ':project-port-v1'
        sources.plugin(folder, candidate, new['editor']['revision'] + suffix)
        before = sources.managed_files(expected)
        if sources.managed_files(plugin) != before:
            raise ValueError('Managed plugin was customized. Reconcile the reported project before migrating.')
        after = sources.managed_files(candidate)
        for relative in sorted(before.keys() | after.keys()):
            if before.get(relative) != after.get(relative):
                parts = list(Path(relative).parts)
                changes.append((['Plugins','UEEditorMCP', *parts], maybe(plugin, parts), maybe(candidate, parts)))
        if old_lock == new_lock:
            return changes
        packages = stage / 'python-packages'
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)+', new['mcp_version']):
            raise ValueError('Expected a pinned MCP SDK version.')
        if publish:
            inventory = '.relay-inventory.json'
            if final.exists():
                expected = json.loads(read(final, [inventory]))
                existing = sources.managed_files(final)
                existing.pop(inventory)
                # Python generates these on import. The launcher uses the pinned sources.
                existing = {k:v for k,v in existing.items() if '__pycache__' not in Path(k).parts}
                if existing != expected:
                    raise ValueError('Previously staged MCP generation differs from its inventory.')
            else:
                uv_lock = json.loads(read(package, ['offline','uv.lock.json']))
                uv = Path(os.environ['LOCALAPPDATA'], 'PlayableRelay/runtimes', 'uv-' + uv_lock['version'], 'uv.exe')
                subprocess.run([str(uv), 'pip','install','--no-index','--no-config','--python',sys.executable,
                                '--target',str(packages),'--find-links', str(stage / ('memory-' + new['memory']['revision']) / 'vendor'),
                                'mcp==' + new['mcp_version']], check=True)
                (packages / '.relay-complete').write_text(new['memory']['revision'], 'ascii')
                entries = {k:v for k,v in sources.managed_files(stage).items() if '__pycache__' not in Path(k).parts}
                (stage / inventory).write_text(json.dumps(entries), 'utf-8')
                final.parent.mkdir(exist_ok=True)
                sources.rename_retry(stage, final)
        selector = ['.playablerelay','mcp','generation.json']
        changes.append((selector, maybe(root, selector), json.dumps({'generation':key}).encode()))
    return changes


def plan(root, project, package, cache=None, publish=False):
    runtime = checked(root, ['.playablerelay', 'runtime'])
    old, old_manifest = manifest(runtime)
    new, new_manifest = manifest(package)
    old_lock = read(runtime, ['offline', 'dev-mcp.lock.json'])
    new_lock = read(package, ['offline', 'dev-mcp.lock.json'])
    check_binding(root, project, json.loads(old_lock.decode('utf-8-sig')))
    changes = []
    marker = read(root, ['Plugins','UEEditorMCP','.playablerelay-revision']).decode().strip()
    if (old_lock != new_lock or ('tools/ue_live_asset.inl' in new['files'] and marker.endswith(':ue59-support'))
            or ('tools/ue_pie_generation.inl' in new['files'] and not marker.endswith(':project-port-v4'))
            or ('tools/ue_pie_observe.inl' in new['files'] and not marker.endswith((':project-port-v3', ':project-port-v4')))
            or ('tools/ue_game_entry.inl' in new['files'] and marker.endswith(':project-port-v1'))):
        cache = Path(cache or Path(os.environ['LOCALAPPDATA'], 'PlayableRelay/downloads'))
        with redirect_stdout(sys.stderr):
            changes = prepare_migration(root, package, old_lock, new_lock, cache, publish)
    names = sorted(set(old['files']) | set(new['files']))
    for name in names:
        parts = valid_name(name)
        before = maybe(runtime, parts)
        after = read(package, parts) if name in new['files'] else None
        if name not in old['files'] and before is not None:
            raise ValueError('new managed runtime file conflicts with an existing file: ' + name)
        if before != after:
            changes.append((['.playablerelay', 'runtime', *parts], before, after))
    for target, source in SIDECARS.items():
        before = maybe(root, ['.playablerelay', 'mcp', target])
        previous = read(runtime, valid_name(source)) if source in old['files'] else None
        after = read(package, valid_name(source)) if source in new['files'] else None
        if before != previous:
            raise ValueError('managed MCP sidecar was customized: ' + target)
        if before != after:
            changes.append((['.playablerelay', 'mcp', target], before, after))
    if old_manifest != new_manifest:
        changes.append((['.playablerelay', 'runtime', 'release-manifest.json'], old_manifest, new_manifest))
    return old, new, changes


def complete(root, journal):
    if journal.get('schema') != 1 or journal.get('operation') not in ('update', 'rollback') or not isinstance(journal.get('entries'), list):
        raise ValueError('invalid update journal')
    manifests = [entry for entry in journal['entries'] if entry.get('path') == ['.playablerelay', 'runtime', 'release-manifest.json']]
    if len(manifests) != 1:
        raise ValueError('update journal is missing its release manifests')
    allowed = {'release-manifest.json'}
    for key in ('before', 'after'):
        sha = manifests[0].get(key)
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
            raise ValueError('invalid release manifest blob')
        raw = read(root, ['.playablerelay', 'state', 'mcp-runtime-blobs', sha])
        if digest(raw) != sha:
            raise ValueError('damaged release manifest blob')
        items = json.loads(raw.decode('utf-8-sig')).get('files', {})
        if not isinstance(items, dict):
            raise ValueError('invalid release manifest blob')
        for name in items:
            valid_name(name)
            allowed.add(name)
    seen = set()
    for entry in journal['entries']:
        parts = entry['path']
        if not isinstance(parts, list) or len(parts) < 3 or not all(isinstance(p, str) for p in parts):
            raise ValueError('invalid update journal path')
        relative = '/'.join(parts[2:])
        valid_name(relative)
        allowed_path = (
            parts[:2] == ['.playablerelay','runtime'] and relative in allowed
            or parts[:2] == ['.playablerelay','mcp'] and relative in {*SIDECARS, 'generation.json'}
            or parts[:2] == ['Plugins','UEEditorMCP'] and (
                relative.startswith('Source/') or relative in ('UEEditorMCP.uplugin','LICENSE','.playablerelay-revision')))
        if not allowed_path:
            raise ValueError('invalid update journal path')
        if '/'.join(parts).casefold() in seen:
            raise ValueError('duplicate update journal path')
        seen.add('/'.join(parts).casefold())
        for sha in (entry['before'], entry['after']):
            if sha is not None and (not isinstance(sha, str) or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha)):
                raise ValueError('invalid update journal digest')
        actual = maybe(root, parts)
        actual_hash = digest(actual) if actual is not None else None
        if actual_hash not in (entry['before'], entry['after']):
            raise ValueError('local customization conflict: ' + '/'.join(parts))
        if entry['after']:
            blob = read(root, ['.playablerelay', 'state', 'mcp-runtime-blobs', entry['after']])
            if digest(blob) != entry['after']:
                raise ValueError('damaged update blob')
    for entry in journal['entries']:
        path = checked(root, entry['path'])
        actual = maybe(root, entry['path'])
        actual_hash = digest(actual) if actual is not None else None
        if actual_hash == entry['after']:
            continue
        if actual_hash != entry['before']:
            raise ValueError('local customization conflict: ' + '/'.join(entry['path']))
        if entry['after']:
            atomic(path, read(root, ['.playablerelay', 'state', 'mcp-runtime-blobs', entry['after']]))
        elif os.path.exists(path):
            os.unlink(path)
    state = checked(root, ['.playablerelay', 'state', 'mcp-runtime-undo.json'])
    if journal['operation'] == 'update':
        atomic(state, json.dumps(journal, ensure_ascii=False).encode('utf-8'))
    elif os.path.exists(state):
        os.unlink(state)
    os.unlink(checked(root, ['.playablerelay', 'state', 'mcp-runtime-pending.json']))


def execute(project, package, action, cache=None):
    root = str(Path(project).resolve(strict=True).parent)
    pending = checked(root, ['.playablerelay', 'state', 'mcp-runtime-pending.json'])
    undo = checked(root, ['.playablerelay', 'state', 'mcp-runtime-undo.json'])
    with project_lock(root):
        if os.path.exists(pending):
            if action == 'plan':
                raise ValueError('unfinished MCP runtime transaction; retry its original update or rollback action to resume')
            transaction = json.loads(Path(pending).read_text(encoding='utf-8'))
            if transaction.get('operation') != action:
                raise ValueError('unfinished MCP runtime transaction; retry its original action to resume')
            complete(root, transaction)
            return {'status': 'resumed', 'operation': action, 'changes': len(transaction['entries'])}
        if action == 'rollback':
            if not os.path.isfile(undo):
                raise ValueError('no MCP runtime update to roll back')
            prior = json.loads(Path(undo).read_text(encoding='utf-8'))
            entries = [{'path': e['path'], 'before': e['after'], 'after': e['before']} for e in prior['entries']]
            journal = {'schema': 1, 'operation': 'rollback', 'entries': entries}
        else:
            old, new, changes = plan(root, project, package, cache, publish=action == "update")
            if action == 'plan':
                return {'status': 'planned', 'fromVersion': old.get('version'), 'toVersion': new.get('version'),
                        'changes': ['/'.join(item[0]) for item in changes]}
            entries = []
            for parts, before, after in changes:
                for data in (before, after):
                    if data is not None:
                        sha = digest(data)
                        path = checked(root, ['.playablerelay', 'state', 'mcp-runtime-blobs', sha])
                        if not os.path.isfile(path) or digest(Path(path).read_bytes()) != sha:
                            atomic(path, data)
                entries.append({'path': parts, 'before': digest(before) if before is not None else None,
                                'after': digest(after) if after is not None else None})
            journal = {'schema': 1, 'operation': 'update', 'entries': entries}
        if not journal['entries']:
            return {'status': 'current', 'changes': 0}
        atomic(pending, json.dumps(journal, ensure_ascii=False).encode('utf-8'))
        complete(root, journal)
        return {'status': 'updated' if action == 'update' else 'rolled-back', 'changes': len(journal['entries'])}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True)
    parser.add_argument('--package', required=True)
    parser.add_argument('--action', required=True, choices=('plan', 'update', 'rollback'))
    parser.add_argument('--cache', type=Path)
    args = parser.parse_args()
    try:
        result = execute(args.project, args.package, args.action, args.cache)
        print(json.dumps(result, ensure_ascii=True))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(json.dumps({'status': 'failed', 'error': 'mcp_runtime_upgrade_failed', 'message': str(exc),
                          'recovery': 'Preserve local changes, inspect the named conflict or lock, then retry.'}, ensure_ascii=True))
        sys.exit(1)
