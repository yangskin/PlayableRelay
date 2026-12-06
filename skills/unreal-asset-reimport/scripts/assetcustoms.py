"""Private AssetCustoms worker for the two bound project actions."""
import hashlib
import json
import os
from pathlib import Path
import traceback

import unreal as ue

TOOLS = ue.AssetToolsHelpers.get_asset_tools()
LIB = ue.EditorAssetLibrary
MAT = ue.MaterialEditingLibrary


def import_one(folder, package, suffix):
    task = ue.AssetImportTask()
    task.destination_path, task.destination_name = package.rsplit('/', 1)
    task.filename = str(folder/(task.destination_name+suffix))
    task.automated, task.save, task.replace_existing = True, False, False
    if suffix == '.fbx':
        options = ue.FbxImportUI()
        options.automated_import_should_detect_type = False
        options.import_as_skeletal = options.import_materials = options.import_textures = False
        options.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
        options.static_mesh_import_data.combine_meshes = True
        options.static_mesh_import_data.auto_generate_collision = False
        task.options = options
    TOOLS.import_asset_tasks([task])
    if list(task.imported_object_paths) != [package+'.'+task.destination_name]:
        raise RuntimeError(f'Unexpected imported assets for {package}: {task.imported_object_paths}')
    return ue.load_asset(package)


def import_bundle(cfg, folder):
    paths = cfg['packages']
    if not cfg.get('apply') or any(LIB.does_asset_exist(p) for p in paths.values()):
        raise ValueError('Expected an approved new asset set.')
    mesh = import_one(folder, paths['mesh'], '.fbx')
    if not isinstance(mesh, ue.StaticMesh) or len(mesh.get_editor_property('static_materials')) != 1:
        raise ValueError('Expected one static mesh with a single material slot.')
    triangles = mesh.get_num_triangles(0)
    if triangles != cfg['triangles']:
        raise ValueError(f'LOD0 triangle mismatch: {triangles} versus {cfg["triangles"]}')
    material = TOOLS.create_asset(paths['material'].split('/')[-1], cfg['destination'],
                                  ue.Material, ue.MaterialFactoryNew())
    textures = []
    for i, (role, compression, sampler, links) in enumerate((
        ('BaseColor','TC_DEFAULT','SAMPLERTYPE_COLOR',[('RGB','MP_BASE_COLOR')]),
        ('Normal','TC_NORMALMAP','SAMPLERTYPE_NORMAL',[('RGB','MP_NORMAL')]),
        ('ORM','TC_MASKS','SAMPLERTYPE_MASKS',[('R','MP_AMBIENT_OCCLUSION'),('G','MP_ROUGHNESS'),('B','MP_METALLIC')])
    )):
        texture = import_one(folder, paths[role], '.png')
        texture.set_editor_property('compression_settings', getattr(ue.TextureCompressionSettings,compression))
        texture.set_editor_property('srgb', role == 'BaseColor')
        if texture.get_editor_property('srgb') != (role == 'BaseColor'):
            raise RuntimeError('Texture color space mismatch.')
        textures.append(texture)
        sample = MAT.create_material_expression(material, ue.MaterialExpressionTextureSample, -480, i*320)
        sample.set_editor_property('texture',texture)
        sample.set_editor_property('sampler_type',getattr(ue.MaterialSamplerType,sampler))
        for channel, prop in links:
            if not MAT.connect_material_property(sample, channel, getattr(ue.MaterialProperty, prop)):
                raise RuntimeError('Could not connect '+prop)
    MAT.recompile_material(material)
    mesh.set_material(0,material)
    for asset in [*textures, material, mesh]:
        if not LIB.save_loaded_asset(asset, only_if_is_dirty=False):
            raise RuntimeError('Save failed: '+asset.get_path_name())
    if mesh.get_material(0) != material:
        raise RuntimeError('Material assignment failed.')
    return dict(packages=paths,triangles=triangles,layout='ORM',normal='DirectX')


def export_one(asset, target, exporter, options=None):
    task = ue.AssetExportTask()
    task.object, task.filename, task.exporter = asset, str(target), exporter
    task.automated, task.prompt, task.replace_identical = True, False, False
    if options:
        task.options = options
    if not ue.Exporter.run_asset_export_task(task) or not target.is_file() or not target.stat().st_size:
        raise RuntimeError('Export failed: '+asset.get_path_name())
    with target.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return dict(asset=asset.get_path_name(),path=str(target),sha256=digest)


def export_bundle(cfg, folder):
    mesh = ue.load_asset(cfg['asset'])
    if not isinstance(mesh,ue.StaticMesh):
        raise ValueError('Select a saved static mesh.')
    options = ue.FbxExportOption()
    options.level_of_detail = False
    options.collision = False
    files = [export_one(mesh, folder/'mesh.fbx', ue.StaticMeshExporterFBX(), options)]
    slots, seen = [], set()
    for idx, slot in enumerate(mesh.get_editor_property('static_materials')):
        material = mesh.get_material(idx)
        row = dict(slot=str(slot.material_slot_name), material=material.get_path_name() if material else None,
                   textures=[])
        slots.append(row)
        if isinstance(material,ue.Material):
            for tex in MAT.get_used_textures(material):
                row['textures'].append(tex.get_path_name())
                if tex.get_path_name() in seen or not isinstance(tex,ue.Texture2D):
                    continue
                seen.add(tex.get_path_name())
                path = folder/(str(len(seen))+'_'+tex.get_name()+'.tga')
                files.append(export_one(tex,path,ue.TextureExporterTGA()))
    return dict(files=files,slots=slots)


cfg = json.loads(Path(os.environ['PLAYABLERELAY_ASSET_REQUEST']).read_text('utf-8'))
output = Path(cfg['output'])
try:
    fn = {'import_bundle': import_bundle, 'export_bundle': export_bundle}[cfg['operation']]
    result = dict(status='passed', **fn(cfg,output.parent))
except Exception as exc:
    ue.log_error(traceback.format_exc())
    result = dict(status='failed',error='assetcustoms_failed',message=str(exc))
output.write_text(json.dumps(result,indent=2),encoding='utf-8')
