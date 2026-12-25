"""Knight: the Fortress elite, worth two soldiers. Usage: kfrun knight.py [side] [game] [beauty] [small] [versus] [none]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import *
from body import _rot
from dataclasses import replace
reset()

B = Build(thigh=0.140, shin=0.135, ankle=0.080, hip_w=0.082, hip_z=0.318, torso=0.232, chest_w=0.166, depth=0.82, shoulder=0.142,
          shoulder_z=0.170, upper=0.120, fore=0.112, hand=0.050, arm_r=0.050, leg_r=0.060, head=0.122, foot=1.26)
G = Gait(stance=0.46, reach=0.135, travel=0.365, lift=0.190, knee=0.188, bob=0.0, sway=0.009, lean=12, twist_hips=10, twist_chest=17, roll=9)
rig = Rig(B, G)
STEEL, STEEL_LOW = "DCE3EF", "AEB8CC"


def stomp(p):
    """Weight: the body crashes down right after each contact, then is pushed up slowly; helm and shoulders follow late."""
    if p.kind == "fall": p.feet["R"] = (Vector((B.hip_w + 0.055, 0.190, 0.185)), 38, -16)
    if p.kind != "run": return
    u = p.phase * 2 % 1.0
    drop = lambda u: spline(u % 1.0, [(0, 0.35), (0.20, -1.0), (0.45, -0.35), (0.80, 1.0), (1, 0.35)], -6.5, -6.5)
    p.hip.z += 0.030 * drop(u); late = drop(u - 0.10)
    p.spine = (p.spine[0] + 3.5 * late, p.spine[1] * 1.5, p.spine[2]); p.head = (p.head[0] + 4.5 * drop(u - 0.14), p.head[1], p.head[2])
    p.cape = (44, 17, 0.018)
    ch = _rot(p.spine); waist = p.hip + _rot(p.pelvis) @ Vector((0, 0, 0.028))          # keep mace and shield on their own sides
    for s, k, x in (("R", 1, 0.167), ("L", -1, 0.122)):
        h = p.arms[s].hand; q = waist + ch @ Vector((k * (B.shoulder + h[0]), h[1], B.shoulder_z + h[2]))
        q.x = p.hip.x + k * x; p.arms[s].hand = rig.world_hand(p, s, q)

rig.hook = stomp


def jolt(co, pose):
    """Loose plates hop when the foot lands."""
    out = co.copy()
    if pose.kind == "run": out[:, 2] += 0.008 * math.cos(2 * TAU * (pose.phase - 0.03))
    return out


# ---- armour ----

def helm():
    """Closed great helm: flat-topped bucket with a keel, a dark visor slit under a heavy gold brow, and a gold nose bar."""
    R = B.head
    body = gradient(lathe([(R * 0.84, -0.012), (R * 1.05, 0.118), (R * 1.08, 0.168), (R * 0.98, 0.250), (R * 0.74, 0.282), (0, 0.292)], col=STEEL, sides=12), 0.80, 1.06)
    body.data.set_sharp_from_angle(angle=math.radians(32))
    paint_where(body, lambda c, n: 0.118 < c.z < 0.168 and c.y > R * 0.30, DARK)
    brow = lathe([(R * 1.07, 0.158), (R * 1.15, 0.178), (R * 1.02, 0.210)], col=GOLD, sides=12)
    for o in (body, brow):
        for v in o.data.vertices: v.co.y *= 1 + 0.16 * max(0.0, v.co.y / R) ** 2
        o.data.update()
    return [body, brow, box((0.032, 0.028, 0.158), (0, R * 1.245, 0.098), GOLD, (3, 0, 0), bevel=0)]

def plume():
    """Fat ostrich plume lying along the crown: narrow at the brow, broad at the nape, tail flicked up."""
    st = [(0.112, 0.254, 0.034, 0.024), (0.080, 0.318, 0.052, 0.044), (0.005, 0.350, 0.066, 0.054), (-0.082, 0.336, 0.078, 0.056), (-0.160, 0.268, 0.080, 0.052), (-0.212, 0.186, 0.060, 0.038), (-0.262, 0.130, 0.010, 0.010)]
    V, F = [], []; n = 6
    for i, (y, z, w, h) in enumerate(st):
        a, b = st[max(i - 1, 0)], st[min(i + 1, len(st) - 1)]; d = Vector((0, b[0] - a[0], b[1] - a[1])).normalized(); up = Vector((0, d.z, -d.y))
        V += [Vector((w * math.cos(t), y, z)) + up * h * math.sin(t) for t in (TAU * (k + 0.5) / n for k in range(n))]
    for i in range(len(st) - 1):
        for k in range(n): F.append((i * n + k, i * n + (k + 1) % n, i * n + n + (k + 1) % n, i * n + n + k))
    F += [tuple(range(n)), tuple((len(st) - 1) * n + k for k in range(n))]
    return gradient(mesh(V, F, TEAM), 0.80, 1.05)

def pauldrons(r=0.114):
    """Huge faction domes on a flared steel rim, topped with a gold stud."""
    for s, k in SIDES:
        o = lathe([(r * 0.94, -r * 0.60), (r * 1.16, -r * 0.38), (r * 0.90, -r * 0.06), (r * 0.68, r * 0.42), (r * 0.30, r * 0.70), (0, r * 1.00)], col=STEEL, sides=9)
        o.data.set_sharp_from_angle(angle=math.radians(50)); gradient(o, 0.88, 1.07)
        paint_where(o, lambda c, n: c.z > -r * 0.12, TEAM)
        paint_where(o, lambda c, n: c.z > r * 0.72, GOLD)
        transform(o, Matrix.Translation((k * B.shoulder, 0, B.shoulder_z + 0.030)) @ Euler((0, math.radians(k * 18), 0)).to_matrix().to_4x4() @ Matrix.Diagonal((1, 1.28, 1, 1)))
        rig.add("chest", o, jolt)

def gorget():
    r = B.chest_w; return squash(gradient(lathe([(r * 0.95, B.torso * 0.74), (r * 0.80, B.torso * 0.96), (r * 0.70, B.torso * 1.04)], col=STEEL_LOW, sides=8)), 1, 0.9)

def mace():
    """Oversized flanged mace; the fist holds it low on the shaft."""
    z = 0.262; o = [cyl(0.019, 0.019, 0.36, (0, 0, -0.10), IRON, 5), lathe([(0.014, -0.135), (0.034, -0.112), (0.014, -0.088)], col=GOLD, sides=5)]
    o += [lathe([(0.030, z - 0.092), (0.052, z - 0.072), (0.030, z - 0.052)], col=GOLD, sides=6), cyl(0.050, 0.046, 0.13, (0, 0, z - 0.062), METAL_DARK, 6), cyl(0.050, 0.0, 0.080, (0, 0, z + 0.062), GOLD, 6)]
    for i in range(6):
        fl = prism([(0.036, z - 0.060), (0.092, z - 0.022), (0.092, z + 0.026), (0.036, z + 0.066)], 0.030, col="FFFFFF")
        paint_where(fl, lambda c, n: abs(n.y) > 0.5, "D3DCEB"); o.append(transform(fl, Matrix.Rotation(TAU * (i + 0.5) / 6, 4, "Z")))
    return o

def shield():
    """Curved tower shield, front +Y, top +Z: faction face, bright rim, cream cross, gold boss."""
    w, y0 = 0.132, 0.062; xs = [-w, -w * 0.84, 0, w * 0.84, w]; V, F = [], []
    top = lambda x: 0.205 + 0.026 * (1 - (x / w) ** 2); bot = lambda x: -0.180 - 0.050 * (1 - abs(x / w)); bend = lambda x: y0 - 0.050 * (x / w) ** 2
    rows = lambda x: [bot(x), bot(x) + 0.028, top(x) - 0.026, top(x)]
    for back in (0, 1):
        for i, x in enumerate(xs):
            for j, z in enumerate(rows(x)): V.append((x, bend(x) + (-0.026 if back else (0.010 if 0 < i < 4 and 0 < j < 3 else 0.0)), z))
    q = lambda i, j, b: b * 20 + i * 4 + j
    for i in range(4):
        for j in range(3):
            for b in (0, 1): F.append((q(i, j, b), q(i + 1, j, b), q(i + 1, j + 1, b), q(i, j + 1, b)))
        for j in (0, 3): F.append((q(i, j, 0), q(i + 1, j, 0), q(i + 1, j, 1), q(i, j, 1)))
    for k in (0, 4):
        for j in range(3): F.append((q(k, j, 0), q(k, j + 1, 0), q(k, j + 1, 1), q(k, j, 1)))
    o = mesh(V, F, METAL_LIGHT, False); edge = w * 0.84
    paint_where(o, lambda c, n: n.y > 0.5 and abs(c.x) < edge and -0.18 < c.z < 0.18, TEAM); paint_where(o, lambda c, n: n.y < -0.5, WOOD)
    bars = [box((0.040, 0.020, 0.330), (0, y0 + 0.012, 0.000), "FFF6DC", bevel=0)]
    bars += [box((0.088, 0.018, 0.040), (s * 0.052, y0 + 0.001, 0.045), "FFF6DC", (0, 0, -s * 17), bevel=0) for s in (1, -1)]
    boss = lathe([(0.044, 0.0), (0.034, 0.024), (0, 0.038)], (0, y0 + 0.018, 0.045), GOLD, 8, (-90, 0, 0))
    return [transform(q, Matrix.Translation((0, 0, -0.030))) for q in flat([o, bars, boss])]


# ---- arms ----

def mace_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.020, 0.130, -0.120), pole=(0.25, -1, -0.4), aim=(-0.02, 0.22, 1), face=(0, 1, 0))
    if kind == "fall": return Arm(hand=(0.030, 0.050, 0.190), pole=(0.3, -1, 0.1), aim=(-0.10, -0.55, 0.85), face=(0, -1, 0.3))
    a = swing_arm(B, phase, 24, 6, 78, 0.02); s = -math.cos(TAU * (phase - 0.06))
    a.pole = (0.22, -1, -0.35); a.aim = (-0.03, 0.80, 0.80 + 0.28 * s); a.face = (0, -1, 1); return a

def shield_arm(phase, kind):
    if kind == "idle": return Arm(hand=(-0.010, 0.165, -0.110), pole=(0.25, -1, -0.4), aim=(0, -0.28, 1), face=(0.22, 1, 0.28))
    if kind == "fall": return Arm(hand=(-0.050, 0.180, 0.040), pole=(0.3, -1, -0.5), aim=(-0.25, -0.5, 1), face=(0.35, 0.8, 0.5))
    s = math.cos(TAU * (phase - 0.05)); hop = math.cos(2 * TAU * (phase - 0.02))
    return Arm(hand=(-0.042 + 0.034 * s, 0.186 + 0.014 * s, -0.112 + 0.010 * s + 0.010 * hop), pole=(0.25, -1, -0.4), aim=(-0.10, -0.50, 1), face=(0.20, 0.80 + 0.08 * s, 0.55))


rig.arm.update(R=mace_arm, L=shield_arm)
rig.legs(trousers=TEAM, boot=METAL, cuff=STEEL, sole=IRON)
rig.skirt(length=0.095, flare=0.188, belt=LEATHER, sides=12)
for i, (o, bone, f, w) in enumerate(rig._parts):          # plate thighs are thick: give the cloth more clearance
    if bone == "pelvis" and f: rig._parts[i] = (o, bone, skirt_deform(replace(B, leg_r=B.leg_r + 0.034), 0.045, -0.095), w)
rig.torso(collar=None); rig.add("chest", gorget()); rig.arms(sleeve=TEAM, cuff=METAL, glove=METAL_DARK, trim=GOLD); pauldrons()
rig.cape(length=0.350, w0=0.156, w1=0.198)
sheet_ = rig._parts[-1][0]                                 # narrow gold hem: slide the last row of the stock cape down
for v in sheet_.data.vertices: v.co.z = -0.91 if abs(v.co.z + 0.75) < 1e-3 else v.co.z
sheet_.data.update(); paint_where(sheet_, lambda c, n: c.z < -0.92, GOLD)
rig.add("head", helm()); rig.add("head", plume(), lag_deform(0.10, 0.16, 0.27))
rig.add("hand.R", mace()); rig.add("hand.L", shield())


def small(frames, folder):
    """Crowd at true phone size: five factions, three headings, soldier about 60 and 32 px tall."""
    crew, made = [], []
    for r, a in enumerate((0, 180, -90)):
        for i, t in enumerate(("neutral", "blue", "red", "gold", "purple")):
            o = turned(frames[(i * 3 + r) % 16], a); made.append(o); crew.append((o, t, (-1.8 + 0.9 * i, 0.95 - 0.95 * r)))
    for px in (60, 32):
        h = int(px / 0.80 * 3.4); big = preview(crew, folder + "/_big", span=3.4, look=(0, 0, 0.3), size=(int(h * 1.45) * 4, h * 4), samples=16)
        out = os.path.join(SHOTS, folder, "small_%d" % px); subprocess.run(["magick", big, "-resize", "25%", out + ".png"], check=True); os.remove(big)
        subprocess.run(["magick", out + ".png", "-filter", "point", "-resize", "300%" if px == 60 else "500%", out + "_zoom.png"], check=True)
    for o in made: bpy.data.objects.remove(o, do_unlink=True)

def beauty(frames, folder):
    """The stock beauty set, framed for a taller unit."""
    made = [turned(frames[13], 205), turned(frames[5], 30), turned(frames[-2], 160), turned(frames[-1], 215)]; a, back, b, c = made
    preview([(a, "blue", (0, 0))], folder + "/beauty", span=1.32, look=(0, 0, 0.47), size=(1000, 1000), pitch=22, samples=64)
    preview([(back, "gold", (0, 0))], folder + "/beauty_back", span=1.35, look=(0, 0, 0.45), size=(800, 800), pitch=30, samples=48)
    preview([(b, "red", (-0.55, 0)), (c, "purple", (0.55, 0))], folder + "/idle_fall", span=1.4, look=(0, 0, 0.46), size=(1300, 700), pitch=25, samples=48)
    for o in made: bpy.data.objects.remove(o, do_unlink=True)

def versus(frames, folder):
    """Same camera, same scale, next to the exported swordsman."""
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(MODELS, "Units/Swordsman.fbx")); them = {}
    for o in set(bpy.data.objects) - before:
        o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4); them[o.name.split(".")[0]] = o
    S, K = (lambda n, a: turned(them[n], a)), (lambda i, a: turned(frames[i], a))
    preview([(S("Run_13", 205), "blue", (-0.42, 0)), (K(13, 205), "blue", (0.42, 0))], folder + "/versus_beauty", span=1.35, look=(0, 0, 0.44), size=(1300, 850), pitch=22, samples=48)
    row = []
    for r, a in enumerate((0, 180, -90)):
        for i, t in enumerate(("blue", "red", "neutral")):
            row += [(S("Run_%02d" % (4 * i + 1), a), t, (-2.05 + 1.6 * i, 0.95 - 0.95 * r)), (K(4 * i + 1, a), t, (-1.25 + 1.6 * i, 0.95 - 0.95 * r))]
    preview(row, folder + "/versus_game", span=3.3, look=(0, 0, 0.3), size=(1800, 1100))
    preview(row, folder + "/_big", span=3.3, look=(0, 0, 0.3), size=(1800, 1100)); p = os.path.join(SHOTS, folder)
    subprocess.run(["magick", p + "/_big.png", "-resize", "12.5%", "-filter", "point", "-resize", "500%", p + "/versus_32_zoom.png"], check=True); os.remove(p + "/_big.png")


def faction_share(o, step=0.012):
    """Share of the visible unit that takes the faction colour, at the game angle, for the three headings."""
    out = []; me = o.data; col = me.color_attributes["Col"].data; tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    for a in (180, 0, 90):
        e, y = math.radians(63), math.radians(a); d = Vector((math.sin(y) * math.cos(e), math.cos(y) * math.cos(e), -math.sin(e))); q = d.to_track_quat("-Z", "Y"); hit = team = 0
        for i in range(-60, 61):
            for j in range(-60, 61):
                h = tree.ray_cast(Vector((0, 0, 0.45)) - d * 3 + q @ Vector((i * step, j * step, 0)), d)
                if h[2] is not None: hit += 1; team += col[me.polygons[h[2]].loop_start].color_srgb[3]
        out.append(round(team / hit, 2))
    return out

frames = rig.build("Knight")
print("FACTION SHARE down/up/right", faction_share(frames[0]), faction_share(frames[6]))
for f in frames:
    xs = [v.co.x for v in f.data.vertices]; zs = [v.co.z for v in f.data.vertices]; print("SIZE %s x %.3f..%.3f width %.3f top %.3f" % (f.name, min(xs), max(xs), max(xs) - min(xs), max(zs)))
if "none" not in sys.argv:
    want = sys.argv[1:] or ["side", "game", "beauty", "small", "versus"]; stock = [w for w in want if w in ("side", "game")]
    if stock: review(frames, "knight", only=stock)
    if "beauty" in want: beauty(frames, "knight")
    if "small" in want: small(frames, "knight")
    if "versus" in want: versus(frames, "knight")
