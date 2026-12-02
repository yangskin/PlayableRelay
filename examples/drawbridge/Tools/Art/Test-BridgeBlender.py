"""Run inside Blender against the exported bridge source and candidates."""
import hashlib
import json
import math
import os
import sys
import struct
import bpy

root = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
bpy.ops.wm.open_mainfile(filepath=os.path.join(root, 'Drawbridge_Source.blend'))
rig = bpy.data.objects.get('DrawbridgeRig')
assert rig and rig.type == 'ARMATURE'
assert [b.name for b in rig.data.bones] == ['Hinge']
assert tuple(rig.data.bones['Hinge'].head_local) == (0, 0, 0)
assert rig.animation_data.action.name == 'AN_Deck_OpenClose'
assert tuple(rig.animation_data.action.frame_range) == (1.0, 60.0)
variants = []
for name in ('Deck_V1_WoodIron', 'Deck_V2_StoneBrass'):
    obj = bpy.data.objects[name]
    assert obj.type == 'MESH' and obj.parent == rig
    points = [v.co for v in obj.data.vertices]
    bounds = [[min(v[i] for v in points), max(v[i] for v in points)] for i in range(3)]
    assert abs(bounds[0][0]) < 1e-6 and abs(bounds[0][1] - 6) < 1e-6, bounds
    assert abs(bounds[1][0] + 1) < 1e-6 and abs(bounds[1][1] - 1) < 1e-6, bounds
    assert len(obj.data.materials) == 2
    assert len(obj.vertex_groups) == 1 and obj.vertex_groups[0].name == 'Hinge'
    assert all(len(v.groups) == 1 and abs(v.groups[0].weight - 1) < 1e-6 for v in obj.data.vertices)
    variants.append({'name':name, 'bounds_m':bounds, 'vertices':len(points), 'materials':[m.name for m in obj.data.materials]})
assert variants[0]['vertices'] != variants[1]['vertices']
scene = bpy.context.scene
angles = []
for frame in (1, 30, 60):
    scene.frame_set(frame)
    angles.append(round(math.degrees(rig.pose.bones['Hinge'].rotation_euler.y)))
assert angles == [0, -60, 0], angles
files = {}
for name in ('deck-v1.glb','deck-v2.glb','deck-v1-static.fbx','deck-v2-static.fbx',
             'deck-v1-skeletal.fbx','deck-v2-skeletal.fbx','deck-action.fbx','deck-action-v2.fbx'):
    path = os.path.join(root,'Exports',name)
    with open(path, 'rb') as f: payload = f.read()
    assert len(payload) > 1024
    if name.endswith('.glb'): assert payload[:4] == b'glTF'
    if name.endswith('.fbx'): assert payload.startswith(b'Kaydara FBX Binary')
    files[name] = {'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
for name in ('Drawbridge_Source.blend','blender-preview-v1.png','blender-preview-v2.png'):
    path = os.path.join(root, name)
    if os.path.isfile(path):
        with open(path, 'rb') as f: payload = f.read()
        if name.endswith('.png'):
            assert payload[:8] == b'\x89PNG\r\n\x1a\n'
            offset = 8
            while offset < len(payload):
                size = struct.unpack('>I', payload[offset:offset + 4])[0]
                kind = payload[offset + 4:offset + 8]
                assert kind not in (b'tEXt', b'zTXt', b'iTXt', b'eXIf'), 'Preview PNG contains metadata that could expose a source path: ' + name
                offset += size + 12
            assert offset == len(payload)
        files[name] = {'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}
report = {'status':'passed','blender':bpy.app.version_string,'variants':variants,'angles':angles,'files':files}
with open(os.path.join(root, 'blender-validation.json'), 'w', encoding='utf-8') as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
print('BRIDGE_BLENDER_VALIDATED ' + json.dumps(report, ensure_ascii=False))
