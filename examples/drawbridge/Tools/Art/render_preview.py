"""Render the editable Blender source; this is not Unreal/PIE evidence."""
import math
import os
import sys
import bpy
from mathutils import Vector

root = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
bpy.ops.wm.open_mainfile(filepath=os.path.join(root, 'Drawbridge_Source.blend'))
scene = bpy.context.scene
scene.frame_set(1)
scene.render.engine = 'CYCLES'
scene.cycles.samples = 32
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
world = scene.world or bpy.data.worlds.new('PreviewWorld')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.08,0.10,0.13,1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
camera_data = bpy.data.cameras.new('PreviewCamera')
camera = bpy.data.objects.new('PreviewCamera', camera_data)
scene.collection.objects.link(camera)
camera.location = (9,-9,6.5)
camera.rotation_euler = (Vector((3,0,0)) - camera.location).to_track_quat('-Z','Y').to_euler()
camera_data.type = 'ORTHO'
camera_data.ortho_scale = 8.5
scene.camera = camera
for name, position, energy, size in [('Key',(1,-4,7),1300,5),('Fill',(5,4,5),800,4)]:
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = energy
    data.shape = 'DISK'
    data.size = size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector((3,0,0)) - obj.location).to_track_quat('-Z','Y').to_euler()
for version in (1,2):
    bpy.data.objects['Deck_V1_WoodIron'].hide_render = version != 1
    bpy.data.objects['Deck_V2_StoneBrass'].hide_render = version != 2
    scene.render.filepath = os.path.join(root, 'blender-preview-v%d.png' % version)
    bpy.ops.render.render(write_still=True)
    print('BLENDER_PREVIEW ' + scene.render.filepath)
