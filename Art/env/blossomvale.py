"""BlossomVale: a stone-garden terrace in a cherry blossom valley. Run: Art/kfrun Art/env/blossomvale.py [--shots a,b] [--export]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
import numpy as np
from mathutils import noise
reset()
R = random.Random(7)
CAM = Vector((0, -15.2, 31.1)); SUN = Vector((0.379, -0.485, 0.788))
def arg(k, d=""): return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d

# ---- palette ----
CREAM, GROUT, JADE, JADE_EDGE = "CFC6B2", "B5AC99", "B7C6B1", "A4B8A3"
MOSS, MOSS_LIGHT, MOSS_DARK, SAND = "74A35A", "96BC6A", "4C8250", "C2B492"
CEDAR, CEDAR_LIGHT, CEDAR_DARK, CORAL = "8A5638", "AD7446", "5C3A2C", "C06C58"
SLATE, SLATE_LIGHT, SLATE_DARK = "3F7774", "5C958C", "2C5656"
ROCK, ROCK_LIGHT, ROCK_DARK = "A19CA2", "BDB7B4", "6F6A74"
PINKS = dict(A=("BE5F88", "E890B0", "F7BFD0"), B=("C98AA2", "EDB4C6", "F6D5DB"), C=("AB4677", "DB6F9C", "F2A3BF"), D=("C093A4", "E9C6CE", "F4E0DA"),
             G=("3F7748", "6A9F54", "9CC468"), F=("BC86A4", "DCA6BE", "EBC6D2"))

# ---- mesh builder for bulk geometry ----
def lerp(a, b, t): return a + (b - a) * t
def smooth(a, b, x):
    t = max(0, min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def mix3(a, b, t): return tuple(lerp(p, q, t) for p, q in zip(a, b))
def ramp(cols, t):
    t = max(0, min(0.9999, t)) * (len(cols) - 1); i = int(t); return mix3(cols[i], cols[i + 1], t - i)

CLEAN = []   # parts that skip the AO bake: large flat faces and tiny loose ones
def clean(*o): CLEAN.extend(flat(list(o))); return []

def mesh(V, F, C, name="m", per="vert", sway=None, glow=0.0, soft=True, up=False):
    """C: rgb tuple per vertex or per face; sway: value per vertex."""
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F); me.update()
    if up:
        for p in [p for p in me.polygons if p.normal.z < 0]: p.flip()
        me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if soft:
        for p in me.polygons: p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(50 if soft is True else soft))
    paint(ob, "FFFFFF", glow, 0); a = me.color_attributes["Col"]; uv = me.uv_layers["Data"]
    for p in me.polygons:
        for i in p.loop_indices:
            v = me.loops[i].vertex_index; a.data[i].color_srgb = (*[max(0, min(1, q)) for q in (C[v] if per == "vert" else C[p.index])], 0)
            if sway: uv.data[i].uv = (sway[v], glow)
    return ob

# ---- the lie of the land ----
def seg(x, y, ax, ay, bx, by, r):
    t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
    return math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)) - r
def ell(x, y, cx, cy, rx, ry): return (math.hypot((x - cx) / rx, (y - cy) / ry) - 1) * min(rx, ry)
STREAM = [(-2.5, -9.0), (-5.6, -8.6), (-7.2, -5.8), (-7.0, -1.5), (-7.7, 2.6), (-6.6, 6.0), (-3.6, 9.2)]
def water_d(x, y):
    d = min(ell(x, y, -1.2, -8.7, 2.3, 1.75), ell(x, y, 2.0, -8.9, 1.5, 1.9), ell(x, y, -1.7, 9.35, 2.5, 1.35))
    for (a, b), (c, e) in zip(STREAM, STREAM[1:]): d = min(d, seg(x, y, a, b, c, e, 0.62))
    d = min(d, seg(x, y, 3.2, -9.8, 7.5, -11.5, 0.7), seg(x, y, 7.5, -11.5, 17, -10.5, 0.9))
    d = max(d, 0.75 - math.hypot((x - 0.35) / 1.0, (y + 8.55) / 0.8))          # the lantern island
    return d + 0.30 * noise.noise((x * 0.55, y * 0.55, 3)) + 0.10 * noise.noise((x * 1.7, y * 1.7, 4))
def level(x, y): return lerp(-1.3, -0.45, smooth(4.4, 5.9, y))
def bank(x, y):
    n = noise.noise((x * 0.33, y * 0.33, 0)); h = level(x, y) + 0.33 + 0.14 * n
    h += 1.6 * max(0, (abs(x) - 9.5) / 6.5) ** 1.5 * smooth(-10, -4, y) + 3.4 * max(0, (y - 12.5) / 11.5) ** 1.25
    return h
def gz(x, y): return lerp(bank(x, y), level(x, y) - 0.6, smooth(0.32, -0.45, water_d(x, y)))

# (x, y, crown top, crown radius, palette)
TREES = [(-3.55, -8.95, 0.42, 1.05, "A"), (-5.6, -10.2, 0.5, 1.35, "C"), (4.0, -9.0, 0.42, 1.0, "C"), (0.1, -11.1, 0.35, 1.3, "B"), (5.9, -8.5, 0.52, 1.3, "B"),
         (-4.3, 8.6, 1.5, 1.35, "C"), (-3.4, 12.2, 2.4, 1.75, "A"), (-0.3, 12.7, 2.3, 1.35, "D"), (4.9, 8.9, 1.7, 1.35, "A"), (5.3, 12.2, 2.8, 1.75, "C"),
         (-9.5, -4.2, 1.1, 1.9, "A"), (-9.4, 1.0, 1.4, 1.5, "D"), (-6.0, 4.0, 0.9, 1.0, "B"), (-9.6, 6.6, 2.0, 1.9, "C"), (-7.6, 10.4, 2.3, 1.7, "B"),
         (6.6, -4.9, 0.9, 1.35, "A"), (9.6, -6.0, 1.2, 1.8, "B"), (6.8, 5.7, 1.2, 1.35, "B"), (10.6, 5.2, 2.0, 1.9, "A"), (8.7, 10.2, 2.4, 1.8, "D")]
LANTERNS = [(0.42, -8.45, 1.02), (3.05, -7.95, 0.85), (-2.95, -7.95, 0.8), (0.75, 8.35, 1.05), (3.95, 8.15, 1.0), (-5.75, -2.6, 0.95), (6.0, 1.9, 1.0), (-5.8, 7.8, 1.0)]
SHRINE = (2.35, 10.45)

def terrain():
    def lines(*spans):
        o = []
        for a, b, s in spans: n = max(1, round((b - a) / s)); o += [a + (b - a) * i / n for i in range(n)]
        return o + [spans[-1][1]]
    X = lines((-22, -10.4, 2.3), (-10.4, -8.8, 0.8), (-8.8, 5.6, 0.42), (5.6, 10.4, 0.72), (10.4, 22, 2.3)); Y = lines((-16, -11, 1.25), (-11, -7.3, 0.37), (-7.3, 7.5, 0.62), (7.5, 11.5, 0.4), (11.5, 14, 0.7), (14, 24, 1.4))
    g = {k: rgb(v) for k, v in dict(m=MOSS, l=MOSS_LIGHT, d=MOSS_DARK, s=SAND, w="8B8668", p="DDA3AE", far="9DBB90", warm="F2C877").items()}
    V, C = [], []
    for y in Y:
        for x in X:
            z = gz(x, y); d = water_d(x, y); n = noise.noise((x * 0.55, y * 0.55, 9)); V.append((x, y, z))
            c = mix3(g["m"], g["l"], smooth(-0.1, 0.45, n)); c = mix3(c, g["d"], 0.6 * smooth(-0.05, -0.5, n))
            c = mix3(c, g["far"], 0.65 * smooth(12, 21, y)); c = mix3(c, g["s"], smooth(0.5, 0.12, d)); c = mix3(c, g["w"], smooth(0.1, -0.2, d))
            for tx, ty, _, r, _ in TREES: c = mix3(c, g["p"], 0.75 * smooth(1.5 * r, 0.55 * r, math.hypot(x - tx, y - ty) + 0.5 * n))
            for lx, ly, s in LANTERNS: c = mix3(c, g["warm"], 0.55 * smooth(0.95, 0.2, math.hypot(x - lx, y - ly + 0.15)))
            C.append(c)
    w = len(X); F = []
    for j in range(len(Y) - 1):
        for i in range(w - 1):
            if X[i] > -4.75 and X[i + 1] < 4.75 and Y[j] > -7.1 and Y[j + 1] < 7.1: continue
            F.append((j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i))
    return mesh(V, F, C, "land", soft=180)

def water():
    deep, mid, shore, foam = rgb("2F8C98"), rgb("55B0AE"), rgb("93CFBF"), rgb("DDF2EA"); V, F, C, ix = [], [], [], {}; s = 0.31
    def vert(i, j):
        if (i, j) not in ix:
            x, y = i * s, j * s; d = water_d(x, y); ix[i, j] = len(V); V.append((x, y, level(x, y)))
            c = ramp((deep, mid, shore), 1 + d / 1.15 + 0.15 * noise.noise((x, y, 5))); C.append(mix3(c, foam, 0.75 * smooth(0.0, 0.3, (y - 4.4) * (6.1 - y)) * (0.6 + noise.noise((x * 3, y * 2, 1)))))
        return ix[i, j]
    for i in range(-36, 54):
        for j in range(-45, 37):
            x, y = (i + 0.5) * s, (j + 0.5) * s
            if water_d(x, y) > 0.75 or (abs(x) < 4.6 and abs(y) < 7.0): continue
            F.append((vert(i, j), vert(i + 1, j), vert(i + 1, j + 1), vert(i, j + 1)))
    return mesh(V, F, C, "Water")

# ---- the board ----
def board():
    W, H, B = 4.5, 6.9, 0.5; V, F, C = [], [], []
    def slab(pts, col, lift=1.022, plain=False):
        """Flat stone with a slightly brighter heart, so each tile reads as gently dished."""
        cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts); n = len(pts); b = len(V)
        if plain: V.extend((x, y, 0) for x, y in pts); C.extend([col] * n); F.append(tuple(range(b, b + n))); return
        for k, m in ((1, 0.982), (0.84, lift)):
            for x, y in pts: V.append((cx + (x - cx) * k, cy + (y - cy) * k, 0)); C.append(tuple(q * m for q in col))
        for i in range(n): F.append((b + i, b + (i + 1) % n, b + n + (i + 1) % n, b + n + i))
        F.append(tuple(b + n + i for i in range(n)))
    nx, ny = 6, 9; tx, ty = 2 * (W - B) / nx, 2 * (H - B) / ny; k, g = 0.27, 0.018; cream, jade, je = rgb(CREAM), rgb(JADE), rgb(JADE_EDGE)
    for i in range(nx):
        for j in range(ny):
            a, b, c, d = -W + B + i * tx + g, -W + B + (i + 1) * tx - g, -H + B + j * ty + g, -H + B + (j + 1) * ty - g
            v = noise.noise((i * 1.7, j * 1.3, 2)) * 0.035 + R.uniform(-0.01, 0.01)
            slab([(a + k, c), (b - k, c), (b, c + k), (b, d - k), (b - k, d), (a + k, d), (a, d - k), (a, c + k)], tuple(q * (1 + v) for q in mix3(cream, jade, 0.12 + 2.5 * max(0, v))))
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y, q = -W + B + i * tx, -H + B + j * ty, k - 0.012
            e = W - B, H - B; slab(list(dict.fromkeys((max(-e[0], min(e[0], a)), max(-e[1], min(e[1], b))) for a, b in ((x, y - q), (x + q, y), (x, y + q), (x - q, y)))), jade, 1.0, True)
    n = 7
    for sgn in (-1, 1):
        for i in range(n):
            a, b = lerp(-W + B, W - B, i / n) + g, lerp(-W + B, W - B, (i + 1) / n) - g; y0, y1 = sorted((sgn * (H - B + g), sgn * (H - 0.0)))
            slab([(a, y0), (b, y0), (b, y1), (a, y1)], tuple(q * R.uniform(0.985, 1.01) for q in je))
        for i in range(11):
            a, b = lerp(-H + B, H - B, i / 11) + g, lerp(-H + B, H - B, (i + 1) / 11) - g; x0, x1 = sorted((sgn * (W - B + g), sgn * W))
            slab([(x0, a), (x1, a), (x1, b), (x0, b)], tuple(q * R.uniform(0.985, 1.01) for q in je))
        for s2 in (-1, 1):
            x0, x1 = sorted((sgn * (W - B + g), sgn * W)); y0, y1 = sorted((s2 * (H - B + g), s2 * H)); slab([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], tuple(q * 0.97 for q in je))
    o = []; clean(mesh(V, F, C, "tiles", soft=False)); clean(mesh([(-W, -H, -0.02), (W, -H, -0.02), (W, H, -0.02), (-W, H, -0.02)], [(0, 1, 2, 3)], [rgb(GROUT)] * 4, "grout", soft=False))
    # rim: pale kerb, cedar beam, brass-capped corner posts
    for s in (-1, 1):
        clean([box((9.24, 0.14, 0.4), (0, s * 6.97, -0.15), "C9C2B6", bevel=0.025), box((0.14, 13.8, 0.4), (s * 4.57, 0, -0.15), "C9C2B6", bevel=0.025)])
        clean([box((9.7, 0.27, 0.34), (0, s * 7.175, -0.07), CEDAR_LIGHT, bevel=0.035), box((0.27, 14.1, 0.34), (s * 4.775, 0, -0.07), CEDAR_LIGHT, bevel=0.035)])
        for x in (-4.775, 4.775):
            o += [box((0.40, 0.40, 0.55), (x, s * 7.175, -0.04), CEDAR, bevel=0.04), box((0.31, 0.31, 0.06), (x, s * 7.175, 0.25), GOLD_DARK, bevel=0.02, taper=0.8)]
        for i in range(1, 6): clean(box((0.10, 0.30, 0.37), (lerp(-4.775, 4.775, i / 6), s * 7.175, -0.065), CEDAR_DARK, bevel=0))
        for i in range(1, 9): clean(box((0.30, 0.10, 0.37), (s * 4.775, lerp(-7.175, 7.175, i / 9), -0.065), CEDAR_DARK, bevel=0))
    # front retaining wall, three courses, mossy at the foot
    for r in range(3):
        x = -5.0 + (0.45 if r % 2 else 0)
        while x < 4.95:
            w = min(R.uniform(0.62, 1.0), 5.0 - x); c = mix("BDB6AC", "948D8C", R.random() * 0.6)
            if w > 0.2: o.append(box((w - 0.03, 0.4, 0.37), (x + w / 2, -7.2 - 0.04 * r + R.uniform(-0.02, 0.02), -0.43 - 0.37 * r), mix(c, MOSS_DARK, 0.18 * r + 0.1 * R.random()), bevel=0.05))
            x += w
    o.append(box((9.9, 0.3, 1.3), (0, -7.1, -0.9), STONE_DEEP, bevel=0))
    return o

# ---- plants ----
_ico = {}
def ico(d):
    if d not in _ico:
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=d, radius=1); bm.verts.index_update()
        _ico[d] = (np.array([v.co[:] for v in bm.verts]), [tuple(v.index for v in f.verts) for f in bm.faces]); bm.free()
    return _ico[d]

def puffs(balls, pal, z0, z1, sway=(0.25, 0.7), flecks=0, seed=0, size=1.0, spun=False):
    """Billowing cloud of (centre, radius, squash, detail) heads with cauliflower bumps. Hidden faces are dropped,
    except with spun=True: the engine turns obstacles to any heading, so no side of theirs is ever hidden."""
    rn = random.Random(seed); cols = [rgb(c) for c in PINKS[pal]]; V, F, C, S = [], [], [], []; cen = np.array([b[0] for b in balls]); rad = np.array([[b[1], b[1], b[1] * b[2]] for b in balls]); tops = []; sun = np.array(SUN)
    for k, (c, r, q, d) in enumerate(balls):
        iv, fs = ico(d); m = 12; a0 = rn.random() * 6.28; dirs = []
        for i in range(m):
            u = 1 - 2 * (i + 0.5) / m; w = math.sqrt(1 - u * u); e = np.array([w * math.cos(i * 2.4 + a0), w * math.sin(i * 2.4 + a0), u]) + np.array([rn.gauss(0, 0.13) for _ in range(3)]); dirs.append(e / np.linalg.norm(e))
        ang = np.arccos(np.clip(iv @ np.array(dirs).T, -1, 1)); wid = np.array([rn.uniform(0.62, 0.86) for _ in dirs]); bump = np.sqrt(np.clip(1 - (ang / wid) ** 2, 0, 1)).max(1)
        v = iv * rad[k] * (0.80 + 0.27 * bump)[:, None] + np.array(c); ins = np.zeros(len(v), bool)
        for j in range(len(balls)):
            if j != k: ins |= (((v - cen[j]) / rad[j]) ** 2).sum(1) < 0.72
        use = {}
        for f in fs:
            p0, p1, p2 = v[list(f)]; fn = np.cross(p1 - p0, p2 - p0); fn /= np.linalg.norm(fn) + 1e-9; view = np.array(CAM) - p0; view /= np.linalg.norm(view)
            if all(ins[i] for i in f) or (not spun and fn @ view < -0.05 and fn @ sun < 0.35) or (spun and fn[2] < -0.47): continue
            F.append(tuple(use.setdefault(i, len(V) + len(use)) for i in f))
            if fn[2] > -0.1 and fn @ view > 0.15 and not any(ins[i] for i in f): tops.append((p0, p1, p2, iv[list(f)].mean(0), float(np.linalg.norm(np.cross(p1 - p0, p2 - p0)))))
        tone = rn.uniform(-0.05, 0.05)
        for i in use:
            t = 0.50 * (v[i][2] - z0) / (z1 - z0) + 0.30 * max(0, float(iv[i] @ sun)) + 0.40 * (bump[i] - 0.62) + tone + 0.02
            V.append(v[i]); C.append(ramp(cols, t)); S.append(lerp(*sway, max(0, min(1, (v[i][2] - z0) / (z1 - z0)))))
    o = [mesh(V, F, C, "puffs", sway=S, soft=170)]; V, F, C, S = [], [], [], []
    for p0, p1, p2, n, _ in rn.choices(tops, [q[4] for q in tops], k=flecks) if flecks and tops else []:      # petal sprays give the cloud its blossom texture
        a, b2 = sorted((rn.random(), rn.random())); p = p0 * a + p1 * (b2 - a) + p2 * (1 - b2); n = Vector(n).normalized(); h = max(0, min(1, (p[2] - z0) / (z1 - z0))); t = 0.50 * h + 0.30 * max(0, n.dot(SUN)) + rn.uniform(0.16, 0.42)
        e = (Matrix.Rotation(rn.random() * 6.28, 3, n) @ n.orthogonal()).normalized(); w = n.cross(e); L = rn.uniform(0.13, 0.21) * size; p = Vector(p) - e * L * 0.5 + n * 0.012; b = len(V); c = ramp(cols, min(1, t))
        V += [p, p + e * L * 0.5 - w * L * 0.40 + n * L * 0.10, p + e * L + n * L * 0.20, p + e * L * 0.5 + w * L * 0.40 + n * L * 0.10]; C += [ramp(cols, max(0, t - 0.22))] + [c] * 3; S += [lerp(*sway, h)] * 4; F.append((b, b + 1, b + 2, b + 3))
    if F: clean(mesh(V, F, C, "sprays", sway=S, soft=False))
    return o

def crown(x, y, top, r, pal, seed, lobes=6, detail=2, flecks=0, small=8, core=3):
    """One big dome, a ring of medium heads, a fringe of small ones."""
    rn = random.Random(seed); a0 = rn.random() * 6.28; hub = top - 0.50 * r; heads = [((x, y + 0.08 * r, hub), 0.56 * r, 0.87, core)]
    for i in range(lobes):
        a = a0 + 6.283 * i / lobes + rn.uniform(-0.25, 0.25); d = rn.uniform(0.50, 0.66) * r; heads.append(((x + d * math.cos(a), y + d * math.sin(a), hub - rn.uniform(0.10, 0.40) * r), rn.uniform(0.32, 0.46) * r, 0.9, detail))
    for i in range(small):
        a = a0 + 0.5 + 6.283 * i / max(1, small) + rn.uniform(-0.2, 0.2); d = rn.uniform(0.70, 0.94) * r; heads.append(((x + d * math.cos(a), y + d * math.sin(a), hub - rn.uniform(0.18, 0.5) * r), rn.uniform(0.18, 0.27) * r, 0.9, 2))
    return puffs(heads, pal, hub - 0.62 * r, top, flecks=flecks, seed=seed)

def tree(x, y, top, r, pal, seed, **kw):
    z = gz(x, y) - 0.08; rn = random.Random(seed); lean = rn.uniform(-0.3, 0.3) * r; hub = top - 0.75 * r; t = 0.13 * r
    o = [tube([(x - lean, y - 0.25 * r, z), (x - lean * 0.4, y - 0.32 * r, lerp(z, hub, 0.45)), (x, y, hub)], t * 1.35, "7A5148", 7, 0.6)]
    for a in (0.3, 2.8, -1.4):
        o.append(tube([(x - lean * 0.4, y - 0.3 * r, lerp(z, hub, 0.45)), (x + 0.6 * r * math.cos(a), y + 0.6 * r * math.sin(a), hub - 0.05 * r)], t * 0.7, "7A5148", 4, 0.5))
    for a in (-2.4, -1.2, 0.1): o.append(tube([(x - lean, y - 0.25 * r, z + 0.16), (x - lean + 0.3 * r * math.cos(a), y - 0.25 * r + 0.3 * r * math.sin(a), z + 0.04)], t * 0.8, "6B463F", 4, 0.4))
    return o + crown(x, y, top, r, pal, seed, **kw)

def shrub(x, y, r, pal="G", seed=0):
    z = gz(x, y); rn = random.Random(seed); b = [((x, y, z + 0.25 * r), r, 0.72, 2)]
    for i in range(4): a = i * 1.57 + rn.random(); b.append(((x + 0.62 * r * math.cos(a), y + 0.62 * r * math.sin(a), z + 0.22 * r), r * rn.uniform(0.5, 0.66), 0.8, 2)) if r > 0.25 else None
    return puffs(b, pal, z - 0.1 * r, z + r, (0.05, 0.2), flecks=16, seed=seed, size=0.6)

def bamboo(x, y, n, spread, top, seed):
    rn = random.Random(seed); o = []; V, F, C, S = [], [], [], []
    for i in range(n):
        a = i * 2.4; d = spread * math.sqrt((i + 0.5) / n); px, py = x + d * math.cos(a), y + d * math.sin(a); z = gz(px, py) - 0.05; h = (top - z) * rn.uniform(0.72, 0.97); lx, ly = rn.uniform(-0.14, 0.14), rn.uniform(-0.2, 0.05)
        c = rn.choice(("8DB65A", "A5C46A", "7BA656")); k = 3
        for s in range(k):
            t0, t1 = s / k, (s + 0.94) / k; o.append(tube([(px + lx * t0, py + ly * t0, z + h * t0), (px + lx * t1, py + ly * t1, z + h * t1)], 0.044 - 0.006 * s, shade(c, 1.14 if s % 2 else 0.95), 4, 1.15, sway=0.25 * t0))
        for s in range(11):
            t = rn.uniform(0.55, 1.0); b = rn.random() * 6.283; L = rn.uniform(0.26, 0.42); p = Vector((px + lx * t, py + ly * t, z + h * t)); e = Vector((math.cos(b), math.sin(b), -0.28)); w = Vector((-math.sin(b), math.cos(b), 0)) * 0.05; j = len(V)
            V += [p, p + e * L * 0.45 + w + Vector((0, 0, 0.05)), p + e * L, p + e * L * 0.45 - w + Vector((0, 0, 0.05))]; q = rgb(rn.choice(("6FA64E", "93C25F", "B9DB7C"))); C += [tuple(v * 0.85 for v in q), q, tuple(min(1, v * 1.12) for v in q), q]; S += [0.4, 0.6, 0.9, 0.6]; F.append((j, j + 3, j + 2, j + 1))
    return o + [mesh(V, F, C, "leaves", sway=S, soft=False, up=True)]

def petals(spots, n, lift=0.02, size=(0.032, 0.055), avoid_board=True, seed=1):
    rn = random.Random(seed); V, F, C = [], [], []
    for _ in range(n):
        cx, cy, r = rn.choice(spots); x, y = cx + rn.gauss(0, r), cy + rn.gauss(0, r) - 0.15
        if avoid_board and abs(x) < 5.05 and abs(y) < 7.45: continue
        z = max(gz(x, y), level(x, y) if water_d(x, y) < 0.45 else -9) + lift; s = rn.uniform(*size); a = rn.random() * 6.28; b = len(V); c = rgb(rn.choice(("F3B3C6", "F6CBD6", "E995B2", "F4DCDD")))
        for k, m in ((0, 1.25), (1.45, 0.7), (3.14, 0.9), (4.83, 0.7)): V.append((x + s * m * math.cos(a + k), y + s * m * math.sin(a + k), z + 0.0015 * (len(F) % 9))); C.append(c)
        F.append((b, b + 1, b + 2, b + 3))
    return mesh(V, F, C, "petals", soft=False, up=True)

def grass(n):
    rn = random.Random(21); V, F, C, S = [], [], [], []
    while n:
        x, y = rn.uniform(-11, 11), rn.uniform(-10.5, 13.5)
        if water_d(x, y) < 0.22 or (abs(x) < 5.1 and abs(y) < 7.5) or math.hypot((x - 8.6) / 2.4, (y - 1.4) / 2.9) < 1 or max(abs(x - SHRINE[0]), abs(y - SHRINE[1])) < 1.5 or (1.6 < x < 2.7 and 7 < y < 9.2): continue
        if noise.noise((x * 0.6, y * 0.6, 14)) < 0.02: continue
        n -= 1; z = gz(x, y); c = rgb(rn.choice(("7FB35F", "9CC86E", "BCDA80"))); a0 = rn.random() * 6
        for i in range(3):
            a = a0 + i * 2.1; e = Vector((math.cos(a), math.sin(a), 0)); w = Vector((-e.y, e.x, 0)) * 0.055; p = Vector((x, y, z - 0.02)); b = len(V); V += [p - w, p + w, p + e * 0.14 + Vector((0, 0, rn.uniform(0.12, 0.2)))]; C += [tuple(q * 0.8 for q in c)] * 2 + [tuple(q * 1.12 for q in c)]; S += [0, 0, 0.5]; F.append((b, b + 1, b + 2))
    return mesh(V, F, C, "grass", sway=S, soft=False, up=True)

def board_petals():
    rn = random.Random(5); V, F, C = [], [], []
    for cx, cy, n in ((-4.1, -6.4, 14), (4.1, -6.5, 10), (-4.0, 6.3, 14), (4.1, 6.2, 12), (-4.3, 0.5, 6), (4.3, -2, 6)):
        for _ in range(n):
            x, y = cx + rn.gauss(0, 0.5), cy + rn.gauss(0, 0.6)
            if abs(x) > 4.4 or abs(y) > 6.8: continue
            s = rn.uniform(0.035, 0.055); a = rn.random() * 6.28; b = len(V)
            for k, m in ((0, 1.25), (1.45, 0.7), (3.14, 0.9), (4.83, 0.7)): V.append((x + s * m * math.cos(a + k), y + s * m * math.sin(a + k), 0.006 + 0.0006 * (len(F) % 12))); C.append(rgb("E9B3C1"))
            F.append((b, b + 1, b + 2, b + 3))
    return mesh(V, F, C, "petals", soft=False, up=True)

# ---- stone and timber ----
def rock(x, y, r, seed, z=None, squash=0.75, moss=0.8, col=ROCK, detail=2, cuts=9):
    rn = random.Random(seed); z = gz(x, y) if z is None else z; o = ball(1, col=col, detail=detail, smooth=False); a = [Vector((rn.gauss(0, 1), rn.gauss(0, 1), rn.gauss(0.25, 0.8))).normalized() for _ in range(cuts)]
    ks = [rn.uniform(0.62, 0.86) for _ in a]
    for v in o.data.vertices:
        for n, k in zip(a, ks):
            e = v.co.dot(n) - k
            if e > 0: v.co -= n * e
        v.co = Vector((v.co.x * r * 1.12, v.co.y * r * 0.95, v.co.z * r * squash))
    o.data.transform(Euler((0, 0, rn.random() * 6.28)).to_matrix().to_4x4()); o.data.update(); gradient(o, 0.70, 1.12)
    if moss:
        a = o.data.color_attributes["Col"]; g = rgb(mix(MOSS, MOSS_LIGHT, rn.random())); vs = o.data.vertices; off = rn.random() * 50
        for l in o.data.loops:
            v = vs[l.vertex_index]; t = smooth(moss - 0.14, moss + 0.06, v.normal.z + 0.35 * noise.noise(v.co / r * 1.3 + Vector((off, 0, 0)))) * smooth(0.0, 0.25, v.co.z / (r * squash)); a.data[l.index].color_srgb = (*mix3(a.data[l.index].color_srgb[:3], g, t), 0)
    return transform(o, Matrix.Translation((x, y, z + r * squash * 0.3)))

def lantern(x, y, s=1.0, z=None):
    z = gz(x, y) - 0.03 if z is None else z; c = "ABA59E"; put = lambda qs: [transform(q, Matrix.Translation((x, y, z)) @ Matrix.Scale(s, 4) @ Matrix.Identity(4)) for q in qs]
    o = [lathe([(0.27, 0), (0.27, 0.07), (0.17, 0.13), (0.095, 0.17), (0.085, 0.40), (0.17, 0.46), (0.29, 0.50), (0.29, 0.55), (0.16, 0.56)], col=c, sides=6, smooth=False)]; paint_where(o[0], lambda q, n: q.z > 0.545, "FFD084", glow=0.4)
    clean(put([cyl(0.205, 0.165, 0.30, (0, 0, 0.555), "FFC766", 6, glow=0.8, smooth=False)] + ring(6, 0.19, lambda p, a: box((0.035, 0.035, 0.32), (p.x, p.y, 0.70), "6F6A68", (0, 0, a), 0), 0)))
    roof = lathe([(0.20, 0.84), (0.235, 0.86), (0.245, 0.90), (0.15, 0.98), (0.08, 1.05), (0.05, 1.07)], col="B4ADA6", sides=6, smooth=False); gradient(roof, 0.82, 1.08); paint_where(roof, lambda c, n: c.x < -0.02 and c.y > -0.05 and n.z > 0.4, mix(MOSS_LIGHT, "B4ADA6", 0.45))
    o += [roof, ball(0.06, (0, 0, 1.11), "8E8886", (1, 1, 1.25), 1)]
    gradient(o[0], 0.8, 1.05); return put(o)

def bridge(x, y, L, W, z0, rise, yaw=0):
    """Arched along X. Coral rails are thin; the deck is honey timber."""
    f = lambda t: z0 + rise * (1 - (2 * t - 1) ** 2); X = lambda t: (t - 0.5) * L; o = []; n = 13
    for i in range(n):
        t = (i + 0.5) / n; sl = math.degrees(math.atan2(f(t + 0.02) - f(t - 0.02), 0.04 * L)); o.append(box((L / n * 1.0 / math.cos(math.radians(sl)) - 0.02, W, 0.06), (X(t), 0, f(t)), mix("CF9A62", "B07748", R.random() * 0.8), (0, -sl, 0), 0))
    for s in (-1, 1):
        yy = s * (W / 2 + 0.01); m = 10; top = [(X(i / m), f(i / m) + 0.03) for i in range(m + 1)]; bot = [(X(i / m), f(i / m) - 0.15 - 0.05 * abs(2 * i / m - 1)) for i in range(m + 1)]
        o.append(prism(bot + top[::-1], 0.08, (0, yy, 0), CEDAR)); o.append(tube([(X(i / m) * 1.04, yy, f(i / m) + 0.34) for i in range(m + 1)], 0.040, CORAL, 6)); o.append(tube([(X(i / m), yy, f(i / m) + 0.19) for i in range(m + 1)], 0.022, CORAL, 4))
        for i in range(5):
            t = i / 4; e = i in (0, 4); o.append(box((0.10 if e else 0.06,) * 2 + (0.50 if e else 0.36,), (X(t), yy, f(t) + (0.20 if e else 0.17)), shade(CORAL, 0.92), bevel=0.012))
            if e: o.append(ball(0.075, (X(t), yy, f(t) + 0.49), GOLD_DARK, (1, 1, 1.15), 1))
    return [transform(q, Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")) for q in o]

def tiled_roof(ex, ey, tx, ty, z, h, lift=0.16, step=0.172, m=3, seen=1.0):
    """Hipped temple roof: straight rows of barrel tiles from ridge to eave, a red eave board, solid hip ridges with upturned ends.
    (ex, ey) is the half size at the eaves, (tx, ty) at the top; rows stop at `seen`, where an upper roof hides them."""
    V, F, C = [], [], []; bed, tile, crest, cap = rgb("326563"), rgb("3F7A76"), rgb("5E9F95"), rgb("A3CFBE")
    def at(side, u, t, up=0.0):
        """u runs along the eave in world units, t from eave 0 to top 1. The slope sags, the corners sweep up and out."""
        a, b, c, d = (ex, tx, ey, ty) if side % 2 == 0 else (ey, ty, ex, tx); w = lerp(a, b, t); k = min(1, abs(u) / max(w, 1e-4)) ** 4 * (1 - t) ** 2
        return Matrix.Rotation(side * math.pi / 2, 3, "Z") @ Vector((u * (1 + 0.03 * k), -lerp(c, d, t) - 0.05 * k, z + h * (0.72 * t + 0.28 * t * t) + lift * k + up))
    def quad(p, c): b = len(V); V.extend(p); C.extend(c); F.append(tuple(range(b, b + len(p))))
    for side in range(4):
        a, b = (ex, tx) if side % 2 == 0 else (ey, ty); W = lambda t: lerp(a, b, t); n = 6
        for i in range(m):
            t0, t1 = i / m, (i + 1) / m
            for j in range(n): u0, u1 = -1 + 2 * j / n, -1 + 2 * (j + 1) / n; k = 0.92 + 0.2 * t0; quad([at(side, u0 * W(t0), t0), at(side, u1 * W(t0), t0), at(side, u1 * W(t1), t1), at(side, u0 * W(t1), t1)], [tuple(q * k for q in bed)] * 4)
        for j in range(n): u0, u1 = (-1 + 2 * j / n) * a, (-1 + 2 * (j + 1) / n) * a; quad([at(side, u0, 0, -0.10), at(side, u1, 0, -0.10), at(side, u1, 0), at(side, u0, 0)], [rgb("8E4636")] * 2 + [rgb(CORAL)] * 2)
        if side == 2: continue                                                                  # rows on the hidden north slope would be wasted
        rows = int((a - 0.06) / step); r = step * 0.40
        for i in range(-rows, rows + 1):
            u = i * step; end = 1.0 if abs(u) <= b else (a - abs(u)) / (a - b); end = min(end, seen)
            if end < 0.08: continue
            k = max(1, round(m * end)); prof = ((-r, 0.0), (-r * 0.55, r * 0.95), (r * 0.55, r * 0.95), (r, 0.0)); prev = None; tone = 0.97 + 0.06 * ((i * 7) % 3) / 2
            for q in range(k + 1):
                t = end * q / k; g = (0.90 + 0.16 * t / max(end, 0.5)) * tone; o = at(side, u, t); ring_ = [o + (Matrix.Rotation(side * math.pi / 2, 3, "Z") @ Vector((x, -0.03 if q == 0 else 0, zz))) for x, zz in prof]; col = [tuple(v * g for v in c) for c in (tile, crest, crest, tile)]
                if prev:
                    for e in range(3): quad([prev[0][e], prev[0][e + 1], ring_[e + 1], ring_[e]], [prev[1][e], prev[1][e + 1], col[e + 1], col[e]])
                else: quad(ring_, [cap] * 4)
                prev = (ring_, col)
    o = [mesh(V, F, C, "roof", soft=False)]
    for sx in (-1, 1):
        for sy in (-1, 1):                                                                      # hip ridges, curling up past the corner
            side = 0 if sy < 0 else 2; f = -1 if sy > 0 else 1; pts = [at(side, sx * f * lerp(ex, tx, t), t, 0.045) for t in (1, 0.7, 0.4, 0.18, 0)]; d = Vector((sx, sy, 0)).normalized(); e = pts[-1]
            pts += [e + d * 0.09 + Vector((0, 0, 0.05)), e + d * 0.15 + Vector((0, 0, 0.14))]
            o += [tube(pts, 0.062, "2F5F5D", 5, 0.8), ball(0.055, pts[-1] + Vector((0, 0, 0.03)), GOLD, (1, 1, 1.25), 1)]; paint_where(o[-2], lambda c, n: n.z > 0.75, "7DB5A9")
    return o

def ridge_beam(half, z, k=1.0):
    """The heavy main ridge: a gently bowed beam with a cream course and gold horns at both ends."""
    xs = [half * (-1 + i / 4) for i in range(9)]; bow = lambda x: 0.10 * k * (abs(x) / half) ** 3; o = []
    for d, z0, z1, c in ((0.17, -0.06, 0.06, "E9DCC0"), (0.13, 0.06, 0.19, "346360"), (0.18, 0.19, 0.235, "7DB5A9")): o.append(prism([(x, z0 * k + bow(x)) for x in xs] + [(x, z1 * k + bow(x)) for x in xs[::-1]], d * k, (0, 0, z), c))
    for s in (-1, 1): o.append(prism([(s * u * k, v * k) for u, v in ((-0.10, 0.0), (0.05, 0.0), (0.12, 0.20), (0.05, 0.42), (0.03, 0.24), (-0.10, 0.20))][::s], 0.15 * k, (s * half, 0, z + 0.08 * k), GOLD, bevel=0.012))
    return o

def shrine(x, y):
    z = gz(x, y) - 0.02; o = [box((2.5, 2.4, 0.3), (0, 0, 0.1), "A8A199", bevel=0.05), box((2.05, 1.95, 0.22), (0, 0, 0.33), "C4BCB0", bevel=0.04)]
    for i in range(3): o.append(box((0.9, 0.24, 0.13 + 0.12 * i), (0, -1.60 + 0.21 * i, 0.03 + 0.06 * i), "C4BCB0", bevel=0.025))
    def tier(w, h, zz):
        q = [box((w * 2, w * 2, h), (0, 0, zz + h / 2), "DDD2BC", bevel=0.0)]
        for a in (-1, 1):
            for b in (-1, 1): q.append(box((0.11, 0.11, h), (a * w, b * w, zz + h / 2), CORAL, bevel=0.015))
        q += [box((w * 2.1, 0.07, 0.07), (0, -w - 0.01, zz + h * f), CEDAR_DARK, bevel=0.01) for f in (0.06, 0.93)]
        for a in (-0.52, 0.52): q.append(box((w * 0.52, 0.05, h * 0.55), (a * w * 1.05, -w - 0.005, zz + h * 0.52), WINDOW, bevel=0.0, glow=0.75))
        q.append(box((w * 0.44, 0.07, h * 0.8), (0, -w - 0.01, zz + h * 0.42), CEDAR, bevel=0.01)); return q
    o += tier(0.66, 0.62, 0.44) + tiled_roof(1.30, 1.22, 0.42, 0.40, 1.08, 0.46, 0.17, seen=0.68) + tier(0.42, 0.42, 1.46) + tiled_roof(0.86, 0.74, 0.44, 0.0, 1.86, 0.52, 0.15) + ridge_beam(0.46, 2.40)
    return [transform(q, Matrix.Translation((x, y, z))) for q in o]

def slab_step(x, y, r, z, seed, col="ADA69C"):
    rn = random.Random(seed); n = 8; a0 = rn.random(); p = [(r * rn.uniform(0.86, 1.08) * math.cos(a0 + 6.283 * i / n), r * 0.85 * rn.uniform(0.88, 1.06) * math.sin(a0 + 6.283 * i / n)) for i in range(n)]
    V = [(x + a * k, y + b * k, z + dz) for k, dz in ((1.0, -0.22), (1.0, -0.035), (0.88, 0.0)) for a, b in p]; F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(2) for i in range(n)] + [tuple(2 * n + i for i in range(n))]
    c = rgb(col); return mesh(V, F, [tuple(q * k for q in c) for k in (0.62, 0.9, 1.04) for _ in range(n)], "step", soft=False)

def lily(x, y, r, seed, flower=False):
    rn = random.Random(seed); z = level(x, y) + 0.035; a0 = rn.random() * 6.28; n = 9; c = rgb(rn.choice(("559A55", "70AF62", "468A55"))); V = [(x, y, z - 0.012)]; C = [tuple(q * 0.82 for q in c)]
    for i in range(n + 1): a = a0 + 5.6 * i / n; V.append((x + r * math.cos(a), y + r * math.sin(a), z)); C.append(tuple(min(1, q * 1.14) for q in c))
    o = [mesh(V, [(0, i + 1, i + 2) for i in range(n)], C, "pad", soft=False)]
    if flower:
        V, F, C = [], [], []
        for lay, (m, l, h, col) in enumerate(((6, 0.17, 0.07, "F09DBB"), (5, 0.11, 0.13, "F9D3DD"))):
            for i in range(m):
                a = 6.283 * i / m + lay * 0.5; e = Vector((math.cos(a), math.sin(a), 0)); w = Vector((-e.y, e.x, 0)) * 0.05; p = Vector((x, y, z + 0.02)); b = len(V)
                V += [p, p + e * l * 0.6 - w + Vector((0, 0, h * 0.6)), p + e * l + Vector((0, 0, h)), p + e * l * 0.6 + w + Vector((0, 0, h * 0.6))]; F.append((b, b + 1, b + 2, b + 3)); C += [rgb("D96A95")] + [rgb(col)] * 3
        clean(mesh(V, F, C, "lotus", soft=False, up=True), ball(0.04, (x, y, z + 0.09), GOLD, detail=1))
    return o

def koi(x, y, a, s, pat):
    z = level(x, y) + 0.03; prof = [(-0.5, 0.03), (-0.3, 0.075), (0.0, 0.12), (0.25, 0.115), (0.42, 0.06), (0.5, 0.012)]; V, F, C = [], [], []; w, k = rgb("F3E6DA"), rgb("E8743A")
    bend = lambda t: 0.10 * math.sin(t * 4 + x)
    for i, (t, r) in enumerate(prof):
        for u in (-1, 0, 1): V.append((t, bend(t) + u * r, 0.035 if u == 0 else 0)); C.append(k if pat == 2 or (pat == 1 and i in (2, 4)) or (pat == 0 and i in (3,)) else w)
    for i in range(5): b = i * 3; F += [(b, b + 3, b + 4, b + 1), (b + 1, b + 4, b + 5, b + 2)]
    for tri in (((-0.46, bend(-0.46)), (-0.72, bend(-0.7) + 0.13), (-0.62, bend(-0.6)), (-0.72, bend(-0.7) - 0.13)), ((0.2, bend(0.2) + 0.1), (0.05, bend(0) + 0.26), (0.0, bend(0) + 0.11)), ((0.2, bend(0.2) - 0.1), (0.0, bend(0) - 0.11), (0.05, bend(0) - 0.26))):
        b = len(V); V += [(p, q, 0.004) for p, q in tri]; C += [mix3(w, k, 0.35)] * len(tri); F.append(tuple(range(b, b + len(tri))))
    o = mesh(V, F, C, "koi"); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.normal.z < 0]); bm.to_mesh(o.data); bm.free()
    return clean(transform(o, Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Scale(s * 1.2, 4)))

def raked(cx, cy, rx, ry, stones):
    """Raked gravel court: ripples run around the stones and straight elsewhere."""
    z = max(gz(cx + a, cy + b) for a in (-1, 0, 1) for b in (-1, 0, 1)) + 0.06; n, m = 32, 11; V, F, C = [(cx, cy, z)], [], []; a, b = rgb("CFC6B4"), rgb("B9AF9C")
    for j in range(1, m + 1):
        for i in range(n): t = 6.283 * i / n; k = j / m * (1 + 0.05 * math.sin(3 * t + 1)); V.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t), z))
    for j in range(m):
        for i in range(n):
            i2 = (i + 1) % n; f = (0, 1 + i, 1 + i2) if j == 0 else (1 + (j - 1) * n + i, 1 + j * n + i, 1 + j * n + i2, 1 + (j - 1) * n + i2); F.append(f); C.append(a if j % 2 else b)
    o = [mesh(V, F, C, "gravel", per="face", soft=False)]
    for i in range(24): t = 6.283 * i / 24; k = 1.05 * (1 + 0.05 * math.sin(3 * t + 1)); o.append(rock(cx + rx * k * math.cos(t), cy + ry * k * math.sin(t), R.uniform(0.19, 0.27), 900 + i, z - 0.05, 0.7, 0, ROCK_LIGHT, 1, 3))
    for i, (x, y, r, q) in enumerate(stones): o += [cyl(r * 1.35, r * 1.2, 0.07, (cx + x, cy + y, z), MOSS, 14), rock(cx + x, cy + y, r, 950 + i, z, q, 0.85)]
    return o

# ---- composition ----
def scenery():
    o = [terrain()]
    for i, (x, y, top, r, p) in enumerate(TREES): near = abs(x) < 6 or i == 0; o += tree(x, y, top, r, p, 40 + i, lobes=6 if near else 5, flecks=int((80 if near else 34) * r * r), small=8 if near else 5)
    rn = random.Random(3)                                                      # distant groves: banks of blossom fading into the haze
    for x, y, r, p in ((-14, 14.5, 2.3, "A"), (-11, 17, 2.4, "F"), (-7.2, 15.6, 2.1, "A"), (-3.6, 17.4, 2.3, "F"), (0.6, 16.4, 1.9, "F"), (4, 18, 2.4, "F"), (8, 16, 2.2, "A"), (11.6, 18, 2.6, "F"), (14.2, 14, 2.3, "B"), (-5, 21.8, 2.7, "F"), (6.6, 22.3, 2.7, "F"), (-13.6, 8.6, 2.1, "A"), (13.8, 8.5, 2.1, "C"), (-13.4, -1.2, 1.9, "B"), (13.6, -2.4, 1.9, "A"), (-13.6, 3.8, 1.7, "C"), (14.3, 2.9, 1.7, "D")):
        o += crown(x, y, gz(x, y) + 1.35 * r, r, p, int(x * 10 + y), lobes=5 if y < 15 else 3, core=2, small=0)
    for x, y, r, p in ((-12.6, -8.6, 1.4, "A"), (-9, -12, 1.5, "B"), (12.5, -8.4, 1.4, "C"), (9.6, -13.5, 1.5, "A"), (-3.5, -13.6, 1.5, "C"), (3.8, -13.4, 1.4, "A"), (-14.4, -13, 1.6, "C"), (14.6, -13.6, 1.6, "B")):
        o += crown(x, y, 0.5, r, p, int(x * 10 - y), lobes=3, core=2, small=0)
    # front: bank, stepping stones, lantern island, bridge
    o += [slab_step(x, y, r, level(x, y) + 0.12, i) for i, (x, y, r) in enumerate(((-2.45, -8.35, 0.27), (-1.85, -8.62, 0.25), (-1.22, -8.42, 0.27), (-0.6, -8.66, 0.25)))]
    o += bridge(1.93, -8.4, 2.25, 0.62, -1.08, 0.62)
    o += [bamboo(4.55, -7.95, 7, 0.38, 0.4, 1), bamboo(-4.75, -8.1, 6, 0.33, 0.4, 2), bamboo(-7.9, 7.9, 8, 0.6, 1.9, 3), bamboo(6.4, 8.0, 10, 0.6, 2.1, 4), bamboo(8.3, -2.6, 9, 0.65, 1.3, 5)]
    for i, (x, y, r, f) in enumerate(((-1.55, -7.75, 0.2, 0), (-1.2, -7.9, 0.15, 1), (-1.9, -7.82, 0.13, 0), (-0.75, -9.15, 0.22, 1), (-1.1, -9.35, 0.17, 0), (-0.42, -9.4, 0.15, 0), (1.35, -9.25, 0.2, 0), (1.72, -9.42, 0.16, 1), (-2.4, -9.5, 0.2, 0), (2.45, -7.75, 0.16, 0),
                                       (-2.9, 9.75, 0.24, 1), (-2.45, 10.0, 0.18, 0), (-3.05, 9.3, 0.17, 0), (-0.45, 9.05, 0.22, 0), (-0.75, 8.75, 0.17, 1), (-0.1, 9.45, 0.17, 0), (-1.6, 10.2, 0.18, 0), (-7.3, -3.9, 0.2, 1), (-7.0, -4.4, 0.16, 0), (-7.4, 1.6, 0.2, 0))): o += lily(x, y, r, i, f)
    for k in ((-1.75, -9.15, 0.5, 0.42, 1), (-0.35, -7.95, 2.8, 0.40, 0), (-2.05, -9.0, 3.6, 0.34, 2), (1.6, -7.8, 0.2, 0.36, 1), (2.35, -9.1, 1.2, 0.38, 2), (0.0, -9.6, 0.1, 0.36, 0), (-1.9, 9.35, 0.4, 0.46, 1), (-1.3, 9.75, 2.6, 0.42, 2), (-1.45, 8.85, 3.4, 0.42, 0), (-2.4, 8.9, 5.4, 0.36, 1), (-7.1, -1.9, 1.7, 0.4, 1), (-7.0, -2.9, 1.3, 0.36, 2)): o.append(koi(*k))
    # stones gathered at bends and trunks, big-medium-small
    for i, (x, y, r) in enumerate(((3.42, -8.42, 0.30), (3.32, -8.9, 0.20), (-0.15, -8.25, 0.17), (0.85, -9.05, 0.24), (0.6, -9.2, 0.14), (-2.75, -8.72, 0.26), (-3.0, -9.55, 0.34), (-2.55, -9.95, 0.2), (3.55, -10.0, 0.34), (0.05, -8.98, 0.15),
                                   (-4.05, 10.1, 0.42), (-3.6, 10.5, 0.25), (0.55, 10.1, 0.38), (0.95, 9.7, 0.22), (0.62, 9.35, 0.17), (-2.7, 7.95, 0.24), (-3.1, 8.05, 0.15), (-0.35, 8.05, 0.2), (-7.55, 5.1, 0.34), (-6.35, 5.25, 0.4), (-6.7, 4.55, 0.2), (-7.4, 5.9, 0.26), (-6.25, -4.6, 0.3), (-8.1, -5.4, 0.36), (-8.0, -0.4, 0.3), (-6.2, 0.4, 0.26), (4.35, 10.6, 0.36), (4.0, 11.0, 0.2), (-8.6, 3.2, 0.4))): o.append(rock(x, y, r, 100 + i, squash=0.85))
    for i, (x, y, r, p) in enumerate(((3.62, -7.85, 0.22, "G"), (3.45, -9.45, 0.24, "B"), (-3.55, -7.8, 0.2, "G"), (-2.15, -7.72, 0.0, "G"), (0.28, -8.82, 0.16, "G"), (1.35, 9.15, 0.24, "G"), (1.15, 8.75, 0.17, "C"), (3.5, 8.7, 0.24, "G"), (3.75, 9.1, 0.17, "B"), (1.0, 11.4, 0.34, "G"), (3.8, 11.7, 0.36, "G"), (-3.3, 7.95, 0.2, "G"), (0.25, 7.85, 0.2, "B"), (2.75, 7.8, 0.17, "G"),
                                      (5.7, -2.4, 0.32, "G"), (6.0, -1.8, 0.22, "C"), (5.8, 3.4, 0.34, "G"), (-5.7, 1.8, 0.3, "G"), (-5.6, -6.6, 0.3, "G"), (-5.8, -0.9, 0.22, "B"), (10.9, -2.6, 0.5, "G"), (-10.9, 3.4, 0.5, "G"), (11.6, 1.6, 0.45, "G"), (-11.4, -6.6, 0.5, "G"), (6.4, 10.6, 0.36, "G"), (-6.1, 10.4, 0.34, "G"), (7.9, 7.6, 0.4, "G"))):
        if r: o += shrub(x, y, r, p, 200 + i)
    for l in LANTERNS: o += lantern(*l)
    o += shrine(*SHRINE)
    o += [slab_step(x, y, 0.26, gz(x, y) + 0.05, 30 + i, "B8B0A4") for i, (x, y) in enumerate(((2.05, 7.75), (2.25, 8.2), (2.0, 8.6)))]
    o += [slab_step(x, y, 0.24, level(x, y) + 0.12, 40 + i) for i, (x, y) in enumerate(((-2.05, 8.2), (-1.95, 8.6), (-0.95, 9.4), (-0.75, 9.95), (-0.55, 10.4)))]
    o += bridge(-7.0, -0.9, 2.5, 0.8, -1.02, 0.7) + raked(8.6, 1.4, 2.0, 2.5, ((-0.6, 0.9, 0.42, 1.3), (0.0, 0.5, 0.25, 0.8), (0.6, -1.0, 0.34, 0.9)))
    o.append(grass(180)); clean(petals([(x, y, r * 0.62) for x, y, _, r, _ in TREES[:10]] * 2 + [(-1.2, -8.8, 0.9), (1.9, -9, 0.7), (-1.7, 9.3, 1.0), (2.2, 8.6, 0.7)] + [(x, y, r * 0.7) for x, y, _, r, _ in TREES[10:]], 460), board_petals())
    return o

def cull(ob):
    """Drops faces no in-game camera or sunbeam can meet, and everything buried."""
    bm = bmesh.new(); bm.from_mesh(ob.data); dead = []
    for f in bm.faces:
        c = f.calc_center_median(); v = (CAM - c).normalized()
        if (f.normal.dot(v) < -0.1 and f.normal.dot(SUN) < 0.25) or (max(q.co.z for q in f.verts) < -0.5 and max(q.co.z - gz(q.co.x, q.co.y) for q in f.verts) < -0.05): dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(ob.data); bm.free(); return ob

# ---- obstacles ----
def shrub_at(x, y, z, r, pal, seed): return puffs([((x, y, z + 0.25 * r), r, 0.75, 2)], pal, z - 0.1 * r, z + r, (0.05, 0.2), flecks=10, seed=seed, size=0.6, spun=True)

def obstacle(kind):
    base = lathe([(1.0, 0), (1.0, 0.05), (0.96, 0.07), (0.90, 0.05), (0.84, 0.07), (0.78, 0.055), (0.74, 0.14), (0.55, 0.20), (0.01, 0.22)], col=mix(MOSS, MOSS_LIGHT, 0.6), sides=22)
    paint_where(base, lambda c, n: math.hypot(c.x, c.y) > 0.77, "D2C8B2"); paint_where(base, lambda c, n: 0.84 < math.hypot(c.x, c.y) < 0.90, "BDB29C"); o = [base]; CLEAN.clear()
    if kind == "A":
        o += [rock(-0.15, 0.15, 0.62, 11, 0.42, 1.55, 0.72, detail=3, cuts=22), rock(0.46, -0.12, 0.35, 15, 0.26, 1.75, 0.75), rock(-0.5, -0.45, 0.26, 13, 0.12, 0.9, 0.8)] + shrub_at(-0.05, -0.58, 0.2, 0.17, "A", 4)
    elif kind == "B":
        o += [rock(0.1, 0.12, 0.58, 21, 0.26, 0.95, 0.75, detail=2, cuts=16), rock(-0.52, -0.3, 0.30, 22, 0.14, 0.9, 0.75), tube([(0.2, 0.05, 0.6), (0.36, -0.05, 0.95), (0.05, -0.08, 1.2), (-0.08, 0, 1.45)], 0.095, "7A5148", 7, 0.6)]
        b = []
        for x, y, z, r in ((-0.08, 0.05, 1.58, 0.33), (0.40, -0.06, 1.42, 0.25), (-0.46, -0.04, 1.36, 0.25), (0.1, -0.28, 1.36, 0.22), (-0.2, 0.32, 1.45, 0.22)):
            b.append(((x, y, z), r * 1.12, 0.72, 3 if r > 0.3 else 2))
        o += puffs(b, "A", 1.05, 1.9, flecks=50, seed=8, size=0.62, spun=True) + shrub_at(0.55, -0.42, 0.14, 0.17, "G", 3)
    else:
        o += [rock(-0.28, 0.2, 0.55, 31, 0.32, 1.25, 0.72, detail=3, cuts=20), rock(-0.5, -0.42, 0.27, 32, 0.14, 0.9, 0.75)] + lantern(0.42, -0.2, 1.22, 0.12) + shrub_at(0.02, -0.55, 0.14, 0.15, "B", 5)
    o = join(o, "Rock_" + kind); bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.75 or max(v.co.z for v in f.verts) < 0.01], context="FACES"); bm.to_mesh(o.data); bm.free()
    m = max(math.hypot(v.co.x, v.co.y) for v in o.data.vertices); print("rock", kind, "radius", round(m, 3), "height", round(max(v.co.z for v in o.data.vertices), 2)); a = ao(o, 0.5); extra = list(CLEAN); CLEAN.clear(); return join([a] + extra, "Rock_" + kind)

def standins():
    import glob
    fs = [f for f in sorted(glob.glob(os.path.join(MODELS, "Towers", "*.fbx")))]; spots = [("blue", (-2.4, -4.8)), ("red", (2.3, 4.6)), ("purple", (-2.2, 4.2)), ("gold", (2.5, -2.2)), ("neutral", (0.1, -0.2)), ("blue", (1.9, -5.4)), ("red", (-2.7, 0.9))]; out = []
    for i, (t, p) in enumerate(spots):
        if fs:
            for ob in bpy.context.scene.objects: ob.select_set(False)
            bpy.ops.import_scene.fbx(filepath=fs[(i * 5) % len(fs)], colors_type="SRGB"); got = [ob for ob in bpy.context.selected_objects if ob.type == "MESH"]
            for ob in got: ob.data.transform(ob.matrix_world); ob.matrix_world = Matrix(); ob.data.color_attributes.active_color_index = 0; ob.data.color_attributes[0].name = "Col"; ob.data.uv_layers[0].name = "Data"; out.append((ob, t, p))
        else:
            s = join([plinth(3), lathe([(0.50, 0.13), (0.42, 0.25), (0.40, 1.1), (0.50, 1.25), (0.50, 1.4)], col=STONE, sides=16), crenels(10, 0.46, 1.38), cone_roof(0.42, 0.7, (0, 0, 1.4)), door((0, -0.46, 0.13))], "T%d" % i); out.append((ao(s), t, p))
    return out

parts = board() + scenery(); count = {}
for q in flat(parts) + CLEAN: k = q.name.split(".")[0]; count[k] = count.get(k, 0) + tris(q)
print("parts before cull", dict(sorted(count.items(), key=lambda kv: -kv[1])))
G = cull(join(parts, "Base")); L = cull(join(list(CLEAN), "Loose")); CLEAN.clear(); W = water()
ao(G, 0.5, 0.5, 18, False); G = join([G, L], "Ground"); print("tris Ground", tris(G), "Water", tris(W))
bad = [v.co for v in G.data.vertices if v.co.y < -7.4 and v.co.z > 0.6]; over = [v.co for v in G.data.vertices if abs(v.co.x) < 4.49 and abs(v.co.y) < 6.89 and v.co.z > 0.01]
print("over front limit:", len(bad), "standing on board:", len(over), over[:3]); print("z range", min(v.co.z for v in G.data.vertices), max(v.co.z for v in G.data.vertices))
ROCKS = [obstacle(k) for k in "ABC"]
for r in ROCKS: print(r.name, tris(r))
if "--export" in sys.argv: export([G, W, *ROCKS], "Env/BlossomVale")
S = [(G, "neutral", None), (W, "neutral", None)]; P = "blossomvale/"; want = arg("--shots", "game,tablet,front,back").split(",")
game = dict(look=(0, 0.6, 0), span=20, size=(828, 1792), ground=None, samples=int(arg("--samples", "16"))); ROCKSET = [(ROCKS[0], "neutral", (0.3, 2.4)), (ROCKS[1], "neutral", (0.2, -3.2)), (ROCKS[2], "neutral", (3.2, 1.2))]
if "game" in want: preview(S + ROCKSET + standins(), P + "game", **game)
if "empty" in want: preview(S, P + "empty", **game)
if "tablet" in want: preview(S + ROCKSET + standins(), P + "tablet", look=(0, 0.6, 0), span=21, size=(1640, 1500), ground=None, samples=24)
if "wide" in want: preview(S, P + "wide", look=(0, 1.5, 0), span=27, size=(1700, 1400), ground=None, samples=24)
for n, l, sp, sz in (("front", (0, -8.6, -0.8), 4.2, (1600, 760)), ("back", (0, 10.2, 0.3), 8.2, (1300, 1000)), ("left", (-7.5, -0.5, -0.8), 9, (900, 1200)), ("right", (8, 1, -0.5), 9, (900, 1200)), ("bridge", (1.6, -8.4, -0.6), 2.6, (1200, 800)), ("tile", (-2.6, -5.2, 0), 4, (1000, 1000)), ("shrine", (2.4, 10.4, 1), 4.4, (1000, 1000))):
    if n in want: preview(S, P + n, look=l, span=sp, size=sz, ground=None, samples=32)
if "rocks" in want: preview([(r, "neutral", (2.4 * i - 2.4, 0)) for i, r in enumerate(ROCKS)], P + "rocks", span=3.6, look=(0, 0, 0.7), size=(1500, 760), ground=CREAM)
