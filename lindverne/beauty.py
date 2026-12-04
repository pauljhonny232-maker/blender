"""Renders de presentacion (beauty) del modelo, con iluminacion de estudio.

Abre `lindverne.blend`, sustituye luces y mundo por un setup de 3 puntos con
fondo oscuro y renderiza 4 vistas a 1000x1300.

Uso:  python beauty.py [fast]
"""
import math
import os
import sys

import bpy
from mathutils import Vector

BASE = '/home/user/blender/lindverne'
FAST = 'fast' in sys.argv


def clean_lights():
    for ob in list(bpy.data.objects):
        if ob.type in {'LIGHT', 'CAMERA'}:
            bpy.data.objects.remove(ob, do_unlink=True)


def studio():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 32 if FAST else 128
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 800 if FAST else 1000
    sc.render.resolution_y = 1040 if FAST else 1300
    try:
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass

    world = bpy.data.worlds.new('Studio')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    if bg:
        bg.inputs[0].default_value = (0.055, 0.065, 0.09, 1.0)
        bg.inputs[1].default_value = 0.6
    sc.world = world

    def area(name, loc, energy, size, color, target=(0, 0, 1.0)):
        d = bpy.data.lights.new(name, 'AREA')
        d.energy = energy
        d.size = size
        d.color = color
        ob = bpy.data.objects.new(name, d)
        ob.location = loc
        v = Vector(target) - Vector(loc)
        ob.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(ob)
        return ob

    # llave: grande y suave, frontal-izquierda alta
    area('Key', (-1.9, -2.4, 3.0), 420, 2.6, (1.0, 0.97, 0.93))
    # relleno: derecha, frío y más débil
    area('Fill', (2.6, -1.6, 1.7), 150, 3.2, (0.80, 0.88, 1.0))
    # contra: detrás y alta, calida (borde del pelo)
    area('Rim', (0.6, 2.6, 2.9), 380, 2.2, (1.0, 0.86, 0.68))
    # pico de cara
    area('Face', (0.0, -1.4, 2.0), 60, 1.2, (1.0, 0.98, 0.95), target=(0, 0, 1.5))

    cam = bpy.data.cameras.new('Cam')
    cam.lens = 85
    cob = bpy.data.objects.new('Cam', cam)
    sc.collection.objects.link(cob)
    sc.camera = cob
    return sc, cob


def aim(cam, loc, tgt):
    cam.location = Vector(loc)
    d = Vector(tgt) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


VIEWS = [
    ('front', (0.0, -4.4, 1.10), (0, 0, 0.98)),
    ('threequarter', (2.6, -3.2, 1.55), (0, 0, 1.00)),
    ('face', (0.75, -1.5, 1.62), (0, 0, 1.60)),
    ('back', (0.0, 3.9, 1.25), (0, 0, 1.00)),
]


def main():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BASE, 'lindverne.blend'))
    sc, cam = studio()
    for name, loc, tgt in VIEWS:
        aim(cam, loc, tgt)
        sc.render.filepath = os.path.join(BASE, 'beauty_%s.png' % name)
        bpy.ops.render.render(write_still=True)
        print('render', name)


if __name__ == '__main__':
    main()
