"""Internal UE 5.9 Python backend. Invoke only through the project-bound MCP action."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import unreal


class RequestError(Exception):
    def __init__(self, code, message, recovery):
        super().__init__(message)
        self.code, self.recovery = code, recovery


def fail(code, message, recovery):
    raise RequestError(code, message, recovery)


def asset_path(value, field):
    if not isinstance(value, str) or not re.fullmatch(r'/Game/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+', value):
        fail('invalid_asset_path', field + ' must be a /Game package path.', 'Use a valid project asset path.')
    return value


def object_path(obj):
    return obj.get_path_name().split('.')[0] if obj else None


def package_file(package):
    root = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())).resolve()
    result = root.joinpath(*package[len('/Game/'):].split('/')).with_suffix('.uasset')
    if os.path.commonpath((str(root), str(result.resolve()))) != str(root):
        fail('invalid_asset_path', 'Asset path escapes project content.', 'Select a project asset path.')
    return result


def capture_files(paths):
    """Hash package bytes incrementally; the host owns the recovery copies."""
    result = {}
    for path in paths:
        if not path.is_file():
            result[path] = None
            continue
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
        result[path] = digest.hexdigest()
    return result


def package_files(package):
    asset = package_file(package)
    return [asset] + [asset.with_suffix(suffix) for suffix in ('.uexp', '.ubulk', '.uptnl')]


def run(request):
    if not isinstance(request, dict):
        fail('invalid_request', 'Request must be an object.', 'Supply the documented request fields.')
    allowed = {'operation', 'source_fbx', 'destination', 'skeleton', 'skeletal_mesh', 'bone', 'sample_time', 'output', 'run_id'}
    if set(request) - allowed:
        fail('invalid_request', 'Unknown request field.', 'Remove unsupported fields.')
    run_id = request.get('run_id')
    if run_id is not None and (not isinstance(run_id, str) or not re.fullmatch(r'[0-9a-f]{32}', run_id)):
        fail('invalid_run_id', 'run_id must be 32 lowercase hexadecimal characters.', 'Use the host-provided run identifier.')
    operation = request.get('operation')
    if operation not in ('import_skeletal', 'import_animation', 'reimport_animation'):
        fail('invalid_operation', 'Unsupported operation.', 'Select a named import action.')
    source = request.get('source_fbx')
    if not isinstance(source, str) or not os.path.isabs(source) or not source.lower().endswith('.fbx') or not os.path.isfile(source):
        fail('source_not_found', 'Source FBX is missing or invalid.', 'Provide an existing absolute .fbx file.')
    destination = asset_path(request.get('destination'), 'destination')
    existing = unreal.load_asset(destination)
    if operation == 'reimport_animation':
        if not isinstance(existing, unreal.AnimSequence):
            fail('animation_not_found', 'The destination must be an existing animation.', 'Choose the animation to reimport.')
    elif existing or unreal.EditorAssetLibrary.does_asset_exist(destination) or any(path.exists() for path in package_files(destination)):
        fail('destination_exists', 'Destination already exists.', 'Select an unused destination.')
    skeleton = mesh = None
    bone = request.get('bone')
    seconds = request.get('sample_time')
    if operation != 'import_skeletal':
        skeleton_path = asset_path(request.get('skeleton'), 'skeleton')
        mesh_path = asset_path(request.get('skeletal_mesh'), 'skeletal_mesh')
        skeleton, mesh = unreal.load_asset(skeleton_path), unreal.load_asset(mesh_path)
        if not isinstance(skeleton, unreal.Skeleton) or not isinstance(mesh, unreal.SkeletalMesh):
            fail('dependency_not_found', 'Expected an existing skeleton and skeletal mesh.', 'Choose the original mesh and skeleton.')
        if object_path(mesh.get_editor_property('skeleton')) != skeleton_path:
            fail('skeleton_mismatch', 'Mesh does not use the selected skeleton.', 'Select its original skeleton.')
        if existing and object_path(existing.get_editor_property('skeleton')) != skeleton_path:
            fail('skeleton_mismatch', 'Animation does not use the selected skeleton.', 'Select its original skeleton.')
        if not isinstance(bone, str) or not bone or isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds < 0:
            fail('invalid_sample', 'A bone and nonnegative sample time are required.', 'Specify an existing bone and time in seconds.')
        component = unreal.SkeletalMeshComponent()
        component.set_skeletal_mesh(mesh)
        if component.get_bone_index(bone) < 0:
            fail('bone_not_found', 'The selected bone is absent from the mesh.', 'Inspect the skeleton and choose an existing bone.')
    watched = package_files(destination)
    if operation == 'import_skeletal':
        watched.extend(package_files(destination + '_Skeleton'))
        if unreal.EditorAssetLibrary.does_asset_exist(destination + '_Skeleton') or any(path.exists() for path in watched[4:]):
            fail('destination_exists', 'Generated skeleton destination exists.', 'Select an unused destination.')
    else:
        watched.extend(package_files(skeleton_path) + package_files(mesh_path))
    before = capture_files(watched)
    if operation == 'reimport_animation' and before[watched[0]] is None:
        fail('asset_not_saved', 'Existing animation has no saved package.', 'Save the animation and retry.')
    if operation != 'import_skeletal' and any(before[watched[index]] is None for index in (4, 8)):
        fail('asset_not_saved', 'Mesh or skeleton has no saved package.', 'Save the selected dependencies and retry.')
    try:
        task = unreal.AssetImportTask()
        task.filename = source
        task.destination_path, task.destination_name = destination.rsplit('/', 1)
        task.automated, task.save = True, False
        task.replace_existing = operation == 'reimport_animation'
        task.replace_existing_settings = False
        options = unreal.FbxImportUI()
        options.automated_import_should_detect_type = False
        options.import_as_skeletal = True
        options.import_materials = False
        options.import_textures = False
        options.create_physics_asset = False
        options.import_animations = operation != 'import_skeletal'
        options.mesh_type_to_import = (unreal.FBXImportType.FBXIT_SKELETAL_MESH if operation == 'import_skeletal'
                                       else unreal.FBXImportType.FBXIT_ANIMATION)
        if skeleton:
            options.import_mesh = False
            options.skeleton = skeleton
        task.options = options
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        result = unreal.load_asset(destination)
        expected_type = unreal.SkeletalMesh if operation == 'import_skeletal' else unreal.AnimSequence
        if not isinstance(result, expected_type) or destination not in [str(p).split('.')[0] for p in task.imported_object_paths]:
            fail('import_failed', 'The expected asset was not imported.', 'Inspect the FBX and editor log; retry in isolation.')
        if operation == 'import_skeletal':
            skeleton = result.get_editor_property('skeleton')
            if not skeleton:
                fail('import_failed', 'Imported mesh has no skeleton.', 'Inspect the FBX skeleton.')
            response = {'asset': destination, 'skeleton': object_path(skeleton),
                        'skeletal_mesh': destination,
                        'materials': [object_path(m.material_interface) for m in result.get_editor_property('materials')]}
            if object_path(skeleton) != destination + '_Skeleton':
                fail('unexpected_import', 'Unexpected generated skeleton path.', 'Use an isolated, compatible FBX.')
            if not unreal.EditorAssetLibrary.save_loaded_asset(skeleton, only_if_is_dirty=False):
                fail('save_failed', 'Could not save the new skeleton.', 'Check project permissions and retry.')
        else:
            if object_path(result.get_editor_property('skeleton')) != skeleton_path:
                fail('skeleton_mismatch', 'Imported animation changed skeleton.', 'Use a compatible FBX and the original skeleton.')
            length = float(result.get_play_length())
            if not math.isfinite(length) or length <= 0 or seconds > length:
                fail('invalid_sample', 'Sample time exceeds the imported animation duration.', 'Choose a time within the imported duration.')
            pose = unreal.AnimationLibrary.get_bone_pose_for_time(result, bone, float(seconds), False)
            q, v = pose.rotation, pose.translation
            response = {'asset': destination, 'skeleton': skeleton_path, 'skeletal_mesh': mesh_path,
                        'materials': [object_path(m.material_interface) for m in mesh.get_editor_property('materials')],
                        'length_seconds': length, 'sample': {'bone': bone, 'time': float(seconds),
                        'translation': [v.x, v.y, v.z], 'rotation': [q.x, q.y, q.z, q.w]}}
        if not unreal.EditorAssetLibrary.save_loaded_asset(result, only_if_is_dirty=False):
            fail('save_failed', 'Could not save the imported asset.', 'Check project permissions and retry.')
        if operation != 'import_skeletal' and capture_files(watched[4:]) != {path: before[path] for path in watched[4:]}:
            fail('dependency_changed', 'Mesh or skeleton package changed.', 'Restore the originals and inspect the FBX.')
        return {'status': 'passed', 'operation': operation, 'run_id': run_id, **response}
    except Exception:
        # The isolated host restores its on-disk transaction copies on failure.
        raise


def main():
    request_file = os.environ['PLAYABLERELAY_ASSET_REQUEST']
    with open(request_file, encoding='utf-8-sig') as stream:
        request = json.load(stream)
    output = request['output']
    try:
        result = run(request)
    except RequestError as error:
        result = {'status': 'failed', 'error': error.code, 'message': str(error), 'recovery': error.recovery}
    except Exception as error:
        result = {'status': 'failed', 'error': 'asset_operation_failed', 'message': str(error),
                  'recovery': 'Inspect the editor log and retry in an isolated project.'}
    if isinstance(request, dict) and isinstance(request.get('run_id'), str):
        result['run_id'] = request['run_id']
    with open(output, 'w', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False)
    unreal.log('RELAY_ANIMATION_ASSET status=' + result['status'])


if __name__ == '__main__':
    main()
