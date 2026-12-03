"""Create editable Blender sources and reproducible bridge interchange files.

Run with Blender: blender -b -t 2 --python make_bridge.py -- <output directory>.
Coordinates are metres, +X forward, +Y across, +Z up, hinge at the origin.
"""
import json
import math
import os
import sys
import bpy
from mathutils import Vector

out = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
config_path = os.environ.get('RELAY_BRIDGE_CANDIDATE_CONFIG')
with open(config_path, encoding='utf-8-sig') if config_path else open(os.devnull, encoding='utf-8') as f:
    config = json.load(f) if config_path else {}
exports = os.path.join(out, 'Exports')
os.makedirs(exports, exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.render.engine = 'CYCLES'
scene.cycles.samples = 16


def material(name, colour, metallic=0.0, roughness=0.65):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*colour, 1.0)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*colour, 1.0)
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    return mat


wood_color = config.get('base_color', (0.31, 0.12, 0.045))
if config.get('action') == 'generated' and not config.get('reference_image'):
    brief = config.get('brief', '').lower()
    if any(term in brief for term in ('石', 'stone', '灰', 'gray')):
        wood_color = (0.40, 0.44, 0.48)
    elif any(term in brief for term in ('金', 'gold', '暖', 'warm')):
        wood_color = (0.50, 0.27, 0.08)
    elif any(term in brief for term in ('深', 'dark')):
        wood_color = (0.12, 0.09, 0.07)
    elif any(term in brief for term in ('木', 'wood')):
        wood_color = (0.31, 0.12, 0.045)
    else:
        raise ValueError('Brief must contain a supported wood, stone, gold, warm, gray or dark descriptor')
if config.get('reference_image'):
    image = bpy.data.images.load(config['reference_image'], check_existing=False)
    try:
        count = int(image.size[0]) * int(image.size[1])
        if not count:
            raise ValueError('Reference image has no pixels')
        sample_step = max(1, count // 4096)
        sampled = [[image.pixels[i*4+c] for c in range(3)] for i in range(0,count,sample_step)]
        wood_color = tuple(sum(row[c] for row in sampled)/len(sampled) for c in range(3))
    finally:
        bpy.data.images.remove(image)
wood = material('Deck_Planks', wood_color)
wood_alt = material('Deck_Planks_Warm', (0.45, 0.22, 0.08))
metal = material('Deck_Iron', (0.09, 0.12, 0.15), 0.75, 0.35)
stone = material('Deck_Stone', (0.48, 0.39, 0.28))
gold = material('Deck_Brass', (0.63, 0.38, 0.09), 0.65, 0.34)


def box(verts, faces, slots, centre, size, slot):
    x, y, z = centre
    sx, sy, sz = (v / 2 for v in size)
    base = len(verts)
    verts.extend([(x+dx*sx,y+dy*sy,z+dz*sz) for dx,dy,dz in
                  [(-1,-1,-1),(-1,-1,1),(-1,1,-1),(-1,1,1),(1,-1,-1),(1,-1,1),(1,1,-1),(1,1,1)]])
    for inds in [(0,2,6,4),(1,5,7,3),(0,4,5,1),(2,3,7,6),(0,1,3,2),(4,6,7,5)]:
        faces.append(tuple(base+i for i in inds))
        slots.append(slot)


def deck(name, mats, style):
    verts, faces, indices = [], [], []
    # Structural deck exactly 6 x 2 m, hinge at x=0.
    box(verts, faces, indices, (3,0,-0.08), (6,2,0.16), 0)
    if config.get('action') == 'placeholder':
        mesh = bpy.data.meshes.new(name + '_Mesh')
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        for mat in mats: mesh.materials.append(mat)
        return obj
    for i in range(12):
        box(verts, faces, indices, ((i+.5)*.5,0,0.025), (.485,1.92,.05), 0)
    for x in (.18, 1.6, 3, 4.4, 5.82):
        box(verts, faces, indices, (x,0,.061), (.08,1.96,.024), 1)
    for y in (-.94,.94):
        box(verts, faces, indices, (3,y,.11), (5.96,.08,.20), 1)
    if style == 2:
        # Thin crossbars make the second silhouette distinct without changing the footprint.
        for x in (1.0,2.0,4.0,5.0):
            box(verts, faces, indices, (x,0,.085), (.035,1.85,.035), 1)
    mesh = bpy.data.meshes.new(name + '_Mesh')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for mat in mats:
        mesh.materials.append(mat)
    for polygon, index in zip(mesh.polygons, indices):
        polygon.material_index = index
    uv = mesh.uv_layers.new(name='UVMap')
    for polygon in mesh.polygons:
        for index, loop in enumerate(polygon.loop_indices):
            uv.data[loop].uv = ((0,0),(1,0),(1,1),(0,1))[index % 4]
    obj['hinge'] = 'origin, +X forward, local Y rotation'
    obj['design_dimensions_m'] = '6 x 2'
    return obj


v1 = deck('Deck_V1_WoodIron', [wood, metal], 1)
v2 = deck('Deck_V2_StoneBrass', [stone, gold], 2)
rig_data = bpy.data.armatures.new('DrawbridgeRig')
rig = bpy.data.objects.new('DrawbridgeRig', rig_data)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bone = rig.data.edit_bones.new('Hinge')
bone.head = (0,0,0)
bone.tail = (0,1,0)
bpy.ops.object.mode_set(mode='OBJECT')
for obj in (v1,v2):
    group = obj.vertex_groups.new(name='Hinge')
    group.add(list(range(len(obj.data.vertices))), 1.0, 'REPLACE')
    mod = obj.modifiers.new('Hinge_Deform', 'ARMATURE')
    mod.object = rig
    obj.parent = rig
pose = rig.pose.bones['Hinge']
pose.rotation_mode = 'XYZ'
for frame, angle in ((1,0),(30,math.radians(-60)),(60,0)):
    pose.rotation_euler = (0,angle,0)
    pose.keyframe_insert(data_path='rotation_euler', frame=frame, group='Hinge')
rig.animation_data.action.name = 'AN_Deck_OpenClose'
scene.frame_start = 1
scene.frame_end = 60
scene.frame_set(1)


def select(*objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


for obj, version in ((v1, 'v1'), (v2, 'v2')):
    select(obj)
    bpy.ops.export_scene.gltf(filepath=os.path.join(exports, 'deck-'+version+'.glb'), export_format='GLB', use_selection=True,
                              export_animations=False, export_apply=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(exports, 'deck-'+version+'-static.fbx'), use_selection=True,
                             object_types={'MESH'}, apply_unit_scale=True, axis_forward='-Y', axis_up='Z',
                             bake_anim=False, use_mesh_modifiers=True, mesh_smooth_type='FACE')
    select(rig, obj)
    bpy.ops.export_scene.fbx(filepath=os.path.join(exports, 'deck-'+version+'-skeletal.fbx'), use_selection=True,
                             object_types={'ARMATURE','MESH'}, apply_unit_scale=True, axis_forward='-Y', axis_up='Z',
                             add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True, mesh_smooth_type='FACE',
                             bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False)
select(rig)
bpy.ops.export_scene.fbx(filepath=os.path.join(exports, 'deck-action.fbx'), use_selection=True, object_types={'ARMATURE'},
                         apply_unit_scale=True, axis_forward='-Y', axis_up='Z', add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False)
pose.rotation_euler = (0, math.radians(-45), 0)
pose.keyframe_insert(data_path='rotation_euler', frame=30, group='Hinge')
scene.frame_set(1)
bpy.ops.export_scene.fbx(filepath=os.path.join(exports, 'deck-action-v2.fbx'), use_selection=True, object_types={'ARMATURE'},
                         apply_unit_scale=True, axis_forward='-Y', axis_up='Z', add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False)
pose.rotation_euler = (0, math.radians(-60), 0)
pose.keyframe_insert(data_path='rotation_euler', frame=30, group='Hinge')
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'Drawbridge_Source.blend'))
with open(os.path.join(out, 'source-manifest.json'), 'w', encoding='utf-8') as f:
    json.dump({'units':'metres','forward':'+X','width':'+Y','up':'+Z','hinge':[0,0,0],
               'hinge_axis':'Y','length':6,'width':2,'rig_bones':['Hinge'],
               'animation':{'name':'AN_Deck_OpenClose','frames':[1,30,60],'angles_degrees':[0,-60,0],
                            'alternate_export':'Exports/deck-action-v2.fbx','alternate_middle_angle_degrees':-45},
               'variants':['wood-iron','stone-brass'], 'candidate_action':config.get('action','baseline'),
               'generated_base_color':list(wood_color)}, f, ensure_ascii=False, indent=2)
print('BRIDGE_SOURCE_READY ' + out)
