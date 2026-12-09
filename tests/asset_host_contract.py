"""Exercise saved-asset validation and interrupted package recovery without an editor."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import ue_asset_process as host
from ue_asset_contract import schema, validate


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    project = root / 'Test.uproject'
    project.write_text('{}')
    mesh = root / 'Content/Art/Deck.uasset'
    mesh.parent.mkdir(parents=True)
    mesh.write_bytes(b'creator mesh')
    source = root / 'deck.fbx'
    source.write_bytes(b'test fixture')
    request = dict(source_fbx=str(source), destination='/Game/Art/Deck', map='/Game/Maps/Level',
                   actors=['/Game/Maps/Level.Level:PersistentLevel.Deck'])
    validate('reimport-static-mesh', request)
    validate('reimport-static-mesh', dict(request, actors=[], destination='/Game/Art-Set/Deck-A'))
    assert schema('import-animation')['additionalProperties'] is False
    sample = {'asset':'/Game/Art/Idle', 'bone':'Hinge', 'time':0.5}
    validate('snapshot-asset-state', {'assets':[sample['asset']], 'animation_samples':[sample]})
    try:
        validate('snapshot-asset-state', {'assets':['/Game/Art/Other'], 'animation_samples':[sample]})
    except ValueError as exc:
        assert 'animation package' in str(exc)
    else:
        raise AssertionError('A sample on an unselected asset was silently dropped.')
    for invalid in (dict(request, output=str(root/'outside')), dict(request, destination='/Game/../Art/Deck')):
        try:
            validate('reimport-static-mesh', invalid)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid asset request accepted.')
    request_path = root/'input.json'
    request_path.write_text(json.dumps(dict(request, _relay_action='reimport-static-mesh')))
    sidecar = mesh.with_suffix('.uexp')
    def stop_during_save(command, **kwargs):
        config = json.loads(Path(kwargs['env']['PLAYABLERELAY_ASSET_REQUEST']).read_text())
        assert config['operation'] == 'reimport_static_mesh'
        script_arg = next(arg for arg in command if arg.startswith('-ExecutePythonScript='))
        assert script_arg.endswith('/static_mesh_reimport.py') and '\\' not in script_arg
        mesh.write_bytes(b'interrupted')
        sidecar.write_bytes(b'incomplete')
        raise OSError('Lost the editor during save')
    with patch.object(host.subprocess, 'run', stop_during_save):
        failed = host.execute(project, root/'TestEditor.exe', request_path)
    assert failed['error'] == 'asset_editor_failed' and failed['originalPackagesRestored']
    assert mesh.read_bytes() == b'creator mesh' and not sidecar.exists()
    log = root/'editor.log'
    log.write_text("Message dialog closed: The game module 'Test' could not be found. Please ensure that this module exists and that it is compiled.")
    assert host.missing_project_modules(log)
    log.write_text('LogDerivedDataCache: Pak cache file not found, will not use a pak cache.')
    assert not host.missing_project_modules(log)
    base = root/'Saved/PlayableRelay/AssetOperations'
    run_id = failed['runId']
    (base/run_id/'receipt.json').unlink()
    (base/'pending.json').write_text(json.dumps({'runId':run_id,'action':'reimport-static-mesh'}))
    mesh.write_bytes(b'unknown state')
    assert host.execute(project, root/'TestEditor.exe', request_path)['error'] == 'asset_recovery_required'
    inspected = host.recover(project, base, {'run_id':run_id})
    assert inspected['state'] == 'inspection' and inspected['plan'] == 'restore_original_packages'
    apply = {'run_id':run_id,'mode':'apply','observed_sha256':inspected['observed_sha256']}
    mesh.write_bytes(b'changed after inspection')
    assert host.recover(project, base, apply)['error'] == 'asset_recovery_state_changed'
    assert mesh.read_bytes() == b'changed after inspection'
    apply['observed_sha256'] = host.recover(project, base, {'run_id':run_id})['observed_sha256']
    assert host.recover(project, base, apply)['state'] == 'recovered'
    assert mesh.read_bytes() == b'creator mesh' and not (base/'pending.json').exists()
    record = base/'pending.json'
    host.publish_record(record, {'runId':'original'})
    try:
        host.publish_record(record, {'runId':'other'}, exclusive=True)
    except FileExistsError:
        pass
    else:
        raise AssertionError('An active write lost ownership of its recovery record.')
    with patch.object(host.os, 'replace', side_effect=OSError('interrupted publish')):
        try:
            host.publish_record(record, {'runId':'next'})
        except OSError:
            pass
        else:
            raise AssertionError('Expected record publication to fail.')
    assert json.loads(record.read_text()) == {'runId':'original'}
print('SAVED_ASSET_HOST_OK')
