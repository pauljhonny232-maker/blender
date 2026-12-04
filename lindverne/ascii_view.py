import bpy
from mathutils import Vector
import sys

bpy.ops.wm.open_mainfile(filepath='/home/user/blender/lindverne/lindverne.blend')
scene = bpy.context.scene
deps = bpy.context.evaluated_depsgraph_get()

CHARS = {
    'Body': 'b', 'Skull': 's', 'FacePlate': 'F', 'Eyes': 'E', 'Brows': 'B',
    'Mouth': 'M', 'Nose': 'N', 'Blush': 'u', 'HairCap': 'H', 'HairStrands': 'h',
    'Horns': 'K', 'Top': 't', 'Skirt': 'k', 'Jacket_Back': 'J', 'Jacket_FrontL': 'L',
    'Jacket_FrontR': 'R', 'Jacket_Sleeve_L': 'l', 'Jacket_Sleeve_R': 'r',
    'Collar': 'C', 'Sock_L': 'o', 'Sock_R': 'o', 'Boot_L': 'd', 'Boot_R': 'd',
    'Choker': 'c',
}


def char_for(ob):
    return CHARS.get(ob.name, '?')


def front_view(cols=72, rows=64):
    x0, x1 = -0.34, 0.34
    z0, z1 = 0.0, 1.95
    print("=== FRONT (-Y -> +Y) ===")
    for r in range(rows):
        z = z1 - (r + 0.5) * (z1 - z0) / rows
        line = []
        for c in range(cols):
            x = x0 + (c + 0.5) * (x1 - x0) / cols
            hit, loc, nrm, idx, ob, mat = scene.ray_cast(deps, Vector((x, -1.0, z)), Vector((0, 1, 0)))
            line.append(char_for(ob) if hit else '.')
        print("%.3f |%s|" % (z, "".join(line)))


def side_view(cols=72, rows=64):
    y0, y1 = -0.36, 0.30
    z0, z1 = 0.0, 1.95
    print("=== SIDE (+X -> -X), horizontal=Y ===")
    for r in range(rows):
        z = z1 - (r + 0.5) * (z1 - z0) / rows
        line = []
        for c in range(cols):
            y = y0 + (c + 0.5) * (y1 - y0) / cols
            hit, loc, nrm, idx, ob, mat = scene.ray_cast(deps, Vector((1.0, y, z)), Vector((-1, 0, 0)))
            line.append(char_for(ob) if hit else '.')
        print("%.3f |%s|" % (z, "".join(line)))


front_view()
side_view()
