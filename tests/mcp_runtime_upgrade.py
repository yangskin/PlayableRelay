"""Isolation tests for managed runtime transactions; no network or editor."""
import importlib.util
import json
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('runtime_upgrade', ROOT / 'tools/mcp_runtime_upgrade.py')
upgrade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upgrade)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(value)


def make_release(path, version, files):
    manifest = {'schema': 1, 'version': version, 'files': {name: upgrade.digest(data) for name, data in files.items()}}
    for name, data in files.items():
        put(path / name, data)
    put(path / 'release-manifest.json', json.dumps(manifest).encode())


def main():
    with tempfile.TemporaryDirectory(prefix='relay-runtime-test-') as temp:
        base = Path(temp)
        project = base / 'Game' / 'Game.uproject'
        put(project, b'{}')
        root = project.parent
        old = root / '.playablerelay/runtime'
        candidate = base / 'candidate'
        lock = json.dumps({'editor': {'revision': 'editor1'}, 'memory': {'revision': 'memory1'}}).encode()
        files = {'offline/dev-mcp.lock.json': lock, 'tools/dev_mcp_launcher.py': b'old launcher',
                 'tools/task_memory_identity.py': b'identity', 'tools/ue_mcp_workflows.py': b'old schema',
                 'other.txt': b'old runtime'}
        updated = {**files, 'tools/ue_mcp_workflows.py': b'new schema', 'tools/ue_asset_contract.py': b'new contract',
                   'other.txt': b'new runtime'}
        make_release(old, 'old', files)
        make_release(candidate, 'new', updated)
        mcp = root / '.playablerelay/mcp'
        for target, source in upgrade.SIDECARS.items():
            if source in files:
                put(mcp / target, files[source])
        for kind, rev in (('editor', 'editor1'), ('memory', 'memory1')):
            put(mcp / (kind + '-' + rev) / '.relay-complete', rev.encode())
        put(root / 'Plugins/UEEditorMCP/.playablerelay-revision', b'editor1:ue59-support')
        launcher = str(mcp / 'launcher.py').replace('\\', '\\\\')
        descriptor = str(project).replace('\\', '\\\\')
        config = ('[mcp_servers.ue-editor-mcp]\nargs=["' + launcher + '"]\n'
                  '[mcp_servers.ue-editor-mcp.env]\nUE_MCP_PROJECT="' + descriptor + '"\n'
                  '[mcp_servers.project-memory-mcp]\nargs=["' + launcher + '"]\n').encode()
        put(root / '.codex/config.toml', config)
        other = base / 'other-project' / 'Game.uproject'
        put(other, project.read_bytes())
        assert not upgrade.same_bound_file(str(other), str(project))
        assert not upgrade.same_bound_file(str(base / 'missing.uproject'), str(project))
        assert not upgrade.same_bound_file('Game.uproject', str(project))
        assert upgrade.same_bound_file(str(project), upgrade.extended(str(project.resolve())))
        alias = base / 'same-descriptor.uproject'
        alias.hardlink_to(project)
        assert upgrade.same_bound_file(str(alias), str(project))
        put(old / 'creator-extra.txt', b'keep extra')
        put(root / 'Content/user.uasset', b'keep asset')
        before = upgrade.execute(str(project), str(candidate), 'plan')
        assert before['status'] == 'planned' and '.playablerelay/mcp/ue_asset_contract.py' in before['changes']
        assert upgrade.execute(str(project), str(candidate), 'update')['status'] == 'updated'
        assert (mcp / 'ue_mcp_workflows.py').read_bytes() == b'new schema'
        assert (mcp / 'ue_asset_contract.py').read_bytes() == b'new contract'
        assert upgrade.execute(str(project), str(candidate), 'rollback')['status'] == 'rolled-back'
        assert not (mcp / 'ue_asset_contract.py').exists()
        assert (mcp / 'ue_mcp_workflows.py').read_bytes() == b'old schema'
        assert upgrade.execute(str(project), str(candidate), 'update')['status'] == 'updated'
        assert (root / '.codex/config.toml').read_bytes() == config
        assert (old / 'creator-extra.txt').read_bytes() == b'keep extra'
        assert (root / 'Content/user.uasset').read_bytes() == b'keep asset'
        assert upgrade.execute(str(project), str(candidate), 'rollback')['status'] == 'rolled-back'
        put(mcp / 'ue_asset_contract.py', b'creator owned')
        try:
            upgrade.execute(str(project), str(candidate), 'update')
            raise AssertionError('unmanaged sidecar was overwritten')
        except ValueError as exc:
            assert 'customized' in str(exc)
        assert (mcp / 'ue_asset_contract.py').read_bytes() == b'creator owned'
        (mcp / 'ue_asset_contract.py').unlink()
        original_atomic = upgrade.atomic
        injected = [False]
        def interrupted(path, data):
            if path.endswith('ue_mcp_workflows.py') and not injected[0]:
                injected[0] = True
                raise OSError('simulated interruption')
            return original_atomic(path, data)
        upgrade.atomic = interrupted
        try:
            upgrade.execute(str(project), str(candidate), 'update')
            raise AssertionError('interruption did not happen')
        except OSError:
            pass
        finally:
            upgrade.atomic = original_atomic
        pending = root / '.playablerelay/state/mcp-runtime-pending.json'
        pending_before = pending.read_bytes()
        try:
            upgrade.execute(str(project), str(candidate), 'plan')
            raise AssertionError('plan resumed an unfinished transaction')
        except ValueError as exc:
            assert 'unfinished' in str(exc)
        assert pending.read_bytes() == pending_before
        assert upgrade.execute(str(project), str(candidate), 'update')['status'] == 'resumed'
        assert (mcp / 'ue_mcp_workflows.py').read_bytes() == b'new schema'
        injected[0] = False
        upgrade.atomic = interrupted
        try:
            upgrade.execute(str(project), str(candidate), 'rollback')
            raise AssertionError('rollback interruption did not happen')
        except OSError:
            pass
        finally:
            upgrade.atomic = original_atomic
        assert upgrade.execute(str(project), str(candidate), 'rollback')['status'] == 'resumed'
        assert (mcp / 'ue_mcp_workflows.py').read_bytes() == b'old schema'
        put(pending, b'{broken')
        try:
            upgrade.execute(str(project), str(candidate), 'update')
            raise AssertionError('corrupt journal accepted')
        except ValueError:
            pass
        assert pending.read_bytes() == b'{broken'
        pending.unlink()
        # Change the sidecar after the global preflight but before its write.
        changed = [False]
        def concurrent(path, data):
            result = original_atomic(path, data)
            if path.endswith('other.txt') and not changed[0]:
                changed[0] = True
                put(mcp / 'ue_mcp_workflows.py', b'user edit during update')
            return result
        upgrade.atomic = concurrent
        try:
            upgrade.execute(str(project), str(candidate), 'update')
            raise AssertionError('concurrent edit was overwritten')
        except ValueError as exc:
            assert 'conflict' in str(exc)
        finally:
            upgrade.atomic = original_atomic
        assert (mcp / 'ue_mcp_workflows.py').read_bytes() == b'user edit during update'
        assert pending.exists()
    print('MCP_RUNTIME_TRANSACTION_OK')


if __name__ == '__main__':
    main()
