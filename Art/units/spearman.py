"""Spearman: disciplined line soldier from the Barracks. Usage: kfrun spearman.py [side] [game] [beauty] [small] [pair]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import *
reset()

rig = Rig(Build(shoulder=0.138, chest_w=0.120, arm_r=0.040), Gait(lean=13, twist_chest=8, twist_hips=9, roll=3, sway=0.007)); B = rig.B; H = B.head
CREAM = "FFF6DC"
SPEAR_X = 0.150                 # the shaft runs parallel to the direction of travel at this offset
BUTT, TIP = -0.40, 0.410        # spear ends, measured from the fist


def helmet():
    """Tall conical helm: steel cone, faction brow band and lower tier, four gold ribs and a long nasal."""
    r = H * 1.13; z = H * 1.30; prof = [(r, z), (r * 0.80, z + 0.076), (r * 0.52, z + 0.122), (r * 0.18, z + 0.168), (0, z + 0.182)]
    cone = gradient(lathe(prof, col="E2E8F2", sides=12), 0.84, 1.05)
    paint_where(cone, lambda c, n: c.z < z + 0.07, TEAM)
    band = lathe([(r * 1.10, z - 0.020), (r * 1.13, z + 0.008), (r * 0.96, z + 0.034)], col=TEAM, sides=12)
    V, F = [], []
    for k in range(4):
        a = math.pi / 2 * k; o = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-o.y, o.x, 0)); b = len(V)
        for q, h in prof[:-1]:
            w = 0.0105 if q > 0.04 else 0.008; V += [o * (q - 0.004) - s * w, o * (q + 0.013) - s * w * 0.6, o * (q + 0.013) + s * w * 0.6, o * (q - 0.004) + s * w]
            for i in range(-4, 0): V[i].z = h
        for j in range(3):
            for i in range(3): F.append((b + j * 4 + i, b + j * 4 + i + 1, b + j * 4 + i + 5, b + j * 4 + i + 4))
    ribs = mesh(V, F, GOLD)
    nasal = box((0.030, 0.020, 0.082), (0, r * 1.03, z - 0.046), GOLD, bevel=0)
    return [cone, band, ribs, nasal, lathe([(0.012, z + 0.154), (0.024, z + 0.174), (0, z + 0.204)], col=GOLD, sides=6)]


def coif():
    """Faction hood framing the face under the helm."""
    r = H * 1.13; return gradient(arc_shell([(r * 0.74, 0.000), (r * 1.02, H * 0.42), (r * 1.02, H * 1.34)], 138, 402, 7, 0.020, TEAM_DARK), 0.84, 1.08)


def mantle():
    """Faction collar lying on the shoulders under the coif."""
    h = B.torso; return squash(gradient(lathe([(0.108, h * 0.80), (0.104, h * 0.87), (0.070, h * 1.06)], col=TEAM_DARK, sides=10), 0.86, 1.08), 1, 0.90)


def cloth(nu, nv, col, low=0.88, high=1.03):
    """Two-sided sheet in the (u -1..1, side +-0.5, -v) space of body.cape_deform."""
    V, F = [], []; idx = lambda i, j, s: (i * (nv + 1) + j) * 2 + s
    for i in range(nu + 1):
        for j in range(nv + 1): V += [(-1 + 2 * i / nu, s - 0.5, -j / nv) for s in (0, 1)]
    for i in range(nu):
        for j in range(nv): F += [(idx(i, j, s), idx(i + 1, j, s), idx(i + 1, j + 1, s), idx(i, j + 1, s)) for s in (0, 1)]
        F += [(idx(i, j, 0), idx(i + 1, j, 0), idx(i + 1, j, 1), idx(i, j, 1)) for j in (0, nv)]
    for j in range(nv): F += [(idx(i, j, 0), idx(i, j + 1, 0), idx(i, j + 1, 1), idx(i, j, 1)) for i in (0, nu)]
    return gradient(mesh(V, F, col), low, high)


def tail():
    """Back panel of the tabard, streaming from the belt."""
    o = cloth(2, 4, CAPE); hang = cape_deform(B, 0.084, 0.130, 0.215, curl=0.030)
    for v in o.data.vertices:
        if abs(v.co.z + 0.75) < 0.01: v.co.z = -0.88          # narrow hem
    o.data.update(); paint_where(o, lambda c, n: c.z < -0.885, GOLD)
    def f(co, pose):
        out = hang(co, pose); out[:, 1] -= B.chest_w * 0.70; out[:, 2] += 0.030
        inv = pose.bones["pelvis"].inverted(); d = np.array((0, -0.55, 0.835)); free = np.clip(-co[:, 2] * 4, 0, 1)
        for s, _ in SIDES:          # a heel kicked up behind lifts the cloth instead of cutting through it
            foot = inv @ pose.bones["foot." + s]; a = np.array(foot @ Vector((0, 0.10, -0.045))); e = np.array(inv @ pose.bones["shin." + s].translation) - a
            for a, e in ((a, np.array(foot @ Vector((0, -0.04, -0.045))) - a), (np.array(foot.translation), e)):
                t = np.clip((out - a) @ e / (e @ e), 0, 1); v = out - a - t[:, None] * e; along = v @ d; disc = along ** 2 - (v * v).sum(1) + 0.092 ** 2
                out += (np.where(disc > 0, np.maximum(0, np.sqrt(np.maximum(disc, 0)) - along), 0) * free)[:, None] * d
        return out
    return o, f


def spear():
    wood = tube([(0, 0, BUTT), (0, 0, 0.21)], 0.0165, WOOD_LIGHT, 5)
    socket = lathe([(0.020, 0.185), (0.030, 0.200), (0.022, 0.245)], col=GOLD, sides=6)
    butt = lathe([(0.010, BUTT - 0.03), (0.024, BUTT), (0.020, BUTT + 0.045)], col=METAL, sides=5)
    st = [(0.215, 0.020, 0.016), (0.262, 0.057, 0.018), (0.300, 0.055, 0.016), (TIP, 0.003, 0.003)]; V, F = [], []
    for z, w, t in st: V += [(-w, 0, z), (0, -t, z), (w, 0, z), (0, t, z)]
    for i in range(3):
        for j in range(4): F.append((i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j))
    leaf = mesh(V, F + [(0, 1, 2, 3), (12, 13, 14, 15)], "FFFFFF", False); paint_where(leaf, lambda c, n: c.x * n.y > 0, "C6D2E8")
    return [wood, socket, butt, leaf]


def pennant():
    """Swallow-tailed pennant hoisted along the shaft behind the blade; it streams back and outward."""
    def f(co, pose):
        v, side, u = (co[:, 0] + 1) / 2, co[:, 1], -co[:, 2]; ph = TAU * pose.phase; run = pose.kind == "run"
        fly = u * (1 - 0.36 * (u > 0.99) * (np.abs(v - 0.5) < 0.1)); a = math.radians(24)
        out = np.zeros_like(co); wave = (0.017 if run else 0.008) * u * np.sin(2 * ph - 4.2 * u + v) + side * 0.014
        off = 0.012 + fly * 0.060 * (1 - 0.18 * v)
        out[:, 0] = -off * math.cos(a) + wave * math.sin(a); out[:, 1] = -off * math.sin(a) + wave * math.cos(a)
        out[:, 2] = 0.182 - 0.085 * v - fly * 0.125; return out
    return cloth(2, 3, TEAM, 0.90, 1.0), f


def shield():
    """Kite shield, front +Y: ridged faction face, pale rim and stripe, gold boss. The point is at -Z."""
    outer = [(0, 0.150), (0.062, 0.138), (0.104, 0.092), (0.110, 0.030), (0.088, -0.070), (0.050, -0.165), (0, -0.250)]
    inner = [(0, 0.133), (0.054, 0.122), (0.089, 0.083), (0.094, 0.027), (0.074, -0.066), (0.039, -0.153), (0, -0.216)]
    bow = lambda x: -2.6 * x * x; V, F, C = [], [], []; n = len(outer); at = 0.070
    def v(x, y, z): V.append((x, y + at, z)); return len(V) - 1
    ridge = [v(0, 0.020, z) for _, z in inner]
    for k in (1, -1):
        O = [v(k * x, bow(x), z) for x, z in outer]; I = [v(k * x, bow(x) + 0.013, z) for x, z in inner]; R = [v(k * x, bow(x) - 0.022, z) for x, z in outer]
        S = [v(k * min(0.0135, x), 0.018, z) for x, z in inner]; M = [v(0, -0.022, z) for _, z in outer]
        for j in range(n - 1):
            for q, c in (((O[j], O[j + 1], I[j + 1], I[j]), METAL_LIGHT), ((R[j], R[j + 1], O[j + 1], O[j]), METAL_LIGHT), ((I[j], I[j + 1], S[j + 1], S[j]), TEAM), ((S[j], S[j + 1], ridge[j + 1], ridge[j]), CREAM), ((R[j], R[j + 1], M[j + 1], M[j]), WOOD)): F.append(q); C.append(c)
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in V]; layer = bm.faces.layers.int.new("c")
    for i, q in enumerate(F): bm.faces.new([vs[j] for j in q])[layer] = i
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.faces.ensure_lookup_table()
    cols = [C[f[layer]] for f in bm.faces]; o = kf._object(bm, "kite", TEAM, (0, 0, 0), (0, 0, 0), 0, 0, False)
    a = o.data.color_attributes["Col"]
    for p, c in zip(o.data.polygons, cols):
        c, m = c if isinstance(c, tuple) else (c, 0.0)
        for i in p.loop_indices: a.data[i].color_srgb = (*rgb(c), m)
    return [gradient(o, 0.90, 1.04), lathe([(0.042, 0.0), (0.032, 0.026), (0, 0.038)], (0, at + 0.010, 0.030), GOLD, 7, (-90, 0, 0))]


def spear_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.060, 0.120, -0.090), pole=(0.5, -1, -0.5), aim=(0.03, 0.03, 1), face=(0.2, 1, 0))
    if kind == "fall": return Arm(hand=(0.15, 0.03, 0.12), pole=(0.3, -1, -0.5), aim=(0.55, 0.30, 0.85), face=(0, -1, 0.3))
    return Arm(pole=(0.05, -1, -0.8), aim=(0, 1, 0.09 + 0.025 * math.sin(2 * TAU * phase - 0.6)), face=(0, 0, 1))


def shield_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.02, 0.150, -0.085), aim=(0.0, -0.22, 1), face=(0.30, 1, 0.25))
    if kind == "fall": return Arm(hand=(0.17, 0.06, 0.06), pole=(0.2, -1, -0.6), aim=(-0.4, 0.2, 1), face=(0.7, 0.7, 0.4))
    s = math.cos(TAU * (phase - 0.05)); return Arm(pole=(-0.4, -0.5, -1), aim=(-0.22, 0.88, 0.32), face=(0.62, 0.10 + 0.05 * s, 0.74))


def steady(p):
    """Drill: in the run both fists follow root-space tracks, so the spear never sweeps sideways into the next file."""
    if p.kind != "run": return
    p.spine = (p.spine[0], p.spine[1] - 4, p.spine[2])      # shield shoulder dropped behind the shield
    c = math.cos(TAU * (p.phase - 0.05)); bob = (p.hip.z - B.hip_z) * 0.8
    p.arms["R"].hand = rig.world_hand(p, "R", (SPEAR_X, 0.032 - 0.018 * c, 0.565 + bob))
    p.arms["L"].hand = rig.world_hand(p, "L", (-0.107, 0.142 + 0.018 * c, 0.478 + bob))


rig.arm.update(R=spear_arm, L=shield_arm); rig.hook = steady
B.leg_r = 0.048; rig.legs(); B.leg_r = 0.056      # slim legs under a roomy skirt: no knee ever pokes through
rig.skirt(length=0.112, flare=0.154, belt=TEAM_DARK); rig.torso(collar=None); rig.arms(cuff=TEAM, trim=GOLD); rig.head(brows=False)
rig.add("head", helmet()); rig.add("head", coif()); rig.add("chest", mantle()); rig.add("pelvis", *tail())
def slide(co, pose): return co + np.array((0, 0, {"idle": 0.03}.get(pose.kind, 0.0)))    # grip lower on the shaft at ease
rig.add("hand.R", spear(), slide)          # parts must be added in the order they are created
flag_mesh, flag_wave = pennant()
rig.add("hand.R", flag_mesh, lambda co, pose: slide(flag_wave(co, pose), pose)); rig.add("hand.L", shield())

frames = rig.build("Spearman")
ext = [(min(v.co.x for v in f.data.vertices), max(v.co.x for v in f.data.vertices), min(v.co.y for v in f.data.vertices), max(v.co.y for v in f.data.vertices), max(v.co.z for v in f.data.vertices)) for f in frames]
run = ext[:FRAMES]; print("RUN x %.3f..%.3f  y %.3f..%.3f  top %.3f" % (min(e[0] for e in run), max(e[1] for e in run), min(e[2] for e in run), max(e[3] for e in run), max(e[4] for e in run)), " IDLE", ["%.3f" % q for q in ext[16]], " FALL", ["%.3f" % q for q in ext[17]])


def coverage(ob):
    """Share of the visible pixels that carry faction colour at the game angle, seen from eight headings."""
    me = ob.data; tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); a = me.color_attributes["Col"].data
    mask = [sum(a[i].color_srgb[3] for i in p.loop_indices) / p.loop_total for p in me.polygons]; hit = []
    for k in range(8):
        w, e = TAU * k / 8, math.radians(63); out = Vector((math.sin(w) * math.cos(e), -math.cos(w) * math.cos(e), math.sin(e))); q = (-out).to_track_quat("-Z", "Y")
        for i in range(60):
            for j in range(60):
                h = tree.ray_cast(Vector((0, 0, 0.4)) + out * 3 + q @ Vector(((i - 30) * 0.02, (j - 30) * 0.02, 0)), -out)
                if h[2] is not None: hit.append(mask[h[2]])
    return sum(hit) / len(hit)


for lo in (1, -1): print("WIDEST", sorted(((round(max(lo * v.co.x for v in f.data.vertices), 3), f.name) for f in frames[:FRAMES]), reverse=True)[:3], [tuple(round(q, 2) for q in max(f.data.vertices, key=lambda v: lo * v.co.x).co) for f in frames[:9:4]])
print("FACTION SHARE %.0f%%" % (100 * sum(coverage(frames[i]) for i in (0, 4, 8, 12)) / 4))


def pair():
    """Side by side with the exported swordsman, at the game angle and up close."""
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(MODELS, "Units/Swordsman.fbx"), colors_type="SRGB")
    sw = {o.name.split(".")[0]: o for o in set(bpy.data.objects) - before if o.type == "MESH"}; both = []
    for o in sw.values(): m = o.matrix_world.copy(); o.parent = None; o.matrix_world = Matrix.Identity(4); transform(o, m)
    print("FACTION SHARE swordsman %.0f%%" % (100 * coverage(sw["Run_04"])))
    for i, (a, t) in enumerate(((0, "blue"), (180, "red"), (-90, "gold"), (90, "neutral"))):
        x = -2.1 + 1.4 * i; both += [(turned(sw["Run_%02d" % (3 * i)], a), t, (x, 0.55)), (turned(frames[3 * i], a), t, (x, -0.55))]
    preview(both, "spearman/pair_game", span=2.5, look=(0, 0, 0.3), size=(1800, 800), samples=32)
    preview([(turned(sw["Run_13"], 205), "blue", (-0.45, 0)), (turned(frames[13], 205), "blue", (0.45, 0))], "spearman/pair", span=1.25, look=(0, 0, 0.42), size=(1500, 900), pitch=25, samples=48)


if "none" not in sys.argv:
    review(frames, "spearman", only=sys.argv[1:] or None)
    if len(sys.argv) < 2 or "pair" in sys.argv: pair()
