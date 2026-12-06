"""Offline contract tests for the fixed static mesh reimport worker."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
import tempfile

sys.dont_write_bytecode = True
sys.modules['unreal'] = types.SimpleNamespace()
path = Path(__file__).resolve().parents[1] / 'skills/unreal-asset-reimport/scripts/static_mesh_reimport.py'
spec = importlib.util.spec_from_file_location('relay_static_reimport', path)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class WorkerContract(unittest.TestCase):
    def test_rejects_unknown_or_missing_fields_before_unreal_access(self):
        for request in ({}, {'operation': 'reimport_static_mesh', 'command': 'arbitrary'}):
            with self.assertRaises(ValueError):
                worker.execute(request)

    def test_rejects_invalid_run_id_and_operation(self):
        base = dict(output='ignored', run_id='invalid', operation='reimport_static_mesh',
                    source_fbx='ignored', destination='/Game/Mesh', map='/Game/Map', actors=[])
        with self.assertRaises(ValueError):
            worker.execute(base)
        base.update(run_id='a' * 32, operation='arbitrary')
        with self.assertRaises(ValueError):
            worker.execute(base)

    def test_game_package_rejects_external_or_traversal_paths(self):
        for name in ('/Engine/Mesh', '/Game/../Mesh', '/Game/Asset;evil'):
            with self.assertRaises(ValueError):
                worker.game_file(name, '.uasset')

    def test_missing_source_does_not_touch_unreal(self):
        request = dict(output='ignored', run_id='a' * 32, operation='reimport_static_mesh',
                       source_fbx='missing.fbx', destination='/Game/Mesh', map='/Game/Map', actors=['Actor'])
        with self.assertRaises(ValueError):
            worker.execute(request)

    def test_reordered_slots_require_complete_one_to_one_mapping(self):
        old = ['Deck_Planks', 'Deck_Iron']
        new = ['Deck_Brass', 'Deck_Stone']
        mapping = {'Deck_Stone': 'Deck_Planks', 'Deck_Brass': 'Deck_Iron'}
        self.assertEqual(worker.resolve_slot_order(old, new, mapping)[1], [1, 0])
        for invalid in (None, {'Deck_Stone': 'Deck_Planks'},
                        {'Deck_Stone': 'Deck_Planks', 'Deck_Brass': 'Deck_Planks'}):
            with self.assertRaises(worker.ReimportError) as error:
                worker.resolve_slot_order(old, new, invalid)
            self.assertEqual(error.exception.code, 'slot_mapping_required')
        with self.assertRaises(ValueError):
            worker.resolve_slot_order(old, ['Deck_Brass', 'Deck_Brass'], mapping)

    def test_external_actor_and_object_packages_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker.reject_external_packages(root, '/Game/Maps/RelayStart')
            for kind in ('__ExternalActors__', '__ExternalObjects__'):
                target = root / kind / 'Maps/RelayStart'
                target.mkdir(parents=True)
                with self.assertRaises(worker.ReimportError) as error:
                    worker.reject_external_packages(root, '/Game/Maps/RelayStart')
                self.assertEqual(error.exception.code, 'external_actor_packages_unsupported')
                target.rmdir()


if __name__ == '__main__':
    unittest.main()
