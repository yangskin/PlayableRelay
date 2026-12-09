"""Reimport an FBX with different bounds in an explicitly supplied disposable UE fixture."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from multi_project import action, connect


async def verify(project, engine, mesh, fbx, mapping):
    async with connect(project) as session:
        opened = (await action(session, 'project.open_editor', EngineRoot=str(engine), Mode='offscreen'))['receipt']
        identity = await action(session, 'editor.get_project_identity')
        assert Path(identity['project_file']).samefile(project) and identity['pid'] == opened['pid']
        may_close = False
        try:
            selection = dict(map=identity['editor_map'], assets=[mesh], find_mesh_instances=True)
            before = (await action(session, 'project.snapshot_asset_state', **selection))['receipt']['result']
            actors = sorted({item['actor'] for item in before['mesh_instances']})
            params = dict(map=selection['map'], destination=mesh, source_fbx=str(fbx), actors=actors)
            if mapping:
                params['slot_mapping'] = mapping
            receipt = (await action(session, 'project.reimport_static_mesh', **params))['receipt']
            after = (await action(session, 'project.snapshot_asset_state', **selection))['receipt']['result']
            original, updated = before['assets'][0], after['assets'][0]
            assert updated['bounds'] != original['bounds'], 'Supply an FBX fixture with different bounds.'
            for key in ('path', 'materials', 'imported_slots', 'collision_mode', 'simple_collision_count'):
                assert original[key] == updated[key], (key, original[key], updated[key])
            assert set(before['dirty_packages']).issubset(after['dirty_packages'])
            added = sorted(set(after['dirty_packages']) - set(before['dirty_packages']))
            assert added == receipt['result']['additionalDirtyPackages']
            may_close = not after['dirty_packages']
            assert before['mesh_instances'] == after['mesh_instances']
            assert receipt['result']['preservedSharedSlots']
            return {'status': 'passed', 'actors': len(actors), 'collision': updated['simple_collision_count'],
                    'bounds': updated['bounds'], 'additionalDirtyPackages': added,
                    'editorPid': opened['pid'], 'report': receipt['report']}
        finally:
            if opened['status'] == 'started' and may_close:
                await action(session, 'editor.request_shutdown', expected_pid=opened['pid'], force=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--engine', required=True, type=Path)
    parser.add_argument('--mesh', required=True)
    parser.add_argument('--fbx', required=True, type=Path)
    parser.add_argument('--slot-mapping', type=json.loads)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(verify(args.project.resolve(strict=True), args.engine.resolve(strict=True),
                                        args.mesh, args.fbx.resolve(strict=True), args.slot_mapping)), indent=2))
