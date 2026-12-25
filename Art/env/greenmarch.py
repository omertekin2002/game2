"""Greenmarch: storybook meadow. kfrun Art/env/greenmarch.py [quick]   (quick = no AO, no export, phone preview only)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
from mathutils import noise as _n, kdtree
from mathutils.geometry import delaunay_2d_cdt, convex_hull_2d
reset()
QUICK = "quick" in sys.argv
R = random.Random(11)
U = R.uniform
WATER_Z = -0.55

# ---------------------------------------------------------------- helpers
def clamp(t, a=0.0, b=1.0): return max(a, min(b, t))
def smooth(a, b, x): t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t)
def nz(x, y, f=1.0, s=0.0): return _n.noise(Vector((x * f + s, y * f - s, s * 1.7)))      # about -1..1
def mix3(a, b, t): return tuple(p + (q - p) * t for p, q in zip(a, b))
def mul3(a, k): return tuple(clamp(c * k) for c in a)

def raw(verts, faces, cols, sway=None, glow=None, sharp=None, smoothed=True, name="raw"):
    """cols: per face, either one rgb tuple or a list of rgb per corner. sway: per vertex. glow: per face."""
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    a = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER"); uv = me.uv_layers.new(name="Data"); buf = []; ub = []
    for i, f in enumerate(faces):
        c = cols[i]; per = isinstance(c, list)
        for k, v in enumerate(f):
            buf += [*(c[k] if per else c), 0.0]; ub += [sway[v] if sway else 0.0, glow[i] if glow else 0.0]
    a.data.foreach_set("color_srgb", buf); uv.data.foreach_set("uv", ub); me.color_attributes.active_color = a
    me.polygons.foreach_set("use_smooth", [smoothed] * len(faces))
    if sharp and smoothed: me.set_sharp_from_angle(angle=math.radians(sharp))
    return ob

def spline(pts, step=0.3):
    """Catmull-Rom through tuples of any size."""
    out = []; P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]; n = max(2, int(math.dist(b[:2], c[:2]) / step))
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    return out + [tuple(pts[-1])]

class Ribbon:
    """A curve with a width: signed distance and offset outlines."""
    def __init__(s, pts, step=0.3):
        s.p = spline(pts, step); fine = spline(pts, 0.06); s.f = fine; s.t = kdtree.KDTree(len(fine))
        for i, q in enumerate(fine): s.t.insert((q[0], q[1], 0), i)
        s.t.balance()
    def d(s, x, y): _, i, r = s.t.find((x, y, 0)); return r - s.f[i][2]
    def side(s, off):
        L = []; Rr = []
        for i, q in enumerate(s.p):
            a, b = s.p[max(0, i - 1)], s.p[min(len(s.p) - 1, i + 1)]; t = Vector((b[0] - a[0], b[1] - a[1])).normalized(); w = q[2] + off
            L.append((q[0] - t.y * w, q[1] + t.x * w)); Rr.append((q[0] + t.y * w, q[1] - t.x * w))
        return L, Rr

RIVER = Ribbon([(19, 21, 1.5), (13.6, 14.5, 1.25), (10.3, 9.6, 1.1), (8.7, 5, 0.95), (8.8, 0, 1.0), (8.2, -4.4, 0.9), (6.1, -7.35, 0.78), (3, -7.98, 0.66), (-2.5, -7.95, 0.64),
                (-5.4, -8.2, 0.72), (-8.4, -9.5, 0.9), (-12, -10.2, 1.0), (-19, -12.5, 1.3)])
PATHS = [Ribbon([(0.9, 7.2, 0.42), (0.7, 8.4, 0.36), (-0.5, 9.5, 0.33), (-1.3, 11.2, 0.33), (-0.4, 13.2, 0.36), (1.6, 15.5, 0.4), (2, 20, 0.5)], 0.35),
         Ribbon([(-4.8, 0.2, 0.40), (-6.2, 0.1, 0.33), (-7.8, 0.9, 0.33), (-9.4, 0.8, 0.36), (-12, -0.8, 0.4), (-18, -1.5, 0.45)], 0.35),
         Ribbon([(1.9, -8.75, 0.42), (2.0, -9.5, 0.40), (2.8, -11.0, 0.42), (2.5, -13, 0.45), (3.5, -18, 0.5)], 0.35)]
def pathd(x, y): return min(p.d(x, y) for p in PATHS)
MILL = (-3.15, 10.2)

def gz(x, y):
    """Terrain height."""
    out = max(abs(x) - 5.0, abs(y) - 7.4, 0)
    if y < -7: h = -0.13 + 0.10 * nz(x, y, 0.35, 3) * smooth(0, 3, out) - 0.02 * smooth(0, 6, out)
    else:
        a = smooth(0.2, 5.5, out)
        h = -0.13 + a * (0.42 * nz(x, y, 0.23, 5) + 0.16 * nz(x, y, 0.55, 9) + 0.12)
        h += 1.5 * smooth(11, 22, y) + 1.3 * smooth(10.5, 16, abs(x)) * smooth(-9, 0, y)
        h += 0.55 * math.exp(-((x - MILL[0]) ** 2 + (y - MILL[1]) ** 2) / 2.6) + 0.5 * math.exp(-((x - 5.6) ** 2 + (y - 11.2) ** 2) / 5)
        h -= 0.05 * smooth(0.1, -0.1, pathd(x, y))
    d = RIVER.d(x, y)
    if abs(x) < 4.92 and -8.0 < y < -7.1: return -0.85
    bank = h - 0.25 * smooth(2.2, 0.3, d) * smooth(0.0, 1.2, h + 0.3)
    return -0.85 + (bank + 0.85) * smooth(-0.12, 0.30, d)

TREES = []      # (x, y, radius) used for spacing and for painted contact shade
def free(x, y, r, gap=0.72, path=0.12):
    if abs(x) < 5.08 + r and abs(y) < 7.42 + r: return False
    if y - r < -7.45 and r > 0.44: return False
    if RIVER.d(x, y) < 0.32 + r * 0.45 or pathd(x, y) < path + r * 0.5: return False
    if math.dist((x, y), MILL) < 1.0 + r * 0.8: return False
    return all(math.dist((x, y), t[:2]) > gap * (r + t[2]) for t in TREES)

CAM, SUN = Vector((0, -15.2, 31.1)), Vector((0.379, -0.485, 0.788))
def cull(ob):
    """Drops faces that neither the fixed camera nor the sun can ever see."""
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.dot((CAM - f.calc_center_median()).normalized()) < -0.10 and f.normal.dot(SUN) < 0.22], context="FACES")
    bm.to_mesh(ob.data); bm.free(); return ob

# ---------------------------------------------------------------- foliage
ALL_ROUND = False      # obstacles may be turned by the engine, so their leaves keep a back
_ICO = {}
def ico(d):
    if d not in _ICO:
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=d, radius=1); bm.verts.ensure_lookup_table()
        _ICO[d] = ([v.co.copy() for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces]); bm.free()
    return _ICO[d]

LEAF = [("256E40", "6CB646"), ("2F7C34", "8AC440"), ("1F6650", "4FA968"), ("548430", "B2CC48"), ("2B7844", "76BE58")]

def foliage(lobes, hue, sway=0.35, flecks=0, detail=2, bumps=0.10, base=None):
    """Overlapping leafy lobes [(centre, radius, squash)], hidden faces removed, painted light above and cool below."""
    lo, hi = (rgb(c) for c in hue); V = []; F = []; C = []; S = []
    zlo = min(c[2] - r * q for c, r, q in lobes); zhi = max(c[2] + r * q for c, r, q in lobes); base = zlo if base is None else base
    iv, fc = ico(detail); s = U(0, 90); surf = []
    def inside(p, skip): return any(i != skip and ((p.x - c[0]) ** 2 + (p.y - c[1]) ** 2 + ((p.z - c[2]) / q) ** 2) < (r * 0.92) ** 2 for i, (c, r, q) in enumerate(lobes))
    for i, (c, r, q) in enumerate(lobes):
        P = []
        for v in iv:
            k = r * (1 + bumps * _n.noise(v * 2.3 + Vector((s, i * 3.1, 0))) * 1.6); P.append(Vector((c[0] + v.x * k, c[1] + v.y * k, c[2] + v.z * k * q)))
        ins = [inside(p, i) for p in P]; used = {}
        for f in fc:
            m = (iv[f[0]] + iv[f[1]] + iv[f[2]]) / 3
            if m.z < -0.45 or (m.y > 0.80 and m.z < 0.25 and not ALL_ROUND) or all(ins[j] for j in f): continue
            idx = []; cc = []
            for j in f:
                if j not in used:
                    used[j] = len(V); V.append(P[j]); S.append(sway * clamp((P[j].z - base) / max(0.3, zhi - base)))
                idx.append(used[j]); t = 0.62 * (iv[j].z * 0.5 + 0.5) + 0.38 * (P[j].z - zlo) / (zhi - zlo) + 0.10 * iv[j].x - 0.05 * iv[j].y
                cc.append(mix3(lo, hi, smooth(0.12, 1.0, t)))
            F.append(tuple(idx)); C.append(cc)
            if m.z > 0.25 and m.y < 0.35 and not any(ins[j] for j in f): surf.append((sum((P[j] for j in f), Vector()) / 3, m.normalized(), r))
    R.shuffle(surf)
    for p, n, r in surf[:flecks]:                                          # little leaf strokes
        t = n.cross(Vector((U(-1, 1), U(-1, 1), 0.3))).normalized(); b = n.cross(t); L = 0.075 + 0.045 * r; p = p + n * 0.025; k = len(V); sw = sway * clamp((p.z - base) / max(0.3, zhi - base))
        V += [p - t * L, p - b * L * 0.42 + n * 0.012, p + t * L, p + b * L * 0.42 + n * 0.012]; S += [sw] * 4; col = mul3(mix3(hi, (1, 1, 0.62), 0.25), U(0.98, 1.08))
        F.append((k, k + 1, k + 2, k + 3)); C.append(col)
    return raw(V, F, C, sway=S, name="leaf")

def tree(x, y, r=0.8, hue=None, h=None, fruit=None, detail=2, flecks=12):
    """Round storybook tree with canopy radius r."""
    TREES.append((x, y, r)); z = gz(x, y); hue = hue or R.choice(LEAF); h = h or r * U(1.0, 1.25); a0 = U(0, 6.28); n = 5 if r > 0.6 and flecks > 7 else 4
    lobes = [((x, y, z + h + r * 0.42), r * 0.74, 0.92)]
    for i in range(n):
        a = a0 + 6.283 * i / n + U(-0.2, 0.2); q = U(0.44, 0.56) * r
        lobes.append(((x + math.cos(a) * (r - q) * 1.02, y + math.sin(a) * (r - q) * 1.02, z + h + U(-0.02, 0.2) * r), q, 0.88))
    for i in range(3 if r > 0.6 and flecks > 7 else 2 if flecks > 3 else 1):                                   # crown of small lobes, off centre
        a = a0 + 0.9 + 2.2 * i; q = U(0.30, 0.44) * r; lobes.append(((x + math.cos(a) * r * U(0.30, 0.44), y + math.sin(a) * r * U(0.28, 0.40), z + h + r * U(0.78, 0.96)), q, 0.9))
    o = [foliage(lobes, hue, 0.32, flecks, detail, base=z), cyl(0.16 * r + 0.03, 0.10 * r + 0.02, h, (x, y, z - 0.05), WOOD, 6)]
    if fruit:
        for i in range(7):
            a = U(3.4, 6.0); q = r * U(0.55, 0.92); o.append(ball(0.075, (x + math.cos(a) * q, y + math.sin(a) * q, z + h + r * U(0.35, 0.8) * (1.3 - q / r) + 0.15), fruit, detail=1, sway=0.2))
    return o

def poplar(x, y, r=0.42, h=2.0, hue=None):
    TREES.append((x, y, r)); z = gz(x, y); hue = hue or R.choice(LEAF[:3])
    return [foliage([((x, y, z + h * 0.36), r, 1.15), ((x + 0.02, y, z + h * 0.58), r * 0.86, 1.3), ((x, y, z + h * 0.80), r * 0.60, 1.6)], hue, 0.4, 8, base=z), cyl(0.09, 0.07, 0.4, (x, y, z - 0.05), WOOD, 6)]

def bush(x, y, r=0.35, hue=None, berries=None, flecks=4, low=False):
    z = gz(x, y) - 0.04; hue = hue or R.choice(LEAF); a = U(0, 6.28); n = 3; k = 0.62 if low else 0.8
    TREES.append((x, y, r * 0.8))
    lobes = [((x, y, z + r * 0.38 * k), r * 0.72, k)] + [((x + math.cos(a + 2.1 * i) * r * 0.55, y + math.sin(a + 2.1 * i) * r * 0.5, z + r * 0.22 * k), r * U(0.46, 0.58), k) for i in range(n)]
    o = [foliage(lobes, hue, 0.12, flecks, base=z)]
    if berries: o += [ball(0.05, (x + U(-0.6, 0.6) * r, y + U(-0.7, 0.2) * r, z + r * U(0.72, 0.92) * k + 0.03), berries, detail=1) for _ in range(5)]
    return o

def tufts(spots):
    """Chunky three-blade grass tufts, facing the player."""
    V = []; F = []; C = []; S = []
    for x, y, s in spots:
        z = gz(x, y) - 0.02; c = rgb(R.choice(["5DAE43", "74C04B", "A5D95A", "4C9F49"]))
        for k in (-1, 0, 1):
            w = 0.045 * s; h = (0.25 if k == 0 else 0.18) * s; lean = k * 0.11 * s; b = len(V); px = x + k * 0.05 * s
            V += [(px - w, y - 0.01, z), (px + w, y - 0.01, z), (px + lean, y + 0.07 * s, z + h)]; S += [0, 0, 0.5]
            F.append((b, b + 1, b + 2)); C.append([mul3(c, 0.85), mul3(c, 0.85), mix3(c, (1, 1, 0.6), 0.35)])
    return raw(V, F, C, sway=S, name="tuft")

PETAL = dict(white=("FFFDF2", "FFC93C"), pink=("FF9CC2", "FFF1B0"), butter=("FFE778", "F0963A"), lilac=("D3B2FA", "FFF1B0"), coral=("FF9A7A", "FFF1B0"))
def flowers(spots):
    V = []; F = []; C = []; S = []
    for x, y, s, kind in spots:
        z = gz(x, y) + 0.09 * s + 0.02; p, m = (rgb(c) for c in PETAL[kind]); r = 0.095 * s; a0 = U(0, 6); k = len(V); tilt = -0.35
        V.append((x, y, z)); S.append(0.35)
        for i in range(15):
            a = a0 + (i // 3 + (0, 0.30, 0.70)[i % 3]) * 1.25664; q = r if i % 3 else r * 0.60; vx, vy = math.cos(a) * q, math.sin(a) * q
            V.append((x + vx, y + vy, z + 0.02 + vy * 0.3)); S.append(0.35)
        for i in range(15): F.append((k, k + 1 + i, k + 1 + (i + 1) % 15)); C.append([mul3(p, 0.86), p, p])
        k = len(V)
        for i in range(5): a = i * 1.2566; V.append((x + math.cos(a) * r * 0.36, y + math.sin(a) * r * 0.36, z + 0.012 + math.sin(a) * r * 0.1)); S.append(0.35)
        V.append((x, y, z + 0.05)); S.append(0.35)
        for i in range(5): F.append((k + i, k + (i + 1) % 5, k + 5)); C.append(m)
        k = len(V); g = rgb("4C9F49")                                         # two leaves at the foot
        V += [(x - 0.10 * s, y - 0.08 * s, z - 0.06 * s), (x + 0.02, y - 0.10 * s, z - 0.09 * s), (x + 0.02 * s, y, z - 0.03), (x + 0.12 * s, y - 0.06 * s, z - 0.05 * s)]; S += [0.1] * 4
        F += [(k, k + 1, k + 2), (k + 1, k + 3, k + 2)]; C += [g, mul3(g, 1.15)]
    return raw(V, F, C, sway=S, smoothed=False, name="flower")

def stone(at, r, sq=0.7, col=None, bevel=True, moss=0.0, n=14, seed=None):
    """Chunky faceted boulder."""
    q = random.Random(R.random() if seed is None else seed); bm = bmesh.new()
    for i in range(n):
        zf = 1 - 2 * (i + 0.5) / n; a = i * 2.39996 + q.uniform(-0.3, 0.3); w = math.sqrt(1 - zf * zf); k = r * q.uniform(0.86, 1.08)
        bm.verts.new((math.cos(a) * w * k, math.sin(a) * w * k, zf * k * sq))
    g = bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=list({e for e in g["geom_interior"] + g["geom_unused"] if isinstance(e, bmesh.types.BMVert)}), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(14), verts=bm.verts, edges=bm.edges)
    if bevel: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r * 0.075, segments=1, affect="EDGES", clamp_overlap=True)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.6], context="FACES")
    me = bpy.data.meshes.new("stone"); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new("stone", me); bpy.context.scene.collection.objects.link(ob)
    me.transform(Matrix.Translation(at)); me.update(); col = col or R.choice(["AAA7B4", "9F9CAD", "B4ADAA"]); paint(ob, col)
    if moss: paint_where(ob, lambda c, n: n.z > 1 - moss and c.z > at[2] + r * sq * 0.35, "6FA746")
    return gradient(ob, 0.62, 1.10)

# ---------------------------------------------------------------- ground meshes
def cdt(points, polys=(), lines=()):
    """Constrained Delaunay: returns verts, triangles and, for each triangle, the input polygons that contain it."""
    vs = [Vector(p) for p in points]; es = []; fs = []
    for q in polys:
        q = q if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, list(q[1:]) + [q[0]])) > 0 else q[::-1]; k = len(vs); vs += [Vector(p) for p in q]; fs.append(list(range(k, len(vs))))
    for q in lines: k = len(vs); vs += [Vector(p) for p in q]; es += [(i, i + 1) for i in range(k, len(vs) - 1)]
    v, _, f, _, _, of = delaunay_2d_cdt(vs, es, fs, 0, 1e-4, True); return v, f, of

def ccw(tri, v):
    a, b, c = (v[i] for i in tri); return tuple(tri) if (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x) > 0 else tuple(tri[::-1])

BOARD_A, BOARD_B = "95C968", "8AC05F"
def board():
    X, Y = 4.62, 7.02; nx, ny = 6, 9; w, h = 9 / nx, 13.8 / ny; polys = []; kind = []; q = random.Random(4)
    def rrect(cx, cy, a, b, r):
        out = []
        for sx, sy, s in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for k in range(3): t = math.radians(s + k * 45); out.append((cx + sx * (a - r) + r * math.cos(t), cy + sy * (b - r) + r * math.sin(t)))
        return out
    for i in range(nx):
        for j in range(ny):
            if (i + j) % 2 == 0: polys.append(rrect(-4.5 + (i + 0.5) * w, -6.9 + (j + 0.5) * h, w / 2 - 0.012, h / 2 - 0.012, 0.24)); kind.append("tile")
    used = []
    while len(used) < 46:                                                  # flat printed grass strokes, mostly near the rim
        x, y = q.uniform(-4.25, 4.25), q.uniform(-6.6, 6.6); rim = max(abs(x) / 4.5, abs(y) / 6.9)
        if q.random() > 0.18 + 0.82 * rim ** 3 or any(math.dist((x, y), u) < 0.75 for u in used): continue
        used.append((x, y)); s = q.uniform(0.8, 1.15); lite = q.random() < 0.5
        for k in (-1, 0, 1):
            bx = x + k * 0.085 * s; tx = bx + k * 0.05 * s; hh = (0.17 if k == 0 else 0.12) * s
            polys.append([(bx - 0.026 * s, y), (bx + 0.026 * s, y), (tx + 0.012 * s, y + hh), (tx - 0.012 * s, y + hh)]); kind.append("lite" if lite else "dark")
    pts = [(x, y) for x in (-X, X) for y in (-Y, Y)] + [(-4.5 + 0.75 * i + 0.37, -6.9 + 0.77 * j + 0.38) for i in range(12) for j in range(18)]
    v, f, of = cdt(pts, polys); A, B, LT, DK = rgb(BOARD_A), rgb(BOARD_B), rgb("A8D676"), rgb("79B254"); C = []; F = []
    for t, o in zip(f, of):
        ks = {kind[i] for i in o}; c = LT if "lite" in ks else DK if "dark" in ks else A if "tile" in ks else B; t = ccw(t, v); F.append(t); cc = []
        for i in t:
            x, y = v[i]; n = nz(x, y, 0.22, 7); e = max(abs(x) - 4.5, abs(y) - 6.9)
            col = mix3(c, rgb("B4DC6C"), clamp(0.16 + 0.28 * n)); cc.append(mul3(col, (1 + 0.035 * nz(x, y, 0.6, 2)) * (1 - 0.13 * smooth(-0.30, 0.02, e))))
        C.append(cc)
    return raw([(p.x, p.y, 0) for p in v], F, C, name="Board")

def terrain():
    hole = [(-4.75, -7.12), (4.75, -7.12), (4.75, 7.12), (-4.75, 7.12)]; lines = []; box_ = lambda L: [p for p in L if abs(p[0]) < 17.3 and -17.3 < p[1] < 24.8]
    for off in (-0.10, 0.10, 0.30):
        for L in RIVER.side(off): lines.append(box_(L))
    for P in PATHS:
        for off in (0.0, -0.08):
            for L in P.side(off): lines.append([p for p in box_(L) if RIVER.d(*p) > 0.32])
    near = kdtree.KDTree(sum(len(l) for l in lines)); k = 0
    for l in lines:
        for p in l: near.insert((*p, 0), k); k += 1
    near.balance(); pts = [(x, y) for x in (-17.5, 17.5) for y in (-17.5, 25)]
    def grid(x0, x1, y0, y1, s, skip):
        for i in range(int((x1 - x0) / s) + 1):
            for j in range(int((y1 - y0) / s) + 1):
                x = x0 + (i + 0.5 * (j % 2)) * s + U(-0.16, 0.16) * s; y = y0 + j * s + U(-0.16, 0.16) * s
                if skip(x, y) or near.find((x, y, 0))[2] < 0.22 or (abs(x) < 4.95 and abs(y) < 7.3): continue
                pts.append((x, y))
    A = lambda x, y: abs(x) < 8.2 and -10.4 < y < 13.6
    B = lambda x, y: abs(x) < 13 and -12.5 < y < 16
    grid(-8.2, 8.2, -10.4, 13.6, 0.46, lambda x, y: not A(x, y)); grid(-13, 13, -12.5, 16, 0.85, lambda x, y: A(x, y) or not B(x, y)); grid(-17.3, 17.3, -17.3, 24.8, 1.9, B)
    v, f, of = cdt(pts, [hole], lines); V = [(p.x, p.y, gz(p.x, p.y)) for p in v]; F = []; C = []
    deep, mid, warm, cool = rgb("4F9C40"), rgb("63AC44"), rgb("93C04A"), rgb("45955A"); sand, earth, dirt, dirt2 = rgb("E3CB8E"), rgb("BC8A54"), rgb("DDBE86"), rgb("CDA76C"); cache = {}
    def grass(i):
        if i not in cache:
            x, y, z = V[i]; a = nz(x, y, 0.20, 21); b = nz(x, y, 0.55, 33); c = mix3(mid, warm, smooth(0.02, 0.6, a + 0.35 * b + 0.22 * z)); c = mix3(c, cool if b > 0 else deep, smooth(0.0, 0.55, -a + 0.3 * b))
            s = 1.0
            for tx, ty, r in TREES:
                dd = math.dist((x, y + 0.12), (tx, ty)); s = min(s, 1 - 0.34 * smooth(1.25 * r, 0.35 * r, dd)) if dd < 1.3 * r else s
            cache[i] = mul3(mix3(c, cool, (1 - s) * 0.9), s)
        return cache[i]
    for t, o in zip(f, of):
        if o: continue
        t = ccw(t, v); cx = sum(v[i].x for i in t) / 3; cy = sum(v[i].y for i in t) / 3; d = RIVER.d(cx, cy)
        if d < -0.35 and all(RIVER.d(*v[i]) < -0.09 for i in t): continue        # under opaque water
        F.append(t)
        if d < 0.29: C.append([mix3(earth, sand, smooth(0.30, 0.06, RIVER.d(*v[i]))) for i in t])
        elif -0.075 < pathd(cx, cy) < 0: C.append(rgb("AD8650"))
        elif pathd(cx, cy) < 0: C.append([mix3(dirt, dirt2, clamp(0.5 + nz(v[i].x, v[i].y, 1.1, 4))) for i in t])
        else: C.append([grass(i) for i in t])
    return raw(V, F, C, sharp=48, name="Terrain")

def water():
    """Flat painted river: pale shallows, turquoise channel, crisp foam and glints."""
    lines = []; polys = []; kind = []; clip = lambda L: [p for p in L if abs(p[0]) < 17.4 and -17.4 < p[1] < 24.9]
    n = len(RIVER.p); q = random.Random(9)
    L, Rr = RIVER.side(0.16); foam = []
    for off, amp in ((-0.05, 0.05), (-0.24, 0.07)):
        a = []; b = []
        for i, p in enumerate(RIVER.p):
            s, e = RIVER.p[max(0, i - 1)], RIVER.p[min(n - 1, i + 1)]; t = Vector((e[0] - s[0], e[1] - s[1])).normalized()
            w1 = p[2] + off + amp * math.sin(i * 1.15); w2 = p[2] + off + amp * math.sin(i * 0.93 + 2); a.append((p[0] - t.y * w1, p[1] + t.x * w1)); b.append((p[0] + t.y * w2, p[1] - t.x * w2))
        foam.append((a, b))
    polys.append(L + Rr[::-1]); kind.append("body"); polys.append(foam[0][0] + foam[0][1][::-1]); kind.append("shallow"); polys.append(foam[1][0] + foam[1][1][::-1]); kind.append("deep")
    for i in range(3, n - 3):
        if abs(RIVER.p[i][0]) > 13: continue
        for _ in range(2):
            if q.random() > 0.5: continue
            p, e = RIVER.p[i], RIVER.p[i + 1]; t = Vector((e[0] - p[0], e[1] - p[1])).normalized(); o = q.uniform(-0.55, 0.55) * p[2]; c = Vector((p[0] - t.y * o, p[1] + t.x * o)); m = Vector((-t.y, t.x)); ln = q.uniform(0.12, 0.30); w = q.uniform(0.018, 0.032)
            polys.append([tuple(c - t * ln), tuple(c - t * ln * 0.3 - m * w), tuple(c + t * ln - m * w * 0.2), tuple(c + t * ln * 0.3 + m * w)]); kind.append("glint")
    v, f, of = cdt([], polys); F = []; C = []; G = []; mid, deep, sh, fo, gl = rgb("48C2C2"), rgb("2FA6B0"), rgb("86E0D4"), rgb("E9FBF2"), rgb("C8F6EE")
    for t, o in zip(f, of):
        ks = {kind[i] for i in o}
        if "body" not in ks and "shallow" not in ks: continue
        t = ccw(t, v)
        if "glint" in ks: c = gl; g = 0.25
        elif "deep" in ks: c = [mix3(mid, deep, smooth(-0.2, -0.75, RIVER.d(*v[i])) * 0.8 + 0.2 * nz(v[i].x, v[i].y, 0.5, 8)) for i in t]; g = 0
        elif "shallow" in ks: c = sh; g = 0
        else: c = fo; g = 0.05
        F.append(t); C.append(c); G.append(g)
    ob = raw([(p.x, p.y, WATER_Z) for p in v], F, C, glow=G, name="Water"); return ob

# ---------------------------------------------------------------- built things
CURB = ["CDBD9E", "BFB095", "D6C8A8", "B9AC97", "C9B795"]
def edge():
    """Hand-laid kerb around the board with a stone river wall in front."""
    o = []; q = random.Random(3)                                           # mortar bed first, so no gap shows through
    o += [box((0.32, 14.1, 0.33), (s * 4.75, 0, -0.195), "8E826C", bevel=0) for s in (-1, 1)] + [box((9.6, 0.30, 0.33), (0, 7.13, -0.195), "8E826C", bevel=0), box((9.6, 0.30, 0.86), (0, -7.11, -0.46), "7B7268", bevel=0)]
    def run(a, b, along, fixed, w, zt, zb, lens, cols, jit=0.02):
        n = max(1, round((b - a) / lens)); cuts = [a + (b - a) * i / n + (q.uniform(-0.09, 0.09) if 0 < i < n else 0) for i in range(n + 1)]
        for s, e in zip(cuts, cuts[1:]):
            m = (s + e) / 2; L = e - s - 0.018; t = zt + q.uniform(-jit, jit); c = shade(q.choice(cols), q.uniform(0.97, 1.03)); hgt = t - zb
            sz = (L, w, hgt) if along == "x" else (w, L, hgt); at = (m, fixed, zb + hgt / 2) if along == "x" else (fixed, m, zb + hgt / 2)
            b_ = box(sz, at, c, bevel=0.045); bm = bmesh.new(); bm.from_mesh(b_.data); bm.normal_update()
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.3 or f.normal.y > 0.9 and along == "x" and fixed > 0 or f.normal.x * fixed > 0.9 and along == "y"], context="FACES"); bm.to_mesh(b_.data); bm.free(); o.append(gradient(b_, 0.80, 1.03))
    for s in (-1, 1): run(-6.9, 6.9, "y", s * 4.73, 0.42, 0.055, -0.3, 0.62, CURB); run(-4.45, 4.45, "x", s * 7.13, 0.42, 0.055, -0.3, 0.62, CURB)
    run(-4.95, 4.95, "x", -7.12, 0.36, -0.24, -0.50, 0.80, ["A3988A", "AFA490", "978E88"], 0.005); run(-4.95, 4.95, "x", -7.14, 0.42, -0.485, -0.86, 0.95, ["8C8480", "988E84", "827C7E"], 0.005)
    for x in (-4.77, 4.77):
        for y in (-7.17, 7.17): o += [box((0.46, 0.46, 1.0 if y < 0 else 0.5), (x, y, -0.40 if y < 0 else -0.15), "BFB095", bevel=0.05), box((0.52, 0.52, 0.10), (x, y, 0.14), "D6C8A8", bevel=0.04), cyl(0.17, 0.05, 0.12, (x, y, 0.18), "C9B795", 8, bevel=0.02)]
    return o

def bridge(x=1.9, y0=-7.33, y1=-9.02):
    o = []; n = 12; zf = lambda t: 0.03 + 0.17 * math.sin(math.pi * t) - 0.13 * t * t; W = 1.02
    for i in range(n):
        t = (i + 0.5) / n; sl = math.degrees(math.atan2(zf(t + 0.04) - zf(t - 0.04), 0.08 * (y1 - y0)))
        o.append(box((W + U(-0.03, 0.05), abs(y1 - y0) / n - 0.018, 0.07), (x + U(-0.015, 0.015), y0 + (y1 - y0) * t, zf(t)), R.choice(["C48A52", "B97E48", "D09A60", "BF8550"]), (sl, 0, 0), 0.015))
    for s in (-1, 1):
        px = x + s * (W / 2 - 0.02); o.append(tube([(px - s * 0.06, y0 + (y1 - y0) * t, zf(t) - 0.09) for t in (0.02, 0.25, 0.5, 0.75, 0.98)], 0.06, WOOD_DARK, 5))
        for t in (0.03, 0.5, 0.97): o += [box((0.12, 0.12, 0.36), (px, y0 + (y1 - y0) * t, zf(t) + 0.14), WOOD, bevel=0.02), box((0.15, 0.15, 0.045), (px, y0 + (y1 - y0) * t, zf(t) + 0.335), WOOD_LIGHT, bevel=0.015)]
        o.append(tube([(px, y0 + (y1 - y0) * t, zf(t) + 0.25) for t in (0.0, 0.17, 0.33, 0.5, 0.67, 0.83, 1.0)], 0.038, "A56C3E", 6))
    return o

CLEAN = []      # thin parts joined after the AO bake, which would only smudge them
def windmill(x, y, yaw=14):
    z = gz(x, y) - 0.06; o = []; H = 1.9
    o += [lathe([(0.86, 0), (0.86, 0.14), (0.78, 0.22), (0.76, 0.24)], (x, y, z), "B9AE9F", 14)]
    body = lathe([(0.72, 0.2), (0.66, 0.55), (0.60, 0.9), (0.53, 1.3), (0.47, H)], (x, y, z), "EDDDBC", 14); o.append(gradient(body, 0.84, 1.04))
    o.append(lathe([(0.655, 0.68), (0.70, 0.70), (0.69, 0.78), (0.63, 0.80)], (x, y, z), WOOD, 14)); o.append(lathe([(0.50, H - 0.10), (0.60, H - 0.06), (0.60, H + 0.02), (0.5, H + 0.04)], (x, y, z), WOOD, 14))
    cap = lathe([(0.66, 0), (0.60, 0.14), (0.565, 0.14), (0.47, 0.34), (0.435, 0.34), (0.28, 0.54), (0.25, 0.54), (0.03, 0.72)], (x, y, z + H), "9C6A4A", 14); o += [gradient(cap, 0.78, 1.12), ball(0.075, (x, y, z + H + 0.74), "F1E8D4", detail=1)]
    o += door((x + 0.05, y - 0.68, z + 0.2), 0.30, 0.42); o += window((x + 0.05, y - 0.56, z + 1.12), w=0.15, h=0.22)
    parts = [cyl(0.075, 0.075, 0.42, (0, 0.36, 0), WOOD_DARK, 8, (90, 0, 0)), cyl(0.15, 0.10, 0.12, (0, 0.0, 0), WOOD, 8, (90, 0, 0), bevel=0.02)]
    for k in range(4):
        a = 90 * k + 28; blade = [box((0.07, 0.05, 1.42), (0, 0, 0.74), WOOD, bevel=0.012), box((0.31, 0.03, 1.08), (0.20, 0.012, 0.88), "FFF6E2", bevel=0.01), box((0.045, 0.05, 1.12), (0.365, 0, 0.88), WOOD, bevel=0.01)]
        blade += [box((0.38, 0.05, 0.045), (0.19, -0.008, zz), WOOD, bevel=0.01) for zz in (0.34, 0.70, 1.06, 1.42)]
        parts.append(transform(join(blade, "blade"), Euler((0, math.radians(a), 0)).to_matrix().to_4x4()))
    hub = join(parts, "sails"); transform(hub, Matrix.Translation((x + 0.18, y - 0.80, z + H + 0.16)) @ Euler((math.radians(-24), 0, math.radians(yaw))).to_matrix().to_4x4()); CLEAN.append(hub); return o

def cottage(x, y, yaw=14):
    TREES.append((x, y, 1.2)); g = lambda w, h: [(-w / 2, 0), (w / 2, 0), (w / 2, h), (0, h + w * 0.42), (-w / 2, h)]
    p = [box((1.62, 1.36, 0.24), (0, 0, 0.06), "B9AE9F", bevel=0.04), gradient(prism(g(1.2, 0.85), 1.5, (0, 0, 0.1), "E2D2B2", (0, 0, 90)), 0.86, 1.03)]
    for s in (-1, 1):
        for i in range(4): t = (i + 0.5) / 4; p.append(gradient(box((1.86 - 0.05 * i, 0.30, 0.11), (0, s * (0.84 - 0.74 * t), 0.84 + 0.62 * t), "C9965A", (s * -40, 0, 0), 0.03), 0.85, 1.08))
    p += [box((1.9, 0.18, 0.12), (0, 0, 1.50), "A8773F", bevel=0.04), box((0.26, 0.26, 0.7), (0.5, 0.25, 1.45), "C6BAA6", bevel=0.03), box((0.34, 0.34, 0.09), (0.5, 0.25, 1.82), "AEA397", bevel=0.02)]
    p += door((-0.1, -0.60, 0.16), 0.30, 0.48); p += window((0.45, -0.60, 0.42), w=0.18, h=0.24) + window((-0.55, -0.60, 0.42), w=0.18, h=0.24)
    return transform(join(p, "cottage"), Matrix.Translation((x, y, gz(x, y) - 0.02)) @ Euler((0, 0, math.radians(yaw))).to_matrix().to_4x4())

def fence(pts, gap=0.62):
    L = [p for p in spline([(*p, 0) for p in pts], 0.05)]; acc = 0; posts = [L[0]]; o = []
    for a, b in zip(L, L[1:]):
        acc += math.dist(a, b)
        if acc >= gap: posts.append(b); acc = 0
    for p in posts: o.append(box((0.10, 0.10, 0.46), (p[0], p[1], gz(p[0], p[1]) + 0.17), "B98451", (U(-4, 4), U(-4, 4), U(0, 40)), 0.02, taper=0.86))
    for a, b in zip(posts, posts[1:]):
        for zz in (0.14, 0.29):
            A = Vector((a[0], a[1] - 0.05, gz(a[0], a[1]) + zz + U(-0.012, 0.012))); B = Vector((b[0], b[1] - 0.05, gz(b[0], b[1]) + zz + U(-0.012, 0.012))); o.append(tube([A - (B - A) * 0.08, B + (B - A) * 0.08], 0.034, "D3A066", 5))
    return o

def sheep(x, y, yaw):
    p = [foliage([((0, 0, 0.27), 0.20, 0.9), ((0.13, 0, 0.28), 0.15, 0.95), ((-0.13, 0, 0.28), 0.16, 0.95)], ("D8D0CC", "FFFCF2"), 0, 0), ball(0.095, (0.29, 0, 0.34), "4A4152", (1.15, 0.85, 0.95), 1), ball(0.085, (0.235, 0, 0.42), "FFFCF2", detail=1)]
    p += [cyl(0.03, 0.03, 0.16, (a, b, 0), "4A4152", 5) for a in (-0.13, 0.13) for b in (-0.09, 0.09)] + [ball(0.045, (0.26, s * 0.10, 0.36), "4A4152", (0.7, 1.4, 0.6), 1) for s in (-1, 1)]
    return transform(join(p, "sheep"), Matrix.Translation((x, y, gz(x, y) - 0.01)) @ Euler((0, 0, math.radians(yaw))).to_matrix().to_4x4() @ Matrix.Scale(1.15, 4))

def duck(x, y, yaw, s=1.0, col="FFFBEF"):
    p = [ball(0.15, (0, 0, 0.05), col, (1.35, 0.9, 0.7), 2), ball(0.085, (0.15, 0, 0.19), col, detail=2), cyl(0.045, 0.012, 0.09, (0.21, 0, 0.18), "FF9A3C", 6, (0, 90, 0)), ball(0.06, (-0.19, 0, 0.11), col, (1.3, 0.8, 0.7), 1)]
    return transform(join(p, "duck"), Matrix.Translation((x, y, WATER_Z)) @ Euler((0, 0, math.radians(yaw))).to_matrix().to_4x4() @ Matrix.Scale(s, 4))

def lily(x, y, r, flower=False):
    n = 9; a0 = U(0, 6); V = [(x, y, WATER_Z + 0.035)] + [(x + math.cos(a0 + 5.6 * i / n) * r, y + math.sin(a0 + 5.6 * i / n) * r, WATER_Z + 0.03) for i in range(n + 1)]
    c = rgb(R.choice(["5DB457", "74C255"])); o = [raw(V, [(0, i, i + 1) for i in range(1, n + 1)], [[mul3(c, 0.82), c, c]] * n, smoothed=False)]
    if flower: o.append(cyl(0.035, 0.085, 0.07, (x, y, WATER_Z + 0.04), "FFB3D1", 6)); o.append(ball(0.035, (x, y, WATER_Z + 0.11), "FFE778", detail=1))
    return o

def reeds(x, y, n=5):
    o = []; z = WATER_Z - 0.05
    for i in range(n):
        a, b = x + U(-0.16, 0.16), y + U(-0.08, 0.08); h = U(0.38, 0.62); o.append(prism([(-0.045, 0), (0.045, 0), (U(-0.12, 0.12), h)], 0.02, (a, b, z), R.choice(["6DB04A", "8CC452", "55A04C"]), sway=0.0))
        if i == 1: o.append(cyl(0.036, 0.03, 0.13, (a + 0.05, b, z + h * 0.86), "8A5636", 6))
    return o

def log(x, y, yaw):
    z = gz(x, y); return transform(join([cyl(0.13, 0.12, 0.7, (-0.35, 0, 0.1), WOOD, 8, (0, 90, 0)), cyl(0.105, 0.105, 0.012, (0.345, 0, 0.1), "E0B47C", 8, (0, 90, 0)), cyl(0.06, 0.05, 0.13, (0.05, 0, 0.18), WOOD, 6)], "log"), Matrix.Translation((x, y, z)) @ Euler((0, 0, math.radians(yaw))).to_matrix().to_4x4())

def mushroom(x, y, s=1.0):
    z = gz(x, y); return [cyl(0.035 * s, 0.03 * s, 0.11 * s, (x, y, z), "FFF3DC", 6), lathe([(0.095 * s, 0), (0.08 * s, 0.05 * s), (0.03 * s, 0.085 * s)], (x, y, z + 0.09 * s), "E07F5C", 8)] + [ball(0.022 * s, (x + a * s, y + b * s, z + (0.09 + c) * s), "FFF6E2", (1, 1, 0.6), 1) for a, b, c in ((0, -0.01, 0.087), (0.05, -0.035, 0.055), (-0.045, -0.045, 0.052))]

# ---------------------------------------------------------------- composition
def grove(cx, cy, n, spread, r0=0.95, hues=None, skirt=5, detail=2, flecks=12):
    """One big tree in the heart, medium ones around it, bushes at the hem."""
    o = []; k = 0; tries = 0
    while k < n and tries < 400:
        tries += 1; a = U(0, 6.283); d = 0 if tries == 1 else spread * math.sqrt(R.random()); r = r0 * (1 if k == 0 else U(0.58, 0.88)); x, y = cx + d * math.cos(a), cy + d * math.sin(a) * 0.85
        if free(x, y, r): o += tree(x, y, r, hue=R.choice(hues) if hues else None, detail=detail, flecks=flecks); k += 1
    k = tries = 0
    while k < skirt and tries < 300:
        tries += 1; a = U(3.0, 6.5); d = spread * U(0.9, 1.35) + 0.35; r = U(0.24, 0.42); x, y = cx + d * math.cos(a), cy + d * math.sin(a)
        if free(x, y, r, 0.8): o += bush(x, y, r); k += 1
    return o

def scenery():
    o = []; L = LEAF; TREES.extend([(2.3, 9.5, 0.3), (1.6, 10.45, 0.3), (-6.6, -0.9, 0.3), (6.0, 0.7, 0.3), (5.95, 1.7, 0.3)])
    # behind the board, inside the phone frame: windmill left, orchard grove right, open meadow and path between
    o += windmill(*MILL)
    o += grove(4.35, 9.7, 4, 1.35, 1.0, [L[0], L[1], L[4]], 4); o += grove(-5.9, 9.3, 3, 1.0, 0.92, [L[2], L[0]], 3); o += tree(1.95, 12.6, 0.85, L[3]); o += tree(3.3, 12.3, 0.95, L[2]); o += poplar(-4.9, 12.0, 0.42, 2.1, L[2]); o += poplar(-4.1, 12.5, 0.38, 1.8, L[0]); o += tree(-2.0, 13.4, 0.8, L[1])
    # left side: farm
    o += grove(-6.7, 5.3, 4, 1.25, 1.0, [L[1], L[4], L[3]], 5); o.append(cottage(-9.6, 2.9)); o += grove(-7.0, -3.6, 3, 1.1, 0.92, [L[0], L[2], L[4]], 5); o += tree(-8.0, 2.9, 0.62, L[3], fruit="F0674E"); o += grove(-11.6, 5.8, 5, 1.8, 1.15, None, 4, flecks=7)
    o += grove(-11.4, -5.6, 4, 1.6, 1.05, None, 4, flecks=7); o += grove(-14.6, 1.6, 3, 1.4, 1.2, None, 2, flecks=5); o += grove(-9.8, 11.2, 5, 2.0, 1.15, None, 3, flecks=7)
    # right side: wood along the river
    o += grove(6.25, 3.6, 2, 0.6, 0.8, [L[4], L[1]], 3); o += grove(6.7, 6.9, 3, 1.0, 0.95, [L[2], L[0]], 3); o += grove(6.4, -2.6, 2, 0.7, 0.80, [L[3], L[1]], 4); o += grove(11.6, 4.0, 5, 1.7, 1.15, None, 4, flecks=7)
    o += grove(11.8, -2.6, 5, 1.8, 1.1, None, 4, flecks=7); o += grove(8.0, 12.6, 4, 1.7, 1.15, None, 2, flecks=6); o += grove(15, 1.0, 3, 1.5, 1.25, None, 0, flecks=4); o += grove(14.2, 10.2, 3, 1.5, 1.3, None, 0, flecks=4)
    for x, y, r in ((-15, 9, 1.4), (-13, 13.5, 1.4), (-8.5, 16.5, 1.5), (-4, 17.5, 1.5), (0, 18.5, 1.5), (4.8, 16.5, 1.4), (8.6, 17, 1.5), (13, 19, 1.6), (-14.8, -4.6, 1.2)):
        if free(x, y, r): o += tree(x, y, r, flecks=3, detail=1)
    # fences frame the clearings
    o += fence([(-1.7, 8.2), (-3.0, 8.5), (-4.5, 8.35)]); o += fence([(1.7, 8.25), (2.6, 8.0), (3.4, 8.05)], 0.58); o += fence([(-5.6, 1.0), (-6.6, 1.0), (-7.4, 1.65)]); o += fence([(-7.4, -1.3), (-9.0, -1.1), (-10.8, -1.7), (-11.0, -3.2)])
    # vegetable patch beside the cottage
    for i in range(4):
        y = -1.95 - 0.5 * i; o.append(box((2.2, 0.30, 0.16), (-9.5, y, gz(-9.5, y) + 0.0), "A8764A", bevel=0.05)); TREES.append((-9.5, y, 0.5))
        for j in range(6): o.append(ball(0.13, (-10.4 + 0.36 * j, y, gz(-9.5, y) + 0.13), ["9AD648", "74C255", "FF9F4A", "B7DD6A"][i], (1, 1, 0.75), 1, sway=0))
    o += [sheep(2.3, 9.5, 200), sheep(1.6, 10.45, 330), sheep(-6.6, -0.9, 20), sheep(6.0, 0.7, 150)]
    # riverside in front: low, detailed, the closest thing to the player
    o += bridge(); o += [duck(-1.3, -7.95, 200), duck(-0.78, -8.15, 195, 0.72, "FFE9A0"), duck(-0.42, -7.98, 190, 0.66, "FFE9A0"), duck(8.75, 1.6, 100)]
    for x, y, r, f in ((-3.4, -8.25, 0.17, 1), (-3.05, -8.02, 0.12, 0), (-3.7, -7.95, 0.13, 0), (3.55, -7.75, 0.15, 1), (3.9, -7.95, 0.12, 0), (8.3, -1.4, 0.2, 1), (8.55, -1.9, 0.15, 0), (9.2, 3.4, 0.18, 0)): o += lily(x, y, r, f)
    for x, y in ((-4.35, -7.52), (-2.35, -7.48), (3.05, -7.5), (4.3, -8.45), (7.7, 1.4), (7.75, -3.2), (9.8, 4.2), (0.35, -8.5)): o += reeds(x, y)
    for x, y, r in ((-1.75, -7.50, 0.17), (-1.48, -7.44, 0.11), (0.95, -7.48, 0.16), (2.85, -8.52, 0.18), (4.55, -7.6, 0.2), (-4.0, -8.62, 0.2), (-3.72, -8.6, 0.12), (7.95, -0.4, 0.26), (9.75, -0.2, 0.3), (9.7, 6.2, 0.3), (7.5, 4.2, 0.25), (-6.6, -8.1, 0.28)):
        o.append(stone((x, y, WATER_Z + 0.02), r, 0.8, moss=0.12))
    for x, y, r, b in ((-2.9, -9.05, 0.34, None), (-3.4, -9.25, 0.28, "FF8FB4"), (0.35, -9.1, 0.27, None), (3.35, -9.0, 0.33, "FFF3DC"), (3.85, -9.2, 0.28, None), (-5.3, -9.5, 0.36, None), (5.6, -9.0, 0.38, None), (6.3, -9.2, 0.3, "FF8FB4"), (-7.0, -7.7, 0.4, None), (7.8, -8.3, 0.42, None), (-0.9, -10.0, 0.36, None), (4.6, -10.6, 0.4, None), (-7.6, -11.2, 0.4, None), (9.6, -7.4, 0.42, None), (11, -9, 0.42, None)):
        o += bush(x, y, r, berries=b, low=True)
    for x, y, r in ((5.6, 5.4, 0.24), (5.75, -4.6, 0.26), (5.45, -4.95, 0.15), (-5.6, -5.6, 0.3), (-5.95, -5.9, 0.17), (-5.5, 7.6, 0.26), (0.2, 8.0, 0.17), (1.45, 7.8, 0.13), (-1.6, 9.0, 0.16), (2.9, 11.0, 0.24), (3.2, 10.85, 0.14), (1.2, -9.15, 0.15), (2.7, -9.3, 0.13), (-7.2, 8.2, 0.33), (7.0, 9.7, 0.36), (-12.6, 2.4, 0.4), (10.6, 0.8, 0.4)): o.append(stone((x, y, gz(x, y) + r * 0.25), r, 0.72, moss=0.10))
    o += [log(5.95, 1.7, 65), log(-6.6, -6.7, 20)]
    for x, y, s in ((-4.35, 9.2, 1.2), (5.7, -1.0, 1.2), (5.9, -1.25, 0.8), (-0.35, -8.98, 1.0), (-0.2, -9.12, 0.7), (-5.5, 3.4, 1.2), (-5.7, 3.2, 0.8)): o += mushroom(x, y, s)
    # flower drifts and grass tufts
    drifts = [(-0.4, 8.25, 0.55, 9, ("white", "butter")), (2.75, 8.75, 0.6, 8, ("pink", "white")), (0.55, 11.2, 0.7, 9, ("lilac", "white")), (-4.6, 7.95, 0.5, 6, ("pink", "coral")), (1.0, 13.0, 0.6, 5, ("butter",)), (-1.9, -9.0, 0.55, 10, ("white", "pink")), (0.9, -9.05, 0.35, 4, ("butter",)), (2.95, -9.05, 0.28, 4, ("lilac", "white")), (4.5, -9.05, 0.45, 7, ("coral", "butter")), (-4.3, -9.05, 0.4, 6, ("lilac", "white")),
              (5.6, 2.3, 0.45, 6, ("pink", "white")), (5.55, -0.3, 0.5, 7, ("butter", "white")), (-5.7, -1.3, 0.6, 9, ("white", "coral")), (-5.55, 2.4, 0.45, 7, ("lilac", "white")), (5.7, -5.6, 0.5, 7, ("white", "pink")), (-5.6, -6.6, 0.5, 6, ("butter", "white")), (-8.2, -0.4, 0.6, 7, ("pink", "white")), (10.4, 1.6, 0.6, 6, ("butter", "white")), (7.0, 0.6, 0.6, 7, ("lilac", "pink")), (-9.4, 6.9, 0.8, 7, ("white", "butter")), (0.0, -10.6, 0.8, 7, ("pink", "white"))]
    fl = []; tf = []
    def ok(x, y, m=0.06): return not (abs(x) < 5.05 and abs(y) < 7.45) and RIVER.d(x, y) > 0.36 and pathd(x, y) > m and all(math.dist((x, y), t[:2]) > t[2] * 0.8 for t in TREES) and math.dist((x, y), MILL) > 0.98
    for cx, cy, s, n, ks in drifts:
        k = t = 0
        while k < n and t < 90:
            t += 1; x, y = cx + R.gauss(0, 0.55) * s, cy + R.gauss(0, 0.45) * s
            if ok(x, y) and all(math.dist((x, y), f[:2]) > 0.17 for f in fl): fl.append((x, y, U(0.85, 1.3), ks[0] if R.random() < 0.7 else ks[-1])); k += 1
    while len(tf) < 230:
        x, y = R.gauss(0, 5.5), U(-10.6, 14)
        if ok(x, y) and nz(x, y, 0.8, 14) > -0.05: tf.append((x, y, U(0.8, 1.35)))
    o += [flowers(fl), tufts(tf)]
    return o

# ---------------------------------------------------------------- obstacles
def rock(name, build):
    global ALL_ROUND; ALL_ROUND = True
    ob = join(build(), name); vs = ob.data.vertices; z0 = 0.0
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True); bm.to_mesh(ob.data); bm.free()
    for _ in range(60):                                                    # centre the footprint on its bounding circle
        far = max(ob.data.vertices, key=lambda v: math.hypot(v.co.x, v.co.y)).co; transform(ob, Matrix.Translation((-far.x * 0.04, -far.y * 0.04, 0)))
    transform(ob, Matrix.Diagonal((1.9 / ob.dimensions.x, 1.8 / ob.dimensions.y, 1, 1)))
    k = 1 / max(math.hypot(v.co.x, v.co.y) for v in ob.data.vertices); transform(ob, Matrix.Diagonal((k, k, 1.6 / max(v.co.z for v in ob.data.vertices), 1)))
    return ao(ob, 0.55, 0.5, 28)

def crag(at, r, h, seed, col="A6A3B3", sides=7, taper=0.74, lean=(0, 0), slope=0.12, squash=0.85, moss=0):
    """Chiselled boulder: irregular column with a broad bright top plane, bevelled edges and per-face tint."""
    q = random.Random(seed); bm = bmesh.new(); lv = []; a0 = q.uniform(0, 6); an = [a0 + 6.283 * (i + q.uniform(-0.22, 0.22)) / sides for i in range(sides)]; rr = [r * q.uniform(0.88, 1.08) for _ in an]
    sx, sy = q.uniform(-1, 1) * slope, -abs(q.uniform(0.6, 1)) * slope
    for t, k in ((0, 1.0), (0.55, 0.97), (1, taper)):
        lv.append([bm.verts.new((math.cos(a) * b * k + lean[0] * t, math.sin(a) * b * k * squash + lean[1] * t, h * t + (math.cos(a) * b * sx - math.sin(a) * b * sy + q.uniform(-0.03, 0.03)) * t)) for a, b in zip(an, rr)])
    for a, b in zip(lv, lv[1:]):
        for i in range(sides): bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    bm.faces.new(lv[2]); bm.normal_update()
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.2], offset=0.055 * r + 0.012, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); me = bpy.data.meshes.new("crag"); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new("crag", me); bpy.context.scene.collection.objects.link(ob)
    me.transform(Matrix.Translation(at)); me.update(); paint(ob, col); cs = ob.data.color_attributes["Col"]
    for p in me.polygons:
        k = (1.20 if p.normal.z > 0.8 else 1.10 if p.normal.z > 0.35 else 0.86) * (1 + 0.05 * math.sin(p.normal.x * 9 + p.normal.y * 5)); c = mix3(rgb(col), rgb("C9BFA8"), 0.35 * clamp(p.normal.z)); c = mul3(c, k)
        for l in p.loop_indices: cs.data[l].color_srgb = (*c, 0)
    out = [gradient(ob, 0.66, 1.04)]
    if moss:                                                                # soft pads draped over the back of the top
        top = Vector(at) + Vector((lean[0], lean[1], h)); g = [((top.x + dx * r, top.y + dy * r, top.z - 0.02 + dy * r * abs(sy)), k * r * moss, 0.34) for dx, dy, k in ((-0.18, 0.20, 0.50), (0.26, 0.26, 0.40), (-0.46, -0.06, 0.28))]
        out.append(foliage(g, ("3E7F36", "86BE48"), 0, 0))
    return out
def rock_a():       # tall crag shouldered by two smaller ones
    return crag((0.08, 0.16, -0.05), 0.66, 1.55, 5, moss=1, lean=(-0.06, 0.05)) + crag((-0.52, -0.22, -0.05), 0.44, 0.88, 8, "9A97A9", 6, moss=0.9) + crag((0.50, -0.40, -0.05), 0.36, 0.52, 13, "B0ABB0", 6) + crag((0.02, -0.74, -0.05), 0.20, 0.27, 6, "9A97A9", 5) + rock_dress([(-0.28, -0.74, 0.18), (0.80, 0.06, 0.18)], 4)
def rock_b():       # broad stacked slabs
    return crag((0, 0.02, -0.05), 0.84, 0.62, 12, "9A97A9", 8, 0.86, moss=0.75, slope=0.05) + crag((0.10, 0.10, 0.50), 0.58, 0.58, 21, "A9A5B2", 7, 0.84, slope=0.07) + crag((0.02, 0.14, 1.02), 0.38, 0.48, 34, "B3AEB4", 6, 0.78, moss=0.9) + crag((-0.62, -0.60, -0.05), 0.22, 0.32, 7, "B0ABB0", 5) + rock_dress([(0.55, -0.70, 0.20), (-0.86, 0.0, 0.14)], 9)
def rock_c():       # three standing stones
    return crag((-0.40, 0.24, -0.05), 0.42, 1.55, 14, "A09DAE", 6, 0.70, (-0.05, 0.05), moss=0.95) + crag((0.44, 0.20, -0.05), 0.38, 1.15, 25, "AEA9B1", 6, 0.72, (0.08, 0.02), moss=0.8) + crag((0.02, -0.40, -0.05), 0.42, 0.62, 31, "9A97A9", 7, 0.80) + crag((0.62, -0.52, -0.05), 0.19, 0.28, 2, "B0ABB0", 5) + rock_dress([(-0.58, -0.56, 0.24), (0.05, 0.62, 0.28)], 5)
def rock_dress(b, seed):
    global gz; keep, gz = gz, lambda x, y: 0.0; n = len(TREES); o = []
    for x, y, r in b: o += bush(x, y, r, LEAF[seed % 5], flecks=3)
    o.append(flowers([(b[0][0] + 0.2, b[0][1] - 0.02, 0.95, "white"), (b[0][0] + 0.33, b[0][1] + 0.05, 0.8, "butter")])); del TREES[n:]; gz = keep; return o

# ---------------------------------------------------------------- build
import time; T0 = time.time()
parts = flat(scenery() + edge()); count = {}
for q_ in parts: k_ = q_.name.split(".")[0]; count[k_] = count.get(k_, 0) + tris(q_)
print("BY KIND", count); props = cull(join(parts, "props")); land = terrain(); print("PARTS props", tris(props), "land", tris(land))
b = board(); w = water(); print("PARTS board", tris(b), "water", tris(w))
g = join([land, props], "Ground")
if not QUICK: ao(g, 0.50, 0.55, 18, ground=False, others=(b,))     # the board stays clean: its edge shade is painted in board()
Ground = join([g, b, *map(cull, CLEAN)], "Ground"); Water = w; print("TOTAL", tris(Ground), "t=%.0f" % (time.time() - T0))
rocks = [rock("Rock_A", rock_a), rock("Rock_B", rock_b), rock("Rock_C", rock_c)]
for r in rocks: print(r.name, tris(r), [round(d, 2) for d in r.dimensions], "radius %.3f" % max(math.hypot(v.co.x, v.co.y) for v in r.data.vertices))
high = max(v.co.z for v in Ground.data.vertices if v.co.y < -7.4); print("max z in front of the board %.3f" % high); assert QUICK or high < 0.6
inside = max(v.co.z for v in Ground.data.vertices if abs(v.co.x) < 4.5 and abs(v.co.y) < 6.9); print("max z on the board %.4f" % inside); assert inside < 1e-4
assert (QUICK or tris(Ground) <= 45000) and all(tris(r) <= 1200 for r in rocks)
if not QUICK: export([Ground, Water, *rocks], "Env/Greenmarch")

# ---------------------------------------------------------------- previews
def standins():
    """Finished towers when they exist, otherwise simple stand-ins."""
    spots = [("Keep", 3, "blue", (0, -5.2)), ("Barracks", 2, "blue", (-2.9, -3.3)), ("Mage", 2, "blue", (2.9, -3.4)), ("Fortress", 2, "neutral", (0, 0.2)), ("Cannon", 1, "neutral", (-3.0, 1.9)), ("Stable", 2, "gold", (3.0, 2.3)), ("Keep", 4, "red", (0, 5.4)), ("Fortress", 2, "red", (-2.8, 5.0))]; out = []
    for kind, tier, team, p in spots:
        f = os.path.join(MODELS, "Towers/%s_T%d.fbx" % (kind, tier)); obs = []
        if os.path.exists(f):
            try: old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f, colors_type="SRGB"); obs = [o for o in bpy.data.objects if o not in old and o.type == "MESH"]
            except Exception as e: print("tower import failed", f, e)
        for o in obs: transform(o, o.matrix_world.copy()); o.matrix_world = Matrix()
        if not obs: obs = [join(plinth(tier) + [cyl(0.52, 0.46, 0.5 + 0.25 * tier, (0, 0, 0.12), STONE, 14)] + crenels(9, 0.44, 0.6 + 0.25 * tier) + cone_roof(0.5, 0.7, (0, 0, 0.7 + 0.25 * tier)), "stand")]
        out += [(o, team, p) for o in obs]
    return out + [(rocks[0], "neutral", (-1.6, -1.3)), (rocks[1], "neutral", (1.75, 0.5)), (rocks[2], "neutral", (1.5, -1.9))]
E = [Ground, Water]; P = "greenmarch/"; S = standins()
def shot(n, objs, **k): preview(objs, P + n, team="neutral", ground=None, **k)
WANT = os.environ.get("SHOTS_ONLY", "").split(",") if os.environ.get("SHOTS_ONLY") else None
ALL = dict(phone=(E, dict(look=(0, 0.6, 0), span=20, size=(828, 1792))), phone_towers=(E + S, dict(look=(0, 0.6, 0), span=20, size=(828, 1792))), tablet=(E + S, dict(look=(0, 0.6, 0), span=20, size=(1600, 1200))),
    front=(E, dict(look=(0, -8.0, 0), span=4.2, size=(1500, 800))), back=(E, dict(look=(0, 10.2, 0.4), span=7.5, size=(1300, 900))), left=(E, dict(look=(-8.2, 0.5, 0), span=11, size=(1000, 1200))), right=(E, dict(look=(8.2, 0.5, 0), span=11, size=(1000, 1200))),
    rocks=([(rocks[0], "neutral", (-2.4, 0)), (rocks[1], "neutral", (0, 0)), (rocks[2], "neutral", (2.4, 0))], dict(look=(0, 0, 0.6), span=3.4, size=(1200, 560))))
for n, (objs, k) in ALL.items():
    if (WANT and n not in WANT) or (QUICK and not WANT and n not in ("phone", "tablet")): continue
    if n == "rocks": preview(objs, P + n, **k)
    else: shot(n, objs, **k)
print("DONE t=%.0f" % (time.time() - T0))
