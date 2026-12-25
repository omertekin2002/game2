"""Keepfall infantry rig: parametric soldier parts, a procedural run cycle, and frame export.

The soldier faces +Y, stands on Z = 0, right hand on +X. Parts are modelled ONCE in the local space of a bone; the
rig then poses them rigidly (or through a `deform`) for Run_00..Run_15, Idle and Fall. All frames share topology, so AO
is baked once (averaged over four run frames) and copied: cheap, and it never flickers.

    import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from body import *                      # also gives you everything in kf
    reset()
    rig = Rig(Build(shoulder=0.17), Gait(lean=12))        # every field is optional
    rig.legs(); rig.skirt(); rig.torso(); rig.arms(); rig.head(); rig.cape()   # stock parts; colours are arguments
    rig.add("head", my_helmet())                          # kf objects modelled around the bone's origin
    rig.add("hand.R", my_spear())                         # shaft along local +Z, through the origin (the fist)
    def carry(phase, kind):                               # arm override; kind is "run", "idle" or "fall"
        return Arm(hand=(0.05, 0.10, -0.08), aim=(0, 0.5, 1))
    rig.arm["R"] = carry
    frames = rig.build("Spearman")                        # 18 objects, painted, checked and exported
    review(frames, "spearman")                            # contact sheet, game angles, beauty, tiny versions

BONES (attachment frames; +X right, +Y forward, +Z up unless noted)
    root       ground centre                     pelvis     hip centre
    chest      waist, chest is z 0..B.torso      head       base of the skull, centre of the head is z = B.head
    back       between the shoulder blades, z = top of the back; follows half the twist and none of the lean (cape)
    upper.S / fore.S / thigh.S / shin.S          start at the joint, limb runs along -Z, S is R or L
    foot.S     ankle; the sole is z = -B.ankle
    hand.S     fist. +Z = Arm.aim (shaft, blade, or the top of a shield), +Y = Arm.face (flat of a blade, front of a shield)
    Matrices of any pose: rig.pose("run", phase).bones["hand.R"]. rig.add(..., ao=0.4) keeps a part bright (faces, gems).
    Faces nobody can see are removed when building, so overlap parts freely; the TRIS line is the final count.

ARM OVERRIDE   rig.arm["R"|"L"] = f(phase, kind) -> Arm. In Arm, x always means OUTWARD, so both sides read the same.
    hand  fist position relative to the shoulder, in chest space (reach is B.upper + B.fore, about 0.22; clamped)
    pole  where the elbow points, chest space        aim, face  hand axes in root space, so weapons stay steady
    Start from swing_arm(rig.B, phase, amount, ...) and change what you need. Two-handed weapons: `rig.world_hand(...)`.
POSE HOOK      rig.hook = f(pose): edit hip, pelvis, spine, head, feet, arms (see Pose) before the bones are solved.
DEFORM         rig.add(bone, ob, deform=f): f(co, pose) -> co, numpy (N, 3) in bone space, for cloth, robes and hair.
Ground speed without foot sliding = rig.stride units per 16-frame loop (printed by build).
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import subprocess
from dataclasses import dataclass, field
import numpy as np
import kf
from kf import *

FRAMES = 16
TAU = 2 * math.pi
SIDES = (("R", 1), ("L", -1))
CAPE = ("DCD8E6", 1.0)
HAIR, TROUSERS, BOOT, BOOT_CUFF = "6B3F26", "6A6078", "96592F", "C98A50"


@dataclass
class Build:
    """Proportions in units. Defaults give a 0.78 tall hero."""
    thigh: float = 0.135; shin: float = 0.135; ankle: float = 0.070     # hip-knee, knee-ankle, ankle-sole
    hip_w: float = 0.066; hip_z: float = 0.312                          # half hip width, hip height when running
    torso: float = 0.205; chest_w: float = 0.128; depth: float = 0.80   # waist-neck, chest radius, front-back squash
    shoulder: float = 0.158; shoulder_z: float = 0.158                  # half shoulder width, height above the waist
    upper: float = 0.115; fore: float = 0.105; hand: float = 0.040      # arm bones, fist half size
    arm_r: float = 0.041; leg_r: float = 0.052; head: float = 0.112     # limb radii, head radius
    foot: float = 1.10                                                  # boot size


@dataclass
class Gait:
    """Character of the run. Heavy: lower lift, more bob, longer stance. Light: the reverse."""
    stance: float = 0.36      # part of the loop each foot is planted (0.5 or more = walk)
    reach: float = 0.125      # how far ahead of the hip the ankle lands
    travel: float = 0.32      # ground covered while planted
    lift: float = 0.225       # ankle height of the heel kick
    knee: float = 0.185       # ankle height when the knee drives forward
    bob: float = 0.020; sway: float = 0.010
    lean: float = 17.0        # degrees forward
    twist_hips: float = 11.0; twist_chest: float = 15.0; roll: float = 4.0


@dataclass
class Arm:
    hand: tuple = (0.04, 0.08, -0.12)
    pole: tuple = (0.55, -1.0, -0.35)
    aim: tuple = (0.0, 0.3, 1.0)
    face: tuple = (0.0, 1.0, 0.0)


@dataclass
class Pose:
    kind: str; phase: float
    hip: Vector = None                                   # pelvis position
    pelvis: tuple = (0, 0, 0)                            # degrees, root space: x>0 leans BACK, y rolls, z>0 turns left
    spine: tuple = (0, 0, 0)                             # same, for the chest (absolute, not added to the pelvis)
    head: tuple = (0, 0, 0)                              # same, for the head
    feet: dict = field(default_factory=dict)             # side -> (ankle position, pitch deg (toes up > 0), yaw deg)
    knees: float = 0.12                                  # outward splay of the knees
    arms: dict = field(default_factory=dict)             # side -> Arm
    cape: tuple = (40, 17, 0.024)                        # degrees off vertical, ripple degrees, sideways sway
    bones: dict = field(default_factory=dict)
    stretch: float = 0.0                                 # worst leg over-reach, must stay 0
    miss: float = 0.0                                    # how far a fist fell short of Arm.hand


# ---------------------------------------------------------------- maths

def _rot(e): return Euler([math.radians(a) for a in e], "XYZ").to_matrix()
def _m(rot, at): return Matrix.Translation(at) @ rot.to_4x4()
def smooth(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def spline(t, keys, m0=None, m1=None):
    """Cubic Hermite through [(t, value)]; m0 and m1 are the end slopes."""
    n = len(keys); s = [(keys[i + 1][1] - keys[i][1]) / (keys[i + 1][0] - keys[i][0]) for i in range(n - 1)]
    m = [s[0] if m0 is None else m0] + [(s[i - 1] + s[i]) / 2 for i in range(1, n - 1)] + [s[-1] if m1 is None else m1]
    for i in range(n - 1):
        (a, p), (b, q) = keys[i], keys[i + 1]
        if t <= b or i == n - 2:
            h = b - a; u = (t - a) / h
            return p * (1 + 2 * u) * (1 - u) ** 2 + m[i] * h * u * (1 - u) ** 2 + q * u * u * (3 - 2 * u) + m[i + 1] * h * u * u * (u - 1)

def ik(a, target, l1, l2, pole):
    """Two-bone IK. Returns joint, end, over-reach."""
    d = target - a; L = d.length; over = max(0.0, L - (l1 + l2)); n = d.normalized()
    L = max(abs(l1 - l2) + 1e-3, min(L, (l1 + l2) * 0.9995)); k = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
    side = pole - n * pole.dot(n); side.normalize()
    return a + n * k + side * math.sqrt(max(0, l1 * l1 - k * k)), a + n * L, over

def limb_frame(a, b, right):
    """Matrix at a whose -Z runs to b."""
    z = (a - b).normalized(); x = (right - z * right.dot(z)).normalized(); y = z.cross(x)
    return _m(Matrix((x, y, z)).transposed(), a)

def grip_frame(at, aim, face):
    z = aim.normalized(); y = (face - z * face.dot(z)).normalized(); x = y.cross(z)
    return _m(Matrix((x, y, z)).transposed(), at)


# ---------------------------------------------------------------- the run

def _pitch_ground(B, y, pitch):
    """Ankle (y, z) of a boot planted at y whose sole touches Z = 0 and pivots on its heel or toe."""
    p = math.radians(pitch); piv = (-0.050 if pitch > 0 else 0.085) * B.foot; dy, dz = -piv, B.ankle
    return y + piv + dy * math.cos(p) - dz * math.sin(p), dy * math.sin(p) + dz * math.cos(p)

def foot_path(B, G, q):
    """Ankle y, z and boot pitch at local phase q (0 = this foot touches down)."""
    q %= 1.0; v = G.travel / G.stance
    def planted(q):
        u = q / G.stance; pitch = spline(u, [(0, 16), (0.2, 0), (0.48, 0), (1, -46)], -100, -110) if u < 0.2 or u > 0.48 else 0.0
        return (*_pitch_ground(B, G.reach - v * q, pitch), pitch)
    if q <= G.stance: return planted(q)
    t = (q - G.stance) / (1 - G.stance); T = 1 - G.stance; e = 1e-4
    a, b, c, d = planted(G.stance), planted(G.stance - e), planted(0), planted(e)
    s0 = [(x - y) / e * T for x, y in zip(a, b)]; s1 = [(y - x) / e * T for x, y in zip(c, d)]
    y = spline(t, [(0, a[0]), (0.30, a[0] - 0.012), (0.68, 0.085), (0.88, c[0] + 0.022), (1, c[0])], s0[0] * 0.55, s1[0] * 0.6)
    z = spline(t, [(0, a[1]), (0.30, G.lift), (0.62, G.knee), (0.86, B.ankle + 0.045), (1, c[1])], s0[1] * 0.7, -0.20)
    p = spline(t, [(0, a[2]), (0.28, -78), (0.62, -22), (0.85, 12), (1, c[2])], s0[2] * 0.4, 0)
    return y, z, p

def swing_arm(B, phase, amount=36, centre=2, bend=88, out=0.16, side="R", aim=(0.1, 1, 0.5), face=(0, -0.5, 1)):
    """The natural runner's arm: opposes the leg of its own side, elbow closes as the fist comes forward."""
    s = -math.cos(TAU * (phase + (0 if side == "R" else 0.5) - 0.02)); a = math.radians(centre + amount * s)
    b = a + math.radians(bend + 14 * s)
    y = B.upper * math.sin(a) + B.fore * math.sin(b); z = -B.upper * math.cos(a) - B.fore * math.cos(b)
    return Arm(hand=(out * (B.upper + B.fore) - 0.035 * max(0, s), y, z), aim=aim, face=face)

def run_pose(phase, B=None, G=None, arms=None):
    """Pose of the run at phase 0..1: right foot lands at 0, left at 0.5 (contact, down, passing, up, flight)."""
    B, G = B or Build(), G or Gait(); arms = arms or {}; c = math.cos(TAU * phase); step = TAU * 2
    p = Pose("run", phase)
    p.hip = Vector((G.sway * math.sin(TAU * phase + 0.6), 0, B.hip_z - G.bob * math.cos(step * (phase - 0.095))))
    p.pelvis = (-G.lean * 0.45, -G.roll * math.sin(TAU * phase + 0.35), G.twist_hips * c)
    p.spine = (-G.lean - 2.5 * math.cos(step * (phase - 0.13)), G.roll * 0.6 * math.sin(TAU * phase + 0.35), -G.twist_chest * math.cos(TAU * (phase - 0.02)))
    p.head = (-G.lean * 0.35 + 2.5 * math.cos(step * (phase - 0.17)), G.roll * 0.3 * math.sin(TAU * phase), -G.twist_chest * 0.15 * c)
    for s, k in SIDES:
        y, z, a = foot_path(B, G, phase + (0 if k > 0 else 0.5))
        p.feet[s] = (Vector((k * (B.hip_w * 0.86), y, z)), a, -k * 5)
        p.arms[s] = arms[s](phase, "run") if s in arms else swing_arm(B, phase, side=s)
    return p

def idle_pose(B=None, arms=None):
    """On guard: feet apart, left foot leading, knees soft."""
    B = B or Build(); arms = arms or {}; p = Pose("idle", 0.0, cape=(9, 3, 0.0))
    p.hip = Vector((0.004, -0.004, B.thigh + B.shin + B.ankle - 0.014)); p.pelvis = (-2, 0, -8); p.spine = (-4, 0, -12); p.head = (-1, 0, 3)
    for s, k in SIDES:
        p.feet[s] = (Vector((k * (B.hip_w + 0.022), -0.045 if k > 0 else 0.050, B.ankle)), 0, -k * 18)
        p.arms[s] = arms[s](0.0, "idle") if s in arms else Arm(hand=(0.055, 0.075, -0.165), aim=(0, 1, 0.3), face=(0, -0.3, 1))
    return p

def fall_pose(B=None, arms=None):
    """Knocked back off the feet: chest thrown back, arms flung wide, one leg kicked up."""
    B = B or Build(); arms = arms or {}; p = Pose("fall", 0.0, knees=0.35, cape=(-6, 14, 0.03))
    p.hip = Vector((0, -0.02, B.hip_z - 0.012)); p.pelvis = (24, 5, 8); p.spine = (34, -7, 14); p.head = (14, 8, -10)
    p.feet = dict(R=(Vector((B.hip_w + 0.075, 0.205, 0.245)), 40, -20), L=(Vector((-B.hip_w - 0.045, 0.095, B.ankle + 0.017)), 20, 12))
    for s, k in SIDES:
        p.arms[s] = arms[s](0.0, "fall") if s in arms else Arm(hand=(0.17, 0.03, 0.10 if k > 0 else 0.03), pole=(0.2, -1, -0.6), aim=(0.7, 0.2, 0.8))
    return p


# ---------------------------------------------------------------- mesh helpers

def mesh(verts, faces, col, smooth_shade=True):
    bm = bmesh.new(); vs = [bm.verts.new(v) for v in verts]
    for f in faces: bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return kf._object(bm, "mesh", col, (0, 0, 0), (0, 0, 0), 0, 0, smooth_shade)

def squash(ob, x=1, y=1, z=1): return transform(ob, Matrix.Diagonal((x, y, z, 1)))

def arc_shell(profile, a0, a1, cols, thick, col):
    """Curved plate: sweeps [(radius, z)] from heading a0 to a1 (degrees, 90 = forward). For cheek guards, collars, hoods."""
    n = len(profile); V, F = [], []
    for i in range(cols + 1):
        a = math.radians(a0 + (a1 - a0) * i / cols)
        for r, z in list(profile) + [(r - thick, z) for r, z in reversed(profile)]: V.append((r * math.cos(a), r * math.sin(a), z))
    m = 2 * n
    for i in range(cols):
        for j in range(m): F.append((i * m + j, (i + 1) * m + j, (i + 1) * m + (j + 1) % m, i * m + (j + 1) % m))
    F += [tuple(range(m)), tuple(cols * m + j for j in reversed(range(m)))]
    return mesh(V, F, col)

def blade(length, width, thick, col=METAL_LIGHT, base=0.0, tip=0.22, edge=None):
    """Double-edged blade along +Z with a raised ridge; the flat faces +-Y."""
    w, t = width / 2, thick / 2; st = [(base, w * 0.86), (base + length * (1 - tip), w), (base + length, 0.004)]; V, F = [], []
    for z, r in st: k = 1 if r > 0.01 else 0.25; V += [(-r, 0, z), (0, -t * k, z), (r, 0, z), (0, t * k, z)]
    for i in range(2):
        for j in range(4): F.append((i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j))
    o = mesh(V, F + [(0, 1, 2, 3), (8, 9, 10, 11)], col, False)
    if edge: paint_where(o, lambda c, n: c.x * n.y > 0, edge)
    return o

def limb(r0, r1, length, col, sides=6, bulge=1.0):
    """Capsule-like limb along -Z with round ends, so bent joints never open."""
    prof = [(r1 * 0.55, -length - r1 * 0.72), (r1 * bulge, -length - r1 * 0.05), (r0 * bulge, 0), (r0 * 0.55, r0 * 0.75)]
    return lathe(prof, col=col, sides=sides)


# ---------------------------------------------------------------- cloth

def cape_deform(B, w0, w1, length, thick=0.016, curl=0.045):
    """Cloth sheet in (u, side, -v) space, hung at the origin: streams back, ripples travel down it, corners lag."""
    def f(co, pose):
        u, side, v = co[:, 0], co[:, 1], -co[:, 2]; lift, amp, sway = pose.cape; ph = TAU * pose.phase
        out = np.zeros_like(co); steps = 24; y = np.zeros(len(co)); z = np.zeros(len(co)); th = np.zeros(len(co))
        for i in range(steps):
            s = (i + 0.5) / steps * v; k = np.clip(s * 2.2, 0, 1); k = k * k * (3 - 2 * k)
            th = np.radians(lift * (0.45 + 0.55 * k) + amp * (0.25 + s) * np.sin(2 * ph - 3.4 * s + 0.8 * u + 0.5) + amp * 0.35 * u * s * np.sin(ph - 1.2))
            y -= np.sin(th) * v * length / steps; z -= np.cos(th) * v * length / steps
        out[:, 0] = u * (w0 + (w1 - w0) * v ** 0.8) + sway * v * np.sin(ph - 1.4 * v) * 1.6
        fold = 0.010 * v * np.cos(u * math.pi * 2)
        off = side * thick + fold; out[:, 1] = y + off * np.cos(th) + curl * u * u * (1 - 0.35 * v); out[:, 2] = z - off * np.sin(th) - 0.030 * u * u * (1 - v)
        return out
    return f

def skirt_deform(B, top, bottom):
    """Tunic skirt: pushed by whichever thigh is under it, with a little flutter."""
    def f(co, pose):
        out = co.copy(); d = np.clip((top - co[:, 2]) / (top - bottom), 0, 1); w = np.clip(co[:, 0] / 0.09, -1, 1) * 0.5 + 0.5
        s = {}
        for side, _ in SIDES:
            m = pose.bones["pelvis"].to_3x3().inverted() @ pose.bones["thigh." + side].to_3x3(); s[side] = (m @ Vector((0, 0, -1))).y
        q = w * s["R"] + (1 - w) * s["L"]; front = np.clip(co[:, 1] / 0.05, -1, 1) * 0.5 + 0.5
        push = np.where(q > 0, q * (0.30 + 0.70 * front), q * (0.30 + 0.70 * (1 - front)))
        out[:, 1] += push * d * 0.110; out[:, 2] += np.abs(push) * d * 0.030
        if pose.kind == "run": out[:, 1] -= 0.010 * d * (1 + np.sin(2 * TAU * pose.phase + 2 * co[:, 0] / 0.1))
        inv = pose.bones["pelvis"].inverted(); outward = co * (1, 1, 0); outward /= np.linalg.norm(outward, axis=1)[:, None] + 1e-6
        for _ in range(2):          # keep the cloth outside both thighs
            for side, _k in SIDES:
                a = np.array(inv @ pose.bones["thigh." + side].translation); e = np.array(inv @ pose.bones["shin." + side].translation) - a
                t = np.clip((out - a) @ e / (e @ e), 0, 1); near = a + t[:, None] * e; v = out - near
                gap = np.linalg.norm(v, axis=1); need = (B.leg_r * 1.06 + 0.028) * np.clip(d * 5 - 0.5, 0, 1); hit = gap < need
                n = v + outward * 0.02 + np.array((0, 0, 0.012)) * front[:, None]; n /= np.linalg.norm(n, axis=1)[:, None] + 1e-6
                out[hit] = (near + n * need[:, None])[hit]
        return out
    return f

def lag_deform(amount=0.25, swing=0.18, origin=0.0):
    """Shears anything above `origin` back and forth with the bob: plumes, feathers, ponytails."""
    def f(co, pose):
        h = np.maximum(0, co[:, 2] - origin); back = np.maximum(0, -co[:, 1]); ph = TAU * pose.phase; run = pose.kind == "run"
        out = co.copy(); k = amount + swing * math.sin(2 * ph - 0.9) if run else 0.0
        out[:, 1] -= h * k
        out[:, 2] += back * (swing * 0.9 * np.sin(2 * ph - 0.4 - 9 * back) if run else 0.0)
        out[:, 0] += (h + back * 0.6) * (swing * 0.5 * math.sin(ph - 0.7) if run else (0.12 if pose.kind == "fall" else 0.0))
        return out
    return f


# ---------------------------------------------------------------- rig

class Rig:
    def __init__(self, build=None, gait=None):
        self.B, self.G = build or Build(), gait or Gait(); self.arm = {}; self.hook = None; self._parts = []
        self.stride = self.G.travel / self.G.stance

    # ---- posing ----
    def pose(self, kind="run", phase=0.0):
        p = run_pose(phase, self.B, self.G, self.arm) if kind == "run" else (idle_pose if kind == "idle" else fall_pose)(self.B, self.arm)
        if self.hook: self.hook(p)
        return self.solve(p)

    def solve(self, p):
        B, b = self.B, p.bones; X = Vector((1, 0, 0)); p.stretch = p.miss = 0.0; b["root"] = Matrix.Identity(4)
        pel = _rot(p.pelvis); b["pelvis"] = _m(pel, p.hip)
        waist = p.hip + pel @ Vector((0, 0, 0.028)); ch = _rot(p.spine); b["chest"] = _m(ch, waist)
        b["head"] = _m(_rot(p.head), waist + ch @ Vector((0, 0.004, B.torso)))
        half = _rot((p.spine[0] * 0.25, 0, p.spine[2] * 0.6)); b["back"] = _m(half, waist + ch @ Vector((0, -B.chest_w * B.depth * 1.02, B.torso * 0.93)))
        for s, k in SIDES:
            hip = p.hip + pel @ Vector((k * B.hip_w, 0, -0.004)); ankle, pitch, yaw = p.feet[s]
            knee, end, over = ik(hip, ankle, B.thigh, B.shin, Vector((k * p.knees, 1, 0.15))); p.stretch = max(p.stretch, over)
            right = _rot((0, 0, yaw * 0.5)) @ X
            b["thigh." + s] = limb_frame(hip, knee, right); b["shin." + s] = limb_frame(knee, end, right)
            b["foot." + s] = _m(_rot((0, 0, yaw)) @ _rot((pitch, 0, 0)), end)
            a = p.arms[s]; out = lambda v: Vector((v[0] * k, v[1], v[2]))
            sh = waist + ch @ Vector((k * B.shoulder, 0, B.shoulder_z))
            elbow, wrist, over = ik(sh, sh + ch @ out(a.hand), B.upper, B.fore, ch @ out(a.pole))
            p.miss = max(p.miss, over)
            n = (elbow - sh).cross(wrist - elbow); n = n.normalized() if n.length > 1e-5 else ch @ X
            b["upper." + s] = limb_frame(sh, elbow, n); b["fore." + s] = limb_frame(elbow, wrist, n)
            b["hand." + s] = grip_frame(wrist, out(a.aim), out(a.face))
        return p

    def world_hand(self, pose, side, point):
        """Arm.hand value that puts the fist of `side` at a root-space point. Use in a hook for two-handed grips."""
        k = 1 if side == "R" else -1; ch = _rot(pose.spine); waist = pose.hip + _rot(pose.pelvis) @ Vector((0, 0, 0.028))
        d = ch.inverted() @ (Vector(point) - waist) - Vector((k * self.B.shoulder, 0, self.B.shoulder_z)); return (d.x * k, d.y, d.z)

    # ---- parts ----
    def add(self, bone, parts, deform=None, ao=1.0):
        """Attaches kf objects (nested lists welcome) modelled in the space of `bone`. ao < 1 keeps a part brighter."""
        for o in flat([parts]): self._parts.append((o, bone, deform, ao))
        return self

    def legs(self, trousers=TROUSERS, boot=BOOT, cuff=BOOT_CUFF, sole=WOOD_DARK, greave=None):
        B = self.B; f = B.foot; r = B.leg_r
        for s, k in SIDES:
            self.add("thigh." + s, limb(r * 1.08, r * 0.86, B.thigh, trousers, 5))
            shin = limb(r * 0.84, r * 0.80, B.shin, boot, 6, 1.04)
            top = lathe([(r * 1.00, -B.shin * 0.52), (r * 1.26, -B.shin * 0.36), (r * 0.92, -B.shin * 0.12)], col=cuff, sides=6)
            self.add("shin." + s, [shin, top])
            if greave: self.add("shin." + s, arc_shell([(r * 1.18, -B.shin * 0.98), (r * 1.32, -B.shin * 0.45), (r * 1.18, B.shin * 0.12)], 20, 160, 3, 0.02, greave))
            z = -B.ankle; side = [(-0.050, 0), (0.085, 0), (0.108, 0.030), (0.084, 0.062), (-0.038, 0.088), (-0.060, 0.030)]; m = len(side)
            V = [(x * f, ((y - 0.02) * q + 0.02) * f, z + (zz - 0.036) * q + 0.036 if zz else z) for x, q in ((-0.047, 0.72), (-0.030, 1), (0.030, 1), (0.047, 0.72)) for y, zz in side]
            F = [(a * m + n, a * m + (n + 1) % m, a * m + m + (n + 1) % m, a * m + m + n) for a in range(3) for n in range(m)] + [tuple(range(m)), tuple(range(3 * m, 4 * m))]
            b = mesh(V, F, boot, False)
            paint_where(b, lambda c, n: c.z < z + 0.014, sole); self.add("foot." + s, gradient(b, 0.85, 1.12))
        return self

    def skirt(self, col=TEAM, hem=GOLD, length=0.082, flare=0.152, belt=LEATHER, buckle=GOLD, sides=12):
        B = self.B; r = B.chest_w * 0.84; top, bot = 0.045, -length
        o = lathe([(flare * 0.80, bot + 0.012), (flare, bot), (flare * 0.95, bot + 0.018), ((r + flare) / 2, bot * 0.35), (r, top)], col=col, sides=sides)
        gradient(o, 0.82, 1.04)
        if hem: paint_where(o, lambda c, n: bot - 1 < c.z < bot + 0.014, hem)
        self.add("pelvis", squash(o, 1, B.depth * 1.03), skirt_deform(B, top, bot))
        if belt:
            q = r * 1.22; self.add("pelvis", squash(lathe([(q * 0.99, 0.000), (q * 1.01, 0.046), (r * 0.9, 0.058)], col=belt, sides=10), 1, B.depth * 1.03))
            if buckle: self.add("pelvis", box((0.052, 0.022, 0.044), (0, q * B.depth, 0.028), buckle, bevel=0))
        return self

    def torso(self, col=TEAM, collar=TEAM_DARK, sides=10):
        B = self.B; r, h = B.chest_w, B.torso
        o = lathe([(r * 0.72, -0.012), (r * 0.88, h * 0.26), (r, h * 0.58), (r * 0.90, h * 0.84), (r * 0.55, h * 0.99)], col=col, sides=sides)
        self.add("chest", squash(gradient(o, 0.86, 1.04), 1, B.depth))
        if collar: self.add("chest", squash(lathe([(r * 0.64, h * 0.84), (r * 0.76, h * 0.94), (r * 0.62, h * 1.07)], col=collar, sides=7), 1, 0.95))
        return self

    def arms(self, sleeve=TEAM, cuff=LEATHER, glove=BOOT_CUFF, trim=None):
        B = self.B; r = B.arm_r
        for s, k in SIDES:
            self.add("upper." + s, gradient(limb(r * 1.12, r * 0.74, B.upper, sleeve, 5), 0.86, 1.04))
            f = lathe([(r * 0.80, -B.fore * 0.96), (r * 1.10, -B.fore * 0.90), (r * 1.14, -B.fore * 0.64), (r * 1.22, -B.fore * 0.10), (r * 0.72, r * 0.90)], col=cuff, sides=6)
            if trim: paint_where(f, lambda c, n: c.z < -B.fore * 0.68, trim)
            self.add("fore." + s, f)
            h = B.hand; self.add("hand." + s, lathe([(h * 0.62, -h * 0.95), (h * 1.12, -h * 0.35), (h * 1.12, h * 0.45), (h * 0.62, h * 0.95)], col=glove, sides=6))
        return self

    def pauldrons(self, col=METAL, trim=GOLD, r=0.074, sides=8):
        """Domed shoulder plates riding on the upper arm but anchored to the chest tilt."""
        for s, k in SIDES:
            o = lathe([(r * 1.06, -r * 0.42), (r * 1.10, -r * 0.14), (r * 0.82, r * 0.46), (0.0, r * 0.86)], col=col, sides=sides)
            o.data.set_sharp_from_angle(angle=math.radians(60)); gradient(o, 0.90, 1.08)
            if trim: paint_where(o, lambda c, n: c.z < -r * 0.2, trim)
            transform(o, Matrix.Translation((k * (self.B.shoulder + 0.010), 0, self.B.shoulder_z + 0.010)) @ Euler((0, math.radians(k * 24), 0)).to_matrix().to_4x4())
            self.add("chest", squash(o, 1, 1.0))
        return self

    def head(self, skin=SKIN, hair=HAIR, beard=None, brows=True):
        """Head with a face. Centre (0, 0, B.head), front +Y. Mount helmets here on the "head" bone."""
        B = self.B; r = B.head; f = r * 0.93
        o = lathe([(r * 0.42, r * 0.02), (r * 0.80, r * 0.22), (r * 0.98, r * 0.72), (r, r * 1.15), (r * 0.80, r * 1.65), (r * 0.30, r * 1.94)], col=skin, sides=10)
        self.add("head", squash(gradient(o, 0.94, 1.04), 0.98, 0.98), ao=0.35)
        for k in (1, -1):
            a = math.radians(90 - 23 * k); rot = (0, 0, math.degrees(a) - 90); e = Vector((f * math.cos(a), f * math.sin(a), 0))
            eye = [(0.015 * math.cos(t), 0.024 * math.sin(t)) for t in (TAU * (i + 0.5) / 6 for i in range(6))]
            self.add("head", prism(eye, 0.020, (e.x, e.y, r * 0.92), DARK, rot))
            if brows: self.add("head", box((0.050, 0.022, 0.015), (e.x * 1.02, e.y * 1.03, r * 1.24), hair, (0, -k * 14, rot[2]), bevel=0))
        self.add("head", box((0.032, 0.034, 0.036), (0, r * 1.0, r * 0.68), mix(skin, "FF8A66", 0.30), bevel=0, taper=0.7), ao=0.35)
        if beard: self.add("head", arc_shell([(r * 0.86, r * 0.10), (r * 1.08, r * 0.32), (r * 1.06, r * 0.52)], 20, 160, 6, 0.03, beard))
        return self

    def cape(self, col=CAPE, length=0.275, w0=0.112, w1=0.158, hem=None, nu=3, nv=4):
        V, F = [], []; idx = lambda i, j, s: (i * (nv + 1) + j) * 2 + s
        for i in range(nu + 1):
            for j in range(nv + 1):
                for s in (0, 1): V.append((-1 + 2 * i / nu, s - 0.5, -j / nv))
        for i in range(nu):
            for j in range(nv):
                for s in (0, 1): F.append((idx(i, j, s), idx(i + 1, j, s), idx(i + 1, j + 1, s), idx(i, j + 1, s)))
            for j in (0, nv): F.append((idx(i, j, 0), idx(i + 1, j, 0), idx(i + 1, j, 1), idx(i, j, 1)))
        for j in range(nv):
            for i in (0, nu): F.append((idx(i, j, 0), idx(i, j + 1, 0), idx(i, j + 1, 1), idx(i, j, 1)))
        o = gradient(mesh(V, F, col), 0.88, 1.03)
        if hem: paint_where(o, lambda c, n: c.z < -1 + 1.0 / nv, hem)
        return self.add("back", o, cape_deform(self.B, w0, w1, length))

    # ---- assembly ----
    def build(self, name, export_to="Units/", ao_strength=0.5):
        """Poses, paints, checks and exports. Returns [Run_00..Run_15, Idle, Fall]."""
        parts = []; start = 0
        weight = np.concatenate([np.full(len(o.data.loops), w, np.float32) for o, _, _, w in self._parts])
        for o, bone, deform, _ in self._parts:
            co = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", co); parts.append((bone, deform, co.reshape(-1, 3).astype(float)))
        self._owner = [bone for o, bone, _, _ in self._parts for _p in o.data.polygons]
        base = join([o for o, _, _, _ in self._parts], "Base"); self._parts = []
        poses = [("Run_%02d" % i, self.pose("run", i / FRAMES)) for i in range(FRAMES)] + [("Idle", self.pose("idle")), ("Fall", self.pose("fall"))]
        frames = []; self.poses = dict(poses)
        for title, p in poses:
            out = []
            for bone, deform, co in parts:
                if deform: co = deform(co, p)
                m = np.array(p.bones[bone]); out.append(co @ m[:3, :3].T + m[:3, 3])
            o = copy(base); o.name = title; o.data.name = title; o.data.vertices.foreach_set("co", np.concatenate(out).astype(np.float32).ravel()); o.data.update(); frames.append(o)
        self._paint(base, frames, ao_strength, weight); self._cull(frames); bpy.data.objects.remove(base, do_unlink=True); self._check(frames)
        if export_to is not None: export(frames, export_to + name)
        return frames

    def _paint(self, base, frames, strength, weight):
        n = len(base.data.loops) * 4; acc = np.zeros(n); buf = np.empty(n, np.float32)
        for i in (1, 5, 9, 13):
            c = copy(frames[i]); ao(c, strength, dist=0.30, rays=24); c.data.color_attributes["Col"].data.foreach_get("color_srgb", buf); acc += buf; bpy.data.objects.remove(c, do_unlink=True)
        base.data.color_attributes["Col"].data.foreach_get("color_srgb", buf); w = np.repeat(weight, 4)
        acc = (buf * (1 - w) + acc / 4 * w).astype(np.float32)
        for f in frames: f.data.color_attributes["Col"].data.foreach_set("color_srgb", acc)

    def _cull(self, frames):
        """Deletes faces that no camera above the horizon can see in any frame (Fall counts from every side)."""
        up = [Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) for e in map(math.radians, (8, 35, 60, 85)) for a in (TAU * (i + 0.5) / 12 for i in range(12))]
        every = up + [-d for d in up]; seen = set(); n = len(frames[0].data.polygons); before = tris(frames[0])
        for f in reversed(frames):
            me = f.data; V = [v.co.copy() for v in me.vertices]; tree = BVHTree.FromPolygons(V, [tuple(p.vertices) for p in me.polygons]); dirs = every if f.name == "Fall" else up
            for p in me.polygons:
                if p.index in seen: continue
                c = p.center; normal = p.normal; pts = [c] + [c.lerp(V[i], 0.88) for i in p.vertices]
                if any(d.dot(normal) > 0.03 and tree.ray_cast(q + normal * 4e-4, d, 3)[0] is None for q in pts for d in dirs): seen.add(p.index)
        cost = {}
        for p in frames[0].data.polygons:
            if p.index in seen: k = self._owner[p.index]; cost[k] = cost.get(k, 0) + len(p.vertices) - 2
        print("COST " + " ".join("%s:%d" % kv for kv in cost.items()))
        for f in frames:
            bm = bmesh.new(); bm.from_mesh(f.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[i] for i in range(n) if i not in seen], context="FACES"); bm.to_mesh(f.data); bm.free(); f.data.update()
        print("CULL %d -> %d tris" % (before, tris(frames[0])))

    def _check(self, frames):
        low = [min(v.co.z for v in f.data.vertices) for f in frames]; print("LOWEST Z  " + " ".join("%s:%.3f" % (f.name[-2:], z) for f, z in zip(frames, low)))
        if min(low) < -0.004: print("WARNING: something sinks below the ground")
        worst = max(p.stretch for p in self.poses.values())
        B, G, slide = self.B, self.G, 0.0; last = {}      # sole points that touch the ground must move back at exactly the travel speed
        for i in range(129):
            ph = i / 128 * G.stance; y, z, a = foot_path(B, G, ph); m = _rot((a, 0, 0))
            for k, w in (("heel", -0.050), ("toe", 0.085)):
                q = Vector((0, y, z)) + m @ Vector((0, w * B.foot, -B.ankle)); world = q.y + self.stride * ph; down = abs(q.z) < 1e-4
                if down and k in last: slide = max(slide, abs(world - last[k]))
                last.pop(k, None)
                if down: last[k] = world
        print("FOOT SLIDE per 1/128 stance: %.5f units" % slide)
        print("LEG OVER-REACH %.4f   STRIDE %.3f units per loop   TRIS %d" % (worst, self.stride, tris(frames[0])))
        miss = max((p.miss, n) for n, p in self.poses.items())
        if miss[0] > 0.004: print("NOTE: a fist falls %.3f short of its Arm.hand in %s (two-handed grips must stay within reach of both shoulders)" % miss)
        if worst > 1e-4: print("WARNING: a planted foot is out of reach; lower B.hip_z or G.reach")


# ---------------------------------------------------------------- review renders

def sheet(items, name, cols=8, cell=(1.12, 1.12), px=230, pitch=10, yaw=90, centre=(0, 0.02, 0.42), samples=16):
    """Contact sheet in ONE orthographic render: items are (object, team). A strip of floor sits under every soldier."""
    sc = bpy.context.scene; made = []; keep = {o: o.hide_render for o in sc.objects}; rows = math.ceil(len(items) / cols)
    for o in sc.objects: o.hide_render = True
    p, y = math.radians(pitch), math.radians(yaw); out = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
    q = (-out).to_track_quat("-Z", "Y"); R, U = q @ Vector((1, 0, 0)), q @ Vector((0, 1, 0)); mats = {}
    def put(o, team, at):
        c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c); c.hide_render = False; c.location = at; c.data.materials.clear()
        if team not in mats: mats[team] = kf._material(team)
        c.data.materials.append(mats[team]); made.append(c)
    floor = box((0.98, 0.98, 0.02), (0, 0, -0.0105), "A5E082", bevel=0); made.append(floor); floor.hide_render = True
    for i, (o, team) in enumerate(items):
        at = out * (6 * (i // cols)) + R * ((i % cols - (cols - 1) / 2) * cell[0]) - U * ((i // cols - (rows - 1) / 2) * cell[1]); put(o, team, at); put(floor, "neutral", at)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); made.append(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.sensor_fit = "VERTICAL"; cam.data.ortho_scale = rows * cell[1]; cam.data.clip_end = 100
    cam.location = Vector(centre) + out * 45; cam.rotation_euler = q.to_euler()
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(s); made.append(s); s.data.energy = 3.4; s.data.angle = 0.06
    s.rotation_euler = Vector((-0.379, 0.485, -0.788)).to_track_quat("-Z", "Y").to_euler()
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"].inputs; bg[0].default_value = (0.72, 0.82, 1, 1); bg[1].default_value = 0.75
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = False; sc.render.image_settings.color_mode = "RGB"; sc.render.resolution_x = int(cols * cell[0] / cell[1] * px); sc.render.resolution_y = rows * px
    path = os.path.join(SHOTS, name + ".png"); os.makedirs(os.path.dirname(path), exist_ok=True); sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    for o in made: bpy.data.objects.remove(o, do_unlink=True)
    for o, h in keep.items(): o.hide_render = h
    print("SHEET", path); return path

def turned(ob, deg): return copy(ob, Matrix.Rotation(math.radians(deg), 4, "Z"))

def review(frames, folder, team="blue", only=None):
    """Writes the standard review set to renders/<folder>/. only: any of "side", "game", "beauty", "small"."""
    want = lambda k: only is None or k in only; run = frames[:FRAMES]; S = lambda n: os.path.join(SHOTS, folder, n + ".png")
    if want("side"): sheet([(f, team) for f in run], folder + "/side")
    dirs = (("up", 0), ("down", 180), ("right", -90))
    if want("game"):
        made = [turned(run[i], a) for _, a in dirs for i in range(0, 16, 2)]
        sheet([(o, team) for o in made], folder + "/game", pitch=63, yaw=0, centre=(0, 0, 0.32), cell=(1.3, 1.24))
        for o in made: bpy.data.objects.remove(o, do_unlink=True)
    if want("beauty"):
        a, b, c = turned(run[13], 205), turned(frames[-2], 160), turned(frames[-1], 215)
        preview([(a, "blue", (0, 0))], folder + "/beauty", span=1.12, look=(0, 0, 0.42), size=(1000, 1000), pitch=22, samples=64)
        back = turned(run[5], 30); preview([(back, "gold", (0, 0))], folder + "/beauty_back", span=1.15, look=(0, 0, 0.40), size=(800, 800), pitch=30, samples=48)
        preview([(b, "red", (-0.55, 0)), (c, "purple", (0.55, 0))], folder + "/idle_fall", span=1.3, look=(0, 0, 0.42), size=(1300, 700), pitch=25, samples=48)
        for o in (a, b, c, back): bpy.data.objects.remove(o, do_unlink=True)
    if want("small"):
        crew = []; made = []
        for r, (d, a) in enumerate(dirs):
            for i, t in enumerate(("neutral", "blue", "red", "gold", "purple")):
                o = turned(run[(i * 3 + r) % 16], a); made.append(o); crew.append((o, t, (-1.8 + 0.9 * i, 0.95 - 0.95 * r)))
        for px in (60, 28):   # soldier height on screen; the pose covers about 0.72 units
            h = int(px / 0.72 * 3.4); big = preview(crew, folder + "/_big", span=3.4, look=(0, 0, 0.3), size=(int(h * 1.45) * 4, h * 4), samples=16)
            subprocess.run(["magick", big, "-resize", "25%", S("small_%d" % px)], check=True); os.remove(big)
            subprocess.run(["magick", S("small_%d" % px), "-filter", "point", "-resize", "300%" if px == 60 else "500%", S("small_%d_zoom" % px)], check=True)
        for o in made: bpy.data.objects.remove(o, do_unlink=True)
