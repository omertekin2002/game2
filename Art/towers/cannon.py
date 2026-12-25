"""Cannon tower, tiers 1-4. Body = bastion with a tiled skirt roof; Turret = gun, spun by the engine about Z.
Run: Art/kfrun Art/towers/cannon.py [--export] [--quick]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
from kf import _object
reset()
RND = random.Random(7)
cos, sin, pi = math.cos, math.sin, math.pi
BRONZE, BRONZE_L, GUN, GUN_L = "B4703A", "E0A060", "3A3F5C", "5C6488"

# ---------------------------------------------------------------- helpers
def tint(ob, ks):
    """Multiplies paint by a per-vertex factor."""
    a = ob.data.color_attributes["Col"]
    for l in ob.data.loops:
        c = a.data[l.index].color_srgb; k = ks[l.vertex_index]; a.data[l.index].color_srgb = (*(min(1, q * k) for q in c[:3]), c[3])
    return ob

def orb(r, at, col, squash=1.0, sides=8, rings=4):
    """Fully smooth low-poly sphere."""
    o = lathe([(r * sin(pi * k / rings), -r * squash * cos(pi * k / rings)) for k in range(rings + 1)], at, col, sides)
    a = o.data.attributes.get("sharp_edge")
    if a: o.data.attributes.remove(a)
    return o

def drop(ob, test):
    """Deletes faces for which test(face) is true."""
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if test(f)], context="FACES"); bm.to_mesh(ob.data); bm.free(); return ob

def uncap(ob): return drop(ob, lambda f: len(f.verts) > 4)

VIEW = Vector((0, cos(math.radians(63)), -sin(math.radians(63))))
def cull(ob, spins):
    """Removes faces the fixed camera can never see (undersides; for the still Body also the steep backs)."""
    return drop(ob, (lambda f: f.normal.z < -0.75) if spins else (lambda f: f.normal.dot(VIEW) > 0.45))

def hoop(prof, col, sides=20, at=(0, 0, 0)):
    """Open ring: the profile closes on itself below, so nothing is capped at the top."""
    return uncap(lathe(prof + [(prof[-1][0], prof[0][1])], at, col, sides))

def brick(w, h, d, x, y, z, a, col):
    """Raised wall block: a bevelled face and its four chamfers, open at the back (10 triangles)."""
    bm = bmesh.new(); k = 0.016
    B = [bm.verts.new((0, sx * w / 2, sz * h / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    F = [bm.verts.new((d, sx * (w / 2 - k), sz * (h / 2 - k))) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm.faces.new(F)
    for i in range(4): bm.faces.new((B[i], B[(i + 1) % 4], F[(i + 1) % 4], F[i]))
    return _object(bm, "brick", col, (x, y, z), (0, 0, a), 0, 0, False)

def skirt(r0, z0, r1, z1, n, rows, at=(0, 0), trim=WOOD, thick=0.028, flare=0.10, under=True):
    """Ring of chunky round-ended roof tiles from (r0, z0) down to the eave (r1, z1)."""
    def prof(t):  # slightly concave slope
        return r0 + (r1 - r0) * t, z0 + (z1 - z0) * (t + flare * sin(pi * t))
    bm = bmesh.new(); ks = []
    nr, nz = (z0 - z1), (r1 - r0); L = math.hypot(nr, nz); nr /= L; nz /= L
    for row in range(rows):
        ta, tb = row / rows - (0.02 if row else 0), (row + 1) / rows
        for i in range(n):
            mid = 2 * pi * (i + 0.5 * (row % 2)) / n; hw = pi / n * 0.93; tone = RND.choice((0.90, 0.96, 1.0, 1.0)); vs = []
            def P(t, off, lift):
                r, z = prof(t); r += nr * lift; z += nz * lift; return bm.verts.new((r * cos(mid + off), r * sin(mid + off), z))
            top = [P(ta, hw, 0.006), P(ta, -hw, 0.006)]; low = [P(tb - 0.30 / rows, -hw, thick), P(tb, -hw * 0.5, thick), P(tb, hw * 0.5, thick), P(tb - 0.30 / rows, hw, thick)]
            bot = [P(tb - 0.30 / rows, -hw, 0), P(tb, -hw * 0.5, 0), P(tb, hw * 0.5, 0), P(tb - 0.30 / rows, hw, 0)]
            bm.faces.new((top[0], top[1], low[0], low[3])); bm.faces.new(low)
            if at[1] + sin(mid) > -0.15 and sin(mid) > 0.1:   # the lips of the far side are never seen
                for q in bot: bm.verts.remove(q)
                ks += [0.74 * tone] * 2 + [tone] * 4; continue
            for k in range(3): bm.faces.new((low[k], bot[k], bot[k + 1], low[k + 1]))
            ks += [0.74 * tone] * 2 + [tone] * 4 + [0.62] * 4
    bmesh.ops.recalc_face_normals(bm, faces=[])
    o = tint(_object(bm, "tiles", TEAM, (at[0], at[1], 0), (0, 0, 0), 0, 0, False), ks); out = [o]
    if under:
        a, b = prof(0), prof(1)
        out.append(lathe([(a[0] - 0.03, z1 - 0.05), (r1 - 0.012, z1 - 0.045), (r1 - 0.012, z1 + 0.004), (a[0], a[1] + 0.004)], (at[0], at[1], 0), TEAM_DARK, n))
        paint_where(out[-1], lambda c, m: m.z < 0.35, trim)
        uncap(out[-1])
    return out

def wall(prof, sides, courses, blocks, col=STONE, low=0.84):
    """Stone drum with raised blocks; only the side the player sees gets blocks."""
    o = [gradient(lathe(prof, col=col, sides=sides), low, 1.04)]
    def rad(z):
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            if z0 <= z <= z1 and z1 > z0: return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return prof[-1][0]
    for j, z in enumerate(courses):
        for i in range(blocks):
            a = 180 + 180 * (i + 0.5 * (j % 2)) / blocks + RND.uniform(-3, 3)
            if RND.random() < 0.35: continue
            w = RND.uniform(0.11, 0.17); r = rad(z); t = math.radians(a)
            o.append(brick(w, 0.095, 0.024, (r - 0.004) * cos(t), (r - 0.004) * sin(t), z, a, RND.choice((STONE_LIGHT, STONE, "BDB7CA", "E8DED8"))))
    return o

def merlons(count, r, z, size, trim=None, start=0.0):
    def one(p, a):
        o = [box((size * 0.62, size, size * 0.95), (p.x, p.y, z + size * 0.47), STONE, (0, 0, a), 0)]
        o.append(box((size * 0.80, size * 1.16, size * 0.30), (p.x, p.y, z + size * 1.04), trim or STONE_LIGHT, (0, 0, a), 0.016, 0.86))
        return o
    return ring(count, r, one, start)

def balls(x, y, z, r=0.052, col=GUN):
    o = [orb(r, (x + r * 1.12 * cos(a), y + r * 1.12 * sin(a), z + r), col) for a in (0.5, 0.5 + 2 * pi / 3, 0.5 + 4 * pi / 3)] + [orb(r, (x, y, z + r * 2.55), GUN_L)]
    return o

def keg(x, y, z, r=0.07, h=0.15):
    return [gradient(lathe([(r * 0.8, 0), (r, h * 0.35), (r, h * 0.65), (r * 0.8, h)], (x, y, z), WOOD_LIGHT, 9), 0.75, 1.05), uncap(cyl(r * 1.05, r * 1.05, h * 0.2, (x, y, z + h * 0.40), IRON, 9))]

HEATER = [(-0.5, 0.42), (-0.46, -0.05), (-0.28, -0.40), (0, -0.62), (0.28, -0.40), (0.46, -0.05), (0.5, 0.42), (0.25, 0.47), (0, 0.55), (-0.25, 0.47)]
def shield(at, heading, s=0.24, lean=20, rim=GOLD):
    """Heater shield with a rim and a cannonball boss; `heading` is the outward direction, lean tips the face skywards."""
    o = [prism([(x * s, z * s) for x, z in HEATER], 0.035, (0, 0, 0), rim), prism([(x * s * 0.78, z * s * 0.78) for x, z in HEATER], 0.035, (0, -0.012, 0), TEAM), transform(cyl(s * 0.17, s * 0.13, 0.03, (0, 0, 0.0), CLOTH_WHITE, 8, (90, 0, 0)), Matrix.Translation((0, -0.026, 0)))]
    M = Matrix.Translation(at) @ Matrix.Rotation(math.radians(heading + 90), 4, "Z") @ Matrix.Rotation(math.radians(-lean), 4, "X")
    return [transform(q, M) for q in o]

def banner(x, y, z, w, h, rim=GOLD):
    """Hanging swallow-tailed banner on the front face."""
    o = [prism([(-w / 2, 0), (-w / 2, -h), (0, -h * 0.78), (w / 2, -h), (w / 2, 0)], 0.02, (x, y, z), TEAM), box((w * 1.25, 0.035, 0.035), (x, y - 0.005, z), rim, bevel=0.008), cyl(w * 0.22, w * 0.18, 0.025, (x, y - 0.006, z - h * 0.40), CLOTH_WHITE, 8, (90, 0, 0))]
    return o

def crown(z, r=0.15, h=0.15, n=7):
    o = [lathe([(r * 0.92, 0), (r * 1.06, 0.0), (r * 1.06, 0.035), (r, 0.045), (r * 1.08, h * 0.5), (r * 0.9, h * 0.5), (r * 0.82, 0.03), (r * 0.82, 0)], (0, 0, z), GOLD, 16), orb(r * 0.86, (0, 0, z + 0.04), TEAM, 0.8, 12, 6)]
    pts = [(-0.062, 0), (0.062, 0), (0.0, h * 0.85)]
    def tip(p, a):
        M = Matrix.Translation((p.x, p.y, z + h * 0.42)) @ Matrix.Rotation(math.radians(a + 90), 4, "Z") @ Matrix.Rotation(math.radians(32), 4, "X")
        return [transform(q, M) for q in (prism(pts, 0.034, (0, 0, 0), GOLD), orb(0.03, (0, 0, h * 0.88), GOLD_LIGHT, 1, 6, 3))]
    return o + ring(n, r * 0.98, tip, pi / n)

# ---------------------------------------------------------------- guns
def barrel(L, r, back, bands=(), col=GUN, trim=GOLD, flare=1.3, sides=16, knob=True, muzzle=None, x=0.0):
    """Barrel along +Z in gun space (Z forward, Y up). Breech at -back, muzzle at L."""
    m = muzzle or trim; bore = r * 0.66; tip = r * 0.84
    o = [lathe([(r * 0.55, -back), (r * 0.98, -back + r * 0.35), (r * 1.08, -back + r * 0.8), (r * 1.04, 0), (tip, L - r * 0.75)], col=col, sides=sides)]
    o.append(lathe([(tip, L - r * 0.80), (tip * flare * 0.96, L - r * 0.52), (tip * flare * 1.05, L - r * 0.32), (tip * flare * 1.05, L - r * 0.08), (tip * flare * 0.96, L), (bore, L), (bore * 0.96, L - r * 0.7)], col=m, sides=sides))
    paint_where(o[-1], lambda c, n: math.hypot(c.x, c.y) < bore * 1.01 and c.z < L - 0.001, "1B1828")
    if knob: o += [orb(r * 0.36, (0, 0, -back - r * 0.22), trim)]
    for t, w in bands:   # t = distance from the pivot, w = width
        f = max(0, min(1, t / (L - r * 0.75))); q = r * 1.04 + (tip - r * 1.04) * f
        o.append(lathe([(q * 0.98, t - w / 2), (q * 1.15, t - w / 2 + 0.012), (q * 1.15, t + w / 2 - 0.012), (q * 0.98, t + w / 2)], col=trim, sides=sides)); uncap(o[-1])
    for q in o: transform(q, Matrix.Translation((x, 0, 0)))
    return o

def aim(parts, H, elev):
    M = Matrix.Translation((0, 0, H)) @ Matrix.Rotation(math.radians(90 - elev), 4, "X")
    return [transform(q, M) for q in flat(parts)]

def cheeks(half, z0, H, front, back, col=WOOD, trim=None, thick=0.07):
    """Two stepped carriage sides; outline in (forward, up)."""
    h = H - z0; pts = [(-back, 0), (front, 0), (front, h * 0.45), (front * 0.62, h * 1.06), (-back * 0.18, h * 1.06), (-back * 0.45, h * 0.62), (-back, h * 0.5)]
    o = []
    for s in (-1, 1):
        # +X of the outline must map to -Y, so turn by -90 degrees
        q = prism(pts, thick, (s * half, 0, z0), col, (0, 0, -90), 0.014); o.append(gradient(q, 0.75, 1.05))
        if trim:
            o.append(cyl(0.07, 0.06, 0.035, (s * (half + thick / 2 - 0.005), 0, H), trim, 10, (0, 90 * s, 0)))
            o.append(box((thick * 1.25, back * 0.62, 0.03), (s * half, back * 0.70, z0 + h * 0.53), trim, bevel=0.008))
    return o

def wheel(x, y, z, r, w=0.06):
    o = [cyl(r, r, w, (x - w / 2, y, z), WOOD_DARK, 14, (0, 90, 0)), cyl(r * 0.8, r * 0.8, w * 1.3, (x - w * 0.65, y, z), WOOD_LIGHT, 14, (0, 90, 0)), cyl(r * 0.3, r * 0.22, w * 2.2, (x - w * 1.1, y, z), IRON, 8, (0, 90, 0))]
    return o

def gunshield(half, y, z, w, h, lean, trim=GOLD):
    """Pair of faction-painted armour plates either side of the barrel, leaning back so they read from above."""
    o = []
    for s in (-1, 1):
        pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h * 0.28), (w * 0.12, h / 2), (-w / 2, h / 2)]
        if s < 0: pts = [(-a, b) for a, b in pts][::-1]
        inn = [(a * 0.82, b * 0.84) for a, b in pts]
        M = Matrix.Translation((s * (half + w / 2), y, z)) @ Matrix.Rotation(math.radians(s * 16), 4, "Z") @ Matrix.Rotation(math.radians(-lean), 4, "X")
        o += [transform(prism(pts, 0.04, (0, 0, 0), trim, bevel=0.008), M), transform(prism(inn, 0.04, (0, -0.014, 0), TEAM), M)]
    return o

# ---------------------------------------------------------------- tiers
def deck(r, z, col=WOOD, ringcol=None):
    o = [cyl(r, r, 0.04, (0, 0, z - 0.04), col, 20)]
    if ringcol: o.append(hoop([(r * 0.95, z - 0.01), (r * 0.95, z + 0.012), (r * 0.70, z + 0.012)], ringcol))
    return o

def T1():
    b = [plinth(1)] + wall([(0.55, 0.12), (0.52, 0.2), (0.49, 0.62)], 14, (0.21, 0.33), 7)
    b += ring(8, 0.55, lambda p, a: gradient(box((0.10, 0.10, 0.50), (p.x, p.y, 0.36), WOOD_LIGHT, (0, 0, a), 0.014), 0.75, 1.05), pi / 8)
    b += skirt(0.49, 0.77, 0.735, 0.51, 15, 2, trim=WOOD)
    b += [hoop([(0.46, 0.70), (0.52, 0.70), (0.52, 0.80), (0.46, 0.80)], WOOD_LIGHT, 16)] + deck(0.47, 0.77, "E0AE6C")
    b += [box((0.012, 0.84, 0.012), (x, 0, 0.771), WOOD, bevel=0) for x in (-0.24, -0.08, 0.08, 0.24)]
    b += merlons(6, 0.49, 0.78, 0.15, start=pi / 6)
    b += [shield((0.585 * cos(math.radians(a)), 0.585 * sin(math.radians(a)), 0.79), a, 0.26, 40, WOOD_DARK) for a in (-150, -90, -30)]
    b += balls(-0.35, -0.55, 0.13, 0.055) + keg(0.38, -0.56, 0.13)
    H = 1.05
    t = [cyl(0.34, 0.32, 0.07, (0, 0, 0.775), TEAM, 16, bevel=0.012)] + cheeks(0.215, 0.84, H, 0.19, 0.25, WOOD, IRON)
    t += [box((0.42, 0.10, 0.09), (0, 0.17, 0.89), WOOD_LIGHT, bevel=0.015)]
    t += aim(barrel(0.44, 0.185, 0.18, [(0.10, 0.07)], GUN, BRONZE, 1.28, 14), H, 24)
    return b, t, H, 0.44, 24

def T2():
    b = [plinth(2)] + wall([(0.60, 0.12), (0.56, 0.24), (0.50, 0.74), (0.50, 0.92), (0.54, 1.0)], 16, (0.22, 0.34, 0.46, 0.58, 0.70), 8)
    b += skirt(0.53, 1.16, 0.75, 0.92, 20, 3, trim=WOOD)
    b += [hoop([(0.47, 1.08), (0.57, 1.10), (0.57, 1.19), (0.47, 1.19)], STONE_LIGHT, 20)] + deck(0.48, 1.16, "B9B3C4", TEAM)
    b += merlons(8, 0.515, 1.18, 0.165, start=pi / 8)
    b += door((0, -0.545, 0.13), 0.22, 0.32)
    b += [shield((0.62 * cos(math.radians(a)), 0.62 * sin(math.radians(a)), 1.17), a, 0.25, 40, METAL_LIGHT) for a in (-128, -52)]
    b += balls(-0.42, -0.485, 0.135, 0.058) + keg(0.42, -0.55, 0.135) + keg(0.55, -0.41, 0.135, 0.06, 0.13)
    H = 1.50
    t = [cyl(0.30, 0.28, 0.06, (0, 0, 1.165), STONE_DARK, 14, bevel=0.012)] + cheeks(0.19, 1.22, H, 0.20, 0.32, WOOD, METAL_LIGHT)
    t += [box((0.36, 0.12, 0.10), (0, 0.22, 1.29), WOOD_LIGHT, bevel=0.015)] + [wheel(s * 0.285, 0.0, 1.40, 0.18) for s in (-1, 1)]
    t += aim(barrel(0.74, 0.16, 0.25, [(-0.10, 0.06), (0.16, 0.06), (0.40, 0.06)], GUN, METAL_LIGHT, 1.32), H, 9)
    return b, t, H, 0.74, 9

def bartizan(x, y, z0, z1, r, roof, lip=STONE_LIGHT):
    """Corner turret: pale drum, broad lip, faction cone set inside it, gold finial."""
    o = [gradient(lathe([(r * 0.35, z0), (r * 0.95, z0 + 0.13), (r * 0.95, z1 - 0.10), (r * 1.42, z1 - 0.03), (r * 1.42, z1 + 0.03), (r * 1.22, z1 + 0.03)], (x, y, 0), STONE_LIGHT, 12), 0.80, 1.02)]
    if lip != STONE_LIGHT: paint_where(o[0], lambda c, n: c.z > z1 - 0.04, lip)
    o += [gradient(lathe([(r * 1.27, z1 + 0.02), (r * 0.62, z1 + roof * 0.5), (0.012, z1 + roof)], (x, y, 0), TEAM, 10), 0.8, 1.0), orb(0.042, (x, y, z1 + roof + 0.01), GOLD, 1.15, 6, 3)]
    if y < 0: o += [prism([(-0.03, 0), (0.03, 0), (0.03, 0.09), (0, 0.12), (-0.03, 0.09)], 0.03, (x, y - r * 0.93, z1 - 0.26), WINDOW, glow=0.9)]
    return o

def T3():
    b = [plinth(3)] + wall([(0.62, 0.12), (0.58, 0.26), (0.52, 0.85), (0.52, 1.14), (0.55, 1.22)], 18, (0.24, 0.36, 0.48, 0.60, 0.72, 0.84), 9)
    b += [lathe([(0.52, 0.94), (0.555, 0.955), (0.555, 0.995), (0.52, 1.01)], col=GOLD, sides=18)]
    b += skirt(0.54, 1.41, 0.755, 1.06, 22, 4, trim=GOLD)
    b += [hoop([(0.49, 1.32), (0.57, 1.34), (0.57, 1.43), (0.49, 1.43)], STONE_LIGHT, 22)] + deck(0.50, 1.40, "B9B3C4", TEAM)
    b += merlons(8, 0.535, 1.42, 0.17, start=pi / 8)
    for s in (-1, 1): b += bartizan(s * 0.575, -0.20, 0.70, 1.36, 0.115, 0.26)
    b += door((0, -0.585, 0.13), 0.26, 0.38)
    b += [banner(s * 0.29, -0.585, 0.76, 0.19, 0.42) for s in (-1, 1)] + [box((0.03, 0.16, 0.03), (s * x, -0.51, 0.76), GOLD_DARK, bevel=0) for s in (-1, 1) for x in (0.22, 0.36)]
    b += [shield((0.622 * cos(math.radians(a)), 0.622 * sin(math.radians(a)), 1.4), a, 0.30, 40) for a in (-134, -46)]
    b += balls(-0.51, -0.37, 0.135, 0.055) + keg(0.52, -0.40, 0.135)
    H = 1.84
    t = [cyl(0.36, 0.34, 0.07, (0, 0, 1.41), TEAM, 18, bevel=0.012)] + cheeks(0.27, 1.47, H, 0.24, 0.28, WOOD_DARK, GOLD, 0.08)
    t += gunshield(0.235, -0.20, 1.86, 0.22, 0.40, 45)
    t += aim(barrel(0.82, 0.235, 0.34, [(-0.14, 0.08), (0.14, 0.08), (0.42, 0.08)], GUN, GOLD, 1.34, 20), H, 8)
    return b, t, H, 0.82, 8

def T4():
    # lower bastion with its own skirt, tall drum, upper skirt, four corner turrets
    b = [plinth(4)] + wall([(0.62, 0.12), (0.60, 0.22), (0.57, 0.52), (0.57, 0.62)], 20, (0.23, 0.35, 0.47), 10)
    b += skirt(0.52, 0.80, 0.75, 0.58, 22, 2, trim=GOLD)
    b += wall([(0.55, 0.70), (0.52, 0.84), (0.51, 1.40), (0.55, 1.50)], 18, (0.88, 1.0, 1.12), 9, STONE_LIGHT, 0.8)
    b += skirt(0.55, 1.68, 0.715, 1.44, 22, 2, trim=GOLD)
    b += [hoop([(0.49, 1.60), (0.595, 1.62), (0.595, 1.71), (0.49, 1.71)], STONE_LIGHT, 22), hoop([(0.58, 1.63), (0.615, 1.64), (0.615, 1.675), (0.58, 1.685)], GOLD, 22)] + deck(0.50, 1.68, "B9B3C4", TEAM)
    b += merlons(8, 0.54, 1.70, 0.17, GOLD, start=pi / 8)
    for sx, y in ((-1, -0.20), (1, -0.20), (-1, 0.27), (1, 0.27)): b += bartizan(sx * (0.575 if y < 0 else 0.55), y, 0.95, 1.60, 0.115, 0.25, GOLD)
    b += door((0, -0.595, 0.13), 0.28, 0.36) + balls(-0.37, -0.53, 0.135, 0.052) + balls(0.37, -0.53, 0.135, 0.052)
    b += [window((0.53 * cos(math.radians(a)), 0.53 * sin(math.radians(a)), 0.86), a, 0.11, 0.19) for a in (-128, -90, -52)]
    b += [shield((0.65 * cos(math.radians(a)), 0.65 * sin(math.radians(a)), 1.68), a, 0.27, 40) for a in (-134, -46)]
    H = 2.10
    t = [cyl(0.36, 0.34, 0.07, (0, 0, 1.69), GOLD, 18, bevel=0.012)] + cheeks(0.25, 1.75, H, 0.24, 0.30, WOOD_DARK, GOLD, 0.07)
    t += gunshield(0.40, -0.12, 2.10, 0.15, 0.34, 42)
    g = barrel(0.90, 0.20, 0.34, [(-0.16, 0.08), (0.14, 0.08), (0.44, 0.08)], GUN, GOLD, 1.36, 16)
    for s in (-1, 1): g += barrel(0.68, 0.115, 0.26, [(0.0, 0.06), (0.32, 0.06)], GUN, GOLD, 1.34, 12, x=s * 0.305)
    t += aim(g, H, 7) + crown(2.31, 0.165, 0.19) + [cyl(0.13, 0.15, 0.12, (0, 0, 2.2), GOLD_DARK, 12)]
    return b, t, H, 0.90, 7

# ---------------------------------------------------------------- checks
def surface(ob, step=0.03):
    """Samples points over the triangles of a mesh."""
    me = ob.data; me.calc_loop_triangles(); out = []
    for t in me.loop_triangles:
        a, b, c = (me.vertices[i].co for i in t.vertices); n = max(1, int(max((a - b).length, (b - c).length, (c - a).length) / step) + 1)
        for i in range(n + 1):
            for j in range(n + 1 - i): out.append(a + (b - a) * (i / n) + (c - a) * (j / n))
    return out

def clearance(body, tur, z_deck):
    """Smallest height gap between the swept turret and the body, per radius bin, ignoring the turntable resting on the deck."""
    hi, lo = {}, {}
    for p in surface(body): k = int(math.hypot(p.x, p.y) / 0.02); hi[k] = max(hi.get(k, -9), p.z)
    for p in surface(tur): k = int(math.hypot(p.x, p.y) / 0.02); lo[k] = min(lo.get(k, 9), p.z)
    gaps = [(lo[k] - max(hi.get(j, -9) for j in (k - 1, k, k + 1)), k * 0.02) for k in lo if k * 0.02 > 0.38 or lo[k] > z_deck + 0.1]
    return min(gaps)

def coverage(objs):
    """Share of the visible pixels, from the game camera, that carry the faction mask."""
    dg = bpy.context.evaluated_depsgraph_get(); ts = [(BVHTree.FromObject(o, dg), o) for o in objs]; d = Vector((0, cos(math.radians(63)), -sin(math.radians(63))))
    u = Vector((1, 0, 0)); v = u.cross(d); hit = team = 0
    for i in range(-45, 46):
        for j in range(-80, 81):
            p = Vector((0, 0, 1)) + u * i * 0.02 + v * j * 0.02 - d * 6; best = None
            for t, o in ts:
                h = t.ray_cast(p, d)
                if h[0] is not None and (best is None or h[3] < best[0]): best = (h[3], o, h[2])
            if best: hit += 1; team += best[1].data.color_attributes["Col"].data[best[1].data.polygons[best[2]].loop_start].color[3] > 0.5
    return team / hit

# ---------------------------------------------------------------- build
quick = "--quick" in sys.argv; done = []
for i, make in enumerate((T1, T2, T3, T4), 1):
    b, t, H, L, e = make(); b = join(b, "Body%d" % i); t = join(t, "Turret%d" % i)
    zd = (0.77, 1.16, 1.40, 1.68)[i - 1]; top = max(v.co.z for o in (b, t) for v in o.data.vertices); rad = max(math.hypot(v.co.x, v.co.y) for v in b.data.vertices)
    stats = (*clearance(b, t, zd), 100 * coverage([b, t]))
    if "--stats" in sys.argv: print(i, "top %.2f rad %.3f clear %.3f@%.2f faction %.0f%%" % (top, rad, *stats), flush=True); continue
    ao(b, rays=12 if quick else 28); ao(t, 0.5, 0.35, rays=12 if quick else 28, ground=False); cull(b, False); cull(t, True); done.append((b, t))
    print("TIER %d body=%d turret=%d total=%d top=%.2f radius=%.3f muzzle y=-%.3f z=%.3f clear=%.3f@r%.2f faction=%.0f%%" % (i, tris(b), tris(t), tris(b) + tris(t), top, rad, L * cos(math.radians(e)), H + L * sin(math.radians(e)), *stats), flush=True)

if "--stats" in sys.argv: sys.exit()
if "--export" in sys.argv:
    for i, (b, t) in enumerate(done, 1):
        b.name, t.name = "Body", "Turret"; export([b, t], "Towers/Cannon_T%d" % i); b.name, t.name = "Body%d" % i, "Turret%d" % i

def row(team, y=0.0, turn=0, gap=1.75):
    out = []
    for i, (b, t) in enumerate(done):
        q = copy(t, Matrix.Rotation(math.radians(turn), 4, "Z")) if turn else t; x = (i - 1.5) * gap; out += [(b, team, (x, y)), (q, team, (x, y))]
    return out

def shot(objs, name, w, h, ppu, look, samples=48):
    """Renders a w x h pixel crop at `ppu` pixels per unit through the camera at its true in-game distance (18 units of view)."""
    H = int(18 * ppu); W = max(w, h) + 200; r = bpy.context.scene.render; r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = 0.5 - w / 2 / W, 0.5 + w / 2 / W, 0.5 - h / 2 / H, 0.5 + h / 2 / H
    p = preview(objs, "cannon/" + name, span=18, look=look, size=(W, H), samples=samples); r.use_border = r.use_crop_to_border = False; return p

want = lambda n: "--only" not in sys.argv or n in sys.argv
if want("lineup"): shot(row("blue"), "lineup", 1800, 800, 250, (0, 0, 0.95), 24 if quick else 72)
if want("small"): shot(row("neutral", 2.6) + row("blue") + row("gold", -2.6), "small", 520, 560, 66.7, (0, 0, 0.8))
if want("factions"): shot(row("neutral", 2.6) + row("red") + row("gold", -2.6), "factions", 1500, 1680, 205, (0, 0, 0.8), 32)
if want("rotations"): shot(row("purple", 2.6, 45) + row("purple", 0, 90) + row("purple", -2.6, 200), "rotations", 1700, 1680, 205, (0, 0, 0.8), 32)
if want("closeup"): shot(done[0:0] + row("blue", 0, 0, 1.75)[4:], "closeup", 1500, 1100, 420, (1.75, 0, 1.1), 48)
