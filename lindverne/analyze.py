import bpy
from mathutils import Vector
import numpy as np
from PIL import Image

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
    cnt = {}
    for p in me.polygons:
        for e in p.edge_keys:
            cnt[e] = cnt.get(e, 0) + 1
    nonman = sum(1 for v in cnt.values() if v != 2)
    sk = len(me.shape_keys.key_blocks) if me.shape_keys else 0
    mats = [m.name if m else '-' for m in me.materials]
    print("%-16s v=%-6d f=%-6d nm=%-3d sk=%-3d mods=%-3d mats=%s"
          % (ob.name, len(me.vertices), len(me.polygons), nonman, sk,
             len(ob.modifiers), ",".join(mats[:4])))
    for v in me.vertices:
        allpts.append(ob.matrix_world @ v.co)
print("TOTAL v=%d f=%d" % (tot_v, tot_f))

xs = [p.x for p in allpts]; ys = [p.y for p in allpts]; zs = [p.z for p in allpts]
print("GLOBAL h=%.4f w=%.4f d=%.4f" % (max(zs) - min(zs), max(xs) - min(xs), max(ys) - min(ys)))

print("=== ARMATURE ===")
arm = bpy.data.objects.get('Rig')
if arm:
    print("bones:", len(arm.data.bones), sorted([b.name for b in arm.data.bones])[:8], "...")
    print("modifiers on meshes:")
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.modifiers:
            print("  %-16s %s" % (ob.name, [(m.name, m.type) for m in ob.modifiers]))

print("=== RENDERS ===")
for name in ('preview_front', 'preview_side', 'preview_34', 'look_front', 'look_34', 'look_face', 'look_back'):
    p = '/home/user/blender/lindverne/%s.png' % name
    im = np.asarray(Image.open(p).convert('RGB')).astype(np.float32)
    print("%-14s shape=%s mean=%.1f std=%.1f bg=%.1f fg_frac=%.3f"
          % (name, im.shape, im.mean(), im.std(), im[0, 0].mean(),
             float((np.abs(im - im[0, 0]).sum(axis=2) > 30).mean())))

# silueta frontal desde el render clay
im = np.asarray(Image.open('/home/user/blender/lindverne/preview_front.png').convert('RGB')).astype(np.float32)
bg = im[0, 0]
mask = (np.abs(im - bg).sum(axis=2) > 30)
h, w = mask.shape
print("=== SILUETA FRONTAL (clay) ===")
for frac in (0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.98):
    row = int(frac * (h - 1))
    cols = np.where(mask[row])[0]
    if len(cols):
        print("y=%+.3f (%.2f)  ancho=%.3f  x[%.3f,%.3f]"
              % (1 - frac, frac, (cols.max() - cols.min()) / w, cols.min() / w, cols.max() / w))
    else:
        print("y=%.2f  vacío" % frac)
