"""Re-renderiza las vistas finales del .blend con la cámara correcta."""
import bpy
import math
from mathutils import Vector

bpy.ops.wm.open_mainfile(filepath='/home/user/blender/lindverne/lindverne.blend')
scene = bpy.context.scene
cam = scene.camera


def aim(target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


VIEWS = [
    ('look_front', (0.0, -4.0, 1.05), (0, 0, 0.98)),
    ('look_side', (4.0, 0.0, 1.05), (0, 0, 0.98)),
    ('look_34', (2.8, -3.0, 1.60), (0, 0, 1.00)),
    ('look_face', (0.9, -1.4, 1.62), (0, 0, 1.58)),
    ('look_back', (0.0, 3.6, 1.30), (0, 0, 1.00)),
]

for name, loc, tgt in VIEWS:
    cam.location = Vector(loc)
    aim(tgt)
    scene.render.filepath = '/home/user/blender/lindverne/%s.png' % name
    scene.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
    print("render", name)
