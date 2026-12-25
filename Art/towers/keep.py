"""Keep: the standard round tower, tiers 1-4.  Run: Art/kfrun Art/towers/keep.py [--draft]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
reset()
DRAFT = "--draft" in sys.argv
RND = random.Random(7)
FLOOR = mix(STONE_DARK, STONE, 0.35)

# ---- helpers ----

def raw(verts, faces, cols, smooth=False):
    """Mesh from faces with one (r, g, b, mask) per corner."""
    me = bpy.data.meshes.new("raw"); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    ob = bpy.data.objects.new("raw", me); bpy.context.scene.collection.objects.link(ob); paint(ob, STONE)
    a = me.color_attributes["Col"]; i = 0
    for fc in cols:
        for c in fc: a.data[i].color_srgb = c; i += 1
    for p in me.polygons: p.use_smooth = smooth
    if smooth: me.set_sharp_from_angle(angle=math.radians(38))
    return ob

def spire(r, h, at, rows=4, sides=8, tiles=(2, 2, 1, 1), tip=0.0, lip=0.030, rib=0.026, eave=1.0):
    """Pointed castle roof: a faceted cone with flared eaves, straight courses of large tiles in alternating tones and a
    bright ridge on every hip. eave lifts the lowest course where battlements shade it. One hip faces the player, so sun and shade split at the point. tip = radius left at the top."""
    flare = lambda t: 0.86 * (1 - t) + 0.14 * max(0, 1 - t / 0.34) ** 2
    rad = lambda t: tip + (r - tip) * flare(t)
    ang = lambda k: -math.pi / 2 + 2 * math.pi * k / sides
    def hip(k, t, out=0.0): q = rad(t) + out; return Vector((at[0] + q * math.cos(ang(k)), at[1] + q * math.sin(ang(k)), at[2] + h * t))
    vs, fs, cs = [], [], []
    def face(pts, tones, out):
        if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(out) < 0: pts = pts[::-1]; tones = tones[::-1]
        k = len(vs); vs.extend(pts); fs.append(tuple(range(k, k + len(pts)))); cs.append([(min(1, c), min(1, c), min(1, c * 1.02), 1.0 if c <= 1 else 2.0 - c) for c in tones])
    for i in range(rows):
        t0, t1 = i / rows, (i + 1) / rows; dt = t1 - t0; up = min(1, t1 + dt * 0.10); n = tiles[min(i, len(tiles) - 1)]; course = (1.0 if i % 2 == 0 else 0.86) * (0.94 + 0.12 * i / (rows - 1)) * (eave if i == 0 else 1)
        for k in range(sides):
            m = ang(k + 0.5); out = Vector((math.cos(m), math.sin(m), 0.45)).normalized(); tone = course * (0.84 + 0.20 * (0.615 * math.cos(m) - 0.788 * math.sin(m)))   # sun side
            P = lambda u, t, lift: hip(k, t).lerp(hip(k + 1, t), u) + out * lift
            for j in range(n):
                g = 0.016 if n > 1 else 0.0; u0, u1 = j / n + g * (j > 0), (j + 1) / n - g * (j < n - 1); c = (u1 - u0) * 0.10
                us = (u0, u0 + c, u1 - c, u1); ts = (t0 + dt * 0.07, t0, t0, t0 + dt * 0.07)
                lo = [P(u, t, lip) for u, t in zip(us, ts)]; un = [P(u, t, -0.012) for u, t in zip(us, ts)]
                face(lo + [P(u1, up, 0.003), P(u0, up, 0.003)], [tone * 1.10] * 4 + [tone * 0.80] * 2, out)
                for q in range(3): face([un[q], un[q + 1], lo[q + 1], lo[q]], [tone * 0.55] * 4, Vector((out.x, out.y, -1)))
    for k in range(sides):                     # hip ridges
        side = Vector((-math.sin(ang(k)), math.cos(ang(k)), 0)); st = [0.02, 0.17, 0.34, 1.0] if h > 0.53 else [0.02, 0.34, 1.0]
        w = lambda t: rib * (1 - 0.30 * t); top = [hip(k, t, lip * 0.9 + 0.012) for t in st]
        L = [hip(k, t, lip * 0.35) - side * w(t) for t in st]; R = [hip(k, t, lip * 0.35) + side * w(t) for t in st]; o = Vector((math.cos(ang(k)), math.sin(ang(k)), 0.4))
        for i in range(len(st) - 1):
            face([L[i], top[i], top[i + 1], L[i + 1]], [1.20] * 4, o - side); face([top[i], R[i], R[i + 1], top[i + 1]], [1.20] * 4, o + side)
        face([L[0], R[0], top[0]], [0.9] * 3, Vector((o.x, o.y, -0.5)))
    prof = [(max(0.02, r - 0.06), -0.03), (r - 0.004, -0.012)] + [(max(1e-3, rad(t) - 0.006), h * t) for t in (0, 0.17, 0.34, 1)]
    return [raw(vs, fs, cs), lathe(prof, at, ("8A86A0", 1.0), sides, (0, 0, -90), smooth=False)]

def block(size, at, col=STONE, top=None, rot=(0, 0, 0), ch=0.022, foot=1.0):
    """Cheap chunky block (18 tris): chamfered top, open bottom. `at` is the centre of the base."""
    x, y, z = size[0] / 2, size[1] / 2, size[2]; vs = []
    for kx, ky, zz in ((x * foot, y * foot, 0), (x, y, z - ch), (x - ch, y - ch, z)):
        vs += [Vector(v) for v in ((-kx, -ky, zz), (kx, -ky, zz), (kx, ky, zz), (-kx, ky, zz))]
    fs = [(8, 9, 10, 11)] + [(l * 4 + i, l * 4 + (i + 1) % 4, l * 4 + 4 + (i + 1) % 4, l * 4 + 4 + i) for l in (0, 1) for i in range(4)]
    a, b = (*rgb(col), 0), (*rgb(top or col), 0)
    ob = raw(vs, fs, [[b] * 4] + [[a] * 4] * 4 + [[b] * 4] * 4)
    return transform(ob, Matrix.Translation(at) @ Euler([math.radians(q) for q in rot]).to_matrix().to_4x4())

def hoop(r, z0, z1, out, col, at=(0, 0), sides=18):
    """Open band hugging a wall of radius r (kf's lathe would cap it)."""
    c = (z1 - z0) * 0.28; prof = [(r, z0), (r + out, z0 + c), (r + out, z1 - c), (r, z1)]; n = sides
    vs = [Vector((at[0] + q * math.cos(2 * math.pi * i / n), at[1] + q * math.sin(2 * math.pi * i / n), z)) for q, z in prof for i in range(n)]
    fs = [(l * n + i, l * n + (i + 1) % n, l * n + n + (i + 1) % n, l * n + n + i) for l in range(3) for i in range(n)]
    return raw(vs, fs, [[(*rgb(col), 0)] * 4] * len(fs), True)

def pearl(r, at, col=CLOTH_WHITE, glow=0):
    o = ball(r, at, col, detail=1, glow=glow); e = o.data.attributes.get("sharp_edge")
    if e: o.data.attributes.remove(e)
    return o

def corbels(n, radius, z, at=(0, 0), size=(0.09, 0.07, 0.10)):
    """Little stone brackets under a parapet, front half only."""
    return ring(n, radius, lambda p, a: block(size, (at[0] + p.x, at[1] + p.y, z), STONE_LIGHT, rot=(0, 0, a), ch=0.01, foot=0.6) if p.y < 0.08 else [], -math.pi / 2)

def finial(at, s=1.0):
    """Gold cap over the point of a roof, a fat ball and a spike."""
    return gradient(lathe([(0.098 * s, -0.115 * s), (0.092 * s, -0.080 * s), (0.036 * s, 0.005 * s), (0.066 * s, 0.040 * s), (0.066 * s, 0.078 * s), (0.026 * s, 0.115 * s), (0.0, 0.215 * s)], at, "FFC93C", 8), 0.90, 1.14)

def drum(profile, at=(0, 0, 0), sides=18, low=0.86, high=1.08, col=mix(STONE, STONE_LIGHT, 0.45)): return gradient(lathe(profile, at, col, sides), low, high)

def merlons(n, radius, z, at=(0, 0), size=(0.10, 0.17, 0.15), start=0.0, skip=None):
    def make(p, a):
        if skip and skip(p): return []
        return block(size, (at[0] + p.x, at[1] + p.y, z), mix(STONE, STONE_LIGHT, 0.4), STONE_LIGHT, (0, 0, a), 0.026)
    return ring(n, radius, make, start)

def bricks(spots, radius, w=0.13, h=0.075):
    """Raised stones on a round wall: (heading in degrees, z, tone)."""
    o = []
    for deg, z, tone in spots:
        a = math.radians(deg); r = radius(z) if callable(radius) else radius
        o.append(block((h, w, 0.05), ((r - 0.028) * math.cos(a), (r - 0.028) * math.sin(a), z), tone, rot=(0, 90, deg), ch=0.014))
    return o

def banner(at, w, h, face_deg=-90, tilt=14, emblem=True):
    """Swallow-tailed faction banner on a gold rod, tipped towards the sky so that the camera sees it."""
    x, y, z = at
    pts = [(-w / 2, -h), (0, -h * 0.80), (w / 2, -h), (w / 2, 0), (-w / 2, 0)]
    o = [prism(pts, 0.022, col=TEAM), box((w * 1.24, 0.045, 0.045), (0, 0, 0.005), GOLD, bevel=0.012)]
    gradient(o[0], 0.86, 1.0)
    if emblem:
        s = w * 0.30; c = -h * 0.42
        o.append(prism([(-s, c - s * 0.7), (s, c - s * 0.7), (s * 1.15, c + s), (s * 0.5, c + s * 0.2), (0, c + s * 1.25), (-s * 0.5, c + s * 0.2), (-s * 1.15, c + s)], 0.05, col=GOLD_LIGHT))
    m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(face_deg + 90), 4, "Z") @ Matrix.Rotation(math.radians(-tilt), 4, "X")
    return [transform(q, m) for q in o]

def steps(y, n=2, w=0.34):
    return [box((w + 0.06 * (n - 1 - i), 0.10, 0.12 + 0.045 * i), (0, y + 0.085 * i, 0.105 + 0.0225 * i), STONE_LIGHT, bevel=0.014) for i in range(n)]

def turret(x, y, r, z1, roof_r, roof_h, z0=0.12, gold=True, rows=3, win=None):
    o = [drum([(r * 1.02, z0), (r * 0.98, z1 - 0.16), (r * 1.22, z1 - 0.07), (r * 1.22, z1), (r * 0.9, z1)], (x, y, 0), 12)]
    o.append(hoop(r * 1.0, z0, z0 + 0.09, 0.024, STONE_LIGHT, (x, y), 12))
    if gold: o.append(hoop(r * 1.2, z1 - 0.08, z1 - 0.01, 0.022, GOLD, (x, y), 12))
    o += [spire(roof_r, roof_h, (x, y, z1), rows, 6, (1,), lip=0.024, rib=0.021), finial((x, y, z1 + roof_h - 0.015), 0.80)]
    if win: o.append(window((x, y - r * 0.98, win), w=0.085, h=0.15))
    return o

def crown(z, r, h, points=7):
    """Royal crown: flared gold band, broad points tipped with pearls, faction velvet cap inside."""
    n = points * 2; vs, fs = [], []
    for k, (dr) in enumerate((0.0, -0.05)):
        for i in range(n):
            a = 2 * math.pi * (i + 0.0) / n - math.pi / 2; tip = i % 2 == 0
            for q, zz in ((r + dr, 0), (r * 1.08 + dr, h * 0.42), ((r * 1.28 if tip else r * 1.13) + dr, h if tip else h * 0.55)):
                vs.append(Vector((q * math.cos(a), q * math.sin(a), z + zz)))
    I = lambda k, i, l: (k * n + i % n) * 3 + l
    for i in range(n):
        for l in (0, 1):
            fs.append((I(0, i, l), I(0, i + 1, l), I(0, i + 1, l + 1), I(0, i, l + 1)))
            fs.append((I(1, i + 1, l), I(1, i, l), I(1, i, l + 1), I(1, i + 1, l + 1)))
        fs.append((I(0, i, 2), I(0, i + 1, 2), I(1, i + 1, 2), I(1, i, 2)))
    body = raw(vs, fs, [[(*rgb("FFC640"), 0)] * 4 for _ in fs]); gradient(body, 0.95, 1.12)
    o = [body, hoop(r, -0.035 + z, z + 0.05, 0.04, GOLD_LIGHT, sides=16)]
    o += ring(points, r * 1.27, lambda p, a: pearl(0.042, (p.x, p.y, z + h + 0.015)), -math.pi / 2)
    return o

# ---- tiers ----

def t1():
    """A squat fieldstone hut under one broad, overhanging timber-framed roof."""
    p = [plinth(1), drum([(0.53, 0.13), (0.49, 0.2), (0.46, 0.34), (0.45, 0.60)], sides=14)]
    p += bricks([(-128, .27, STONE_LIGHT), (-52, .25, STONE_DARK), (-40, .38, STONE_LIGHT), (-140, .39, STONE_DARK), (-24, .26, STONE_LIGHT), (-156, .26, STONE_LIGHT), (-116, .39, STONE_LIGHT), (-64, .37, STONE_LIGHT)], lambda z: 0.480 - 0.06 * (z - 0.2), 0.15, 0.09)
    p += [door((0, -0.50, 0.13), 0.25, 0.32), steps(-0.640, 2, 0.30)]
    # timber posts, wall plate and rafter ends carry the eaves
    for d in (-158, -118, -62, -22):
        a = math.radians(d); c, s = math.cos(a), math.sin(a); p.append(tube([(0.505 * c, 0.505 * s, 0.12), (0.50 * c, 0.50 * s, 0.57)], 0.036, WOOD, 6))
    p.append(lathe([(0.44, 0.48), (0.525, 0.52), (0.545, 0.54), (0.545, 0.60), (0.40, 0.60)], col=shade(WOOD, 1.10), sides=16, rot=(0, 0, -90), smooth=False))
    p += ring(12, 0.545, lambda q, a: block((0.13, 0.062, 0.075), (q.x, q.y, 0.530), WOOD_LIGHT, shade(WOOD_LIGHT, 1.15), (0, 0, a), 0.014), math.pi / 12)
    p += [spire(0.545, 0.78, (0, 0, 0.600), 4, lip=0.034, rib=0.030), finial((0, 0, 1.365), 1.03)]
    # barrel, crate and logs
    p += [lathe([(0.055, 0), (0.075, 0.07), (0.055, 0.15)], (0.44, -0.46, 0.13), WOOD, 8), lathe([(0.076, 0.055), (0.081, 0.06), (0.081, 0.085), (0.076, 0.09)], (0.44, -0.46, 0.13), IRON, 8)]
    p += [block((0.16, 0.16, 0.14), (-0.44, -0.45, 0.12), WOOD, WOOD_LIGHT, (0, 0, 25), 0.02)]
    p += [cyl(0.042, 0.042, 0.24, (0.60 + dx, -0.02, 0.17 + dz), WOOD_LIGHT, 7, (90, 0, 0)) for dx, dz in ((-0.045, 0), (0.045, 0), (0, 0.07))]
    p += [block((0.11, 0.09, 0.05), (0.63 * math.cos(a), 0.63 * math.sin(a), 0.105), STONE_DARK, STONE, (0, 0, math.degrees(a)), 0.018) for a in (-2.95, -2.68, -2.0, -1.12, -0.42)]
    return p

def t2():
    """Two stone stages with heavy battlements and one side turret under its own roof."""
    p = [plinth(2), drum([(0.61, 0.13), (0.58, 0.2), (0.53, 0.28), (0.52, 0.50), (0.56, 0.56), (0.56, 0.62), (0.30, 0.62)])]
    p += [merlons(12, 0.52, 0.61, size=(0.085, 0.15, 0.12), start=math.pi / 12, skip=lambda q: q.y > 0.15 or q.x < -0.2 or abs(q.x) < 0.2)]
    p += [drum([(0.44, 0.6), (0.41, 0.68), (0.39, 1.06), (0.50, 1.18), (0.515, 1.20), (0.515, 1.30), (0.42, 1.30), (0.42, 1.24), (0.28, 1.24)])]
    paint_where(p[-1], lambda c, n: n.z > 0.8 and c.z > 1.0 and math.hypot(c.x, c.y) < 0.41, FLOOR)
    p += bricks([(-52, .34, STONE_DARK), (-40, .44, STONE_LIGHT), (-118, .36, STONE_LIGHT), (-64, .46, STONE_LIGHT)], 0.535) + bricks([(-128, .80, STONE_LIGHT), (-30, .78, STONE_DARK), (-24, .92, STONE_LIGHT), (-112, .72, STONE_DARK)], 0.405, 0.12)
    p += [door((0, -0.565, 0.13), 0.25, 0.35), steps(-0.640, 1, 0.32)]
    p += [corbels(18, 0.44, 1.07), merlons(8, 0.475, 1.28, size=(0.10, 0.19, 0.17), start=math.pi / 8), drum([(0.30, 1.22), (0.30, 1.30)], sides=14)]
    p += [spire(0.425, 0.63, (0, 0, 1.33), 4, lip=0.032, eave=1.16), finial((0, 0, 1.945), 1.08)]
    p += [banner((0, -0.55, 1.24), 0.34, 0.44), window((0.275, -0.30, 0.82), -48)]
    p += [turret(-0.46, -0.24, 0.170, 0.94, 0.255, 0.50, gold=False, win=0.60)]
    p += [flag((0.46, 0.15, 1.30), 0.62, 0.36, 0.24)]
    return p

def t3():
    p = [plinth(3), drum([(0.60, 0.13), (0.58, 0.2), (0.54, 0.28), (0.53, 0.50), (0.56, 0.53), (0.56, 0.58), (0.30, 0.58)])]
    p += [merlons(12, 0.52, 0.57, size=(0.08, 0.14, 0.11), start=math.pi / 12, skip=lambda q: q.y > 0.1 or abs(q.x) > 0.42)]
    p += [drum([(0.40, 0.55), (0.36, 0.64), (0.35, 1.26), (0.47, 1.38), (0.48, 1.40), (0.48, 1.50), (0.39, 1.50), (0.39, 1.44), (0.26, 1.44)])]
    p += [hoop(0.475, 1.385, 1.455, 0.03, GOLD), corbels(18, 0.40, 1.27)]
    p += [window((sx * 0.235, -0.27, 0.98), -90 + sx * 40) for sx in (-1, 1)]
    p += bricks([(-122, .36, STONE_LIGHT), (-131, .45, STONE_DARK), (-58, .38, STONE_DARK), (-50, .46, STONE_LIGHT)], 0.545, 0.12) + bricks([(-108, .80, STONE_LIGHT), (-72, .74, STONE_DARK), (-150, 1.12, STONE_LIGHT), (-30, 1.12, STONE_LIGHT)], 0.36, 0.11)
    p += [merlons(10, 0.44, 1.48, size=(0.09, 0.155, 0.14), start=math.pi / 10), drum([(0.29, 1.42), (0.29, 1.50)], sides=14)]
    p += [spire(0.390, 0.75, (0, 0, 1.55), 4, eave=1.16), finial((0, 0, 2.28), 1.12)]
    for s in (-1, 1): p += [turret(s * 0.53, -0.13, 0.155, 0.98, 0.238, 0.52, win=0.62)]
    p += [door((0, -0.57, 0.13), 0.27, 0.36), steps(-0.632, 1, 0.34), banner((0, -0.52, 1.42), 0.27, 0.48)]
    p += [flag((0.43, 0.14, 1.5), 0.62, 0.32, 0.2)]
    return p

def t4():
    p = [plinth(4), drum([(0.62, 0.13), (0.59, 0.2), (0.55, 0.28), (0.54, 0.54), (0.58, 0.58), (0.58, 0.64), (0.30, 0.64)])]
    p += [merlons(14, 0.54, 0.63, size=(0.08, 0.13, 0.11), start=math.pi / 14, skip=lambda q: q.y > 0 or abs(q.x) > 0.34)]
    p += [drum([(0.40, 0.6), (0.36, 0.70), (0.35, 1.36), (0.46, 1.48), (0.47, 1.50), (0.47, 1.60), (0.39, 1.60), (0.39, 1.54), (0.26, 1.54)])]
    p += [hoop(0.465, 1.485, 1.56, 0.03, GOLD)]
    p += bricks([(-122, .36, STONE_LIGHT), (-131, .46, STONE_DARK), (-58, .38, STONE_DARK), (-49, .47, STONE_LIGHT)], 0.55, 0.12)
    p += [hoop(0.578, 0.575, 0.635, 0.02, GOLD, sides=18)]
    p += [[cyl(0.03, 0.045, 0.16, (sx * 0.27, -0.61, 0.13), IRON, 7), pearl(0.05, (sx * 0.27, -0.61, 0.31), WINDOW, 1)] for sx in (-1, 1)]
    p += [merlons(10, 0.43, 1.58, size=(0.09, 0.15, 0.14), start=math.pi / 10), drum([(0.31, 1.52), (0.31, 1.72)], sides=14)]
    p += [spire(0.400, 0.51, (0, 0, 1.73), 3, tiles=(2, 2, 1), tip=0.200, eave=1.12)]
    p += [crown(2.22, 0.225, 0.25), gradient(lathe([(0.17, 2.23), (0.185, 2.35), (0.15, 2.47), (0.08, 2.54), (0.0, 2.56)], col=TEAM, sides=12), 0.75, 1.0), finial((0, 0, 2.60), 0.85)]
    for s in (-1, 1):
        p += [turret(s * 0.48, -0.26, 0.15, 0.98, 0.232, 0.52, win=0.62), turret(s * 0.47, 0.28, 0.15, 1.42, 0.232, 0.56)]
        p += [banner((s * 0.27, -0.50, 1.46), 0.16, 0.42, -90 + s * 32, 12, False)]
    p += [door((0, -0.59, 0.13), 0.30, 0.38), steps(-0.632, 1, 0.36), banner((0, -0.52, 1.52), 0.27, 0.52)]
    p += [flag((s * 0.47, 0.28, 1.84), 0.45, 0.30 * s, 0.18) for s in (1,)]
    return p

def faction_share(o, n=90):
    """Share of the tower's in-game screen area that is faction coloured."""
    tree = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get()); a = o.data.color_attributes["Col"]; hit = team = 0
    p = math.radians(63); d = Vector((0, math.cos(p), -math.sin(p))); up = Vector((0, math.sin(p), math.cos(p)))
    for i in range(n):
        for j in range(n):
            f = tree.ray_cast(Vector((2 * i / n - 1, 0, 0.6)) + up * (3 * j / n - 1.5) - d * 8, d)[2]
            if f is not None: hit += 1; team += a.data[o.data.polygons[f].loop_start].color[3] > 0.5
    return team / hit

T = []
for i, f in enumerate((t1, t2, t3, t4)):
    o = join(f(), "Body"); ao(o, strength=0.48, rays=12 if DRAFT else 28); T.append(o)
    zs = max(v.co.z for v in o.data.vertices); rr = max(math.hypot(v.co.x, v.co.y) for v in o.data.vertices)
    print("TIER %d tris=%d top=%.2f radius=%.2f faction=%.0f%%" % (i + 1, tris(o), zs, rr, 100 * faction_share(o)))
    if not DRAFT:
        for q in T: q.name = q.data.name = "Old"
        o.name = "Body"; export(o, "Towers/Keep_T%d" % (i + 1))

def shot(items, name, x, y, ppu, samples=24, transparent=False, z=0.0):
    """Renders only a window of the real 20-unit-tall game view, so that the perspective is the player's. x, y = window size in units."""
    sc = bpy.context.scene; span = 20.0; rd = sc.render; rd.use_border = rd.use_crop_to_border = True
    H = int(span * ppu); W = int(x * ppu)
    rd.border_min_x, rd.border_max_x, rd.border_min_y, rd.border_max_y = 0, 1, 0.5 - y / 2 / span, 0.5 + y / 2 / span
    preview(items, "keep/" + name, span=span, look=(0, 0, z), size=(W, H), samples=samples, transparent=transparent, ground=None if transparent else "8FC46E")
    rd.use_border = rd.use_crop_to_border = False
TEAMS_ALL = ("neutral", "blue", "red", "gold", "purple")
row = lambda team, y=0: [(o, team, ((i - 1.5) * 1.85, y)) for i, o in enumerate(T)]
shot(row("blue"), "lineup", 7.6, 2.9, 240, z=0.72)
shot(row("blue"), "small", 7.6, 2.9, 69, 64, z=0.72)
if not DRAFT or "--teams" in sys.argv:
    shot(sum([row(t, (2 - i) * 2.6) for i, t in enumerate(TEAMS_ALL)], []), "factions", 7.6, 12.6, 130, z=0.72)
    shot(sum([row(t, (2 - i) * 2.6) for i, t in enumerate(TEAMS_ALL)], []), "small_factions", 7.6, 12.6, 69, 64, z=0.72)
for a in sys.argv:
    if a.startswith("--close"): shot([(T[int(a[-1]) - 1], "blue", (0, 0))], "close" + a[-1], 2.2, 2.4, 420, z=0.8)
