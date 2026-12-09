"""Offline contract and byte-rollback checks for the internal animation backend."""
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

unreal = types.ModuleType('unreal')
class Skeleton: pass
class SkeletalMesh: pass
class AnimSequence: pass
unreal.Skeleton, unreal.SkeletalMesh, unreal.AnimSequence = Skeleton, SkeletalMesh, AnimSequence
sys.modules['unreal'] = unreal
spec = importlib.util.spec_from_file_location('animation_reimport', Path(__file__).resolve().parents[1] / 'skills/unreal-asset-reimport/scripts/animation_reimport.py')
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)

class ContractTests(unittest.TestCase):
    def test_main_preserves_host_run_id(self):
        with tempfile.TemporaryDirectory() as root:
            request_path = Path(root) / 'request.json'
            output_path = Path(root) / 'output.json'
            run_id = 'a' * 32
            request_path.write_text(json.dumps({'output': str(output_path), 'run_id': run_id}), encoding='utf-8')
            with patch.dict(os.environ, {'PLAYABLERELAY_ASSET_REQUEST': str(request_path)}), \
                    patch.object(backend, 'run', return_value={'status': 'passed'}), \
                    patch.object(unreal, 'log', create=True):
                backend.main()
            self.assertEqual(json.loads(output_path.read_text(encoding='utf-8'))['run_id'], run_id)

    def test_rejects_invalid_run_id(self):
        with self.assertRaises(backend.RequestError) as error:
            backend.run({'run_id': '../bad'})
        self.assertEqual(error.exception.code, 'invalid_run_id')

    def test_rejects_invalid_asset_path(self):
        for value in ('/Game/../outside', '/Engine/A', '/Game/A.B', 'Game/A'):
            with self.subTest(value=value), self.assertRaises(backend.RequestError) as error:
                backend.asset_path(value, 'destination')
            self.assertEqual(error.exception.code, 'invalid_asset_path')

    def test_hyphenated_asset_path(self):
        package = '/Game/Relay-QA/SK_Deck-Test'
        self.assertEqual(backend.asset_path(package, 'destination'), package)

    def test_package_snapshot_streams_hashes_and_detects_changes(self):
        with tempfile.TemporaryDirectory() as root:
            original = Path(root) / 'old.uasset'
            new = Path(root) / 'new.uasset'
            original.write_bytes(b'creator bytes')
            snapshot = backend.capture_files([original, new])
            original.write_bytes(b'partial save')
            new.write_bytes(b'generated')
            changed = backend.capture_files([original, new])
            self.assertNotEqual(snapshot[original], changed[original])
            self.assertIsNone(snapshot[new])
            self.assertIsNotNone(changed[new])

    def test_missing_source_fails_before_unreal_mutation(self):
        with self.assertRaises(backend.RequestError) as error:
            backend.run({'operation': 'reimport_animation', 'source_fbx': 'missing.fbx', 'destination': '/Game/AN'})
        self.assertEqual(error.exception.code, 'source_not_found')

    def test_existing_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / 'source.fbx'
            source.write_bytes(b'fixture')
            with patch.object(unreal, 'load_asset', return_value=object(), create=True):
                with self.assertRaises(backend.RequestError) as error:
                    backend.run({'operation': 'import_skeletal', 'source_fbx': str(source), 'destination': '/Game/SK'})
            self.assertEqual(error.exception.code, 'destination_exists')

    def test_import_exception_is_exposed_to_transaction_host(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            source = root / 'source.fbx'
            source.write_bytes(b'fixture')
            files = {name: root / (name + '.uasset') for name in ('AN', 'Skeleton', 'Mesh')}
            for path in files.values():
                path.write_bytes(b'original-' + path.stem.encode())

            class Asset:
                def __init__(self, name): self.name = name
                def get_path_name(self): return '/Game/' + self.name + '.' + self.name
            class TestSkeleton(Skeleton, Asset): pass
            class TestMesh(SkeletalMesh, Asset):
                def get_editor_property(self, name): return skeleton
            class TestAnimation(AnimSequence, Asset):
                def get_editor_property(self, name): return skeleton
            skeleton, mesh, animation = TestSkeleton('Skeleton'), TestMesh('Mesh'), TestAnimation('AN')
            class Component:
                def set_skeletal_mesh(self, mesh): pass
                def get_bone_index(self, name): return 0
            class ImportUI:
                pass
            def import_tasks(tasks):
                files['AN'].write_bytes(b'damaged')
                raise RuntimeError('simulated importer failure')
            assets = types.SimpleNamespace(import_asset_tasks=import_tasks)
            types_enum = types.SimpleNamespace(FBXIT_SKELETAL_MESH=1, FBXIT_ANIMATION=2)
            request = {'operation': 'reimport_animation', 'source_fbx': str(source),
                       'destination': '/Game/AN', 'skeleton': '/Game/Skeleton',
                       'skeletal_mesh': '/Game/Mesh', 'bone': 'Hinge', 'sample_time': 0.5}
            lookup = {'/Game/AN': animation, '/Game/Skeleton': skeleton, '/Game/Mesh': mesh}
            package_path = lambda name: files[name.rsplit('/', 1)[-1]]
            changes = {'load_asset': lambda name: lookup[name], 'SkeletalMeshComponent': Component,
                       'AssetImportTask': types.SimpleNamespace, 'FbxImportUI': ImportUI,
                       'FBXImportType': types_enum,
                       'AssetToolsHelpers': types.SimpleNamespace(get_asset_tools=lambda: assets)}
            with patch.multiple(unreal, create=True, **changes), patch.object(backend, 'package_file', side_effect=package_path):
                with self.assertRaisesRegex(RuntimeError, 'simulated importer failure'):
                    backend.run(request)
            self.assertEqual(files['AN'].read_bytes(), b'damaged')
            self.assertEqual(files['Mesh'].read_bytes(), b'original-Mesh')
            self.assertEqual(files['Skeleton'].read_bytes(), b'original-Skeleton')

if __name__ == '__main__':
    unittest.main()
