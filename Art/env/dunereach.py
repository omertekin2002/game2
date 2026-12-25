"""DuneReach: warm desert kingdom. Run: Art/kfrun Art/env/dunereach.py [--no-export] [shot ...]
Shots: game tablet oasis statue front left right rocks towers far (default: game). "none" renders nothing."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
import numpy as np, glob
from mathutils import noise, geometry
reset()
DRAFT = "--draft" in sys.argv; CACHE = os.path.join(SHOTS, "dunereach", "scene.blend"); REUSE = "--reuse" in sys.argv   # reuse: shoot the last build again
R = random.Random(11)

# ---- palette ----
# The game light multiplies upward faces by about 1.45 (linear), so paint above roughly D4 clips to white.
SS, SS_L, SS_D = "CBA27C", "D6BA9B", "A97A60"                             # carved sandstone
SAND, SAND_HI, SAND_LEE = "DBA97C", "E6C096", "BF8060"
TEAL, TEAL_L, TEAL_D = "4DB8A4", "93DDC8", "2E8C86"
PALM, PALM_L, PALM_D = "5DA64B", "9BD060", "347A4A"
TERRA, TERRA_D, CORAL = "B8654A", "8C4A3A", "D07C66"
CREAM, BONE = "DDD0BC", "EBD5AE"
TRUNK, TRUNK_D = "B07C52", "7E5340"

def arr(h): return np.array(rgb(h))
def lerp(a, b, t): return a + (b - a) * t
def sat(t): return np.clip(t, 0, 1)
def smooth(a, b, t): t = sat((t - a) / (b - a)); return t * t * (3 - 2 * t)
def V3(*a): return Vector(a)

def mk(name, verts, faces, cols, sway=None, smooth_=False, up=False):
    """Mesh from raw data. cols: one hex, per-vertex rgb rows, or per-corner rgb rows (list aligned with loops)."""
    if up:                                                                   # leaves are single sided: make every face look at the sky
        P = [np.asarray(v, float) for v in verts]; faces = [f if np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[1]])[2] > 0 else tuple(f[::-1]) for f in faces]
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); paint(ob, cols if isinstance(cols, str) else "FFFFFF")
    n = len(me.loops); vi = np.empty(n, int); me.loops.foreach_get("vertex_index", vi)
    if not isinstance(cols, str):
        cols = np.asarray(cols, float); cols = cols[vi] if len(cols) == len(verts) else cols
        c = np.zeros((n, 4)); c[:, :3] = sat(cols); me.color_attributes["Col"].data.foreach_set("color_srgb", c.ravel())
    if sway is not None:
        uv = np.zeros((n, 2)); uv[:, 0] = np.asarray(sway)[vi]; me.uv_layers["Data"].data.foreach_set("uv", uv.ravel())
    if smooth_:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.set_sharp_from_angle(angle=math.radians(38))
    return ob

def proto(parts):
    o = join(parts, "proto"); o["proto"] = 1; return o
TALLY = {}
def put(p, x, y, rot=0, s=1.0, z=None, tilt=(0, 0), sink=0.0):
    z = gz(x, y) if z is None else z
    nm = next((k for k, v in globals().items() if v is p), "mesa"); TALLY[nm] = TALLY.get(nm, 0) + tris(p); SPOTS.append((x, y))
    m = Matrix.Translation((x, y, z - sink)) @ Euler((math.radians(tilt[0]), math.radians(tilt[1]), math.radians(rot))).to_matrix().to_4x4() @ Matrix.Scale(s, 4)
    o = copy(p, m); del o["proto"]; (NEAR if abs(x) < 8.2 and -11.5 < y < 14.5 else FAR).append(o); return o
NEAR, FAR, SPOTS = [], [], []

# ---- terrain: crisp-crested dunes are cut into a constrained triangulation ----
def spline(pts, step):
    out = []; P = [np.array(p, float) for p in pts]; P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        n = max(2, int(np.linalg.norm(c - b) / step))
        for i in range(n):
            t = i / n; out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [P[-2]])

# crest points, height, windward length, lee length (lee is on the left while walking the crest)
DUNES = [([(1.5, 8.2), (0.3, 9.7), (1.0, 11.3), (-0.5, 13.0), (0.6, 15.2), (-0.6, 19)], 1.35, 3.4, 1.0),
         ([(-7.6, 7.6), (-6.0, 9.6), (-6.3, 11.8), (-3.6, 13.6), (-3.4, 16), (-5.5, 21)], 1.7, 4.0, 1.2),
         ([(8.6, 5.6), (6.7, 8.2), (7.3, 10.8), (4.9, 13.0), (5.8, 16), (4, 21)], 2.0, 4.6, 1.3),
         ([(-6.3, -6.4), (-7.0, -3.6), (-6.1, -0.8), (-7.1, 2.0), (-6.4, 5.2)], 0.95, 3.0, 0.9),
         ([(7.5, -7.6), (6.4, -5.0), (7.3, -2.0), (6.3, 0.8), (7.4, 4.4)], 0.95, 3.4, 0.9),
         ([(-10.5, -15), (-12.2, -9), (-10.4, -4), (-12.0, 1), (-10.4, 6), (-12.6, 13), (-10, 22)], 2.0, 5.0, 1.5),
         ([(13, -15), (11, -10), (12.6, -5), (11, 0), (12.6, 5), (10.8, 11), (12, 22)], 2.0, 5.0, 1.5),
         ([(-0.6, -9.3), (-1.5, -10.4), (-0.8, -11.8), (-2.3, -13.6), (-2, -16)], 0.75, 2.6, 0.8),
         ([(5.0, -8.0), (4.3, -9.6), (5.3, -11.2), (4.3, -13), (5, -16)], 0.8, 2.6, 0.8),
         ([(1.6, -9.6), (0.9, -11), (1.7, -12.6), (0.8, -16)], 0.7, 2.4, 0.8)]
CREST = [spline(d[0], 0.3) for d in DUNES]
POOLS = [(-2.9, 10.3, 2.15, 1.45, -0.42), (2.75, -8.95, 1.0, 0.62, -1.02), (-9.3, -1.6, 1.7, 2.3, -0.5), (9.4, 9.6, 1.5, 1.1, -0.45)]

def pool_q(x, y, p):
    cx, cy, rx, ry, _ = p; dx, dy = (x - cx) / rx, (y - cy) / ry; a = np.arctan2(dy, dx)
    return np.hypot(dx, dy) / (1 + 0.13 * np.sin(2 * a + cx) + 0.08 * np.sin(3 * a + cy * 2) + 0.03 * np.sin(5 * a))

def field(x, y):
    """height, dune fraction 0..1, lee flag for each point"""
    x, y = np.asarray(x, float), np.asarray(y, float); best = np.zeros_like(x); frac = np.zeros_like(x); lee = np.zeros(x.shape, bool)
    for (_, H, Lw, Ll), C in zip(DUNES, CREST):
        a, b = C[:-1], C[1:]; ab = b - a; L2 = (ab ** 2).sum(1)
        px, py = x[:, None] - a[None, :, 0], y[:, None] - a[None, :, 1]
        t = sat((px * ab[:, 0] + py * ab[:, 1]) / L2); dx, dy = px - t * ab[:, 0], py - t * ab[:, 1]; d2 = dx * dx + dy * dy
        i = d2.argmin(1); k = np.arange(len(x)); d = np.sqrt(d2[k, i]); side = ab[i, 0] * dy[k, i] - ab[i, 1] * dx[k, i] > 0
        s = (i + t[k, i]) / len(a); env = np.clip(np.sin(np.pi * np.clip(s, 0, 1)), 0, 1) ** 0.65; env = np.where(s > 0.5, np.maximum(env, 0.75) if C[-1][1] > 14 or C[-1][1] < -14 else env, env)
        u = np.where(side, d / Ll, d / Lw); f = sat(1 - u) ** np.where(side, 1.25, 1.75) * env; h = H * f
        w = h > best; best = np.where(w, h, best); frac = np.where(w, f, frac); lee = np.where(w, side, lee)
    front = smooth(-5.2, -7.5, y); base = lerp(-0.26, -0.98, front)
    n = np.array([noise.noise((float(p) * 0.45, float(q) * 0.45, 3.3)) for p, q in zip(x, y)]); h = base + 0.10 * n
    out = np.maximum(np.abs(x) - 5.0, np.abs(y) - 7.4)                       # dunes die down before they reach the rim
    h = h + best * smooth(-0.1, 1.5, out)
    for p in POOLS:
        q = pool_q(x, y, p); bank = p[4] + np.where(q < 1, -0.6 * (1 - q * q), (q - 1) * 0.32); h = lerp(bank, h, smooth(1.05, 1.75, q))
    return h, frac * smooth(-0.1, 1.5, out), lee

def cdt(points, edges, keep):
    v, _, f, *_ = geometry.delaunay_2d_cdt([Vector(p) for p in points], edges, [], 0, 1e-4)
    v = np.array([tuple(p) for p in v]); f = [tuple(t) for t in f]; c = np.array([v[list(t)].mean(0) for t in f]); k = keep(c)
    f = [t if np.cross(v[t[1]] - v[t[0]], v[t[2]] - v[t[0]]) > 0 else t[::-1] for t, q in zip(f, k) if q]; return v, f

def terrain():
    pts, edges = [], []
    def line(P, closed=False):
        i0 = len(pts); pts.extend(tuple(p) for p in P); n = len(P); edges.extend((i0 + i, i0 + (i + 1) % n) for i in range(n if closed else n - 1))
    rect = lambda a, b, s: [(x, -b) for x in np.arange(-a, a, s)] + [(a, y) for y in np.arange(-b, b, s)] + [(x, b) for x in np.arange(a, -a, -s)] + [(-a, y) for y in np.arange(b, -b, -s)]
    line(rect(4.55, 6.95, 0.35), True); line([(-17, -17), (17, -17), (17, 25), (-17, 25)], True)
    fixed = []
    for C in CREST:
        C = np.array([c for c in C if -16.8 < c[1] < 24.8 and not (abs(c[0]) < 5.2 and abs(c[1]) < 7.6)]); line(C); fixed.append(C)
    for p in POOLS:
        a = np.linspace(0, 2 * np.pi, 40, endpoint=False); x, y = p[0] + p[2] * np.cos(a), p[1] + p[3] * np.sin(a); q = pool_q(x, y, p)
        for k in (1.0, 1.12): line(np.stack([p[0] + (x - p[0]) * k / q, p[1] + (y - p[1]) * k / q], 1), True); fixed.append(np.array(pts[-40:]))
    fixed = np.concatenate(fixed)
    def grid(s, inside):
        j = 0; y = -16.7
        while y < 24.8:
            for x in np.arange(-16.7 + (s / 2 if j % 2 else 0), 16.8, s):
                a, b = x + R.uniform(-.12, .12) * s, y + R.uniform(-.12, .12) * s
                if inside(a, b) and not (abs(a) < 4.55 + s * .4 and abs(b) < 6.95 + s * .4) and ((fixed - (a, b)) ** 2).sum(1).min() > (s * 0.42) ** 2: pts.append((a, b))
            y += s * 0.87; j += 1
    near = lambda x, y: abs(x) < 7.8 and -10.8 < y < 14; mid = lambda x, y: abs(x) < 13.4 and -12 < y < 16
    grid(0.41, near); grid(0.72, lambda x, y: mid(x, y) and not near(x, y)); grid(1.6, lambda x, y: not mid(x, y))
    v, f = cdt(pts, edges, lambda c: ~((np.abs(c[:, 0]) < 4.55) & (np.abs(c[:, 1]) < 6.95)))
    z, frac, vlee = field(v[:, 0], v[:, 1]); on = {(round(a, 3), round(b, 3)) for C in CREST for a, b in C}; crest = [(round(a, 3), round(b, 3)) in on for a, b in v]; c = np.array([v[list(t)].mean(0) for t in f]); _, _, lee = field(c[:, 0], c[:, 1])
    lo, hi, l1 = arr(SAND), arr(SAND_HI), arr(SAND_LEE)
    n = np.array([noise.noise((p * 0.7, q * 0.7, 9.1)) for p, q in v]); green = np.zeros(len(v)); wet = np.zeros(len(v)); deep = np.zeros(len(v))
    for i, p in enumerate(POOLS):
        q = pool_q(v[:, 0], v[:, 1], p); green = np.maximum(green, smooth(1.62, 1.3, q + 0.35 * n) * (q > 1.06)); wet = np.maximum(wet, (q < 1.06) * 1.0)
    ff = np.minimum(1, frac * 1.15)[:, None]; tone = (1 + 0.05 * n)[:, None]
    wind = lerp(lo, hi, ff) * tone; leec = lerp(lo, l1, smooth(0.12, 0.85, ff)) * tone
    g = lerp(arr("6FA650"), arr("98BD62"), sat(0.5 + n)[:, None]); cols = []
    for t, s in zip(f, lee):
        for i in t:
            k = leec[i] if (s if crest[i] else vlee[i]) else wind[i]; k = lerp(k, g[i], green[i] * 0.95); cols.append(lerp(k, arr("D8B184"), wet[i]))
    return mk("terrain", np.column_stack([v, z]), f, cols, smooth_=True)

TERR = terrain(); print("terrain", tris(TERR))
BVH = BVHTree.FromObject(TERR, bpy.context.evaluated_depsgraph_get())
def gz(x, y):
    h = BVH.ray_cast(Vector((x, y, 9)), Vector((0, 0, -1)))[0]; return h.z if h else 0.0

def ripples(budget):
    """Soft wind ridges that follow the dune crests, tinted from the sand below them. Added after ao() so that they stay soft."""
    V, F, C = [], [], []; used = []; me = TERR.data; cd = me.color_attributes["Col"].data; dg = bpy.context.evaluated_depsgraph_get(); spots = np.array(SPOTS)
    def ground(x, y):
        h, n, i, _ = BVH.ray_cast(Vector((x, y, 9)), Vector((0, 0, -1))); p = me.polygons[i]
        w = [1 / (1e-3 + (me.vertices[me.loops[l].vertex_index].co.xy - Vector((x, y))).length) for l in p.loop_indices]; return h.z, n.z, sum(np.array(cd[l].color_srgb[:3]) * q for l, q in zip(p.loop_indices, w)) / sum(w)
    def ridge(P, w):
        i0 = len(V); n = len(P); rows = []
        for i, (x, y) in enumerate(P):
            d = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]; d /= np.linalg.norm(d) + 1e-9; k = math.sin(math.pi * (i + 0.06) / (n - 0.88)) ** 0.8 * w; nx, ny = -d[1] * k, d[0] * k; row = []
            for s in (1, 0.1, -0.7): z, nz, c = ground(x + nx * s, y + ny * s); row.append((x + nx * s, y + ny * s, z, nz, c))
            rows.append(row)
        if min(q[3] for r_ in rows for q in r_) < 0.90: return
        for i, row in enumerate(rows):
            k = math.sin(math.pi * (i + 0.06) / (n - 0.88))
            for (x, y, z, nz, c), dz, t in zip(row, (0.004, 0.012 + 0.012 * k, 0.004), (0.87, 1.05, 1.03)): V.append((x, y, z + dz)); C.append(c * (1 + (t - 1) * k))
        for i in range(n - 1):
            for j in (0, 1): a = i0 + i * 3 + j; F.append((a, a + 1, a + 4, a + 3))
    tries = 0
    while len(used) < 40 and tries < 6000 and len(F) * 2 < budget - 160:
        tries += 1; x, y = R.uniform(-8, 8), R.uniform(-10.8, 14)
        if max(abs(x) - 5.5, abs(y) - 7.9) < 0 or any((x - a) ** 2 + (y - b) ** 2 < 1.7 ** 2 for a, b in used): continue
        if min(pool_q(np.array([x]), np.array([y]), p)[0] for p in POOLS) < 2.1 or ((spots - (x, y)) ** 2).sum(1).min() < 0.55 ** 2: continue
        _, fr, lee = field([x], [y])
        if lee[0] and fr[0] > 0.02: continue
        C0 = min(CREST, key=lambda c: ((c - (x, y)) ** 2).sum(1).min()); i = min(len(C0) - 2, max(1, ((C0 - (x, y)) ** 2).sum(1).argmin())); t = C0[i + 1] - C0[i - 1]; t /= np.linalg.norm(t); m = np.array([-t[1], t[0]])
        used.append((x, y)); rows = R.randint(4, 6); L = R.uniform(1.3, 2.2); ph = R.uniform(0, 6)
        for r in range(rows):
            l = L * math.sin(math.pi * (r + 0.9) / (rows + 0.8)); s = np.linspace(-l / 2, l / 2, max(5, int(l / 0.2))) + R.uniform(-.2, .2)
            P = np.array([np.array((x, y)) + t * q + m * ((r - rows / 2) * 0.23 + 0.07 * math.sin(q * 2.8 + ph)) for q in s])
            if (np.maximum(np.abs(P[:, 0]) - 5.2, np.abs(P[:, 1]) - 7.6) > 0).all(): ridge(P, 0.10)
    return mk("ripples", V, F, C, smooth_=True, up=True)

# ---- board ----
def board():
    pts, edges, cells = [], [], []
    def poly(P):
        i0 = len(pts); pts.extend(P); n = len(P); edges.extend((i0 + i, i0 + (i + 1) % n) for i in range(n))
    def tile(x0, y0, x1, y1, tone, g=0.017, c=0.05):
        a, b, u, v = x0 + g, y0 + g, x1 - g, y1 - g; poly([(a + c, b), (u - c, b), (u, b + c), (u, v - c), (u - c, v), (a + c, v), (a, v - c), (a, b + c)]); cells.append((x0, y0, x1, y1, g, c, tone))
    X, Y, B = 4.56, 6.96, 0.62; poly([(-X, -Y), (X, -Y), (X, Y), (-X, Y)])
    tone = lambda: R.choice([0, 0, 0, 1, 1, 2, 2, 3])
    def run(a, b, n, f):
        e = np.linspace(a, b, n + 1); [f(p, q) for p, q in zip(e, e[1:])]
    for s in (-1, 1):                                                      # border course, then a slim inlay band
        run(-X + B, X - B, 7, lambda p, q: tile(p, *sorted((s * Y, s * (Y - B)))[:1], q, sorted((s * Y, s * (Y - B)))[1], 4))
        run(-Y + B, Y - B, 11, lambda p, q: tile(sorted((s * X, s * (X - B)))[0], p, sorted((s * X, s * (X - B)))[1], q, 4))
        for t in (-1, 1): a, b = sorted((s * X, s * (X - B))); c, d = sorted((t * Y, t * (Y - B))); tile(a, c, b, d, 5)
    x1, y1 = X - B - 0.10, Y - B - 0.10; rows = 14; h = 2 * y1 / rows
    for r in range(rows):
        y = -y1 + r * h; n = 8; w = 2 * x1 / n; e = [-x1] + [-x1 + (i + (0.5 if r % 2 else 1)) * w for i in range(n if r % 2 else n - 1)] + [x1]
        for p, q in zip(e, e[1:]): tile(p, y, q, y + h, tone())
    arcs = [0.30, 0.36, 1.02, 1.08, 1.66, 1.70, 1.86, 1.95]                 # carved sun medallion
    for r in arcs: poly([(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 40, endpoint=False)])
    for i in range(16):
        a = 2 * math.pi * (i + 0.5) / 16; l = 0.94 if i % 2 else 0.74; d = 0.105; e = lambda r, o: (r * math.cos(a + o), r * math.sin(a + o)); poly([e(0.44, -0.17), e(l, 0), e(0.44, 0.17)])
        a = 2 * math.pi * i / 16; poly([e(1.16, -0.02), e(1.37, -0.13), e(1.58, 0), e(1.37, 0.13)])
    for _ in range(9):                                                      # a few hairline cracks
        x, y = R.uniform(-3.6, 3.6), R.uniform(-6, 6)
        if math.hypot(x, y) < 2.4: continue
        a = R.uniform(0, 6.3); P = [np.array((x, y))]
        for _ in range(3): a += R.uniform(-.8, .8); P.append(P[-1] + np.array((math.cos(a), math.sin(a))) * R.uniform(.14, .26))
        o = np.array((-math.sin(a), math.cos(a))) * 0.014; q = [tuple(p) for p in P]; poly(q + [tuple(P[2] + o), tuple(P[1] + o)]); cells.append((q + [tuple(P[2] + o), tuple(P[1] + o)],))
    v, f = cdt(pts, edges, lambda c: np.ones(len(c), bool)); T = [arr(h) for h in ("D8C6B3", "D4C0AC", "DBCAB8", "D6C1AE", "CDB5A0", "C8AC95")]; G = arr("BBA18E"); LINE = arr("C6AB96")
    boxes = [c for c in cells if len(c) > 1]; cracks = [c[0] for c in cells if len(c) == 1]; cols = []
    def inside(P, x, y):
        s = False
        for (a, b), (c, d) in zip(P, P[1:] + P[:1]):
            if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a: s = not s
        return s
    def tcol(x, y):
        r = math.hypot(x, y)
        if r < 1.95:
            a = math.atan2(y, x)
            if r < 0.30: return T[5]
            if any(p < r < q for p, q in ((0.30, .36), (1.02, 1.08), (1.66, 1.70), (1.86, 1.95))): return LINE
            for i in range(16):
                b = 2 * math.pi * (i + 0.5) / 16; l = 0.94 if i % 2 else 0.74; e = lambda r, o: (r * math.cos(b + o), r * math.sin(b + o))
                if inside([e(0.44, -0.17), e(l, 0), e(0.44, 0.17)], x, y): return T[5]
                b = 2 * math.pi * i / 16
                if inside([e(1.16, -0.02), e(1.37, -0.13), e(1.58, 0), e(1.37, 0.13)], x, y): return arr("BBC5B3")
            return T[2] if r < 1.02 else T[4] if r > 1.7 else T[0]
        for c in cracks:
            if inside(c, x, y): return G
        for x0, y0, x1, y1, g, c, t in boxes:
            if x0 <= x <= x1 and y0 <= y <= y1:
                dx, dy = min(x - x0, x1 - x) - g, min(y - y0, y1 - y) - g; return T[t] if dx > 0 and dy > 0 and dx + dy > c else G
        return arr("BBC5B3")
    for t in f:
        c = v[list(t)].mean(0); k = tcol(*c)
        for i in t:
            x, y = v[i]; e = min(4.5 - abs(x), 6.9 - abs(y)); n = noise.noise((x * 0.35, y * 0.35, 1.7)); m = (0.90 + 0.10 * sat(e / 0.3)) * (1 + 0.025 * n)
            cols.append(k * (m, m * (1 - 0.006 * (1 + n)), m * (1 - 0.012 * (1 + n))))
    return mk("board", np.column_stack([v, np.zeros(len(v))]), f, cols)

def rim():
    o = []
    def stone(x, y, L, along, i):
        dz = R.uniform(-0.012, 0.012); c = mix(SS_L, SS, R.uniform(0.1, 0.75)); d = R.uniform(-.8, .8)
        o.append(gradient(box((L - 0.02, 0.48, 0.36) if along else (0.48, L - 0.02, 0.36), (x, y, -0.03 + dz), c, (0, 0, d), 0.045), 0.82, 1.04))
        z = 0.145 + dz
        if i % 2: o.append(cyl(0.15, 0.10, 0.035, (x, y, z), SS_D, 4, (0, 0, 0), smooth=False)); o.append(cyl(0.085, 0.03, 0.045, (x, y, z + 0.012), TEAL, 4, smooth=False))
        else:
            for k in (-1, 1): o.append(box((0.05, 0.26, 0.05) if along else (0.26, 0.05, 0.05), (x + (k * 0.2 if along else 0), y + (0 if along else k * 0.2), z), SS_D, bevel=0))
    n = 11; L = 8.9 / n
    for s in (-1, 1):
        for i in range(n): stone(-4.45 + (i + .5) * L, s * 7.16, L, True, i)
    m = 17; L2 = 13.7 / m
    for s in (-1, 1):
        for i in range(m): stone(s * 4.76, -6.85 + (i + .5) * L2, L2, False, i)
    for sx in (-1, 1):
        for sy in (-1, 1):                                                  # corner braziers
            x, y = sx * 4.82, sy * 7.22; o += [gradient(box((0.62, 0.62, 0.5), (x, y, 0.0), SS_L, bevel=0.05), 0.8, 1.02), box((0.46, 0.46, 0.08), (x, y, 0.28), SS_D, bevel=0.025)]
            o += [lathe([(0.09, 0.31), (0.11, 0.35), (0.22, 0.43), (0.235, 0.47), (0.18, 0.47), (0.12, 0.42)], (x, y, 0), "8E5B45", 10), ball(0.15, (x, y, 0.44), "D9542B", (1, 1, .5), 1, glow=0.35)] + [cyl(q, 0, h, (x + a, y + b, 0.45), c, 6, (t, u, 0), glow=g) for a, b, q, h, t, u, c, g in ((0, .03, .10, .36, -6, 8, "F08A35", .35), (-.08, 0, .065, .24, 0, -14, "E8702E", .35), (.085, .01, .065, .22, 0, 16, "E8702E", .35), (.01, -.06, .055, .22, 8, 0, "FFC860", .5))]
    # front face: pilasters, carved panels, stairs
    o.append(gradient(box((9.9, 1.0, 1.2), (0, -6.87, -0.78), "F6C48E", bevel=0.0), 0.74, 1.0))
    for i in range(9):
        x = -4.5 + i * 9 / 8
        if abs(x) < 1.3: continue
        o.append(gradient(box((0.24, 0.16, 1.1), (x, -7.42, -0.74), "F8D2A2", bevel=0.03, taper=1.0), 0.8, 1.0)); o.append(box((0.32, 0.2, 0.09), (x, -7.43, -0.23), SS_L, bevel=0.02))
    for i, x in enumerate((-3.94, -2.81, -1.69, 1.69, 2.81, 3.94)):
        if i % 2: o += [cyl(0.2, 0.17, 0.05, (x, -7.36, -0.55), TEAL_L, 12, (90, 0, 0)), cyl(0.11, 0.07, 0.08, (x, -7.36, -0.55), SS_L, 10, (90, 0, 0))]
        else: o += [prism([(-.3, 0), (.3, 0), (.18, .16), (0, .3), (-.18, .16)], 0.07, (x, -7.38, -0.7), SS_L, bevel=0.01), box((0.62, 0.07, 0.05), (x, -7.38, -0.8), SS_L, bevel=0.012)]
    for i in range(5): o.append(gradient(box((2.0, 0.34, 0.5), (0, -7.52 - i * 0.27, -0.30 - i * 0.18), "E3C29A", bevel=0.03), 0.84, 1.03))
    for i in range(5): o.append(box((0.5, 0.35, 0.02), (0, -7.525 - i * 0.27, -0.045 - i * 0.18), CORAL, bevel=0.0))
    for s in (-1, 1): o.append(gradient(box((0.34, 1.55, 0.95), (s * 1.18, -8.1, -0.72), SS, bevel=0.04), 0.7, 1.04)); o += lion(s * 1.18, -8.3, -0.245)
    return o

def lion(x, y, z):
    """Small sphinx with a striped headcloth, a cousin of the colossus."""
    c = SS_L; at = lambda a, b, h: (x + a, y + b, z + h); g = lambda o: gradient(o, .82, 1.04)
    o = [box((.36, 1.0, .07), at(0, 0, .035), SS_D, bevel=.015), g(box((.25, .66, .22), at(0, .1, .17), c, bevel=.06, taper=.85)), g(box((.36, .27, .2), at(0, .32, .16), c, bevel=.06, taper=.8))]
    o += [box((.095, .40, .10), at(k * .1, -.28, .12), c, bevel=.03) for k in (-1, 1)] + [box((.17, .13, .22), at(0, -.21, .42), c, bevel=.04, taper=1.1), box((.24, .20, .08), at(0, -.15, .55), TEAL, bevel=.03, taper=.8), box((.255, .215, .035), at(0, -.155, .50), "D9A55C", bevel=.01)]
    for k in (-1, 1): o += [box((.075, .17, .1), at(k * (.13 + .02 * i), -.13, .45 - i * .095), (TEAL, CREAM)[(i + 1) % 2], bevel=.015) for i in range(3)]
    return o

# ---- plants ----
def fronds(n, length, width, segs, base, droop=1.0, up=0.55, cols=(PALM_D, PALM, PALM_L), seed=0, layers=1):
    r = random.Random(seed); V, F, C, S = [], [], [], []; cd, cm, cl = map(arr, cols)
    for i in range(n):
        a = 2 * math.pi * (i + r.uniform(-.22, .22)) / n; lay = i % 2 if layers > 1 else 0; L = length * r.uniform(.86, 1.08) * (0.8 if lay else 1); u = up + 0.55 * lay
        dx, dy = math.cos(a), math.sin(a); sx, sy = -dy, dx; curl = r.uniform(-.25, .25)
        def sp(t):
            q = L * (t - 0.18 * t ** 3); s = curl * L * t * t; return np.array((base[0] + dx * q + sx * s, base[1] + dy * q + sy * s, base[2] + L * (u * t - droop * t * t * 0.95)))
        P = [sp(k / segs) for k in range(segs + 1)]; tone = r.uniform(.92, 1.08)
        for side in (1, -1):
            for k in range(segs):
                t = (k + .5) / segs; w = width * math.sin(math.pi * (0.10 + 0.80 * t)) ** 0.75; o = np.array((sx, sy, -0.42)) * side; o[2] = -0.42; fw = np.array((dx, dy, -0.2)) * L / segs
                i0 = len(V); tip = P[k] + o * w + fw * 1.25; mid = P[k] + o * w * 0.55 + fw * 0.12
                V += [P[k], P[k + 1], tip, mid]; S += [t * .9, t, min(1, t + .1), t]
                c = lerp(cd, cm, min(1, t * 2)) if side < 0 else lerp(cm, cl, min(1, t * 1.5)); c = c * tone; C += [c * .93, c * .97, c * 1.1, c]
                F.append((i0, i0 + 1, i0 + 2, i0 + 3) if side < 0 else (i0, i0 + 3, i0 + 2, i0 + 1))
    return mk("fronds", V, F, C, S, up=True)

def palm(h=2.0, lean=0.5, n=9, length=1.05, segs=8, seed=0, sides=7, nuts=True):
    V, F, C = [], [], []; k = 6; pos = lambda t: np.array((lean * t ** 1.7, 0.10 * lean * math.sin(t * 3), h * t)); a0, a1 = arr(TRUNK_D), arr(TRUNK)
    for i in range(k):
        for t, r, c in ((i / k, 0.085, a0), ((i + 1) / k, 0.115, a1 * 1.12)):
            r *= 1.25 - 0.5 * t + (0.45 * (1 - t * 6) if t < 1 / 6 else 0); p = pos(t)
            for j in range(sides): a = 2 * math.pi * j / sides; V.append((p[0] + r * math.cos(a), p[1] + r * math.sin(a), p[2])); C.append(c)
    for i in range(2 * k - 1):
        for j in range(sides): a, b = i * sides + j, i * sides + (j + 1) % sides; F.append((a, b, b + sides, a + sides))
    top = pos(1.0); o = [mk("trunk", V, F, C, smooth_=True), ball(0.15, top + (0, 0, .02), PALM_D, (1, 1, .8), 1), fronds(n, length, 0.30 * length, segs, top + (0, 0, .05), seed=seed, layers=2)]
    if nuts: o += [ball(0.085, top + (.13 * math.cos(a), .13 * math.sin(a), -.06), "8A5236", detail=1) for a in (-2.4, -1.3, -.3)]
    return proto(o)

def tuft(n=9, h=0.4, cols=("4E8E45", "76B552", "B5DA74"), seed=0, spread=.12):
    r = random.Random(seed); V, F, C, S = [], [], [], []; a, b, c = map(arr, cols)
    for i in range(n):
        an = r.uniform(0, 6.28); x, y = r.uniform(-spread, spread), r.uniform(-spread, spread); l = h * r.uniform(.7, 1.15); o = np.array((math.cos(an), math.sin(an))) * l * r.uniform(.25, .7); w = .035; i0 = len(V); px, py = w, 0
        V += [(x - px, y, 0), (x + px, y, 0), (x + o[0] * .4 + px * .8, y + o[1] * .4, l * .62), (x + o[0] * .4 - px * .8, y + o[1] * .4, l * .62), (x + o[0], y + o[1], l)]; C += [a, a, b, b, c]; S += [0, 0, .4, .4, .9]; F += [(i0, i0 + 1, i0 + 2, i0 + 3), (i0 + 3, i0 + 2, i0 + 4)]
    return proto([mk("tuft", V, F, C, S, up=True)])

def ribbed(prof, ribs, col, dark, depth=.16, at=(0, 0, 0), rot=(0, 0, 0)):
    n = ribs * 2; V, F, C = [], [], []; a, b = arr(col), arr(dark)
    for r, z in prof:
        for j in range(n): q = 2 * math.pi * j / n; k = r * (1 if j % 2 == 0 else 1 - depth); V.append((k * math.cos(q), k * math.sin(q), z)); C.append((a if j % 2 == 0 else b) * (0.85 + .2 * z / prof[-1][1]))
    for i in range(len(prof) - 1):
        for j in range(n): p, q = i * n + j, i * n + (j + 1) % n; F.append((p, q, q + n, p + n))
    F.append(tuple(range((len(prof) - 1) * n, len(prof) * n))); o = mk("rib", V, F, C); o.data.transform(Matrix.Translation(at) @ Euler([math.radians(x) for x in rot]).to_matrix().to_4x4()); return o

CACT, CACT_D = "6FB36A", "3E8258"
def saguaro(h=1.1, arms=2, flowers=True):
    dome = lambda r, h: [(r * .85, 0), (r, h * .3), (r, h * .8), (r * .8, h * .93), (r * .35, h)]
    o = [ribbed(dome(.15, h), 6, CACT, CACT_D)]
    for i in range(arms):
        s = (1, -1)[i % 2]; z = h * (.38 + .14 * i); o += [tube([(s * .08, 0, z), (s * .27, 0, z + .02), (s * .32, 0, z + .12)], .078, CACT_D, 6), ribbed(dome(.095, h * .42), 6, CACT, CACT_D, at=(s * .32, 0, z + .08))]
        if flowers: o.append(ball(.05, (s * .32, 0, z + .09 + h * .42), "F58FA8", (1, 1, .7), 1))
    if flowers: o.append(ball(.07, (0, 0, h + .01), "F58FA8", (1, 1, .6), 1))
    return proto(o)
def barrel(r=.2):
    return proto([ribbed([(r * .7, 0), (r, r * .5), (r * .98, r * .95), (r * .7, r * 1.4), (r * .25, r * 1.5)], 8, "7DBB68", CACT_D), ball(r * .32, (0, 0, r * 1.5), "FF9DB0", (1, 1, .6), 1)])
def bush(seed=0):
    return proto([fronds(8, .42, .16, 4, (0, 0, .02), .9, .8, ("4A8A4E", "6FAE57", "A8D06C"), seed, 2)])

# ---- architecture and props ----
def column(h=1.6, r=.24, cap=True, broken=True, seed=0, sides=9):
    q = random.Random(seed); o = [box((r * 2.7, r * 2.7, .14), (0, 0, .07), SS_D, bevel=.03), lathe([(r * 1.25, .14), (r * 1.25, .2), (r * 1.05, .26)], col=SS_L, sides=sides)]; z = .24; n = max(2, int(h / .42)); d = (h - z) / n
    for i in range(n):
        k = 1 - .10 * i / n; o.append(gradient(lathe([(r * k * .96, z), (r * k, z + .03), (r * k * .98, z + d - .03), (r * k * .93, z + d)], (q.uniform(-.012, .012), 0, 0), mix(SS, SS_L, q.random()), sides, (0, 0, q.uniform(0, 30))), .86, 1.03)); z += d
        if i == (n - 1) // 2 and i < n - 1: o.append(lathe([(r * 1.03, z - .10), (r * 1.06, z - .08), (r * 1.06, z - .03), (r * .9, z - .015)], col=TEAL, sides=sides))
    if cap: o += [lathe([(r * .9, z), (r * 1.05, z + .06), (r * 1.5, z + .24), (r * 1.55, z + .29), (r * 1.1, z + .30)], col=SS_L, sides=sides), box((r * 2.5, r * 2.5, .12), (0, 0, z + .35), SS, bevel=.03)]
    elif broken: o += [cyl(r * .86, r * .35, .20, (.04, .02, z - .01), SS_L, 6, (0, 9, 20), smooth=False), cyl(r * .4, r * .15, .13, (-.09, -.03, z), SS_D, 5, smooth=False)]
    return proto(o)
def drums(n=3, r=.24):
    return proto([_drum(i, r) for i in range(n)])
def _drum(i, r):
    o = lathe([(r * .94, 0), (r, .04), (r, .42), (r * .94, .46)], col=(SS, SS_L)[i % 2], sides=10); return transform(o, Matrix.Translation((i * .5 + (.1 if i == 2 else 0), (.0, .03, -.09)[i % 3], r * .72)) @ Euler((0, math.radians(90), math.radians((0, 5, -14)[i % 3]))).to_matrix().to_4x4())

def blocks(seed=0, n=5, s=.3):
    q = random.Random(seed); return proto([gradient(box([s * q.uniform(.6, 1.2) for _ in range(3)], (q.uniform(-.45, .45), q.uniform(-.35, .35), q.uniform(0, .1)), mix(SS_L, SS_D, q.random() * .8), [q.uniform(-22, 22) for _ in range(2)] + [q.uniform(0, 90)], .035), .8, 1.04) for _ in range(n)])

def canopy_tent(r=.62, h=.62, c1=CREAM, c2=CORAL, sides=12, wall=.42):
    """Round pavilion; the concave striped roof is what the player sees."""
    prof = [(1.0, 0), (.72, .16), (.42, .42), (.16, .78), (.03, 1.0)]; V, F, C = [], [], []; a, b = arr(c1), arr(c2)
    for k, z in prof:
        for j in range(sides): q = 2 * math.pi * j / sides; V.append((r * k * math.cos(q), r * k * math.sin(q), wall + h * z))
    for i in range(len(prof) - 1):
        for j in range(sides): p, q = i * sides + j, i * sides + (j + 1) % sides; F.append((p, q, q + sides, p + sides)); C += [(a if j % 2 else b) * (.93 + .03 * i)] * 4
    o = [mk("roof", V, F, C), ball(.055, (0, 0, wall + h + .03), "E9C07A", detail=1), cyl(r * .80, r * .86, wall, (0, 0, 0), mix(c1, SS_D, .25), sides, smooth=False)]
    for j in range(sides):                                                  # scalloped valance
        q0, q1 = 2 * math.pi * j / sides, 2 * math.pi * (j + 1) / sides; p0, p1 = (r * math.cos(q0), r * math.sin(q0)), (r * math.cos(q1), r * math.sin(q1)); m = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        o.append(mk("val", [(*p0, wall), (*p1, wall), (*p1, wall - .07), (*m, wall - .14), (*p0, wall - .07)], [(0, 4, 3, 2, 1)], shade(c1 if j % 2 else c2, .9), [0, 0, .3, .5, .3]))
    o.append(prism([(-.15, 0), (.15, 0), (.05, wall * .95), (-.05, wall * .95)], .05, (0, -r * .86, 0), "6B4438")); return proto(o)

def stall(w=1.0, d=.7, c1=CREAM, c2=TEAL, seed=0):
    q = random.Random(seed); n = 8; m = 5; V, F, C = [], [], []; a, b = arr(c1), arr(c2); H = .72
    for i in range(n + 1):
        for j in range(m + 1): u, v = i / n, j / m; V.append(((u - .5) * w, (v - .5) * d, H + .20 * v - .09 * math.sin(math.pi * v) + .035 * math.cos(2 * math.pi * u * 2)))
    for i in range(n):
        for j in range(m): p = i * (m + 1) + j; F.append((p, p + m + 1, p + m + 2, p + 1)); C += [a if i % 2 else b] * 4
        x0, x1 = (i / n - .5) * w, ((i + 1) / n - .5) * w; z = V[i * (m + 1)][2]; z1 = V[(i + 1) * (m + 1)][2]; k = len(V); V += [(x0, -d / 2, z), (x1, -d / 2, z1), (x1, -d / 2 - .02, z1 - .09), ((x0 + x1) / 2, -d / 2 - .02, z - .15), (x0, -d / 2 - .02, z - .09)]; F.append((k, k + 4, k + 3, k + 2, k + 1)); C += [(a if i % 2 else b) * .92] * 5
    o = [mk("cloth", V, F, C)] + [cyl(.028, .024, H + .1 * (1 + s), (r_ * w * .46, s * d * .45, 0), WOOD, 5) for r_ in (-1, 1) for s in (-1, 1)]
    o += [gradient(box((w * .9, .34, .3), (0, -.42, .15), WOOD_LIGHT, bevel=.02), .8, 1.05), box((w * .96, .40, .04), (0, -.42, .32), CREAM, bevel=.01)]
    for i in range(3):
        x = (i - 1) * w * .29; o.append(cyl(.09, .13, .07, (x, -.45, .33), "A9713F", 8)); c = ("F2934C", "B9D45C", "E9705A")[(i + seed) % 3]; o += [ball(.05, (x + dx, -.45 + dy, .43), c, detail=1) for dx, dy in ((-.05, -.03), (.05, -.02), (0, .05))]
    return proto(o)

def pot(r=.14, col=TERRA, band=CREAM, sides=8):
    o = [lathe([(r * .55, 0), (r * .95, r * .6), (r, r * 1.1), (r * .7, r * 1.75), (r * .42, r * 2.0), (r * .45, r * 2.2), (r * .62, r * 2.35), (r * .45, r * 2.36), (r * .38, r * 2.1)], col=col, sides=sides)]; gradient(o[0], .8, 1.08)
    o.append(lathe([(r * 1.0, r * .95), (r * 1.035, r * 1.0), (r * 1.02, r * 1.22), (r * .96, r * 1.28)], col=band, sides=sides)); paint_where(o[0], lambda c, n: math.hypot(c.x, c.y) < r * .3, "5A3530"); return proto(o)
def rug(w=.6, d=.9, c=CORAL):
    return proto([box((w, d, .03), (0, 0, .02), c, bevel=.006), box((w * .8, d * .84, .03), (0, 0, .03), CREAM, bevel=.004), box((w * .64, d * .7, .03), (0, 0, .04), c, bevel=.004), cyl(w * .22, w * .2, .03, (0, 0, .05), TEAL, 4), box((w, .05, .02), (0, d * .52, .015), CREAM, bevel=0), box((w, .05, .02), (0, -d * .52, .015), CREAM, bevel=0)])
def crate(): return proto([box((.3, .3, .26), (0, 0, .13), WOOD_LIGHT, bevel=.02), box((.33, .06, .28), (0, -.09, .13), WOOD, bevel=.01), box((.33, .06, .28), (0, .09, .13), WOOD, bevel=.01)])

def camel():
    c, d = "DDA772", "B57C52"
    return proto([ball(.27, (0, 0, .24), c, (1.45, .85, .85), 2), ball(.17, (-.03, 0, .47), c, (1, .85, 1.1), 1), box((.34, .5, .05), (-.04, 0, .43), CORAL, bevel=.02), box((.18, .54, .05), (-.04, 0, .45), CREAM, bevel=.02), ball(.13, (-.03, 0, .58), d, (1, .85, .8), 1),
                  tube([(.30, 0, .26), (.48, 0, .28), (.56, 0, .46), (.58, 0, .62)], .095, c, 7, .75), ball(.10, (.64, 0, .66), c, (1.55, .85, .85), 1), ball(.06, (.77, 0, .63), d, (1, 1, .9), 1), ball(.035, (.56, .07, .75), d, detail=1), ball(.035, (.56, -.07, .75), d, detail=1),
                  tube([(.25, -.17, .12), (.42, -.22, .05), (.2, -.26, .05)], .055, c, 6), tube([(-.25, -.18, .12), (-.38, -.24, .05), (-.1, -.28, .05)], .06, c, 6), tube([(.25, .17, .12), (.42, .22, .05), (.2, .26, .05)], .055, c, 6), tube([(-.36, 0, .3), (-.5, .03, .14)], .03, d, 5)])

def ribs(n=6, r=.62):
    o = [tube([(-.35 + i * .3, .02, .55 * r + r * .42 * math.sin(math.pi * i / (n + 1))) for i in range(n + 2)], .06, BONE, 6)]
    for i in range(n):
        k = r * (.72 + .32 * math.sin(math.pi * (i + .7) / n)); x = i * .3 - .1
        for s in (-1, 1): o.append(tube([(x, s * .04, k * .98), (x - .02, s * k * .55, k * .95), (x - .03, s * k * .82, k * .55), (x - .02, s * k * .74, k * .1), (x, s * k * .60, -.12)], .058, BONE, 6, .6))
    return proto(o)
def skull(s=1.0):
    o = [ball(.24, (0, .1, .2), BONE, (1, 1.05, .8), 1), box((.24, .36, .17), (0, -.2, .13), BONE, bevel=.05, taper=.8), ball(.075, (-.14, -.02, .24), DARK, detail=1), ball(.075, (.14, -.02, .24), DARK, detail=1), box((.05, .07, .05), (-.05, -.36, .19), DARK, bevel=.01), box((.05, .07, .05), (.05, -.36, .19), DARK, bevel=.01)]
    for k in (-1, 1): o.append(tube([(k * .16, .14, .3), (k * .36, .18, .34), (k * .5, .05, .40), (k * .52, -.12, .5)], .065, shade(BONE, .9), 6, .25))
    return proto(o)

def obelisk(h=2.0, w=.36, broken=False, lean=0):
    o = [box((w * 2, w * 2, .18), (0, 0, .09), SS_D, bevel=.04), gradient(box((w * 1.2, w * 1.2, h), (0, 0, h / 2), SS_L, bevel=.03, taper=.66), .82, 1.02)]
    if not broken: o.append(cyl(w * .58, 0, w * .75, (0, 0, h - .01), TEAL_L, 4, (0, 0, 45), smooth=False))
    for i in range(4): z = h * (.2 + .17 * i); y = -w * .6 * (1 - .34 * z / h); o.append([box((w * .5, .04, .05), (0, y, z), SS_D, bevel=.008), cyl(w * .2, w * .16, .03, (0, y, z), TEAL, 8, (90, 0, 0)), box((.06, .04, h * .10), (0, y, z), SS_D, bevel=.008)][i % 3])
    return proto(o)

def gate():
    o = []
    for s in (-1, 1): o += [gradient(box((.62, .6, 1.7), (s * .85, 0, .8), SS, bevel=.05, taper=.86), .75, 1.03), box((.7, .68, .12), (s * .82, 0, 1.68), SS_L, bevel=.03), cyl(.16, .13, .05, (s * .85, -.28, 1.05), TEAL, 10, (90, 0, 0))]
    return proto(o + [gradient(box((1.9, .6, .3), (-.2, 0, 1.88), SS_L, (0, 0, 0), .05), .85, 1.04), box((1.5, .66, .1), (-.35, 0, 2.08), SS_D, bevel=.03), cyl(.2, .16, .07, (0, -.29, 1.88), "E9B877", 12, (90, 0, 0))])

def colossus():
    """Toppled royal head, modelled upright facing -Y and laid back by the caller."""
    nx, nz = 23, 30; V, F, C = [], [], []; g = lambda a, s: math.exp(-(a / s) ** 2); base, dark, lite = arr("CDA27D"), arr("8F5F4E"), arr("E0BE9A")
    for j in range(nz + 1):
        for i in range(nx + 1):
            u, v = 2 * i / nx - 1, 2 * j / nz - 1; jaw = 1 - .34 * max(0, -v - .1) ** 1.4; x = .66 * u * jaw; z = .92 * v; ax = abs(x)
            y = .60 * max(0, 1 - abs(u) ** 2.7) ** .5 * max(0, 1 - abs(v) ** 5) ** .45; soc = g(ax - .27, .15) * g(z - .15, .085)
            nose = max(0, min(1, (.30 - z) / .46)) * (1 if z > -.17 else max(0, 1 - (-.17 - z) / .06)); y += .23 * nose * g(x, .062 + .05 * nose) + .05 * g(ax - .105, .05) * g(z + .13, .06)
            y += .075 * g(z - .30 + .25 * (ax - .27) ** 2, .05) * (1 if .06 < ax < .5 else .35) - .11 * soc + .085 * g(ax - .27, .115) * g(z - .14, .05)
            y += .075 * g(x, .20) * (g(z + .375, .035) + 1.1 * g(z + .475, .042)) - .03 * g(x, .2) * g(z + .425, .018) + .09 * g(x, .2) * g(z + .74, .11) + .05 * g(ax - .38, .13) * g(z + .14, .14)
            V.append((x, -y, z)); liner = g(ax - .27, .17) * (g(z - .215, .022) + g(z - .075, .022)); c = lerp(base, dark, min(.85, .75 * liner + .5 * g(x, .22) * g(z + .425, .02))); C.append(lerp(c, lite, min(1, .6 * nose * g(x, .06) + .35 * g(z - .30, .05))))
    for j in range(nz):
        for i in range(nx): a = j * (nx + 1) + i; F.append((a, a + 1, a + nx + 2, a + nx + 1))
    o = [mk("face", V, F, C, smooth_=True)]; st = (SS_L, "6FA998")
    for s in (-1, 1):                                                       # inlaid eyes and painted brows
        o += [ball(1, (s * .27, -.555, .135), "5A3A3C", (.185, .05, .088), 2, (0, s * -5, s * 14)), ball(1, (s * .27, -.585, .135), "E2D3BC", (.138, .045, .048), 2, (0, s * -5, s * 14)), ball(1, (s * .262, -.612, .135), "2F8580", (.05, .035, .052), 1)]
        o.append(tube([(0, -.665, -.425), (s * .11, -.635, -.42), (s * .2, -.56, -.40)], .017, "8C5A4C", 4, .6))
        o += [tube([(s * .10, -.655, .30), (s * .26, -.655, .345), (s * .42, -.56, .31), (s * .52, -.47, .24)], .032, "6B4541", 5, .6), tube([(s * .43, -.50, .12), (s * .53, -.42, .09)], .028, "5A3A3C", 5, .6)]
    n = 20; V, F, C = [], [], []; P = [(1.0, .30), (1.05, .46), (1.0, .72), (.80, .98), (.45, 1.15), (.08, 1.2)]        # striped crown of the headcloth
    for r, z in P:
        for j in range(n): q = 2 * math.pi * j / n; V.append((.78 * r * math.cos(q), .12 + .70 * r * math.sin(q), z))
    for i in range(len(P) - 1):
        for j in range(n): a, b = i * n + j, i * n + (j + 1) % n; F.append((a, b, b + n, a + n)); C += [arr(st[j % 2])] * 4
    o += [mk("crown", V, F, C), lathe([(.80, .40), (.86, .42), (.86, .54), (.80, .56)], (0, .10, 0), "E8B983", 20)]
    transform(o[-1], Matrix.Translation((0, .1, 0)) @ Matrix.Diagonal((1, .93, 1, 1)) @ Matrix.Translation((0, -.1, 0)))
    for s in (-1, 1):
        N = 10 if s < 0 else 7                                              # the right wing has broken off
        for i in range(N):
            z1 = .52 - i * .165; z0 = z1 - .165; w = lambda z: .80 + .40 * smooth(.55, -.55, z) - .10 * smooth(-.6, -1.2, z); q = lambda z: .60 - .30 * smooth(-.35, -1.0, z)
            o.append(prism([(s * q(z0), z0), (s * w(z0), z0), (s * w(z1), z1), (s * q(z1), z1)][::s], .34 + .03 * (i % 2), (0, .06, 0), st[i % 2], bevel=.012))
        o.append(ball(.13, (s * .70, -.12, .12), SS, (.5, .8, 1.3), 1))
    o += [tube([(0, -.62, .42), (0, -.76, .52), (0, -.72, .68), (0, -.80, .78)], .065, "E8B983", 6, .8), ball(.09, (0, -.83, .80), "E8B983", (1.3, .8, 1), 1), gradient(box((.22, .2, .42), (0, -.42, -1.08), "7DB9A8", bevel=.04, taper=1.2), .8, 1)]
    return proto(o)

def hand():
    """Giant stone hand reaching out of the sand, palm toward the player."""
    c = "CDA27D"; o = [gradient(box((.62, .30, .72), (0, 0, .42), c, bevel=.09, taper=1.12), .8, 1.02), lathe([(.27, -.35), (.25, .1), (.29, .16)], col=c, sides=9), lathe([(.31, -.12), (.33, -.08), (.33, .02), (.29, .05)], col=TEAL_L, sides=9)]
    for i, (l, a) in enumerate(((.50, -9), (.60, -3), (.56, 3), (.24, 10))):
        x = -.255 + i * .17; t = math.radians(a); o.append(tube([(x, 0, .72), (x + math.sin(t) * l * .5, -.03, .76 + l * .5), (x + math.sin(t) * l, -.16, .76 + l * .92)], .082, c, 7, .86))
        if i < 3: o.append(ball(.072, (x + math.sin(t) * l, -.17, .77 + l * .93), c, detail=1))
    return proto(o + [tube([(.28, -.02, .25), (.47, -.10, .45), (.50, -.2, .68)], .095, c, 7, .85), ball(.08, (.50, -.21, .69), c, detail=1)])

def feet():
    o = [gradient(box((1.9, 1.5, .55), (0, 0, .2), SS, bevel=.06, taper=.94), .75, 1.03), box((1.3, .05, .16), (0, -.73, .25), SS_D, bevel=.01)]
    for s in (-1, 1):
        o += [box((.42, .95, .26), (s * .36, -.08, .58), SS_L, bevel=.08, taper=.9), lathe([(.24, .55), (.21, .8), (.25, 1.15 + .3 * (s > 0)), (.16, 1.25 + .3 * (s > 0))], (s * .36, .2, 0), SS, 9)]
        o += [ball(.07, (s * .36 + (k - 1.5) * .1, -.56, .54), SS_L, detail=1) for k in range(4)]
    return proto(o)

def lily():
    a = [math.radians(20 + 32 * i) for i in range(11)]; return proto([mk("pad", [(0, 0, .02)] + [(.17 * math.cos(q), .17 * math.sin(q), .025) for q in a], [(0, i, i + 1) for i in range(1, 11)], "6FB65B", up=True)])
def lotus():
    return proto([ball(.045, (0, 0, .07), "FFE9A8", detail=1)] + [prism([(-.035, 0), (.035, 0), (.05, .08), (0, .16), (-.05, .08)], .02, (.05 * math.cos(q), .05 * math.sin(q), .03), "FFB3C6", (35, 0, math.degrees(q) + 90)) for q in np.linspace(0, 5.5, 7)])

def mesa(seed=0, r=1.0, h=1.6, layers=5, sides=10, taper=.55, cols=("C98A66", "D9AA82", "B87456", "DEB68E", "CC906C")):
    """Layered sandstone rock with offset strata and a pale sunlit cap."""
    q = random.Random(seed); prof = [q.uniform(.70, 1.0) for _ in range(sides)]; ex = q.uniform(.72, .9); o = []; z = 0
    for i in range(layers):
        t = i / layers; d = h / layers * q.uniform(.8, 1.2); k = r * (1 - (1 - taper) * t ** 1.1) * (1 if i % 2 == 0 else .92); V, F, C = [], [], []; c = arr(cols[i % len(cols)]); top = arr("E4C099")
        ring_ = [(k * p * q.uniform(.95, 1.04) * math.cos(2 * math.pi * j / sides + .2), ex * k * p * q.uniform(.95, 1.04) * math.sin(2 * math.pi * j / sides + .2)) for j, p in enumerate(prof)]
        for s, e, cc in ((.97, 0, c * .82), (1.0, d * .7, c * 1.03), (.90, d, top)):
            V += [(x * s, y * s, z + e) for x, y in ring_]; C += [cc] * sides
        for a in range(2):
            for j in range(sides): m, n = a * sides + j, a * sides + (j + 1) % sides; F.append((m, n, n + sides, m + sides))
        F.append(tuple(range(2 * sides, 3 * sides))); o.append(mk("strata", V, F, C)); z += d * .985
    return o

def mound(r=1.0, h=.16, seed=0):
    q = random.Random(seed); n = 20; w = [q.uniform(.9, 1.0) for _ in range(n)]; V = [(r * w[j] * k * math.cos(2 * math.pi * j / n), r * w[j] * k * math.sin(2 * math.pi * j / n), z) for k, z in ((1, 0), (.86, h * .35), (.62, h * .85)) for j in range(n)] + [(0, 0, h)]
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(2) for j in range(n)] + [(2 * n + j, 2 * n + (j + 1) % n, 3 * n) for j in range(n)]; return mk("mound", V, F, [arr("C8AC94")] * n + [arr("D6AE88")] * n + [arr("E0BA90")] * (n + 1), smooth_=True)

def back_blades(ob):
    """Grass blades are single faces, and the engine spins obstacles to any heading, so theirs need a back. Run after ao(), or the pairs shade each other."""
    bm = bmesh.new(); bm.from_mesh(ob.data); uv = bm.loops.layers.uv["Data"]; d = bmesh.ops.duplicate(bm, geom=[f for f in bm.faces if any(l[uv].uv.x > .3 for l in f.loops)])
    bmesh.ops.reverse_faces(bm, faces=[g for g in d["geom"] if isinstance(g, bmesh.types.BMFace)]); bm.to_mesh(ob.data); bm.free(); return ob

def moved(p, x, y, z=0, rot=0, s=1.0, tilt=(0, 0)):
    o = copy(p, Matrix.Translation((x, y, z)) @ Euler((math.radians(tilt[0]), math.radians(tilt[1]), math.radians(rot))).to_matrix().to_4x4() @ Matrix.Scale(s, 4));
    if "proto" in o: del o["proto"]
    return o

def rocks():
    out = []
    a = [mound(seed=1)] + [transform(o, Matrix.Translation((-.08, .12, .04))) for o in mesa(3, .80, 1.72, 5, 10, .55)] + [transform(o, Matrix.Translation((.46, -.40, .03))) for o in mesa(5, .36, .72, 3, 8, .75)]
    out.append(join(a + [moved(BARREL, -.52, -.60, .06, 0, .8), moved(BUSH, .05, -.74, .04, 20, .8)], "Rock_A"))
    c1, c2, c3 = column(1.62, .25, False, True, 3, 9), column(.92, .25, False, True, 4, 9), _drum(1, .22)
    b = [mound(seed=2), gradient(box((1.18, 1.12, .2), (0, .06, .14), SS, (0, 0, 7), .04), .8, 1.03), moved(c1, -.26, .24, .22), moved(c2, .34, .10, .22, 30), transform(c3, Matrix.Translation((-.62, -.44, -.0))), gradient(box((.3, .26, .24), (.40, -.55, .15), SS_L, (8, 12, 30), .04), .8, 1.03), moved(POT, .02, -.66, .08, 0, .8)]
    for t in (c1, c2): bpy.data.objects.remove(t)
    out.append(join(b, "Rock_B"))
    ob = obelisk(1.5, .34, False); l = lion(0, 0, 0); l = join(l, "l"); c = [mound(seed=3), gradient(box((1.05, 1.0, .22), (0, .1, .14), SS_D, (0, 0, 0), .04), .8, 1.04), gradient(box((.8, .74, .2), (0, .16, .33), SS, bevel=.04), .85, 1.04), moved(ob, 0, .3, .38, 0, .86), moved(l, 0, -.42, .16, 0, .95), moved(BARREL, -.66, -.42, .06, 0, .65), moved(T1, .62, -.45, .08, 0, .9)]
    bpy.data.objects.remove(ob); bpy.data.objects.remove(l); out.append(join(c, "Rock_C"))
    for i, o in enumerate(out):
        co = np.array([v.co for v in o.data.vertices]); k = 1 / np.hypot(co[:, 0], co[:, 1]).max(); transform(o, Matrix.Diagonal((k, k, min(1, 1.96 / co[:, 2].max()), 1))); ao(o, .5, .5, 8 if DRAFT else 32); strip(o, lambda c, n: n.z < -.7 or c.z < 0); back_blades(o) if i == 2 else None; o["keep"] = 1; print(o.name, tris(o), "h=%.2f" % o.dimensions.z)
    return out

def water():
    o = []
    for p in POOLS:
        a = np.linspace(0, 2 * np.pi, 40, endpoint=False); x, y = p[0] + p[2] * np.cos(a), p[1] + p[3] * np.sin(a); q = pool_q(x, y, p); V, C = [], []; K = [1.07, .985, .93, .84, .66, .42, .2]; W = [arr(h) for h in ("DCEBDD", "CFE6DA", "8FD9C6", "5CCBB9", "35B3AB", "219CA0", "1B8E98")]
        for k, c in zip(K, W): V += [(p[0] + (u - p[0]) * k / r, p[1] + (v - p[1]) * k / r, p[4]) for u, v, r in zip(x, y, q)]; C += [c] * 40
        V.append((p[0], p[1], p[4])); C.append(W[-1]); n = 40
        F = [((i + 1) * n + j, i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n) for i in range(len(K) - 1) for j in range(n)] + [((len(K) - 1) * n + j, (len(K) - 1) * n + (j + 1) % n, len(V) - 1) for j in range(n)]
        o.append(mk("w", V, F, C, smooth_=True))
    w = join(o, "Water"); w["keep"] = 1; return w

# ---- composition ----
PA, PB, PC, PF = palm(2.1, .55, 9, 1.15, 6, 1, 6), palm(1.6, -.45, 9, 1.0, 6, 2, 6), palm(1.1, .3, 7, .85, 6, 3, 6, False), palm(1.8, .5, 7, 1.2, 4, 4, 5, False)
T1, T2, REED = tuft(9, .36, seed=1), tuft(7, .26, seed=2), tuft(12, .62, ("3F7F4C", "6AA957", "C9DB80"), 3, .16)
SA, SB, BARREL, BUSH, BUSH2 = saguaro(1.15, 2), saguaro(.75, 1), barrel(), bush(1), bush(2)
CA, CB, CC, DR = column(2.0, .27, True, seed=1), column(1.35, .27, False, True, 2), column(.8, .27, False, True, 5), drums(3, .26)
BL1, BL2, BL3 = blocks(1), blocks(2, 4, .38), blocks(3, 3, .22)
TA, TB, TC = canopy_tent(), canopy_tent(.5, .5, CREAM, "58AE9C"), canopy_tent(.85, .8, CREAM, TERRA, 14, .5)
ST1, ST2 = stall(1.05, .72, CREAM, "58AE9C", 1), stall(.95, .7, CREAM, CORAL, 2)
POT, POT2, POT3 = pot(), pot(.18, "D98A62", TEAL), pot(.11, "F0D9B8", TERRA)
RUG, RUG2, CRATE, CAMEL, RIBS, SKULL = rug(), rug(.5, .8, "58AE9C"), crate(), camel(), ribs(), skull()
HEAD, HAND, FEET, OB, GATE, LILY, LOTUS = colossus(), hand(), feet(), obelisk(), gate(), lily(), lotus()
MES = [proto(mesa(s, 1, h, l, n, t)) for s, h, l, n, t in ((21, 1.0, 4, 9, .66), (22, .6, 2, 8, .8), (23, 1.7, 4, 9, .6))]

def scene():
    # oasis: the turquoise heart behind the board
    for a in ((PA, -5.0, 11.0, 200, 1.05), (PB, -4.55, 11.75, 20, 1.0), (PC, -5.3, 10.1, 160, 1.0), (PA, -1.0, 11.9, 40, .95), (PC, -.75, 11.1, -30, .95), (PB, -3.0, 12.35, 95, 1.05), (PC, -4.7, 8.75, 190, .9)): put(*a)
    for x, y in ((-4.9, 9.6), (-4.4, 8.95), (-1.1, 9.5), (-.7, 10.3), (-3.6, 12.0), (-1.9, 12.0), (-5.1, 10.5)): put(REED, x, y, R.uniform(0, 360), R.uniform(.8, 1.1))
    for x, y in ((-3.6, 8.5), (-2.6, 8.45), (-1.6, 8.8), (-5.3, 9.3), (-.5, 9.9), (-1.3, 11.6), (-4.2, 11.9), (-2.3, 12.3), (-5.6, 11.2)): put(R.choice((T1, BUSH, BUSH2)), x, y, R.uniform(0, 360), R.uniform(.8, 1.25))
    for x, y, s in ((-3.9, 10.6, 1.1), (-3.6, 10.95, .8), (-2.0, 9.7, 1.0), (-1.75, 10.0, .75), (-3.5, 9.5, .9)): put(LILY, x, y, R.uniform(0, 360), s, POOLS[0][4] + .02)
    put(LOTUS, -3.88, 10.62, 0, 1.2, POOLS[0][4] + .04); put(LOTUS, -1.98, 9.72, 0, 1.1, POOLS[0][4] + .04)
    # fallen colossus
    put(HEAD, 3.3, 9.9, -14, 1.12, gz(3.3, 9.9) + .42, (-52, 5)); put(HAND, 1.45, 8.75, 16, .95, sink=.10, tilt=(-38, 4))
    put(CB, 5.6, 11.2, 10, 1, tilt=(4, 7), sink=.1); put(BL2, 4.75, 9.4, 30, .8); put(BL1, 5.3, 8.5, 0, .7); put(DR, 1.5, 12.2, 25, 1, sink=.12); put(CC, 4.6, 12.0, 0, 1.0, sink=.1); put(BUSH, 2.05, 9.75, 0, .9); put(BUSH2, 4.45, 8.35, 0, .7); put(SB, 6.1, 9.9, 10, .9)
    # market (front left)
    put(TA, -3.65, -8.55, 15, 1.0); put(ST1, -2.35, -8.62, 4, .92); put(TB, -4.75, -8.75, 0, 1.0); put(RUG, -2.75, -9.45, 78, .8); put(POT2, -3.05, -8.0, 0, .85); put(POT, -2.85, -7.82, 0, .8); put(POT3, -3.22, -9.15, 0, 1); put(CRATE, -1.68, -8.35, 20, .8); put(POT3, -1.65, -8.75, 0, .9); put(CAMEL, -4.15, -9.75, 12, .85)
    # little spring, bones and cacti (front right)
    for x, y, s in ((1.75, -8.55, .75), (3.75, -8.45, .85), (3.45, -8.15, .7), (3.85, -9.2, .7)): put(REED, x, y, R.uniform(0, 360), s)
    for x, y in ((2.2, -8.1), (2.9, -8.05), (1.6, -9.2), (3.6, -9.6), (2.5, -9.85)): put(R.choice((BUSH, T1, BUSH2)), x, y, R.uniform(0, 360), .8)
    put(LILY, 3.05, -9.05, 40, .85, POOLS[1][4] + .02); put(LILY, 2.4, -8.8, 200, .7, POOLS[1][4] + .02); put(LOTUS, 3.05, -9.05, 0, 1, POOLS[1][4] + .04)
    put(BARREL, 4.35, -8.3, 0, .9); put(BARREL, 4.62, -8.55, 0, .65); put(SKULL, 1.45, -9.75, 25, .75); put(CC, 4.75, -9.2, 20, .75, sink=.15, tilt=(5, -8))
    # left flank: camp and camels, then palms
    put(TC, -6.75, -2.2, 0, 1.0); put(ST2, -6.0, -3.75, 62, .95); put(TB, -7.35, -4.0, 0, 1.1); put(CAMEL, -6.05, -.75, -70, .85); put(CAMEL, -7.2, -.3, 200, .9); put(RUG2, -5.85, -2.4, 10, .9); put(POT2, -5.55, -3.0, 0, .9); put(POT, -5.5, -1.75, 0, .9); put(POT3, -5.72, -1.55, 0, 1); put(CRATE, -5.6, -4.65, 10, .9)
    for a in ((PA, -6.5, 4.0, 170, .95), (PC, -5.95, 4.7, 200, .85), (PB, -7.2, 4.9, 0, .95), (PB, -6.3, -6.0, 10, .9), (PC, -5.9, -5.5, 180, .75)): put(*a)
    for x, y in ((-5.7, 3.7), (-6.2, 5.3), (-5.6, -6.1), (-6.8, 3.3)): put(BUSH, x, y, R.uniform(0, 360), 1)
    put(BL1, -5.75, 1.6, 0, .75); put(CC, -6.2, 2.1, 0, .9, sink=.12); put(SA, -5.8, .7, 15, .8); put(BARREL, -5.55, .35, 0, .8); put(BL3, -5.6, 6.6, 0, 1); put(SB, -6.3, 6.9, 0, 1)
    # right flank: ruined colonnade, giant ribcage
    for y, c, t, k in ((5.9, CA, (0, 3), 0), (4.6, CA, (2, 5), .1), (3.3, CB, (-3, 6), .1), (2.0, CC, (0, 0), .1)): put(c, 5.85, y, 0, .92, tilt=t, sink=k)
    put(DR, 5.7, 1.05, -62, .95, sink=.12); put(BL2, 6.6, 2.7, 0, .9); put(BL3, 5.6, 2.7, 0, 1); put(OB, 7.1, 6.6, 0, 1.0, tilt=(0, 6), sink=.1); put(T2, 5.5, 5.2, 0, 1)
    put(RIBS, 5.95, -3.9, 78, .95, sink=.1); put(SKULL, 5.75, -4.95, 12, .95); put(SA, 6.7, -5.6, 25, 1.0); put(SB, 6.1, -6.3, 0, .9); put(BARREL, 5.7, -6.0, 0, 1); put(SA, 6.5, -.7, -15, .95); put(BARREL, 6.1, -.35, 0, 1.1); put(BARREL, 5.85, -.65, 0, .75); put(BL3, 5.7, .1, 0, .9)
    # tablet wings
    for a in ((PF, -10.9, .6, 180, 1.1), (PF, -8.1, 1.0, 20, .95), (PF, -10.6, -3.9, 200, 1.0), (PF, -7.9, -3.0, -20, .8), (PF, -9.6, 1.4, 90, .9), (PF, 8.1, 10.9, 160, .95), (PF, 10.7, 10.8, 20, 1.05), (PF, 9.9, 11.4, 80, .9), (PF, 11.0, 8.8, -20, .85), (PF, -9.2, 12.4, 100, 1.1), (PF, -8.4, 12.9, 30, .9)): put(*a)
    for x, y in ((-8.0, -.2), (-10.8, -.7), (-9.0, .7), (-10.4, -3.0), (8.2, 9.0), (10.6, 10.0), (9.2, 8.6)): put(BUSH, x, y, R.uniform(0, 360), 1.3);
    for x, y in ((-7.8, -1.6), (-10.9, -1.8), (8.0, 10.0), (9.9, 8.5)): put(REED, x, y, 0, 1)
    put(GATE, -9.2, 6.6, 18, 1.2, sink=.15); put(CB, -7.6, 7.3, 0, 1, sink=.1); put(CC, -10.9, 5.6, 0, 1, sink=.1); put(DR, -9.0, 5.0, 20, 1.1, sink=.1); put(BL2, -8.1, 5.9, 0, 1)
    put(FEET, 9.3, 3.6, -14, 1.2, sink=.12); put(BL2, 8.1, 2.4, 0, 1.2); put(BL1, 10.6, 2.6, 0, 1.2); put(DR, 9.0, 1.4, 160, 1.2, sink=.15)
    put(TC, 9.4, -4.4, 0, 1.1); put(TA, 8.3, -5.7, 0, 1.1); put(TB, 10.5, -5.5, 0, 1.2); put(CAMEL, 8.3, -3.3, 160, 1); put(CRATE, 9.3, -5.8, 20, 1); put(RUG, 9.3, -6.2, 0, 1); put(PF, 10.6, -3.2, 20, 1); put(PF, 11.7, -5.5, 20, .9)
    put(TB, -8.6, -7.0, 0, 1.2); put(CAMEL, -9.4, -7.7, 30, 1); put(SA, -10.4, -6.6, 0, 1.2); put(SA, 9.4, -9.2, 0, 1.1); put(SKULL, -7.8, -8.9, -30, 1.2)
    for x, y, m, s, r in ((8.7, -1.0, 0, .9, 20), (9.6, -.7, 1, .8, 0), (-7.7, 9.6, 0, .85, 40), (-8.4, 10.1, 1, .8, 10), (12.4, 7.0, 2, 1.4, 0), (-13.0, 9, 2, 1.5, 30), (-12.8, -5.8, 2, 1.1, 0), (13, -8.4, 1, .9, 90), (6.5, 13.9, 1, .9, 0), (-6.9, 14.4, 0, 1.0, 0), (-11, 17, 2, 2.4, 0), (10, 17.5, 2, 2.2, 50), (-7.6, -11.5, 1, 1, 0), (7.0, -10.6, 0, .8, 0), (2.4, 13.6, 1, .6, 0), (-7.6, 6.0, 1, .5, 0)): put(MES[m], x, y, r, s, sink=.12)

def strip(ob, test):
    """Deletes the faces for which test(centre, normal) is true; run after ao()."""
    bm = bmesh.new(); bm.from_mesh(ob.data); dead = [f for f in bm.faces if test(f.calc_center_median(), f.normal)]
    bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(ob.data); bm.free(); return ob

CAM, SUN = Vector((0, .6 - 34.87 * math.cos(math.radians(63)), 34.87 * math.sin(math.radians(63)))), Vector((.379, -.485, .788))
def hidden(c, n):
    """Neither the fixed game camera (with a margin for shake and zoom) nor the sun can see it, or it is buried in the sand."""
    if n.length < .5: return True
    return ((CAM - c).normalized().dot(n) < -.14 and SUN.dot(n) < 0) or (max(abs(c.x) - 5.2, abs(c.y) - 9.4) > 0 and c.z < gz(c.x, c.y) - .09)

def build():
    scene(); rm = flat(rim()); print(sorted(((v, k) for k, v in TALLY.items()), reverse=True)); print("rim", sum(map(tris, rm)))
    terr = copy(TERR); near = join([terr, *rm, *NEAR], "near"); far = join(FAR, "far")
    print("near", tris(near), "far", tris(far)); ao(near, .5, .5, 6 if DRAFT else 18, ground=False); ao(far, .5, .6, 4 if DRAFT else 8, ground=False)
    for o in (near, far): k = tris(o); strip(o, hidden); print("stripped", k, "->", tris(o))
    bd = board(); rp = ripples(44900 - tris(bd) - tris(near) - tris(far)); print("board", tris(bd), "ripples", tris(rp)); g = join([bd, near, far, rp], "Ground"); g["keep"] = 1; return g

def stand_ins():
    """Finished towers when they exist, otherwise simple coloured stand-ins."""
    out = []; spots = [(-2.7, 4.9, "blue"), (2.5, 5.2, "gold"), (-3.1, 1.2, "gold"), (0, 2.7, "neutral"), (3.1, .4, "red"), (-1.7, -2.2, "neutral"), (1.9, -3.1, "gold"), (-2.8, -5.4, "blue"), (2.9, -5.7, "purple")]
    files = sorted(glob.glob(os.path.join(MODELS, "Towers", "*.fbx")))
    if files:
        R.shuffle(files)
    for i, (x, y, t) in enumerate(spots):
        made = []
        if files:
            before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=files[i % len(files)])
            for o in set(bpy.data.objects) - before:
                if o.type == "MESH" and o.data.color_attributes.get("Col"): o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix(); made.append(o)
        else:
            k = 1 + i % 3; h = .5 + .3 * k; made = [join([plinth(k), gradient(lathe([(.50, .13), (.42, .2), (.38, h), (.48, h + .12), (.48, h + .2)], col=STONE), .78, 1.05), cone_roof(.5, .6, (0, 0, h + .2)), door((0, -.44, .13))], "stand")]; ao(made[0])
        out += [(o, t, (x, y)) for o in made]
    return out

args = [a for a in sys.argv[1:] if not a.startswith("--")] or ["game"]
if REUSE:
    bpy.ops.wm.open_mainfile(filepath=CACHE); G, W, *RK = (bpy.data.objects[n] for n in ("Ground", "Water", "Rock_A", "Rock_B", "Rock_C"))
else:
    G = build(); W = water(); RK = rocks()
    for o in list(bpy.data.objects):
        if "keep" not in o: bpy.data.objects.remove(o)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=CACHE)
def check():
    """Counts surfaces that the game camera would see from behind (Unity culls them)."""
    d = Vector((0, math.cos(math.radians(63)), -math.sin(math.radians(63)))); t = BVHTree.FromObject(G, bpy.context.evaluated_depsgraph_get()); bad = {}; n = 0
    for i in range(420):
        for j in range(620):
            p = Vector((-13 + 26 * i / 420, -12 + 26 * j / 620, 0)); h = t.ray_cast(p - d * 12, d); n += 1
            if h[0] and h[1].dot(d) > 0.02: k = "%02X%02X%02X" % tuple(int(255 * max(0, min(1, c))) for c in G.data.color_attributes["Col"].data[G.data.polygons[h[2]].loop_start].color_srgb[:3]); bad.setdefault((round(h[0].x), round(h[0].y)), []).append(k)
    print("BACKFACES %d of %d" % (sum(map(len, bad.values())), n), sorted(((len(v), k, v[0]) for k, v in bad.items()), reverse=True)[:14])
if "check" in sys.argv: check()
print("GROUND", tris(G), "WATER", tris(W))
if not (DRAFT or REUSE or "--no-export" in sys.argv): export([G, W, *RK], "Env/DuneReach")
ALL = [(G, "neutral", None), (W, "neutral", None)]; D = "dunereach/"; close = lambda n, look, span, size=(900, 900), s=32, extra=[]: preview(ALL + extra, D + n, span=span, look=look, size=tuple(int(k * (.6 if DRAFT else 1)) for k in size), ground=None, samples=10 if DRAFT else s)
RP = [(RK[0], "neutral", (-1.2, -.6)), (RK[1], "neutral", (1.2, 3.4)), (RK[2], "neutral", (.3, -5.6))]
if "game" in args: close("game", (0, .6, 0), 20, (828, 1792))
if "towers" in args: close("game_towers", (0, .6, 0), 20, (828, 1792), extra=stand_ins() + RP)
if "tablet" in args: close("tablet", (0, .6, 0), 20, (1792, 1344))
if "wide" in args: close("wide", (0, .6, 0), 24, (1000, 1792))
if "far" in args: close("far", (0, 3, 0), 46, (1200, 1400))
if "oasis" in args: close("oasis", (-2.9, 10.2, 0), 6.5)
if "statue" in args: close("statue", (3.6, 9.8, 0), 5.5)
if "front" in args: close("front", (0, -8.2, 0), 4.6, (1600, 760))
if "left" in args: close("left", (-7, -1.5, 0), 9)
if "right" in args: close("right", (7, .5, 0), 13, (800, 1300))
if "rocks" in args: preview([(o, "neutral", ((i - 1) * 2.3, 0)) for i, o in enumerate(RK)], D + "rocks", span=4, look=(0, 0, .6), size=(1300, 720), ground="F3E4D8", samples=32)
