"""Mage: battle mage in a huge bent hat, streaming robe and glowing staff. Usage: kfrun mage.py [none] [side] [game] [beauty] [small] [versus]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import *
reset()

BUILD = Build(shoulder=0.130, chest_w=0.114, shoulder_z=0.150, arm_r=0.040)
GAIT = Gait(stance=0.35, reach=0.120, travel=0.29, lift=0.170, knee=0.150, bob=0.019, lean=15, twist_chest=11, twist_hips=9)
rig = Rig(BUILD, GAIT); B = rig.B; H = B.head
WHITE_HAIR, ROBE_LEN, SEG = "FFFDF6", 0.215, 15
CRYSTAL_Z = 0.340
BRIM = ("D6D2E4", 1.0)

def bead(r, at, col): return lathe([(0, -r), (r * 0.9, -r * 0.35), (r * 0.9, r * 0.45), (0, r)], at, col, 5)


def loft(path, col, sides, tip=True):
    """Closed skin round [(centre, radius)], rings square to the path. Ends in a point if tip."""
    P = [Vector(p) for p, _ in path]; V, F = [], []; n = len(path)
    for i, (p, r) in enumerate(path):
        if tip and i == n - 1: V.append(tuple(P[i])); break
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() if i else Vector((0, 0, 1))
        x = (Vector((1, 0, 0)) - d * d.x).normalized(); y = d.cross(x)
        V += [tuple(P[i] + x * r * math.cos(TAU * k / sides) + y * r * math.sin(TAU * k / sides)) for k in range(sides)]
    rows = n - 1 if tip else n
    F = [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for i in range(rows - 1) for k in range(sides)]
    if tip: F += [((rows - 1) * sides + k, (rows - 1) * sides + (k + 1) % sides, len(V) - 1) for k in range(sides)]
    else: F.append(tuple((n - 1) * sides + k for k in range(sides)))
    return mesh(V, F + [tuple(reversed(range(sides)))], col)


# ---- hat ----

HAT = Matrix.Translation((0, -0.008, H * 1.34)) @ Euler((math.radians(9), math.radians(-4), 0)).to_matrix().to_4x4()

def hat():
    r = 0.200
    brim = lathe([(0.100, -0.012), (r * 0.985, -0.020), (r, -0.006), (r * 0.93, 0.004), (0.112, 0.016)], col=BRIM, sides=14)
    paint_where(brim, lambda c, n: Vector((c.x, c.y)).length > r * 0.90, GOLD)
    paint_where(brim, lambda c, n: n.z < -0.5, TEAM_DARK)
    for v in brim.data.vertices:                                   # a lively wave: sides curl up, front and back dip
        q = v.co.xy.length / r; v.co.z += 0.020 * q ** 2 * -math.cos(2 * math.atan2(v.co.y, v.co.x)) * -1
    cone = loft([((0, 0, 0.0), 0.120), ((0, -0.004, 0.048), 0.107), ((-0.006, -0.014, 0.104), 0.083), ((-0.026, -0.044, 0.150), 0.063),
                 ((-0.062, -0.090, 0.170), 0.046), ((-0.100, -0.140, 0.156), 0.029), ((-0.126, -0.178, 0.122), 0.0)], TEAM, 10)
    gradient(cone, 0.80, 1.06, 0.03, 0.15)
    band = lathe([(0.126, 0.006), (0.123, 0.046), (0.098, 0.051)], col=GOLD, sides=10)
    buckle = box((0.052, 0.020, 0.050), (0, 0.120, 0.028), GOLD_LIGHT, bevel=0)
    bell = bead(0.027, (-0.128, -0.182, 0.114), GOLD)
    for o in (brim, cone, band, buckle, bell): transform(o, HAT)
    return brim, cone, [band, buckle], bell

TIP = np.array(HAT @ Vector((-0.128, -0.182, 0.114)))

def brim_deform(co, pose):
    """The front and back of the brim flap a little."""
    out = co.copy(); q = np.clip(np.hypot(co[:, 0], co[:, 1]) / 0.2, 0, 1) ** 2
    if pose.kind == "run": out[:, 2] += 0.009 * q * np.clip(co[:, 1] / 0.1, -1, 1) * math.sin(2 * TAU * pose.phase - 1.2)
    return out

def cone_deform(co, pose):
    """The bent tip trails the bob: the further from the band, the later and the wider it swings."""
    out = co.copy(); ph = TAU * pose.phase; back = np.maximum(0, -co[:, 1] - 0.03); far = np.maximum(0, co[:, 2] - H * 1.34 - 0.075) * np.clip(1 - back * 5, 0, 1) + back * 1.5
    far *= np.clip((co[:, 2] - H * 1.34 - 0.042) / 0.030, 0, 1)          # stays put inside the band
    if pose.kind == "run":
        out[:, 2] += far * 0.17 * np.sin(2 * ph - 1.9 - 5 * back); out[:, 1] -= far * (0.06 + 0.10 * math.sin(2 * ph - 1.0)); out[:, 0] += far * 0.17 * math.sin(ph - 1.2)
    elif pose.kind == "fall": out[:, 1] += far * 0.55; out[:, 2] += far * 0.30
    return out

def bell_deform(co, pose): return co + cone_deform(TIP[None], pose)[0] - TIP


# ---- beard: built straight down from the chin in head space, then curved ----

def beard():
    rows = [(0.000, 0.088, 0.020), (0.055, 0.080, 0.036), (0.115, 0.062, 0.036), (0.175, 0.036, 0.026)]; V, F = [], []
    for z, w, t in rows: V += [(-w, -0.020, -z), (-w * 0.55, t * 0.8, -z), (0, t * 1.25, -z), (w * 0.55, t * 0.8, -z), (w, -0.020, -z)]
    V.append((0, 0, -0.232)); n = len(rows)
    F = [(i * 5 + j, i * 5 + 5 + j, i * 5 + 6 + j, i * 5 + 1 + j) for i in range(n - 1) for j in range(4)]
    F += [((n - 1) * 5 + j, len(V) - 1, (n - 1) * 5 + 1 + j) for j in range(4)] + [tuple(range(5))]
    F += [(i * 5, i * 5 + 4, i * 5 + 9, i * 5 + 5) for i in range(n - 1)] + [((n - 1) * 5, (n - 1) * 5 + 4, len(V) - 1)]
    return gradient(mesh(V, F, WHITE_HAIR), 0.90, 1.0)

def beard_deform(co, pose):
    out = co.copy(); v = -co[:, 2] / 0.232; ph = TAU * pose.phase
    y, x, up = 0.030, 0.0, 0.0
    if pose.kind == "run":
        y = 0.030 + 0.030 * np.sin(2 * ph - 1.1 - 1.8 * v); x = -0.045 * v + 0.040 * np.sin(ph - 0.9 - 1.2 * v); up = 0.045 + 0.030 * math.sin(2 * ph - 1.6)
    elif pose.kind == "fall": y, x, up = 0.16, 0.05, 0.12
    out[:, 1] += H * 0.86 + y * v; out[:, 0] += x * v; out[:, 2] += H * 0.52 + up * v ** 1.5
    return out


# ---- robe ----

def robe():
    """Unit tube (heading, depth); robe_deform gives it its real shape in root space."""
    o = lathe([(0.80, -0.97), (1, -1), (1, -0.90), (1, -0.68), (1, -0.45), (1, -0.22), (1, 0)], col=TEAM, sides=SEG); gradient(o, 0.86, 1.04)
    paint_where(o, lambda c, n: int((math.atan2(c.y, c.x) / TAU + 1) * SEG) % 3 == 0, ("CBC6DC", 1.0))      # pleats
    paint_where(o, lambda c, n: c.z < -0.90, GOLD); paint_where(o, lambda c, n: n.z < -0.6, TEAM_DARK); return o

def robe_deform(co, pose):
    """Hangs from the waist, streams back, and drapes over whatever part of the legs is above it."""
    a = np.arctan2(co[:, 1], co[:, 0]); inner = np.hypot(co[:, 0], co[:, 1]) < 0.9; d = -co[:, 2]; u = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    ph = TAU * pose.phase; pel = pose.bones["pelvis"]; W = np.array(pel @ Vector((0, 0, 0.055))); R = np.array(pel.to_3x3()); run = pose.kind == "run"
    rear = np.clip(-u[:, 1] * 0.8 + 0.2, 0, 1); r = 0.088 + 0.080 * d ** 0.8 + 0.010 * d * np.cos(a * 5 + 0.4)
    ring = (u * (1, 0.88, 1)) * r[:, None]; flatten = (1 - d)[:, None]; p = W + (ring @ R.T) * flatten + ring * (1 - flatten)
    p[:, 2] -= d * ROBE_LEN
    if run:
        flow = d ** 1.35 * (0.016 + 0.080 * rear); wave = np.sin(2 * ph - 2.6 * d - 0.9 + 0.8 * u[:, 0])
        p[:, 1] -= flow * (1 + 0.24 * wave); p[:, 2] += d ** 2 * rear * (0.068 + 0.026 * wave); p[:, 0] += 0.013 * d * np.sin(ph - 1.5 * d - 0.5)
    elif pose.kind == "fall":
        p[:, 1] += d ** 1.3 * 0.060; p[:, 2] += d ** 2 * np.clip(u[:, 1], 0, 1) * 0.15
    S = []
    for s, _ in SIDES:
        h, k, e = (np.array(pose.bones[n + s].translation) for n in ("thigh.", "shin.", "foot."))
        S += [(h + (k - h) * t, B.leg_r * 1.05) for t in (0.4, 0.7, 1.0)] + [(k + (e - k) * t, B.leg_r * 1.22) for t in (0.25, 0.5, 0.75)] + [(e, 0.055), (np.array(pose.bones["foot." + s] @ Vector((0, -0.020, -B.ankle))), 0.040)]
    grow = np.zeros(len(p)); cur = ((p - W) * u).sum(1)
    for c, rad in S:
        w = np.clip((c[2] - p[:, 2] + 0.085) / 0.06, 0, 1); need = (c - W)[:2] @ u[:, :2].T + rad + (0.020 if run else 0.036)
        grow = np.maximum(grow, (need - cur) * w * np.clip(d * 5, 0, 1))
    p += u * grow[:, None]; p[inner] -= u[inner] * 0.030; p[:, 2] = np.maximum(p[:, 2], 0.012)
    return p


# ---- sleeves ----

def sleeve():
    L = B.fore; o = lathe([(0.030, -L * 0.66), (0.067, -L * 0.90), (0.064, -L * 0.62), (0.045, 0), (0.028, 0.034)], col=TEAM, sides=7)
    gradient(o, 0.92, 1.05); paint_where(o, lambda c, n: c.z < -L * 0.71 and n.z > -0.5, GOLD); paint_where(o, lambda c, n: n.z < -0.5, TEAM_DARK); return o

def sleeve_deform(bone):
    def f(co, pose):
        """The hanging side of the cuff drops and streams back."""
        out = co.copy(); inv = np.array(pose.bones[bone].to_3x3().inverted()); ph = TAU * pose.phase + (0 if bone[-1] == "R" else math.pi)
        pull = np.array((0, -0.62 - 0.22 * math.sin(2 * ph - 0.8), -0.70 + 0.26 * math.sin(2 * ph - 1.5))) if pose.kind == "run" else np.array((0, -0.10, -1.0)) if pose.kind == "idle" else np.array((0, 0.85, 0.15))
        g = inv @ (pull / np.linalg.norm(pull)); g[2] = np.clip(g[2], -0.25, 0.7); w = np.clip(-co[:, 2] / B.fore, 0, 1) ** 1.4; side = np.clip((co[:, :2] @ g[:2]) / 0.066, 0, 1)
        return out + (w * side)[:, None] * g * 0.075
    return f


# ---- staff, book, belt ----

def staff():
    zc = CRYSTAL_Z; dark = "8A5A34"
    shaft = loft([((0.008, 0, -0.335), 0.015), ((-0.012, 0.006, -0.19), 0.017), ((0.010, -0.004, -0.06), 0.017), ((0, 0, 0.05), 0.018), ((-0.013, 0.004, 0.15), 0.019), ((0.004, 0, zc - 0.100), 0.032), ((0.002, 0, zc - 0.074), 0.024)], dark, 5, False)
    paint_where(shaft, lambda c, n: c.z > zc - 0.125, WOOD_LIGHT); collar = lathe([(0.026, 0.085), (0.032, 0.098), (0.026, 0.112)], col=GOLD, sides=5)
    claws = [loft([((0.016 * c, 0.016 * s, zc - 0.092), 0.017), ((0.067 * c, 0.067 * s, zc - 0.022), 0.015), ((0.054 * c, 0.054 * s, zc + 0.050), 0.0)], dark, 4)
             for c, s in ((math.cos(a), math.sin(a)) for a in (0.5, 0.5 + TAU / 3, 0.5 + 2 * TAU / 3))]
    gem = lathe([(0, zc - 0.075), (0.055, zc - 0.012), (0.051, zc + 0.030), (0, zc + 0.104)], col="52DCF6", sides=6, glow=0.6, smooth=False)
    paint_where(gem, lambda c, n: n.x + n.z * 0.8 > 0.6, MAGIC, glow=0.7)
    return [shaft, collar], claws, gem

def book():
    m = Matrix.Translation((-0.142, -0.018, -0.030)) @ Euler((math.radians(8), math.radians(14), math.radians(6))).to_matrix().to_4x4()
    parts = [box((0.040, 0.078, 0.098), (0, 0, 0), "FFF3D2", bevel=0)] + [box((0.012, 0.094, 0.112), (s * 0.023, 0, 0), "8E3F2B", bevel=0) for s in (1, -1)]
    parts += [box((0.056, 0.014, 0.112), (0, 0.046, 0), "8E3F2B", bevel=0), box((0.010, 0.040, 0.044), (-0.030, 0, 0), GOLD, (45, 0, 0), bevel=0)]
    return [transform(o, m) for o in parts]

def belt():
    q = 0.100; o = squash(lathe([(q * 1.04, 0.020), (q * 1.08, 0.062), (q * 0.9, 0.074)], col=LEATHER, sides=10), 1, 0.9)
    return [o, box((0.054, 0.024, 0.050), (0, q * 0.97, 0.042), GOLD, bevel=0)]


# ---- acting ----

def staff_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.060, 0.125, -0.158), aim=(0.05, 0.02, 1), face=(0, 1, 0))
    if kind == "fall": return Arm(hand=(0.15, 0.03, 0.10), pole=(0.3, -1, -0.5), aim=(0.42, -0.20, 0.9), face=(0, 1, 0))
    s = -math.cos(TAU * (phase - 0.06)); b = math.cos(2 * TAU * (phase - 0.17))
    return Arm(hand=(0.042, 0.118 + 0.032 * s, -0.082 + 0.014 * s), pole=(0.7, -1, -0.4), aim=(0.03, 0.42 + 0.06 * s + 0.03 * b, 1), face=(0, 1, 0))

def free_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.030, 0.135, -0.095), pole=(0.7, -0.8, -0.5), aim=(-0.6, 0.6, 0.6), face=(0, 0.4, 1))
    if kind == "fall": return Arm(hand=(0.16, 0.07, 0.07), pole=(0.2, -1, -0.6), aim=(0.7, 0.2, 0.8))
    return swing_arm(B, phase, 36, 0, 78, 0.13, "L")


rig.arm.update(R=staff_arm, L=free_arm)

def soften_fall(p):
    if p.kind == "fall": p.feet["R"] = (Vector((B.hip_w + 0.070, 0.215, 0.185)), 38, -20)
rig.hook = soften_fall

rig.legs(); rig._parts = [q for q in rig._parts if not q[1].startswith("thigh")]      # thighs never leave the robe
rig.torso(collar=None); rig.head(brows=False)
rig.add("root", robe(), robe_deform); rig.add("pelvis", [belt(), book()])
for s, k in SIDES:
    rig.add("upper." + s, gradient(limb(0.050, 0.036, B.upper, TEAM, 5), 0.9, 1.05)); rig.add("fore." + s, sleeve(), sleeve_deform("fore." + s))
    h = B.hand * 0.92; rig.add("hand." + s, lathe([(h * 0.62, -h * 0.95), (h * 1.12, -h * 0.35), (h * 1.12, h * 0.45), (h * 0.62, h * 0.95)], col=SKIN, sides=5))
brim, cone, band, bell = hat()          # join() keeps creation order, so add parts in the order they were made
rig.add("head", brim, brim_deform); rig.add("head", cone, cone_deform); rig.add("head", band); rig.add("head", bell, bell_deform); rig.add("head", beard(), beard_deform, ao=0.45)
rig.add("head", arc_shell([(H * 1.02, H * 0.30), (H * 1.14, H * 1.04)], 165, 375, 4, 0.02, WHITE_HAIR), ao=0.6)
for k in (1, -1): rig.add("head", box((0.066, 0.030, 0.026), (k * 0.032, H * 1.02, H * 0.52), WHITE_HAIR, (0, k * 20, -k * 18), bevel=0), ao=0.3)
wood, claws, gem = staff(); rig.add("hand.R", wood); rig.add("hand.R", claws, ao=0.25); rig.add("hand.R", gem, ao=0.0)

frames = rig.build("Mage")

def stats():
    xs = [v.co.x for f in frames[:16] for v in f.data.vertices]; print("WIDTH run %.3f..%.3f = %.3f" % (min(xs), max(xs), max(xs) - min(xs)))
    for f in frames[:16:5] + frames[-2:]:
        x = [v.co.x for v in f.data.vertices]; print("  %s width %.3f top %.3f" % (f.name, max(x) - min(x), max(v.co.z for v in f.data.vertices)))
    for a in (0, 180):
        n0 = Vector((0, -math.cos(math.radians(63)), math.sin(math.radians(63)))); me = turned(frames[4], a).data; col = me.color_attributes["Col"].data
        tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); hit = mask = 0
        X = Vector((1, 0, 0)); U = n0.cross(X)
        for i in range(-60, 61):
            for j in range(-60, 61):
                h = tree.ray_cast(Vector((0, 0, 0.45)) + X * i * 0.01 + U * j * 0.01 + n0 * 3, -n0)
                if h[2] is not None: hit += 1; mask += col[me.polygons[h[2]].loop_start].color_srgb[3]
        print("FACTION SHARE seen in game, heading %d: %.0f%%" % (a, 100 * mask / hit))
stats()
for o in list(bpy.context.scene.objects):
    if o not in frames: bpy.data.objects.remove(o, do_unlink=True)

args = sys.argv[1:]
if "none" not in args:
    review(frames, "mage_unit", only=[a for a in args if a != "versus"] or (None if not args else []))
    if not args or "versus" in args:
        path = os.path.join(MODELS, "Units/Swordsman.fbx"); before = set(bpy.context.scene.objects); bpy.ops.import_scene.fbx(filepath=path, colors_type="SRGB")
        sw = {o.name.split(".")[0]: o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"}
        pick = {}
        for o in bpy.context.scene.objects:
            if o not in before and o.type == "MESH": pick[o.data.name.split(".")[0]] = o; o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix.Identity(4)
        s = pick["Run_05"]; print("SWORDSMAN", tuple(round(d, 2) for d in s.dimensions), [l.name for l in s.data.color_attributes], [l.name for l in s.data.uv_layers])
        row = [(turned(s, 200), "blue", (-1.12, 0)), (turned(frames[5], 200), "blue", (-0.38, 0)), (turned(s, 20), "red", (0.42, 0)), (turned(frames[5], 20), "red", (1.08, 0))]
        preview(row, "mage_unit/versus", span=1.4, look=(0, 0, 0.42), size=(1700, 780), pitch=25, samples=48)
        preview(row, "mage_unit/versus_game", span=1.5, look=(0, 0, 0.35), size=(1700, 860), pitch=63, samples=48)
