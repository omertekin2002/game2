"""Swordsman: the standard soldier and hero of the game. Usage: kfrun swordsman.py [side] [game] [beauty] [small]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import *
reset()

rig = Rig(); B = rig.B; H = B.head


def helmet():
    """Open steel helmet: dome, gold brow band, cheek and neck guards, crest rail."""
    r = H * 1.16; z = H * 1.32
    dome = gradient(lathe([(r, z), (r * 1.0, z + 0.035), (r * 0.80, z + 0.088), (r * 0.42, z + 0.122), (0, z + 0.130)], col="EDF2FA", sides=12), 0.88, 1.05)
    band = lathe([(r * 1.09, z - 0.014), (r * 1.08, z + 0.016), (r * 0.98, z + 0.022)], col=GOLD, sides=12)
    guard = gradient(arc_shell([(r * 1.09, H * 0.46), (r * 1.0, z)], 140, 400, 5, 0.018, METAL), 0.9, 1.05)
    nasal = box((0.022, 0.018, 0.052), (0, r * 1.02, z - 0.034), GOLD, bevel=0)
    return [dome, band, guard, nasal]


def plume():
    """Fat brush crest from brow to nape with a tail: the main faction mark from above."""
    z = H * 1.32; arc = [(0.118, 0.060, 0.044), (0.074, 0.108, 0.070), (0.0, 0.128, 0.088), (-0.078, 0.104, 0.096), (-0.144, 0.044, 0.090), (-0.186, -0.040, 0.040)]
    V, F = [], []
    for i, (y, h, up) in enumerate(arc):
        n = Vector((0, y, h * 0.8)).normalized(); a = Vector((0, y, z + h)) - n * 0.02; t = a + n * (up + 0.02); w = 0.028; W = (0.030, 0.042, 0.045, 0.045, 0.042, 0.024)[i]
        V += [(-w, *a.yz), (-W, *a.lerp(t, 0.72).yz), (0, *t.yz), (W, *a.lerp(t, 0.72).yz), (w, *a.yz)]
    for i in range(len(arc) - 1):
        for j in range(4): F.append((i * 5 + j, i * 5 + j + 1, i * 5 + 6 + j, i * 5 + 5 + j))
    e = (len(arc) - 1) * 5; F += [(4, 3, 2, 1, 0), tuple(e + j for j in range(5))]
    return gradient(mesh(V, F, TEAM), 0.80, 1.05)


def pauldrons(r=0.080):
    """Faction domes sitting in a bright steel rim that faces the sky."""
    for s, k in SIDES:
        o = lathe([(r * 0.96, -r * 0.44), (r * 1.22, -r * 0.20), (r * 1.00, r * 0.02), (r * 0.76, r * 0.52), (0.0, r * 0.88)], col=TEAM, sides=7)
        o.data.set_sharp_from_angle(angle=math.radians(50)); gradient(o, 0.90, 1.08); paint_where(o, lambda c, n: c.z < -r * 0.02, METAL_LIGHT)
        transform(o, Matrix.Translation((k * (B.shoulder + 0.012), 0, B.shoulder_z + 0.010)) @ Euler((0, math.radians(k * 20), 0)).to_matrix().to_4x4())
        rig.add("chest", o)


def sword():
    return [blade(0.44, 0.115, 0.034, "FFFFFF", base=0.055, edge="C6D2E8"),
            box((0.180, 0.038, 0.036), (0, 0, 0.052), GOLD, bevel=0),
            cyl(0.017, 0.017, 0.07, (0, 0, -0.065), LEATHER, 5), lathe([(0.012, -0.10), (0.028, -0.082), (0.012, -0.06)], col=GOLD, sides=5)]


def shield():
    """Domed round shield, front +Y, faction face with a pale cross and a gold boss."""
    r = 0.172; turn = (-90, 0, 0); at = (0, 0.045, 0)
    face = lathe([(r, 0.0), (r, 0.024), (r * 0.85, 0.030), (0, 0.052)], at, TEAM, 14, turn)
    paint_where(face, lambda c, n: Vector((c.x, 0, c.z)).length > r * 0.85, METAL_LIGHT); paint_where(face, lambda c, n: n.y < -0.5, WOOD)
    bars = [box((0.036, 0.016, r * 0.62), (0, 0.083, s * r * 0.48), "FFF6DC", (s * -7, 0, 0), bevel=0) for s in (1, -1)]
    bars += [box((r * 0.62, 0.016, 0.036), (s * r * 0.48, 0.083, 0), "FFF6DC", (0, 0, s * -7), bevel=0) for s in (1, -1)]
    boss = lathe([(0.052, 0.040), (0.040, 0.066), (0, 0.082)], at, GOLD, 7, turn)
    return [face, bars, boss]


def sword_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.075, 0.105, -0.105), aim=(0.30, 0.42, 1), face=(0.5, -0.8, 0.5))
    if kind == "fall": return Arm(hand=(0.17, 0.02, 0.11), pole=(0.3, -1, -0.5), aim=(0.75, -0.15, 0.75), face=(0, -1, 0.3))
    a = swing_arm(B, phase, 25, 4, 80, 0.36); s = -math.cos(TAU * (phase - 0.05))
    a.aim = (0.42 - 0.06 * s, 1.0, 0.52 + 0.20 * s); a.face = (0.45, -0.35, 1); return a


def shield_arm(phase, kind):
    if kind == "idle": return Arm(hand=(0.06, 0.150, -0.075), aim=(0.0, -0.25, 1), face=(0.35, 1, 0.25))
    if kind == "fall": return Arm(hand=(0.18, 0.05, 0.06), pole=(0.2, -1, -0.6), aim=(-0.4, 0.2, 1), face=(0.7, 0.7, 0.4))
    s = math.cos(TAU * (phase - 0.05))
    return Arm(hand=(0.105, 0.085 + 0.040 * s, -0.080 + 0.018 * s), aim=(-0.62, -0.35, 1), face=(0.85, 0.42 + 0.10 * s, 0.62))


rig.arm.update(R=sword_arm, L=shield_arm)
rig.legs(); rig.skirt(); rig.torso(); rig.arms(cuff=METAL, trim=GOLD); pauldrons(); rig.head(brows=False); rig.cape(length=0.305, w0=0.130, w1=0.186)
rig.add("head", helmet(), ao=0.45); rig.add("head", plume(), lag_deform(0.16, 0.16, H * 1.32 + 0.05))
rig.add("hand.R", sword()); rig.add("hand.L", shield())

frames = rig.build("Swordsman")
if "none" not in sys.argv: review(frames, "swordsman", only=sys.argv[1:] or None)
