"""Archer: nimble hooded ranger with a big recurved longbow. Usage: kfrun archer.py [side] [game] [beauty] [small] [versus]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import *
reset()

rig = Rig(Build(chest_w=0.112, shoulder=0.134, arm_r=0.039, leg_r=0.048, hip_w=0.060, hip_z=0.318),
          Gait(stance=0.30, travel=0.315, reach=0.128, lift=0.262, knee=0.180, bob=0.028, lean=25, twist_hips=13, twist_chest=17))
B = rig.B; H = B.head
JERKIN, BOW, BOW_TIP, FEATHER, STRING = "A8693A", "C67C38", "FFE9B8", "FFFFFF", "FFF6DC"


def hood():
    """Loft from the face opening back to a drooping point, with a gold rim and a crease along the crown."""
    n = 10    # sections: centre y, centre z, half width, half height, crown crease, extra depth of the nape
    st = [(0.040, H * 0.98, 0.106, 0.102, 0.004, 0.00), (0.064, H * 1.00, 0.126, 0.121, 0.010, 0.00), (0.040, H * 1.02, 0.138, 0.134, 0.014, 0.00),
          (-0.020, H * 1.08, 0.146, 0.144, 0.024, 0.03), (-0.108, H * 1.26, 0.098, 0.106, 0.026, 0.05), (-0.195, H * 1.62, 0.042, 0.048, 0.014, 0.02), (-0.295, H * 1.84, 0.006, 0.006, 0, 0)]
    V, F = [], []
    for y, z, w, h, crease, nape in st:
        for i in range(n):
            a = TAU * (i / n + 0.25); s = math.sin(a)
            V.append((w * math.cos(a), y - 0.008 * max(0, s) * (y > 0) , z + h * s - nape * max(0, -s) + (crease if i == 0 else 0)))
    for k in range(len(st) - 1):
        for i in range(n): F.append((k * n + i, k * n + (i + 1) % n, k * n + n + (i + 1) % n, k * n + n + i))
    F.append(tuple((len(st) - 1) * n + i for i in range(n)))
    o = gradient(mesh(V, F, TEAM), 0.84, 1.05, H * 0.1, H * 2.1)
    for p in o.data.polygons:
        k = p.index // n
        if k < 2: paint_where(o, lambda c, m, q=p.center.copy(): (c - q).length < 1e-6, DARK if k == 0 else GOLD)
    return [o, ball(0.022, (0, -0.300, H * 1.84), GOLD, detail=1)]


def hood_deform(co, pose):
    """The point of the hood whips up and down with the bob and sways with the stride."""
    out = co.copy(); d = np.clip((-0.06 - co[:, 1]) / 0.19, 0, 1) ** 1.3; ph = TAU * pose.phase
    if pose.kind == "run":
        out[:, 2] += d * (0.004 + 0.042 * math.sin(2 * ph - 1.0)); out[:, 0] += d * 0.030 * math.sin(ph - 0.9)
    elif pose.kind == "idle": out[:, 2] -= d * 0.055; out[:, 1] += d * 0.03
    else: out[:, 2] += d * 0.05; out[:, 0] -= d * 0.03
    return out


def mantle():
    """Dagged shoulder cape under the hood: the widest faction shape from above."""
    n = 12; V, F = [], []
    for r, z in ((0.074, 0.236), (0.132, 0.190), (0.186, 0.108), (0.166, 0.108)):
        for i in range(n):
            a = TAU * (i + 0.5) / n; dag = (0.016 if i % 2 else -0.016) if z < 0.15 else 0
            V.append((r * math.cos(a), r * math.sin(a) * 0.84, z + dag))
    for k in range(3):
        for i in range(n): F.append((k * n + i, k * n + (i + 1) % n, k * n + n + (i + 1) % n, k * n + n + i))
    return gradient(mesh(V, F, ("B2ABC6", 1.0)), 0.80, 1.04)


def sweep(rows, col):
    """Rectangular bar in the YZ plane through rows (y, z, half thickness in plane, half thickness across)."""
    V, F = [], []; m = len(rows)
    for i, (y, z, t, w) in enumerate(rows):
        a, b = rows[max(0, i - 1)], rows[min(m - 1, i + 1)]; d = Vector((0, b[0] - a[0], b[1] - a[1])).normalized(); n = Vector((0, d.z, -d.y)); p = Vector((0, y, z))
        V += [p + n * t + Vector((w, 0, 0)), p + n * t - Vector((w, 0, 0)), p - n * t - Vector((w, 0, 0)), p - n * t + Vector((w, 0, 0))]
    for i in range(m - 1):
        for j in range(4): F.append((i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j))
    return mesh([tuple(v) for v in V], F + [(0, 1, 2, 3), tuple(m * 4 - 4 + j for j in range(4))], col, False)


def bow():
    """Recurved longbow in the YZ plane: the back faces +Y, the string sits at -Y."""
    half = [(0.000, 0.000, 0.022, 0.024), (0.014, 0.085, 0.029, 0.025), (-0.010, 0.175, 0.027, 0.022), (-0.066, 0.250, 0.023, 0.020), (-0.090, 0.298, 0.021, 0.018), (-0.058, 0.345, 0.018, 0.017)]
    rows = [(y, -z, t, w) for y, z, t, w in reversed(half[1:])] + half
    o = sweep(rows, BOW); paint_where(o, lambda c, n: abs(c.z) > 0.30, BOW_TIP)
    bands = [box((0.056, 0.060, 0.022), (0, 0.010, s * 0.070), GOLD, (s * -8, 0, 0), bevel=0) for s in (1, -1)]
    string = box((0.016, 0.016, 0.600), (0, -0.094, 0), STRING, bevel=0)
    return [o, bands], string      # created in the order they are added: join() relies on it


def arrow(tail, nock, head=None, fin=0.036, vane=0.085):
    """Arrow along +Z from nock to head; fletching near the nock."""
    o = [box((0.022, 0.022, (head or tail) - nock), (0, 0, ((head or tail) + nock) / 2), WOOD_LIGHT, bevel=0)]
    for rot in (0, 90): o.append(prism([(-fin * 0.45, 0), (fin * 0.45, 0), (fin, -vane), (-fin, -vane)][::-1], 0.016, (0, 0, nock + vane), FEATHER, (0, 0, rot)))
    if head: o.append(blade(0.085, 0.058, 0.026, METAL_LIGHT, base=head - 0.01, tip=0.75))
    return o


def quiver():
    """Fat leather quiver slung from the left hip to the right shoulder, crammed with white fletching."""
    L = 0.190; o = [lathe([(0.036, 0), (0.046, 0.02), (0.056, L)], col=LEATHER, sides=6), lathe([(0.058, L - 0.045), (0.064, L - 0.040), (0.064, L), (0.050, L + 0.004)], col=GOLD, sides=6)]
    for i, (x, y, up, tx, ty) in enumerate([(0.030, 0.010, 0.130, 13, -4), (-0.030, 0.012, 0.142, -11, -6), (0.004, -0.034, 0.118, 2, 15), (0.0, 0.030, 0.158, 2, -10)]):
        m = Matrix.Translation((x, y, L)) @ Euler((math.radians(ty), math.radians(tx), math.radians(25 * i))).to_matrix().to_4x4() @ Matrix.Translation((0, 0, up)) @ Matrix.Rotation(math.pi, 4, "X")
        o += [transform(p, m) for p in flat(arrow(up, 0.0, vane=0.088, fin=0.040))]
    place = Matrix.Translation((-0.030, -0.112, -0.150)) @ Euler((math.radians(-14), math.radians(34), 0)).to_matrix().to_4x4()
    return [transform(p, place) for p in o]


def bow_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.085, 0.060, -0.125), aim=(0.14, -0.28, 1), face=(0.8, 0.7, 0.1))
    if kind == "fall": return Arm(hand=(0.17, 0.03, 0.08), pole=(0.2, -1, -0.6), aim=(-0.35, 0.75, 0.8), face=(1, 0.2, 0.5))
    s = math.cos(TAU * (phase - 0.05))
    return Arm(hand=(0.082, 0.070 + 0.036 * s, -0.100 + 0.016 * s), aim=(-0.02, 1.0, 0.42 + 0.10 * s), face=(1, 0.0, 0.10))


def arrow_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.055, 0.075, -0.150), aim=(0.15, 1, -0.35), face=(0.2, 0.3, 1))
    if kind == "fall": return Arm(hand=(0.16, 0.02, 0.12), pole=(0.3, -1, -0.5), aim=(0.4, -0.3, 0.9), face=(0, -1, 0.3))
    a = swing_arm(B, phase, 40, 0, 92, 0.24); s = -math.cos(TAU * (phase - 0.05))
    a.aim = (0.10, 1.0, 0.12 + 0.30 * s); a.face = (0.1, -0.3, 1); return a


rig.arm.update(R=arrow_arm, L=bow_arm)
rig.legs(trousers=("8A849C", 1.0)); rig.skirt(length=0.078, flare=0.146, sides=10); rig.torso(col=JERKIN, collar=None); rig.arms(cuff=LEATHER, trim=GOLD); rig.head()
for o, bone, _, _ in rig._parts:      # sleeves reach over the elbow; hair on the crown
    if bone.startswith("fore"): paint_where(o, lambda c, n: c.z > -B.fore * 0.30, TEAM)
    if bone.startswith("shin"):       # slim, hose-coloured knee joint, so it never breaks through the skirt
        paint_where(o, lambda c, n: c.z > 0, TEAM)
        for v in o.data.vertices:
            if v.co.z > -0.005: v.co.x *= 0.72; v.co.y *= 0.72; v.co.z *= 0.6
    if bone == "head": paint_where(o, lambda c, n: c.z > H * 1.70, HAIR)


def gaze(p):
    """Eyes on the target: the head stays up while the body leans."""
    if p.kind == "run": p.head = (p.head[0] + 12, p.head[1], p.head[2])


rig.hook = gaze
rig.cape(col=TEAM, length=0.265, w0=0.106, w1=0.178, nv=3)
rig.add("head", hood(), hood_deform); rig.add("chest", mantle())
rig.add("chest", box((0.044, 0.024, 0.044), (0, 0.101, 0.186), GOLD, (-30, 0, 0), bevel=0))
rig.add("back", quiver(), ao=0.6)
stave, string = bow(); rig.add("hand.L", stave, ao=0.6); rig.add("hand.L", string, ao=0.1); rig.add("hand.R", arrow(0, -0.150, 0.190), ao=0.6)

frames = rig.build("Archer")


def report():
    """Width of every frame and the faction share of the visible pixels-worth of area at the game angle."""
    print("WIDTH " + " ".join("%s:%.2f" % (f.name[-2:], f.dimensions.x) for f in frames))
    for name, head in (("up", -90), ("down", 90), ("right", 180)):
        p = math.radians(63); a = math.radians(head); out = Vector((math.cos(a) * math.cos(p), math.sin(a) * math.cos(p), math.sin(p)))
        q = out.to_track_quat("Z", "Y"); R, U = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0)); team = hit = 0
        for f in frames[:FRAMES:4]:
            tree = BVHTree.FromPolygons([v.co for v in f.data.vertices], [tuple(x.vertices) for x in f.data.polygons]); col = f.data.color_attributes["Col"].data
            for i in range(-60, 61):
                for j in range(-60, 61):
                    h = tree.ray_cast(Vector((0, 0, 0.4)) + R * i * 0.01 + U * j * 0.01 + out * 3, -out)[2]
                    if h is not None: hit += 1; team += col[f.data.polygons[h].loop_start].color_srgb[3] > 0.5
        print("FACTION SHARE %s %.0f%%" % (name, 100 * team / hit))


def versus():
    """Side by side with the swordsman, built from his own script without exporting."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "swordsman.py")).read().split("frames = rig.build")[0].replace("reset()", "", 1)
    ns = {"__file__": os.path.abspath(__file__), "__name__": "swordsman"}; exec(src, ns); other = ns["rig"].build("Swordsman", export_to=None)
    crew, made = [], []
    for r, a in enumerate((0, 180, -90)):
        for i, (o, t) in enumerate(((frames[4], "blue"), (other[4], "blue"), (frames[12], "gold"), (other[12], "gold"), (frames[1], "neutral"), (other[1], "neutral"))):
            made.append(turned(o, a)); crew.append((made[-1], t, (-1.95 + 0.78 * i, 0.95 - 0.95 * r)))
    preview(crew, "archer/versus", span=3.5, look=(0, 0, 0.3), size=(1600, 1000), samples=32)
    h = int(28 / 0.72 * 3.5); subprocess.run(["magick", os.path.join(SHOTS, "archer/versus.png"), "-resize", "x%d" % h, "-filter", "point", "-resize", "500%", os.path.join(SHOTS, "archer/versus_28_zoom.png")], check=True)
    a, b = turned(frames[13], 205), turned(other[13], 205); preview([(a, "blue", (-0.42, 0)), (b, "blue", (0.42, 0))], "archer/versus_close", span=1.25, look=(0, 0, 0.4), size=(1300, 850), pitch=30, samples=48)


report()
if "none" not in sys.argv:
    review(frames, "archer", only=sys.argv[1:] or None)
    if len(sys.argv) == 1 or "versus" in sys.argv: versus()
