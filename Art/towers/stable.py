"""Stable: trains cavalry. A gambrel barn on a T plan that grows from an open shed with a paddock to a royal stable.
Run: Art/kfrun Art/towers/stable.py [-- fast]   (fast = line-up only, no export)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
reset()
FAST = "fast" in sys.argv
HONEY, HONEY_D, CREAM, STRAW, HAY, HAY_D, EARTH = "F59450", "A8602F", "FFEFD0", "E9BE62", "FFD257", "D2912C", "CFA069"
RND = random.Random(7)
MASKED = lambda h: (h, 1.0)

# ---------------------------------------------------------------- helpers
def place(parts, x=0, y=0, yaw=0, z=0):
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z"); parts = flat(parts)
    for p in parts: transform(p, m)
    return parts

def offset(pts, d):
    """Mitred offset of an open (x, z) polyline; positive d goes left of the direction of travel."""
    out = []; n = len(pts); V = [Vector(p) for p in pts]
    for i in range(n):
        a = (V[i] - V[i - 1]).normalized() if i else (V[1] - V[0]).normalized()
        b = (V[i + 1] - V[i]).normalized() if i < n - 1 else a
        na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x)); m = (na + nb).normalized()
        out.append(tuple(V[i] + m * d / max(0.45, m.dot(na))))
    return out

def band(a, b, depth, at, col, rot=(0, 0, 0), chamfer=0.0):
    """Solid strip between two (x, z) polylines, extruded along Y; the front edge can be chamfered."""
    bm = bmesh.new(); mid = [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(a, b)]
    def row(pl, y, k): return [bm.verts.new((p[0] + (m[0] - p[0]) * k, y, p[1] + (m[1] - p[1]) * k)) for p, m in zip(pl, mid)]
    c = chamfer; loops = [row(a, depth / 2, 0)] + ([row(a, -depth / 2 + c, 0), row(a, -depth / 2, .45), row(b, -depth / 2, .45), row(b, -depth / 2 + c, 0)] if c else [row(a, -depth / 2, 0), row(b, -depth / 2, 0)]) + [row(b, depth / 2, 0)]
    k = len(loops)
    for i in range(k):
        for j in range(len(a) - 1): bm.faces.new((loops[i][j], loops[i][j + 1], loops[(i + 1) % k][j + 1], loops[(i + 1) % k][j]))
    for j in (0, -1): bm.faces.new([l[j] for l in loops])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    from kf import _object
    return _object(bm, "band", col, at, rot, 0, 0, False)

def profile(w, h):
    """Gambrel half profile from eave to ridge: flared eave, steep skirt, knee, shallow top."""
    return [(w, 0), (w * .88, h * .15), (w * .60, h * .66), (0, h)]

def lerp_path(w, h, rows):
    p = [Vector(q) for q in profile(w, h)]; out = [p[0], p[1]]
    for a, b, n in ((p[1], p[2], rows[0]), (p[2], p[3], rows[1])): out += [a.lerp(b, (i + 1) / n) for i in range(n)]
    return out

def tiles(L, w, h, z, rows=(2, 2), across=6, lift=0.026):
    """Chunky shingles: every course has a lip that catches light, and each tile has its own tone."""
    from kf import _object
    bm = bmesh.new(); tone = []; path = lerp_path(w, h, rows)
    for s in (1, -1):
        for r in range(len(path) - 1):
            a, b = path[r], path[r + 1]; d = (b - a).normalized(); n = Vector((d.y, -d.x)); lo = a + n * lift; k0 = .85 + .17 * r / (len(path) - 2)
            cuts = [0] + [(i + (.5 if r % 2 else 0)) / across for i in range(0 if r % 2 else 1, across)] + [1]
            for u, v in zip(cuts, cuts[1:]):
                y0, y1 = (u - .5) * L, (v - .5) * L; k = k0 * RND.uniform(.92, 1.03)
                P = lambda q, y: bm.verts.new((s * q.x, y, z + q.y))
                g = .006; f = [P(lo, y0 + g), P(lo, y1 - g), P(b, y1), P(b, y0)]; e = [P(a, y0), P(a, y1), P(lo, y1 - g), P(lo, y0 + g)]
                for q, kk in ((f, k), (e, k * .72)):
                    face = bm.faces.new(q if s > 0 else q[::-1]); face.normal_update(); tone.append(kk)
    under = [P0 for P0 in path]
    for s in (1, -1):
        for a, b in zip(under, under[1:]):
            q = [bm.verts.new((s * c.x, y, z + c.y - .006)) for c, y in ((a, -L / 2), (a, L / 2), (b, L / 2), (b, -L / 2))]; bm.faces.new(q if s > 0 else q[::-1]); tone.append(.50)
    o = _object(bm, "tiles", TEAM, (0, 0, 0), (0, 0, 0), 0, 0, False); a = o.data.color_attributes["Col"]
    for p, k in zip(o.data.polygons, tone):
        for i in p.loop_indices: a.data[i].color_srgb = (min(1, k), min(1, k), min(1, k * 1.02), 1)
    return o

def plank(w, z0, z1, at, col, yaw=0):
    """Wall board with extra height rings, so that baked occlusion stays near the eave and the footing."""
    from kf import _object
    bm = bmesh.new(); rows = [[bm.verts.new((x, y, z0 + (z1 - z0) * t)) for x, y in ((-w / 2, .02), (-w / 2, -.015), (w / 2, -.015), (w / 2, .02))] for t in (0, .18, .72, 1)]
    for a, b in zip(rows, rows[1:]):
        for i in range(3): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    return gradient(_object(bm, "plank", col, at, (0, 0, yaw), 0, 0, False), .86, 1.06)

def roof_z(x, w, h):
    p = profile(w, h); x = abs(x)
    for a, b in zip(p, p[1:]):
        if x >= b[0]: return a[1] + (b[1] - a[1]) * (a[0] - x) / (a[0] - b[0])
    return h

def barn(L, w, z0, zw, h, trim, ridge, rows=(2, 2), across=6, cut=0, stone=.16, planks=("front",), ends=(-1,), over=.07, tone=HONEY, trimw=.045):
    """Gambrel building, ridge along Y, gable towards -Y. L and w (half width) are the roof size, zw the eave height."""
    ww, wl = w - .075, L - 2 * over; o = []
    if stone: o.append(gradient(box((2 * ww + .05, wl + .05, stone), (0, 0, z0 + stone / 2), STONE, bevel=.018), .85, 1.05))
    k = .93; pr = [(x * k, zz * k) for x, zz in profile(w, h)]; pr[0] = (ww, 0); pr[1] = (min(pr[1][0], ww), pr[1][1])
    out = [(-ww, z0 - zw), (ww, z0 - zw)] + pr + [(-x, zz) for x, zz in pr[-2::-1]]
    o.append(gradient(prism(out, wl, (0, 0, zw), shade(tone, .62)), .8, 1.0))
    zb = z0 + stone
    if "front" in planks:
        n = max(4, round(2 * ww / .085)); pw = 2 * ww / n
        for i in range(n):
            x = -ww + (i + .5) * pw; top = zw + min(roof_z(x - pw / 2, w, h), roof_z(x + pw / 2, w, h)) * .93 - .01
            o.append(plank(pw * .90, zb, top, (x, -wl / 2 - .008, 0), shade(tone, RND.uniform(.92, 1.08))))
    if "side" in planks:
        n = round(wl / .095); pw = wl / n
        for i in range(n): o.append(plank(pw * .90, zb, zw + .03, (-ww - .008, -wl / 2 + (i + .5) * pw, 0), shade(tone, RND.uniform(.92, 1.08)), -90))
    o.append(tiles(L, w, h, zw, rows, across))
    full = profile(w, h); full = full + [(-x, z) for x, z in full[-2::-1]]
    for e in ends: o.append(band(offset(full, -.040), offset(full, .030), trimw, (0, e * (L / 2 - trimw / 2 + .012), zw), trim, chamfer=.014))
    o.append(box((.075, L + .075 - cut, .06), (0, cut / 2, zw + h + .026), ridge, bevel=.016))
    return o

def horseshoe(r, at, tilt, disc=True, rim=GOLD):
    """Emblem: gold shoe on a dark round board, leaning back so that it faces the game camera."""
    path = [(-.47, .66), (-.58, .30)] + [(.62 * math.cos(math.radians(d)), -.10 + .62 * math.sin(math.radians(d))) for d in range(180, 361, 20)] + [(.58, .30), (.47, .66)]
    path = [(x * r, z * r) for x, z in path]; n = len(path) - 1; wd = [r * (.155 + .05 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    out = [offset(path, -k)[i] for i, k in enumerate(wd)]; inn = [offset(path, k)[i] for i, k in enumerate(wd)]
    o = [band(out, inn, r * .26, (0, -r * .16, 0), GOLD, chamfer=r * .09)]
    for i in (1, 4, n - 4, n - 1): o.append(box((r * .11, .012, r * .11), (path[i][0], -r * .295, path[i][1]), "7A4312", bevel=0))
    if disc:
        o.append(cyl(r * 1.10, r * 1.10, r * .16, (0, r * .10, 0), rim, 20, (90, 0, 0), bevel=r * .04, smooth=False))
        o.append(cyl(r * 1.0, r * 1.0, r * .06, (0, -r * .04, 0), "4E2618", 20, (90, 0, 0), smooth=False))
    m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(-tilt), 4, "X")
    for p in o: transform(p, m)
    return o

def doors(x, y, z, w, h, open_deg=34, trim=CREAM, leaf=HONEY):
    """Glowing doorway with both X-braced leaves swung out towards the player."""
    ar = lambda w, h: [(w / 2, 0), (w / 2, h * .74), (w * .3, h), (-w * .3, h), (-w / 2, h * .74), (-w / 2, 0)]
    a = ar(w, h); o = [band(offset(a, -.045), offset(a, .004), .07, (x, y, z), trim, chamfer=.014)]
    o.append(gradient(prism(a, .05, (x, y, z), "FF9A3C", glow=.30), 1.0, .22))
    lw, lh = w * .54, h * .80
    for s in (-1, 1):
        L = [box((lw, .028, lh - .03), (s * lw / 2, 0, lh / 2 - .005), leaf, bevel=0)]
        for zz in (.035, lh - .02): L.append(box((lw + .008, .05, .04), (s * lw / 2, 0, zz), trim, bevel=.006))
        d = math.degrees(math.atan2(lh - .07, lw - .02))
        for q in (d, -d): L.append(box((math.hypot(lw, lh) * .78, .044, .034), (s * lw / 2, 0, lh / 2), trim, (0, q, 0), bevel=0))
        o += place(L, x + s * (w / 2 + .02), y - .04, -s * open_deg, z)
    return o

def bale(x, y, z, yaw=0, s=1.0):
    o = [gradient(box((.19 * s, .125 * s, .115 * s), (0, 0, .057 * s), HAY, bevel=.016), .82, 1.06)]
    for k in (-.05, .05): o.append(box((.018, .131 * s, .121 * s), (k * s, 0, .057 * s), HAY_D, bevel=0))
    return place(o, x, y, yaw, z)

def roll(x, y, z, yaw=0, r=.10, l=.15):
    o = [cyl(r, r, l, (0, l / 2, r), HAY, 12, (90, 0, 0), bevel=.014), cyl(r * .66, r * .66, .01, (0, -l / 2 + .003, r), HAY_D, 10, (90, 0, 0)), cyl(r * .40, r * .40, .01, (0, -l / 2 - .003, r), HAY, 8, (90, 0, 0))]
    return place(o, x, y, yaw, z)

def fence(pts, z, col=CREAM, h=.17, r=.022):
    o = []
    for x, y in pts: o.append(box((r * 2, r * 2, h + .03), (x, y, z + h / 2), col, bevel=.008))
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        a = math.degrees(math.atan2(y1 - y0, x1 - x0)); d = math.hypot(x1 - x0, y1 - y0)
        for k in (.42, .84): o.append(box((d * 1.035, .02, .036), ((x0 + x1) / 2 * 1.05, (y0 + y1) / 2 * 1.05, z + h * k), col, (0, 0, a), bevel=0))
    return o

def arc(r, a0, a1, n): return [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

def trough(x, y, z, yaw=0, l=.24):
    o = [box((l, .12, .09), (0, 0, .05), HONEY_D, bevel=.014), box((l - .045, .078, .012), (0, 0, .094), "6FD3F2", bevel=0)]
    return place(o, x, y, yaw, z)

def horse(x, y, z, yaw=0, s=1.0, coat="C4622F", mane="FFF1D6"):
    """Toy horse facing local -X, with a faction blanket."""
    o = [lathe([(.045, -.155), (.082, -.12), (.076, 0), (.090, .09), (.055, .145)], (0, 0, .235), coat, 8, (0, -90, 0))]
    for a in (-.095, .10):
        for b in (-.045, .045): o += [cyl(.024, .036, .18, (a, b, .03), coat, 6), cyl(.034, .028, .05, (a, b, 0), mane, 6)]
    o.append(tube([(-.085, 0, .24), (-.145, 0, .34), (-.185, 0, .42)], .072, coat, 7, .72))
    o.append(box((.17, .085, .088), (-.245, 0, .405), coat, (0, -30, 0), .024)); o.append(box((.055, .092, .080), (-.308, 0, .368), mane, (0, -30, 0), .022))
    o.append(box((.05, .036, .22), (-.085, 0, .375), mane, (0, -30, 0), .012)); o.append(box((.07, .036, .04), (-.195, 0, .465), mane, (0, -30, 0), .010))
    for b in (-.030, .030): o.append(cyl(.018, 0, .055, (-.165, b, .445), coat, 4))
    o.append(tube([(.135, 0, .26), (.195, 0, .24), (.215, 0, .11)], .036, mane, 6, .7))
    o.append(box((.135, .195, .125), (.01, 0, .25), TEAM, bevel=.04)); o.append(box((.08, .10, .03), (.005, 0, .322), mane, bevel=.012))
    m = Matrix.Scale(s, 4)
    for p in o: transform(p, m)
    return place(o, x, y, yaw, z)

def silo(x, y, z0, r, h, tier, dome=.24):
    """Round feed tower with a faction dome."""
    o = [gradient(cyl(r * 1.10, r * 1.06, .16, (0, 0, z0), STONE, 12, bevel=.014), .85, 1.03), gradient(lathe([(r, z0 + .162), (r, z0 + .26), (r * .98, z0 + h * .6), (r * .97, z0 + h - .10), (r * .97, z0 + h)], col=HONEY, sides=12), .84, 1.05)]
    for k in (.45, .72): o.append(cyl(r * 1.05, r * 1.05, .035, (0, 0, z0 + h * k), CREAM, 12))
    if tier == 3: o += banner(0, -r - .03, z0 + h * .70, .19, .46)
    z = z0 + h; R = r * (1.36 if tier == 3 else 1.28); pf = []
    for i in range(4):
        t0, t1 = i / 4, (i + 1) / 4; f = lambda t: math.cos(t * math.pi / 2) ** .8
        pf += [(R * f(t0) * (1 if i == 0 else 1.0) + (.018 if i else 0), dome * math.sin(t0 * math.pi / 2)), (max(.012, R * f(t1)), dome * math.sin(t1 * math.pi / 2))]
    o.append(gradient(lathe(pf, (0, 0, z), TEAM, 12), .8, 1.02)); o.append(cyl(R * 1.03, R * 1.03, .035, (0, 0, z - .02), GOLD, 12)); o.append(ball(.042, (0, 0, z + dome + .025), GOLD, detail=2))
    return place(o, x, y)

def cupola(x, y, z, w, h, rh, royal=False):
    """Lantern on the ridge: glowing louvres under a flared faction cap."""
    o = [box((w * 1.22, w * 1.22, .07), (0, 0, .035), GOLD if royal else CREAM, bevel=.014), box((w, w, h), (0, 0, h / 2), HONEY, bevel=.012)]
    for a in (-90, 0, 180):
        q = math.radians(a); d = Vector((math.cos(q), math.sin(q), 0)) * w * .5; o.append(box((w * .62, .02, h * .52), (d.x, d.y, h * .56), WINDOW, (0, 0, a + 90), 0, glow=.9))
        o.append(box((.022, .03, h * .56), (d.x, d.y, h * .56), CREAM, (0, 0, a + 90), 0))
    R = w * .98
    cap = lathe([(R, 0), (R * .74, rh * .22), (R * .78, rh * .22), (R * .46, rh * .62), (R * .50, rh * .62), (.03, rh)], (0, 0, 0), TEAM, 4, (0, 0, 45), smooth=False)
    o += [transform(gradient(cap, .82, 1.02), Matrix.Translation((0, 0, h))), box((R * 1.46, R * 1.46, .035), (0, 0, h - .008), GOLD, bevel=.008)]
    if not royal: o += [cyl(.028, .02, .06, (0, 0, h + rh - .02), GOLD, 8), ball(.05, (0, 0, h + rh + .07), GOLD, detail=2)]
    return place(o, x, y, 0, z)

def horsehead(at, s, tilt=26):
    """Golden chess-knight head in profile, leaning back towards the camera."""
    pts = [(.34, 0), (.38, .30), (.31, .62), (.15, .86), (.05, .94), (.02, 1.14), (-.10, .93), (-.24, .80), (-.44, .56), (-.52, .42), (-.47, .30), (-.34, .28), (-.20, .42), (-.05, .46), (-.10, .25), (-.24, 0)]
    S = lambda l: [(x * s, z * s) for x, z in l]
    o = [gradient(prism(S(pts), .26 * s, (0, 0, 0), GOLD, bevel=.045 * s), .86, 1.08)]
    mane = [(.33, 0), (.47, .06), (.44, .18), (.49, .27), (.43, .40), (.46, .50), (.36, .62), (.36, .74), (.24, .83), (.20, .94), (.04, .96), (.17, .72), (.24, .40)]
    o.append(prism(S(mane), .34 * s, (0, 0, 0), "F09A1E", bevel=.02 * s)); o.append(box((.70 * s, .56 * s, .14 * s), (.05 * s, 0, 0), GOLD, bevel=.03 * s))
    o.append(box((.07 * s, .30 * s, .07 * s), (-.17 * s, 0, .69 * s), "6B3510", bevel=0)); o.append(box((.05 * s, .30 * s, .04 * s), (-.44 * s, 0, .43 * s), "6B3510", bevel=0))
    o.append(band(S([(-.30, .74), (-.21, .56), (-.16, .43)]), S([(-.25, .78), (-.15, .58), (-.10, .45)]), .30 * s, (0, 0, 0), GOLD_LIGHT))
    m = Matrix.Translation(at) @ Matrix.Rotation(math.radians(-tilt), 4, "X")
    for p in o: transform(p, m)
    return o

def banner(x, y, z, w=.13, h=.30):
    return [prism([(-w / 2, 0), (-w / 2, -h), (0, -h * .80), (w / 2, -h), (w / 2, 0)], .02, (x, y, z), TEAM), box((w * 1.25, .035, .03), (x, y, z), GOLD, bevel=.006)]

def yard(col=STRAW, r=.625): return [cyl(r, r - .02, .022, (0, 0, .128), col, 20, smooth=False)]

# ---------------------------------------------------------------- tiers
Z = .15
def t1():
    """Open shed on posts at the back, paddock with a horse in front."""
    p = plinth(1) + yard(STRAW)
    hall = barn(1.04, .40, Z, .80, .46, WOOD_LIGHT, TEAM_LIGHT, trimw=.038, stone=0, planks=(), ends=(-1, 1))
    bpy.data.objects.remove(hall.pop(0)); p += place(hall, 0, .13, 90)
    p += [box((.90, .05, .66), (0, .40, Z + .33), HONEY_D, bevel=0)]
    for x in (-.43, .43): p.append(gradient(box((.07, .07, .68), (x, -.17, Z + .34), WOOD_LIGHT, bevel=.012), .8, 1.05))
    p += horseshoe(.19, (0, -.20, 1.08), 42, rim=WOOD_LIGHT)
    p += fence(arc(.60, 190, 254, 3), Z, CREAM) + fence(arc(.60, 292, 352, 3), Z, CREAM)
    p += horse(-.03, -.33, Z, 22, 1.25) + bale(.38, -.27, Z, 60)
    return p

def t2():
    """Closed barn with a front wing, stone footing and proper doors."""
    p = plinth(2) + yard()
    p += place(barn(1.09, .33, Z, .90, .46, CREAM, TEAM_LIGHT, trimw=.038, across=6, planks=("side",), ends=(-1, 1)), 0, .18, 90)
    p += place(barn(.80, .33, Z, 1.0, .56, CREAM, TEAM_LIGHT, across=4, cut=.17), 0, -.06)
    p += horseshoe(.21, (0, -.555, 1.50), 36, rim=CREAM) + doors(0, -.42, Z, .30, .46)
    p += fence(arc(.63, 188, 236, 3), Z) + bale(-.44, -.13, Z, 80) + bale(-.42, -.29, Z, 50, .9) + roll(.44, -.14, Z, 15, .115) + trough(.42, -.36, Z, 40, .2)
    return p

def t3():
    """Taller, gold trimmed, with a lantern cupola and a round feed tower."""
    p = plinth(3) + yard()
    p += place(barn(1.09, .33, Z, 1.06, .50, GOLD, GOLD, across=6, planks=("side",), ends=(-1, 1), stone=.26), 0, .18, 90)
    p += place(barn(.82, .36, Z, 1.16, .58, GOLD, GOLD, across=4, stone=.26, cut=.18), 0, -.07)
    p += horseshoe(.225, (0, -.565, 1.68), 36, rim=CREAM) + doors(0, -.44, Z, .30, .54)
    p += cupola(0, .20, 1.66, .25, .20, .24) + silo(.50, -.15, Z, .165, 1.20, 3) + flag((.50, -.15, 1.55), .42, .24, .17)
    p += fence(arc(.63, 188, 236, 3), Z) + bale(-.45, -.12, Z, 80) + bale(-.42, -.29, Z, 50, .9) + bale(-.44, -.17, Z + .115, 70, .85) + bale(.36, -.42, Z, -40, .9)
    return p

def t4():
    """Royal stable: two front wings, twin feed towers, golden horse on the lantern."""
    p = plinth(4) + yard()
    p += place(barn(1.06, .32, Z, 1.12, .50, GOLD, GOLD, across=6, planks=(), ends=(-1, 1), stone=.3), 0, .18, 90)
    for s in (-1, 1): p += place(barn(.62, .20, Z, .76, .36, GOLD, GOLD, rows=(2, 1), across=3, stone=.26, trimw=.04), s * .45, -.10)
    p += place(barn(.88, .33, Z, 1.24, .58, GOLD, GOLD, across=4, stone=.3, cut=.2), 0, -.035)
    p += horseshoe(.24, (0, -.56, 1.76), 36, rim=CREAM) + doors(0, -.435, Z, .30, .58)
    p += cupola(0, .20, 1.74, .30, .20, .18, True) + horsehead((.03, .20, 2.07), .50)
    for s in (-1, 1): p += silo(s * .49, .30, Z, .14, 1.42, 4, .22) + flag((s * .49, .30, 1.75), .38, .22, .16) + banner(s * .45, -.37, .80, .15, .36)
    p += bale(-.36, -.50, Z, 30, .8) + bale(.36, -.50, Z, -30, .8)
    return p

def coverage(ob):
    """Share of the tower, as seen by the game camera, that is faction coloured."""
    dg = bpy.context.evaluated_depsgraph_get(); t = BVHTree.FromObject(ob, dg); q = math.radians(63); d = Vector((0, math.cos(q), -math.sin(q))); up = Vector((0, math.sin(q), math.cos(q)))
    a = ob.data.color_attributes["Col"]; hit = team = 0
    for i in range(-45, 46):
        for j in range(-60, 110):
            h = t.ray_cast(Vector((i * .02, 0, 0)) + up * (j * .02) - d * 10, d)
            if h[2] is not None: hit += 1; team += a.data[ob.data.polygons[h[2]].loop_start].color[3] > .5
    return team / hit

T = []
for i, f in enumerate((t1, t2, t3, t4), 1):
    o = join(f(), "Body"); co = [v.co for v in o.data.vertices]
    print("TIER %d tris=%d top=%.2f radius=%.2f faction=%.0f%%" % (i, tris(o), max(c.z for c in co), max(math.hypot(c.x, c.y) for c in co), coverage(o) * 100))
    ao(o, .48)
    if not FAST: export(o, "Towers/Stable_T%d" % i)
    o.name = "Stable%d" % i; T.append(o)

def shot(objs, name, span, look, size, samples=48, zoom=6):
    """preview() from the real camera distance: render a far view and keep only the middle."""
    r = bpy.context.scene.render; r.use_border = r.use_crop_to_border = True
    r.border_min_x = r.border_min_y = .5 - .5 / zoom; r.border_max_x = r.border_max_y = .5 + .5 / zoom
    preview(objs, "stable/" + name, span=span * zoom, look=look, size=(size[0] * zoom, size[1] * zoom), samples=samples)

row = lambda team, y=0: [(o, team, ((i - 1.5) * 1.72, y)) for i, o in enumerate(T)]
shot(row("blue"), "lineup", 2.75, (0, .30, .75), (1960, 760))
shot(row("blue"), "small", 2.75, (0, .30, .75), (490, 190), 64)      # towers 100 px wide
shot(row("gold"), "small_gold", 2.75, (0, .30, .75), (490, 190), 64)
if not FAST:
    for i, o in enumerate(T, 1): shot(o, "t%d" % i, 2.4, (0, .05, .6 + .13 * i), (900, 900))
    grid = [it for j, t in enumerate(("neutral", "red", "gold", "purple")) for it in row(t, (1.5 - j) * 2.7)]
    shot(grid, "factions", 10.4, (0, .3, .75), (1100, 1640), 40, 2); shot(grid, "factions_small", 10.4, (0, .3, .75), (490, 730), 64, 2)
