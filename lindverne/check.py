import bpy, sys, math
from mathutils import Vector

bpy.ops.wm.open_mainfile(filepath='/home/user/blender/lindverne/lindverne.blend')

print("=== OBJETOS ===")
tot_v = tot_f = 0
allpts = []
for ob in bpy.data.objects:
    if ob.type != 'MESH':
        continue
    me = ob.data
    tot_v += len(me.vertices)
    tot_f += len(me.polygons)
    # manifold: edges used by != 2 faces
    cnt = {}
    for p in me.polygons:
        for e in p.edge_keys:
            cnt[e] = cnt.get(e, 0) + 1
    nonman = sum(1 for v in cnt.values() if v != 2)
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    xs = [p.x for p in bb]; ys = [p.y for p in bb]; zs = [p.z for p in bb]
    print("%-14s v=%-6d f=%-6d nonmanifold_edges=%-4d  z[%.3f,%.3f] x[%.3f,%.3f] y[%.3f,%.3f]"
          % (ob.name, len(me.vertices), len(me.polygons), nonman, min(zs), max(zs), min(xs), max(xs), min(ys), max(ys)))
    for v in me.vertices:
        allpts.append(ob.matrix_world @ v.co)
print("TOTAL v=%d f=%d" % (tot_v, tot_f))

xs = [p.x for p in allpts]; ys = [p.y for p in allpts]; zs = [p.z for p in allpts]
print("=== GLOBAL ===")
print("height = %.4f (z %.3f..%.3f)" % (max(zs) - min(zs), min(zs), max(zs)))
print("width  = %.4f (x %.3f..%.3f)" % (max(xs) - min(xs), min(xs), max(xs)))
print("depth  = %.4f (y %.3f..%.3f)" % (max(ys) - min(ys), min(ys), max(ys)))

print("=== ANCHOS POR ALTURA ===")
for z in (0.03, 0.10, 0.20, 0.43, 0.62, 0.74, 0.84, 0.96, 1.02, 1.09, 1.16, 1.24, 1.30, 1.36, 1.395, 1.44, 1.478, 1.515, 1.552, 1.59, 1.63, 1.67, 1.71, 1.752, 1.80, 1.85, 1.90):
    band = [p for p in allpts if abs(p.z - z) < 0.012]
    if band:
        bx = max(p.x for p in band) - min(p.x for p in band)
        by = max(p.y for p in band) - min(p.y for p in band)
        print("z=%.3f  w=%.4f  d=%.4f  n=%d" % (z, bx, by, len(band)))
    else:
        print("z=%.3f  (sin vértices)" % z)

print("=== SIMETRÍA (x -> -x) ===")
# comprobar que cada vértice tiene reflejo a < 1e-4
pts = sorted([(round(p.x, 4), round(p.y, 4), round(p.z, 4)) for p in allpts])
import bisect
miss = 0
for (x, y, z) in pts:
    r = (-x, y, z)
    i = bisect.bisect_left(pts, r)
    if i >= len(pts) or pts[i] != r:
        miss += 1
print("vértices sin reflejo exacto: %d / %d" % (miss, len(pts)))
