"""Mage tower, tiers 1-4: a crooked spire under swirling star-shaped roofs, with a crystal floating over the collar."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
reset()

NIGHT = "3A3560"                                   # dark enamel behind the crystal, so cyan reads on every faction
TAU = 2 * math.pi
polar = lambda r, deg, z=0: Vector((r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)), z))


# ---- helpers ----

def crook(H, amp):
    """Centre line of a slightly S-bent spire that starts and ends on the axis."""
    return lambda z: Vector((amp * math.sin(TAU * z / H), 0.35 * amp * math.sin(math.pi * z / H), 0)) if 0 < z < H else Vector((0, 0, 0))

def loft(rings, col, cap=True, smooth=True, glow=0):
    """Skins equal-length loops of points, bottom to top."""
    bm = bmesh.new(); R = [[bm.verts.new(p) for p in r] for r in rings]; n = len(R[0])
    for a, b in zip(R, R[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if cap: bm.faces.new(R[0][::-1]); bm.faces.new(R[-1])
    return _obj(bm, col, smooth, glow)

def _obj(bm, col, smooth, glow):
    from kf import _object
    return _object(bm, "loft", col, (0, 0, 0), (0, 0, 0), glow, 0, smooth)

def spire(prof, path, sides=14, col=STONE_LIGHT, twist=0.0):
    """Stone shaft along a bent centre line; prof = [(r, z)]."""
    z0, z1 = prof[0][1], prof[-1][1]
    o = loft([[path(z) + polar(r, 360 * i / sides + twist * (z - z0) / (z1 - z0), z) for i in range(sides)] for r, z in prof], col)
    return gradient(o, 0.92, 1.08)

def band(r, z, path=lambda z: Vector((0, 0, 0)), h=0.06, col=STONE_LIGHT, sides=16, out=0.03):
    c = path(z); return lathe([(r - 0.03, z - h / 2), (r + out, z - h * 0.3), (r + out, z + h * 0.3), (r - 0.03, z + h / 2)], (c.x, c.y, 0), col, sides)

def swirl(at, r, h, r_top=0.12, rows=4, points=6, twist=55, start=-90, lean=(0, 0), ridge=None, tiles=12, lift=0.10, power=1.9, fat=0.026, star=0.13, hem=0.0):
    """Swooping witch-hat roof: clean stepped tile courses, eaves drawn out into upturned points, ribs spiralling to the top."""
    at = Vector(at); n = tiles * 2; L = Vector((lean[0], lean[1], 0))
    def P(deg, t, k=1.0, dz=0.0):
        f = (1 - t) ** power; w = (0.5 + 0.5 * math.cos(math.radians((deg - start - twist * t) * points))) ** 1.4; fade = (1 - t) ** 2.5
        rad = (r_top + (r - r_top) * f) * (1 - star * (1 - w) * fade) * k
        return at + L * t * t + polar(rad, deg, h * t + lift * w * fade + dz)
    A = [start + 360 * i / n for i in range(n)]; rings, tone = [], []
    for j in range(rows):
        t0, t1 = (j / rows) ** 0.92, ((j + 1) / rows) ** 0.92; k = 1.0 if j == 0 else 1.0 + 0.030 / (r_top + (r - r_top) * (1 - t0) ** power); dz = 0.0 if j == 0 else 0.004
        rings += [[P(d, t0, k, dz - 0.028) for d in A], [P(d, t0, k * 0.995, dz + 0.006) for d in A], [P(d, t1) for d in A]]; tone += [0.80, 1.0, 0.86]
    if hem: rings.insert(2, [P(d, hem, 1.0, 0.012) for d in A]); tone.insert(2, 1.0)
    o = loft([[P(d, 0, 0.5, 0.02) for d in A]] + rings, TEAM); a = o.data.color_attributes["Col"]
    for p in o.data.polygons:
        ids = list(p.vertices); j = min(ids) // n; cols = sorted({v % n for v in ids}); i = cols[0] if cols[-1] - cols[0] < 2 else n - 1
        for l in p.loop_indices:
            q = o.data.loops[l].vertex_index // n; k = 0.6 if j == 0 else tone[max(0, q - 1)]
            if j: k *= 1.0 if ((i + (j - 1) // 3) // 2) % 2 == 0 else 0.87
            if j and hem: k = tone[max(0, q - 1)] * (1.0 if ((i + (j - 2) // 3) // 2) % 2 == 0 else 0.87)
            a.data[l].color_srgb = (*rgb(GOLD), 0.0) if hem and j in (1, 2) else (k, k, min(1, k * 1.03), 1.0)
    out = [o]
    if ridge:
        m = rows * 2
        for c in range(points):
            pts = [P(start + 360 * c / points + twist * t, t, 1.0, 0.026) for t in (i / m for i in range(m + 1))]
            out += [tube(pts, fat, ridge, 4, 0.75), ball(fat * 1.8, pts[0], ridge, detail=1)]
    return out

def hat(at, r, h, lean, start=-90, hem=0.0):
    """Closed little witch hat with a bent tip and a finial."""
    tip = Vector(at) + Vector((lean[0], lean[1], h))
    return [swirl(at, r, h, 0.015, 3, 6, 40, start, lean, None, tiles=8, lift=0.03, power=1.3, star=0.05, hem=hem), ball(0.045, tip + Vector((0, 0, 0.02)), GOLD, detail=1)]

def turret(at, r, h, roof_r, roof_h, lean, lit=-90, foot=0.2, hem=0.0):
    """Corbelled side turret. `at` is the top of its corbel."""
    x, y, z = at
    b = lathe([(0.02, z - foot), (r * 0.6, z - foot * 0.55), (r * 1.12, z), (r * 1.12, z + 0.04), (r, z + 0.05), (r * 0.96, z + h)], (x, y, 0), STONE, 10); gradient(b, 0.78, 1.05)
    arm = tube([(x * 0.42, y * 0.42, z - 0.30), (x * 0.74, y * 0.74, z - 0.17), (x * 0.97, y * 0.97, z - 0.01)], 0.075, STONE_LIGHT, 6)
    f = polar(r * 0.97, lit, z + h * 0.30); return [b, arm, window((x + f.x, y + f.y, f.z), lit, 0.085, 0.15), band(r * 1.0, z + h - 0.02, lambda q: Vector((x, y, 0)), 0.05, GOLD, 10, 0.02), hat((x, y, z + h - 0.01), roof_r, roof_h, lean, lit, hem)]

def circle(r=0.54, w=0.085, col=TEAM):
    """Faction enamel summoning circle let into the foundation, edged in pale stone."""
    return [lathe([(r + w / 2 + 0.018, 0.13), (r + w / 2 + 0.012, 0.150), (r - w / 2 - 0.012, 0.150), (r - w / 2 - 0.02, 0.13)], col=STONE_LIGHT, sides=24),
            lathe([(r + w / 2, 0.145), (r + w / 2 - 0.006, 0.160), (r - w / 2, 0.161)], col=col, sides=24), lathe([(r - w / 2 - 0.006, 0.15), (r - w / 2 - 0.012, 0.166)], col=STONE, sides=24)]

def skylight(at, w=0.15, h=0.22, back=46, yaw=0, frame=STONE_LIGHT):
    """Glowing arched window lying back on the roof so that the high camera looks straight into it."""
    arch = lambda w, h, z: [(-w / 2, z), (w / 2, z), (w / 2, z + h * 0.6), (w * 0.3, z + h * 0.88), (0, z + h), (-w * 0.3, z + h * 0.88), (-w / 2, z + h * 0.6)]
    o = [prism(arch(w * 1.5, h * 1.3, -h * 0.13), 0.12, (0, 0, 0), frame, bevel=0.012), prism(arch(w, h, 0), 0.03, (0, -0.056, 0), WINDOW, glow=0.55),
         box((0.022, 0.03, h * 0.95), (0, -0.066, h * 0.47), frame, bevel=0), box((w, 0.026, 0.022), (0, -0.066, h * 0.42), frame, bevel=0)]
    M = Matrix.Translation(at) @ Euler((math.radians(-back), 0, math.radians(yaw)), "XYZ").to_matrix().to_4x4(); return [transform(p, M) for p in o]

def sprout(at, k=1.0):
    """Cluster of wild crystals growing out of the foundation."""
    x, y, z = at; return [gem((x + dx * k, y + dy * k, z), 0.062 * k * q, 0.17 * k * q, 0.03, 5, (a, b, 0), big=False) for dx, dy, q, a, b in ((0, 0, 1, -8, 3), (0.075, -0.03, 0.7, 4, 14), (-0.07, -0.035, 0.6, 4, -14))]

def lights(prof, path, spots, w=0.12, h=0.22):
    """Glowing windows on the shaft; spots = [(heading, sill z)]."""
    out = []
    for a, z in spots:
        r = [q[0] + (e[0] - q[0]) * (z - q[1]) / (e[1] - q[1]) for q, e in zip(prof, prof[1:]) if q[1] <= z <= e[1]][0]; v = path(z) + polar(r - 0.005, a, z); out.append(window(v, a, w, h))
    return out

GLYPHS = [[(0, -0.5, 0, 0.5), (0, 0.45, 0.32, 0.1), (0, 0.1, 0.32, -0.25)], [(-0.3, -0.45, 0, 0.45), (0.3, -0.45, 0, 0.45), (-0.2, -0.1, 0.2, -0.1)],
          [(0, -0.5, 0, 0.5), (-0.3, 0.5, 0, 0.12), (0.3, 0.5, 0, 0.12)], [(-0.28, 0, 0, 0.45), (0, 0.45, 0.28, 0), (0.28, 0, 0, -0.45), (0, -0.45, -0.28, 0)]]

def runestone(at, h, w, yaw=0, lean=(0, 0), glyph=0, back=16):
    """Leaning monolith; its face tilts up to the camera and carries a glowing rune."""
    o = [prism([(-w / 2, 0), (w / 2, 0), (w * 0.46, h * 0.72), (w * 0.16, h), (-w * 0.34, h * 0.86), (-w * 0.5, h * 0.5)], w * 0.62, (0, 0, 0), STONE_DARK, bevel=0.022)]; gradient(o[0], 0.75, 1.18)
    s = h * 0.46
    for x0, z0, x1, z1 in GLYPHS[glyph]:
        a, b = Vector((x0 * s, 0, z0 * s)), Vector((x1 * s, 0, z1 * s)); d = b - a
        o.append(box((d.length + 0.02, 0.03, 0.03), (a + b) / 2 + Vector((0, -w * 0.31, h * 0.45)), MAGIC, (0, -math.degrees(math.atan2(d.z, d.x)), 0), bevel=0, glow=0.8))
    M = Matrix.Translation(at) @ Euler((math.radians(-back + lean[1]), math.radians(lean[0]), math.radians(yaw)), "XYZ").to_matrix().to_4x4()
    return [transform(p, M) for p in o]

def collar(r, z, col, gems=0):
    """Dish on top of the roof: bright rim, dark enamel bowl, glowing core under the crystal."""
    o = [lathe([(r * 0.80, z - 0.10), (r * 1.02, z - 0.03), (r * 1.10, z + 0.02), (r * 1.08, z + 0.06), (r * 0.86, z + 0.06)], col=col, sides=18),
         lathe([(r * 0.88, z + 0.055), (r * 0.86, z + 0.064), (r * 0.5, z + 0.066)], col=NIGHT, sides=18),
         lathe([(r * 0.42, z + 0.06), (r * 0.36, z + 0.078), (r * 0.1, z + 0.08)], col="2F9FD0", sides=12, glow=0.25)]
    return o + ring(gems, r * 1.10, lambda p, a: ball(0.03, (p.x, p.y, z + 0.03), MAGIC, detail=1, glow=0.6, smooth=False), math.pi / max(1, gems))

def claw(deg, r0, z0, bulge, h, tip, w=0.07, col=GOLD, n=9):
    """Golden crescent standing in a radial plane, curling over the crystal."""
    mid = [(r0 + (tip - r0) * t + bulge * math.sin(math.pi * t ** 0.85), z0 + h * t) for t in (i / n for i in range(n + 1))]; inner, outer = [], []
    for i, (x, z) in enumerate(mid):
        a, b = mid[max(0, i - 1)], mid[min(n, i + 1)]; d = Vector((b[0] - a[0], b[1] - a[1])).normalized(); t = i / n; k = w * (0.62 * math.sin(math.pi * min(1, 0.30 + 0.70 * t)) + 0.06)
        inner.append((x - d.y * k, z + d.x * k)); outer.append((x + d.y * k, z - d.x * k))
    o = prism(outer + inner[::-1], w * 0.95, (0, 0, 0), col, (0, 0, deg), bevel=0.014); return gradient(o, 0.86, 1.12)

def banner(at, w, h, face=-90, tilt=0):
    """Faction cloth with a pale crystal emblem and a gold rod."""
    pts = [(-w / 2, 0), (-w / 2, -h * 0.8), (0, -h), (w / 2, -h * 0.8), (w / 2, 0)]; e = w * 0.27; c = -h * 0.45
    o = [prism(pts, 0.03, (0, 0, 0), TEAM), prism([(0, c - e * 1.5), (e, c), (0, c + e * 1.5), (-e, c)], 0.02, (0, -0.016, 0), CLOTH_WHITE), box((w * 1.25, 0.05, 0.045), (0, -0.005, 0.01), GOLD, bevel=0.012)]
    M = Matrix.Translation(at) @ Euler((math.radians(tilt), 0, math.radians(face + 90))).to_matrix().to_4x4(); return [transform(p, M) for p in o]

def gem(at, r, up, down, sides=6, tilt=(0, 0, 0), start=0, big=True):
    """Faceted crystal; neighbouring facets alternate in tone so that it sparkles as it turns."""
    ringz = [(r * 0.86, -down * 0.32), (r, up * 0.16)] if big else [(r, 0)]
    bm = bmesh.new(); lo = bm.verts.new((0, 0, -down)); hi = bm.verts.new((0, 0, up))
    R = [[bm.verts.new(polar(q, start + 360 * i / sides, z)) for i in range(sides)] for q, z in ringz]
    for i in range(sides):
        j = (i + 1) % sides; bm.faces.new((lo, R[0][j], R[0][i])); bm.faces.new((R[-1][i], R[-1][j], hi))
        for a, b in zip(R, R[1:]): bm.faces.new((a[i], a[j], b[j], b[i]))
    o = _obj(bm, MAGIC, False, 0.4); tones = [("A6F7FF", 0.40), ("35C3EE", 0.34), ("7DF3FF", 0.38), ("2AA8E0", 0.32), ("94F5FF", 0.40), ("3FCBF2", 0.34)]
    for p in o.data.polygons:
        k = int(((math.degrees(math.atan2(p.center.y, p.center.x)) - start) % 360) / (360 / sides)); c, g = tones[k % 6]
        if p.normal.z < -0.2: c = mix(c, "1E7FC4", 0.45)
        i = p.index; paint_where(o, lambda ce, no, q=p: (ce - q.center).length < 1e-6, c, g)
    return transform(o, Matrix.Translation(at) @ Euler([math.radians(a) for a in tilt]).to_matrix().to_4x4())

def stairs(y, w=0.30, n=2):
    return [box((w + 0.09 * i, 0.09, 0.05 * (n - i)), (0, y - 0.075 * i, 0.12 + 0.025 * (n - i)), STONE_LIGHT, bevel=0.014) for i in range(n)]


# ---- tiers ----

def t1():
    p = [plinth(1), circle(col=STONE_DEEP), sprout((0.20, -0.52, 0.14), 0.9), sprout((-0.60, 0.02, 0.12), 0.9)]; still = crook(1, 0)
    p.append(spire([(0.37, 0.13), (0.35, 0.20), (0.31, 0.30), (0.30, 0.62)], still, 12))
    p += ring(6, 0.34, lambda q, a: cyl(0.045, 0.038, 0.52, (q.x, q.y, 0.13), WOOD, 6), math.radians(30))
    p.append(band(0.32, 0.62, h=0.07, col=WOOD_LIGHT, sides=12, out=0.05))
    p += [door((0, -0.33, 0.13), 0.20, 0.30), stairs(-0.44, 0.26, 1)]
    p += [swirl((0, 0, 0.62), 0.58, 0.36, 0.13, rows=3, twist=40, start=-60), collar(0.155, 0.96, WOOD_LIGHT), skylight((0, -0.455, 0.70), 0.115, 0.15, 50, 0, WOOD_LIGHT)]
    p += [runestone((-0.47, -0.32, 0.10), 0.36, 0.19, -18, (-6, 0), 0), runestone((0.47, -0.30, 0.10), 0.30, 0.18, 20, (8, 0), 1)]
    s = [gem((0, 0, 1.20), 0.105, 0.17, 0.13)]
    return p, s, 1.20

def t2():
    p = [plinth(2), circle()]; H = 1.10; c = crook(H, 0.06)
    prof = [(0.38, 0.13), (0.36, 0.22), (0.30, 0.34), (0.26, 0.55), (0.245, 0.75), (0.25, 0.88), (0.31, 0.96), (0.33, 1.02)]
    p.append(spire(prof, c, 12)); p += [band(0.365, 0.20, c), band(0.255, 0.70, c)]
    p += [door((0, -0.36, 0.13), 0.21, 0.32), stairs(-0.46)]
    p += [swirl((0, 0, 0.94), 0.59, 0.42, 0.155, rows=4, twist=52, start=-68, ridge=CLOTH_WHITE), collar(0.185, 1.35, STONE_LIGHT), skylight((0.015, -0.465, 1.025), yaw=2)]
    p += [runestone((-0.47, -0.32, 0.10), 0.42, 0.20, -16, (-6, 0), 0), runestone((0.47, -0.30, 0.10), 0.36, 0.19, 18, (8, 0), 2)]
    z = 1.64; s = [gem((0, 0, z), 0.13, 0.20, 0.16)]
    s += [gem(polar(0.24, a, z - 0.04), 0.042, 0.085, 0.07, 4, (0, 14, a), big=False) for a in (90, 210, 330)]
    return p, s, z

def t3():
    p = [plinth(3), circle()]; H = 1.42; c = crook(H, 0.06)
    prof = [(0.40, 0.13), (0.38, 0.24), (0.31, 0.36), (0.27, 0.60), (0.25, 0.90), (0.25, 1.10), (0.31, 1.20), (0.33, 1.28)]
    p.append(spire(prof, c, 12)); p += [band(0.385, 0.22, c)]
    p += [door((0, -0.38, 0.13), 0.22, 0.34), stairs(-0.48), lights(prof, c, [(-142, 0.42), (-38, 0.42)]), banner((c(0.95).x, -0.30, 1.00), 0.21, 0.42, tilt=-5)]
    p += [swirl((0, 0, 1.22), 0.54, 0.46, 0.17, rows=4, twist=58, start=-68, ridge=GOLD), collar(0.205, 1.67, GOLD), skylight((0.015, -0.43, 1.32), 0.14, 0.21, yaw=2)]
    p += [turret((-0.49, -0.10, 0.62), 0.135, 0.27, 0.25, 0.44, (-0.05, 0.03)), turret((0.50, 0.02, 0.84), 0.13, 0.25, 0.24, 0.42, (0.05, 0.03))]
    p += [runestone((-0.44, -0.38, 0.10), 0.36, 0.19, -14, (-5, 0), 0), runestone((0.45, -0.36, 0.10), 0.42, 0.20, 16, (7, 0), 3)]
    z = 2.00; s = [gem((0, 0, z), 0.165, 0.26, 0.20)]
    s += [gem(polar(0.29, a, z - 0.06), 0.045, 0.10, 0.08, 4, (0, 14, a), big=False) for a in (45, 135, 225, 315)]
    return p, s, z

def t4():
    p = [plinth(4), circle(0.535, 0.12)]; H = 1.65; c = crook(H, 0.05)
    prof = [(0.41, 0.13), (0.40, 0.26), (0.34, 0.38), (0.30, 0.70), (0.27, 1.00), (0.27, 1.26), (0.33, 1.38), (0.35, 1.46)]
    p.append(spire(prof, c, 12)); p += [band(0.41, 0.24, c)]
    p += [door((0, -0.39, 0.13), 0.24, 0.36), stairs(-0.50), banner((c(1.1).x, -0.33, 1.16), 0.23, 0.46, tilt=-5)]
    p += [swirl((0, 0, 1.38), 0.55, 0.48, 0.22, rows=4, twist=58, start=-68, ridge=GOLD, hem=0.035), collar(0.26, 1.85, GOLD, 4), skylight((0.015, -0.45, 1.475), 0.15, 0.20, yaw=2, frame=GOLD)]
    p += [claw(a, 0.27, 1.88, 0.23, 0.72, 0.17, 0.085) for a in (40, 140)] + [claw(a, 0.27, 1.88, 0.18, 0.38, 0.33, 0.07) for a in (213, 327)]
    p += [runestone((-0.325, -0.52, 0.12), 0.24, 0.15, -10, (-5, 0), 0), runestone((0.325, -0.52, 0.12), 0.24, 0.15, 10, (5, 0), 3)]
    p += [turret((-0.50, 0.06, 0.96), 0.14, 0.28, 0.27, 0.48, (-0.04, 0.03), hem=0.055), turret((0.51, 0.10, 1.08), 0.135, 0.28, 0.265, 0.46, (0.04, 0.03), hem=0.055)]
    p += [turret((-0.41, -0.33, 0.44), 0.125, 0.24, 0.25, 0.38, (-0.03, -0.02), hem=0.055), turret((0.42, -0.31, 0.52), 0.12, 0.24, 0.245, 0.38, (0.03, -0.02), hem=0.055)]
    z = 2.22; s = [gem((0, 0, z), 0.215, 0.36, 0.25)]
    s += [gem(polar(0.285, a, z - 0.10), 0.04, 0.09, 0.075, 4, (0, 10, a), big=False) for a in (0, 90, 180, 270)]
    return p, s, z


# ---- checks, export, previews ----

def clearance(body, spin):
    """Smallest gap between the body and the volume swept by the spinning mesh."""
    dg = bpy.context.evaluated_depsgraph_get(); tree = BVHTree.FromObject(body, dg); gap = 9
    for k in range(72):
        m = Matrix.Rotation(TAU * k / 72, 4, "Z")
        for e in spin.data.edges:
            a, b = (spin.data.vertices[i].co for i in e.vertices)
            for t in (0, 0.5): gap = min(gap, tree.find_nearest(m @ a.lerp(b, t))[3])
    return gap

def team_share(obs):
    """Fraction of the visible tower that is faction coloured, seen along the game camera."""
    dg = bpy.context.evaluated_depsgraph_get(); trees = [(o, BVHTree.FromObject(o, dg)) for o in obs]; a = math.radians(63)
    d = Vector((0, math.cos(a), -math.sin(a))); up = Vector((0, math.sin(a), math.cos(a))); hit = team = 0
    for i in range(-50, 51):
        for j in range(-50, 110):
            o0 = Vector((i / 60, 0, 0)) + up * (j / 60) - d * 9; best = None
            for o, t in trees:
                h = t.ray_cast(o0, d)
                if h[3] is not None and (best is None or h[3] < best[0]): best = (h[3], o, h[2])
            if best: hit += 1; team += best[1].data.color_attributes["Col"].data[best[1].data.polygons[best[2]].loop_start].color[3] > 0.5
    return team / hit

def shot(items, name, w, h, px, look=(0, 0, 0.8), pitch=63):
    """Preview through the far-away game camera (22 units of board visible), rendering only w x h units at px pixels per unit."""
    r = bpy.context.scene.render; span = 22; k = h / span / 2
    r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = 0, 1, 0.5 - k, 0.5 + k
    return preview(items, name, span=span, look=look, size=(int(w * px), int(span * px)), samples=24, pitch=pitch)

def main():
    T = []; bad = []; budget = (2500, 3500, 5000, 7000)
    for i, make in enumerate((t1, t2, t3, t4)):
        b, s, z = make(); b = join(b, "Body"); s = join(s, "Spin"); gap = clearance(b, s)
        ao(b, 0.45, 0.4); ao(s, 0.2, 0.2, ground=False); v = [q.co for q in b.data.vertices]
        print("T%d body=%d spin=%d total=%d/%d crystal_z=%.2f top=%.2f team=%.0f%% radius=%.2f low=%.3f gap=%.3f" % (i + 1, tris(b), tris(s), tris(b) + tris(s), budget[i], z,
              max(max(q.z for q in v), max(q.co.z for q in s.data.vertices)), 100 * team_share((b, s)), max(math.hypot(q.x, q.y) for q in v), min(q.z for q in v), gap))
        if gap < 0.025 or tris(b) + tris(s) > budget[i]: bad.append(i + 1)
        b.name, s.name = "Body", "Spin"; export([b, s], "Towers/Mage_T%d" % (i + 1)); b.name, s.name = "B%d" % i, "S%d" % i; T.append((b, s))
    row = lambda team, y=0, dx=1.75: [(o, team, ((i - 1.5) * dx, y)) for i, pair in enumerate(T) for o in pair]
    q = set(sys.argv)
    shot(row("blue"), "mage/lineup", 7.2, 3.1, 230)
    shot(row("blue"), "mage/small", 7.2, 3.0, 69)
    assert not bad, "clearance or triangle budget broken on tiers %s" % bad
    if "--quick" in q: return
    shot([x for k, t in enumerate(("neutral", "red", "gold", "purple")) for x in row(t, 3.6 - 2.4 * k)], "mage/factions", 7.4, 10, 150)
    shot([x for k, t in enumerate(("neutral", "blue", "gold")) for x in row(t, 2.4 - 2.4 * k)], "mage/small_factions", 7.4, 7.6, 69)
    for i, pair in enumerate(T): shot(list(pair), "mage/T%d" % (i + 1), 2.4, 2.4, 380, look=(0, 0, 0.75 + 0.15 * i))
    shot(row("blue"), "mage/front", 7.4, 3.6, 220, look=(0, 0, 1.2), pitch=20)

main()
