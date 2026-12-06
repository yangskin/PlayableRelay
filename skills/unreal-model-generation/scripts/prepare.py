"""AssetCustoms source preparation. Run in a factory-startup Blender background session."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zlib
import bpy
import numpy as np

ALIASES = {
    'BaseColor': ('basecolor', 'albedo', 'diffuse', 'd', 'base_color'),
    'Normal': ('normal', 'normalgl', 'normaldx', 'n'),
    'ORM': ('orm', 'occlusionroughnessmetallic'),
    'MRO': ('mro', 'mroa'), 'Roughness': ('roughness', 'rough'),
    'Metallic': ('metallic', 'metalness', 'metal'), 'AO': ('ao', 'occlusion', 'ambientocclusion'),
    'MR': ('metallicroughness', 'metallic_roughness')
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_png(path, pixels):
    def chunk(name, data):
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name+data))
    h,w,_ = pixels.shape
    raw = np.rint(np.clip(pixels[::-1], 0, 1)*255).astype('uint8')
    scan = np.pad(raw.reshape(h, 3*w), ((0,0),(1,0))).tobytes()
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B',w,h,8,2,0,0,0))
                     + chunk(b'IDAT', zlib.compress(scan, 4)) + chunk(b'IEND', b''))


def external(folder):
    maps = {}
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in ('.png','.tga','.jpg','.jpeg','.webp','.bmp'):
            continue
        for role, aliases in ALIASES.items():
            if any(re.search(r'(?:^|[_ .-])'+alias+'$', path.stem.lower()) for alias in aliases):
                if role in maps:
                    raise ValueError('Ambiguous '+role+' maps. Isolate one texture set.')
                maps[role] = bpy.data.images.load(str(path.resolve()))
                break
    if not maps:
        raise ValueError('No recognized texture suffixes.')
    if len(maps.keys() & {'MR','ORM','MRO'}) > 1:
        raise ValueError('Choose one packed map convention.')
    return maps


def embedded_glb(path):
    # Read named glTF texture indices. Never follow URLs or external file references.
    with path.open('rb') as src:
        magic, version, length, size, kind = struct.unpack('<4sIII4s', src.read(20))
        if (magic, version, length, kind) != (b'glTF', 2, path.stat().st_size, b'JSON') or size > 32*1024*1024:
            raise ValueError('Invalid GLB header.')
        doc = json.loads(src.read(size))
    if any('uri' in item for key in ('images','buffers') for item in doc.get(key, [])):
        raise ValueError('Use a self-contained GLB with embedded buffer views.')
    if len(doc.get('materials', [])) > 1 or doc.get('skins') or doc.get('animations'):
        raise ValueError('Split the source into static single-material sets first.')
    mat = (doc.get('materials') or [{}])[0]
    if mat.get('alphaMode','OPAQUE') != 'OPAQUE':
        raise ValueError('Transparent materials require a separate blend policy.')
    pbr = mat.get('pbrMetallicRoughness', {})
    indices = {}
    for role, info in [('BaseColor',pbr.get('baseColorTexture')), ('MR',pbr.get('metallicRoughnessTexture')),
                       ('Normal',mat.get('normalTexture')), ('AO',mat.get('occlusionTexture'))]:
        if info:
            if info.get('texCoord',0) or info.get('extensions'):
                raise ValueError('Bake texture transforms and alternate UV sets into UV0 first.')
            indices[role] = doc['textures'][info['index']]['source']
    return indices, pbr, doc


def read_pixels(img, edge):
    img.colorspace_settings.name = 'Non-Color'
    w,h = img.size
    if not w or not h or max(w,h) > 16384:
        raise ValueError('Missing or oversized texture: '+img.name)
    if (w,h) != edge:
        img.scale(*edge)
    raw = np.empty(edge[0]*edge[1]*4, dtype=np.float32)
    img.pixels.foreach_get(raw)
    return raw.reshape(edge[1],edge[0],4)[:,:,:3].copy()


def prepare(args):
    src = args.source.resolve(strict=True)
    out = args.output.resolve()
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,47}', args.name) or not 0 < args.scale <= 10000:
        raise ValueError('Expected an ASCII asset name and positive scale up to 10000.')
    if out.exists():
        raise ValueError('Output already exists. Choose a new directory.')
    if not bpy.app.background:
        raise ValueError('Use a separate background session.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    maps, pbr = {}, {}
    if src.suffix.lower() == '.glb':
        indices,pbr,doc = embedded_glb(src)
        # Assign stable names in a temporary copy to disambiguate repeated image names.
        import tempfile
        with tempfile.TemporaryDirectory() as work:
            for i,item in enumerate(doc.get('images', [])):
                item['name'] = f'AssetMap{i}'
            data = json.dumps(doc).encode()
            data += b' '*(-len(data)%4)
            with src.open('rb') as f:
                f.seek(12)
                f.seek(20 + struct.unpack('<I',f.read(4))[0])
                tail = f.read()
            temp = Path(work)/'source.glb'
            temp.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(data)+len(tail),len(data),b'JSON') + data + tail)
            if 'FINISHED' not in bpy.ops.import_scene.gltf(filepath=str(temp)):
                raise ValueError('GLB import failed.')
            if not args.textures:
                for role,index in indices.items():
                    maps[role] = bpy.data.images[f'AssetMap{index}']
    elif src.suffix.lower() == '.fbx':
        bpy.ops.import_scene.fbx(filepath=str(src), use_image_search=False, use_anim=False)
    else:
        raise ValueError('Expected FBX or GLB.')
    if args.textures:
        maps = external(args.textures)
        pbr = {}
    objects = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.data.polygons]
    if not objects or any(o.type == 'ARMATURE' for o in bpy.context.scene.objects):
        raise ValueError('Expected a static mesh.')
    if any(len(o.material_slots)>1 for o in objects) or len({s.material for o in objects for s in o.material_slots})>1:
        raise ValueError('Split multiple materials before packing.')
    if maps and not all(o.data.uv_layers for o in objects):
        raise ValueError('Textured geometry requires UVs.')
    if src.suffix.lower() == '.fbx' and not maps and any(i.type=='IMAGE' for i in bpy.data.images):
        raise ValueError('Supply a separate FBX texture directory with --textures.')
    edge = max((tuple(img.size) for img in maps.values()), key=lambda wh: wh[0]*wh[1], default=(4,4))
    if min(edge) < 1:
        raise ValueError('Missing texture pixels.')
    ratio = min(1, args.max_size/max(edge))
    edge = tuple(max(1,round(x*ratio)) for x in edge)
    cache = {img:read_pixels(img, edge) for img in set(maps.values())}
    pixels = {k:cache[v] for k,v in maps.items()}
    rgb = np.ones((edge[1], edge[0], 3), dtype=np.float32)
    base = pixels.get('BaseColor',rgb)
    tint = np.array(pbr.get('baseColorFactor',[1,1,1,1])[:3],dtype=np.float32)
    if not np.allclose(tint,1):
        linear = np.where(base<=.04045,base/12.92,((base+.055)/1.055)**2.4)*tint
        base = np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)
    normal = pixels.get('Normal', rgb * np.array([.5,.5,1],dtype=np.float32)).copy()
    if args.normal == 'opengl':
        normal[:,:,1] = 1-normal[:,:,1]
    orm = rgb.copy()
    orm[:,:,1] = 1 if pbr else .5
    orm[:,:,2] = 1 if pbr else 0
    if 'MR' in pixels:
        orm[:,:,1:] = pixels['MR'][:,:,1:]
    if 'ORM' in pixels:
        orm[:] = pixels['ORM']
    if 'MRO' in pixels:
        orm[:] = pixels['MRO'][:,:,::-1]
    for channel, role in enumerate(('AO','Roughness','Metallic')):
        if role in pixels:
            orm[:,:,channel] = pixels[role][:,:,0]
    orm[:,:,1] *= pbr.get('roughnessFactor',1)
    orm[:,:,2] *= pbr.get('metallicFactor',1)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        obj.select_set(True)
        obj.data.materials.clear()
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects)>1:
        bpy.ops.object.join()
    mesh = bpy.context.object
    mesh.name = mesh.data.name = 'SM_'+args.name
    mesh.data.materials.append(bpy.data.materials.new('Slot_'+args.name))
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    mesh.scale = (args.scale,)*3
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    mesh.data.calc_loop_triangles()
    count = len(mesh.data.loop_triangles)
    if not count or args.max_faces and count > args.max_faces:
        raise ValueError(f'Triangle count {count} outside budget. Review before reducing geometry.')
    out.mkdir(parents=True)
    path = out/'mesh.fbx'
    if 'FINISHED' not in bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},
            axis_forward='-Y',axis_up='Z',bake_anim=False,use_triangles=True,mesh_smooth_type='FACE'):
        raise ValueError('FBX export failed.')
    for role, arr in [('BaseColor',base), ('Normal',normal), ('ORM',orm)]:
        write_png(out/(role+'.png'),arr)
    record = dict(schema=1, name=args.name, triangles=count, dimensions_m=list(mesh.dimensions),
                  source_sha256=sha(src), maps=sorted(maps), size=edge, normal='DirectX', layout='ORM',
                  files={p.name:sha(p) for p in out.iterdir()})
    manifest = out/'asset.json'
    manifest.write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(dict(manifest=str(manifest), manifest_sha256=sha(manifest), **record)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--name',required=True)
    parser.add_argument('--textures',type=Path)
    parser.add_argument('--scale',type=float,default=1)
    parser.add_argument('--max-faces',type=int)
    parser.add_argument('--max-size',type=int,choices=(256,512,1024,2048,4096),default=2048)
    parser.add_argument('--normal',choices=('opengl','directx'),default='opengl')
    prepare(parser.parse_args(sys.argv[sys.argv.index('--')+1:]))
