"""Boss dressing: a spiked Crown that floats above the boss castle and the Emblem on the ground below it. Run: Art/kfrun Art/env/boss.py [noshots]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
reset()
DEEP, BONE, BONE_DARK, NIGHT = "8E5412", "EFE0C2", "8C6E58", "2A2233"
TAU = 2 * math.pi

def spun(o, deg): return transform(o, Matrix.Rotation(math.radians(deg), 4, "Z"))

def shell(sections, col, sides):
    """Closed ring of revolution: sections [(radius, z), ...] go up the outside and down the inside."""
    bm = bmesh.new(); n = len(sections); R = [[bm.verts.new((r * math.cos(TAU * i / sides), r * math.sin(TAU * i / sides), z)) for r, z in sections] for i in range(sides)]
    for i in range(sides):
        a, b = R[i], R[(i + 1) % sides]
        for k in range(n): bm.faces.new((a[k], b[k], b[(k + 1) % n], a[(k + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    from kf import _object; return _object(bm, "shell", col, (0, 0, 0), (0, 0, 0), 0, 0, True)

def spike(r0, r1, z0, z1, w, th, hook=0.0):
    """Blade rising along +X from the band: it flares out, has a raised spine and hooks back at the tip."""
    bm = bmesh.new(); rows = []; n = 5
    for i in range(n):
        t = i / (n - 1); r = r0 + (r1 - r0) * math.sin(t * math.pi / 2) - hook * max(0, t - 0.6) ** 2 * 6; z = z0 + (z1 - z0) * t; k = (1.0, 0.92, 0.70, 0.40, 0.0)[i]
        s = Vector((1, 0, 0.0)) if i == 0 else Vector((0.86, 0, -0.5))
        if i == n - 1: rows.append([bm.verts.new((r, 0, z))]); break
        c = Vector((r, 0, z)); rows.append([bm.verts.new(c + Vector((0, y * w * k, 0)) + s * th * o * (0.45 + 0.55 * k)) for y, o in ((-1, 0), (0, 1), (1, 0), (0, -1))])
    for a, b in zip(rows, rows[1:]):
        for i in range(4):
            j = (i + 1) % 4; bm.faces.new((a[i], a[j], b[j], b[i]) if len(b) == 4 else (a[i], a[j], b[0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    from kf import _object; o = _object(bm, "spike", GOLD, (0, 0, 0), (0, 0, 0), 0, 0, False); gradient(o, 0.80, 1.08)
    return paint_where(o, lambda c, n: n.y > 0.15 and c.z > z0 + 0.05, mix(GOLD, GOLD_LIGHT, 0.55))

def gem(at, r, tilt, long=1.0, col=TEAM, glow=0.22):
    """Faceted jewel in a dark setting; its table points along +X before the tilt (degrees up from the horizon)."""
    g = lathe([(r * 0.95, 0), (r, r * 0.22), (r * 0.62, r * 0.62), (0.004, r * 0.70)], col=col, sides=6, smooth=False, glow=glow); paint_where(g, lambda c, n: n.z > 0.75, (col[0] if isinstance(col, tuple) else col, 0.72), glow=glow + 0.1)
    b = lathe([(r * 1.30, -r * 0.5), (r * 1.34, r * 0.02), (r * 1.10, r * 0.20), (r * 0.9, r * 0.16)], col=DEEP, sides=6, smooth=False)
    M = Matrix.Translation(at) @ Matrix.Rotation(math.radians(90 - tilt), 4, "Y") @ Matrix.Diagonal((long, 1, 1, 1)); return [transform(g, M), transform(b, M)]

def horn(side):
    """Stout bull horn sweeping out of the temple, then up to a dark tip."""
    P = [(0.33, 0.10, 0.092), (0.42, 0.10, 0.088), (0.50, 0.13, 0.076), (0.555, 0.20, 0.060), (0.565, 0.30, 0.040), (0.535, 0.40, 0.020), (0.505, 0.455, 0.0)]; cs = (BONE_DARK, "CDB48E", BONE, BONE, "D9C29C", "6B4A3C", NIGHT); sides = 8; V, F = [], []
    for k, (x, z, r) in enumerate(P):
        a, b = P[max(0, k - 1)], P[min(len(P) - 1, k + 1)]; d = Vector((b[0] - a[0], 0, b[1] - a[1])).normalized(); n = Vector((-d.z, 0, d.x))
        V += [Vector((x, 0, z)) + (n * math.cos(TAU * i / sides) + Vector((0, 1, 0)) * math.sin(TAU * i / sides)) * max(r, 0.004) for i in range(sides)]
    F = [(k * sides + i, k * sides + (i + 1) % sides, (k + 1) * sides + (i + 1) % sides, (k + 1) * sides + i) for k in range(len(P) - 1) for i in range(sides)] + [tuple(range((len(P) - 1) * sides, len(P) * sides))]
    me = bpy.data.meshes.new("horn"); me.from_pydata(V, [], F); me.update(); h = bpy.data.objects.new("horn", me); bpy.context.scene.collection.objects.link(h); paint(h, BONE); a = me.color_attributes["Col"]
    for p in me.polygons: p.use_smooth = True
    for l in me.loops: a.data[l.index].color_srgb = (*rgb(cs[l.vertex_index // sides]), 0)
    o = [h, lathe([(0.10, -0.03), (0.115, 0.0), (0.115, 0.05), (0.095, 0.065)], (0.36, 0, 0.10), GOLD_DARK, 10, (0, 88, 0))]
    return o if side > 0 else [transform(q, Matrix.Diagonal((-1, 1, 1, 1))) for q in o]

def crown():
    o = []
    band = shell([(0.335, 0.0), (0.375, 0.015), (0.375, 0.05), (0.345, 0.07), (0.355, 0.17), (0.385, 0.19), (0.385, 0.225), (0.36, 0.24), (0.31, 0.24), (0.30, 0.20), (0.285, 0.0)], GOLD, 28); gradient(band, 0.90, 1.08)
    paint_where(band, lambda c, n: 0.07 < c.z < 0.17 and math.hypot(c.x, c.y) > 0.32, GOLD_DARK); o.append(band)
    cap = lathe([(0.305, 0.10), (0.300, 0.17), (0.255, 0.255), (0.16, 0.315), (0.05, 0.335)], col=TEAM, sides=16); gradient(cap, 0.62, 0.98); o.append(cap)          # velvet
    for i in range(4):                                                                          # arches crossing over the velvet
        a = math.radians(45 + 90 * i); r = Vector((math.cos(a), math.sin(a), 0)); t = tube([r * 0.315 + Vector((0, 0, 0.21)), r * 0.265 + Vector((0, 0, 0.285)), r * 0.15 + Vector((0, 0, 0.35)), Vector((0, 0, 0.365)) + r * 0.02], 0.032, GOLD, 5, 0.9); o.append(gradient(t, 0.85, 1.08))
    o += [lathe([(0.10, 0.34), (0.115, 0.37), (0.085, 0.40)], col=GOLD_DARK, sides=8), lathe([(0.075, 0.385), (0.088, 0.42), (0.055, 0.475), (0.004, 0.50)], col=TEAM, sides=6, smooth=False, glow=0.3)]
    for i in range(8):                                                                          # blades splay outwards, so from above they make a star
        a = -90 + 45 * i; big = i % 2 == 0
        if i in (2, 6): continue                                                                # the horns take these places
        o.append(spun(spike(0.345, 0.60 if i == 0 else 0.55 if big else 0.56, 0.17, (0.52 if i == 0 else 0.68) if big else 0.50, 0.125 if big else 0.095, 0.055, 0.03), a))
    for i in range(8):                                                                          # jewels: big ones under the tall blades
        a = -90 + 45 * i
        if i in (2, 6): continue
        for g in gem((0.362, 0, 0.125) if i % 2 == 0 else (0.360, 0, 0.12), 0.062 if i % 2 == 0 else 0.042, 24): o.append(spun(g, a))
    for g in gem((0.475, 0, 0.385), 0.055, 127): o.append(spun(g, -90))                          # the camera sees the inner face of the front blade
    for i in range(8):
        for g in gem((0.347, 0, 0.242), 0.034, 90, glow=0.3): o.append(spun(g, 22.5 + 45 * i))
    o += horn(1) + horn(-1); c = transform(join(o, "Crown"), Matrix.Scale(0.84, 4))
    for v in c.data.vertices: v.co.z = max(0, v.co.z)
    bm = bmesh.new(); bm.from_mesh(c.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(c.data); bm.free()
    return ao(c, 0.5, 0.22, 32, False)

# ---- emblem: stacked flat layers, each with its own height, so nothing can flicker ----
def disc(r0, r1, z0, z1, col, n=48, glow=0.0, cols=None):
    """Annulus (r0 may be 0) sloping from z0 inside to z1 outside; cols = (inner, outer)."""
    V, F = [], []; C = []
    for i in range(n): a = TAU * i / n; V += [(r0 * math.cos(a), r0 * math.sin(a), z0), (r1 * math.cos(a), r1 * math.sin(a), z1)]
    F = [(2 * i, 2 * i + 1, (2 * i + 3) % (2 * n), (2 * i + 2) % (2 * n)) for i in range(n)] if r0 > 0 else [tuple(2 * i + 1 for i in range(n))]
    return flatmesh(V, F, col, glow, (lambda p: cols[0] if math.hypot(p[0], p[1]) < (r0 + r1) / 2 else cols[1]) if cols else None)
def flatmesh(V, F, col, glow=0.0, by=None):
    me = bpy.data.meshes.new("flat"); me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new("flat", me); bpy.context.scene.collection.objects.link(o)
    for p in me.polygons:
        if p.normal.z < 0: p.flip()
    me.update(); paint(o, col, glow)
    if by:
        a = me.color_attributes["Col"]
        for l in me.loops: c = by(V[l.vertex_index]); q, m = c if isinstance(c, tuple) else (c, 0.0); a.data[l.index].color_srgb = (*rgb(q), m)
    return o
def relief(pts, z0, z1, inset, col, side, mat=None):
    """Raised plate: a flat top and a bevelled skirt. pts counter-clockwise (x, y)."""
    P = [Vector(p) for p in pts]; n = len(P); I = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]; u, v = (b - a).normalized(), (c - b).normalized(); m = Vector((-(u.y + v.y), u.x + v.x)); m = m.normalized() if m.length > 1e-4 else Vector((-u.y, u.x)); I.append(b + m * inset / max(0.45, m.dot(Vector((-u.y, u.x)))))
    V = [(*p, z0) for p in P] + [(*p, z1) for p in I]; bm = bmesh.new(); vs = [bm.verts.new(v) for v in V]
    for i in range(n): j = (i + 1) % n; bm.faces.new((vs[i], vs[j], vs[n + j], vs[n + i]))
    f = bm.faces.new(vs[n:]); bmesh.ops.triangulate(bm, faces=[f])
    from kf import _object; o = _object(bm, "relief", side, (0, 0, 0), (0, 0, 0), 0, 0, False); paint_where(o, lambda c, k: k.z > 0.97, col); return transform(o, mat) if mat else o
def arc(cx, cy, rx, ry, a0, a1, n): return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

def sword(deg):
    M = Matrix.Rotation(math.radians(deg), 4, "Z"); up = 0.006 if deg > 0 else 0.0; z = lambda k: k + up; T = lambda o: transform(o, M)
    o = [T(relief([(-0.075, -0.46), (0.075, -0.46), (0.09, 0.80), (0.0, 0.99), (-0.09, 0.80)], z(0.010), z(0.0165), 0.026, METAL_LIGHT, METAL_DARK))]
    o.append(T(flatmesh([(-0.018, -0.44, z(0.0172)), (0.018, -0.44, z(0.0172)), (0.012, 0.66, z(0.0172)), (-0.012, 0.66, z(0.0172))], [(0, 1, 2, 3)], METAL)))
    o += [T(relief([(-0.25, -0.60), (0.25, -0.60), (0.29, -0.47), (-0.29, -0.47)], z(0.0175), z(0.0215), 0.018, GOLD, DEEP)), T(relief([(-0.045, -0.88), (0.045, -0.88), (0.045, -0.58), (-0.045, -0.58)], z(0.012), z(0.0165), 0.012, LEATHER, NIGHT)), T(relief(arc(0, -0.90, 0.085, 0.085, 0, 330, 11), z(0.0175), z(0.0215), 0.02, GOLD, DEEP))]
    return o
def skull():
    k = 0.031; head = arc(0, 0.12, 0.40, 0.38, -28, 208, 16) + [(-0.30, -0.16), (-0.215, -0.20), (-0.20, -0.36), (-0.10, -0.40), (0.10, -0.40), (0.20, -0.36), (0.215, -0.20), (0.30, -0.16)]
    out = [(x * 1.13, (y + 0.02) * 1.13 - 0.02) for x, y in head]; o = [relief(out, 0.0235, 0.0265, 0.015, NIGHT, NIGHT), relief(head, 0.0265, k, 0.045, BONE, "BFA588")]
    eye = [(-0.275, 0.055), (-0.215, -0.045), (-0.10, -0.035), (-0.055, 0.045), (-0.10, 0.115), (-0.24, 0.165)]
    for s in (-1, 1):
        f = lambda pts, g=1.0, c=(-0.165, 0.05): [((x - c[0]) * g + c[0], (y - c[1]) * g + c[1]) for x, y in pts]; e = [(x * -s, y) for x, y in eye]; e = e if s < 0 else e[::-1]; c = (0.165 * s, 0.05)
        o += [flatmesh([(x, y, k + 0.002) for x, y in e], [tuple(range(6))], NIGHT), flatmesh([(x, y, k + 0.004) for x, y in f(e, 0.52, c)], [tuple(range(6))], TEAM, 0.55)]
        horn_ = [(0.30, 0.36), (0.42, 0.20), (0.56, 0.26), (0.66, 0.40), (0.67, 0.60), (0.585, 0.50), (0.50, 0.44), (0.40, 0.43)]; h = [(x * s, y) for x, y in horn_]; o.append(relief(h if s > 0 else h[::-1], 0.0245, 0.0300, 0.028, GOLD, DEEP))
    o.append(flatmesh([(0, -0.045, k + 0.002), (-0.05, -0.135, k + 0.002), (0, -0.11, k + 0.002), (0.05, -0.135, k + 0.002)], [(0, 1, 2), (0, 2, 3)], NIGHT))
    for x in (-0.10, 0.0, 0.10): o.append(flatmesh([(x - 0.013, -0.37, k + 0.002), (x + 0.013, -0.37, k + 0.002), (x + 0.013, -0.24, k + 0.002), (x - 0.013, -0.24, k + 0.002)], [(0, 1, 2, 3)], NIGHT))
    return o
def emblem():
    o = [disc(0, 1.03, 0.004, 0.004, TEAM_DARK), disc(0.80, 0.98, 0.0062, 0.0062, TEAM), disc(1.0, 1.035, 0.004, 0.022, DEEP), disc(1.035, 1.17, 0.022, 0.022, GOLD, cols=(GOLD, GOLD_LIGHT)), disc(1.17, 1.25, 0.022, 0.0, GOLD_DARK, cols=(GOLD, DEEP))]
    for i in range(16):                                                                         # sun rays in the faction disc
        a = TAU * (i + 0.5) / 16; d = 0.085; o.append(flatmesh([(0.30 * math.cos(a), 0.30 * math.sin(a), 0.0062), (0.78 * math.cos(a - d), 0.78 * math.sin(a - d), 0.0062), (0.78 * math.cos(a + d), 0.78 * math.sin(a + d), 0.0062)], [(0, 1, 2)], TEAM))
    for i in range(12):                                                                         # studs and claws on the rim
        a = TAU * i / 12; M = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((1.10, 0, 0)); g = 0.052
        o.append(relief([(g * 1.25, 0), (0, g), (-g * 1.25, 0), (0, -g)], 0.0225, 0.030, 0.026, TEAM if i % 3 else BONE, DEEP, M))
    o += sword(42) + sword(-42) + skull(); return ao(join(o, "Emblem"), 0.4, 0.05, 24, False)

C, E = crown(), emblem()
co = [v.co for v in C.data.vertices]; print("CROWN x %.2f..%.2f y %.2f..%.2f z %.3f..%.2f tris %d" % (min(v.x for v in co), max(v.x for v in co), min(v.y for v in co), max(v.y for v in co), min(v.z for v in co), max(v.z for v in co), tris(C)))
co = [v.co for v in E.data.vertices]; print("EMBLEM r %.3f z %.4f..%.4f tris %d down-facing %d" % (max(math.hypot(v.x, v.y) for v in co), min(v.z for v in co), max(v.z for v in co), tris(E), sum(p.normal.z <= 0 for p in E.data.polygons)))
export([C, E], "Env/Boss")
if "noshots" not in sys.argv:
    three = lambda o, d: [(o, t, ((i - 1) * d, 0)) for i, t in enumerate(("neutral", "red", "purple"))]
    preview(three(C, 1.3), "envfix/boss_crown", look=(0, 0, 0.3), span=1.7, size=(1500, 760), ground="948C98", samples=48)
    preview([(C, t, (0, 0)) for t in ("red",)], "envfix/boss_crown_close", look=(0, 0, 0.3), span=1.05, size=(900, 800), ground="948C98", samples=64)
    f = os.path.join(MODELS, "Towers/Fortress_T4.fbx"); before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f, colors_type="SRGB"); cast = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in cast: o.data.transform(o.matrix_world); o.matrix_world = Matrix(); o.data.color_attributes[0].name = "Col"
    up = copy(C, Matrix.Translation((0, 0, max(v.co.z for o in cast for v in o.data.vertices) + 0.25)))
    preview([(q, t, (3 * i - 3, 0)) for i, t in enumerate(("neutral", "red", "purple")) for q in (E, up, *cast)], "envfix/boss_scene", look=(0, 0, 1.0), span=5.2, size=(1500, 860), ground="948C98", samples=32)
    preview([(q, t, (3 * i - 3, 0)) for i, t in enumerate(("neutral", "red", "purple")) for q in (E, up, *cast)], "envfix/boss_phone", look=(0, 0, 1.0), span=20, size=(461, 1000), ground="948C98", samples=32)
    preview(three(E, 2.7), "envfix/boss_emblem", look=(0, 0, 0), span=3.2, size=(1500, 640), ground="948C98", samples=32)
