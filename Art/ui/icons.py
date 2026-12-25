"""Renders every 256 px UI icon. Run: Art/kfrun Art/ui/icons.py [Name ...]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

def gold(**k): return mat("FFBE1A", 0.3, 0.12, rim=0.5, rimcol="FFE98A", **k)
def deep(): return mat("E07C08", 0.35, 0.2, rim=0.2, rimcol="FFC04A")
def steel(): return mat("C9D3E6", 0.25, 0.35, rim=0.5, rimcol="FFFFFF")
def blue(): return mat("1E7BFF", 0.32, rim=0.5, rimcol="8FD0FF")
def red(): return mat("F2303C", 0.32, rim=0.45, rimcol="FF9A8A")
def white(): return mat("F6F8FF", 0.35, rim=0.2, rimcol="FFFFFF", low="A9B8E6", z=(-1.0, 0.35))
def dark(): return mat("20244C", 0.5, coat=0.2, rim=0.15)
def wood(): return mat("A9622F", 0.5, coat=0.3, rim=0.25, rimcol="E6A25C")

def crown_outline(w=1.0, h=0.8, n=3):
    """Front crown silhouette centred on x with its base on z=0."""
    return [(-w * .42, 0), (w * .42, 0), (w * .5, h * .78), (w * .24, h * .42), (0, h), (-w * .24, h * .42), (-w * .5, h * .78)]

def coin(at=(0, 0, 0), rot=(0, 0, 0), k=1.0, emblem=True):
    p = [slab(circle(1), 0.34, deep(), 0.05), slab([circle(1), circle(0.80)[::-1]], 0.40, gold(), 0.05), slab(circle(0.84), 0.355, mat("FFA918", 0.35, 0.0, rim=0), 0.01)]
    if emblem: p.append(slab(arcs([(x, z - 0.42) for x, z in crown_outline(1.12, 0.92)], 0.07), 0.44, mat("FFE45A", 0.28, 0.0, rim=0.3, rimcol="FFFFFF"), 0.06))
    return pose(p, at, rot, k)

def Coin(): coin(rot=(0, 0, -24)); return {}
def Star():
    slab(arcs(star(1.1, 0.60), 0.24), 0.46, deep(), 0.10); slab(arcs(star(1.06, 0.575), 0.24), 0.40, gold(), 0.15, (0, -0.12, 0.0))
    slab(arcs(star(0.70, 0.385), 0.16), 0.24, mat("FFD84A", 0.22, 0.05, rim=0.5, rimcol="FFFFFF"), 0.10, (0, -0.29, 0.02)); return dict(cam=(-1.0, -7, 1.3))
def StarEmpty():
    slab([arcs(star(1.1, 0.60), 0.24), arcs(star(0.80, 0.435), 0.17)[::-1]], 0.46, mat("8D97BC", 0.4, rim=0.3, rimcol="D5DDF5"), 0.09)
    slab(arcs(star(0.95, 0.52), 0.2), 0.2, mat("4A5380", 0.6, coat=0.2, rim=0), 0.02, (0, 0.06, 0)); return dict(cam=(-1.0, -7, 1.3))
BOLT = [(0.02, 1.15), (-0.80, -0.20), (-0.18, -0.20), (-0.42, -1.18), (0.84, 0.30), (0.20, 0.30), (0.66, 1.15)]
def Rush():
    slab(arcs(BOLT, 0.10), 0.52, mat("F07A05", 0.35, 0.1, rim=0.3, rimcol="FFB84A"), 0.08); slab(arcs(BOLT, 0.10), 0.30, mat("FFE23C", 0.22, rim=0.5, rimcol="FFFFFF", low="FFA814", z=(-0.9, 0.7)), 0.10, (0, -0.2, 0), grow=-0.05)
    return dict(cam=(-1.2, -7, 1.0), roll=0)
def wrap(ob, r):
    """Bends a front-facing slab around a vertical cylinder of radius r."""
    M = ob.matrix_world.copy(); ob.matrix_world = Matrix.Identity(4); me = ob.data; ns = [Vector(n.vector) for n in me.vertex_normals]; cs = [Vector(c.vector) for c in me.corner_normals]; out = [None] * len(me.vertices)
    for l, n in zip(me.loops, cs): out[l.vertex_index] = n
    for v in me.vertices:
        p = M @ v.co; a = p.x / r; R = r - p.y; v.co = (R * math.sin(a), -R * math.cos(a), p.z); n = out[v.index] or ns[v.index]; out[v.index] = Matrix.Rotation(a, 3, "Z") @ n
    me.normals_split_custom_set_from_vertices(out); return ob
def Garrison():
    s = steel()
    use(lathe([(0.80, -0.72), (0.86, -0.45), (0.88, 0.0), (0.85, 0.32), (0.73, 0.62), (0.50, 0.84), (0.22, 0.95), (0, 0.97)], sides=96), s)
    soft(lathe([(0.84, -0.92), (0.99, -0.88), (0.99, -0.66), (0.86, -0.62)], sides=96), gold(), 0.03)
    T = [(-0.78, -0.10), (-0.17, -0.20), (-0.17, -0.66), (0.17, -0.66), (0.17, -0.20), (0.78, -0.10), (0.72, 0.26), (0.0, 0.10), (-0.72, 0.26)]
    wrap(slab(arcs(T, 0.07), 0.16, gold(), 0.05, (0, 0, 0), grow=0.11), 0.88); wrap(slab(arcs(T, 0.07), 0.24, dark(), 0.02), 0.88)
    b = blue(); n = 15  # crest: a fan of fat feathers from brow to nape
    for i in range(n):
        a = math.radians(-58 + 160 * i / (n - 1)); L = 0.42 + 0.16 * math.sin(math.pi * i / (n - 1)); q = Vector((0, math.sin(a) * .74, math.cos(a) * .84 + .06)); d = Vector((0, math.sin(a), math.cos(a)))
        soft(ball(1, tuple(q + d * L * .6), scale=(0.17, 0.15, L), detail=4, rot=(-math.degrees(a), 0, 0)), b, 0)
    return dict(cam=(-3.0, -7, 1.0), look=(0, 0, 0.25), span=3.6)
def sword(k=1.0):
    bl = [(-0.23, 0), (0.23, 0), (0.23, 1.55), (0, 1.95), (-0.23, 1.55)]; p = [slab(arcs(bl, 0.03), 0.10, steel(), 0.045)]
    p.append(slab(arcs([(-0.06, 0), (0.06, 0), (0.06, 1.45), (0, 1.6), (-0.06, 1.45)], 0.02), 0.15, mat("F6FAFF", 0.25, rim=0), 0.03))
    p.append(slab(arcs([(-0.50, -0.14), (0.50, -0.14), (0.56, 0.10), (0.3, 0.09), (-0.3, 0.09), (-0.56, 0.10)], 0.07), 0.30, gold(), 0.08))
    p.append(soft(cyl(0.13, 0.13, 0.46, (0, 0, -0.56), sides=32), blue(), 0.02)); p.append(soft(ball(0.21, (0, 0, -0.68), detail=4), gold(), 0)); return p
def Training():
    pose(sword(), (0.62, 0.0, -0.62), (0, -45, 0)); pose(sword(), (-0.62, -0.26, -0.62), (0, 45, 0)); return dict(cam=(0, -7, 1.2), span=3.0)
def Treasury():
    w, g, i = wood(), gold(), mat("5B6482", 0.35, 0.3, rim=0.4); W, D = 1.9, 1.2
    soft(box((W, D, 0.82), (0, 0, 0.41), bevel=0), w, 0.05)
    for x in (-0.80, 0.80): soft(box((0.24, D + 0.10, 0.90), (x, 0, 0.42), bevel=0), g, 0.05)
    for z in (0.07, 0.78): soft(box((W + 0.08, D + 0.06, 0.15), (0, 0, z), bevel=0), g, 0.04)
    slab(arcs([(-0.2, -0.24), (0.2, -0.24), (0.2, 0.2), (-0.2, 0.2)], 0.12), 0.2, mat("FFD84A", 0.25, 0.1, rim=0.4), 0.05, (0, -0.68, 0.60)); slab([circle(0.065, 24)], 0.1, dark(), 0.01, (0, -0.78, 0.63)); slab([(-0.03, -0.12), (0.03, -0.12), (0.03, 0), (-0.03, 0)], 0.1, dark(), 0.01, (0, -0.78, 0.61))
    arc = lambda r: [(r * math.cos(math.pi * t / 24), r * 0.8 * math.sin(math.pi * t / 24)) for t in range(25)]
    lid = []
    def half(r, wd, x, m):  # barrel lid section extruded along X
        o = slab(arc(r), wd, m, 0.04); o.matrix_world = Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ o.matrix_world; lid.append(o)
    half(D / 2, W, 0, w); half(D / 2 + 0.05, 0.24, -0.80, g); half(D / 2 + 0.05, 0.24, 0.80, g)
    lid.append(soft(box((W - 0.2, D - 0.16, 0.06), (0, 0, -0.01), bevel=0), mat("5E2F18", 0.6, rim=0), 0.01)); 
    for y in (-0.56, 0.56): lid.append(soft(box((W + 0.08, 0.13, 0.13), (0, y, 0.02), bevel=0), g, 0.04))
    pose([pose(lid, (0, -0.6, 0))], (0, 0.60, 0.92), (-72, 0, 0))
    rnd = random.Random(5)
    use(ball(1, (0, -0.02, 0.74), scale=(0.80, 0.48, 0.36), detail=4), mat("F59A0C", 0.4, 0.2, rim=0.2))
    for x, y, z, a, b in [(-.55, -.30, .95, 62, 20), (-.18, -.42, 1.0, 55, -12), (.25, -.40, .98, 60, 14), (.60, -.26, .94, 58, -25), (-.38, -.12, 1.14, 40, 30), (.06, -.18, 1.20, 48, -8), (.45, -.08, 1.12, 38, -28), (-.12, .12, 1.28, 30, 12), (.22, .14, 1.26, 25, -18)]:
        coin((x, y, z), (a - 75, b, rnd.uniform(-20, 20)), 0.26)
    use(ball(0.15, (-0.68, -0.22, 1.1), detail=1), mat("FF3B52", 0.1, rim=0.6, rimcol="FFC0C0")); use(ball(0.15, (0.70, -0.05, 1.12), detail=1), mat("35B6FF", 0.1, rim=0.6, rimcol="D0F4FF"))
    return dict(cam=(-2.2, -7, 2.9), look=(0, 0, 0.8), span=3.3)
def Gift():
    r, g = red(), gold(); soft(box((1.5, 1.5, 1.1), (0, 0, 0.55), bevel=0), r, 0.07); soft(box((1.72, 1.72, 0.40), (0, 0, 1.2), bevel=0), mat("FF4A52", 0.3, rim=0.5, rimcol="FFB0A0"), 0.08)
    for s in ((0.38, 1.56, 1.1), (1.56, 0.38, 1.1)): soft(box(s, (0, 0, 0.55), bevel=0), g, 0.04)
    for s in ((0.40, 1.79, 0.47), (1.79, 0.40, 0.47)): soft(box(s, (0, 0, 1.2), bevel=0), g, 0.05)
    loop = [(0, 0), (0.30, 0.52), (0.78, 0.62), (0.90, 0.22), (0.52, -0.02)]
    for sx in (1, -1):
        o = arcs([(sx * x, z) for x, z in (loop if sx == 1 else loop)], 0.2); inn = [(sx * 0.52 + (x - sx * 0.52) * 0.42, 0.31 + (z - 0.31) * 0.40) for x, z in o]
        slab([o, inn[::-1]], 0.42, g, 0.09, (0, 0, 1.38), (0, 0, 12 * sx)); slab(inn, 0.2, deep(), 0.02, (0, 0.05, 1.38), (0, 0, 12 * sx))
    soft(ball(0.23, (0, -0.10, 1.52), scale=(1, .9, .85), detail=4), mat("FFD040", 0.25, 0.1, rim=0.4), 0); return dict(cam=(-3.4, -7, 3.4), look=(0, 0, 0.95), span=3.6)
def _speaker(m):
    slab(arcs([(-0.98, -0.34), (-0.52, -0.34), (0.06, -0.86), (0.06, 0.86), (-0.52, 0.34), (-0.98, 0.34)], [.12, .02, .14, .14, .02, .12]), 0.5, m, 0.11)
def wave(r, w, m, half=46):
    f = lambda R, s: [(R * math.cos(math.radians(s * a)), R * math.sin(math.radians(s * a))) for a in np.linspace(-half, half, 24)]
    cap = lambda s: [((r) * math.cos(math.radians(s * half)) + w / 2 * math.cos(math.radians(s * half + s * t)), r * math.sin(math.radians(s * half)) + w / 2 * math.sin(math.radians(s * half + s * t))) for t in np.linspace(0, 180, 10)]
    slab(f(r + w / 2, 1) + cap(1)[1:-1] + f(r - w / 2, -1) + cap(-1)[::-1][1:-1], 0.34, m, 0.09, (0.0, 0, 0))
def SoundOn(): _speaker(white()); wave(0.52, 0.22, mat("FFC52E", 0.3, rim=.4)); wave(0.95, 0.22, mat("FFC52E", 0.3, rim=.4)); return dict(cam=(-1.2, -7, 1.2))
def cross(at, s, m):
    for a in (45, -45): slab(arcs([(-s, -0.15), (s, -0.15), (s, 0.15), (-s, 0.15)], 0.12), 0.36, m, 0.10, at, (0, a, 0))
def SoundOff(): _speaker(mat("D3D9EA", 0.4, rim=.2)); cross((0.62, -0.05, 0), 0.46, red()); return dict(cam=(-1.2, -7, 1.2))
def Pause():
    for x in (-0.44, 0.44): slab(arcs([(x - .29, -.9), (x + .29, -.9), (x + .29, .9), (x - .29, .9)], 0.18), 0.5, white(), 0.13)
    return dict(cam=(-1.2, -7, 1.2))
def Retry():
    R, w = 0.72, 0.31; A = np.radians(np.linspace(62, 360 - 10, 60)); o = [((R + w / 2) * math.cos(a), (R + w / 2) * math.sin(a)) for a in A] + [((R - w / 2) * math.cos(a), (R - w / 2) * math.sin(a)) for a in A[::-1]]
    slab(o, 0.46, white(), 0.11); slab(arcs([(1.26, -0.10), (0.24, -0.10), (0.75, 0.56)], 0.13), 0.46, white(), 0.11, (-0.03, 0, -0.02)); return dict(cam=(-1.2, -7, 1.2))
def Home():
    slab(arcs([(-0.68, -0.9), (0.68, -0.9), (0.68, 0.2), (0, 0.8), (-0.68, 0.2)], 0.1), 0.7, white(), 0.09)
    slab(arcs([(0.42, 0.3), (0.72, 0.3), (0.72, 0.98), (0.42, 0.98)], 0.06), 0.34, white(), 0.06, (0, 0.1, 0))
    slab(arcs([(0, 1.08), (-1.16, 0.10), (-0.94, -0.16), (0, 0.63), (0.94, -0.16), (1.16, 0.10)], [.12, .12, .12, .05, .12, .12]), 0.98, mat("2F8BFF", 0.3, rim=.5, rimcol="A8DCFF"), 0.10)
    slab(arcs([(-0.24, -0.92), (0.24, -0.92), (0.24, -0.1), (-0.24, -0.1)], [.02, .02, .22, .22]), 0.2, gold(), 0.05, (0, -0.32, 0)); return dict(cam=(-1.8, -7, 1.3))
def Lock():
    A = np.radians(np.linspace(0, 180, 24)); pts = [(0.50, 0, -0.2)] + [(0.50 * math.cos(a), 0, 0.42 + 0.50 * math.sin(a)) for a in A] + [(-0.50, 0, -0.2)]
    use(tube(pts, 0.165, sides=32), steel()); slab(arcs([(-0.86, -1.0), (0.86, -1.0), (0.86, 0.28), (-0.86, 0.28)], 0.26), 0.74, gold(), 0.14)
    slab(arcs([(-0.64, -0.80), (0.64, -0.80), (0.64, 0.08), (-0.64, 0.08)], 0.18), 0.2, mat("FFA51A", 0.35, .15, rim=0), 0.05, (0, -0.30, 0))
    slab([circle(0.18, 32)], 0.1, dark(), 0.01, (0, -0.40, -0.26)); slab(arcs([(-0.13, -0.66), (0.13, -0.66), (0.07, -0.26), (-0.07, -0.26)], 0.03), 0.1, dark(), 0.01, (0, -0.40, 0)); return dict(cam=(-1.8, -7, 1.3))
def crown3d(n=5, gem=True, body=None):
    """Full round crown, base ring at z=0, radius 1."""
    g = body or gold(); bm = bmesh.new(); N = n * 24; H = lambda u: 0.50 + 0.72 * abs(1 - 2 * ((u * n) % 1)) ** 1.35
    rows = [[], [], [], []]
    for i in range(N):
        a = 2 * math.pi * i / N - math.pi / 2; h = H(i / N); c, s = math.cos(a), math.sin(a); f = 1 + 0.24 * h
        for row, (r, z) in zip(rows, ((0.94, 0.05), (0.94 * f, h), (0.80 * f, h), (0.80, 0.05))): row.append(bm.verts.new((r * c, r * s, z)))
    for j in range(4):
        A, B = rows[j], rows[(j + 1) % 4]
        for i in range(N): bm.faces.new((A[i], A[(i + 1) % N], B[(i + 1) % N], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = [soft(kf._object(bm, "crown", GOLD, (0, 0, 0), (0, 0, 0), 0, 0, True), g, 0.035, 4, 50)]
    band = mat("FFD03A", 0.25, 0.2, rim=0.5, rimcol="FFF3B0"); t = 2 * math.pi
    o.append(soft(lathe([(0.88, -0.10), (1.04, -0.10), (1.06, 0.20), (0.90, 0.20)], sides=96), band, 0.05))
    for i in range(n):
        a = t * i / n - math.pi / 2; o.append(use(ball(0.155, (1.22 * math.cos(a), 1.22 * math.sin(a), 1.30), detail=4), band))
        if gem:
            for k, cl in ((0, "FF2F48"), (0.5, "2A9BFF")):
                a = t * (i + k) / n - math.pi / 2; r = 1.06; q = ball(0.135 if k else 0.17, (r * math.cos(a), r * math.sin(a), 0.05 if k else 0.36), scale=(1, 1, 1.15 if not k else .8), detail=4); o.append(use(q, mat(cl, 0.08, rim=0.6, rimcol="FFFFFF" if k else "FFC0B8")))
    return o
def Crown(): pose(crown3d(), (0, 0, -0.6)); return dict(cam=(0, -7, 0.7), span=3.4)
def Skull():
    b = mat("F3EEE2", 0.45, coat=0.35, rim=0.3, rimcol="FFFFFF"); d = mat("241F45", 0.6, coat=0, rim=0)
    use(ball(1, (0, 0, 0.25), scale=(0.98, 0.92, 0.86), detail=5), b); soft(box((1.12, 0.9, 0.62), (0, -0.18, -0.62), bevel=0), b, 0.16)
    for s in (-1, 1): use(ball(0.3, (s * 0.60, -0.48, -0.22), scale=(1.0, 1, .8), detail=4), b); slab(arcs([(s * 0.40 + x, z + 0.10) for x, z in [(-.27, -.24), (.27, -.24), (.29, .2), (-.29, .26 if s == 1 else .26)]], 0.2), 0.5, d, 0.02, (0, -0.72, 0), (0, -9 * s, 0))
    slab(arcs([(-0.13, -0.38), (0.13, -0.38), (0, -0.14)], 0.05), 0.4, d, 0.02, (0, -0.78, 0))
    for x in (-0.27, 0, 0.27): slab(arcs([(x - .035, -.86), (x + .035, -.86), (x + .035, -.66), (x - .035, -.66)], 0.03), 0.3, d, 0.01, (0, -0.56, 0))
    return dict(cam=(-0.9, -7, 0.9), span=2.8)

ALL = [Coin, Star, StarEmpty, Rush, Garrison, Training, Treasury, Gift, SoundOn, SoundOff, Pause, Retry, Home, Lock, Crown, Skull]
if __name__ == "__main__":
    for f in ALL:
        if ONLY and f.__name__ not in ONLY: continue
        reset(); finish(shoot(f.__name__, **{**dict(span=3.0), **f()}), f.__name__, pad=16 if f is Pause else 3)
