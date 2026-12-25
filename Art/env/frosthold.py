"""Frosthold: a cosy frozen north. Exports Models/Env/Frosthold.fbx (Ground, Water, Rock_A, Rock_B, Rock_C).

Usage: Art/kfrun Art/env/frosthold.py [game] [tablet] [close] [rocks] [noexport]     (no shot names = export only)
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
import glob
from mathutils import noise
reset()
R = random.Random(7)

# ---- palette -------------------------------------------------------------------------------------------------------
SNOW, SNOW_HI, SNOW_LO, SNOW_DEEP = "BCCEEA", "D6E1F1", "95B2DF", "7A9CD2"
BOARD, BOARD_HI, BOARD_LO, GROUT = "9DBCDA", "A8C5E0", "94B4D5", "9AB9D8"
RIM, RIM_HI, RIM_LO = "7388B4", "8DA2C9", "566A98"
CRAG, CRAG_HI, CRAG_LO = "6F85B5", "8C9FC8", "4C5F90"
PINE, PINE_HI, PINE_LO = "2C7A73", "43988A", "1B5058"
ICE, ICE_HI, ICE_LO, WATER = "8CCFE2", "BFE6EE", "62B1CF", "1F6E93"
CRYSTAL, CRYSTAL_HI, CRYSTAL_LO = "5CD0E6", "C4F6FB", "3292BC"
WARM = "FFC98A"

# ---- small mesh kit (per-vertex paint) -------------------------------------------------------------------------------

def mesh(verts, faces, cols, name="m", glow=None, sway=None, smooth=True, sharp=45):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if smooth:
        for p in me.polygons: p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(sharp))
    a = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER"); uv = me.uv_layers.new(name="Data")
    pal = [rgb(c) if isinstance(c, str) else c for c in cols]
    for l in me.loops:
        i = l.vertex_index; a.data[l.index].color_srgb = (*pal[i], 0.0)
        uv.data[l.index].uv = (sway[i] if sway else 0, glow[i] if glow else 0)
    me.color_attributes.active_color = a
    return ob

def rings(rs, cols, cap=True, glow=None, sway=None, smooth=True, sharp=45, tip=False):
    """Lofts equally long closed point rings, bottom to top; one colour (and glow, sway) per ring."""
    n = len(rs[0]); v = [p for r in rs for p in r]; f = []; c = [cols[i] for i in range(len(rs)) for _ in range(n)]
    for i in range(len(rs) - 1):
        for k in range(n): f.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    if tip:                                                                                        # the last ring collapses into one apex
        t = (len(rs) - 2) * n; f = f[:-n] + [(t + k, t + (k + 1) % n, t + n) for k in range(n)]; v = v[:t + n + 1]
        c = c[:t + n + 1]
    elif cap: f.append(tuple(range((len(rs) - 1) * n, len(rs) * n)))
    ex = lambda q: [q[i] for i in range(len(rs)) for _ in range(n)] if q else None
    return mesh(v, f, c, glow=ex(glow), sway=ex(sway), smooth=smooth, sharp=sharp)

def circle(n, r, z, at=(0, 0), wob=None, zwob=None, start=0.0):
    o = []
    for k in range(n):
        a = start + 2 * math.pi * k / n; q = r * (wob[k] if wob else 1)
        o.append((at[0] + q * math.cos(a), at[1] + q * math.sin(a), z + (zwob[k] if zwob else 0)))
    return o

def ss(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def cmix(a, b, t):
    a = rgb(a) if isinstance(a, str) else a; b = rgb(b) if isinstance(b, str) else b; t = max(0, min(1, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))
def ns(x, y, f=1.0, s=0.0): return noise.noise(Vector((x * f + 13.7 + s, y * f - 4.1 + s, 0.37 + s)))
def place(ob, x, y, z, s=1.0, rot=0.0):
    return transform(ob, Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Scale(s, 4))

# ---- terrain ---------------------------------------------------------------------------------------------------------
FRONT = -0.80
LAKES = [(1.55, 9.25, 2.75, 1.35, -0.42), (2.45, -8.45, 1.75, 0.80, FRONT - 0.12), (10.4, 2.0, 3.7, 5.0, -0.62)]
CABINS = [(-3.45, 8.95, -0.18, 1.18, 14), (-6.5, 10.1, 0.05, 1.0, 34), (-2.65, -8.08, FRONT, 0.80, 8), (-9.6, 0.4, -0.2, 1.25, 28), (8.0, 9.2, 0.0, 1.1, -24)]
LIGHTS = [(c[0] + math.sin(math.radians(c[4])) * 1.0 * c[3], c[1] - math.cos(math.radians(c[4])) * 1.0 * c[3], 1.25 * c[3]) for c in CABINS]
PATHS = [[(0, -7.4), (0, -8.3), (-0.9, -8.95), (-2.4, -9.2)], [(0, -8.3), (0.7, -8.7)], [(-3.2, 7.9), (-1.9, 7.85), (-1.1, 8.6)], [(-3.2, 7.9), (-4.8, 8.3), (-6.2, 9.2)], [(-9.0, -0.9), (-7.4, -2.6), (-7.2, -5.5), (-5.0, -9.2), (-2.4, -9.2)]]

def lake_d(l, x, y):
    a = math.atan2(y - l[1], x - l[0]); w = 1 + 0.07 * math.sin(3 * a + l[0]) + 0.05 * math.sin(5 * a + 1)
    return math.hypot((x - l[0]) / l[2], (y - l[1]) / l[3]) / w

def path_d(x, y):
    best = 9
    for p in PATHS:
        for (ax, ay), (bx, by) in zip(p, p[1:]):
            dx, dy = bx - ax, by - ay; t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
            best = min(best, math.hypot(x - ax - dx * t, y - ay - dy * t))
    return best

def cliff(x): return 11.05 + 0.35 * math.sin(x * 0.9) + 0.5 * ss(3.0, 7.0, x)

def height(x, y):
    h = lerp(-0.28, FRONT, ss(-5.8, -7.3, y)); h = lerp(h, -0.16, ss(6.0, 8.0, y))
    out = max(abs(x) - 5, abs(y) - 7.4, 0)
    h += (ns(x, y, 0.42) * 0.42 + ns(x, y, 1.05, 5) * 0.16) * (0.45 + 0.55 * ss(0, 3.5, out))
    h += ss(8, 15, abs(x)) * 1.1 * ss(-9, -3, y)
    h += 1.65 * ss(cliff(x), cliff(x) + 0.55, y) * ss(-1.6, -0.4, x) * (1 - 0.35 * ss(8, 14, x))      # waterfall plateau
    h += 1.3 * ss(10.6, 14.5, y) * (1 - ss(-1.6, 0.0, x)) + 0.9 * ss(14, 22, y)
    e = max(abs(x) - 5, abs(y) - 7.4)
    if e > 0 and y > -7.3: h += math.exp(-e / 0.45) * 0.20 * max(0, 0.4 + ns(x, y, 0.8, 9))       # drift against the rim
    for l in LAKES:
        d = lake_d(l, x, y)
        if d < 1.9:
            h = lerp(h, l[4] + 0.17, 1 - ss(1.1, 1.75, d)) if y < cliff(x) else h
            h = lerp(h, l[4] - 0.35, 1 - ss(0.86, 1.06, d))
    for c in CABINS:
        h = lerp(h, c[2], 1 - ss(0.9 * c[3], 1.7 * c[3], math.hypot(x - c[0], y - c[1])))
    h -= 0.05 * (1 - ss(0.12, 0.38, path_d(x, y)))
    if y < -7.3: h = min(h, -0.35)
    if abs(x) < 5.02 and abs(y) < 7.42: h = min(h, -0.12)
    return h

def axis(marks):
    """[(start, step), ..., (end, None)] to a list of coordinates."""
    o = []
    for (a, s), (b, _) in zip(marks, marks[1:]):
        n = max(1, round((b - a) / s)); o += [a + (b - a) * i / n for i in range(n)]
    return o + [marks[-1][0]]

def terrain():
    xs = axis([(-16.5, 1.3), (-10, 0.75), (-7, 0.27), (-4.8, 0.27), (4.8, 0.27), (7, 0.75), (14, 1.25), (16.5, None)])
    ys = axis([(-16.5, 1.5), (-10.4, 0.5), (-9.4, 0.23), (-7.2, 0.65), (7.2, 0.25), (12.2, 0.6), (14.6, 1.8), (24.5, None)])
    idx = {}; v = []; c = []; f = []; g = []
    H = [[height(x, y) for y in ys] for x in xs]
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            idx[i, j] = len(v); h = H[i][j]; v.append((x, y, h))
            nb = [H[max(0, min(len(xs) - 1, i + a))][max(0, min(len(ys) - 1, j + b))] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2))]
            curve = h - sum(nb) / len(nb); slope = max(abs(h - n) for n in nb[:4])
            t = 0.55 + curve * 5 + ns(x, y, 0.33, 3) * 0.5 + (h - (-0.3 if y > -7 else FRONT)) * 0.12
            col = cmix(SNOW_LO, SNOW, min(1, t * 1.6)); col = cmix(col, SNOW_HI, (t - 0.65) * 1.3); col = cmix(col, SNOW_DEEP, (slope - 0.35) * 1.2)
            col = cmix(col, "8FA9D6", 0.75 * (1 - ss(0.10, 0.36, path_d(x, y))))
            for l in LAKES: col = cmix(col, "7FC3DC", 0.7 * (1 - ss(0.95, 1.13, lake_d(l, x, y))))
            w = max([0] + [1 - ss(0.1, 1.0, math.hypot(x - a, (y - b) * 1.15) / r) for a, b, r in LIGHTS])
            c.append(cmix(col, WARM, w * 0.85)); g.append(0.14 * w)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if abs(cx) < 4.75 and abs(cy) < 7.1: continue
            f.append((idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]))
    ob = mesh(v, f, c, "terrain", glow=g, sharp=80); bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[q for q in bm.verts if not q.link_faces], context="VERTS"); bm.to_mesh(ob.data); bm.free(); return ob

# ---- board and rim -----------------------------------------------------------------------------------------------------

def board():
    """Big irregular slabs at exactly Z = 0 with fine sunken joints; frost gathers softly towards the rim."""
    nx, ny = 8, 12; sx, sy = 9.0 / nx, 13.8 / ny; used = set(); parts = []; v, f, c = [], [], []
    def frost(x, y):
        e = min(4.5 - abs(x), 6.9 - abs(y)); return max(0, 1 - e / 1.5) * (0.55 + 0.9 * ns(x, y, 0.7, 2)) + 0.22 * ns(x, y, 0.35, 8)
    for j in range(ny):
        for i in range(nx):
            if (i, j) in used: continue
            w, h = R.choice([(1, 1), (2, 1), (1, 2), (2, 2), (2, 1), (1, 1)])
            while any((i + a, j + b) in used or i + a >= nx or j + b >= ny for a in range(w) for b in range(h)):
                if w > 1: w -= 1
                elif h > 1: h -= 1
                else: break
            for a in range(w):
                for b in range(h): used.add((i + a, j + b))
            x0, y0 = -4.5 + i * sx, -6.9 + j * sy; x1, y1 = x0 + w * sx, y0 + h * sy; q = 0.012; bv = 0.022
            base = cmix(BOARD_LO, BOARD_HI, R.random()); m, n = w * 2, h * 2; s = len(v)
            for b in range(n + 1):
                for a in range(m + 1):
                    x, y = lerp(x0 + q + bv, x1 - q - bv, a / m), lerp(y0 + q + bv, y1 - q - bv, b / n)
                    v.append((x, y, 0)); c.append(cmix(base, SNOW, 0.95 * max(0, min(1, frost(x, y)))))
            at = lambda a, b: s + b * (m + 1) + a
            f += [(at(a, b), at(a + 1, b), at(a + 1, b + 1), at(a, b + 1)) for a in range(m) for b in range(n)]
            k = len(v); v += [(x0 + q, y0 + q, -0.012), (x1 - q, y0 + q, -0.012), (x1 - q, y1 - q, -0.012), (x0 + q, y1 - q, -0.012)]; c += [cmix(base, GROUT, 0.3)] * 4
            edge = [[at(a, 0) for a in range(m + 1)], [at(m, b) for b in range(n + 1)], [at(a, n) for a in range(m, -1, -1)], [at(0, b) for b in range(n, -1, -1)]]
            for e in range(4): f.append((k + e, k + (e + 1) % 4, *edge[e][::-1]))
    parts.append(mesh(v, f, c, "slabs", sharp=20))
    parts.append(mesh([(-4.6, -7, -0.02), (4.6, -7, -0.02), (4.6, 7, -0.02), (-4.6, 7, -0.02)], [(0, 1, 2, 3)], [GROUT] * 4))
    return parts

def drift(p0, p1, w, h, n=None, lean=0.0, seed=0, z=0.0):
    """A long soft pillow of snow from p0 to p1 with a lively outline."""
    p0, p1 = Vector((*p0, 0)), Vector((*p1, 0)); d = p1 - p0; L = d.length; d.normalize(); s = Vector((-d.y, d.x, 0)); n = n or max(4, round(L / 0.26))
    prof = [(-1, -0.05), (-0.86, 0.55), (-0.3, 1.0), (0.35, 0.94), (0.88, 0.5), (1, -0.05)]; v = []; c = []; f = []
    for i in range(n + 1):
        t = i / n; e = min(1, math.sqrt(max(0, 1 - (2 * t - 1) ** 8))); q = p0 + d * L * t; b = 0.86 + 0.34 * ns(q.x * 1.3, q.y * 1.3, 1, seed); e = max(e, 0.04)
        for a, z0 in prof:
            o = q + s * (a * w * b * (0.35 + 0.65 * e) + lean); v.append((o.x, o.y, z + z0 * h * b * e)); c.append(cmix(SNOW_LO, SNOW_HI, 0.25 + z0 * 0.8))
    m = len(prof)
    for i in range(n):
        for k in range(m - 1): f.append((i * m + k, (i + 1) * m + k, (i + 1) * m + k + 1, i * m + k + 1))
    ob = mesh(v, f, c, sharp=80); return ob

def icicle(x, y, z, l, r=0.035): return cyl(0.004, r, l, (x, y, z - l), ICE_HI, 5, smooth=True)

def lantern(x, y, z, s=1.0):
    o = [cyl(0.13, 0.13, 0.04, (0, 0, 0), IRON, 6), cyl(0.085, 0.135, 0.17, (0, 0, 0.04), "FFBE58", 6, glow=0.85, smooth=False), cyl(0.15, 0.15, 0.025, (0, 0, 0.21), IRON, 6), cyl(0.10, 0.03, 0.07, (0, 0, 0.235), "FFCF78", 6, glow=0.7, smooth=False), ball(0.035, (0, 0, 0.315), IRON, detail=1)]
    return [place(q, x, y, z, s) for q in o]

def rim():
    p = []
    def wall(a, b, axis_x, fixed, sgn, low):
        t = a
        while t < b - 0.05:
            l = min(R.uniform(0.72, 1.12), b - t); l = b - t if b - t - l < 0.4 else l; hgt = R.uniform(0.15, 0.24); m = t + l / 2; col = mix(RIM, RIM_HI, R.random())
            size = (l - 0.03, 0.47, hgt - low) if axis_x else (0.47, l - 0.03, hgt - low); at = (m, fixed, (hgt + low) / 2) if axis_x else (fixed, m, (hgt + low) / 2)
            p.append(gradient(box(size, at, col, bevel=0.05), 0.72, 1.06)); t += l
    wall(-6.94, 6.94, False, -4.76, 1, -0.55); wall(-6.94, 6.94, False, 4.76, 1, -0.55); wall(-4.54, 4.54, True, 7.16, 1, -0.5)
    wall(-4.54, -0.78, True, -7.16, 1, -0.28); wall(0.78, 4.54, True, -7.16, 1, -0.28)
    for row, z in enumerate((-0.62,)):                                                            # lower course of the front wall
        x = -4.75
        while x < 4.7:
            l = R.uniform(0.5, 0.85); l = min(l, 4.75 - x)
            if l > 0.1 and not -0.72 < x + l / 2 < 0.72: p.append(gradient(box((l - 0.03, 0.5, 0.62), (x + l / 2, -7.21, z), mix(RIM_LO, RIM, R.random()), bevel=0.05), 0.7, 1.0))
            x += l
    # stairs down to the village
    for i in range(4): p.append(gradient(box((1.5 - 0.02 * i, 0.36, 0.5), (0, -7.08 - 0.29 * i, -0.27 - 0.19 * i), RIM_HI, bevel=0.04), 0.7, 1.05))
    p += [drift((-0.72, -7.38 - 0.29 * i), (R.uniform(-0.45, -0.2), -7.38 - 0.29 * i), 0.12, 0.09, 4, seed=i, z=-0.02 - 0.19 * i - 0.19 + 0.18) for i in range(3)]
    # corner towers and gate posts, each with a warm lantern
    for x, y, s in [(-4.92, -7.29, 1), (4.92, -7.29, 1), (-4.92, 7.33, 1.12), (4.92, 7.33, 1.12), (-0.93, -7.16, 0.72), (0.93, -7.16, 0.72)]:
        lo = -0.95 if y < 0 else -0.5; top = 0.27 if y < 0 else 0.42
        p += [gradient(box((0.62 * s, 0.62 * s, top - lo), (x, y, (top + lo) / 2), RIM, bevel=0.06), 0.7, 1.08), box((0.72 * s, 0.72 * s, 0.09), (x, y, top - 0.02), RIM_HI, bevel=0.03)]
        p += [drift((x - 0.33 * s, y + 0.02), (x + 0.33 * s, y + 0.02), 0.30 * s, 0.07, 5, seed=x, z=top + 0.02), lantern(x, y, top + 0.05, 0.62 if y < 0 else 1.0)]
    # drifted snow, leaving some bare stone
    for sx in (-1, 1):
        for a, b in ([(-6.7, -4.3), (-3.7, 0.4), (1.3, 3.6), (4.1, 6.75)] if sx < 0 else [(-6.75, -3.2), (-2.4, -0.3), (0.2, 4.6), (5.3, 6.75)]):
            p.append(drift((sx * 4.79, a), (sx * 4.79, b), 0.215, 0.13, seed=a, z=0.17))
    for a, b in [(-4.35, -1.7), (-1.1, 1.5), (2.0, 4.35)]: p.append(drift((a, 7.19), (b, 7.19), 0.22, 0.15, seed=a, z=0.17))
    for a, b in [(-4.3, -2.6), (-2.2, -1.25), (1.25, 3.2), (3.55, 4.35)]: p.append(drift((a, -7.19), (b, -7.19), 0.215, 0.12, seed=a, z=0.17))
    x = -4.3
    while x < 4.4:
        if abs(x) > 1.35: p.append(icicle(x, -7.46, 0.08, R.uniform(0.14, 0.36), R.uniform(0.03, 0.048)))
        x += R.choice([0.12, 0.15, 0.2, 0.55])
    return p

# ---- lakes -------------------------------------------------------------------------------------------------------------

def clip(poly, m, n):
    o = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]; a, b = (p - m).dot(n), (q - m).dot(n)
        if a <= 0: o.append(p)
        if (a < 0) != (b < 0) and a != b: o.append(p + (q - p) * (a / (a - b)))
    return o

def ice(l, count, holes=(), gap=0.035):
    """Voronoi ice sheets floating on the Water mesh; the leads between them read as cracks."""
    cx, cy, rx, ry, z = l; pts = []
    for _ in range(6000):
        q = Vector((cx + R.uniform(-1.1, 1.1) * rx, cy + R.uniform(-1.1, 1.1) * ry))
        if lake_d(l, *q) < 1.1 and all((q - o).length > 1.25 * math.sqrt(rx * ry / count) for o in pts): pts.append(q)
        if len(pts) >= count: break
    out = []
    for p in pts:
        if any(math.hypot((p.x - hx) / hr, (p.y - hy) / hs) < 1 for hx, hy, hr, hs in holes): continue
        poly = [Vector((cx + sx * rx * 1.12, cy + sy * ry * 1.12)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for q in pts:
            if q is not p: poly = clip(poly, (p + q) / 2 - (q - p).normalized() * gap * R.uniform(0.55, 1.3), (q - p).normalized())
        poly = [q for i, q in enumerate(poly) if (q - poly[i - 1]).length > 0.03]
        if len(poly) < 3: continue
        m = sum(poly, Vector((0, 0))) / len(poly); base = cmix(ICE, ICE_HI, R.random() * 0.75); n = len(poly); h = R.uniform(0.0, 0.02)
        r0 = [(*q, z - 0.05) for q in poly]; r1 = [(*(q + (m - q).normalized() * 0.03), z + 0.035 + h) for q in poly]; r2 = [(*(m + (q - m) * 0.62), z + 0.036 + h) for q in poly]
        out.append(mesh(r0 + r1 + r2, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [(n + k, n + (k + 1) % n, 2 * n + (k + 1) % n, 2 * n + k) for k in range(n)] + [tuple(range(2 * n, 3 * n))],
                        [ICE_LO] * n + [cmix(base, "E2F6F8", 0.75)] * n + [base] * n, sharp=25))
        if R.random() < 0.6:                                                                    # hairline fracture
            a = R.random() * 6.28; s = min((q - m).length for q in poly) * 0.75; d = Vector((math.cos(a), math.sin(a))); o = Vector((-d.y, d.x)); k1, k2 = R.uniform(-.2, .2) * s, R.uniform(-.2, .2) * s
            line = [m - d * s, m - d * s * 0.3 + o * k1, m + d * s * 0.35 + o * k2, m + d * s]; v = []
            for i, q in enumerate(line): w = 0.016 if 0 < i < 3 else 0.004; v += [(*(q - o * w), z + 0.052 + h), (*(q + o * w), z + 0.052 + h)]
            out.append(mesh(v, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(3)], ["EAFBFD"] * 8))
    return out

def water():
    v, f, c = [], [], []
    for l in LAKES:
        n = 28; s = len(v); v.append((l[0], l[1], l[4])); c.append(WATER)
        for k, col in ((0.55, WATER), (1.12, "3D93B4")):
            for i in range(n):
                a = 2 * math.pi * i / n; v.append((l[0] + l[2] * k * math.cos(a), l[1] + l[3] * k * math.sin(a), l[4])); c.append(col)
        for i in range(n): j = (i + 1) % n; f += [(s, s + 1 + i, s + 1 + j), (s + 1 + i, s + 1 + n + i, s + 1 + n + j, s + 1 + j)]
    return mesh(v, f, c, "Water")

# ---- scenery -----------------------------------------------------------------------------------------------------------

def pine(h=1.6, r=0.55, tiers=3, k=7, lod=0, seed=0):
    """Layered pine. Drooping star-shaped skirts, each under its own thick pillow of snow."""
    q = random.Random(seed); o = [cyl(r * 0.2, r * 0.16, h * 0.3, (0, 0, -0.08), "6B4A3C", 6 if lod < 2 else 4)] if lod < 2 else []; n = 3 * k
    z = h * 0.16; th = (h - z) / (1 + 0.56 * (tiers - 1))
    for t in range(tiers):
        rr = r * (1 - 0.27 * t) if tiers < 4 else r * (1 - 0.215 * t); off = q.random() * 6.28; lb = [q.uniform(0.92, 1.08) for _ in range(k)]; wob = [(0.80 if i % 3 == 0 else 1.0) * lb[(i // 3) - (0 if i % 3 else 0)] for i in range(n)]; zw = [(0.05 if i % 3 == 0 else -0.09) * rr for i in range(n)]
        top = z + th; sw = 0.10 + 0.12 * t; at = (q.uniform(-.02, .02), q.uniform(-.02, .02))
        rs = [circle(n, rr, z, at, wob, zw, off), circle(n, 0.01, top, at, None, None, off)]; cs = [PINE_HI, PINE]
        o.append(rings(rs, cs, tip=True, sway=[sw] * len(rs), sharp=60))
        ws = [w * q.uniform(0.70, 0.80) for w in wob]; zs = [a * 0.8 for a in zw]; up = lambda f: z + th * (1 - f)
        if lod == 0: s = [circle(n, rr, up(0.74) - 0.01, at, ws, zs, off), circle(n, rr * 0.93, up(0.64) + 0.05 * r, at, ws, zs, off), circle(n, rr * 0.50, up(0.40) + 0.09 * r, at, None, None, off), circle(n, 0.003, top + 0.05, at, None, None, off)]; sc = [SNOW_LO, SNOW, SNOW_HI, SNOW_HI]
        elif lod == 1: s = [circle(n, rr, up(0.74) - 0.01, at, ws, zs, off), circle(n, rr * 0.80, up(0.55) + 0.07 * r, at, ws, zs, off), circle(n, 0.003, top + 0.05, at, None, None, off)]; sc = [SNOW_LO, SNOW, SNOW_HI]
        else: s = [circle(n, rr, up(0.74) + 0.03, at, ws, zs, off), circle(n, 0.01, top + 0.04, at, None, None, off)]; sc = [SNOW_LO, SNOW_HI]
        o.append(rings(s, sc, tip=True, sway=[sw] * len(s), sharp=70)); z += th * 0.56
    return join(o, "pine")

def crag(r, h, seed=0, n=7, snow=True, col=CRAG, tilt=0.0):
    """Faceted boulder with a sturdy base and a soft snow cap that hangs over its shoulders."""
    q = random.Random(seed); w = [q.uniform(0.82, 1.12) for _ in range(n)]; off = q.random() * 6; tx, ty = q.uniform(-.12, .12) * r, q.uniform(-.05, .15) * r
    w2 = [a * q.uniform(0.9, 1.06) for a in w]; zw = [q.uniform(-0.07, 0.07) * h for _ in range(n)]
    o = [rings([circle(n, r * 1.06, -0.25, (0, 0), w, None, off), circle(n, r, h * 0.5, (0, 0), w2, zw, off), circle(n, r * 0.86, h * (0.80 if snow else 0.84), (tx, ty), w2, zw if not snow else None, off), circle(n, r * 0.55, h * (0.90 if snow else 1), (tx, ty), w2, None, off)], [CRAG_LO, col, CRAG_HI, CRAG_HI], smooth=False)]
    if snow:
        m = n * 2; ww = [lerp(w2[i // 2], w2[(i // 2 + 1) % n], 0.5 * (i % 2)) * q.uniform(0.94, 1.04) for i in range(m)]; zz = [q.uniform(-0.15, 0.03) * min(h, r * 1.6) for _ in range(m)]
        o.append(rings([circle(m, r * 0.87, h * 0.86, (tx, ty), ww, zz, off), circle(m, r * 0.84, h * 0.95, (tx, ty), ww, [a * 0.5 for a in zz], off), circle(m, r * 0.58, h + 0.05 * r, (tx, ty), ww, None, off), circle(m, r * 0.22, h + 0.09 * r, (tx, ty), None, None, off)], [SNOW_LO, SNOW, SNOW_HI, SNOW_HI], sharp=75))
    return join(o, "crag")

def crystal(r, h, rot=(0, 0, 0), at=(0, 0, 0), glow=0.4):
    n = 6; ob = rings([circle(n, r * 0.72, -0.1), circle(n, r, h * 0.62), circle(n, r * 0.12, h, (r * 0.12, -r * 0.1))], [CRYSTAL_LO, CRYSTAL, CRYSTAL_HI], glow=[0.05, glow * 0.5, glow], smooth=False)
    return transform(ob, Matrix.Translation(at) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4())

def crystals(x, y, z, s=1.0, n=6, seed=0, glow=0.4):
    q = random.Random(seed); o = [crystal(0.21, 1.25, (q.uniform(-4, 10), q.uniform(-7, 7), 20), glow=glow)]
    for i in range(n):
        a = 2 * math.pi * (i + q.uniform(-.2, .2)) / n; d = q.uniform(0.24, 0.36); l = q.uniform(0.45, 0.9); t = q.uniform(20, 38)
        o.append(crystal(q.uniform(0.11, 0.17), l, (-math.sin(a) * t, math.cos(a) * t, 0), (math.cos(a) * d, math.sin(a) * d, 0), glow))
    o.append(rings([circle(10, 0.74, -0.12, wob=[q.uniform(.85, 1.1) for _ in range(10)]), circle(10, 0.55, 0.06), circle(10, 0.2, 0.11)], [SNOW_LO, "B4E2EE", "A5E6F2"], glow=[0, 0.05, 0.15], sharp=80))
    return [place(c, x, y, z, s) for c in o]

def cabin(seed=0, detail=True):
    """Log cabin, gable towards the player: warm windows, thick snow roof, stone chimney. About 1.5 wide."""
    q = random.Random(seed); o = []; W, D, H = 0.62, 0.50, 0.58; L, LD = "A86D43", "7A4A30"
    for i in range(5 if detail else 3):                                                             # logs, crossing at the corners
        z = 0.06 + i * (0.112 if detail else 0.2); c = mix(L, "BE8153", q.random())
        o += [cyl(0.066, 0.066, 2 * W + 0.22, (-W - 0.11, -D, z), c, 6, (0, 90, 0)), *[cyl(0.066, 0.066, 2 * D + 0.2, (s * W, D + 0.0, z + 0.05), shade(c, 0.86), 6, (90, 0, 0)) for s in (-1, 1)]]
    o.append(gradient(prism([(-W, 0), (W, 0), (W, H), (0, 1.12), (-W, H)], 2 * D, (0, 0.02, 0), LD), 0.8, 1.1))
    for z, w in ((0.66, 0.46), (0.78, 0.33), (0.90, 0.19)): o.append(cyl(0.062, 0.062, 2 * w, (-w, -D + 0.0, z), mix(L, "BE8153", q.random()), 6, (0, 90, 0)))
    # roof: timber edge, then a fat rounded blanket of snow
    ang = math.degrees(math.atan2(1.12 - H, W)); half = 0.99
    for s in (-1, 1):
        o.append(box((half, 2 * D + 0.32, 0.07), (s * 0.415, -0.02, 0.87), "8A5436", (0, s * ang, 0), 0.015))
        o.append(box((half + 0.06, 0.07, 0.13), (s * 0.415, -D - 0.17, 0.88), "C98A55", (0, s * ang, 0), 0.02))
    v, c = [], []; prof = [(-0.70, 0.56), (-0.72, 0.68), (-0.58, 0.87), (-0.30, 1.14), (0, 1.32), (0.30, 1.14), (0.58, 0.87), (0.72, 0.68), (0.70, 0.56)]; ny = 7
    for j in range(ny + 1):
        t = j / ny; e = 1 if 0 < j < ny else 0; y = lerp(-D - 0.14, D + 0.16, t) + (0.03 if j == 0 else 0)
        for i, (x, z) in enumerate(prof):
            b = ns(x * 2 + seed * 3, y * 2, 1.2, seed); lip = 1 if i in (0, 8) else 0; edge = i in (0, 1, 7, 8); w = 0.10 * math.sin(j * 2.1 + i // 4 + seed) if edge else 0; k = (1.0 if e else 0.955) + w; z -= w * 0.8
            v.append((x * k, y, z - (0 if e else 0.05) + b * 0.05)); c.append(cmix(SNOW_LO, SNOW_HI, 0.2 if lip or not e else 0.85 + b * 0.4))
    m = len(prof); f = [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(ny) for i in range(m - 1)]
    under = [(0.60, 0.58), (0, 1.10), (-0.60, 0.58)]; b0 = len(v); v += [(x, -D - 0.12, z) for x, z in under]; c += [SNOW_LO] * 3
    f += [(8, 7, 6, b0), (6, 5, 4, b0 + 1, b0), (4, 3, 2, b0 + 2, b0 + 1), (2, 1, 0, b0 + 2)]
    o.append(mesh(v, f[:-4] + [g[::-1] for g in f[-4:]], c, sharp=60))
    for s in (-1, 1):                                                                                 # bare shingles below the snow line
        for i in range(8): o.append(box((0.26, 0.142, 0.03), (s * (0.805 + 0.012 * (i % 2)), -D - 0.075 + i * 0.165, 0.553), mix("A4623F", "C98A5C", q.random()), (0, s * ang, 0), 0))
    # chimney
    o += [gradient(box((0.27, 0.27, 0.85), (0.40, 0.18, 1.12), "8E93B4", bevel=0.03), 0.75, 1.05), box((0.35, 0.35, 0.09), (0.40, 0.18, 1.53), "A9AFCB", bevel=0.025), box((0.17, 0.17, 0.03), (0.40, 0.18, 1.585), "3A2F42", bevel=0)]
    o.append(ball(0.20, (0.40, -0.02, 1.20), SNOW_HI, (1.1, 0.6, 0.45), 2))
    # door, windows, step
    F = -D - 0.07
    o += [box((0.36, 0.06, 0.50), (0, F, 0.25), "E0A86C", bevel=0.02), box((0.27, 0.05, 0.43), (0, F - 0.025, 0.23), "6E3E2A", bevel=0.01), box((0.13, 0.05, 0.12), (0, F - 0.035, 0.33), "FFC861", bevel=0, glow=0.95), box((0.52, 0.26, 0.07), (0, F - 0.13, 0.02), "9AA8CC", bevel=0.02)]
    for s in (-1, 1):
        o += [box((0.30, 0.06, 0.31), (s * 0.385, F, 0.32), "E0A86C", bevel=0.015), box((0.225, 0.05, 0.235), (s * 0.385, F - 0.02, 0.32), "FFC861", bevel=0, glow=1.0), box((0.025, 0.05, 0.235), (s * 0.385, F - 0.03, 0.32), "9A5F38", bevel=0), box((0.32, 0.12, 0.05), (s * 0.385, F - 0.03, 0.165), SNOW_HI, bevel=0)]
    o += [box((0.17, 0.06, 0.17), (0, F + 0.01, 0.74), "E0A86C", (0, 45, 0), 0.01), box((0.115, 0.05, 0.115), (0, F - 0.01, 0.74), "FFC861", (0, 45, 0), 0, glow=1.0)]
    for i in range(6): o.append(icicle(-0.78 + i * 0.11 + (0.75 if i > 2 else 0), -D - 0.18, 0.50 + 0.10 * (i if i < 3 else 5 - i), q.uniform(0.10, 0.19), 0.026))
    # firewood and drifts hugging the walls
    if detail:
        for i, (x, z) in enumerate([(0, 0.07), (0.15, 0.07), (0.30, 0.07), (0.075, 0.2), (0.225, 0.2), (0.15, 0.33)]): o += [cyl(0.075, 0.075, 0.34, (0.88 + x, -0.05, z), "8A5A3B", 7, (90, 0, 0)), cyl(0.055, 0.055, 0.01, (0.88 + x, -0.385, z), "E8BC86", 7, (90, 0, 0))]
        o.append(ball(0.2, (1.03, -0.2, 0.40), SNOW_HI, (1, 0.95, 0.4), 1))
    o += [drift((-0.75, -0.5), (-0.75, 0.6), 0.2, 0.2, 5, seed=1), drift((0.75, 0.0), (0.75, 0.6), 0.2, 0.22, 4, seed=2)]
    return join(o, "cabin")

def snowman(x, y, z, s=1.0):
    o = [ball(0.21, (0, 0, 0.17), SNOW_HI, (1, 1, 0.92), 2), ball(0.155, (0, -0.01, 0.43), SNOW_HI, detail=2), ball(0.12, (0, -0.02, 0.63), SNOW_HI, detail=2), lathe([(0.12, 0.505), (0.15, 0.53), (0.12, 0.565)], col="F08A3C", sides=10), box((0.06, 0.04, 0.17), (0.08, -0.15, 0.45), "F08A3C", (10, 0, 8), 0.01),
         cyl(0.028, 0, 0.13, (0, -0.12, 0.63), "FF8A3A", 6, (100, 0, 0)), cyl(0.15, 0.15, 0.02, (0, 0, 0.71), "4A4560", 10), cyl(0.095, 0.105, 0.13, (0, 0, 0.72), "4A4560", 10), tube([(0.13, -0.02, 0.46), (0.28, -0.05, 0.58), (0.36, -0.08, 0.68)], 0.014, "6B4A3C", 4), tube([(-0.13, -0.02, 0.46), (-0.3, -0.06, 0.5), (-0.36, -0.1, 0.6)], 0.014, "6B4A3C", 4)]
    o += [ball(0.02, (sx * 0.045, -0.13, 0.665), DARK, detail=1) for sx in (-1, 1)] + [ball(0.018, (0, -0.165, zz), DARK, detail=1) for zz in (0.40, 0.47)]
    return [place(q, x, y, z, s, 8) for q in o]

def lamp_post(x, y, s=1.0):
    z = height(x, y); o = [box((0.07, 0.07, 0.72), (0, 0, 0.33), "7A4A30", bevel=0.012), box((0.30, 0.055, 0.05), (0.10, 0, 0.67), "7A4A30", bevel=0.01), ball(0.07, (0, 0, 0.72), SNOW_HI, (1, 1, 0.6), 1)] + lantern(0.22, 0, 0.37, 0.8)
    return [place(q, x, y, z, s) for q in o]

def fence(pts):
    o = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        a, b = Vector((ax, ay, height(ax, ay))), Vector((bx, by, height(bx, by)))
        for k in (0.13, 0.27): o.append(tube([a + Vector((0, 0, k)), b + Vector((0, 0, k + 0.01))], 0.026, "A06A45", 4))
    for i, (x, y) in enumerate(pts): z = height(x, y); o += [cyl(0.05, 0.045, 0.48, (x, y, z - 0.1), "7F4F34", 5), ball(0.066, (x, y, z + 0.39), SNOW_HI, (1, 1, 0.65), 1)]
    return o

def waterfall():
    """Frozen in motion: one ribbed curtain of ice pours off the plateau in two steps and freezes into the lake."""
    q = random.Random(4); X0, X1, nx = 0.45, 2.85, 44; amp = [q.uniform(0.6, 1.3) for _ in range(9)]; hem = [q.uniform(-0.10, 0.18) for _ in range(9)]
    path = [(1.9, 1.75, 0.2), (0.75, 1.72, 0.35), (0.22, 1.66, 0.7), (-0.06, 1.38, 1), (-0.17, 1.02, 1), (-0.24, 0.70, 0.9), (-0.52, 0.60, 1.1), (-0.72, 0.42, 1.25), (-0.80, 0.05, 1.2), (-0.84, -0.50, 1.1)]
    v, c, f, g = [], [], [], []
    for j, (dy, z, k) in enumerate(path):
        for i in range(nx + 1):
            u = i / nx; r = u * 8.0; b = min(7, int(r)); t = r - b; rib = math.sin(math.pi * t) ** 0.6; x = lerp(X0, X1, u); x = 1.65 + (x - 1.65) * (1 + 0.10 * ss(4, 8, j)) + 0.022 * math.sin(j * 1.3 + b)
            bulge = 0.24 * amp[b] * k * rib + 0.16 * math.sin(math.pi * u); zz = z + (0.10 * rib * (1 if j < 3 else 0.4) + hem[b] * (0.6 if 3 < j < 8 else 0))
            v.append((x, cliff(x) + dy - (bulge if j > 1 else bulge * 0.2), zz)); foam = {0: 0.0, 1: 0.1, 2: 0.95, 3: 0.75, 5: 0.0, 6: 1.0, 7: 0.7, 9: 0.6}.get(j, 0.12)
            c.append(cmix(cmix("3F9FC6", "93D8E8", rib), "E6F8FB", foam * (0.25 + 0.75 * rib) + 0.18 * ns(x * 3, z * 2))); g.append(0.06 + 0.06 * rib)
    n = nx + 1; f = [(j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1, j * n + i + 1) for j in range(len(path) - 1) for i in range(nx)]
    o = [mesh(v, f, c, glow=g, sharp=85)]
    for i in range(9): x = lerp(X0 - 0.2, X1 + 0.2, i / 8) + q.uniform(-.08, .08); o.append(ball(q.uniform(0.17, 0.30), (x, cliff(x) - 1.05 - q.uniform(0, 0.15), -0.36), mix(ICE_HI, "E4F7FA", q.random()), (1.15, 1, 0.7), 2 if 1 < i < 7 else 1))
    return o

def shore(l, w=0.17, n=52, skip=None):
    """Soft snow bank that closes a lake edge."""
    v, c, f = [], [], []; prof = [(-1, -0.10), (-0.7, 0.45), (0, 1.0), (0.9, 0.75), (1.9, 0.1)]
    for i in range(n):
        a = 2 * math.pi * i / n; d = 1 + 0.07 * math.sin(3 * a + l[0]) + 0.05 * math.sin(5 * a + 1); e = Vector((math.cos(a), math.sin(a)))
        # lake_d measures the true angle, so solve the radius along it
        rad = 1.0 * d / math.hypot(e.x / l[2], e.y / l[3]); b = 0.9 + 0.8 * ns(e.x * rad, e.y * rad, 1.3, l[0]); b = max(0.45, b)
        for o, h in prof: p = e * (rad + o * w * b); x, y = l[0] + p.x, l[1] + p.y; v.append((x, y, l[4] + 0.01 + 0.19 * h * (0.7 + 0.3 * b) + (0 if o < 0.5 else max(0, height(x, y) - l[4] - 0.12) * (1 if o > 1.5 else 0.6)))); c.append(cmix("8FC4E2", SNOW_HI, 0.1 + h * 0.85) if o < 0.5 else cmix(SNOW, SNOW_HI, h))
    m = len(prof)
    for i in range(n):
        if skip and skip(*v[i * m + 2][:2]): continue
        j = (i + 1) % n; f += [(i * m + k, i * m + k + 1, j * m + k + 1, j * m + k) for k in range(m - 1)]
    return mesh(v, f, c, sharp=85)

# ---- composition --------------------------------------------------------------------------------------------------------
TREES = []
def free(x, y, r):
    if abs(x) < 5.12 + r * 0.72 and -7.5 - r * 0.8 < y < 7.5 + r * 0.8: return False
    if any(lake_d(l, x, y) < 1.12 + r * 0.35 / min(l[2], l[3]) for l in LAKES): return False
    if any(math.hypot(x - c[0], y - c[1]) < 1.05 * c[3] + r * 0.7 for c in CABINS): return False
    if any(math.hypot(x - a, y - b) < 0.75 * s + r * 0.5 for a, b, s in LIGHTS): return False
    if path_d(x, y) < 0.22 + r * 0.6: return False
    if 0.0 < x < 3.3 and 10.2 < y < 13: return False
    return all(math.hypot(x - a, y - b) > (r + q) * 0.70 for a, b, q in TREES)

def forest():
    lib = {0: [pine(1.7, 0.60, 3, 6, 0, s) for s in range(3)] + [pine(2.1, 0.64, 4, 6, 0, 9)], 1: [pine(1.75, 0.62, 3, 5, 1, s) for s in range(3)], 2: [pine(1.8, 0.66, 3, 4, 2, s) for s in range(3)]}; o = []
    def put(x, y, s, lod):
        if not free(x, y, 0.6 * s): return False
        z = height(x, y); p = R.choice(lib[lod])
        if y < -7.4: s = min(s, (0.56 - z) / 1.1 / max(v.co.z for v in p.data.vertices))
        TREES.append((x, y, 0.6 * s)); o.append(copy(p, Matrix.Translation((x, y, z - 0.03)) @ Matrix.Rotation(R.random() * 6.28, 4, "Z") @ Matrix.Diagonal((s, s, s * R.uniform(0.95, 1.1), 1)))); return True
    # heroes first: hand placed groups of big, medium and small
    for x, y, s in [(-4.95, 10.35, 1.45), (-4.2, 11.3, 1.2), (-5.3, 11.7, 1.7), (-2.35, 10.6, 1.05), (-1.75, 11.35, 1.3), (-3.1, 11.9, 1.5), (-1.55, 10.35, 0.62), (4.55, 10.0, 1.15), (5.35, 9.35, 1.4), (5.0, 8.35, 0.7), (4.3, 12.4, 1.2), (5.6, 10.9, 1.5), (3.6, 12.2, 0.9), (-5.35, 8.25, 0.75),
                    (-4.15, -8.15, 0.9), (-3.95, -9.05, 0.7), (-4.8, -8.75, 0.9), (4.55, -8.2, 0.9), (4.35, -9.25, 0.8), (5.2, -8.9, 0.9), (-1.35, -8.0, 0.55), (0.75, -9.45, 0.5), (1.4, -9.6, 0.62)]: put(x, y, s, 0)
    for cx, cy, rad, n, smin, smax, lod in [(-7.2, 12.6, 2.0, 7, 1.0, 1.7, 1), (-6.7, 5.4, 1.6, 7, 0.7, 1.35, 1), (-6.3, -3.9, 1.0, 4, 0.55, 1.1, 1), (6.35, 6.6, 1.0, 4, 0.7, 1.25, 1), (6.2, -4.8, 1.4, 6, 0.65, 1.25, 1), (-11.8, 4.2, 2.4, 9, 1.0, 1.8, 2), (-12.2, -5.0, 2.6, 9, 0.9, 1.7, 2),
                                            (-8.8, -9.6, 1.9, 6, 0.7, 0.9, 2), (9.0, -8.6, 2.4, 8, 0.7, 1.4, 2), (13.6, -5.0, 1.8, 6, 1.0, 1.6, 2), (10.6, 11.4, 1.9, 6, 0.9, 1.6, 2), (14.6, 8.0, 1.6, 5, 1.1, 1.8, 2), (-12.0, 11.2, 2.6, 8, 1.1, 1.8, 2), (-3.0, 14.2, 2.4, 6, 1.0, 1.6, 2), (6.0, 14.4, 3.0, 7, 1.0, 1.6, 2), (0, 18, 6.0, 5, 1.3, 2.0, 2)]:
        k = 0
        for _ in range(400):
            a, d = R.random() * 6.28, R.random() ** 0.6; s = lerp(smax, smin, d) * R.uniform(0.85, 1.1)
            k += put(cx + math.cos(a) * d * rad, cy + math.sin(a) * d * rad, s, lod)
            if k >= n: break
    for l in lib.values():
        for p in l: bpy.data.objects.remove(p)
    return o

def crags():
    o = []; q = random.Random(21)
    def put(x, y, r, h, n=7, z=None): o.append(place(crag(r, h, q.randrange(9999), n), x, y, height(x, y) if z is None else z, 1, 0))
    for x, dy, r, h in [(-1.15, 0.15, 0.62, 1.35), (-0.35, 0.05, 0.60, 2.05), (0.18, -0.12, 0.42, 1.55), (3.15, -0.10, 0.45, 1.7), (3.75, 0.05, 0.66, 2.35), (4.75, 0.25, 0.60, 1.75), (5.7, 0.2, 0.75, 2.2), (6.9, 0.2, 0.7, 1.8), (8.2, 0.2, 0.85, 2.0), (9.6, 0.1, 0.8, 1.7), (11.2, 0.1, 0.95, 1.9), (-0.75, -0.55, 0.42, 0.75), (-0.05, -0.62, 0.34, 1.0), (3.45, -0.62, 0.38, 1.05), (4.2, -0.5, 0.42, 0.8), (3.95, -0.95, 0.26, 0.5), (5.2, -0.4, 0.4, 0.9), (-1.5, -0.35, 0.36, 0.7)]: put(x, cliff(x) + dy, r, h, 7, -0.25)
    for x, y, r, h in [(-1.5, 9.3, 0.30, 0.28), (4.35, 9.0, 0.30, 0.3), (-5.6, 2.2, 0.42, 0.5), (-6.0, 1.7, 0.27, 0.3), (5.75, 0.6, 0.45, 0.55), (6.1, 1.2, 0.3, 0.3), (5.6, -2.6, 0.34, 0.4), (-5.55, -5.9, 0.36, 0.4), (6.7, 4.6, 0.6, 0.9), (-8.4, 3.4, 0.7, 1.0), (4.05, -7.8, 0.24, 0.3), (0.75, -8.2, 0.2, 0.2), (-10.6, -2.6, 0.7, 0.9), (13.9, 5.8, 0.9, 1.4), (7.3, -2.6, 0.55, 0.7)]: put(x, y, r, h, 6)
    return o

def ground():
    p = [terrain(), board(), rim(), waterfall(), crags()]
    p.append(ice(LAKES[0], 26, [(1.6, 10.15, 1.5, 0.5), (0.0, 8.7, 0.5, 0.4)])); p.append(ice(LAKES[1], 15, [(1.75, -8.35, 0.4, 0.35)])); p.append(ice(LAKES[2], 30, [(9.4, 0.0, 1.3, 1.0)], 0.06))
    p += [shore(LAKES[0], skip=lambda x, y: y > 9.9 and 0.3 < x < 3.0), shore(LAKES[1], 0.13, 40), shore(LAKES[2], 0.3, 48)]
    for i, (x, y, z, s, a) in enumerate(CABINS):
        p.append(place(cabin(i, i in (0, 2)), x, y, z, s, a))
    for x, y, s, n, sd in [(4.15, 8.15, 0.95, 7, 1), (5.75, 7.9, 0.6, 5, 2), (4.95, 9.0, 0.5, 5, 3), (0.98, -7.82, 0.5, 5, 4), (5.75, 3.0, 0.7, 6, 6), (-5.65, -1.4, 0.72, 6, 7), (7.0, -0.2, 0.95, 6, 8), (13.2, -1.8, 1.4, 7, 9), (-8.0, -5.6, 0.9, 6, 10), (8.2, 6.3, 0.9, 6, 11)]: p.append(crystals(x, y, height(x, y), s, n, sd))
    p.append(snowman(-1.55, 8.25, height(-1.55, 8.25), 0.95)); p += [lamp_post(-2.05, 7.95), lamp_post(-1.35, -8.85, 0.8), lamp_post(-7.9, -2.0)]
    p += [fence([(-4.9, 7.75), (-4.55, 7.85), (-4.2, 7.8)]), fence([(-8.6, -2.6), (-8.4, -3.3), (-8.5, -4.0), (-8.9, -4.6)])]
    p.append(forest()); o = join(p, "Ground"); return o

def cull(ob, margin=-0.15):
    """Drops faces the fixed camera can never see (backs, undersides). Runs after ao() so shading stays true."""
    cam = Vector((0, -15.2, 31.1)); sun = Vector((0.379, -0.485, 0.788)); bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.dot((cam - f.calc_center_median()).normalized()) < margin and f.normal.dot(sun) < 0.05], context="FACES")
    bm.to_mesh(ob.data); bm.free(); return ob

# ---- obstacles -----------------------------------------------------------------------------------------------------------

def fit(ob, name, h):
    """Footprint radius exactly 1.0 around the origin, base on the ground, chosen height."""
    vs = ob.data.vertices
    for v in vs: v.co.z = max(v.co.z, 0)
    r = max(math.hypot(v.co.x, v.co.y) for v in vs); z = max(v.co.z for v in vs); transform(ob, Matrix.Diagonal((1 / r, 1 / r, h / z, 1))); ob.name = name; return ob

def mound(seed, col=SNOW):
    q = random.Random(seed); n = 18; w = [0.93 + 0.07 * math.sin(k * 2 * math.pi * 5 / n + seed) * q.uniform(0.6, 1) for k in range(n)]
    return rings([circle(n, 1.0, 0, wob=w), circle(n, 0.93, 0.10, wob=w), circle(n, 0.70, 0.20, wob=w), circle(n, 0.3, 0.24)], [SNOW_DEEP, SNOW_LO, col, SNOW_HI], sharp=80)

def rocks():
    a = [mound(1), place(crag(0.56, 1.45, 5, 8), 0.06, 0.12, 0.05), place(crag(0.40, 0.92, 8, 7), -0.46, -0.12, 0.05), place(crag(0.34, 0.62, 3, 7), 0.42, -0.42, 0.05), place(crag(0.2, 0.32, 11, 6), -0.12, -0.66, 0.05)]
    b = [mound(2, "B9DDEC"), place(crag(0.5, 0.42, 14, 8, False), 0, 0.02, 0.04), crystals(0, 0.06, 0.3, 1.18, 7, 5, 0.45), crystals(-0.52, -0.38, 0.12, 0.45, 5, 12, 0.45), crystals(0.55, -0.36, 0.12, 0.38, 5, 13, 0.45)]
    c = [mound(3), place(pine(1.75, 0.58, 3, 6, 0, 4), 0.14, 0.18, 0.1), place(pine(1.05, 0.40, 3, 5, 0, 5), -0.46, -0.16, 0.1), place(crag(0.34, 0.5, 15, 7), 0.42, -0.44, 0.05), place(crag(0.18, 0.26, 16, 6), -0.02, -0.68, 0.05)]
    return [fit(join(a, "Rock_A"), "Rock_A", 1.65), fit(join(b, "Rock_B"), "Rock_B", 1.75), fit(join(c, "Rock_C"), "Rock_C", 1.95)]

# ---- preview cast ----------------------------------------------------------------------------------------------------------

def stand_in(t):
    p = [plinth(t), gradient(lathe([(0.48, 0.13), (0.43, 0.3), (0.39, 0.5 + 0.28 * t), (0.48, 0.62 + 0.28 * t), (0.48, 0.72 + 0.28 * t)], col=STONE, sides=16), 0.8, 1.05), crenels(9, 0.45, 0.7 + 0.28 * t), cone_roof(0.40 + 0.03 * t, 0.45 + 0.1 * t, (0, 0, 0.74 + 0.28 * t)), window((0, -0.40, 0.5 + 0.1 * t)), door((0, -0.45, 0.12))]
    o = join(p, "tower%d" % t); ao(o); return o

def cast():
    """Finished towers when they exist, otherwise simple stand-ins, spread over the board like a real match."""
    files = sorted(glob.glob(os.path.join(MODELS, "Towers", "*_T[1-4].fbx"))); pool = []; files = files[::max(1, len(files) // 8)]
    for f in files:
        old = set(bpy.data.objects)
        try: bpy.ops.import_scene.fbx(filepath=f, colors_type="SRGB")
        except Exception as e: print("skip", f, e); continue
        new = [o for o in bpy.data.objects if o not in old]
        for o in new: o.data.transform(o.matrix_world); o.matrix_world = Matrix(); o.data.color_attributes[0].name = "Col"; o.data.uv_layers[0].name = "Data"
        pool.append((os.path.basename(f)[:-4], new)); print("TOWER", pool[-1][0], [tuple(round(d, 2) for d in o.dimensions) for o in new])
    spots = [("neutral", (0, 0.2)), ("blue", (-2.6, -4.7)), ("red", (2.6, 4.8)), ("neutral", (-2.9, 1.0)), ("gold", (-2.4, 4.9)), ("blue", (1.9, -4.9)), ("neutral", (2.9, -0.6)), ("purple", (0.2, 3.2))]; out = []
    if pool:
        for i, (t, at) in enumerate(spots): out += [(o, t, at) for o in pool[(i * 5 + 2) % len(pool)][1]]
    else:
        s = [stand_in(t) for t in (1, 2, 3, 4)]; out = [(s[(i * 3 + 2) % 4], t, at) for i, (t, at) in enumerate(spots)]
    man = join([cyl(0.13, 0.10, 0.34, (0, 0, 0.05), TEAM, 8), ball(0.13, (0, 0, 0.5), METAL, detail=2)], "man"); ao(man)
    for i in range(9): out.append((man, "blue", (-2.35 + i * 0.26 + 0.12 * (i % 2), -3.7 + i * 0.42)))
    for i in range(6): out.append((man, "gold", (-2.4 - 0.1 * (i % 2), 4.0 - i * 0.40)))
    return out

if __name__ == "__main__":
    import time; T = time.time(); G = ground(); print("TRIS", tris(G), "build %.0fs" % (time.time() - T)); W = water(); K = rocks(); bpy.context.view_layer.update()
    ao(G, 0.55, 0.6, 12 if "noexport" in sys.argv else 28, ground=False)
    cull(G); print("CULLED", tris(G))
    for k in K: ao(k)
    print("AO done %.0fs" % (time.time() - T), "rocks", [tris(k) for k in K])
    if "noexport" not in sys.argv: export([G, W, *K], "Env/Frosthold")
    n = "frosthold/"; look = (0, 0.6, 0); world = [G, W]
    if "game" in sys.argv or "tablet" in sys.argv: actors = cast() + [(K[0], "neutral", (-0.3, -2.4)), (K[1], "neutral", (0.9, 5.6)), (K[2], "neutral", (-3.4, -1.5))]
    if "game" in sys.argv: preview(world + actors, n + "game", span=20, look=look, size=(828, 1792), ground=None, samples=48)
    if "empty" in sys.argv: preview(world, n + "game_empty", span=20, look=look, size=(828, 1792), ground=None, samples=32)
    if "tablet" in sys.argv: preview(world + actors, n + "tablet", span=20, look=look, size=(1800, 1390), ground=None, samples=32)
    if "close" in sys.argv:
        preview(world, n + "close_back", span=7, look=(0.0, 9.6, 0.4), size=(1300, 900), ground=None, samples=32)
        preview(world, n + "close_front", span=4.6, look=(0, -8.0, -0.3), size=(1500, 760), ground=None, samples=32)
    if "rocks" in sys.argv: preview([(k, "neutral", (2.4 * i - 2.4, 0)) for i, k in enumerate(K)], n + "rocks", span=3.6, look=(0, 0, 0.6), size=(1200, 600), ground=BOARD, samples=32)
