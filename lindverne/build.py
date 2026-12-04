"""
Lindverne Sunbringer — generador paramétrico en Blender (bpy 5.0).

Reconstrucción del personaje a partir del brief de Forma:
  1.79 m · coronilla 1.752 · barbilla 1.478 · ojos 1.552 (IPD 0.0745)
  hombro 1.395 · busto 1.24 · cintura 1.02 · cuernos ~1.90
  cara 0.142 ancho · ojo 0.051 x 0.033

Ejecutar:
  LD_LIBRARY_PATH=<xlibs> python build.py [--stage N]
"""
import bpy
import bmesh
import math
import sys
from mathutils import Vector

# ============================================================================
# Utilidades de malla
# ============================================================================

def link_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate(verbose=False)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    recalc(ob)
    return ob


def recalc(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def superellipse(n, cx, cy, z, rx, ry, m=2.5, phase=0.0):
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n + phase
        c, s = math.cos(t), math.sin(t)
        x = rx * math.copysign(abs(c) ** (2.0 / m), c)
        y = ry * math.copysign(abs(s) ** (2.0 / m), s)
        pts.append(Vector((cx + x, cy + y, z)))
    return pts


def loft(name, rings, cap_start=True, cap_end=True):
    verts, faces = [], []
    n = len(rings[0])
    for r in rings:
        assert len(r) == n, "anillos con distinto número de puntos"
        verts.extend(r)
    for i in range(len(rings) - 1):
        a, b = i * n, (i + 1) * n
        for j in range(n):
            j2 = (j + 1) % n
            faces.append((a + j, a + j2, b + j2, b + j))
    if cap_start:
        faces.append(tuple(range(n - 1, -1, -1)))
    if cap_end:
        base = (len(rings) - 1) * n
        faces.append(tuple(range(base, base + n)))
    return link_obj(name, verts, faces)


def shell_loft(name, rings, thickness):
    """Loft cerrado con grosor (superficie exterior + interior + rimas)."""
    n = len(rings[0])
    inner = []
    for ring in rings:
        cx = sum(p.x for p in ring) / n
        cy = sum(p.y for p in ring) / n
        rs = [math.hypot(p.x - cx, p.y - cy) for p in ring]
        rmean = sum(rs) / n
        s = max(0.05, (rmean - thickness) / rmean)
        inner.append([Vector((cx + (p.x - cx) * s, cy + (p.y - cy) * s, p.z)) for p in ring])
    verts = []
    for r in rings:
        verts.extend(r)
    for r in inner:
        verts.extend(r)
    faces = []
    nl = len(rings)
    for i in range(nl - 1):
        a, b = i * n, (i + 1) * n
        c, d = nl * n + i * n, nl * n + (i + 1) * n
        for j in range(n):
            j2 = (j + 1) % n
            faces.append((a + j, a + j2, b + j2, b + j))
            faces.append((c + j, d + j, d + j2, c + j2))
    # rimas
    for j in range(n):
        j2 = (j + 1) % n
        faces.append((j, nl * n + j, nl * n + j2, j2))
        base = (nl - 1) * n
        faces.append((base + j, base + j2, nl * n + base + j2, nl * n + base + j))
    return link_obj(name, verts, faces)


def loft_xz(name, stations, cap_start=True, cap_end=True):
    """stations: (cx, cy, cz, rx, rz, m) — secciones en el plano XZ a lo largo de Y."""
    rings = []
    for (cx, cy, cz, rx, rz, m) in stations:
        ring = []
        n = 32
        for i in range(n):
            t = 2.0 * math.pi * i / n
            c, s = math.cos(t), math.sin(t)
            x = cx + rx * math.copysign(abs(c) ** (2.0 / m), c)
            z = cz + rz * math.copysign(abs(s) ** (2.0 / m), s)
            ring.append(Vector((x, cy, z)))
        rings.append(ring)
    return loft(name, rings, cap_start, cap_end)


def tube(name, path, radii, sides=12, cap_start=True, cap_end=True, up=Vector((0, 0, 1))):
    rings = []
    n = len(path)
    for i, p in enumerate(path):
        if i == 0:
            t = (path[1] - path[0])
        elif i == n - 1:
            t = (path[-1] - path[-2])
        else:
            t = (path[i + 1] - path[i - 1])
        if t.length < 1e-9:
            t = Vector((0, 0, 1))
        t.normalize()
        ref = up if abs(t.dot(up)) < 0.95 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        r = radii[i]
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ring.append(p + u * (math.cos(a) * r) + v * (math.sin(a) * r))
        rings.append(ring)
    return loft(name, rings, cap_start, cap_end)


def panel(name, grid, thickness):
    """Sólido cerrado a partir de una rejilla de puntos 3D (prendas de ropa)."""
    rows, cols = len(grid), len(grid[0])

    def normal(r, c):
        du = grid[min(r + 1, rows - 1)][c] - grid[max(r - 1, 0)][c]
        dv = grid[r][min(c + 1, cols - 1)] - grid[r][max(c - 1, 0)]
        n = du.cross(dv)
        if n.length < 1e-9:
            n = Vector((0, -1, 0))
        return n.normalized()

    outer = [[grid[r][c] + normal(r, c) * (thickness / 2) for c in range(cols)] for r in range(rows)]
    inner = [[grid[r][c] - normal(r, c) * (thickness / 2) for c in range(cols)] for r in range(rows)]
    verts = []
    for layerpts in (outer, inner):
        for row in layerpts:
            verts.extend(row)
    faces = []

    def idx(layer, r, c):
        return layer * rows * cols + r * cols + c

    for r in range(rows - 1):
        for c in range(cols - 1):
            faces.append((idx(0, r, c), idx(0, r, c + 1), idx(0, r + 1, c + 1), idx(0, r + 1, c)))
            faces.append((idx(1, r, c), idx(1, r + 1, c), idx(1, r + 1, c + 1), idx(1, r, c + 1)))
    for r in range(rows - 1):
        for c in (0, cols - 1):
            a, b = idx(0, r, c), idx(0, r + 1, c)
            cc, d = idx(1, r + 1, c), idx(1, r, c)
            faces.append((a, b, cc, d) if c == 0 else (a, d, cc, b))
    for c in range(cols - 1):
        for r in (0, rows - 1):
            a, b = idx(0, r, c), idx(0, r, c + 1)
            cc, d = idx(1, r, c + 1), idx(1, r, c)
            faces.append((a, b, cc, d) if r == 0 else (a, d, cc, b))
    return link_obj(name, verts, faces)


def smooth(ob, angle=math.radians(45)):
    for p in ob.data.polygons:
        p.use_smooth = True
    try:
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.shade_auto_smooth(angle=angle)
        ob.select_set(False)
    except Exception:
        pass


def join(objs, name):
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def set_mat(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)


# ============================================================================
# Medidas (brief)
# ============================================================================
H = 1.79
Z_CHIN, Z_EYE, Z_CROWN = 1.478, 1.552, 1.752
Z_SHOULDER, Z_BUST, Z_WAIST = 1.395, 1.24, 1.02
IPD = 0.0745
EYE_W, EYE_H = 0.051, 0.033
FACE_W = 0.142
Z_HORN = 1.90
FRONT = -1.0  # el personaje mira a -Y

# ============================================================================
# Cuerpo
# ============================================================================

TORSO_SECS = [
    (0.690, 0.0, 0.012, 0.104, 0.078, 2.4),
    (0.730, 0.0, 0.012, 0.128, 0.094, 2.5),
    (0.780, 0.0, 0.010, 0.142, 0.102, 2.6),
    (0.820, 0.0, 0.010, 0.150, 0.108, 2.6),
    (0.900, 0.0, 0.005, 0.140, 0.100, 2.6),
    (0.960, 0.0, 0.000, 0.126, 0.092, 2.6),
    (1.020, 0.0, -0.002, 0.113, 0.084, 2.6),   # cintura
    (1.090, 0.0, -0.004, 0.122, 0.088, 2.6),
    (1.160, 0.0, -0.006, 0.136, 0.094, 2.6),
    (1.240, 0.0, -0.008, 0.147, 0.099, 2.6),   # busto
    (1.300, 0.0, -0.008, 0.143, 0.096, 2.6),
    (1.360, 0.0, -0.006, 0.146, 0.092, 2.6),
    (1.395, 0.0, -0.004, 0.158, 0.086, 2.6),   # hombro
    (1.425, 0.0, -0.002, 0.140, 0.080, 2.6),
    (1.445, 0.0, 0.000, 0.078, 0.072, 2.4),
    (1.478, 0.0, 0.002, 0.056, 0.056, 2.2),    # base cuello
]


def interp_secs(secs, z):
    zs = [s[0] for s in secs]
    if z <= zs[0]:
        return secs[0][1:]
    if z >= zs[-1]:
        return secs[-1][1:]
    for i in range(len(zs) - 1):
        if zs[i] <= z <= zs[i + 1]:
            t = (z - zs[i]) / (zs[i + 1] - zs[i])
            a, b = secs[i][1:], secs[i + 1][1:]
            return tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a)))
    return secs[-1][1:]


def build_torso():
    rings = [superellipse(48, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in TORSO_SECS]
    return loft("Torso", rings)


def build_arm(side):
    s = 1 if side == 'R' else -1
    secs = [
        (1.400, s * 0.150, -0.002, 0.056, 0.056, 2.2),
        (1.340, s * 0.163, -0.002, 0.050, 0.052, 2.2),
        (1.270, s * 0.172, 0.000, 0.045, 0.047, 2.2),
        (1.200, s * 0.180, 0.002, 0.041, 0.043, 2.2),
        (1.130, s * 0.187, 0.004, 0.038, 0.040, 2.2),
        (1.060, s * 0.193, 0.006, 0.036, 0.038, 2.2),
        (0.990, s * 0.198, 0.008, 0.033, 0.035, 2.2),
        (0.930, s * 0.202, 0.010, 0.029, 0.031, 2.2),
        (0.890, s * 0.204, 0.010, 0.026, 0.028, 2.2),
    ]
    rings = [superellipse(32, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
    return loft("Arm_%s" % side, rings)


def build_leg(side):
    s = 1 if side == 'R' else -1
    secs = [
        (0.840, s * 0.086, 0.000, 0.088, 0.102, 2.4),
        (0.740, s * 0.088, 0.000, 0.080, 0.092, 2.4),
        (0.620, s * 0.090, 0.002, 0.068, 0.078, 2.4),
        (0.500, s * 0.092, 0.004, 0.057, 0.064, 2.4),
        (0.430, s * 0.093, 0.004, 0.050, 0.056, 2.4),
        (0.320, s * 0.094, 0.004, 0.046, 0.054, 2.4),
        (0.220, s * 0.095, 0.002, 0.040, 0.048, 2.4),
        (0.140, s * 0.096, 0.000, 0.038, 0.046, 2.4),
        (0.080, s * 0.096, -0.002, 0.035, 0.042, 2.4),
    ]
    rings = [superellipse(32, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
    return loft("Leg_%s" % side, rings)


def build_foot(side):
    s = 1 if side == 'R' else -1
    stations = [
        (s * 0.096, 0.030, 0.070, 0.034, 0.062, 2.2),
        (s * 0.096, 0.000, 0.055, 0.038, 0.056, 2.2),
        (s * 0.096, -0.060, 0.040, 0.040, 0.038, 2.2),
        (s * 0.096, -0.120, 0.034, 0.038, 0.028, 2.2),
        (s * 0.096, -0.165, 0.031, 0.030, 0.021, 2.2),
        (s * 0.096, -0.192, 0.029, 0.017, 0.013, 2.0),
    ]
    return loft_xz("Foot_%s" % side, stations)


def build_hand(side):
    s = 1 if side == 'R' else -1
    secs = [
        (0.905, s * 0.204, 0.010, 0.030, 0.020, 2.2),
        (0.860, s * 0.206, 0.010, 0.034, 0.024, 2.2),
        (0.800, s * 0.208, 0.008, 0.033, 0.022, 2.2),
        (0.760, s * 0.209, 0.006, 0.028, 0.019, 2.2),
    ]
    parts = [loft("Palm_%s" % side, [superellipse(24, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs])]
    for fi in range(4):
        fx = s * (0.209 + (fi - 1.5) * 0.016)
        fz = 0.700 + (fi % 2) * 0.012
        path = [Vector((fx, 0.008, 0.775)), Vector((fx, 0.006, 0.745)), Vector((fx, 0.004, fz))]
        parts.append(tube("Finger_%s_%d" % (side, fi), path, [0.009, 0.008, 0.006], sides=10))
    path = [Vector((s * 0.235, -0.004, 0.845)), Vector((s * 0.248, -0.010, 0.815)), Vector((s * 0.250, -0.012, 0.790))]
    parts.append(tube("Thumb_%s" % side, path, [0.011, 0.009, 0.007], sides=10))
    return join(parts, "Hand_%s" % side)


def build_body():
    parts = [build_torso(), build_arm('R'), build_arm('L'), build_leg('R'), build_leg('L'),
             build_foot('R'), build_foot('L'), build_hand('R'), build_hand('L')]
    body = join(parts, "Body")
    smooth(body, math.radians(50))
    return body


# ============================================================================
# Cabeza y cara
# ============================================================================

SKULL_SECS = [
    (1.470, 0.0, -0.004, 0.024, 0.028, 2.4),
    (1.490, 0.0, -0.008, 0.040, 0.046, 2.6),
    (1.515, 0.0, -0.010, 0.054, 0.058, 2.8),
    (1.552, 0.0, -0.008, 0.066, 0.068, 3.0),   # ojos
    (1.590, 0.0, -0.004, 0.070, 0.074, 3.0),
    (1.630, 0.0, 0.002, 0.071, 0.078, 3.0),
    (1.670, 0.0, 0.008, 0.066, 0.076, 2.8),
    (1.710, 0.0, 0.012, 0.055, 0.064, 2.6),
    (1.752, 0.0, 0.012, 0.028, 0.032, 2.4),   # coronilla
]


def skull_front_y(z):
    """Y de la superficie frontal del cráneo (cy - ry) interpolada."""
    zs = [s[0] for s in SKULL_SECS]
    for i in range(len(zs) - 1):
        if zs[i] <= z <= zs[i + 1]:
            t = (z - zs[i]) / (zs[i + 1] - zs[i])
            a = SKULL_SECS[i][2] - SKULL_SECS[i][4]
            b = SKULL_SECS[i + 1][2] - SKULL_SECS[i + 1][4]
            return a + (b - a) * t
    return SKULL_SECS[-1][2] - SKULL_SECS[-1][4]


def build_skull():
    rings = [superellipse(48, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in SKULL_SECS]
    return loft("Skull", rings)


def disc_xz(name, cx, cz, y, rx, rz, depth, m=2.0, n=32):
    front, back = [], []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        x = cx + rx * math.copysign(abs(c) ** (2.0 / m), c)
        z = cz + rz * math.copysign(abs(s) ** (2.0 / m), s)
        front.append(Vector((x, y, z)))
        back.append(Vector((x, y + depth, z)))
    return loft(name, [front, back], cap_start=True, cap_end=True)


PLATE_Y = -0.080


def build_face(mats):
    """Devuelve dict de objetos de la cara (sin unir, para materiales/blendshapes)."""
    out = {}
    plate = disc_xz("FacePlate", 0.0, 1.575, PLATE_Y, 0.062, 0.086, 0.030, m=3.2, n=48)
    set_mat(plate, mats['skin'])
    out['plate'] = plate

    eyes, brows = [], []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        ex = side * IPD / 2.0
        parts = [
            (disc_xz("EyeWhite_%s" % tag, ex, Z_EYE, PLATE_Y - 0.002, EYE_W / 2, EYE_H / 2, 0.006, m=2.0, n=40), mats['eye_white']),
            (disc_xz("Iris_%s" % tag, ex, Z_EYE, PLATE_Y - 0.005, 0.0135, 0.0165, 0.004, m=2.0, n=32), mats['iris']),
            (disc_xz("Pupil_%s" % tag, ex, Z_EYE, PLATE_Y - 0.007, 0.0065, 0.0080, 0.003, m=2.0, n=24), mats['pupil']),
            (disc_xz("Hi1_%s" % tag, ex - 0.005, Z_EYE + 0.006, PLATE_Y - 0.009, 0.0035, 0.0035, 0.002, m=2.0, n=16), mats['hi']),
            (disc_xz("Hi2_%s" % tag, ex + 0.006, Z_EYE - 0.006, PLATE_Y - 0.009, 0.0022, 0.0022, 0.002, m=2.0, n=12), mats['hi']),
        ]
        path = [Vector((ex - EYE_W / 2, PLATE_Y - 0.001, Z_EYE + EYE_H / 2 - 0.001)),
                Vector((ex, PLATE_Y - 0.003, Z_EYE + EYE_H / 2 + 0.005)),
                Vector((ex + EYE_W / 2, PLATE_Y - 0.001, Z_EYE + EYE_H / 2 - 0.001)),
                Vector((ex + side * 0.014, PLATE_Y + 0.002, Z_EYE + EYE_H / 2 + 0.010))]
        parts.append((tube("Lash_%s" % tag, path, [0.0035, 0.0042, 0.0038, 0.0015], sides=8), mats['lash']))
        path = [Vector((ex - 0.026, PLATE_Y - 0.002, Z_EYE + 0.040)),
                Vector((ex, PLATE_Y - 0.004, Z_EYE + 0.052)),
                Vector((ex + 0.024, PLATE_Y - 0.002, Z_EYE + 0.038))]
        brows.append(tube("Brow_%s" % tag, path, [0.004, 0.005, 0.003], sides=8))
        for ob, m in parts:
            set_mat(ob, m)
            eyes.append(ob)
    out['eyes'] = join(eyes, "Eyes")
    for b in brows:
        set_mat(b, mats['lash'])
    out['brows'] = join(brows, "Brows")

    nz0, nz1 = Z_EYE - 0.020, Z_EYE - 0.032
    nose = tube("Nose", [Vector((0.0, PLATE_Y - 0.002, nz0)),
                         Vector((0.0, PLATE_Y - 0.005, nz1))], [0.004, 0.003], sides=8)
    set_mat(nose, mats['skin'])
    out['nose'] = nose

    mz = 1.503
    mo = disc_xz("Mouth", 0.0, mz, PLATE_Y - 0.002, 0.020, 0.009, 0.005, m=2.2, n=28)
    set_mat(mo, mats['mouth'])
    fa = disc_xz("Fang", -0.014, mz - 0.002, PLATE_Y - 0.004, 0.005, 0.008, 0.004, m=2.0, n=12)
    set_mat(fa, mats['fang'])
    out['mouth'] = join([mo, fa], "Mouth")

    blush = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        bz = Z_EYE - 0.040
        b = disc_xz("Blush_%s" % tag, side * (IPD / 2.0 + 0.010), bz,
                    PLATE_Y - 0.002, 0.014, 0.008, 0.003, m=2.0, n=20)
        set_mat(b, mats['blush'])
        blush.append(b)
    out['blush'] = join(blush, "Blush")
    return out


def build_horns():
    parts = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        path = [Vector((side * 0.045, 0.010, 1.700)),
                Vector((side * 0.085, 0.020, 1.770)),
                Vector((side * 0.105, 0.030, 1.840)),
                Vector((side * 0.095, 0.040, Z_HORN)),
                Vector((side * 0.070, 0.045, 1.915))]
        parts.append(tube("Horn_%s" % tag, path, [0.020, 0.016, 0.011, 0.007, 0.002], sides=14))
    return join(parts, "Horns")


# ============================================================================
# Pelo
# ============================================================================

def build_hair_cap():
    secs = [
        (1.560, 0.0, -0.010, 0.076, 0.078, 2.6),
        (1.610, 0.0, -0.002, 0.084, 0.090, 2.6),
        (1.660, 0.0, 0.006, 0.084, 0.092, 2.6),
        (1.710, 0.0, 0.010, 0.074, 0.082, 2.6),
        (1.760, 0.0, 0.010, 0.050, 0.054, 2.4),
        (1.790, 0.0, 0.006, 0.020, 0.022, 2.2),
    ]
    rings = [superellipse(48, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
    return loft("HairCap", rings)


def build_strand(name, path, r0, r1, sides=10):
    radii = [r0 + (r1 - r0) * (i / (len(path) - 1)) for i in range(len(path))]
    return tube(name, path, radii, sides=sides)


def build_hair_strands():
    parts = []
    strands = [
        # (ángulo, z inicio, longitud, radio, fase, radio base)
        (0, 1.760, 0.55, 0.020, 0.0, 0.078),
        (40, 1.780, 0.75, 0.022, 0.6, 0.080),
        (90, 1.790, 0.90, 0.024, 1.2, 0.082),
        (140, 1.780, 0.80, 0.022, 1.8, 0.080),
        (180, 1.770, 0.65, 0.020, 2.4, 0.078),
        (205, 1.775, 0.55, 0.019, 3.0, 0.084),
        (235, 1.780, 0.38, 0.017, 3.6, 0.092),
        (305, 1.780, 0.38, 0.017, 4.2, 0.092),
        (335, 1.775, 0.55, 0.019, 4.8, 0.084),
    ]
    for i, (ang, z0, length, r, phase, rad0) in enumerate(strands):
        a = math.radians(ang)
        pts = []
        segs = 22
        for k in range(segs + 1):
            t = k / segs
            z = z0 - length * t
            rad = rad0 + 0.030 * t
            wave = 0.018 * math.sin(t * math.pi * 1.6 + phase)
            x = math.cos(a) * (rad + wave)
            y = math.sin(a) * (rad + wave) + 0.012
            pts.append(Vector((x, y, z)))
        parts.append(build_strand("Strand_%02d" % i, pts, r, r * 0.35, sides=10))
    for i in range(9):
        a = math.radians(200 + i * 22)
        x0 = math.cos(a) * 0.070
        y0 = math.sin(a) * 0.070 + 0.012
        pts = [Vector((x0, y0, 1.720)),
               Vector((x0 * 1.05, y0 - 0.022, 1.665)),
               Vector((x0 * 0.95, y0 - 0.032, 1.615))]
        parts.append(build_strand("Bang_%02d" % i, pts, 0.010, 0.003, sides=8))
    pts = [Vector((0.0, 0.020, 1.790)), Vector((0.030, 0.030, 1.860)),
           Vector((0.010, 0.035, 1.920)), Vector((-0.020, 0.030, 1.940))]
    parts.append(build_strand("Ahoge", pts, 0.006, 0.0015, sides=8))
    hair = join(parts, "HairStrands")
    smooth(hair, math.radians(60))
    return hair


# ============================================================================
# Ropa
# ============================================================================

def torso_point(z, theta, offset=0.0):
    cx, cy, rx, ry, m = interp_secs(TORSO_SECS, z)
    c, s = math.cos(theta), math.sin(theta)
    x = cx + (rx + offset) * math.copysign(abs(c) ** (2.0 / m), c)
    y = cy + (ry + offset) * math.copysign(abs(s) ** (2.0 / m), s)
    return Vector((x, y, z))


def build_top():
    zs = [1.005, 1.05, 1.10, 1.16, 1.22, 1.28, 1.33, 1.36]
    rings = []
    for z in zs:
        cx, cy, rx, ry, m = interp_secs(TORSO_SECS, z)
        rings.append(superellipse(48, cx, cy, z, rx + 0.008, ry + 0.008, 2.6))
    return shell_loft("Top", rings, 0.006)


def build_skirt():
    zs = [1.030, 0.980, 0.920, 0.860, 0.800, 0.745]
    rings = []
    for z in zs:
        t = (1.030 - z) / (1.030 - 0.745)
        base = 0.145 + 0.080 * t
        ring = []
        n = 96
        for i in range(n):
            th = 2 * math.pi * i / n
            r = base * (1.0 + 0.05 * math.cos(18 * th))
            c, s = math.cos(th), math.sin(th)
            ring.append(Vector((r * c, r * s + 0.005, z)))
        rings.append(ring)
    return shell_loft("Skirt", rings, 0.006)


def build_jacket():
    panels = []
    zs = [1.020, 1.08, 1.14, 1.20, 1.26, 1.31, 1.345]
    ranges = [(math.radians(25), math.radians(155)),      # espalda
              (math.radians(155), math.radians(262)),     # frente izquierda
              (math.radians(278), math.radians(385))]     # frente derecha
    names = ['Jacket_Back', 'Jacket_FrontL', 'Jacket_FrontR']
    for (a0, a1), nm in zip(ranges, names):
        grid = []
        for z in zs:
            row = []
            for k in range(13):
                th = a0 + (a1 - a0) * k / 12.0
                row.append(torso_point(z, th, 0.020))
            grid.append(row)
        panels.append(panel(nm, grid, 0.008))
    # mangas
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        secs = [(1.400, s * 0.150, -0.002, 0.070, 0.070, 2.2),
                (1.330, s * 0.164, -0.002, 0.062, 0.064, 2.2),
                (1.250, s * 0.176, 0.000, 0.056, 0.058, 2.2),
                (1.150, s * 0.188, 0.004, 0.050, 0.052, 2.2),
                (1.050, s * 0.196, 0.006, 0.046, 0.048, 2.2),
                (0.960, s * 0.202, 0.008, 0.042, 0.044, 2.2)]
        rings = [superellipse(32, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
        panels.append(loft("Jacket_Sleeve_%s" % tag, rings))
    return panels


def build_collar():
    rings = []
    for z, r in ((1.400, 0.082), (1.425, 0.086), (1.450, 0.090), (1.465, 0.088)):
        rings.append(superellipse(40, 0.0, 0.004, z, r, r, 2.2))
    return shell_loft("Collar", rings, 0.010)


def build_socks():
    out = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        secs = [(0.740, s * 0.088, 0.002, 0.088, 0.100, 2.4),
                (0.640, s * 0.090, 0.004, 0.074, 0.086, 2.4),
                (0.520, s * 0.092, 0.004, 0.063, 0.072, 2.4),
                (0.400, s * 0.093, 0.004, 0.055, 0.062, 2.4),
                (0.280, s * 0.094, 0.004, 0.050, 0.058, 2.4),
                (0.160, s * 0.095, 0.002, 0.045, 0.053, 2.4),
                (0.100, s * 0.096, 0.000, 0.042, 0.050, 2.4)]
        rings = [superellipse(32, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
        out.append(loft("Sock_%s" % tag, rings))
    return out


def build_boots():
    out = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        stations = [
            (s * 0.096, 0.032, 0.075, 0.040, 0.068, 2.2),
            (s * 0.096, 0.000, 0.058, 0.044, 0.062, 2.2),
            (s * 0.096, -0.060, 0.042, 0.046, 0.044, 2.2),
            (s * 0.096, -0.120, 0.036, 0.044, 0.032, 2.2),
            (s * 0.096, -0.170, 0.033, 0.034, 0.024, 2.2),
            (s * 0.096, -0.198, 0.031, 0.020, 0.015, 2.0),
        ]
        out.append(loft_xz("Boot_%s" % tag, stations))
    return out


def build_choker():
    path = []
    n = 40
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        path.append(Vector((0.062 * math.cos(a), 0.004 + 0.062 * math.sin(a), 1.452)))
    return tube("Choker", path, [0.006] * (n + 1), sides=8)


def build_clothes():
    parts = []
    parts.append(build_top())
    parts.append(build_skirt())
    parts += build_jacket()
    parts.append(build_collar())
    parts += build_socks()
    parts += build_boots()
    parts.append(build_choker())
    for p in parts:
        smooth(p, math.radians(50))
    return parts


# ============================================================================
# Materiales
# ============================================================================

def make_mat(name, color, rough=0.5, metal=0.0, emit=None, alpha=1.0, sss=0.0, aniso=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        for key, val in (("Subsurface Weight", sss), ("Anisotropic", aniso)):
            if key in b.inputs:
                b.inputs[key].default_value = val
        if emit is not None:
            if "Emission Color" in b.inputs:
                b.inputs["Emission Color"].default_value = (emit[0], emit[1], emit[2], 1.0)
            if "Emission Strength" in b.inputs:
                b.inputs["Emission Strength"].default_value = 1.0
        if alpha < 1.0:
            b.inputs["Alpha"].default_value = alpha
            m.blend_method = 'BLEND'
    return m


def build_materials():
    return {
        'skin': make_mat("Skin", (0.96, 0.78, 0.68), rough=0.55, sss=0.15),
        'hair': make_mat("Hair", (0.92, 0.72, 0.30), rough=0.32, aniso=0.6),
        'horn': make_mat("Horn", (0.30, 0.22, 0.18), rough=0.35),
        'eye_white': make_mat("EyeWhite", (0.98, 0.98, 1.0), rough=0.15),
        'iris': make_mat("Iris", (0.85, 0.55, 0.15), rough=0.20, emit=(0.25, 0.12, 0.02)),
        'pupil': make_mat("Pupil", (0.02, 0.02, 0.03), rough=0.10),
        'hi': make_mat("EyeHi", (1.0, 1.0, 1.0), rough=0.05, emit=(1.0, 1.0, 1.0)),
        'lash': make_mat("Lash", (0.08, 0.06, 0.06), rough=0.4),
        'mouth': make_mat("Mouth", (0.45, 0.12, 0.14), rough=0.4),
        'fang': make_mat("Fang", (0.98, 0.96, 0.94), rough=0.2),
        'blush': make_mat("Blush", (0.95, 0.45, 0.45), rough=0.7, alpha=0.45),
        'top': make_mat("Top", (0.14, 0.14, 0.18), rough=0.65),
        'skirt': make_mat("Skirt", (0.20, 0.16, 0.24), rough=0.6),
        'jacket': make_mat("Jacket", (0.94, 0.92, 0.88), rough=0.55),
        'collar': make_mat("Collar", (0.94, 0.92, 0.88), rough=0.55),
        'sock': make_mat("Sock", (0.93, 0.92, 0.90), rough=0.75),
        'boot': make_mat("Boot", (0.22, 0.14, 0.10), rough=0.35),
        'choker': make_mat("Choker", (0.15, 0.12, 0.12), rough=0.4),
        'clay': make_mat("Clay", (0.72, 0.68, 0.64), rough=0.55),
    }


def assign_materials(face, mats):
    set_mat(face['plate'], mats['skin'])
    # ojos: asignar por orden de materiales existentes (join conserva slots)
    # más simple: todos los ojos usan iris; las capas blancas/brillos se distinguen
    # por materiales creados antes del join -> lo gestionamos abajo.
    set_mat(face['brows'], mats['lash'])
    set_mat(face['nose'], mats['skin'])
    set_mat(face['mouth'], mats['mouth'])
    set_mat(face['blush'], mats['blush'])


# ============================================================================
# Rig
# ============================================================================

BONES = [
    # (nombre, cabeza, cola, padre)
    ('Root', (0.0, 0.0, 0.060), (0.0, 0.0, 0.120), None),
    ('Spine1', (0.0, 0.0, 0.900), (0.0, 0.0, 1.020), 'Root'),
    ('Spine2', (0.0, 0.0, 1.020), (0.0, 0.0, 1.180), 'Spine1'),
    ('Chest', (0.0, 0.0, 1.180), (0.0, 0.0, 1.330), 'Spine2'),
    ('Neck', (0.0, 0.004, 1.430), (0.0, 0.004, 1.500), 'Chest'),
    ('Head', (0.0, 0.004, 1.500), (0.0, 0.004, 1.680), 'Neck'),
    ('Clavicle_R', (0.030, 0.0, 1.400), (0.110, 0.0, 1.405), 'Chest'),
    ('UpperArm_R', (0.150, -0.002, 1.400), (0.180, 0.002, 1.200), 'Clavicle_R'),
    ('ForeArm_R', (0.180, 0.002, 1.200), (0.200, 0.008, 0.950), 'UpperArm_R'),
    ('Hand_R', (0.200, 0.008, 0.950), (0.208, 0.008, 0.800), 'ForeArm_R'),
    ('Clavicle_L', (-0.030, 0.0, 1.400), (-0.110, 0.0, 1.405), 'Chest'),
    ('UpperArm_L', (-0.150, -0.002, 1.400), (-0.180, 0.002, 1.200), 'Clavicle_L'),
    ('ForeArm_L', (-0.180, 0.002, 1.200), (-0.200, 0.008, 0.950), 'UpperArm_L'),
    ('Hand_L', (-0.200, 0.008, 0.950), (-0.208, 0.008, 0.800), 'ForeArm_L'),
    ('Thigh_R', (0.086, 0.0, 0.840), (0.092, 0.004, 0.450), 'Root'),
    ('Calf_R', (0.092, 0.004, 0.450), (0.096, -0.002, 0.090), 'Thigh_R'),
    ('Foot_R', (0.096, -0.002, 0.090), (0.096, -0.140, 0.030), 'Calf_R'),
    ('Thigh_L', (-0.086, 0.0, 0.840), (-0.092, 0.004, 0.450), 'Root'),
    ('Calf_L', (-0.092, 0.004, 0.450), (-0.096, -0.002, 0.090), 'Thigh_L'),
    ('Foot_L', (-0.096, -0.002, 0.090), (-0.096, -0.140, 0.030), 'Calf_L'),
]


def build_armature():
    data = bpy.data.armatures.new("Rig")
    arm = bpy.data.objects.new("Rig", data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = data.edit_bones
    for name, head, tail, parent in BONES:
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = eb[parent]
            b.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return arm


def rig_meshes(arm, auto_objs, head_objs):
    # pesos automáticos
    if auto_objs:
        bpy.ops.object.select_all(action='DESELECT')
        for o in auto_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    # cabeza: peso 1 al hueso Head
    for o in head_objs:
        if o is None:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        vg = o.vertex_groups.new(name='Head')
        vg.add(list(range(len(o.data.vertices))), 1.0, 'REPLACE')
        mod = o.modifiers.new('Armature', 'ARMATURE')
        mod.object = arm
        o.parent = arm


# ============================================================================
# Blendshapes (52 ARKit)
# ============================================================================

def add_sk(obj, name, center, radius, disp):
    if obj is None or len(obj.data.vertices) == 0:
        return
    if not obj.data.shape_keys:
        obj.shape_key_add(name='Basis')
    kb = obj.shape_key_add(name=name, from_mix=False)
    try:
        kb.value = 0.0
    except Exception:
        pass
    c = Vector(center)
    for i, v in enumerate(obj.data.vertices):
        d = (v.co - c).length
        if d < radius:
            w = 1.0 - d / radius
            w = w * w * (3.0 - 2.0 * w)
            kb.data[i].co = v.co + disp(v.co) * w


def V(x, y, z):
    return Vector((x, y, z))


def build_blendshapes(face):
    eyes = face['eyes']
    brows = face['brows']
    mouth = face['mouth']
    nose = face['nose']
    skull = bpy.data.objects.get('Skull')

    shapes = []
    # --- ojos ---
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        ex = side * IPD / 2.0
        c = (ex, PLATE_Y, Z_EYE)
        r = 0.032
        shapes += [
            ('eyeBlink' + tag, eyes, c, r, lambda co: V(0, 0, -(co.z - Z_EYE) * 0.95)),
            ('eyeWide' + tag, eyes, c, r, lambda co: V(0, 0, (co.z - Z_EYE) * 0.35)),
            ('eyeSquint' + tag, eyes, c, r, lambda co: V(0, 0, -(co.z - Z_EYE) * 0.55)),
            ('eyeLookUp' + tag, eyes, c, r, lambda co: V(0, 0, 0.004)),
            ('eyeLookDown' + tag, eyes, c, r, lambda co: V(0, 0, -0.004)),
            ('eyeLookIn' + tag, eyes, c, r, lambda co: V(-side * 0.004, 0, 0)),
            ('eyeLookOut' + tag, eyes, c, r, lambda co: V(side * 0.004, 0, 0)),
        ]
    # --- cejas ---
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        ex = side * IPD / 2.0
        c = (ex, PLATE_Y, Z_EYE + 0.046)
        shapes += [
            ('browDown' + tag, brows, c, 0.035, lambda co: V(0, 0, -0.006)),
            ('browOuterUp' + tag, brows, c, 0.035, lambda co: V(0, 0, 0.008)),
        ]
    shapes.append(('browInnerUp', brows, (0.0, PLATE_Y, Z_EYE + 0.046), 0.045,
                   lambda co: V(0, 0, 0.007)))
    # --- mandíbula (cráneo) ---
    if skull:
        for nm, disp in (('jawOpen', V(0, 0, -0.022)), ('jawForward', V(0, -0.012, 0)),
                         ('jawLeft', V(-0.010, 0, 0)), ('jawRight', V(0.010, 0, 0))):
            shapes.append((nm, skull, (0.0, -0.030, 1.500), 0.090, lambda co, d=disp: d))
    # --- boca ---
    mc = (0.0, skull_front_y(1.503), 1.503)
    mouth_shapes = {
        'mouthClose': lambda co: V(0, 0, (1.503 - co.z) * 0.9),
        'mouthFunnel': lambda co: V(0, -0.010, 0),
        'mouthPucker': lambda co: V(0, -0.012, (1.503 - co.z) * 0.5),
        'mouthLeft': lambda co: V(-0.010, 0, 0),
        'mouthRight': lambda co: V(0.010, 0, 0),
        'mouthSmileLeft': lambda co: V(-0.004, 0, 0.008 * abs(co.x) / 0.02),
        'mouthSmileRight': lambda co: V(0.004, 0, 0.008 * abs(co.x) / 0.02),
        'mouthFrownLeft': lambda co: V(-0.003, 0, -0.006 * abs(co.x) / 0.02),
        'mouthFrownRight': lambda co: V(0.003, 0, -0.006 * abs(co.x) / 0.02),
        'mouthDimpleLeft': lambda co: V(-0.004, -0.004, 0),
        'mouthDimpleRight': lambda co: V(0.004, -0.004, 0),
        'mouthStretchLeft': lambda co: V(-0.006, 0, 0),
        'mouthStretchRight': lambda co: V(0.006, 0, 0),
        'mouthRollLower': lambda co: V(0, -0.008, (1.503 - co.z) * 0.6),
        'mouthRollUpper': lambda co: V(0, -0.008, (co.z - 1.503) * 0.6),
        'mouthShrugLower': lambda co: V(0, 0, 0.008),
        'mouthShrugUpper': lambda co: V(0, 0, -0.006),
        'mouthPressLeft': lambda co: V(-0.004, 0, (1.503 - co.z) * 0.8),
        'mouthPressRight': lambda co: V(0.004, 0, (1.503 - co.z) * 0.8),
        'mouthLowerDownLeft': lambda co: V(-0.003, 0, -0.006),
        'mouthLowerDownRight': lambda co: V(0.003, 0, -0.006),
        'mouthUpperUpLeft': lambda co: V(-0.003, 0, 0.006),
        'mouthUpperUpRight': lambda co: V(0.003, 0, 0.006),
        'tongueOut': lambda co: V(0, -0.014, -0.004),
    }
    for nm, fn in mouth_shapes.items():
        shapes.append((nm, mouth, mc, 0.035, fn))
    # --- mejillas ---
    if skull:
        shapes += [
            ('cheekPuff', skull, (0.0, -0.045, 1.520), 0.070, lambda co: V(0, -0.012, 0)),
            ('cheekSquintLeft', skull, (0.048, -0.045, 1.520), 0.045, lambda co: V(0, -0.006, 0.004)),
            ('cheekSquintRight', skull, (-0.048, -0.045, 1.520), 0.045, lambda co: V(0, -0.006, 0.004)),
        ]
    # --- nariz ---
    shapes += [
        ('noseSneerLeft', nose, (0.010, skull_front_y(1.525), 1.525), 0.030, lambda co: V(-0.004, 0, 0.004)),
        ('noseSneerRight', nose, (-0.010, skull_front_y(1.525), 1.525), 0.030, lambda co: V(0.004, 0, 0.004)),
    ]
    for nm, obj, c, r, fn in shapes:
        add_sk(obj, nm, c, r, fn)
    return len(shapes)


# ============================================================================
# Cloth y partículas de pelo
# ============================================================================

def setup_cloth(clothes, body):
    body.modifiers.new('Collision', 'COLLISION')
    for c in clothes:
        if c.name.startswith(('Skirt', 'Jacket', 'Collar', 'Top')):
            m = c.modifiers.new('Cloth', 'CLOTH')
            s = m.settings
            for attr, val in (('quality', 5), ('mass', 0.25), ('air_damping', 1.0),
                              ('tension_stiffness', 12.0), ('compression_stiffness', 12.0),
                              ('shear_stiffness', 4.0), ('bend_stiffness', 0.4),
                              ('use_sewing_stiffness', False)):
                try:
                    setattr(s, attr, val)
                except Exception:
                    pass


def setup_hair_particles(cap):
    mod = cap.modifiers.new('Hair', 'PARTICLE_SYSTEM')
    ps = cap.particle_systems[-1].settings
    ps.type = 'HAIR'
    ps.count = 250
    ps.hair_length = 0.05
    ps.render_type = 'PATH'
    ps.child_type = 'INTERPOLATED'
    ps.rendered_child_count = 8
    ps.child_radius = 0.01
    ps.brownian_factor = 0.01
    vg = cap.vertex_groups.new(name='Scalp')
    idx = [i for i, v in enumerate(cap.data.vertices) if v.co.z > 1.70]
    if idx:
        vg.add(idx, 1.0, 'REPLACE')
        psys = cap.particle_systems[-1]
        try:
            psys.vertex_group_density = 'Scalp'
        except Exception:
            pass


# ============================================================================
# Escena, luces, cámara, render
# ============================================================================

def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 640
    scene.render.resolution_y = 854
    try:
        scene.view_settings.view_transform = 'AgX'
    except Exception:
        pass
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.05, 0.065, 1.0)
        bg.inputs[1].default_value = 1.0
    scene.world = world
    bpy.ops.object.light_add(type='SUN', location=(2.5, -3.0, 4.0))
    sun = bpy.context.active_object
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(48), 0, math.radians(35))
    bpy.ops.object.light_add(type='AREA', location=(-2.6, -2.2, 2.0))
    fill = bpy.context.active_object
    fill.data.energy = 160.0
    fill.data.size = 3.0
    fill.rotation_euler = (math.radians(70), 0, math.radians(-50))
    bpy.ops.object.light_add(type='AREA', location=(0.0, 2.5, 2.2))
    rim = bpy.context.active_object
    rim.data.energy = 120.0
    rim.data.size = 2.5
    rim.rotation_euler = (math.radians(110), 0, math.radians(180))
    return scene


def aim(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def add_camera():
    bpy.ops.object.camera_add(location=(0.0, -4.0, 1.05))
    cam = bpy.context.active_object
    cam.data.lens = 62
    bpy.context.scene.camera = cam
    return cam


def render(scene, path):
    scene.render.filepath = path
    scene.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)


def clay_override(scene):
    """Contexto: muestra arcilla y restaura los materiales al salir."""
    mesh_objs = [ob for ob in bpy.data.objects if ob.type == 'MESH']
    saved = {ob: list(ob.data.materials) for ob in mesh_objs}
    m = bpy.data.materials.get('Clay')
    for ob in mesh_objs:
        ob.data.materials.clear()
        ob.data.materials.append(m)
    return saved


def clay_restore(saved):
    for ob, mats in saved.items():
        ob.data.materials.clear()
        for mm in mats:
            ob.data.materials.append(mm)


# ============================================================================
# Principal
# ============================================================================

def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    stage = int(argv[0]) if argv and argv[0].isdigit() else 3
    fast = 'fast' in argv
    scene = setup_scene()
    cam = add_camera()
    mats = build_materials()

    body = build_body()
    skull = build_skull()
    face = build_face(mats)
    horns = build_horns()
    cap = build_hair_cap()
    strands = build_hair_strands()
    clothes = build_clothes()

    meshes = [body, skull, horns, cap, strands] + list(face.values()) + list(clothes)
    for ob in meshes:
        smooth(ob)

    # --- clay previews ---
    if not fast:
        saved = clay_override(scene)
        aim(cam, (0, 0, 0.98))
        render(scene, '/home/user/blender/lindverne/preview_front.png')
        cam.location = Vector((4.0, 0.0, 1.05)); aim(cam, (0, 0, 0.98))
        render(scene, '/home/user/blender/lindverne/preview_side.png')
        cam.location = Vector((2.8, -3.0, 1.6)); aim(cam, (0, 0, 1.0))
        render(scene, '/home/user/blender/lindverne/preview_34.png')
        clay_restore(saved)

    # --- materiales ---
    set_mat(body, mats['skin'])
    set_mat(skull, mats['skin'])
    set_mat(horns, mats['horn'])
    set_mat(cap, mats['hair'])
    set_mat(strands, mats['hair'])
    for c in clothes:
        nm = c.name
        if nm.startswith('Top'):
            set_mat(c, mats['top'])
        elif nm.startswith('Skirt'):
            set_mat(c, mats['skirt'])
        elif nm.startswith(('Jacket', 'Collar')):
            set_mat(c, mats['jacket'])
        elif nm.startswith('Sock'):
            set_mat(c, mats['sock'])
        elif nm.startswith('Boot'):
            set_mat(c, mats['boot'])
        elif nm.startswith('Choker'):
            set_mat(c, mats['choker'])

    # --- rig ---
    arm = build_armature()
    auto = [body, cap, strands, horns] + list(clothes)
    head_objs = [skull, face['plate'], face['nose'], face['eyes'], face['brows'], face['mouth'], face['blush']]
    rig_meshes(arm, auto, head_objs)

    nshapes = build_blendshapes(face)
    setup_cloth(clothes, body)
    setup_hair_particles(cap)

    # --- look renders ---
    if not fast:
        cam.location = Vector((0.0, -4.0, 1.05)); aim(cam, (0, 0, 0.98))
        render(scene, '/home/user/blender/lindverne/look_front.png')
        cam.location = Vector((4.0, 0.0, 1.05)); aim(cam, (0, 0, 0.98))
        render(scene, '/home/user/blender/lindverne/look_side.png')
        cam.location = Vector((2.8, -3.0, 1.6)); aim(cam, (0, 0, 1.0))
        render(scene, '/home/user/blender/lindverne/look_34.png')
        cam.location = Vector((0.9, -1.4, 1.62)); aim(cam, (0, 0, 1.58))
        render(scene, '/home/user/blender/lindverne/look_face.png')
        cam.location = Vector((0.0, 3.6, 1.3)); aim(cam, (0, 0, 1.0))
        render(scene, '/home/user/blender/lindverne/look_back.png')

    bpy.ops.wm.save_as_mainfile(filepath='/home/user/blender/lindverne/lindverne.blend')
    print("STAGE", stage, "OK · blendshapes:", nshapes)


if __name__ == '__main__':
    main()
