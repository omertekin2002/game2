"""Emberfall: a volcanic diorama. Run: Art/kfrun Art/env/emberfall.py [draft|full]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
from mathutils import noise
import time
T0 = time.time()
MODE = "draft" if "draft" in sys.argv else "full"
reset(); R = random.Random(7)

# ---- palette -------------------------------------------------------------------------------------------------
BOARD, BOARD_LO, BOARD_HI, GROUT = "948C98", "8C8490", "9D95A1", "80788A"
RIM, RIM_HI, RIM_LO = "60566C", "82778D", "3D344C"
BAS_TOP, BAS_EDGE, BAS_SIDE, BAS_DEEP = "544A60", "82768E", "3C3348", "1F1828"
ASH, ASH_HI, ASH_LO = "463B4A", "5A4B58", "2E2534"
BARK, BARK_HI = "33272E", "6A5550"
SPIRE, SPIRE_HI, SPIRE_LO = "483E5C", "786B8E", "2C243C"
HEAT = [(0.0, "2E1218"), (0.20, "6E1A12"), (0.42, "BC360C"), (0.70, "E8620C"), (0.90, "FA8E1A"), (1.0, "FFBE48")]
EMBER = "FF7A18"

def cl(x, a=0.0, b=1.0): return max(a, min(b, x))
def ss(a, b, x): t = cl((x - a) / (b - a)); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def ramp(stops, t):
    t = cl(t)
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if t <= b: return mix(ca, cb, (t - a) / (b - a))
    return stops[-1][1]
def n2(x, y, f=1.0, s=0.0): return noise.noise(Vector((x * f + s, y * f - s, s * 1.7)))

# ---- fast mesh builder: faces with per-corner paint ---------------------------------------------------------
class Soup:
    def __init__(s): s.v, s.f, s.c, s.g, s.w, s.sm = [], [], [], [], [], []
    def vert(s, p): s.v.append(tuple(p)); return len(s.v) - 1
    def face(s, idx, cols, glow=0.0, sway=0.0, smooth=False):
        n = len(idx); s.f.append(tuple(idx)); s.sm.append(smooth)
        s.c += [cols] * n if isinstance(cols, str) else list(cols)
        s.g += list(glow) if isinstance(glow, (list, tuple)) else [glow] * n
        s.w += [sway] * n
    def poly(s, pts, cols, glow=0.0, **k): s.face([s.vert(p) for p in pts], cols, glow, **k)
    def build(s, name):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
        a = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER"); uv = me.uv_layers.new(name="Data"); memo = {}
        for i, c in enumerate(s.c):
            if c not in memo: memo[c] = (*rgb(c), 0.0)
            a.data[i].color_srgb = memo[c]; uv.data[i].uv = (s.w[i], s.g[i])
        for p, q in zip(me.polygons, s.sm): p.use_smooth = q
        me.color_attributes.active_color = a; return ob

# ---- rivers ---------------------------------------------------------------------------------------------------
LAVA_Z, TOP_Z = -1.30, 2.05
def spline(pts, step):
    """Catmull-Rom through (x, y, halfwidth), resampled evenly."""
    P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; dense = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for i in range(40):
            t = i / 40; dense.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out = [dense[0]]
    for p in dense:
        if (p - out[-1]).xy.length >= step: out.append(p)
    return out
MAIN = spline([(-3.2, 11.75, 0.95), (-3.35, 10.5, 1.25), (-4.5, 9.35, 1.15), (-6.3, 7.9, 0.95), (-7.3, 5.2, 1.25), (-6.55, 2.0, 0.62), (-7.5, -1.6, 1.25),
               (-6.7, -5.2, 0.75), (-5.2, -8.1, 1.05), (-2.9, -9.45, 1.3), (-0.9, -10.6, 1.05), (-0.1, -12.8, 1.1), (-0.4, -17, 1.3)], 0.22)
SIDE = spline([(17, 8.6, 0.8), (12, 7.8, 0.7), (8.9, 5.0, 0.95), (8.7, 1.0, 0.5), (7.9, -3.0, 0.85), (9.0, -6.8, 0.55), (12.2, -9.6, 0.8), (17, -10.5, 0.9)], 0.4)
UPPER = spline([(-3.2, 12.05, 0.66), (-3.2, 12.6, 0.66), (-2.9, 13.8, 0.75), (-4.0, 15.6, 0.7), (-3.4, 18.2, 0.6)], 0.4)
def river(x, y, lines=(MAIN, SIDE)):
    """Signed distance to the nearest bank (negative = in the lava)."""
    return min(math.hypot(p.x - x, p.y - y) - p.z for l in lines for p in l)

# ---- terrain --------------------------------------------------------------------------------------------------
def H0(x, y):
    h = -0.82 + 0.22 * n2(x, y, 0.45) + 0.07 * n2(x, y, 1.3, 5)
    if y > -7.4: h += ss(8.5, 15, abs(x)) * (1.5 + 0.9 * n2(x, y, 0.25, 3)) * ss(-7.4, -2, y)
    else: h += ss(9, 15, abs(x)) * 0.5
    h += ss(8.4, 11.5, y) * 0.75 * ss(-1.8, 0.6, x)                        # ruin terrace on the right
    cliff = 11.95 + 0.25 * n2(x, 0, 0.6, 9) + 0.9 * ss(-0.5, 2.5, x)       # back cliff
    h = lerp(h, TOP_Z + 0.25 + 0.3 * n2(x, y, 0.5, 2), ss(cliff - 0.3, cliff + 0.35, y))
    d = math.hypot(x + 3.4, y - 21); h += 3.6 * (1 - ss(0.9, 5.5, d)) - 2.4 * (1 - ss(0.3, 1.4, d))
    return h
def H(x, y):
    h = H0(x, y)
    if y < 12.0: h = lerp(-1.95, h, ss(-0.42, 0.38, river(x, y)))
    else: h = lerp(TOP_Z - 0.5, h, ss(-0.35, 0.3, river(x, y, (UPPER,))))
    return h

def axis(marks):
    out = [marks[0][0]]
    for (a, st), (b, _) in zip(marks, marks[1:]):
        n = max(1, round((b - a) / st)); out += [a + (b - a) * (i + 1) / n for i in range(n)]
    return out
def terrain():
    s = Soup(); X = axis([(-18, 1.5), (-9, .5), (-8.2, .36), (-4.8, .46), (4.8, .58), (10, 1.5), (18, 0)])
    Y = axis([(-18, 1.4), (-13, .5), (-7.2, .65), (7.2, .45), (11.4, .22), (12.6, .55), (15, 1.3), (25, 0)]); idx = {}; col = {}
    for i, x in enumerate(X):
        for j, y in enumerate(Y):
            if abs(x) < 4.7 and abs(y) < 7.0: continue
            far = abs(x) > 10 or y > 15 or y < -13; q = 0 if far else 0.09
            px, py = x + q * n2(x, y, 3.1, 1), y + q * n2(x, y, 3.1, 8); z = H(px, py)
            idx[i, j] = s.vert((px, py, z)); t = 0.5 + 0.8 * n2(px, py, 0.55, 4) + 0.35 * n2(px, py, 1.7, 6)
            c = mix(ASH_LO, ASH_HI, cl(t)); e = 0.25
            sl = math.hypot(H0(px + e, py) - H0(px - e, py), H0(px, py + e) - H0(px, py - e)) / (2 * e)
            col[i, j] = mix(c, BAS_DEEP, 0.75 * ss(0.5, 1.8, sl))
    for i in range(len(X) - 1):
        for j in range(len(Y) - 1):
            k = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(q in idx for q in k) and not (all(river(s.v[idx[q]][0], s.v[idx[q]][1]) < -.5 for q in k) and Y[j] < 11): s.face([idx[q] for q in k], [col[q] for q in k], smooth=True)
    return s.build("terrain")

# ---- lava -----------------------------------------------------------------------------------------------------
# Water.shader draws its own moving cracks, so the Water mesh is only a clean hot sheet. Big smooth cells float just above it
# in Ground; the bright cracks are the live sheet showing between them.
FALL = Vector((-3.2, 11.25))
def sheet(s, line, z, across=6, glow=.85):
    rows = []; line = [Vector(p) for p in line]
    for i, p in enumerate(line):
        d = (line[min(len(line) - 1, i + 1)] - line[max(0, i - 1)]).xy.normalized(); nrm = Vector((-d.y, d.x)); row = []
        for k in range(across + 1):
            t = -1 + 2 * k / across; q = p.xy + nrm * t * (p.z + .32); hot = 1 - ss(.6, 3.2, (q - FALL).length)
            row.append((s.vert((q.x, q.y, z)), mix(mix("FF8C1E", "F07414", ss(.6, 1, abs(t))), "FF9E2E", hot), glow))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(across):
            q = [a[k], a[k + 1], b[k + 1], b[k]]; s.face([v[0] for v in q], [v[1] for v in q], [v[2] for v in q], smooth=True)
def face_up(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    for f in bm.faces:
        if f.normal.z < 0: f.normal_flip()
    bm.to_mesh(o.data); bm.free(); return o
def water():
    s = Soup(); sheet(s, MAIN[::2] + MAIN[-1:], LAVA_Z); sheet(s, SIDE[::2] + SIDE[-1:], LAVA_Z, 4); return face_up(s.build("Water"))
def scatter(test, box_, gap, seed, tries=40000):
    q = random.Random(seed); out = []
    for _ in range(tries):
        p = Vector((q.uniform(box_[0], box_[1]), q.uniform(box_[2], box_[3])))
        if test(p) and all((p - o).length > gap for o in out): out.append(p)
    return out
def cell(c, pts, reach):
    """Bisector planes of the Voronoi cell around c: (unit direction, distance)."""
    return [((o - c).normalized(), (o - c).length / 2) for o in pts if o is not c and (o - c).length < reach]
def cell_ring(planes, inset, n, a0, rmax):
    """Outline of a cell with generously rounded corners (soft minimum of the plane distances)."""
    out = []
    for i in range(n):
        a = a0 + 2 * math.pi * i / n; d = Vector((math.cos(a), math.sin(a))); k = (1 / rmax) ** 20
        for m, w in planes:
            e = d.dot(m) / max(.03, w - inset)
            if e > 0: k += e ** 20
        out.append(d * k ** (-1 / 20))
    return out
HOTP, WARMP, DARKP = ("FF9A22", "E4500C", "F2690F"), ("F0701A", "B4300C", "C93E0E"), ("E85A14", "4A2028", "3B2C3A")   # edge, shoulder, heart
def plate(s, put, planes, kind, n, seed, inset=.05, rmax=.75, lift=1.0):
    """One floating cell. put(offset, height) maps it to the surface."""
    q = random.Random(seed); a0 = q.random() * 6; e, m, h = kind; dark = kind is DARKP; tone = q.uniform(.94, 1.07); gl = (.58, .28, .26) if dark else (.62, .44, .40)
    R0 = cell_ring(planes, inset, n, a0, rmax); H_ = (.012, .075, .11) if dark else (.012, .035, .045)
    rings = [[put(p * k, z * lift) for p in R0] for k, z in zip((1, .90, .60) if dark else (1, .87, .52), H_)]
    for a, b, ca, cb, ga, gb in ((rings[0], rings[1], e, m, gl[0], gl[1]), (rings[1], rings[2], m, h, gl[1], gl[2])):
        ia, ib = [s.vert(v) for v in a], [s.vert(v) for v in b]; ca, cb = shade(ca, tone), shade(cb, tone)
        for i in range(n): j = (i + 1) % n; s.face([ia[i], ia[j], ib[j], ib[i]], [ca, ca, cb, cb], [ga, ga, gb, gb], smooth=not dark)
    s.face([s.vert(v) for v in rings[2]], shade(mix(h, "5C4A58", .35) if dark else h, tone), gl[2], smooth=not dark)
def lava_cells(s, lines, zf, box_, gap, seed, n=12, limit=.2):
    pts = scatter(lambda p: river(p.x, p.y, lines) < limit and not (abs(p.x) < 4.75 and abs(p.y) < 7.2), box_, gap, seed); q = random.Random(seed)
    for i, c in enumerate(pts):
        d = (c - FALL).length if zf == LAVA_Z else 9
        if d < .72: continue                                                                    # white-hot under the fall
        k = ss(.7, 3.4, d); edge = river(c.x, c.y, lines); r = q.random(); kind = DARKP if r < .10 + .20 * k * (d > 1.7) else WARMP if r < .30 + .22 * k or edge > -.2 else HOTP
        plate(s, lambda o, h, c=c: (c.x + o.x, c.y + o.y, zf + h), cell(c, pts, gap * 3.2), kind, n, seed * 100 + i, lerp(.07, .03, k), gap * 1.3)
def lava_fall():
    """The curtain under the basalt brow, its long cooled tongues and the boiling foot. Static, so it lives in Ground."""
    s = Soup(); L = 3.5; W = 1.04
    def at(u, v, h=0.0):                                                                       # u across -1..1, v down 0..1
        x = u * W * (1 + .06 * v * v); y = 12.22 - .72 * math.sin(min(1, v * 1.25) * math.pi / 2) - .20 * (1 - u * u); return (FALL.x + x, y - h * .9, 2.16 - (2.16 - LAVA_Z + .06) * v ** 1.25 + h * .45)
    rows = [[(s.vert(at(-1 + k / 4, i / 12)), mix(mix("FF9A26", "F47A18", ss(.6, 1, abs(-1 + k / 4))), "FFC447", ss(.62, 1, i / 12))) for k in range(9)] for i in range(13)]
    for a, b in zip(rows, rows[1:]):
        for k in range(8): v = [b[k], b[k + 1], a[k + 1], a[k]]; s.face([t[0] for t in v], [t[1] for t in v], .95, smooth=True)
    sq = .20; q = random.Random(5); pts = [Vector((x + q.uniform(-.05, .05), .02 + (r + (k % 2) * .5) * .27 + q.uniform(-.02, .02))) for k, x in enumerate((-.90, -.46, 0, .46, .90)) for r in range(3)]   # braided rows
    for i, c in enumerate(pts):
        v0 = c.y / (L * sq); kind = DARKP if i in (3, 13) else WARMP if v0 < .30 or q.random() < .28 else HOTP
        if v0 > .93: continue
        def put(o, h, c=c): return at(max(-1.0, min(1.0, (c.x + o.x) / W)), max(0, min(1, (c.y + o.y) / (L * sq))), h + .02)
        plate(s, lambda o, h: put(Vector((o.x, -o.y)), h), [(Vector((m.x, -m.y)), w) for m, w in cell(c, pts, 1.3)], kind, 14, 700 + i, lerp(.018, .034, v0), 1.2, 1.1)
    o = [s.build("fall")]
    for x, y, r, c in ((-.92, .0, .24, "FFAE36"), (-.42, -.20, .36, "FFC84E"), (.22, -.24, .40, "FFD462"), (.80, -.06, .28, "FFB840")): o.append(ball(r, (FALL.x + x, FALL.y + .16 + y, LAVA_Z), c, (1.3, .95, .42), 2, glow=.8))
    return o

# ---- basalt columns -----------------------------------------------------------------------------------------------
def column(s, x, y, r, z0, z1, tone=1.0, tilt=0.03, rot=0.0, full=False, top=None):
    """full keeps the back faces: obstacles are spun to any heading by the engine, scenery never is."""
    a = [rot + math.pi / 6 + i * math.pi / 3 for i in range(6)]; dx, dy = R.uniform(-tilt, tilt), R.uniform(-tilt, tilt)
    P = lambda k, z, tl=1: [(x + math.cos(t) * r * k, y + math.sin(t) * r * k, z + tl * (math.cos(t) * dx + math.sin(t) * dy)) for t in a]
    b = min(0.055, r * 0.2); lo, hi, tp = P(1, z0, 0), P(1, z1 - b), P(1 - b / r, z1); c = shade(top or BAS_TOP, tone); e = shade(BAS_EDGE, tone)
    sd, dp = shade(BAS_SIDE, tone), BAS_DEEP; s.poly(tp, c)
    if (z1 - z0) > 1.5: mid = P(1, z1 - b - 0.9, 0)
    else: mid = None
    for i in range(6):
        j = (i + 1) % 6; ny = math.sin((a[i] + a[i] + math.pi / 3) / 2)
        if ny > 0.75 and not full: continue
        s.poly([hi[i], hi[j], tp[j], tp[i]], e)
        if mid: s.poly([mid[i], mid[j], hi[j], hi[i]], [mix(sd, dp, .45)] * 2 + [sd] * 2); s.poly([lo[i], lo[j], mid[j], mid[i]], [dp] * 2 + [mix(sd, dp, .45)] * 2)
        else: s.poly([lo[i], lo[j], hi[j], hi[i]], [dp, dp, sd, sd])
def cluster(s, cx, cy, rad, r, peak, squash=1.0, rot=0.0, keep=0.92, cap=9.0, power=1.0, seed=0):
    """Causeway: hex lattice whose heights rise to the middle in broken steps."""
    n = int(rad / r) + 2; w = r * math.sqrt(3) * 1.015
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            u, v = (i + (j % 2) / 2) * w, j * r * 1.5 * 1.015; d = math.hypot(u, v / squash) / rad + 0.22 * n2(u + cx, v + cy, 1.1, seed)
            if d > 1 or R.random() > keep: continue
            x, y = cx + u * math.cos(rot) - v * math.sin(rot), cy + u * math.sin(rot) + v * math.cos(rot)
            if abs(x) < 5.05 + r and abs(y) < 7.45 + r: continue
            if river(x, y) < -0.1 and y < 12: continue
            if y > 11 and river(x, y, (UPPER,)) < r * 0.8: continue
            g = H0(x, y); z = g + peak * (1 - d) ** power * R.uniform(.72, 1.12) + R.uniform(0.05, 0.14)
            column(s, x, y, r, min(g, H(x, y)) - 0.35, min(z, cap), R.uniform(.88, 1.12), rot=rot)

# ---- board --------------------------------------------------------------------------------------------------------
def clip(poly, w, h):
    for ax, sg, lim in ((0, 1, w), (0, -1, w), (1, 1, h), (1, -1, h)):
        out = []
        for p, q in zip(poly, poly[1:] + poly[:1]):
            a, b = sg * p[ax] - lim, sg * q[ax] - lim
            if a <= 0: out.append(p)
            if a * b < 0: t = a / (a - b); out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        poly = out
        if not poly: return []
    return poly
def board():
    """Dead flat honeycomb pavement. Joints and inlays are painted into cut geometry, so nothing overlaps."""
    s = Soup(); r = 0.80; w = r * math.sqrt(3); W, D = 4.56, 6.96; q = random.Random(3)
    def band(x, y, k0, k1, c):
        for i in range(6):
            a, b = math.pi / 6 + i * math.pi / 3, math.pi / 6 + (i + 1) * math.pi / 3; ring_ = lambda k, t: (x + math.cos(t) * r * k, y + math.sin(t) * r * k)
            p = clip([ring_(k0, a), ring_(k0, b), ring_(k1, b), ring_(k1, a)] if k1 > 0 else [ring_(k0, a), ring_(k0, b), (x, y)], W, D)
            if len(p) > 2: s.poly([(*v, 0) for v in p], c)
    for j in range(-7, 8):
        for i in range(-5, 6):
            x, y = (i + (j % 2) / 2) * w, j * r * 1.5; t = cl(0.5 + 0.9 * n2(x, y, 0.33, 2) + q.uniform(-.22, .22))
            c = mix(BOARD_LO, BOARD_HI, t); band(x, y, 1, .955, GROUT)
            if (i, j) in ((0, 0),) or (j % 4 == 0 and i % 2 == 0 and abs(i) < 3): band(x, y, .955, .74, c); band(x, y, .74, .68, mix(c, GROUT, .7)); band(x, y, .68, 0, shade(c, 1.02))
            else: band(x, y, .955, .90, shade(c, 1.045)); band(x, y, .90, 0, c)
    return s.build("board")
RUNES = [[(0, -1, 0, 1), (0, 1, .6, .4), (0, .2, .6, -.4)], [(-.5, -1, -.5, 1), (.5, -1, .5, 1), (-.5, .4, .5, -.4)], [(0, -1, 0, 1), (-.6, .3, 0, 1), (.6, .3, 0, 1)],
         [(-.5, -1, .5, 0), (.5, 0, -.5, 1)], [(0, -1, 0, 1), (-.55, -.45, .55, .45)], [(-.55, -1, 0, 0), (.55, -1, 0, 0), (0, 0, 0, 1)], [(-.5, 0, 0, 1), (0, 1, .5, 0), (.5, 0, 0, -1), (0, -1, -.5, 0)]]
def rune(s, x, y, z, size, k, rot=0.0, wd=0.03):
    for i, (x0, y0, x1, y1) in enumerate(RUNES[k % len(RUNES)]):
        a, b = Vector((x0, y0)) * size, Vector((x1, y1)) * size; d = (b - a).normalized(); n = Vector((-d.y, d.x)) * wd; a -= d * wd * .6; b += d * wd * .6
        s.poly([(x + p.x * math.cos(rot) - p.y * math.sin(rot), y + p.x * math.sin(rot) + p.y * math.cos(rot), z + i * .005) for p in (a - n, b - n, b + n, a + n)], "F0701A", .5)
def rim(s):
    out = [box(b, a, RIM_LO, bevel=0) for b, a in (((9.9, .44, .3), (0, -7.15, -.13)), ((9.9, .44, .3), (0, 7.15, -.13)), ((.44, 14, .3), (-4.75, 0, -.13)), ((.44, 14, .3), (4.75, 0, -.13)))]; Z = 0.11; k = 0
    def slab(x, y, lx, ly, carved, rot):
        nonlocal k
        t = R.uniform(.93, 1.07); o = box((lx - .035, ly, .34), (x, y, Z - .17), shade(RIM, t), bevel=.045); paint_where(o, lambda c, n: .3 < n.z < .95, shade(RIM_HI, t)); paint_where(o, lambda c, n: n.z < .3, RIM_LO); out.append(o)
        if carved:
            a, b = (.30, .165) if lx >= ly else (.165, .30)
            s.poly([(x - a, y - b, Z + .012), (x + a, y - b, Z + .012), (x + a, y + b, Z + .012), (x - a, y + b, Z + .012)], "352D44"); rune(s, x, y, Z + .024, .115, k, rot); k += 3
    n = 10
    for i in range(n):
        for sg in (-1, 1): slab(-4.5 + 9 * (i + .5) / n, sg * 7.15, 9 / n, .5, i % 2 == (0 if sg < 0 else 1), 0)
    n = 15
    for i in range(n):
        for sg in (-1, 1): o = slab(sg * 4.75, -6.9 + 13.8 * (i + .5) / n, .5, 13.8 / n - .035, i % 2 == 1, 0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = lathe([(.42, -.4), (.42, .12), (.36, .18), (.34, .18)], (sx * 4.86, sy * 7.26, 0), RIM, 6, (0, 0, 30), smooth=False); paint_where(c, lambda c, n: n.z > .3, RIM_HI); out.append(c)
            rune(s, sx * 4.86, sy * 7.26, .194, .16, 6, 0, .035)
    return out
def board_cliff(s):
    r = .30; w = r * math.sqrt(3)
    for row, (off, lo, hi) in enumerate(((.02, -.24, -.16), (.42, -.62, -.28), (.80, -1.05, -.62))):
        for sg in (-1, 1):
            if sg > 0 and row > 0: continue
            n = int((9.6 + off) / w)
            for i in range(n + 1):
                x = -n * w / 2 + (i + (row % 2) / 2) * w
                if row and (n2(x, row, .8, 3) < -.12 * (3 - row) or abs(x - 1.9) < 1.05): continue
                column(s, x, sg * (7.2 + off), r, -1.7, R.uniform(lo, hi), R.uniform(.88, 1.1))
            n = int(14.2 / (r * 1.5))
            for i in range(n + 1):
                y = -7.1 + i * r * 1.5
                if row and n2(y, sg * 4, .7, row) < (-.05 if row == 1 else .08): continue
                column(s, sg * (4.78 + off + (i % 2) * .12), y, r, -1.7, R.uniform(lo, hi), R.uniform(.88, 1.1))

# ---- props --------------------------------------------------------------------------------------------------------
def shard(s, x, y, z, h, r, lean=(0, 0), rot=0.0, bright=1.0):
    """Obsidian blade: five facets, glassy light-to-dark steps."""
    n = 5; cols = ["1C1726", "9C94AE", "453C5A", "29223A", "17121F"]; tip = (x + lean[0] * h, y + lean[1] * h, z + h)
    A = [rot + i * 2 * math.pi / n for i in range(n)]; lo = [(x + math.cos(a) * r * .72, y + math.sin(a) * r * .72, z - .2) for a in A]
    sh = [(x + lean[0] * h * .62 + math.cos(a) * r, y + lean[1] * h * .62 + math.sin(a) * r, z + h * R.uniform(.52, .70)) for a in A]
    for i in range(n):
        j = (i + 1) % n; m = (A[i] + math.pi / n); lx = math.cos(m) * .62 - math.sin(m) * .78     # light from the right front
        c = shade(cols[1] if lx > .75 else cols[2] if lx > .2 else cols[3] if lx > -.4 else cols[0], bright)
        s.poly([lo[i], lo[j], sh[j], sh[i]], [shade(c, .55)] * 2 + [c] * 2); s.poly([sh[i], sh[j], tip], [c, c, shade(c, 1.35)])
def shards(s, x, y, size, n=5, seed=0, cap=None):
    q = random.Random(seed); z = H(x, y)
    for i in range(n):
        a = i * 2.4 + seed; d = 0 if i == 0 else size * q.uniform(.28, .5); h = size * (1.25 if i == 0 else q.uniform(.45, .85))
        if cap is not None: h = min(h, cap - z)
        shard(s, x + math.cos(a) * d, y + math.sin(a) * d, z, h, size * (.24 if i == 0 else .17), (math.cos(a) * (.1 if i == 0 else .4), math.sin(a) * (.1 if i == 0 else .3)), a)
def tree(x, y, size, seed, leaves=1.0, z=None):
    """Charred, twisted and wide, with tufts of ember leaves at the tips."""
    q = random.Random(seed); z = H(x, y) - .06 if z is None else z; out = []; S = size; O = Vector((x, y, z)); L = Soup()
    def limb(p, r, tp, sides):
        t = tube([O + Vector(v) * S for v in p], r * S, BARK, sides, tp); gradient(t, .75, 1.15); paint_where(t, lambda c, n: n.z > .35 or (n.x > .5 and n.y < 0), BARK_HI); out.append(t)
    sg = 1 if q.random() > .5 else -1; T = [(0, 0, 0), (.10 * sg, -.03, .22), (-.03 * sg, .02, .44), (.09 * sg, .0, .66), (.02 * sg, .02, .86)]; limb(T, .125, .5, 7); tips = [T[-1]]
    for i in range(5): a = q.random() * .6 + i * 1.257; c, n = math.cos(a), math.sin(a); limb([(c * .34, n * .32, -.02), (c * .15, n * .15, .07), (0, 0, .20)], .035, 1.9, 4)
    for i in range(6):
        a = seed + i * 2.4; b = Vector(T[2 + i % 3]); l = q.uniform(.42, .62) * (1 - .12 * (i % 3)); d = Vector((math.cos(a), math.sin(a) * .85, 0)); side = Vector((-d.y, d.x, 0)) * .09 * (-1) ** i
        m = b + d * l * .45 + side + Vector((0, 0, .02)); e = b + d * l + Vector((0, 0, .20 + .1 * q.random())); limb([b, m, e], .058, .3, 5); tips.append(e)
        k = m + (d * .4 + side * 3.5) * .5 + Vector((0, 0, .12)); limb([m, k], .03, .3, 4); tips.append(k)
    for i, e in enumerate(tips):
        if q.random() > leaves * .56: continue
        c0 = O + Vector(e) * S; R0 = S * q.uniform(.16, .23)
        for k in range(12):
            h = 1 - (k + .5) / 12 * 1.2; w = math.sqrt(max(0, 1 - h * h)); a = k * 2.39996 + i; n = Vector((math.cos(a) * w, math.sin(a) * w, h)); c = c0 + Vector((n.x * R0, n.y * R0, n.z * R0 * .7))
            o_ = Vector((math.cos(a), math.sin(a), -.35 - .3 * w)).normalized(); s_ = o_.cross(Vector((0, 0, 1))).normalized(); ln, wd = S * q.uniform(.085, .13), S * .052; up = n * S * .03
            t = cl(.30 + .5 * h + .22 * n.x - .1 * n.y + q.uniform(-.22, .22)); cc = ramp([(0, "48141A"), (.4, "8E2618"), (.75, "C94A16"), (1, "F58A2C")], t)
            pts = [c - o_ * ln * .7, c - s_ * wd + up, c + o_ * ln, c + s_ * wd + up]; dk = shade(cc, .72)
            if (pts[1] - pts[0]).cross(pts[2] - pts[0]).z < 0: pts = [pts[0], pts[3], pts[2], pts[1]]
            v = [L.vert(p) for p in pts]; L.face([v[0], v[1], v[2]], [dk, cc, shade(cc, 1.15)], .10 + .12 * t, .35); L.face([v[0], v[2], v[3]], [dk, shade(cc, 1.05), dk], .10 + .12 * t, .35)
        out.append(ball(R0 * .74, c0, "3E1218", (1, 1, .62), 1, smooth=False, sway=.35))
    for i in range(7):                                                                         # fallen embers
        a = q.random() * 6.28; d = S * q.uniform(.3, .85); fx, fy = x + math.cos(a) * d, y + math.sin(a) * d; fz = H(fx, fy) + .045
        if river(fx, fy) > .3 and not (abs(fx) < 5.1 and abs(fy) < 7.5): L.poly([(fx - .07, fy, fz), (fx, fy - .045, fz + .01), (fx + .08, fy, fz), (fx, fy + .045, fz + .01)], q.choice(("C94A16", "8E2618", "F58A2C")), .2)
    return out + ([L.build("leaves")] if L.f else [])
def fissure(s, x, y, ang, length, seed, fork=True):
    """Glowing crack in the ash, draped on the terrain."""
    q = random.Random(seed); pts = [Vector((x, y))]; a = ang
    while len(pts) < length / .17: a += q.uniform(-.55, .55); a = lerp(a, ang, .3); pts.append(pts[-1] + Vector((math.cos(a), math.sin(a))) * .17)
    n = len(pts)
    if fork: m = pts[n // 2]; fissure(s, m.x, m.y, ang + (.9 if seed % 2 else -.9), length * .45, seed + 50, False)
    for lay, (w, dz, col, gl) in enumerate(((.12, .028, "1A1018", .27), (.026, .042, "E85A12", .45))):
        rows = []
        for i, p in enumerate(pts):
            d = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized(); nn = Vector((-d.y, d.x)) * w * (math.sin(math.pi * (i + .3) / (n - .4)) ** .6 + .05); rows.append([(*(p + k * nn), H(*(p + k * nn)) + dz) for k in (-1, 1)])
        for u, v in zip(rows, rows[1:]): s.poly([u[0], v[0], v[1], u[1]], col, gl)
def brazier(x, y, z, k=1.0, post=0.3):
    o = [cyl(.15 * k, .10 * k, post * k, (x, y, z), SPIRE_LO, 6), lathe([(.08 * k, 0), (.21 * k, .10 * k), (.25 * k, .17 * k), (.19 * k, .17 * k), (.17 * k, .12 * k)], (x, y, z + post * k - .02), IRON, 10)]
    o[1] = paint_where(o[1], lambda c, n: n.z > .5, "8E7466"); zf = z + (post + .10) * k; o.append(ball(.165 * k, (x, y, zf), "E8480C", (1, 1, .5), 1, glow=.7))
    for a, r, h, c in ((0, .10, .30, "FF8A14"), (2.1, .075, .21, "FF6A10"), (4.2, .075, .24, "FFC53A")):
        d = 0 if a == 0 else .075 * k; o.append(lathe([(.03 * k, 0), (r * k, h * k * .3), (r * .55 * k, h * k * .65), (.004, h * k)], (x + math.cos(a) * d, y + math.sin(a) * d - .01, zf + .02), c, 6, glow=.9, sway=.5))
    return o
def slit(x, y, z, h=.34, w=.10): return [prism([(-w * .9, -.05), (w * .9, -.05), (w * .9, h * .7), (0, h * 1.22), (-w * .9, h * .7)], .05, (x, y, z), SPIRE_HI), prism([(-w / 2, 0), (w / 2, 0), (w / 2, h * .65), (0, h), (-w / 2, h * .65)], .05, (x, y - .02, z), "FF9A2E", glow=.9)]
def spire(x, y, z, r, h, seed, broken=True):
    """Dark ribbed tower with a clawed crown. Broken ones end in a jagged wall."""
    q = random.Random(seed); o = [lathe([(r * 1.45, -.4), (r * 1.4, .12), (r * 1.18, .22), (r, .30), (r * .84, h * .55), (r * .80, h * .72)], (x, y, z), SPIRE, 8, (0, 0, 22.5), smooth=False)]
    gradient(o[0], .72, 1.12); paint_where(o[0], lambda c, n: .3 < n.z < .95, SPIRE_HI)
    for i in range(8):
        a = math.radians(45 * i); c, sn = math.cos(a), math.sin(a)
        if sn > .8: continue
        if i % 2 == 1 or i == 6: pass
        b = tube([(x + c * r * 1.36, y + sn * r * 1.36, z - .1), (x + c * r * 1.02, y + sn * r * 1.02, z + h * .3), (x + c * r * .84, y + sn * r * .84, z + h * .70)], r * .14, SPIRE_LO, 4, .7) if i != 6 else None
        if b: gradient(b, .85, 1.5); o.append(b)
    o.append(lathe([(r * .80, 0), (r * 1.12, .16 * r / .6), (r * 1.12, .30 * r / .6), (r * .95, .34 * r / .6)], (x, y, z + h * .70), SPIRE_LO, 8, (0, 0, 22.5), smooth=False)); paint_where(o[-1], lambda c, n: n.z > .5, SPIRE_HI); zt = z + h * .70 + .30 * r / .6
    if broken:
        for i in range(8):
            a = math.radians(45 * i + 22.5); hh = (.75 if i in (1, 2, 3) else .28) * r * q.uniform(.6, 1.5); t = box((r * .30, r * .66, hh), (x + math.cos(a) * r * .86, y + math.sin(a) * r * .86, zt + hh / 2), SPIRE, (q.uniform(-4, 4), q.uniform(-6, 6), 45 * i + 22.5), .03, .8); paint_where(t, lambda c, n: n.z > .4, SPIRE_HI); o.append(t)
        o.append(cyl(r * .72, r * .72, .02, (x, y, zt + .03), "2A2236", 8))
    else:
        for i in range(6):
            a = 60 * i + 30; ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a)); fang = [(.62, 0), (1.12, 0), (1.34, .5), (1.24, 1.0), (.80, 1.55), (1.0, .95), (.98, .5)]
            b = prism([(u * r, v * r) for u, v in fang], r * .20, (x, y, zt - .04), SPIRE, (0, 0, a)); gradient(b, .8, 1.7); o.append(b)
        o.append(lathe([(r * .62, 0), (r * .55, .2 * r), (r * .12, 1.15 * r), (.005, 1.6 * r)], (x, y, zt), SPIRE, 8, smooth=False)); gradient(o[-1], .8, 1.25)
        o.append(lathe([(r * .74, 0), (r * .78, .07), (r * .66, .1)], (x, y, zt), "FF7A18", 10, glow=.8))
    return o + slit(x, y - r * .95, z + h * .40, h * .13, r * .24) + slit(x - r * .05, y - r * 1.10, z + h * .14, h * .11, r * .24)
def boulder(x, y, r, seed, col=BAS_SIDE, z=None, bev=0):
    """Chiselled block: bevelled convex hull."""
    q = random.Random(seed); bm = bmesh.new()
    for i in range(13):
        a = i * 2.39996; h = 1 - 2 * (i + .5) / 13; w = math.sqrt(1 - h * h); k = q.uniform(.85, 1.15); bm.verts.new((math.cos(a) * w * r * 1.15 * k, math.sin(a) * w * r * k, max(-.35, min(.62, h)) * r * q.uniform(.9, 1.1)))
    g = bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(14), verts=bm.verts, edges=bm.edges); from kf import _object, _bevel; _bevel(bm, bev)
    b = _object(bm, "boulder", mix(col, BAS_TOP, .5), (x, y, (H(x, y) if z is None else z) + r * .30), (0, 0, q.uniform(0, 360)), 0, 0, False); gradient(b, .6, 1.15)
    return paint_where(b, lambda c, n: n.z > .62, mix(BAS_TOP, BAS_EDGE, .45))
def stairs():
    o = []; x = 1.9
    for i in range(5):
        t = box((1.62 + i * .07, .40, .5), (x, -7.58 - i * .33, -.30 - i * .17), shade(RIM, 1.02 - .05 * i), bevel=.035); paint_where(t, lambda c, n: .3 < n.z < .95, RIM_HI); o.append(t)
    for sg in (-1, 1): p = lathe([(.30, -1.4), (.30, -.02), (.24, .05), (.22, .05)], (x + sg * 1.08, -7.82, 0), RIM_LO, 6, smooth=False); gradient(p, .55, 1.35); o += [p, brazier(x + sg * 1.08, -7.82, .05, .92, .10)]
    return o
def flagstones(pts):
    o = []
    for i, (x, y) in enumerate(pts): o.append(lathe([(.34, -.2), (.34, .05), (.29, .085)], (x, y, H(x, y) + .02), shade(RIM, R.uniform(.9, 1.1)), 6, (R.uniform(-3, 3), R.uniform(-3, 3), R.uniform(0, 60)), smooth=False)); paint_where(o[-1], lambda c, n: .3 < n.z < .97, RIM_HI)
    return o
def arch(x, y, z, k):
    """Broken gateway: two piers, half a lintel."""
    o = []
    for sg, h in ((-1, 1.5), (1, 1.05)):
        p = box((.42 * k, .42 * k, h * k), (x + sg * .72 * k, y, z + h * k / 2), SPIRE, (0, sg * 2, 0), .04, .86); gradient(p, .7, 1.15); o += [p, box((.54 * k, .54 * k, .14 * k), (x + sg * .72 * k, y, z + .05), SPIRE_LO, bevel=.03)]
    o.append(box((1.05 * k, .46 * k, .26 * k), (x - .42 * k, y, z + 1.6 * k), SPIRE_HI, (0, 5, 0), .05)); o.append(box((.6 * k, .4 * k, .26 * k), (x + .75 * k, y - .75 * k, z + .08), SPIRE, (12, 8, 35), .05)); return o

# ---- composition ---------------------------------------------------------------------------------------------------
def clean_runes(ob):
    a = ob.data.color_attributes["Col"]; uv = ob.data.uv_layers["Data"]
    for i in range(len(ob.data.loops)):
        if abs(uv.data[i].uv[1] - .5) < 1e-4: a.data[i].color_srgb = (*rgb("F0701A"), 0)
def rocks():
    out = []
    s = Soup()                                                                                 # A: broken causeway stack
    for i, (u, v, h) in enumerate(((0, .12, 1.85), (.5, .3, 1.35), (-.5, .22, 1.5), (.27, -.32, 1.05), (-.27, -.34, .72), (.02, .62, 1.2), (.62, -.22, .55), (-.66, -.2, .42), (.0, -.72, .30), (-.55, .62, .7), (.52, .66, .62))): column(s, u, v, .30, 0, h, 1.12 - .02 * i, .05, full=True, top="70677F")
    a = [s.build("a")] + [boulder(x, y, r, 5 + i, z=0, bev=.025) for i, (x, y, r) in enumerate(((.72, -.55, .2), (-.62, -.66, .16), (.78, .12, .13), (-.86, .12, .12), (.33, -.86, .11)))]; out.append((a, "Rock_A"))
    s = Soup()                                                                                 # B: obsidian crown
    for x, y, h, r, lx, ly, t in ((0, .1, 1.95, .34, .05, 0, .3), (.42, .0, 1.25, .25, .30, -.04, 1), (-.42, .05, 1.4, .27, -.26, 0, 2), (.12, -.40, .95, .22, .1, -.30, .8), (-.30, -.42, .7, .19, -.25, -.3, 2.4), (.60, -.38, .6, .16, .4, -.3, 1.7), (-.05, .5, 1.2, .24, 0, .2, 0)): shard(s, x, y, .1, h - .1, r, (lx, ly), t, 1.15)
    b = [s.build("b")] + [boulder(math.cos(t) * .66, math.sin(t) * .62, r, i, z=0, bev=.025) for i, (t, r) in enumerate(((-2.4, .30), (-1.5, .27), (-.6, .32), (.4, .3), (2.8, .33), (1.6, .3)))] + [boulder(0, -.12, .44, 9, z=0, bev=.025)]; out.append((b, "Rock_B"))
    s = Soup(); c = []                                                                          # C: fallen rune monolith on a lava-veined boulder
    m = box((.72, .46, 1.55), (.05, .1, .82), SPIRE, (-7, 6, -8), .07, .72); gradient(m, .7, 1.2); paint_where(m, lambda c, n: n.z > .4, SPIRE_HI); c.append(m)
    M = Matrix.Translation((.05, .1, .82)) @ Euler([math.radians(t) for t in (-7, 6, -8)]).to_matrix().to_4x4()
    for z, k in ((.42, 2), (.02, 4), (-.38, 0)):
        g = Soup(); rune(g, 0, 0, 0, .15, k, 0, .032); g = g.build("g"); yy = -.23 * (1 - .28 * (z + .775) / 1.55) - .012; transform(g, M @ Matrix.Translation((0, yy, z)) @ Matrix.Rotation(math.radians(87.6), 4, "X")); c.append(g)
    c += [boulder(math.cos(t) * d, math.sin(t) * d, r, 20 + i, z=0, bev=.025) for i, (t, d, r) in enumerate(((-2.2, .60, .42), (-.7, .62, .38), (.5, .6, .4), (2.6, .62, .42), (1.5, .55, .4), (-1.45, .72, .22), (-1.5, .30, .34)))] + [boulder(.95, -.12, .13, 41, z=0, bev=.025), boulder(-.9, -.15, .15, 42, z=0, bev=.025)]
    out.append((c, "Rock_C")); res = []
    for parts, name in out:
        o = join(parts, name)
        for v in o.data.vertices: v.co.z = max(0, v.co.z)
        k = 1 / max(math.hypot(v.co.x, v.co.y) for v in o.data.vertices)
        for v in o.data.vertices: v.co.x *= k; v.co.y *= k
        o.data.update(); ao(o, .5, .45, 24); clean_runes(o); res.append(o)
    return res

def scenery():
    s = Soup(); o = []
    o += rim(s); board_cliff(s)
    # back left: the big basalt cliff that frames the lava fall
    for cx, cy, rad, r, pk, sq, cap in ((-4.75, 11.2, .75, .30, 1.5, .8, 9), (-1.85, 11.2, .62, .28, 1.2, .8, 9), 
        (-8.6, 9.8, 1.9, .46, 1.9, .8, 9), (-1.3, 9.0, .9, .24, .55, .6, 9),
        # front: low islands, all below the board line
        (4.6, -9.3, 1.45, .30, 1.25, .8, .5), (-1.3, -8.75, .75, .22, .55, .6, .4), (-5.6, -10.7, 1.5, .34, 1.2, .8, .45), (.95, -11.6, .8, .26, .75, .8, .2),
        # flanks (tablets)
        (6.6, 6.6, 1.0, .30, 1.1, 1.2, 9), (6.7, -1.0, .85, .27, .9, 1.3, 9), (-9.3, 2.6, 1.6, .42, 1.6, 1.1, 9), (-9.4, -5.4, 1.5, .38, 1.2, 1, 9), (11.2, 2.4, 1.9, .46, 1.9, 1, 9), (10.8, -4.2, 1.3, .38, 1.2, 1, 9), (10.3, 10.6, 2.0, .48, 2.0, .8, 9), (-13, -1, 2.0, .55, 1.9, 1, 9), (8.0, -11, 1.5, .4, .9, .8, .4), (-10.5, -11, 1.7, .42, .9, .8, .4)): cluster(s, cx, cy, rad, r, pk, sq, .2 * cx, cap=cap, seed=cx)
    for row in range(3):                                                                       # the wall behind the fall
        for i in range(-13, 8):
            r_ = .40; x = -3.2 + (i + (row % 2) / 2) * r_ * math.sqrt(3) * 1.01; y = 11.55 + row * r_ * 1.52 + (0 if x < -.5 else .9 * ss(-.5, 2.5, x))
            if abs(x + 3.2) < 1.08 + r_ * .6:                                                  # the brow: hanging columns that hide where the fall begins
                if row: column(s, x, y - .06, r_, (2.02 if row == 1 else 2.3) + R.uniform(-.14, .14), (2.62, 3.15)[row - 1] + R.uniform(-.12, .16), R.uniform(.95, 1.15))
                continue
            t = (1.1, 1.9, 2.75)[row] + .75 * n2(x, row, .9, 2) + R.uniform(-.15, .15) + .55 * (1 - ss(1.4, 2.4, abs(x + 3.2))); column(s, x, y, r_, -1.4, t, R.uniform(.85, 1.15))
    for i, (x, y, a, l) in enumerate(((-.9, 9.75, .5, 1.5), (1.0, 8.75, -.3, 1.3), (4.9, 8.1, .2, 1.4), (-1.0, -8.35, -.5, 1.3), (.55, -8.9, -1.2, 1.2), (3.2, -9.75, -.9, 1.1), (6.0, -5.0, 1.3, 1.6), (5.9, 1.9, 1.2, 1.5), (-9.0, 4.1, .4, 1.8), (-8.9, -1.9, 2.6, 1.5), (10.0, -2.9, .3, 1.8), (10.1, 3.9, 1.0, 1.6))): fissure(s, x, y, a, l, i)
    lava_cells(s, (MAIN,), LAVA_Z, (-9.3, 1.6, -13.4, 11.9), .74, 1); lava_cells(s, (SIDE,), LAVA_Z, (6.8, 14.5, -11.2, 9.5), 1.05, 2, 9)
    up = Soup(); sheet(up, UPPER[2:], TOP_Z + .02, 3); o.append(face_up(up.build("upper"))); lava_cells(s, (UPPER,), TOP_Z + .02, (-5, -2, 13.4, 17), .75, 3, 9)
    for x, y, z, n, sd, cap in ((3.05, -10.4, .85, 5, 1, .5), (-6.9, -9.9, .9, 5, 2, .45), (.1, -9.35, .55, 4, 3, .3), (1.0, 9.6, .95, 6, 4, None), (5.9, 8.4, .9, 5, 5, None), (-5.9, 9.9, .8, 4, 6, None), (6.4, 2.6, .9, 5, 7, None), (-9.0, -.6, 1.2, 6, 8, None), (6.3, -6.0, .8, 5, 9, None), (10.6, -1.0, 1.2, 6, 10, None), (-10.4, 6.0, 1.5, 6, 11, None)): shards(s, x, y, z, n, sd, cap)
    o.append(s.build("soup")); o.append(lava_fall())
    # back right: ruined court
    o += [spire(3.75, 10.75, H(3.75, 10.75), .70, 3.3, 1, False), spire(2.15, 11.2, H(2.15, 11.2), .46, 2.2, 2), spire(5.5, 11.3, H(5.5, 11.3), .52, 2.3, 3), arch(3.4, 9.15, H(3.4, 9.15), .85), brazier(2.3, 8.7, H(2.3, 8.7), 1.25), brazier(4.5, 8.7, H(4.5, 8.7), 1.25)]
    o += flagstones(((3.4, 8.7), (3.1, 8.15), (3.6, 9.6), (2.05, -9.65), (2.35, -10.3), (1.95, -10.9), (2.4, -11.55)))
    o += stairs()
    o += [spire(-10.6, 9.2, H(-10.6, 9.2), .8, 4.4, 4, False), spire(12.6, 5.6, H(12.6, 5.6), .85, 4.4, 5, False), spire(-11.4, -3.2, H(-11.4, -3.2), .6, 2.6, 6), spire(7.0, 4.6, H(7, 4.6), .40, 2.0, 7), arch(-9.6, -8.4, H(-9.6, -8.4), .7)]
    for x, y, k, sd, lv in ((5.55, 9.3, 1.5, 2, 1), (.55, 10.7, 1.75, 5, 1), (-1.0, 10.45, 1.2, 8, .7), (4.1, -8.9, .92, 3, 1), (4.2, -10.9, .98, 6, 1), (-4.2, -11.7, 1.0, 9, 1), (-9.3, 7.4, 1.2, 4, 1), (6.4, -3.6, 1.35, 11, 1), (6.5, .9, 1.4, 12, 1), (6.7, -8.6, .92, 13, 1), (-8.8, -3.2, 1.6, 14, 1), (-8.7, 5.8, 1.7, 15, 1), (10.4, .3, 1.7, 16, 1), (-10.6, -6.6, 1.5, 17, .8), (10.6, -5.6, 1.3, 18, 1), (-8.0, -8.4, .92, 19, 1), (12.6, -1.6, 1.9, 20, .8), (-12.3, 3.6, 2.0, 21, 1)): o.append(tree(x, y, k, sd, lv))
    for i, (x, y, r) in enumerate(((2.95, -9.5, .20), (.75, -9.7, .26), (.45, -10.2, .15), (5.4, -8.1, .3), (-5.4, -9.8, .25), (1.0, 8.4, .24), (-.6, 8.4, .3), (-2.0, 8.5, .24), (4.9, 9.8, .3), (6.7, 9.3, .4), (5.9, 3.8, .3), (6.1, -2.4, .28), (-8.4, 1.0, .4), (-8.5, -6.8, .4), (7.3, 1.6, .35), (10.0, 4.8, .45), (9.6, -2.4, .4), (-5.75, 3.2, .2), (3.4, -12.2, .35), (-2.6, -12.2, .4))): o.append(boulder(x, y, r, i))
    return o

def lava_light(ob, amount=.62):
    """Fakes the light that lava throws on the banks (Ground only)."""
    me = ob.data; a = me.color_attributes["Col"]; uv = me.uv_layers["Data"]; memo = {}
    for l in me.loops:
        if uv.data[l.index].uv[1] > .25: continue
        v = me.vertices[l.vertex_index].co; i = l.vertex_index
        if i not in memo:
            k = 0
            if v.z < .45 and not (abs(v.x) < 5.0 and abs(v.y) < 7.4 and v.z > -.12): k = (1 - ss(-.25, 1.0, river(v.x, v.y))) * (1 - ss(-1.35, .35, v.z))
            k = max(k, .8 * (1 - ss(.75, 1.7, abs(v.x + 3.2))) * ss(10.6, 11.2, v.y) * (1 - ss(12.4, 13, v.y)) * (1 - ss(1.9, 2.7, v.z)))
            memo[i] = k * amount
        k = memo[i]
        if k > .01: c = a.data[l.index].color_srgb; a.data[l.index].color_srgb = (min(1, c[0] + .62 * k), min(1, c[1] + .17 * k), c[2] * (1 - .35 * k), c[3])

CAM, SUN = Vector((0, -15.2, 31.1)), Vector((.379, -.485, .788))
def cull(ob):
    """Scenery only: drops faces that neither the fixed camera nor the sun can meet. Never use it on the obstacles."""
    bm = bmesh.new(); bm.from_mesh(ob.data); dead = [f for f in bm.faces if f.normal.dot((CAM - f.calc_center_median()).normalized()) < -.12 and f.normal.dot(SUN) < .2]
    bmesh.ops.delete(bm, geom=dead, context="FACES"); bm.to_mesh(ob.data); bm.free(); return ob

def standins():
    """Finished towers when they exist, otherwise simple stand-ins."""
    spots = [("Keep", 1, "blue", (-2.6, -5.2)), ("Barracks", 2, "blue", (2.5, -4.6)), ("Keep", 3, "red", (2.5, 4.9)), ("Fortress", 4, "gold", (-2.5, 4.5)), ("Mage", 2, "neutral", (0, .2)), ("Cannon", 1, "purple", (-3.2, -.6))]; out = []
    for kind, t, team, p in spots:
        f = os.path.join(MODELS, "Towers/%s_T%d.fbx" % (kind, t)); got = []
        if os.path.exists(f):
            try:
                before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f, colors_type="SRGB"); got = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
                for o in got: o.data.transform(o.matrix_world); o.matrix_world = Matrix(); o.data.color_attributes[0].name = "Col"
            except Exception as e: print("import failed", f, e); got = []
        if not got:
            h = .5 + .28 * t; r = .42 + .03 * t; got = [join(plinth(t) + [cyl(r * 1.05, r * .92, h, (0, 0, .13), STONE, 16), cyl(r * 1.1, r * 1.1, .14, (0, 0, h + .05), STONE_LIGHT, 16)] + crenels(10, r * 1.05, h + .18) + cone_roof(r, .7, (0, 0, h + .2)) + flag((0, 0, h + .9), .4), "standin")]; ao(got[0], rays=12)
        print("TOWER", kind, t, "real" if os.path.exists(f) else "stand-in"); out += [(o, team, p) for o in got]
    return out

terr = terrain(); lava = water(); brd = board(); scn = join(scenery(), "scn"); print("BUILT %.0fs terrain %d scenery %d board %d water %d" % (time.time() - T0, tris(terr), tris(scn), tris(brd), tris(lava)))
q = 8 if MODE == "draft" else 26
ao(terr, .6, .9, 6 if MODE == "draft" else 10, False, (scn,)); ao(scn, .55, .55, q, False, (terr, brd)); ao(brd, .28, .3, q, False, (scn,))
ground = join([scn, terr, brd], "Ground"); print("before cull", tris(ground)); cull(ground); clean_runes(ground); lava_light(ground); rk = rocks(); print("AO %.0fs" % (time.time() - T0))
top = max((v.co.z for v in ground.data.vertices if v.co.y < -7.42), default=0); print("CHECK lava faces up:", all(f.normal.z > 0 for f in lava.data.polygons)); print("CHECK front max z %.2f (limit .6)" % top)
print("CHECK board clear:", all(v.co.z < .25 for v in ground.data.vertices if abs(v.co.x) < 5 and abs(v.co.y) < 7.4), "TRIS", tris(ground), tris(lava), [tris(o) for o in rk])
export([ground, lava, *rk], "Env/Emberfall")

for tag, bad in (("FRONT", [v.co for v in ground.data.vertices if v.co.y < -7.42 and v.co.z > .6]), ("OVERHANG", [v.co for v in ground.data.vertices if abs(v.co.x) < 5 and abs(v.co.y) < 7.4 and v.co.z > .25])): print(tag, len(bad), [tuple(round(c, 2) for c in b) for b in bad[:4]])
if "check" in sys.argv: sys.exit()
tw = standins(); rs = [(rk[0], "neutral", (-.2, -2.9)), (rk[1], "neutral", (3.3, .6)), (rk[2], "neutral", (-.1, 2.9))]
P = lambda name, objs, **k: preview(objs, "emberfall/" + name, "neutral", ground=None, **k); sm = 16 if MODE == "draft" else 48
P("game", [ground, lava] + tw + rs, look=(0, .6, 0), span=20, size=(828, 1792) if MODE == "full" else (552, 1194), samples=sm)
if "game" in sys.argv: sys.exit()
P("tablet", [ground, lava] + tw + rs, look=(0, .6, 0), span=20, size=(1700, 1275) if MODE == "full" else (960, 720), samples=sm)
P("front", [ground, lava], look=(0, -9, -.4), span=7, size=(1400, 900) if MODE == "full" else (1000, 640), samples=sm)
P("detail_ruins", [ground, lava], look=(3.3, 10.0, .8), span=5, size=(1200, 900), samples=sm)
P("detail_fall", [ground, lava], look=(-3.6, 10.2, .2), span=5, size=(1200, 900), samples=sm)
P("back", [ground, lava], look=(0, 10.3, .6), span=8, size=(1400, 900) if MODE == "full" else (1000, 640), samples=sm)
if MODE == "full":
    P("empty", [ground, lava], look=(0, .6, 0), span=20, size=(828, 1792), samples=sm)
preview([(o, "neutral", (i * 2.5 - 2.5, 0)) for i, o in enumerate(rk)], "emberfall/rocks", look=(0, 0, .7), span=4, size=(1400, 700), ground=BOARD, samples=sm)
print("DONE %.0fs" % (time.time() - T0))
