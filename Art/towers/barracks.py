"""Barracks T1-T4: a long gabled military hall. Run: Art/kfrun Art/towers/barracks.py [--draft] [--noexport]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
from kf import _object
reset()
RND = random.Random(7)
PLASTER, STRAW, STRAW_DARK = "F6E7C8", "F2C45A", "C98F35"

# ---------------------------------------------------------------- helpers
def mat(at=(0, 0, 0), yaw=0, pitch=0, roll=0):
    return Matrix.Translation(at) @ Euler([math.radians(a) for a in (pitch, roll, yaw)]).to_matrix().to_4x4()

def place(parts, m):
    for p in flat([parts]): transform(p, m)
    return parts

def mesh(faces, col, name="m"):
    """faces: list of (points, paint or None). Unshared verts give crisp facets."""
    bm = bmesh.new(); cols = []
    for pts, c in faces:
        bm.faces.new([bm.verts.new(p) for p in pts]); cols.append(c)
    ob = _object(bm, name, col, (0, 0, 0), (0, 0, 0), 0, 0, False); a = ob.data.color_attributes["Col"]
    for p, c in zip(ob.data.polygons, cols):
        if c is None: continue
        q, m = c if isinstance(c, tuple) else (c, 0.0)
        for i in p.loop_indices: a.data[i].color_srgb = (*rgb(q), m)
    return ob

def gable_roof(L, W, H, z, rows=5, cols=8, sag=0.05, flare=1.25, trim=WOOD_LIGHT, ridge=WOOD, ends=(1, 1), t=0.05, capr=0.04, dark=(1.0, 0.84), cull=None, straw=0):
    """Swooping tiled roof, ridge along X, eaves at z. L, W are full outer sizes. ends: barge boards at (-X, +X)."""
    def P(u, s, side, lift=0.0):
        zz = z + H * s ** flare + sag * (2 * u / L) ** 2 * (0.35 + 0.65 * s)
        sl = H * flare * max(s, 0.05) ** (flare - 1) / (W / 2); n = math.hypot(1, sl)
        return Vector((u, side * (W / 2 * (1 - s) + lift * sl / n), zz + lift / n))
    fs = []
    for side in (-1, 1):
        base = dark[0] if side < 0 else dark[1]
        for r in range(rows):
            s0, s1 = r / rows, (r + 1) / rows; off = 0.5 * (r % 2); k = 0
            edges = [-L / 2] + [-L / 2 + L * (i + off) / cols for i in range(0 if off else 1, cols)] + [L / 2]
            for a, b in zip(edges, edges[1:]):
                c = shade("FFFFFF", base * (0.80 + 0.17 * r / max(1, rows - 1)) * RND.choice((0.93, 1.0, 1.0, 1.05)))
                g = min(0.006, (b - a) * 0.1); a += g; b -= g; e = (b - a) * 0.24; ds = 0.26 / rows; T = t
                lo = [P(a, s0 + ds, side, T), P(a + e, s0 - 0.0, side, T), P(b - e, s0 - 0.0, side, T), P(b, s0 + ds, side, T)]
                bo = [P(a, s0 + ds, side, 0), P(a + e, s0, side, 0), P(b - e, s0, side, 0), P(b, s0 + ds, side, 0)]
                hi = [P(b, s1 + 0.02, side, 0.012), P(a, s1 + 0.02, side, 0.012)]
                q = lo + hi; fl = side > 0
                if cull and all(cull(v) for v in q): continue
                pc = (c, 1.0) if r >= straw or side > 0 else shade(STRAW, base * RND.choice((0.92, 1.0, 1.06)))
                fs.append((q[::-1] if fl else q, pc))
                cd = (shade(c, 0.62), 1.0) if r >= straw or side > 0 else shade(STRAW_DARK, 0.85)
                for i in range(3):
                    f = [bo[i], bo[i + 1], lo[i + 1], lo[i]]; fs.append((f[::-1] if fl else f, cd))
        # closed bed under the tiles, shows as dark grout between them
        N = 4
        for i in range(N):
            f = [P(-L / 2, i / N, side), P(L / 2, i / N, side), P(L / 2, (i + 1) / N, side), P(-L / 2, (i + 1) / N, side)]
            fs.append((f[::-1] if side > 0 else f, ("8E8AA0", 1.0)))
            g = [p - Vector((0, 0, 0.03)) for p in f]
            fs.append((g if side > 0 else g[::-1], WOOD_DARK))
        f = [P(-L / 2, 0, side) - Vector((0, 0, .03)), P(L / 2, 0, side) - Vector((0, 0, .03)), P(L / 2, 0, side), P(-L / 2, 0, side)]
        fs.append((f[::-1] if side > 0 else f, WOOD_DARK))
    o = [mesh(fs, TEAM, "roof")]
    # barge boards: chunky boards that follow the swoop
    N = 4; w = 0.055
    for e, on in zip((-1, 1), ends):
        if not on: continue
        bf = []
        for side in (-1, 1):
            u0, u1 = e * (L / 2 - 0.03), e * (L / 2 + w - 0.02)
            for i in range(N):
                s0, s1 = i / N, (i + 1) / N; top, bot = 0.075, -0.055
                q = {}
                for nu, u in (("i", u0), ("o", u1)):
                    for ns, s in (("0", s0), ("1", s1)):
                        q[nu + ns + "t"] = P(min(max(u, -L/2), L/2), s, side, top) + Vector((u - min(max(u, -L/2), L/2), 0, 0))
                        q[nu + ns + "b"] = P(min(max(u, -L/2), L/2), s, side, bot) + Vector((u - min(max(u, -L/2), L/2), 0, 0))
                for f, c in ((("i0t", "o0t", "o1t", "i1t"), 1.08), (("o0b", "o1b", "o1t", "o0t"), 0.92), (("i0t", "i1t", "i1b", "i0b"), 0.7)):
                    pts = [q[k] for k in f]; bf.append((pts, shade(trim, c)))
                if i == 0: bf.append(([q[k] for k in ("i0b", "o0b", "o0t", "i0t")], shade(trim, 0.8)))
        # orient outward: compare with roof-centre direction per face type
        cx = e * L / 2
        fixed = []
        for j, (pts, c) in enumerate(bf):
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0]); kind = j % 1
            ctr = sum(pts, Vector()) / 4; want = Vector((0, 0, 1))
            if abs(n.normalized().x) > 0.7: want = Vector((1, 0, 0)) * (1 if (ctr.x - (cx + e * (w - .05) / 2)) > 0 else -1)
            elif n.normalized().z == 0 or abs(n.normalized().z) < 0.05: want = Vector((0, ctr.y, 0))
            elif c == shade(trim, 0.8): want = Vector((0, ctr.y, -0.5))
            fixed.append((pts if n.dot(want) > 0 else pts[::-1], c))
        o.append(mesh(fixed, trim, "barge"))
    pts = [P(-L / 2 - 0.045 * ends[0] + (L + 0.045 * sum(ends)) * i / 6, 1, 1) + Vector((0, 0, 0.045)) for i in range(7)]
    o.append(tube(pts, capr, ridge, 6))
    return o, P


def hall(L, W, z0, ze, P, col, inset=0.07, low=0.8):
    """Walls whose gable ends follow the roof profile P. L, W are wall sizes; ze the wall-plate height."""
    pts = [(-W / 2, z0), (W / 2, z0)]
    S = [i / 4 for i in range(5)]; prof = [(P(0, s, 1).y, P(0, s, 1).z - inset) for s in S]
    pts += [(y, z) for y, z in prof if y < W / 2 - 0.01 and z > ze - 0.05]
    pts += [(-y, z) for y, z in prof[::-1] if 0.001 < y < W / 2 - 0.01 and z > ze - 0.05]
    k = next(i for i, q in enumerate(pts) if i > 1); pts.insert(k, (W / 2, ze)); pts.append((-W / 2, ze))
    return gradient(prism(pts, L, col=col, rot=(0, 0, 90)), low, 1.05)

def sword(L=0.34, w=0.045, t=0.022, blade=METAL_LIGHT, hilt=GOLD):
    """Upright sword in the XZ plane, pommel at z=0, flat side to -Y."""
    h = L * 0.24
    return [prism([(-w / 2, h), (w / 2, h), (w / 2, L - w), (0, L), (-w / 2, L - w)], t, col=blade),
            box((w * 3, t * 1.7, w * 0.8), (0, 0, h), hilt, bevel=0.005), box((w * 0.62, t * 1.3, h), (0, 0, h / 2), LEATHER, bevel=0), box((w * .95, w * .7, w * .8), (0, 0, 0), hilt, bevel=0)]

def round_shield(r=0.1, col=TEAM, rim=METAL, sides=10):
    """Disc facing -Y, centred on the origin."""
    o = [lathe([(r, 0), (r, 0.022), (r * 0.8, 0.034), (r * 0.78, 0.024)], col=rim, sides=sides), lathe([(r * 0.79, 0.02), (r * 0.42, 0.042), (r * 0.3, 0.044)], col=col, sides=sides),
         lathe([(r * 0.33, 0.04), (r * 0.26, 0.062), (0.004, 0.075)], col=rim, sides=6)]
    return place(o, mat(pitch=90))

def crest(k=1.0, rim=GOLD, blade=METAL_LIGHT, rank=1):
    """Barracks emblem: heater shield with two crossed swords behind it, facing -Y, centred."""
    sh = lambda q: [(-.13 * q, .13 * q), (-.125 * q, -.02 * q), (-.075 * q, -.115 * q), (0, -.17 * q), (.075 * q, -.115 * q), (.125 * q, -.02 * q), (.13 * q, .13 * q), (0, .155 * q)]
    o = [prism(sh(1.0), 0.05, col=rim, bevel=0.01), prism(sh(0.76), 0.03, (0, -0.022, 0), TEAM), ]
    for i in range(rank):   # rank chevrons
        t = 0.036 if rank > 1 else 0.05; z = 0.01 + (i - (rank - 1) / 2) * 0.062; q = 0.078 - 0.012 * (rank - 1 - i)
        o.append(prism([(-q, z - .045), (0, z + .015), (q, z - .045), (q, z - .045 + t), (0, z + .015 + t), (-q, z - .045 + t)], 0.024, (0, -0.036, 0), rim if rim == GOLD else CLOTH_WHITE))
    for a in (-1, 1):
        o.append(place(sword(0.52, 0.055, 0.024, blade, rim), mat((a * -0.19, 0.03 + 0.012 * a, -0.19), roll=a * 45)))
    return place(o, Matrix.Scale(k, 4))

def dummy(k=1.0):
    """Straw training dummy with a painted target shield, facing -Y."""
    o = [cyl(0.022, 0.018, 0.2, (0, 0, 0), WOOD_DARK, 5), lathe([(0.05, .14), (0.085, .2), (0.095, .3), (0.07, .37), (.03, .4)], col=STRAW, sides=8), box((0.38, 0.04, 0.04), (0, 0, 0.325), WOOD_LIGHT, bevel=0),
         ball(0.066, (0, 0, 0.455), STRAW, detail=1), lathe([(0.078, .455), (0.07, .5), (.035, .54), (.004, .56)], col=IRON, sides=8)]
    for x in (-.17, .17): o.append(cyl(0.036, 0.03, 0.06, (x - .03, 0, .325), STRAW_DARK, 6, (0, 90, 0)))
    for r, c, d in ((0.07, CLOTH_WHITE, 0.0), (0.045, "E8503A", .008), (0.02, CLOTH_WHITE, .016)): o.append(cyl(r, r, 0.02, (0, -0.08 - d, .3), c, 8, (75, 0, 0), smooth=False))
    return place(o, Matrix.Scale(k, 4))

def rack(n=3, w=0.36, trim=WOOD):
    """Weapon rack leaning back so that the blades show from above. Faces -Y."""
    o = [box((w, 0.05, 0.045), (0, 0, 0.2), trim, bevel=0), box((w, 0.09, 0.04), (0, -0.05, 0.03), trim, bevel=0)]
    for x in (-w / 2, w / 2): o.append(box((0.045, 0.07, 0.27), (x, 0, 0.135), shade(trim, 0.85), bevel=0))
    for i in range(n):
        x = (i - (n - 1) / 2) * w / n * 0.98; o.append(place(sword(0.40, 0.058, 0.024), mat((x, -0.075, 0.05), pitch=-28)))
    return o

def banner(h=0.95, w=0.30, l=0.52, trim=GOLD, lean=24, wood=WOOD_DARK):
    """Big war banner on a pole and crossbar; the cloth leans so that the camera sees its face."""
    o = [cyl(0.026, 0.02, h, (0, 0, 0), wood, 6), ball(0.042, (0, 0, h + 0.02), GOLD, detail=1), cyl(0.018, 0.018, w * 1.2, (-w * 0.6, -0.035, h - 0.05), wood, 6, (0, 90, 0))]
    for x in (-1, 1): o.append(ball(0.027, (x * w * 0.6, -0.035, h - 0.05), GOLD, detail=1))
    out = lambda k, d: [(-w / 2 * k, -d), (-w / 2 * k, -l + d * 0.4), (0, -l * 0.82 + d * .7), (w / 2 * k, -l + d * 0.4), (w / 2 * k, -d)]
    c = [prism(out(1, 0), 0.02, col=trim), prism(out(0.8, 0.0), 0.03, (0, -0.003, 0), TEAM)]
    c.append(place(sword(l * 0.62, 0.05, 0.02, CLOTH_WHITE, CLOTH_WHITE), mat((0, -0.022, -0.04), roll=180)))
    for q in c[:2] + c[2]:
        uv = q.data.uv_layers["Data"]
        for i, lp in enumerate(q.data.loops): uv.data[i].uv = (max(0, min(1, -q.data.vertices[lp.vertex_index].co.z / l)) * 0.6, 0)
    return o + [place(c, mat((0, -0.055, h - 0.05), pitch=-lean))]

def pyramid(R, H, rows=3, trim=GOLD, t=0.035):
    """Tiled, swooping pyramid roof: R is the half width of the eaves. Tiles face -Y and +X, the hidden sides are plain."""
    f = lambda s: R * (1 - s) ** 1.2; o = []
    for a in range(4):
        fs = []; front = a in (0, 1); base = (1.0, 0.9, 0.8, 0.86)[a]
        Q = lambda x, s, d=0.0: Vector((x * f(s), -f(s) - d * 0.8, H * s + d * 0.6))
        for r in range(rows):
            s0, s1 = r / rows, (r + 1) / rows; n = max(1, rows - r) if front else 1; c = base * (0.84 + 0.16 * r / rows)
            fs.append(([Q(-1, s0), Q(1, s0), Q(1, s1), Q(-1, s1)], (shade("8E8AA0", base), 1.0)))
            for k in range(n):
                x0, x1 = -1 + 2 * k / n, -1 + 2 * (k + 1) / n; g = 0.02 if front else 0; x0 += g; x1 -= g; e = (x1 - x0) * 0.25; ds = 0.25 / rows
                col = shade("FFFFFF", c * RND.choice((0.94, 1.0, 1.03)))
                lo = [Q(x0, s0 + ds, t), Q(x0 + e, s0, t), Q(x1 - e, s0, t), Q(x1, s0 + ds, t)]; bo = [Q(x0, s0 + ds), Q(x0 + e, s0), Q(x1 - e, s0), Q(x1, s0 + ds)]
                fs.append((lo + [Q(x1, min(1, s1 + .02), .01), Q(x0, min(1, s1 + .02), .01)] if s1 < 1 else lo + [Q(0, 1, .01)], (col, 1.0)))
                fs += [([bo[i], bo[i + 1], lo[i + 1], lo[i]], (shade(col, 0.62), 1.0)) for i in range(3)]
        o.append(place(mesh(fs, TEAM, "pyr"), mat(yaw=90 * a)))
        d = mat(yaw=90 * a); o.append(tube([d @ Vector((f(s) + .008, -f(s) - .008, H * s + .02)) for s in (0, .35, .7, .97)], 0.022, trim, 5))
    return o

def turret(w, z0, z1, rh, at, trim=GOLD, wall=STONE, rows=3, lit=True):
    """Square turret with a corbelled top and a steep tiled pyramid roof."""
    o = [gradient(box((w, w, z1 - z0), (0, 0, (z0 + z1) / 2), wall, bevel=0.025), 0.8, 1.05), box((w * 1.22, w * 1.22, 0.07), (0, 0, z1), STONE_LIGHT if trim == GOLD else trim, bevel=0.018)]
    o += place(pyramid(w * 0.74, rh, rows, trim), mat((0, 0, z1 + 0.03)))
    if lit: o += [window((0, -w / 2 - 0.005, z1 - 0.26), -90, 0.085, 0.15), window((w / 2 + 0.005, 0, z1 - 0.26), 0, 0.085, 0.15)]
    return place(o, mat(at))

def crown(r, at):
    """Big gold crown with a low cap in the faction colour."""
    o = [lathe([(r * .8, -.03), (r, -.02), (r * 1.04, 0.05), (r * .98, 0.075), (r * .78, .075), (r * .74, .05), (r * .4, .085), (.004, .10)], col=GOLD, sides=12)]
    a = o[0].data.color_attributes["Col"]
    for p in o[0].data.polygons:
        if math.hypot(p.center.x, p.center.y) < r * .72 and p.center.z > 0:
            for i in p.loop_indices: a.data[i].color_srgb = (1, 1, 1, 1)
    for i in range(6):
        d = math.radians(-90 + 60 * i); m = mat((math.cos(d) * r * .97, math.sin(d) * r * .97, .04), yaw=-90 + 60 * i + 90, pitch=7)
        o.append(place([prism([(-r * .44, 0), (r * .44, 0), (0, r * 1.05)], 0.045, col=GOLD), ball(r * .2, (0, 0, r * 1.08), GOLD_LIGHT, detail=1)], m))
    return place(o, mat(at))

def finial(at, k=1.0, col=GOLD):
    return lathe([(0.05 * k, -.05 * k), (0.058 * k, .02 * k), (0.03 * k, .045 * k), (0.052 * k, .085 * k), (0.04 * k, .125 * k), (0.004, .2 * k)], at, col, 8)

def emblem(parts, x, z, k=1.0): return place(parts, mat((x, 0, z), yaw=-YAW, pitch=-32) @ Matrix.Scale(k, 4))

def beams(items, col):
    return [box(sz, at, col, rot, 0) for sz, at, rot in items]

YAW = -44
FX = lambda x, y, z, pitch=0, k=1: mat((x, y, z), yaw=90, pitch=pitch) @ Matrix.Scale(k, 4)      # onto the +X gable end
def out_to_cam(x, y, z, pitch=0): return mat((x, y, z), yaw=-YAW, pitch=pitch)                      # prop squarely facing the player

# ---------------------------------------------------------------- tiers
def t1():
    """Timber lodge: logs, straw eaves, crossed horn beams, a yard."""
    L, W, ze, H = 1.06, 0.76, 0.46, 0.54; b = []
    r, P = gable_roof(L, W, H, ze, 4, 5, sag=0.07, trim=WOOD_LIGHT, ridge=WOOD, t=0.055, capr=0.042, straw=1); b += r
    b.append(hall(0.88, 0.56, 0.12, 0.5, P, WOOD))
    for i in range(4):
        z = 0.17 + i * 0.095; c = (WOOD_LIGHT, "B27A46")[i % 2]
        b.append(cyl(0.05, 0.05, 1.02, (-0.51, -0.29, z), c, 6, (0, 90, 0)))
        for s in (-1, 1): b.append(cyl(0.05, 0.05, 0.22, (0.45, s * 0.22 - 0.11, z + .02), c, 6, (-90, 0, 0)))
    for e in (-1,):
        for a in (-1, 1): b.append(box((0.05, 0.055, 0.36), (e * (L / 2 + 0.005), a * 0.05, ze + H + 0.10), WOOD_LIGHT, (a * 38, 0, 0), 0.012))
    b.append(place(door((0, 0, 0), 0.22, 0.33), FX(0.465, 0, 0.13)))
    b.append(emblem([place(sword(0.44, 0.055, 0.024, METAL_LIGHT, WOOD_DARK), mat((a * -0.155, 0.05 + .012 * a, -0.155), roll=a * 45)) for a in (-1, 1)] + [round_shield(0.125, rim=METAL)], L / 2 + .02, ze + H + .14))
    place(b, mat((0.0, 0.10, 0)))
    b.append(place(banner(0.94, 0.31, 0.54, CLOTH_WHITE), out_to_cam(-0.46, -0.34, 0.12)))
    b.append(place(rack(3, 0.34), mat((-0.04, -0.42, 0.13), yaw=8)))
    b.append(place(dummy(0.92), out_to_cam(0.39, -0.44, 0.12)))
    return b, 1

def t2():
    """Half-timbered hall on a stone storey with one big dormer gable."""
    L, W, ze, H = 1.22, 0.80, 0.74, 0.60; b = []; cream = PLASTER
    r, P = gable_roof(L, W, H, ze, 5, 7, sag=0.06, trim=CLOTH_WHITE, ridge=WOOD, capr=0.045); b += r
    b += [hall(1.02, 0.56, 0.4, 0.78, P, cream), gradient(box((1.12, 0.64, 0.34), (0, 0, 0.27), STONE, bevel=0.03), 0.8, 1.05), box((1.14, 0.66, 0.05), (0, 0, 0.44), STONE_LIGHT, bevel=0.012)]
    b += beams([((0.06, 0.05, 0.36), (x, -0.285, 0.6), (0, 0, 0)) for x in (-.48, .48)] + [((0.05, 0.56, 0.055), (0.515, 0, 0.77), (0, 0, 0)), ((0.05, 0.055, 0.42), (0.515, 0, 0.96), (0, 0, 0))] + [((0.05, 0.055, 0.34), (0.515, s * .255, 0.6), (0, 0, 0)) for s in (-1, 1)], WOOD)
    hr = 0.42; inner = lambda v: v.z < P(0, max(0, 1 - abs(v.y) / (W / 2)), 1).z - 0.03 and abs(v.y) < W / 2
    d, Q = gable_roof(0.64, 0.50, hr, 0.72, 3, 3, sag=0.03, trim=CLOTH_WHITE, ridge=WOOD, ends=(0, 1), capr=0.038, cull=lambda v: v.x < -0.12)
    wing = [d, hall(0.5, 0.36, 0.4, 0.74, Q, cream), gradient(box((0.52, 0.4, 0.34), (0, 0, 0.27), STONE, bevel=0.03), 0.8, 1.05)]
    wing += beams([((0.04, 0.36, 0.05), (0.255, 0, 0.74), (0, 0, 0))] + [((0.04, 0.045, 0.34), (0.255, s * .16, 0.6), (0, 0, 0)) for s in (-1, 1)], WOOD)
    wing += [window((0.25, 0, 0.5), 0, 0.12, 0.18), place(round_shield(0.10), FX(0.35, 0, 0.93, -25))]
    b.append(place(wing, mat((-0.05, -0.36, 0), yaw=-90)))
    b.append(place(door((0, 0, 0), 0.24, 0.36), FX(0.56, -0.07, 0.13)))
    b.append(emblem(crest(0.95, METAL, METAL_LIGHT), L / 2, ze + H + .16))
    b += [finial((-L / 2, 0, ze + H + .08), 1.0, WOOD_LIGHT), finial((-.05, -.68, 1.19), .8, WOOD_LIGHT)]
    place(b, mat((0.0, 0.03, 0)))
    b.append(place(banner(1.36, 0.29, 0.54, CLOTH_WHITE), out_to_cam(-0.38, -0.46, 0.12)))
    b.append(place(dummy(0.9), out_to_cam(0.39, -0.47, 0.12)))
    b.append(place(rack(2, 0.18), mat((0.665, 0.215, 0.13), yaw=90)))
    return b, 2

def t3():
    """Stone war hall: cruciform gables, gold ridges, a corner turret."""
    L, W, ze, H = 1.26, 0.80, 0.92, 0.66; b = []
    r, P = gable_roof(L, W, H, ze, 5, 7, sag=0.08, trim=STONE_LIGHT, ridge=GOLD, capr=0.05); b += r
    b += [hall(1.08, 0.58, 0.12, 0.96, P, STONE), box((1.16, 0.66, 0.12), (0, 0, 0.19), STONE_DARK, bevel=0.03), box((1.12, 0.62, 0.05), (0, 0, 0.62), GOLD, bevel=0.012)]
    for x in (-.52, .52): b.append(gradient(box((0.13, 0.13, 0.8), (x, -0.28, 0.52), STONE_LIGHT, bevel=0.025, taper=0.85), 0.8, 1.05))
    for sgn in (-1, 1):
        d, Q = gable_roof(0.68, 0.54, 0.52, 0.90, 4, 3, sag=0.05, trim=STONE_LIGHT, ridge=GOLD, ends=(0, 1), capr=0.042, cull=lambda v: v.x < -0.12)
        wing = [d, hall(0.56, 0.38, 0.12, 0.92, Q, STONE)]
        if sgn < 0:
            wing += [window((0.285, 0, 0.62), 0, 0.14, 0.22), box((0.05, 0.42, 0.05), (0.275, 0, 0.52), GOLD, bevel=0.012), place(round_shield(0.11, rim=GOLD), FX(0.38, 0, 1.16, -28)), box((0.12, 0.44, 0.12), (0.26, 0, 0.19), STONE_DARK, bevel=0.03)]
        b.append(place(wing, mat((0, sgn * 0.355, 0), yaw=sgn * 90))); b.append(finial((0, sgn * 0.70, 1.50), 0.8))
    b.append(place(door((0, 0, 0), 0.26, 0.40), FX(0.56, -0.07, 0.13)))
    b.append(emblem(crest(1.0, rank=2), L / 2 - .02, ze + H + .20))
    b.append(turret(0.30, 0.12, 1.45, 0.58, (-0.40, 0.30, 0))); b.append(finial((-0.40, 0.30, 2.05), 0.8))
    b.append(finial((-L / 2, 0, ze + H + .1), 1.0))
    b.append(place(banner(1.60, 0.31, 0.60, GOLD), out_to_cam(-0.38, -0.46, 0.12)))
    b.append(place(dummy(0.9), out_to_cam(0.39, -0.47, 0.12)))
    b.append(place(rack(2, 0.18), mat((0.665, 0.215, 0.13), yaw=90)))
    return b, 3

def t4():
    """Grand war hall: two stacked roofs, four wings, gold everywhere, crowned tower."""
    L, W, ze, H = 1.26, 0.82, 0.92, 0.55; b = []
    up = lambda v: abs(v.x) < 0.40 and abs(v.y) < 0.19
    r, P = gable_roof(L, W, H, ze, 4, 7, sag=0.08, trim=CLOTH_WHITE, ridge=GOLD, capr=0.045, cull=up); b += r
    b += [hall(1.10, 0.60, 0.12, 0.96, P, STONE_LIGHT), box((1.18, 0.68, 0.12), (0, 0, 0.19), STONE_DARK, bevel=0.03), box((1.14, 0.64, 0.05), (0, 0, 0.62), GOLD, bevel=0.012)]
    r2, P2 = gable_roof(0.96, 0.54, 0.52, 1.36, 4, 6, sag=0.10, trim=GOLD, ridge=GOLD, capr=0.05); b += r2
    b += [hall(0.80, 0.38, 1.0, 1.40, P2, STONE_LIGHT)]
    for x in (-.53, .53): b.append(gradient(box((0.14, 0.14, 0.8), (x, -0.29, 0.52), STONE_LIGHT, bevel=0.025, taper=0.85), 0.8, 1.05))
    for sgn in (-1, 1):
        d, Q = gable_roof(0.68, 0.56, 0.56, 0.94, 4, 3, sag=0.05, trim=CLOTH_WHITE, ridge=GOLD, ends=(0, 1), capr=0.042, cull=lambda v: v.x < -0.16)
        wing = [d, hall(0.56, 0.40, 0.12, 0.96, Q, STONE_LIGHT)]
        if sgn < 0:
            wing += [window((0.285, 0, 0.62), 0, 0.15, 0.24), box((0.05, 0.44, 0.05), (0.275, 0, 0.52), GOLD, bevel=0.012), place(round_shield(0.12, rim=GOLD), FX(0.38, 0, 1.22, -28)), box((0.12, 0.46, 0.12), (0.26, 0, 0.19), STONE_DARK, bevel=0.03)]
        b.append(place(wing, mat((0, sgn * 0.355, 0), yaw=sgn * 90))); b.append(finial((0, sgn * 0.70, 1.58), 0.9))
    b.append(place(door((0, 0, 0), 0.28, 0.42), FX(0.57, -0.07, 0.13)))
    b.append(emblem(crest(1.1, rank=3), 0.50, 2.08))
    b.append(turret(0.36, 0.12, 1.84, 0.50, (-0.34, 0.32, 0), wall=STONE_LIGHT)); b.append(crown(0.155, (-0.34, 0.32, 2.32)))
    b.append(finial((-0.47, 0, 1.97), 1.0))
    b += [box((0.94, 0.04, 0.05), (0, y, 1.355), GOLD, bevel=0.01) for y in (-.262, .262)]
    for q in ((-0.40, -0.33), (0.38, 0.36)): b += [turret(0.25, 0.12, 1.22, 0.42, (*q, 0), wall=STONE_LIGHT, rows=3, lit=False), finial((*q, 1.68), 0.8)]
    b.append(place(banner(1.60, 0.33, 0.62, GOLD), out_to_cam(-0.50, -0.20, 0.75)))
    b.append(place(dummy(0.9), out_to_cam(0.39, -0.47, 0.12)))
    b.append(place(rack(2, 0.18, GOLD), mat((0.665, 0.215, 0.13), yaw=90)))
    return b, 4

def build(fn):
    RND.seed(7); parts, tier = fn(); place(parts, mat(yaw=YAW)); far = sorted(((max(math.hypot(v.co.x, v.co.y) for v in q.data.vertices), q.name) for q in flat(parts)), reverse=True); print(["%s %.2f" % (n, d) for d, n in far[:6]])
    k = min(1, 0.778 / far[0][0]); place(parts, Matrix.Diagonal((k, k, 1.05 if tier < 3 else 1.0, 1))); print("fit %.3f" % k)
    o = join([parts, plinth(tier)], "Body"); 
    vs = [v.co for v in o.data.vertices]; print("T%d tris=%d top=%.2f radius=%.2f" % (tier, tris(o), max(v.z for v in vs), max(math.hypot(v.x, v.y) for v in vs)))
    print("faction coverage %.0f%%" % (100 * coverage(o))); ao(o, 0.5, 0.45); return o

def coverage(ob):
    """Share of the area seen by the game camera that wears the faction colour."""
    t = BVHTree.FromPolygons([v.co for v in ob.data.vertices], [p.vertices for p in ob.data.polygons]); a = ob.data.color_attributes["Col"].data
    d = Vector((0, math.cos(math.radians(63)), -math.sin(math.radians(63)))); up = Vector((0, -d.z, d.y)); hit = team = 0
    for i in range(-45, 46):
        for j in range(-50, 110):
            q = t.ray_cast(Vector((i * .02, 0, 0)) + up * (j * .02) - d * 9, d)
            if q[2] is not None: hit += 1; team += a[ob.data.polygons[q[2]].loop_start].color[3] > 0.5
    return team / hit

def shot(objs, name, w, h, px, look=(0, 0, 0.6), samples=20, **k):
    """Game-true perspective: renders the full 14-unit tall view and keeps only the central w x h units at px pixels per unit."""
    r = bpy.context.scene.render; S = 14.0; r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = 0.5 - w / S / 2, 0.5 + w / S / 2, 0.5 - h / S / 2, 0.5 + h / S / 2
    return preview(objs, "barracks/" + name, span=S, look=look, size=(int(S * px), int(S * px)), samples=samples, **k)

def shrink(path, tag, px, zoom=1):
    """Resamples a render (px pixels per unit) so that a 1.44-unit footprint is 100 px wide."""
    from PIL import Image
    i = Image.open(path); k = 100 / 1.44 / px; j = i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS)
    j.resize((j.width * zoom, j.height * zoom), Image.NEAREST).save(path.replace(".png", tag + ".png"))

if __name__ == "__main__":
    T = [build(f) for f in (t1, t2, t3, t4)]
    line = lambda team: [(o, team, (i * 1.85 - 2.775, 0)) for i, o in enumerate(T)]
    p = shot(line("blue"), "lineup", 7.5, 3.0, 260, look=(0, 0, 0.95), samples=32); shrink(p, "_100px", 260)
    if "--draft" not in sys.argv:
        out = []
        for j, team in enumerate(("neutral", "blue", "red", "gold", "purple")): out += [(o, team, (i * 1.85 - 2.775, 4.6 - j * 2.3)) for i, o in enumerate(T)]
        p = shot(out, "factions", 7.7, 12.6, 110, look=(0, 0.1, 0.7)); shrink(p, "_100px", 110)
        for i, o in enumerate(T): shot([(o, "blue", (0, 0))], "T%d_close" % (i + 1), 2.0, 2.6, 420, look=(0, 0, 1.0), samples=32)
    if "--noexport" not in sys.argv:
        for i, o in enumerate(T):
            o.name = "Body"; export(o, "Towers/Barracks_T%d" % (i + 1)); o.name = "done%d" % i
