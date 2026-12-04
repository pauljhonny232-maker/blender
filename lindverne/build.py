"""
Lindverne Sunbringer — generador paramétrico en Blender (bpy 5.0).

Reconstrucción del personaje de Zenless Zone Zero (HoYoverse) a partir del
diseño canónico:
  - pelo largo plateado, medio recogido en dos coletas altas
  - heterocromía: ojo izquierdo dorado, derecho azul
  - cuernos ornamentales negros con brillo rojo
  - vestido blindado azul-negro: corsé con paneles, abertura de diamante,
    hombros al descubierto, cutout de ombligo
  - mangas separadas azules, guantes negros, garter, botas con lazos-alas
  - cuello de piel, adornos sakura rosa, cristal morado

Ejecutar:
  LD_LIBRARY_PATH=<xlibs> python build.py [--stage N] [fast]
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
    if len(radii) < n:
        radii = list(radii) + [radii[-1]] * (n - len(radii))
    elif len(radii) > n:
        radii = radii[:n]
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


def cyl_panel(name, a0, a1, zs, rfun, thickness=0.006, nu=18, nv=None):
    """Panel cilíndrico (theta de a0 a a1, z de zs[0] a zs[-1]) para faldas/capas."""
    nv = nv or max(8, len(zs) * 2)
    grid = []
    for iz in range(nv + 1):
        z = zs[0] + (zs[-1] - zs[0]) * iz / nv
        row = []
        for iu in range(nu + 1):
            th = a0 + (a1 - a0) * iu / nu
            r = rfun(th, z)
            row.append(Vector((r * math.cos(th), r * math.sin(th) + 0.004, z)))
        grid.append(row)
    return panel(name, grid, thickness)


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
# Medidas (canon)
# ============================================================================
H = 1.79
Z_CHIN, Z_EYE, Z_CROWN = 1.478, 1.552, 1.752
Z_SHOULDER, Z_BUST, Z_WAIST = 1.395, 1.24, 1.02
IPD = 0.0745
EYE_W, EYE_H = 0.056, 0.038
FACE_W = 0.142
Z_HORN = 1.90
FRONT = -1.0  # el personaje mira a -Y

# ============================================================================
# Cuerpo
# ============================================================================
TORSO_SECS = [
    (0.690, 0.0, 0.012, 0.106, 0.080, 2.4),   # pelvis
    (0.740, 0.0, 0.012, 0.128, 0.096, 2.5),   # cadera
    (0.800, 0.0, 0.010, 0.136, 0.100, 2.6),
    (0.870, 0.0, 0.008, 0.126, 0.094, 2.6),
    (0.940, 0.0, 0.004, 0.112, 0.084, 2.6),
    (1.020, 0.0, 0.000, 0.103, 0.077, 2.6),   # cintura
    (1.090, 0.0, -0.002, 0.113, 0.081, 2.6),
    (1.160, 0.0, -0.004, 0.127, 0.087, 2.6),
    (1.240, 0.0, -0.006, 0.140, 0.092, 2.6),   # busto
    (1.300, 0.0, -0.006, 0.138, 0.091, 2.6),
    (1.360, 0.0, -0.004, 0.145, 0.087, 2.6),
    (1.395, 0.0, -0.002, 0.157, 0.081, 2.6),   # hombro
    (1.425, 0.0, 0.000, 0.137, 0.075, 2.6),
    (1.445, 0.0, 0.000, 0.077, 0.071, 2.4),
    (1.478, 0.0, 0.002, 0.055, 0.055, 2.2),    # base cuello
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


def build_chest():
    """Busto: dos formas suaves integradas en el torso (silueta femenina)."""
    parts = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        cx = side * 0.050
        secs = [
            (1.205, cx, -0.070, 0.058, 0.048, 2.2),
            (1.235, cx, -0.078, 0.068, 0.058, 2.2),
            (1.265, cx, -0.074, 0.062, 0.052, 2.2),
            (1.290, cx, -0.062, 0.042, 0.036, 2.0),
        ]
        rings = [superellipse(32, a, b, z, rx, ry, m) for (z, a, b, rx, ry, m) in secs]
        parts.append(loft("Chest_%s" % tag, rings))
    return join(parts, "Chest")


def build_arm(side):
    s = 1 if side == 'R' else -1
    secs = [
        (1.400, s * 0.150, -0.002, 0.054, 0.054, 2.2),
        (1.340, s * 0.163, -0.002, 0.049, 0.051, 2.2),
        (1.270, s * 0.172, 0.000, 0.044, 0.046, 2.2),
        (1.200, s * 0.180, 0.002, 0.040, 0.042, 2.2),
        (1.130, s * 0.187, 0.004, 0.037, 0.039, 2.2),
        (1.060, s * 0.193, 0.006, 0.035, 0.037, 2.2),
        (0.990, s * 0.198, 0.008, 0.032, 0.034, 2.2),
        (0.930, s * 0.202, 0.010, 0.028, 0.030, 2.2),
        (0.890, s * 0.204, 0.010, 0.025, 0.027, 2.2),
    ]
    rings = [superellipse(32, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
    return loft("Arm_%s" % side, rings)


def build_leg(side):
    s = 1 if side == 'R' else -1
    secs = [
        (0.840, s * 0.086, 0.000, 0.086, 0.100, 2.4),
        (0.740, s * 0.088, 0.000, 0.079, 0.091, 2.4),
        (0.620, s * 0.090, 0.002, 0.067, 0.077, 2.4),
        (0.500, s * 0.092, 0.004, 0.056, 0.063, 2.4),
        (0.430, s * 0.093, 0.004, 0.049, 0.055, 2.4),
        (0.320, s * 0.094, 0.004, 0.045, 0.053, 2.4),
        (0.220, s * 0.095, 0.002, 0.039, 0.047, 2.4),
        (0.140, s * 0.096, 0.000, 0.037, 0.045, 2.4),
        (0.080, s * 0.096, -0.002, 0.034, 0.041, 2.4),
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
    parts = [build_torso(), build_chest(), build_arm('R'), build_arm('L'), build_leg('R'), build_leg('L'),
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

    # heterocromía: ojo izquierdo dorado, derecho azul
    iris_mat = {'L': mats['iris_gold'], 'R': mats['iris_blue']}
    eyes_parts = {'L': [], 'R': []}
    brows = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        ex = side * IPD / 2.0
        parts = [
            (disc_xz("EyeWhite_%s" % tag, ex, Z_EYE, PLATE_Y - 0.002, EYE_W / 2, EYE_H / 2, 0.006, m=2.0, n=40), mats['eye_white']),
            (disc_xz("Iris_%s" % tag, ex, Z_EYE, PLATE_Y - 0.005, 0.0140, 0.0170, 0.004, m=2.0, n=32), iris_mat[tag]),
            (disc_xz("Pupil_%s" % tag, ex, Z_EYE, PLATE_Y - 0.007, 0.0068, 0.0084, 0.003, m=2.0, n=24), mats['pupil']),
            (disc_xz("Hi1_%s" % tag, ex - 0.005, Z_EYE + 0.007, PLATE_Y - 0.009, 0.0038, 0.0038, 0.002, m=2.0, n=16), mats['hi']),
            (disc_xz("Hi2_%s" % tag, ex + 0.006, Z_EYE - 0.007, PLATE_Y - 0.009, 0.0024, 0.0024, 0.002, m=2.0, n=12), mats['hi']),
        ]
        path = [Vector((ex - EYE_W / 2, PLATE_Y - 0.001, Z_EYE + EYE_H / 2 - 0.001)),
                Vector((ex, PLATE_Y - 0.003, Z_EYE + EYE_H / 2 + 0.006)),
                Vector((ex + EYE_W / 2, PLATE_Y - 0.001, Z_EYE + EYE_H / 2 - 0.001)),
                Vector((ex + side * 0.015, PLATE_Y + 0.002, Z_EYE + EYE_H / 2 + 0.011))]
        parts.append((tube("Lash_%s" % tag, path, [0.0035, 0.0044, 0.0040, 0.0015], sides=8), mats['lash']))
        path = [Vector((ex - 0.027, PLATE_Y - 0.002, Z_EYE + 0.040)),
                Vector((ex, PLATE_Y - 0.005, Z_EYE + 0.054)),
                Vector((ex + 0.025, PLATE_Y - 0.002, Z_EYE + 0.038))]
        brows.append(tube("Brow_%s" % tag, path, [0.0042, 0.0052, 0.0032], sides=8))
        for ob, m in parts:
            set_mat(ob, m)
            eyes_parts[tag].append(ob)
    # unir por lado para conservar los slots de iris distintos
    eyes_l = join(eyes_parts['L'], "Eyes_L")
    eyes_r = join(eyes_parts['R'], "Eyes_R")
    out['eyes'] = join([eyes_l, eyes_r], "Eyes")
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
    """Cuernos ornamentales negros con puntas de brillo rojo."""
    parts, tips = [], []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        path = [Vector((side * 0.040, 0.012, 1.690)),
                Vector((side * 0.078, 0.022, 1.760)),
                Vector((side * 0.100, 0.034, 1.830)),
                Vector((side * 0.092, 0.044, 1.880)),
                Vector((side * 0.066, 0.050, 1.910))]
        parts.append(tube("Horn_%s" % tag, path, [0.021, 0.017, 0.012, 0.007, 0.002], sides=14))
        # anillos del cuerno
        for k in range(3):
            t = 0.35 + k * 0.22
            i = int(t * (len(path) - 1))
            p = path[i]
            r = 0.017 - k * 0.004
            ring = [Vector((p.x + r * math.cos(2 * math.pi * j / 12),
                            p.y + r * math.sin(2 * math.pi * j / 12), p.z)) for j in range(12)]
            parts.append(tube("HornRing_%s_%d" % (tag, k), ring + [ring[0]], [0.003] * 13, sides=6))
        tip = cone("HornTip_%s" % tag, path[-1], path[-1] + Vector((side * -0.006, 0.004, 0.030)), 0.006)
        tips.append(tip)
    horn = join(parts, "Horns")
    smooth(horn, math.radians(50))
    tipob = join(tips, "HornTips")
    return horn, tipob


def cone(name, base, apex, r, sides=12):
    ring = [Vector((base.x + r * math.cos(2 * math.pi * i / sides),
                    base.y + r * math.sin(2 * math.pi * i / sides), base.z)) for i in range(sides)]
    verts = ring + [Vector(apex)]
    faces = [(i, (i + 1) % sides, sides) for i in range(sides)]
    faces.append(tuple(range(sides - 1, -1, -1)))
    return link_obj(name, verts, faces)


# ============================================================================
# Pelo
# ============================================================================
def build_hair_cap():
    # casquillo pegado al craneo y abierto por delante (no baja de 1.60 para no
    # tapar las cejas ni los ojos)
    secs = [
        (1.600, 0.0, 0.006, 0.068, 0.070, 2.6),
        (1.650, 0.0, 0.012, 0.072, 0.076, 2.6),
        (1.700, 0.0, 0.014, 0.066, 0.070, 2.6),
        (1.745, 0.0, 0.012, 0.046, 0.050, 2.4),
        (1.780, 0.0, 0.008, 0.020, 0.022, 2.2),
    ]
    rings = [superellipse(48, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
    return loft("HairCap", rings)


def build_strand(name, path, r0, r1, sides=10):
    radii = [r0 + (r1 - r0) * (i / (len(path) - 1)) for i in range(len(path))]
    return tube(name, path, radii, sides=sides)


def build_hair_strands():
    """Pelo plateado: masa larga + dos coletas altas + flequillo."""
    parts = []
    # masa principal que cae por la ESPALDA (hemisferio trasero, 0-180 grados;
    # 270 grados es el frente). Antes cubria tambien el pecho y lo tapaba todo.
    strands = [
        (16, 1.748, 0.98, 0.018, 0.0, 0.060),
        (38, 1.768, 1.00, 0.020, 0.5, 0.065),
        (60, 1.780, 1.02, 0.022, 1.0, 0.068),
        (82, 1.786, 1.04, 0.023, 1.5, 0.069),
        (104, 1.782, 1.02, 0.022, 2.0, 0.068),
        (126, 1.772, 1.00, 0.020, 2.5, 0.065),
        (148, 1.754, 0.96, 0.018, 3.0, 0.060),
    ]
    for i, (ang, z0, length, r, phase, rad0) in enumerate(strands):
        a = math.radians(ang)
        pts = []
        segs = 26
        for k in range(segs + 1):
            t = k / segs
            z = z0 - length * t
            rad = rad0 + 0.022 * t
            wave = 0.014 * math.sin(t * math.pi * 1.5 + phase)
            x = math.cos(a) * (rad + wave)
            y = math.sin(a) * (rad + wave) + 0.014
            pts.append(Vector((x, y, z)))
        parts.append(build_strand("Strand_%02d" % i, pts, r, r * 0.3, sides=10))
    # dos mechones que enmarcan el rostro (cortos, no tapan el pecho)
    for ang in (203, 337):
        a = math.radians(ang)
        pts = []
        for k in range(15):
            t = k / 14.0
            rad = 0.064 + 0.008 * t
            x = math.cos(a) * rad
            y = math.sin(a) * rad + 0.014
            pts.append(Vector((x, y, 1.735 - 0.40 * t)))
        parts.append(build_strand("Frame_%d" % ang, pts, 0.013, 0.004, sides=8))
    # coletas altas (pigtails): suben desde la coronilla y caen por la espalda
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        pts = [Vector((s * 0.026, 0.026, 1.735)),
               Vector((s * 0.050, 0.034, 1.800)),
               Vector((s * 0.062, 0.040, 1.858)),
               Vector((s * 0.068, 0.034, 1.775)),
               Vector((s * 0.070, 0.026, 1.645)),
               Vector((s * 0.068, 0.021, 1.490)),
               Vector((s * 0.063, 0.018, 1.335)),
               Vector((s * 0.057, 0.016, 1.195))]
        parts.append(build_strand("Pigtail_%s" % tag, pts, 0.024, 0.010, sides=12))
        # atadura de la coleta
        ring = [Vector((s * 0.050 + 0.026 * math.cos(2 * math.pi * j / 14),
                        0.034 + 0.026 * math.sin(2 * math.pi * j / 14), 1.798)) for j in range(14)]
        parts.append(tube("Tie_%s" % tag, ring + [ring[0]], [0.006] * 15, sides=8))
    # flequillo
    for i in range(11):
        a = math.radians(200 + i * 20)
        x0 = math.cos(a) * 0.062
        y0 = math.sin(a) * 0.062 + 0.016
        pts = [Vector((x0, y0, 1.725)),
               Vector((x0 * 1.06, y0 - 0.024, 1.668)),
               Vector((x0 * 0.94, y0 - 0.036, 1.618)),
               Vector((x0 * 0.86, y0 - 0.040, 1.585))]
        parts.append(build_strand("Bang_%02d" % i, pts, 0.011, 0.003, sides=8))
    # ahoge
    pts = [Vector((0.0, 0.022, 1.790)), Vector((0.032, 0.034, 1.870)),
           Vector((0.012, 0.040, 1.940)), Vector((-0.022, 0.034, 1.965))]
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


def arm_point(side, z, theta, offset=0.0):
    s = 1 if side == 'R' else -1
    secs = [
        (1.400, s * 0.150, -0.002, 0.054, 0.054),
        (1.340, s * 0.163, -0.002, 0.049, 0.051),
        (1.270, s * 0.172, 0.000, 0.044, 0.046),
        (1.200, s * 0.180, 0.002, 0.040, 0.042),
        (1.130, s * 0.187, 0.004, 0.037, 0.039),
        (1.060, s * 0.193, 0.006, 0.035, 0.037),
        (0.990, s * 0.198, 0.008, 0.032, 0.034),
        (0.930, s * 0.202, 0.010, 0.028, 0.030),
        (0.890, s * 0.204, 0.010, 0.025, 0.027),
    ]
    zs = [x[0] for x in secs]
    if z <= zs[0]:
        cx, cy, rx, ry = secs[0][1:]
    elif z >= zs[-1]:
        cx, cy, rx, ry = secs[-1][1:]
    else:
        for i in range(len(zs) - 1):
            if zs[i] <= z <= zs[i + 1]:
                t = (z - zs[i]) / (zs[i + 1] - zs[i])
                a, b = secs[i][1:], secs[i + 1][1:]
                cx, cy, rx, ry = [a[k] + (b[k] - a[k]) * t for k in range(4)]
                break
    c, s = math.cos(theta), math.sin(theta)
    return Vector((cx + (rx + offset) * c, cy + (ry + offset) * s, z))


def build_corset():
    """Corsé estructurado azul-negro con paneles de busto y abertura de diamante."""
    parts = []
    zs = [1.000, 1.05, 1.10, 1.16, 1.22, 1.28, 1.33, 1.375]
    rings = []
    for z in zs:
        cx, cy, rx, ry, m = interp_secs(TORSO_SECS, z)
        rings.append(superellipse(48, cx, cy, z, rx + 0.009, ry + 0.009, 2.6))
    parts.append(shell_loft("Corset", rings, 0.008))
    # paneles del busto (azul oscuro)
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        grid = []
        for z in (1.20, 1.24, 1.28, 1.315):
            row = []
            for k in range(9):
                th = math.radians(0 + 90 * k / 8.0) if s == 1 else math.radians(180 - 90 * k / 8.0)
                row.append(torso_point(z, th, 0.016))
            grid.append(row)
        parts.append(panel("CorsetPanel_%s" % tag, grid, 0.006))
    # abertura de diamante en el centro del pecho (piel visible)
    dz = 1.258
    dia = [Vector((0.0, torso_point(dz, -math.pi / 2, 0.020).y, dz - 0.052)),
           Vector((torso_point(dz, -math.pi / 2, 0.024).x + 0.030, torso_point(dz, -math.pi / 2, 0.020).y, dz)),
           Vector((0.0, torso_point(dz, -math.pi / 2, 0.020).y, dz + 0.052)),
           Vector((torso_point(dz, -math.pi / 2, 0.024).x - 0.030, torso_point(dz, -math.pi / 2, 0.020).y, dz))]
    parts.append(loft("DiamondCutout", [dia], cap_start=True, cap_end=True))
    # costuras verticales
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        path = [torso_point(z, math.radians(20 if s == 1 else 160), 0.014) for z in (1.01, 1.10, 1.20, 1.30, 1.37)]
        parts.append(tube("Seam_%s" % tag, path, [0.0025] * 5, sides=6))
    return parts


def build_gown():
    """Falda larga azul-negro con apertura frontal y pliegues."""
    parts = []
    zs = [1.030, 0.960, 0.880, 0.790, 0.690, 0.580, 0.460, 0.330, 0.200, 0.080, 0.020]

    def base_r(z):
        t = (1.030 - z) / (1.030 - 0.020)
        return 0.105 + 0.092 * (t ** 0.85)

    def rf(th, z):
        r = base_r(z)
        r *= 1.0 + 0.045 * math.cos(11 * th) + 0.02 * math.cos(23 * th)
        return r

    # frente dividido en dos (hueco central por donde asoma la ropa interior)
    parts.append(cyl_panel("Gown_FrontL", math.radians(212), math.radians(252), zs, rf, 0.007))
    parts.append(cyl_panel("Gown_FrontR", math.radians(288), math.radians(328), zs, rf, 0.007))
    # espalda
    parts.append(cyl_panel("Gown_Back", math.radians(20), math.radians(160), zs, rf, 0.007))
    # laterales
    parts.append(cyl_panel("Gown_SideL", math.radians(160), math.radians(212), zs, rf, 0.007))
    parts.append(cyl_panel("Gown_SideR", math.radians(328), math.radians(380), zs, rf, 0.007))
    # cinturón
    rings = [superellipse(48, 0.0, 0.004, 1.045, 0.124, 0.090, 2.4),
             superellipse(48, 0.0, 0.004, 1.005, 0.130, 0.096, 2.4)]
    parts.append(shell_loft("Belt", rings, 0.008))
    return parts


def build_sleeves():
    """Mangas separadas azules (hombros al descubierto)."""
    out = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        secs = [(1.408, s * 0.148, -0.002, 0.068, 0.068, 2.2),
                (1.360, s * 0.158, -0.002, 0.064, 0.066, 2.2),
                (1.300, s * 0.170, 0.000, 0.058, 0.060, 2.2),
                (1.240, s * 0.180, 0.002, 0.052, 0.054, 2.2),
                (1.190, s * 0.188, 0.004, 0.048, 0.050, 2.2),
                (1.150, s * 0.193, 0.005, 0.045, 0.047, 2.2)]
        rings = [superellipse(32, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
        out.append(shell_loft("Sleeve_%s" % tag, rings, 0.007))
        # borde superior de la manga
        ring = superellipse(32, s * 0.148, -0.002, 1.408, 0.068, 0.068, 2.2)
        out.append(tube("SleeveTrim_%s" % tag, ring + [ring[0]], [0.006] * len(ring), sides=8))
    return out


def build_gloves():
    """Guantes negros largos (codo a mano)."""
    out = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        secs = [(1.170, s * 0.191, 0.004, 0.046, 0.048, 2.2),
                (1.100, s * 0.196, 0.006, 0.043, 0.045, 2.2),
                (1.030, s * 0.200, 0.008, 0.039, 0.041, 2.2),
                (0.960, s * 0.203, 0.009, 0.034, 0.036, 2.2),
                (0.900, s * 0.205, 0.010, 0.031, 0.033, 2.2),
                (0.850, s * 0.206, 0.010, 0.030, 0.031, 2.2)]
        rings = [superellipse(32, cx, cy, z, rx, ry, m) for (z, cx, cy, rx, ry, m) in secs]
        out.append(shell_loft("Glove_%s" % tag, rings, 0.006))
        # borde del guante
        ring = superellipse(32, s * 0.191, 0.004, 1.170, 0.046, 0.048, 2.2)
        out.append(tube("GloveTrim_%s" % tag, ring + [ring[0]], [0.005] * len(ring), sides=8))
    return out


def build_thigh_garter():
    """Garter en el muslo con adorno de 4 puntas."""
    s = 1  # muslo derecho
    parts = []
    z = 0.690
    ring = [Vector((s * 0.088 + 0.093 * math.cos(2 * math.pi * i / 32),
                    0.002 + 0.099 * math.sin(2 * math.pi * i / 32), z)) for i in range(32)]
    parts.append(tube("ThighGarter", ring + [ring[0]], [0.007] * 32, sides=8))
    # adorno
    c = Vector((s * 0.178, -0.070, z))
    parts.append(disc_xz("GarterOrn", c.x, c.z, c.y, 0.014, 0.014, 0.006, m=2.0, n=16))
    for k in range(4):
        a = math.pi / 2 * k + math.pi / 4
        tip = Vector((c.x + 0.016 * math.cos(a), c.y, c.z + 0.016 * math.sin(a)))
        parts.append(tube("GarterSpike_%d" % k, [c, tip], [0.006, 0.002], sides=6))
    return join(parts, "ThighGarter")


def build_boots():
    """Botas negras con puntera dorada, tacón y lazos-alas traseros."""
    out = []
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        s = side
        stations = [
            (s * 0.096, 0.035, 0.560, 0.044, 0.072, 2.2),
            (s * 0.096, 0.000, 0.520, 0.048, 0.066, 2.2),
            (s * 0.096, -0.060, 0.440, 0.050, 0.046, 2.2),
            (s * 0.096, -0.120, 0.340, 0.046, 0.032, 2.2),
            (s * 0.096, -0.175, 0.240, 0.036, 0.024, 2.2),
            (s * 0.096, -0.205, 0.150, 0.022, 0.016, 2.0),
        ]
        out.append(loft_xz("Boot_%s" % tag, stations))
        # puntera dorada
        toe = loft_xz("ToeCap_%s" % tag, [
            (s * 0.096, -0.205, 0.150, 0.022, 0.016, 2.0),
            (s * 0.096, -0.185, 0.190, 0.030, 0.024, 2.0),
            (s * 0.096, -0.150, 0.235, 0.035, 0.028, 2.0),
        ])
        out.append(toe)
        # tacón dorado
        heel = loft_xz("Heel_%s" % tag, [
            (s * 0.096, 0.036, 0.150, 0.026, 0.030, 2.0),
            (s * 0.096, 0.036, 0.090, 0.024, 0.028, 2.0),
            (s * 0.096, 0.036, 0.020, 0.022, 0.026, 2.0),
        ])
        out.append(heel)
        # lazos-alas traseros
        for k, (dx, dz) in enumerate(((-0.020, 0.0), (0.020, 0.0))):
            grid = []
            for iz, z in enumerate((0.30, 0.38, 0.46, 0.52)):
                row = []
                for ix in range(6):
                    t = ix / 5.0
                    x = s * 0.096 + s * (0.02 + 0.075 * t) * (1 if k == 0 else -1)
                    y = 0.052 + 0.012 * math.sin(t * math.pi) + dx * 0.3
                    row.append(Vector((x, y + 0.02 * t, z - 0.05 * t)))
                grid.append(row)
            out.append(panel("WingBow_%s_%d" % (tag, k), grid, 0.005))
        # anillo del borde superior de la bota
        ring = [Vector((s * 0.096 + 0.046 * math.cos(2 * math.pi * i / 24),
                        0.000 + 0.068 * math.sin(2 * math.pi * i / 24), 0.560)) for i in range(24)]
        out.append(tube("BootTrim_%s" % tag, ring + [ring[0]], [0.005] * 24, sides=8))
    return out


def build_fur_collar():
    """Cuello de piel blanco grisáceo."""
    parts = []
    zs = [1.392, 1.418, 1.448, 1.470, 1.484]
    for i, z in enumerate(zs):
        r = 0.088 + 0.012 * math.sin(i * 1.2)
        ring = []
        n = 40
        for k in range(n):
            a = 2 * math.pi * k / n
            rr = r * (1 + 0.06 * math.cos(9 * a))
            ring.append(Vector((rr * math.cos(a), 0.004 + rr * math.sin(a), z)))
        parts.append(tube("FurRing_%d" % i, ring + [ring[0]], [0.011] * n, sides=8))
    return join(parts, "FurCollar")


def build_sakura():
    """Adornos sakura rosa (flores estilizadas de 5 pétalos)."""
    out = []
    for side, (cx, cz, cy) in enumerate(((-0.052, 1.300, -0.078), (0.052, 1.300, -0.078))):
        tag = 'R' if side == 0 else 'L'
        parts = []
        for p in range(5):
            a = 2 * math.pi * p / 5
            tip = Vector((cx + 0.013 * math.cos(a), cy, cz + 0.013 * math.sin(a)))
            base = Vector((cx, cy, cz))
            parts.append(tube("Petal_%d" % p, [base, tip], [0.004, 0.007], sides=6))
        parts.append(disc_xz("Core", cx, cz, cy - 0.004, 0.005, 0.005, 0.005, m=2.0, n=12))
        out.append(join(parts, "Sakura_%s" % tag))
    return out


def build_crystal():
    """Cristal morado en el centro del pecho."""
    c = Vector((0.0, -0.096, 1.318))
    secs = [
        (c.z - 0.030, 0.010),
        (c.z - 0.012, 0.018),
        (c.z + 0.010, 0.016),
        (c.z + 0.032, 0.008),
        (c.z + 0.046, 0.001),
    ]
    rings = []
    for z, r in secs:
        rings.append([Vector((c.x + r * math.cos(2 * math.pi * i / 8), c.y, z + r * 0.3 * math.sin(2 * math.pi * i / 8))) for i in range(8)])
    return loft("Crystal", rings)


def build_cape():
    """Capa/overskirt trasero."""
    zs = [1.400, 1.300, 1.150, 0.980, 0.780, 0.550, 0.320, 0.100]

    def rf(th, z):
        t = (1.400 - z) / (1.400 - 0.100)
        return 0.125 + 0.075 * (t ** 0.9)

    return [cyl_panel("Cape", math.radians(18), math.radians(162), zs, rf, 0.008)]


def build_bodysuit():
    """Ropa interior técnica (leotardo) con variantes de color.

    Cubre torso, cadera y muslo; se asoma por la abertura de diamante del
    corsé y por la apertura frontal de la falda.
    """
    parts = []
    zs = [0.740, 0.820, 0.900, 1.020, 1.10, 1.20, 1.30, 1.38]
    rings = []
    for z in zs:
        cx, cy, rx, ry, m = interp_secs(TORSO_SECS, z)
        rings.append(superellipse(40, cx, cy, z, rx + 0.003, ry + 0.003, 2.6))
    parts.append(shell_loft("Bodysuit_torso", rings, 0.004))
    # botas de muslo (muslo medio), siguiendo la sección de la pierna
    leg_secs = [(0.860, 0.086, 0.000, 0.086, 0.100, 2.4),
                (0.780, 0.088, 0.000, 0.079, 0.091, 2.4),
                (0.700, 0.090, 0.002, 0.070, 0.080, 2.4),
                (0.610, 0.091, 0.003, 0.061, 0.069, 2.4),
                (0.520, 0.092, 0.004, 0.053, 0.060, 2.4)]
    for side in (-1, 1):
        tag = 'R' if side == 1 else 'L'
        rs = [superellipse(28, side * cx, cy, z, rx + 0.003, ry + 0.003, m)
              for (z, cx, cy, rx, ry, m) in leg_secs]
        parts.append(loft("Bodysuit_thigh_%s" % tag, rs))
    return join(parts, "Bodysuit")


def build_clothes():
    parts = []
    parts += build_corset()
    parts += build_gown()
    parts += build_sleeves()
    parts += build_gloves()
    parts.append(build_thigh_garter())
    parts += build_boots()
    parts.append(build_fur_collar())
    parts += build_sakura()
    parts.append(build_crystal())
    parts += build_cape()
    parts.append(build_bodysuit())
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
        'skin': make_mat("Skin", (0.97, 0.85, 0.79), rough=0.52, sss=0.22),
        'hair': make_mat("Hair", (0.74, 0.78, 0.87), rough=0.42, aniso=0.6),
        'horn': make_mat("Horn", (0.035, 0.03, 0.04), rough=0.34),
        'horn_glow': make_mat("HornGlow", (0.6, 0.05, 0.05), rough=0.3, emit=(1.0, 0.08, 0.05)),
        'eye_white': make_mat("EyeWhite", (0.98, 0.98, 1.0), rough=0.15),
        'iris_gold': make_mat("IrisGold", (0.95, 0.70, 0.12), rough=0.18, emit=(0.5, 0.3, 0.02)),
        'iris_blue': make_mat("IrisBlue", (0.12, 0.42, 0.95), rough=0.18, emit=(0.02, 0.12, 0.5)),
        'pupil': make_mat("Pupil", (0.02, 0.02, 0.03), rough=0.10),
        'hi': make_mat("EyeHi", (1.0, 1.0, 1.0), rough=0.05, emit=(1.0, 1.0, 1.0)),
        'lash': make_mat("Lash", (0.08, 0.06, 0.06), rough=0.4),
        'mouth': make_mat("Mouth", (0.45, 0.12, 0.14), rough=0.4),
        'fang': make_mat("Fang", (0.98, 0.96, 0.94), rough=0.2),
        'blush': make_mat("Blush", (0.95, 0.45, 0.45), rough=0.7, alpha=0.45),
        'dress': make_mat("Dress", (0.045, 0.05, 0.11), rough=0.42),
        'dress_panel': make_mat("DressPanel", (0.09, 0.13, 0.30), rough=0.34),
        'sleeve': make_mat("Sleeve", (0.10, 0.16, 0.42), rough=0.40),
        'glove': make_mat("Glove", (0.02, 0.02, 0.03), rough=0.30),
        'boot': make_mat("Boot", (0.03, 0.03, 0.04), rough=0.30),
        'gold': make_mat("Gold", (0.95, 0.72, 0.25), rough=0.24, metal=1.0),
        'sakura': make_mat("Sakura", (0.95, 0.55, 0.70), rough=0.45),
        'crystal': make_mat("Crystal", (0.55, 0.20, 0.85), rough=0.12, emit=(0.6, 0.15, 0.9)),
        'fur': make_mat("Fur", (0.90, 0.90, 0.92), rough=0.80),
        'seam': make_mat("Seam", (0.85, 0.70, 0.30), rough=0.35, metal=0.8),
        'bodysuit': make_mat("Bodysuit", (0.06, 0.06, 0.09), rough=0.45),
        'bodysuit_negro': make_mat("BodysuitNegro", (0.03, 0.03, 0.045), rough=0.40),
        'bodysuit_blanco': make_mat("BodysuitBlanco", (0.90, 0.90, 0.92), rough=0.45),
        'bodysuit_azul': make_mat("BodysuitAzul", (0.10, 0.16, 0.42), rough=0.40),
        'bodysuit_rojo': make_mat("BodysuitRojo", (0.55, 0.06, 0.10), rough=0.40),
        'clay': make_mat("Clay", (0.72, 0.68, 0.64), rough=0.55),
    }


def assign_materials(face, mats):
    set_mat(face['plate'], mats['skin'])
    set_mat(face['brows'], mats['lash'])
    set_mat(face['nose'], mats['skin'])
    set_mat(face['mouth'], mats['mouth'])
    set_mat(face['blush'], mats['blush'])


# ============================================================================
# Rig
# ============================================================================
BONES = [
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
    if auto_objs:
        bpy.ops.object.select_all(action='DESELECT')
        for o in auto_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type='ARMATURE_AUTO')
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
    if skull:
        for nm, disp in (('jawOpen', V(0, 0, -0.022)), ('jawForward', V(0, -0.012, 0)),
                         ('jawLeft', V(-0.010, 0, 0)), ('jawRight', V(0.010, 0, 0))):
            shapes.append((nm, skull, (0.0, -0.030, 1.500), 0.090, lambda co, d=disp: d))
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
    if skull:
        shapes += [
            ('cheekPuff', skull, (0.0, -0.045, 1.520), 0.070, lambda co: V(0, -0.012, 0)),
            ('cheekSquintLeft', skull, (0.048, -0.045, 1.520), 0.045, lambda co: V(0, -0.006, 0.004)),
            ('cheekSquintRight', skull, (-0.048, -0.045, 1.520), 0.045, lambda co: V(0, -0.006, 0.004)),
        ]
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
        if c.name.startswith(('Gown', 'Sleeve', 'Cape', 'FurCollar', 'Corset', 'Belt')):
            m = c.modifiers.new('Cloth', 'CLOTH')
            s = m.settings
            for attr, val in (('quality', 6), ('mass', 0.22), ('air_damping', 1.0),
                              ('tension_stiffness', 14.0), ('compression_stiffness', 14.0),
                              ('shear_stiffness', 5.0), ('bend_stiffness', 0.5),
                              ('use_sewing_stiffness', False)):
                try:
                    setattr(s, attr, val)
                except Exception:
                    pass


def setup_hair_particles(cap):
    mod = cap.modifiers.new('Hair', 'PARTICLE_SYSTEM')
    ps = cap.particle_systems[-1].settings
    ps.type = 'HAIR'
    ps.count = 700
    ps.hair_length = 0.14
    ps.render_type = 'PATH'
    ps.child_type = 'INTERPOLATED'
    ps.rendered_child_count = 10
    ps.child_radius = 0.012
    ps.brownian_factor = 0.012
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
    scene.render.resolution_x = 720
    scene.render.resolution_y = 960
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
    suit = 'negro'
    for a in argv:
        if a.startswith('suit='):
            suit = a.split('=', 1)[1]
    suit_mat = {
        'negro': 'bodysuit_negro', 'blanco': 'bodysuit_blanco',
        'azul': 'bodysuit_azul', 'rojo': 'bodysuit_rojo',
    }.get(suit, 'bodysuit_negro')
    print("ropa interior:", suit)
    scene = setup_scene()
    cam = add_camera()
    mats = build_materials()

    body = build_body()
    skull = build_skull()
    face = build_face(mats)
    horns, horn_tips = build_horns()
    cap = build_hair_cap()
    strands = build_hair_strands()
    clothes = build_clothes()

    meshes = [body, skull, horns, horn_tips, cap, strands] + list(face.values()) + list(clothes)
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
    set_mat(horn_tips, mats['horn_glow'])
    set_mat(cap, mats['hair'])
    set_mat(strands, mats['hair'])
    for c in clothes:
        nm = c.name
        if nm.startswith(('CorsetPanel', 'Corset')):
            set_mat(c, mats['dress_panel'] if nm.startswith('CorsetPanel') else mats['dress'])
        elif nm.startswith('Gown') or nm.startswith('Belt'):
            set_mat(c, mats['dress'])
        elif nm.startswith('Sleeve'):
            set_mat(c, mats['sleeve'])
        elif nm.startswith('Glove'):
            set_mat(c, mats['glove'])
        elif nm.startswith(('ToeCap', 'Heel')):
            set_mat(c, mats['gold'])
        elif nm.startswith(('Boot', 'WingBow')):
            set_mat(c, mats['boot'])
        elif nm.startswith('ThighGarter'):
            set_mat(c, mats['dress_panel'])
        elif nm.startswith('FurCollar'):
            set_mat(c, mats['fur'])
        elif nm.startswith('Sakura'):
            set_mat(c, mats['sakura'])
        elif nm.startswith('Crystal'):
            set_mat(c, mats['crystal'])
        elif nm.startswith('Cape'):
            set_mat(c, mats['dress'])
        elif nm.startswith('Bodysuit'):
            set_mat(c, mats[suit_mat])
        elif nm.startswith('DiamondCutout'):
            # la abertura del corsé deja ver la ropa interior, no la piel
            set_mat(c, mats[suit_mat])
        elif nm.startswith('Seam'):
            set_mat(c, mats['seam'])
        else:
            set_mat(c, mats['dress'])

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

    # limpieza final de geometría (elimina caras degeneradas que alertan al exporter)
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            ob.data.validate(verbose=False)

    bpy.ops.wm.save_as_mainfile(filepath='/home/user/blender/lindverne/lindverne.blend')
    print("STAGE", stage, "OK · blendshapes:", nshapes, "· objetos:", len(bpy.data.objects))


if __name__ == '__main__':
    main()
