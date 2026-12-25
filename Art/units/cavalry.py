"""Cavalry: armoured war horse in a faction caparison, rider with a couched lance. 16-frame gallop, Idle and Fall.

Run with Art/kfrun Art/units/cavalry.py [--draft] [--sheet] [--game] [--beauty] [--small] [--poses] [--export]; no flags = everything.
Every pose is a dict of parameters; build() turns one into a mesh with constant topology.
The horse trunk is authored at rest and pushed through B() (bob, pitch, spine flex). Hooves live in world space and
are solved with IK, so a planted hoof moves back at exactly STRIDE / STANCE per loop and never slides or sinks.
"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *

TAU = 2 * math.pi
COAT, COAT_DARK, HAIR, HAIR_DARK, HOOF = "A8623A", "7A4228", "FFF0CC", "E3C48E", "3E3038"
SWEEP, STANCE = 0.36, 5 / 16                       # hoof travel on the ground, and its share of the loop
FOOTFALL = dict(HL=0 / 16, HR=2 / 16, FL=5 / 16, FR=7 / 16)   # four beats, then all hooves are up for frames 13-15
X = Vector((1, 0, 0))
SHIFT = []                                       # how far a hip had to follow an over-reaching leg (hidden by the cloth)

def V(*a): return Vector(a)
def rx(deg): return Matrix.Rotation(math.radians(deg), 4, "X")
def d2(deg):
    """Unit vector in the side plane; 0 = forward, 90 = up."""
    a = math.radians(deg); return V(0, math.cos(a), math.sin(a))

# ---- mesh helpers ----

def part(verts, faces, cols, shades=None, angle=55, core=None):
    """core: a point inside an open shell; the shell is turned to face away from it."""
    me = bpy.data.meshes.new("part"); me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if core is not None and sum((f.calc_center_median() - core).dot(f.normal) * f.calc_area() for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("part", me); bpy.context.scene.collection.objects.link(ob); paint(ob, METAL)
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(angle)); a = me.color_attributes["Col"]
    for p in me.polygons:
        c, m = cols[p.index] if isinstance(cols[p.index], tuple) else (cols[p.index], 0.0); c = rgb(c)
        for l in p.loop_indices:
            k = shades[me.loops[l].vertex_index] if shades else 1; a.data[l].color_srgb = (*(min(1, q * k) for q in c), m)
    return ob

def ring_pts(c, U, W, a, b, n, pw=2.0, off=0.0):
    out = []
    for i in range(n):
        t = TAU * (i + off) / n; x, y = math.cos(t), math.sin(t); e = 2 / pw
        out.append(c + U * (a * math.copysign(abs(x) ** e, x)) + W * (b * math.copysign(abs(y) ** e, y)))
    return out

def loft(rings, cols, tip=None, tail=None, shades=None, angle=55, caps=True, cap0=True):
    """Skins rings. cols: one per strip or f(strip, side). tip/tail: closing points instead of flat caps."""
    n = len(rings[0]); verts = [p for r in rings for p in r]; faces = []; fc = []; s = len(rings) - 1
    f = cols if callable(cols) else (lambda i, j: cols[min(i, len(cols) - 1)]) if isinstance(cols, list) else (lambda i, j: cols)
    k = [shades[i] if shades else 1 for i in range(len(rings)) for _ in range(n)]
    for i in range(s):
        for j in range(n): faces.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)); fc.append(f(i, j))
    if tip is not None:
        verts.append(tip); k.append(k[s * n]); q = len(verts) - 1
        for j in range(n): faces.append((s * n + j, s * n + (j + 1) % n, q)); fc.append(f(s, j))
    elif caps: faces.append(tuple(range(s * n, s * n + n))); fc.append(f(s - 1, 0))
    if tail is not None:
        verts.append(tail); k.append(k[0]); q = len(verts) - 1
        for j in range(n): faces.append(((j + 1) % n, j, q)); fc.append(f(0, j))
    elif caps and cap0: faces.append(tuple(reversed(range(n)))); fc.append(f(0, 0))
    return part(verts, faces, fc, k, angle)

def limb(pts, radii, cols, n=6, ref=X, tip=None, off=0.0, angle=75, **kw):
    """Loft along a path. radii: r or (across ref, other)."""
    rings = []
    for i, p in enumerate(pts):
        nxt = pts[i + 1] if i + 1 < len(pts) else (tip if tip is not None else p)
        t = (nxt - pts[max(i - 1, 0)]).normalized(); u = (ref - t * ref.dot(t)).normalized(); w = u.cross(t)
        a, b = radii[i] if isinstance(radii[i], tuple) else (radii[i], radii[i]); rings.append(ring_pts(p, u, w, a, b, n, off=off))
    return loft(rings, cols, tip, angle=angle, **kw)

def ik(a, b, l1, l2, hint):
    """Middle joint of a two-bone chain from a to b, bending towards hint."""
    d = b - a; L = min(d.length, (l1 + l2) * 0.999); u = d.normalized(); x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    h = (hint - u * hint.dot(u)).normalized(); return a + u * x + h * math.sqrt(max(0, l1 * l1 - x * x))

# ---- gait ----

# swing keys: phase, fetlock y relative to the stance centre, fetlock z, hoof pitch (negative = toe down, folded back)
FET = (-0.030, 0.088)                            # fetlock relative to the centre of a flat hoof
_y1, _y0 = -SWEEP / 2 + FET[0], SWEEP / 2 + FET[0]
SWING_F = [(0, _y1, FET[1], 0), (.13, -.235, .145, -52), (.34, -.10, .245, -108), (.58, .10, .265, -72), (.79, .215, .185, -14), (.92, .20, .118, 10), (1, _y0, FET[1], 0)]
SWING_H = [(0, _y1, FET[1], 0), (.14, -.260, .165, -62), (.36, -.12, .215, -86), (.60, .08, .195, -46), (.81, .195, .140, -2), (.93, .18, .105, 9), (1, _y0, FET[1], 0)]

def hermite(keys, s, c, m_end):
    m = []
    for i, k in enumerate(keys):
        if i in (0, len(keys) - 1): m.append(m_end); continue
        p, q = keys[i - 1], keys[i + 1]; m.append((q[c] - p[c]) / (q[0] - p[0]))
    i = max(j for j in range(len(keys) - 1) if keys[j][0] <= s); a, b = keys[i], keys[i + 1]; h = b[0] - a[0]; t = (s - a[0]) / h
    return a[c] * (2 * t**3 - 3 * t * t + 1) + m[i] * h * (t**3 - 2 * t * t + t) + b[c] * (3 * t * t - 2 * t**3) + m[i + 1] * h * (t**3 - t * t)

def foot(name, t):
    s = (t - FOOTFALL[name]) % 1
    if s < STANCE: return (SWEEP / 2 - SWEEP * s / STANCE + FET[0], FET[1], 0, True)
    s = (s - STANCE) / (1 - STANCE); k = SWING_F if name[0] == "F" else SWING_H
    return (hermite(k, s, 1, -SWEEP * (1 - STANCE) / STANCE), hermite(k, s, 2, 0), hermite(k, s, 3, 0), False)

LEGX = dict(FL=-.066, FR=.066, HL=-.084, HR=.084)
LEGY = dict(F=.155, H=-.190)

def gallop(t):
    w = lambda amp, ph: amp * math.cos(TAU * (t - ph))
    feet = {}
    for n in FOOTFALL:
        y, z, a, planted = foot(n, t); feet[n] = (V(LEGX[n], LEGY[n[0]] + y, z), a, planted)
    return dict(z=w(.030, .86) + .004, y=w(.012, .30), pitch=w(6.5, .06), flex=w(1, .86), neck=w(8, .13) - 13, head=w(7, .24) + 13, feet=feet,
                ears=w(10, .3) + 28, bounce=w(.016, .95) + .008, lean=-30 + w(5, .60), rhead=21 + w(4, .15), lance=(-3 + w(2.2, .20), 3), t=t,
                tail=[14 + w(12, .10), -16 + w(16, .22), -40 + w(18, .34), -50 + w(20, .46), -48 + w(22, .58)],
                mane=lambda u: 163 + 15 * math.cos(TAU * (t - .30 - .30 * u)), mane_len=1.0,
                plume=lambda i: 13 * math.cos(TAU * (t - .15 - .10 * i)) * i / 3, cloth=1.0, lift=w(.020, .10), stream=-.028 + w(.014, .2),
                pennon=1.0, rhand=V(.160, .105, .095), lhand=V(-.080, .150, .100), shield=None)

def idle():
    feet = {n: (V(LEGX[n], LEGY[n[0]] + FET[0] + dy, FET[1]), 0, True) for n, dy in dict(FL=.03, FR=-.005, HL=-.035, HR=.0).items()}
    p = gallop(0); p.update(z=.012, y=0, pitch=0, flex=0, neck=11, head=-14, feet=feet, ears=8, bounce=0, lean=-2, rhead=0, lance=(86, 0),
        tail=[-10, -58, -78, -84, -80], mane=lambda u: 205, plume=lambda i: -6 * i / 3, cloth=.25, lift=0, stream=0, pennon=.35, rhand=V(.170, .085, .060), lhand=V(-.092, .130, .070)); return p

def fall():
    p = gallop(.15); feet = dict(HL=(V(-.10, -.12, FET[1]), 0, True), HR=(V(.10, -.24, FET[1]), 0, True), FL=(V(-.085, .38, .38), -30, False), FR=(V(.09, .31, .46), -80, False))
    p.update(z=.085, y=-.04, pitch=33, flex=.3, neck=14, head=22, feet=feet, ears=60, bounce=.015, lean=30, rhead=-14, lance=(58, -16),
        tail=[-5, -45, -62, -40, -20], mane=lambda u: 118 + 20 * u, plume=lambda i: -26 * i / 3, cloth=1.4, lift=.03, stream=.02, pennon=1.3,
        rhand=V(.195, .10, .235), lhand=V(-.150, .165, .235)); return p

# ---- model ----

def build(P, name):
    o = []; t = P["t"]; pivot = V(0, 0, .42)
    M = Matrix.Translation(V(0, P["y"], P["z"])) @ Matrix.Translation(pivot) @ rx(P["pitch"]) @ Matrix.Translation(-pivot); Mi = M.inverted()
    fl = P["flex"]
    def B(x, y, z): return M @ V(x, y * (1 - .05 * fl), z + fl * (.020 - .34 * y * y))

    # legs, hooves
    chains = {}
    for n, (F, a, planted) in P["feet"].items():
        sx = 1 if F.x > 0 else -1; front = n[0] == "F"; rot = rx(a).to_3x3(); H = F - rot @ V(0, FET[0], FET[1])
        sole = [H + rot @ V(.044 * math.cos(q), .052 * math.sin(q) + .004, 0) for q in (TAU * i / 7 for i in range(7))]
        lift = max(0, .012 - min(v.z for v in sole)) if not planted else 0; F = F + V(0, 0, lift); H = H + V(0, 0, lift)
        hip = B(F.x * .80, LEGY[n[0]] + (.015 if front else -.005), .40); hip.y += .28 * (F.y - hip.y) if name[0] == "R" else 0; hip0 = hip.copy()
        l1, l2 = (.172, .163) if front else (.178, .172); d = F - hip
        if d.length > (l1 + l2) * .985: hip = F - d.normalized() * (l1 + l2) * .985
        SHIFT.append((hip - hip0).length); K = ik(hip, F, l1, l2, V(0, 1 if front else -1, .15)); chains[n] = (hip, K, F)
        up = (hip - K).normalized(); dn = (F - K).normalized(); top = H + rot @ V(0, -.010, .050); w = 1.0 if front else 1.08
        o.append(limb([hip, hip.lerp(K, .55), K, K + dn * .055, F - dn * .030, F, top], [(.040 * w, .060 * w), (.038 * w, .050 * w), (.037, .042), (.031, .034), (.032, .035), (.043, .047), (.047, .050)],
                      [COAT, COAT, COAT_DARK, HAIR, HAIR, HAIR], shades=[.8, .95, 1.05, 1, 1, 1.0, .9], cap0=False))
        o.append(loft([ring_pts(H + rot @ V(0, .004, 0), X, rot @ V(0, 1, 0), .050, .058, 6, off=.5), ring_pts(H + rot @ V(0, -.004, .052), X, rot @ V(0, 1, 0), .038, .043, 6, off=.5)], HOOF, shades=[.95, 1.35], angle=70))

    # belly
    o.append(loft([ring_pts(B(0, y, z), X, M.to_3x3() @ V(0, 0, 1), a, b, 6) for y, z, a, b in ((-.26, .44, .08, .09), (-.15, .435, .118, .12), (.13, .43, .112, .12), (.22, .44, .07, .09))], COAT_DARK, angle=75))

    # caparison: a skirt around the whole trunk. Columns follow a rounded-box footprint, the hem is dagged.
    N = 20; yc, hw = -.03, .145
    def leg_reach(side, front, z):
        """How far the legs push the cloth at local height z."""
        best = None
        for n, ch in chains.items():
            if (n[0] == "F") != front or (LEGX[n] > 0) != (side > 0): continue
            pts = [Mi @ c for c in ch]
            for a, b in zip(pts, pts[1:]):
                for i in range(9):
                    q = a.lerp(b, i / 8)
                    if q.z > z - .085: best = q.y if best is None else (max(best, q.y) if front else min(best, q.y))
        return best if best is not None else (.1 if front else -.1)
    reach = {(s, f, r): leg_reach(s, f, z) for s in (-1, 1) for f in (True, False) for r, z in ((3, .40), (4, .32), (5, .30), (6, .25))}
    top = lambda y: .583 + .030 * math.exp(-((y - .16) / .10) ** 2) + .026 * math.exp(-((y + .20) / .11) ** 2)
    rows = []
    for r in range(7):
        row = []
        for k in range(N):
            ph = TAU * k / N; cx, sy = math.cos(ph), math.sin(ph); ex = math.copysign(abs(cx) ** (.72 if r < 2 else .56), cx); ey = math.copysign(abs(sy) ** (.78 if r < 2 else .56), sy)
            front = sy > 0; hl = (.255 - yc) if front else (yc + .305); hem = .240 + .064 * max(0, sy) ** 6 + .045 * max(0, -sy) ** 6 + .058 * abs(cx) ** 8
            hem += .013 * (1 if k % 2 else -1)
            f, z = [(.0, 0), (.64, -.012), (.94, .520), (1.0, .405), (1.06, hem + .062), (1.07, hem + .036), (1.10, hem)][r]
            if r == 0: x, y = 0, yc + ey * hl * .74; z = top(y)
            else:
                x, y = ex * hw * f, yc + ey * hl * (.74 + .26 * f if f < 1 else f)
                if r == 1: z = top(y) - .016
            if r >= 3:
                g = (0, .33, .78, .88, 1)[r - 2]; amp = P["cloth"]; s1 = .5 + .5 * max(-1, min(1, cx * 4)); a, b = reach[1, front, r], reach[-1, front, r]; lead = max(a, b) if front else min(a, b)
                lim = a * s1 + b * (1 - s1); lim += (lead - lim) * .7 * (1 - abs(2 * s1 - 1))
                edge = (lim + .108 if front else lim - .098); base = yc + (hl if front else -hl) * f
                far = max(base, edge) if front else min(base, edge); y = yc + abs(ey) * (far - yc)
                x += math.copysign(1, cx) * abs(ex) * g * amp * (.010 * math.sin(TAU * t - ph * 3) + .006 * (1 if k % 2 else -1))
                y += g * (P["stream"] + amp * .010 * math.sin(TAU * t + ph * 2)) * (1 if not front else .35)
                z += g * (P["lift"] + amp * .008 * math.sin(TAU * t - ph * 2)) * (1.0 if abs(ey) > .5 else .6)
                x = max(-.176, min(.176, x))
            row.append(B(x, y, z))
        rows.append(row)
    verts = [p for r in rows for p in r]; faces, fc = [], []; q = lambda r, k: r * N + k % N
    for r in range(6):
        for k in range(N): faces.append((q(r, k), q(r, k + 1), q(r + 1, k + 1), q(r + 1, k))); fc.append(GOLD if r == 5 else CLOTH_WHITE if r == 4 else TEAM)
    mid = M @ V(0, yc, .40); inner = [mid + (p - mid) * .92 for p in rows[4]]; verts += inner
    for k in range(N): faces.append((q(6, k), q(6, k + 1), q(7, k + 1), q(7, k))); fc.append(TEAM_DARK)
    o.append(part(verts, faces, fc, [[1.04, 1.02, .98, .92, .88, .95, .95, .6][i // N] for i in range(len(verts))], 70, core=mid))

    # neck with cloth hood, head with chamfron
    na = P["neck"]; pts = [V(0, .125, .475)]; dirs = [d2(50 + na * .6), d2(56 + na), d2(47 + na * 1.2)]
    for d in dirs: pts.append(pts[-1] + d * .136)
    pts = [B(*p) for p in pts]; R3 = M.to_3x3()
    def on_neck(s):
        i = min(int(s * 3), 2); return pts[i].lerp(pts[i + 1], s * 3 - i)
    def neck_dir(s): return (on_neck(min(1, s + .12)) - on_neck(max(0, s - .12))).normalized()
    NS = [(0, .108, .140), (.36, .088, .114), (.66, .075, .096), (.74, .078, .099), (.75, .064, .084), (1.0, .062, .082)]
    rings = [ring_pts(on_neck(s), X, X.cross(neck_dir(s)), a, b, 8) for s, a, b in NS]
    o.append(loft(rings, [TEAM, TEAM, GOLD, COAT_DARK, COAT], shades=[.86, .95, 1.0, 1.05, .95, 1.0], cap0=False))
    HK = 1.2; poll = pts[3]; hd = (R3 @ d2(-44 + P["head"])).normalized(); hu = X.cross(hd); hp = lambda x, s, u: poll + (X * x + hd * s + hu * u) * HK
    HS = [(-.050, .044, .050, .0), (.0, .068, .082, -.006), (.065, .070, .084, -.014), (.140, .050, .056, -.010), (.195, .050, .052, -.012), (.235, .040, .038, -.014)]
    o.append(loft([ring_pts(hp(0, s, u), X, hu, a * HK, b * HK, 8) for s, a, b, u in HS], [COAT, COAT, COAT, COAT_DARK, "5E3626"], shades=[.95, 1, 1.05, 1, 1, .9]))
    cv, cf = [], []; arc = (28, 62, 90, 118, 152)
    for s, a, b, u in ((-.030, .063, .078, .0), (.030, .077, .092, -.006), (.075, .073, .088, -.008), (.130, .050, .066, -.008), (.172, .034, .058, -.010)):
        cv += [hp(a * math.cos(math.radians(q)), s, u + b * math.sin(math.radians(q)) + .002) for q in arc]
    for i in range(4):
        for j in range(4): cf.append((i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5))
    o.append(part(cv, cf, [GOLD if j // 4 == 3 else TEAM if j // 4 < 2 and j % 4 in (1, 2) else METAL_LIGHT for j in range(16)], angle=30, core=hp(0, .06, -.03)))
    o.append(limb([hp(0, .028, .080), hp(0, .036, .098)], [.024, .018], GOLD, 5, tip=hp(0, .075, .150)))
    for sx in (-1, 1):
        o.append(limb([hp(sx * .040, .054, .012), hp(sx * .072, .056, .012)], [(.028, .024), (.018, .015)], DARK, 5, ref=hu))
        e = (R3 @ d2(90 + P["ears"])).normalized(); b = hp(sx * .040, -.022, .058)
        o.append(limb([b, b + e * .042 + X * sx * .008], [(.025, .020), (.022, .016)], COAT, 4, tip=b + e * .108 + X * sx * .010))

    # mane, forelock, tail
    for i in range(6):
        s = 1.02 - i * .155; c = on_neck(min(1, s)); u = X.cross(neck_dir(min(1, s))); h = [.074, .078, .092, .098, .104, .112][i]; root = c + u * (h - .026)
        a = P["mane"](i / 5); d = (R3 @ d2(a)).normalized(); d3 = (R3 @ d2(a + 30)).normalized(); L = [.135, .165, .175, .170, .150, .120][i] * P["mane_len"]; sx = .012 * (1 if i % 2 else -1)
        o.append(limb([root, root + d * L * .5 + X * sx], [(.030, .056), (.031, .046)], [HAIR, HAIR_DARK], 5, tip=root + d * L * .62 + d3 * L * .55 + X * sx * 2.2, shades=[.92, 1.03], angle=80))
    p = B(0, -.285, .560); tp = [p]
    for a in P["tail"]: p = p + R3 @ V(0, -math.cos(math.radians(a)), math.sin(math.radians(a))) * .070; tp.append(p)
    o.append(limb(tp[:5], [.024, (.040, .044), (.052, .056), (.050, .052), (.036, .036)], [HAIR, HAIR, HAIR, HAIR_DARK, HAIR_DARK], 6, tip=tp[5], shades=[.9, 1, 1.03, 1, .95], angle=80))

    # rider
    seat = B(0, -.075, .600) + V(0, 0, P["bounce"]); R = Matrix.Translation(seat) @ rx(P["lean"]); r3 = R.to_3x3(); L_ = lambda v: R @ v
    for y, h in ((-.178, .690), (.060, .660)):    # cantle and pommel
        o.append(limb([B(-.092, y + .01, .575), B(0, y, h - .012), B(.092, y + .01, .575)], [(.018, .024)] * 3, LEATHER if y < 0 else GOLD, 5, ref=V(0, 1, 0)))
    TS = [(-.030, .112, .098), (.045, .088, .074), (.072, .090, .076), (.150, .112, .084), (.212, .098, .072), (.250, .056, .052)]
    o.append(loft([ring_pts(L_(V(0, 0, z)), X, r3 @ V(0, 1, 0), a, b, 8, off=.5) for z, a, b in TS], [TEAM, GOLD, TEAM, TEAM, METAL], shades=[.82, .92, .95, 1, 1.0, 1.0]))
    for sx in (-1, 1):
        ax = (r3 @ V(sx * .55, 0, 1)).normalized(); u = (r3 @ V(0, 1, 0)).normalized(); w = ax.cross(u); c = L_(V(sx * .112, 0, .165))
        o.append(loft([ring_pts(c + ax * z, u, w, r, r * .92, 7) for z, r in ((0, .070), (.016, .073), (.048, .054))], [METAL_LIGHT, TEAM, TEAM], tip=c + ax * .070))
        S = L_(V(sx * .118, 0, .185)); H = L_(P["rhand"] if sx > 0 else P["lhand"]); E = ik(S, H, .098, .100, r3 @ V(sx * .9, -.8, -.7))
        o.append(limb([S, E, H], [.036, .036, .033], [TEAM, METAL], 6, ref=r3 @ V(.3, .2, 1), cap0=False))
        fd = (H - E).normalized(); o.append(limb([H - fd * .026, H + fd * .012], [.043, .044], METAL_LIGHT, 6, ref=r3 @ V(.3, .2, 1), tip=H + fd * .042))
        hip = L_(V(sx * .070, .010, .010)); K = B(sx * .160, .085, .490); A = B(sx * .172, .005, .345)
        o.append(limb([hip, K], [.050, .043], TEAM, 6, ref=V(0, 0, 1), cap0=False))
        kd = (A - K).normalized(); o.append(limb([K - kd * .030, K + kd * .015, A], [(.036, .040), (.047, .050), (.032, .034)], [METAL_LIGHT, METAL], 6, shades=[1.05, 1, .92]))
        fw = R3 @ V(0, 1, 0); up = R3 @ V(0, 0, 1)
        o.append(loft([ring_pts(A + fw * y + up * z, X, up, a, b, 6) for y, z, a, b in ((-.034, -.022, .028, .028), (.020, -.022, .034, .034), (.076, -.034, .024, .018))], METAL_DARK))

    # helmet, plume
    HM = Matrix.Translation(L_(V(0, .012, .232))) @ rx(P["lean"] + P["rhead"]); h3 = HM.to_3x3(); h = lambda x, y, z: HM @ V(x, y, z)
    prof = [(.078, .0), (.112, .030), (.124, .088), (.127, .128), (.130, .132), (.129, .158), (.104, .218), (.056, .256)]
    vis = lambda i, j: DARK if i == 2 and j in (0, 1, 2, 3) else GOLD if i in (3, 4) else METAL_LIGHT if i >= 5 else METAL
    o.append(loft([ring_pts(h(0, .006 * (z < .13), z), X, h3 @ V(0, 1, 0), r, r * 1.04, 10, off=.5) for r, z in prof], vis, tip=h(0, 0, .270), shades=[.8, .95, 1, 1, 1, 1, 1, 1.05], angle=40))
    o.append(loft([ring_pts(h(0, y, z), X, h3 @ V(0, 0, 1), .013, b, 4, off=.5) for y, z, b in ((.112, .080, .075), (.150, .080, .060))], GOLD, angle=30))
    pl = [(.084, .236), (.040, .300), (-.045, .326), (-.132, .292), (-.202, .220)]; pr = [(.030, .026), (.054, .040), (.070, .052), (.074, .056), (.058, .046)]
    def pw(i, y, z):
        q = math.radians(P["plume"](i)); y0, z0 = .0, .24; return h(0, y0 + (y - y0) * math.cos(q) - (z - z0) * math.sin(q), z0 + (y - y0) * math.sin(q) + (z - z0) * math.cos(q))
    o.append(limb([pw(i, *c) for i, c in enumerate(pl)], pr, TEAM, 6, tip=pw(5, -.248, .126), shades=[.85, .95, 1, 1, .95], angle=80))

    # shield, strapped to the outside of the left forearm
    c = L_(V(-.150, .078, .118) if P["shield"] is None else P["shield"]); nrm = (r3 @ V(-.80, .16, .58)).normalized(); su = (r3 @ V(0, .10, 1)); su = (su - nrm * su.dot(nrm)).normalized(); sr = su.cross(nrm)
    out = [(-.086, .088), (0, .102), (.086, .088), (.088, .0), (.052, -.080), (0, -.126), (-.052, -.080), (-.088, .0)]
    lay = lambda k, d: [c + sr * (x * k) + su * (z * k) + nrm * d for x, z in out]
    o.append(loft([lay(1, -.012), lay(1, .010), lay(.80, .014), lay(.80, .018)], [GOLD, GOLD, GOLD_DARK, TEAM], tip=c + nrm * .034, angle=25))
    o.append(loft([[c + sr * x * k + su * (z * k + .008) + nrm * d for x, z in ((0, .050), (.034, 0), (0, -.050), (-.034, 0))] for k, d in ((1, .022), (.7, .044))], CLOTH_WHITE, angle=25))

    # lance
    hand = L_(P["rhand"]); pi, ya = (math.radians(q) for q in P["lance"]); ld = V(-math.sin(ya) * math.cos(pi), math.cos(ya) * math.cos(pi), math.sin(pi)).normalized()
    ref = V(1, 0, 0) if abs(ld.x) < .9 else V(0, 0, 1); at = lambda s: hand + ld * s
    o.append(limb([at(s) for s in (-.33, -.28, 0)], [.028, .021, .021], [GOLD, WOOD], 6, ref=ref))
    ss = [.02 + .68 * i / 5 for i in range(6)]
    o.append(limb([at(s) for s in ss], [.027 - .006 * i / 5 for i in range(6)], lambda i, j: CLOTH_WHITE if i % 2 else TEAM, 6, ref=ref, angle=80))
    o.append(limb([at(.040), at(.052), at(.120)], [.060, .060, .028], [GOLD, METAL_LIGHT], 8, ref=ref))
    o.append(limb([at(.685), at(.715)], [.024, .037], [GOLD, METAL_LIGHT], 6, ref=ref, tip=at(.850), angle=40))
    side = (V(.55, 0, .85) - ld * ld.dot(V(.55, 0, .85))); side = side.normalized() if side.length > .1 else V(0, -1, 0); n2 = side.cross(ld).normalized(); pv, pf = [], []
    for i in range(4):
        u = i / 3; wv = n2 * (P["pennon"] * .026 * u * math.sin(TAU * (t * 2 - u * .8))); b = at(.665 - .155 * u) + wv
        for e in (.012, .100 - .030 * u):
            for k in (-1, 1): pv.append(b + side * e + n2 * .006 * k)
    for i in range(3):
        a = i * 4; pf += [(a, a + 4, a + 6, a + 2), (a + 1, a + 3, a + 7, a + 5), (a + 2, a + 6, a + 7, a + 3), (a, a + 1, a + 5, a + 4)]
    pf += [(0, 2, 3, 1), (12, 13, 15, 14)]; o.append(part(pv, pf, [TEAM] * len(pf), angle=30))

    # reins
    for sx in (-1, 1):
        u1, u2 = (X.cross(neck_dir(k)) for k in (.62, .20)); o.append(limb([hp(sx * .050, .170, -.012), on_neck(.62) + X * sx * .090 + u1 * .030, on_neck(.20) + X * sx * .072 + u2 * .122], [.012] * 3, LEATHER, 3, ref=V(0, 0, 1)))
    ob = join(o, name); return ob, chains

# ---- output ----

def montage(files, out, cols): subprocess.run(["/opt/homebrew/bin/magick", "montage", *files, "-tile", "%dx" % cols, "-geometry", "+2+2", out], check=True)

def main():
    flags = set(sys.argv[1:]); draft = "--draft" in flags; flags.discard("--draft"); on = lambda f: not flags or "--" + f in flags
    reset(); every = 1 if on("sheet") or on("export") or on("small") else 4; T = "cavalry/"
    objs = {}
    for i in range(0, 16, every): objs["Run_%02d" % i] = build(gallop(i / 16), "Run_%02d" % i)[0]
    objs["Idle"] = build(idle(), "Idle")[0]; objs["Fall"] = build(fall(), "Fall")[0]
    for n, ob in objs.items():
        vs = [v.co for v in ob.data.vertices]; ys = [v.y for v in vs]; xs = [v.x for v in vs]; zs = [v.z for v in vs]
        print("%s tris=%d x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (n, tris(ob), min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))
        ao(ob, strength=.45, rays=10 if draft else 28)
    if every == 1:    # loop closure and hoof contact, measured on the finished meshes
        co = [[v.co.copy() for v in objs["Run_%02d" % i].data.vertices] for i in range(16)]; step = SWEEP / STANCE / 16
        print("max vertex step per frame:", " ".join("%.3f" % max((a - b).length for a, b in zip(co[i], co[(i + 1) % 16])) for i in range(16)))
        slip = [abs(b.y - a.y + step) for i in range(16) for a, b in zip(co[i], co[(i + 1) % 16]) if a.z < .002 and b.z < .002]
        print("hoof slip max %.5f over %d contacts, lowest z %.5f, grounded hooves %s" % (max(slip), len(slip), min(v.z for c in co for v in c), [sum(foot(n, i / 16)[3] for n in FOOTFALL) for i in range(16)]))
    print("stride per loop %.3f units, max hip follow %.3f" % (SWEEP / STANCE, max(SHIFT)))
    if on("export"): export(list(objs.values()), "Units/Cavalry")
    run = [objs[k] for k in sorted(objs) if k.startswith("Run")]; sm = 10 if draft else 32
    p = lambda ob, n, **k: preview(ob, T + n, samples=sm, **k)
    if on("sheet"): montage([p(ob, "frames/side_%02d" % i, team="blue", span=1.45, look=(0, .12, .58), size=(460, 390), pitch=10, yaw=90) for i, ob in enumerate(run)], os.path.join(SHOTS, T + "sheet_side.png"), 4)
    a, b = run[0], run[len(run) // 2 - (2 if len(run) > 8 else 0)]
    if on("game"):
        for yaw, n in ((0, "away"), (180, "toward"), (90, "side")):   # yawing the camera also turns the sun; good enough for shape
            p([(a, "blue", (0, 0))], "game_%s" % n, span=1.75, look=(0, .1, .45), size=(560, 560), yaw=yaw)
        montage([os.path.join(SHOTS, T + "game_%s.png" % n) for n in ("away", "toward", "side")], os.path.join(SHOTS, T + "game_3dir.png"), 3)
    if on("beauty"): p(b, "beauty", team="blue", span=1.55, look=(0, .12, .56), size=(1000, 900), pitch=22, yaw=140)
    if on("poses"): montage([p(objs[n], "pose_%s_%d" % (n, y), team="gold", span=1.9, look=(0, .1, .65), size=(480, 480), pitch=q, yaw=y) for n in ("Idle", "Fall") for q, y in ((12, 90), (63, 0), (25, 145))], os.path.join(SHOTS, T + "poses.png"), 3)
    if on("small"):
        for px in (60, 35):
            H = int(px * 2.2 / 1.15); fs = []
            for yaw in (0, 180, 90, 270):
                line = [(run[(i * 3) % len(run)], c, ((-2 + i) * .8, 0) if yaw in (0, 180) else (0, (-2 + i) * 1.35)) for i, c in enumerate(("neutral", "blue", "red", "gold", "purple"))]
                fs.append(p(line, "small_%d_%d" % (px, yaw), span=2.2, look=(0, .1, .45), size=(int(H * (2.1 if yaw in (0, 180) else 3.4)), H), yaw=yaw))
            montage(fs, os.path.join(SHOTS, T + "small_%d.png" % px), 2)

main()
