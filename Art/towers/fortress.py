"""Fortress, tiers 1-4: a massive SQUARE castle. Square turrets, pyramid roofs with bright hips, battered walls, portcullis.
Flags: --draft (fast preview, no export), --teams (faction sheets in a draft), --big (close-ups), --export-only."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
reset()
S_LIGHT, S_MID, S_LOW, DECK = "F2EDEB", "CFC9D4", "A39DB2", "9A94A8"
TX = 0.352   # turret offset; keeps the square inside the shared footprint
rnd = random.Random(7)

# ---- local helpers ----

def loft(rings, at=(0, 0, 0), col=STONE, rot=(0, 0, 0), ch=0.0, base=False):
    """Stacks rectangular rings [(half x, half y, z)]; ch chamfers the upright corners. No hidden underside."""
    bm = bmesh.new(); rs = []
    for hx, hy, z in rings:
        c = min(ch, hx * 0.6, hy * 0.6)
        pts = [(hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy), (hx - c, -hy)] if ch else [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
        rs.append([bm.verts.new((x, y, z)) for x, y in pts])
    n = len(rs[0])
    for a, b in zip(rs, rs[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rs[-1])
    if base: bm.faces.new(rs[0][::-1])
    return kf_object(bm, col, at, rot)

def kf_object(bm, col, at=(0, 0, 0), rot=(0, 0, 0)):
    from kf import _object
    return _object(bm, "part", col, at, rot, 0, 0, False)

def block(hx, hy, h, at, col=S_LIGHT, rot=(0, 0, 0), b=0.014):
    """Cheap chunky stone: bevelled top only, 18 triangles."""
    return loft([(hx, hy, 0), (hx, hy, h - b), (hx - b, hy - b, h)], at, col, rot)

def merlons(hx, hy, z, n, size=0.045, h=0.10, col=S_LIGHT, sides="FBLR", ny=None, skip=0.0):
    """Square battlement: n merlons per side incl. corners. skip leaves a gap |x| < skip on the front."""
    o = []; ny = ny or n; done = set()
    for s in sides:
        m = n if s in "FB" else ny
        for i in range(m):
            t = -1 + 2 * i / (m - 1); x, y = (hx * t, -hy if s == "F" else hy) if s in "FB" else (-hx if s == "L" else hx, hy * t)
            k = (round(x, 3), round(y, 3))
            if k in done or (s == "F" and abs(x) < skip): continue
            done.add(k); o.append(block(size, size, h, (x, y, z), col))
    return o

def hip_roof(hx, hy, h, at, rows=4, ridge=(0, 0), hip=S_LIGHT, r=0.018, tiles=4, flare=0.22, cut=1.0, seg=3):
    """Tiled pyramid (or hipped) roof with flared eaves. ridge = half size left at the very top; cut < 1 stops early (for crowns).
    Bright ridge rolls run down the four hips and make it read square from above."""
    f = lambda t: (1 - t) * (1 - flare * math.sin(math.pi * t))
    size = lambda t: (ridge[0] + (hx - ridge[0]) * f(t), ridge[1] + (hy - ridge[1]) * f(t))
    bm = bmesh.new(); info = {}
    def ringv(sx, sy, z):
        c = [(sx, -sy), (sx, sy), (-sx, sy), (-sx, -sy)]
        return [bm.verts.new((*(Vector(c[k]).lerp(Vector(c[(k + 1) % 4]), i / tiles)), z)) for k in range(4) for i in range(tiles)]
    lip = min(0.030, h * 0.08); prev = None; N = 4 * tiles
    for i in range(rows):
        t0, t1 = cut * i / rows, cut * (i + 1) / rows; a, b = size(t0), size(t1); e = 0 if i == 0 else 0.020
        lo = ringv(a[0] + e, a[1] + e, h * t0 - (0 if i == 0 else lip)); hi = ringv(max(b[0], 0.004), max(b[1], 0.004), h * t1)
        for k in range(N):
            q = bm.faces.new((lo[k], lo[(k + 1) % N], hi[(k + 1) % N], hi[k])); info[len(info)] = (1.0 if (k % tiles + i) % 2 else 0.9)
        if i == 0:
            under = ringv(a[0] - 0.05, a[1] - 0.05, -0.05)
            for k in range(N): bm.faces.new((under[k], under[(k + 1) % N], lo[(k + 1) % N], lo[k])); info[len(info)] = 0.5
    bm.faces.new(hi); info[len(info)] = 0.9
    o = kf_object(bm, TEAM, at); ca = o.data.color_attributes["Col"]
    for p in o.data.polygons:
        zs = [o.data.vertices[v].co.z for v in p.vertices]; mid = sum(zs) / len(zs)
        for l in p.loop_indices:
            z = o.data.vertices[o.data.loops[l].vertex_index].co.z; k = info[p.index] * (1.0 if z <= mid else 0.74); ca.data[l].color_srgb = (k, k, k, 1)
    out = [o]
    for sx, sy in ((1, -1), (-1, -1), (1, 1), (-1, 1)):
        pts = []
        for j in range(seg + 1):
            t = cut * j / seg; q = size(t); pts.append((at[0] + sx * q[0] * 0.985, at[1] + sy * q[1] * 0.985, at[2] + h * t + r * 0.7))
        out.append(tube(pts, r * 1.25, hip, 5, 0.75))
    if ridge[0] > 0.02 and cut == 1: out.append(tube([(at[0] - ridge[0] - 0.02, at[1], at[2] + h + r * 0.6), (at[0] + ridge[0] + 0.02, at[1], at[2] + h + r * 0.6)], r * 1.5, hip, 6))
    return out

def crown(half, at, n=0.16, jewel=True, cushion=TEAM):
    """Square gold crown: flared band, eight points, faction cushion."""
    x, y, z = at; k = half; o = [loft([(k, k, 0), (k * 1.10, k * 1.10, n * 0.10), (k * 1.02, k * 1.02, n * 0.2), (k * 1.22, k * 1.22, n * 0.62), (k * 1.02, k * 1.02, n * 0.62), (k * 0.95, k * 0.95, n * 0.45)], at, GOLD, ch=k * 0.22)]
    gradient(o[0], 0.88, 1.1)
    for i in range(8):
        a = i * math.pi / 4; cx, cy = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)][i]
        big = cx and cy; w = k * (0.34 if big else 0.27); q = k * (1.02 if big else 1.12); hh = n * (0.75 if big else 0.55)
        o.append(cyl(w, w * 0.34, hh, (x + cx * q, y + cy * q, z + n * 0.55), mix(GOLD, GOLD_LIGHT, 0.55), 4, (0, 0, 45), smooth=False))
        if big: o.append(ball(k * 0.22, (x + cx * q, y + cy * q, z + n * 0.58 + hh), GOLD_LIGHT, detail=1))
    o.append(lathe([(k * 0.95, 0), (k * 0.86, n * 0.45), (k * 0.45, n * 0.8), (0.002, n * 0.9)], (x, y, z + n * 0.4), cushion, 8))
    if jewel: o.append(ball(k * 0.24, (x, y, z + n * 1.36), GOLD_LIGHT, detail=1))
    return o

def portcullis(y, w, h, z=0.13, gold=False):
    """Arched gate in the wall plane y: dark mouth, iron grille, ring of heavy arch stones."""
    arch = [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.62), (w * 0.36, h * 0.87), (0, h), (-w * 0.36, h * 0.87), (-w / 2, h * 0.62)]
    o = [prism(arch, 0.03, (0, y, z), "1E1B2B")]
    for i in range(4):
        x = w * (-0.36 + 0.24 * i); top = h * (0.80 if i in (0, 3) else 0.95)
        o.append(box((0.026, 0.026, top), (x, y - 0.026, z + top / 2), METAL_DARK, bevel=0)); o.append(cyl(0.004, 0.02, 0.04, (x, y - 0.04, z + 0.0), METAL_LIGHT, 4))
    for k in (0.2, 0.45, 0.7): o.append(box((w * 0.96, 0.026, 0.028), (0, y - 0.038, z + h * k), METAL, bevel=0))
    t = 0.062
    for s in (-1, 1):
        for j in range(3): o.append(box((t * (1.35 if j % 2 == 0 else 1.0), 0.09, h * 0.205), (s * (w / 2 + t * 0.5), y - 0.02, z + h * (0.105 + 0.207 * j)), S_LIGHT if j % 2 == 0 else S_MID, bevel=0.012))
    for j, a in enumerate((24, 57, 90, 123, 156)):
        r = math.radians(a); key = a == 90; q = (GOLD if gold else S_LIGHT) if key else (S_MID if j % 2 else S_LIGHT)
        o.append(box((h * (0.24 if key else 0.21), 0.095 if key else 0.09, t * (1.7 if key else 1.25)), (math.cos(r) * (w / 2 + t * 0.55), y - 0.02, z + h * 0.60 + math.sin(r) * (h * 0.4 + t * 0.55)), q, (0, 90 - a, 0) if not key else (0, 0, 0), 0.012))
    return o

def banner(at, w, h, tilt=0, gold=GOLD, emblem=True):
    """Hanging swallow-tail banner on the front face, with rod, hem and a tower emblem."""
    x, y, z = at
    out = lambda m, d: [(-w / 2 - m, m), (-w / 2 - m, -h - m), (0, -h * 0.80 - m * 1.4), (w / 2 + m, -h - m), (w / 2 + m, m)]
    o = [prism(out(0.013, 0), 0.016, (x, y, z), gold), prism(out(0, 0), 0.02, (x, y - 0.008, z), TEAM), tube([(x - w * 0.68, y - 0.01, z + 0.012), (x + w * 0.68, y - 0.01, z + 0.012)], 0.016, gold, 5)]
    if emblem:
        e = w * 0.30; pts = [(-e, -e), (e, -e), (e * 0.75, e * 0.2), (e, e * 0.35), (e, e), (e * 0.62, e), (e * 0.62, e * 0.6), (e * 0.26, e * 0.6), (e * 0.26, e), (-e * 0.26, e), (-e * 0.26, e * 0.6), (-e * 0.62, e * 0.6), (-e * 0.62, e), (-e, e), (-e, e * 0.35), (-e * 0.75, e * 0.2)]
        o.append(prism([(a, b * 1.6) for a, b in pts], 0.012, (x, y - 0.02, z - h * 0.40), CLOTH_WHITE))
    return o

def quoins(cx, cy, half, z0, z1, n, col=S_LIGHT, sides=(-1, 1)):
    """Heavy alternating corner stones on the two front corners."""
    o = []; dz = (z1 - z0) / n
    for s in sides:
        for i in range(n):
            a, b = (0.055, 0.035) if i % 2 else (0.035, 0.055)
            o.append(block(a, b, dz * 0.88, (cx + s * (half - a + 0.012), cy - half + b - 0.012, z0 + dz * i), col, b=0.01))
    return o

def iron_band(cx, cy, half, z, col=IRON, h=0.05, studs=True):
    o = [loft([(half, half, 0), (half + 0.012, half + 0.012, 0.008), (half + 0.012, half + 0.012, h - 0.008), (half, half, h)], (cx, cy, z), col, ch=0.02)]
    if studs: o += [cyl(0.014, 0.006, 0.016, (cx + half * k, cy - half - 0.01, z + h / 2), METAL_LIGHT if col == IRON else GOLD_LIGHT, 5, (90, 0, 0)) for k in (-0.6, 0, 0.6)]
    return o

def turret(cx, cy, half, top, style, roof_h=0.4, band=IRON):
    """Square battered corner turret; style: cap (battlements round a low cap), roof, crown."""
    front = cy < 0; h = half
    b = loft([(h + 0.026, h + 0.026, 0), (h + 0.026, h + 0.026, 0.15), (h + 0.012, h + 0.012, 0.21), (h - 0.012, h - 0.012, top - 0.17), (h + 0.032, h + 0.032, top - 0.07), (h + 0.032, h + 0.032, top)], (cx, cy, 0), S_MID, ch=0.034)
    gradient(b, 0.72, 1.10); o = [b]
    if front:
        o += quoins(cx, cy, h + 0.004, 0.22, top - 0.20, 4 if top < 1.05 else 5, sides=(-1, 1) if style == 'crown' else (1 if cx > 0 else -1,)); o += iron_band(cx, cy, h + 0.022, 0.16, band)
    if style == "cap":
        ms = merlons(h + 0.008, h + 0.008, top - 0.01, 3, 0.036, 0.10)
        for q in ms: q.data.transform(Matrix.Translation((cx, cy, 0)))
        o += ms; o += hip_roof(h - 0.012, h - 0.012, 0.20, (cx, cy, top + 0.055), 2, hip=S_LIGHT, r=0.010, tiles=2, flare=0, seg=1)
    else:
        o.append(loft([(h - 0.01, h - 0.01, 0), (h - 0.01, h - 0.01, 0.06)], (cx, cy, top), GOLD if style == 'crown' else IRON))
        z = top + 0.05
        if style == "roof":
            o += hip_roof(0.180, 0.180, roof_h, (cx, cy, z), 4, hip=GOLD, r=0.016, tiles=3); o += [ball(0.042, (cx, cy, z + roof_h + 0.02), GOLD, detail=1)]
        else:
            o += hip_roof(0.180, 0.180, roof_h, (cx, cy, z), 4, hip=GOLD, r=0.016, tiles=3, cut=0.62); o += crown(0.078, (cx, cy, z + roof_h * 0.60), 0.15, cushion=mix(GOLD, GOLD_LIGHT, 0.35), jewel=False)
    return o

def castle_walls(top, half=0.40, n=4, gate=0.2):
    w = loft([(half + 0.05, half + 0.05, 0), (half + 0.05, half + 0.05, 0.16), (half + 0.03, half + 0.03, 0.22), (half - 0.02, half - 0.02, top - 0.10), (half + 0.02, half + 0.02, top - 0.04), (half + 0.02, half + 0.02, top)], col=S_MID)
    gradient(w, 0.70, 1.06); paint_where(w, lambda c, nn: nn.z > 0.9 and c.z > top - 0.01, DECK); o = [w]
    for s in (-1, 1):
        for k in (-0.12, 0, 0.12): o.append(block(0.036, 0.042, 0.10, (s * (half - 0.012), k, top - 0.005)))
        o.append(loft([(0.05, 0.05, 0), (0.05, 0.05, top * 0.45), (0.015, 0.05, top * 0.72)], (s * (half + 0.035), 0, 0), S_LOW))   # buttress
    return o

def gatehouse(yf, hx, top, w, h, gold=False, crenel=True):
    """Projecting gate block; yf = front plane."""
    yb = -0.34; cy = (yf + yb) / 2; hy = (yb - yf) / 2
    b = loft([(hx + 0.02, hy + 0.012, 0), (hx + 0.02, hy + 0.012, 0.15), (hx, hy, 0.20), (hx - 0.008, hy, top - 0.12), (hx + 0.02, hy + 0.025, top - 0.05), (hx + 0.02, hy + 0.025, top)], (0, cy, 0), STONE, ch=0.02)
    gradient(b, 0.78, 1.08); o = [b, portcullis(yf, w, h, 0.13, gold)]
    if crenel: o += [block(0.034, 0.036, 0.10, (x, yf + 0.012, top - 0.005)) for x in (-hx + 0.015, -hx / 3 + 0.005, hx / 3 - 0.005, hx - 0.015)]
    o.append(loft([(w * 0.62, 0.07, 0), (w * 0.56, 0.05, 0.03)], (0, yf - 0.055, 0.115), S_LOW))   # doorstep
    return o

def apron(hw, y0, y1, z, h, trim):
    """Lean-to roof from the hall down to the gate battlements, two tiled steps."""
    d = y1 - y0; o = prism([(y0, z - 0.03), (y1, z - 0.03), (y1, z + h), (y0 + d * 0.5, z + h * 0.45), (y0 + d * 0.5, z + h * 0.62), (y0, z + 0.01)], hw * 2, col=TEAM, rot=(0, 0, 90))
    return [o] + [tube([(s * hw, y0, z + 0.03), (s * hw, y1, z + h + 0.02)], 0.018, trim, 5) for s in (-1, 1)]

# ---- tiers ----

def t1():
    p = [plinth(1)]
    body = loft([(0.33, 0.36, 0), (0.33, 0.36, 0.17), (0.30, 0.33, 0.24), (0.275, 0.305, 0.62)], (0, -0.07, 0), S_MID, ch=0.03); gradient(body, 0.72, 1.06); p.append(body)
    p += quoins(0, -0.07, 0.29, 0.22, 0.60, 3)[:3]
    p += [portcullis(-0.405, 0.25, 0.38, 0.13)]
    # timber fighting storey
    up = loft([(0.29, 0.32, 0), (0.335, 0.365, 0.05), (0.335, 0.365, 0.25)], (0, -0.07, 0.60), WOOD); gradient(up, 0.75, 1.1); p.append(up)
    for x in (-0.32, -0.11, 0.11, 0.32): p.append(box((0.045, 0.045, 0.22), (x, -0.43, 0.74), WOOD_DARK, bevel=0.01))
    p.append(box((0.70, 0.05, 0.045), (0, -0.435, 0.655), WOOD_LIGHT, bevel=0.012))
    for x in (-0.215, 0.215): p += [box((0.10, 0.02, 0.09), (x, -0.436, 0.76), WINDOW, bevel=0, glow=0.9)]
    p += hip_roof(0.40, 0.43, 0.42, (0, -0.07, 0.85), 4, ridge=(0.07, 0.0), hip=WOOD_LIGHT, r=0.020, tiles=5)
    for x in (-0.215, 0.215): p.append(banner((x, -0.475, 0.70), 0.13, 0.30, gold=WOOD_LIGHT, emblem=False))
    # palisade: a square of sharpened logs, open at the gate
    def log(x, y, h, r=0.050, c=None):
        o = lathe([(r, 0), (r * 0.96, h), (0.0001, h + 0.12)], (x, y, 0.06), c or rnd.choice([WOOD, WOOD_LIGHT, shade(WOOD, 1.15)]), 6, smooth=False)
        return [paint_where(o, lambda c, n: c.z > 0.06 + h, "F0C88E")]
    X, Y0, Y1 = 0.455, -0.465, 0.42
    for s in (-1, 1):
        for i in range(8): p += log(s * X, Y0 + 0.12 + i * 0.095, 0.34 + rnd.uniform(-0.03, 0.03))
        p += log(s * 0.365, Y0, 0.22) + log(s * 0.262, Y0, 0.18)
        for y in (Y0, Y1): p += log(s * X, y, 0.46, 0.068, WOOD_DARK)
        p += [box((0.03, 0.80, 0.045), (s * (X + 0.045), -0.02, 0.27), IRON, bevel=0), box((0.24, 0.03, 0.045), (s * 0.33, Y0 - 0.048, 0.17), IRON, bevel=0)]
    return join(p, "Body")

def t2():
    p = [plinth(2), castle_walls(0.68), gatehouse(-0.52, 0.19, 0.74, 0.23, 0.42)]
    for s in (-1, 1): p.append(banner((s * TX, -0.505, 0.80), 0.15, 0.42, gold=S_LIGHT, emblem=False))
    for sx in (-1, 1):
        for sy in (-1, 1): p.append(turret(sx * TX, sy * TX, 0.135, 0.98, "cap"))
    p += apron(0.20, -0.47, -0.22, 0.73, 0.12, S_LIGHT)
    k = loft([(0.27, 0.27, 0), (0.25, 0.25, 0.50), (0.28, 0.28, 0.56)], (0, 0.03, 0.62), STONE); gradient(k, 0.75, 1.06); p.append(k)
    for x in (-0.12, 0.12): p.append(window((x, -0.235, 0.91), w=0.08, h=0.15))
    p += hip_roof(0.385, 0.375, 0.46, (0, 0.05, 1.18), 4, hip=S_LIGHT, r=0.019, tiles=4); p.append(ball(0.05, (0, 0.05, 1.67), METAL_LIGHT, detail=1))
    return join(p, "Body")

def t3():
    p = [plinth(3), castle_walls(0.80), gatehouse(-0.54, 0.19, 0.80, 0.25, 0.46)]
    for sx in (-1, 1):
        for sy in (-1, 1): p.append(turret(sx * TX, sy * TX, 0.135, 1.08, "roof", 0.46))
    p += apron(0.20, -0.49, -0.20, 0.79, 0.16, GOLD)
    for s in (-1, 1): p.append(banner((s * TX, -0.508, 0.90), 0.15, 0.50, emblem=False))
    k = loft([(0.29, 0.25, 0), (0.28, 0.24, 0.62), (0.31, 0.27, 0.68)], (0, 0.05, 0.75), STONE); gradient(k, 0.75, 1.06); p.append(k)
    for x in (-0.19, 0.19): p.append(window((x, -0.20, 1.12), w=0.085, h=0.18))
    p += hip_roof(0.35, 0.31, 0.62, (0, 0.05, 1.43), 5, ridge=(0.13, 0), hip=GOLD, r=0.024, tiles=5)
    p += [ball(0.05, (s * 0.15, 0.05, 2.09), GOLD, detail=1) for s in (-1, 1)]
    p.append(banner((0, -0.215, 1.34), 0.17, 0.36))
    return join(p, "Body")

def gable(y0, y1, hw, z, h):
    """Small gabled roof facing the player, gold edged."""
    o = []; L = y1 - y0; cy = (y0 + y1) / 2
    o.append(prism([(-hw + 0.03, 0), (hw - 0.03, 0), (0, h - 0.02)], L - 0.05, (0, cy + 0.02, z), STONE_LIGHT))
    for s in (-1, 1):
        for i in range(3):
            a, b = i / 3, (i + 1) / 3; q = [(s * hw * (1 - a), h * a + 0.028), (s * hw * (1 - b), h * b + 0.01), (s * hw * (1 - b), h * b - 0.03), (s * hw * (1 - a), h * a - 0.012)]
            o.append(gradient(prism(q[::-1] if s > 0 else q, L, (0, cy, z), TEAM), 0.92, 1.0))
        o.append(tube([(s * (hw + 0.005), y0 - 0.005, z + 0.01), (0, y0 - 0.005, z + h + 0.012)], 0.022, GOLD, 5))
    o.append(tube([(0, y0 - 0.02, z + h + 0.02), (0, y1, z + h + 0.02)], 0.024, GOLD, 5)); o.append(cyl(0.05, 0.05, 0.03, (0, y0 + 0.005, z + h * 0.36), GOLD, 8, (90, 0, 0)))
    return o

def t4():
    p = [plinth(4), castle_walls(0.92), gatehouse(-0.56, 0.19, 0.92, 0.26, 0.52, gold=True, crenel=False)]
    for sx in (-1, 1):
        for sy in (-1, 1): p.append(turret(sx * TX, sy * TX, 0.135, 1.36, "crown", 0.56, GOLD))
    for s in (-1, 1): p.append(banner((s * TX, -0.522, 1.14), 0.16, 0.56))
    p += gable(-0.62, -0.28, 0.225, 0.92, 0.24)
    k = loft([(0.29, 0.29, 0), (0.265, 0.265, 0.78), (0.31, 0.31, 0.86), (0.31, 0.31, 0.90)], (0, 0.05, 0.85), STONE); gradient(k, 0.75, 1.08); p.append(k)
    p += iron_band(0, 0.05, 0.312, 1.70, GOLD, 0.05, False)
    for x in (-0.18, 0.18): p.append(window((x, -0.22, 1.32), w=0.085, h=0.22))
    p.append(banner((0, -0.235, 1.60), 0.19, 0.46))
    p += hip_roof(0.36, 0.36, 0.78, (0, 0.05, 1.76), 5, hip=GOLD, r=0.026, tiles=5, cut=0.55); p += crown(0.158, (0, 0.05, 2.18), 0.27)
    return join(p, "Body")

def team_share(ob):
    """Share of the visible building that is faction coloured, seen from the game camera."""
    t = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get()); a = math.radians(63); d = Vector((0, math.cos(a), -math.sin(a))); up = Vector((0, math.sin(a), math.cos(a)))
    col = ob.data.color_attributes["Col"]; hit = team = 0
    for i in range(-60, 61):
        for j in range(-60, 180):
            h = t.ray_cast(Vector((i / 70, 0, 0)) + up * (j / 70) - d * 9, d)
            if h[2] is not None: hit += 1; team += col.data[ob.data.polygons[h[2]].loop_start].color_srgb[3] > 0.5
    return team / hit

if __name__ == "__main__":
    draft = "--draft" in sys.argv; T = []
    for i, f in enumerate((t1, t2, t3, t4)):
        o = f(); ao(o, strength=0.48, rays=12 if draft else 28); T.append(o); vs = [v.co for v in o.data.vertices]
        print("T%d tris=%d height=%.2f radius=%.3f low radius=%.3f team=%.0f%%" % (i + 1, tris(o), max(v.z for v in vs), max(v.xy.length for v in vs), max(v.xy.length for v in vs if v.z < 0.8), 100 * team_share(o)))
        if not draft:
            o.name = o.data.name = "Body"; export(o, "Towers/Fortress_T%d" % (i + 1))
            assert o.name == o.data.name == "Body"; o.name = o.data.name = "T%d" % (i + 1)   # free the name for the next tier
    if "--export-only" in sys.argv: sys.exit()
    def shot(objs, name, w, h, px, look=(0, 0, 0.75), samples=16 if draft else 40):
        """w x h units at px pixels per unit, seen through the real (distant) game camera."""
        S = 24; rd = bpy.context.scene.render; rd.use_border = rd.use_crop_to_border = True
        W = max(w, S); rd.border_min_x, rd.border_max_x = 0.5 - w / W / 2, 0.5 + w / W / 2; rd.border_min_y, rd.border_max_y = 0.5 - h / S / 2, 0.5 + h / S / 2
        preview(objs, "fortress/" + name, span=S, look=look, size=(int(W * px), int(S * px)), samples=samples)
    row = lambda team, y=0, dx=1.75: [(o, team, (dx * (i - 1.5), y)) for i, o in enumerate(T)]
    three = [q for j, t in enumerate(("neutral", "blue", "gold")) for q in row(t, 2.4 - 2.4 * j)]
    shot(row("blue"), "lineup", 7.2, 3.0, 250); shot(row("blue"), "small_100px", 7.2, 3.0, 69, samples=48)
    if "--big" in sys.argv:
        for k in (0, 2): shot([(T[k + i], "blue", (1.7 * i - 0.85, 0)) for i in (0, 1)], "big_T%d%d" % (k + 1, k + 2), 3.4, 2.6, 400)
    if not draft or "--teams" in sys.argv:
        shot(three, "factions", 7.2, 7.6, 170); shot(three, "small_factions", 7.2, 7.6, 69, samples=48)
        shot([(T[3], t, (1.75 * (i - 2), 0)) for i, t in enumerate(TEAMS)], "factions_T4", 9.0, 3.0, 200)
