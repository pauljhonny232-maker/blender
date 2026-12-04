"""Genera las variantes de ropa interior (suit) como GLB independientes.

Por cada variante: construye el modelo con `build.py -- 3 fast suit=<nombre>`,
exporta el GLB a `viewer/suit_<nombre>.glb` y renderiza tres vistas:
3/4 completo, frontal completo y un primer plano del torso con la ropa
exterior oculta (para apreciar la ropa interior).

Uso:  python suits.py            # las 4 variantes
      python suits.py blanco rojo
"""
import os
import subprocess
import sys

BASE = '/home/user/blender'
PY = os.path.join(BASE, '.venv/bin/python')
ENV = dict(os.environ, LD_LIBRARY_PATH=os.path.join(BASE, 'xlibs'))
LV = os.path.join(BASE, 'lindverne')
VIEWER = os.path.join(LV, 'viewer')

SUITS = ['negro', 'blanco', 'azul', 'rojo']

RENDER_SCRIPT = """
import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=r'{lv}/lindverne.blend')
sc = bpy.context.scene
sc.cycles.samples = 40
sc.render.resolution_x = 540
sc.render.resolution_y = 760
cam = sc.camera
EXT = ('Gown', 'Cape', 'Belt', 'Corset', 'Sleeve', 'Glove', 'Boot',
       'FurCollar', 'Sakura', 'Crystal', 'ThighGarter')

def shot(loc, tgt, path, hide_ext=False):
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and hide_ext:
            ob.hide_render = ob.name.startswith(EXT)
    cam.location = Vector(loc)
    d = Vector(tgt) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print('render', path)

shot((2.8, -3.0, 1.6), (0, 0, 1.0), r'{lv}/suit_{n}_34.png')
shot((0.0, -3.2, 1.2), (0, 0, 1.0), r'{lv}/suit_{n}_front.png')
shot((1.5, -1.9, 1.30), (0, 0, 1.05), r'{lv}/suit_{n}_inner.png', hide_ext=True)
"""


def run(cmd):
    print('+', ' '.join(cmd))
    r = subprocess.run(cmd, cwd=LV, env=ENV)
    if r.returncode:
        raise SystemExit('fallo: %s' % ' '.join(cmd))


def render(nombre):
    p = os.path.join('/tmp', 'render_suit_%s.py' % nombre)
    open(p, 'w').write(RENDER_SCRIPT.format(lv=LV, n=nombre))
    run([PY, p])


def main():
    nombres = sys.argv[1:] or SUITS
    for nombre in nombres:
        print('=== suit', nombre, '===')
        run([PY, 'build.py', '--', '3', 'fast', 'suit=' + nombre])
        run([PY, 'export_glb.py', '--', os.path.join(VIEWER, 'suit_%s.glb' % nombre)])
        render(nombre)

    # el GLB principal del visor queda con la variante por defecto (negro)
    print('=== export por defecto ===')
    run([PY, 'build.py', '--', '3', 'fast', 'suit=negro'])
    run([PY, 'export_glb.py', '--', os.path.join(VIEWER, 'lindverne.glb')])
    print('variantes:', ', '.join(nombres))


if __name__ == '__main__':
    main()
