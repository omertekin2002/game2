"""Icon studio for Keepfall UI art: glossy toy materials, a fixed light rig and the shared navy outline finish."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kf import *
import kf
from finish import *

ONLY = [a for a in sys.argv[1:] if not a.startswith("-")]

def lin(h): return tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04 else c / 12.92 for c in rgb(h))

def mat(col, rough=0.32, metal=0.0, coat=0.6, rim=0.35, glow=0.0, rimcol=None, low=None, z=(0, 1)):
    """Glossy toy paint. rim adds a stylised edge light; low = colour at world height z[0], blending to col at z[1]."""
    m = bpy.data.materials.new("ui"); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; L = t.links.new; I = b.inputs
    I["Base Color"].default_value = (*lin(col), 1); I["Roughness"].default_value = rough; I["Metallic"].default_value = metal
    I["Coat Weight"].default_value = coat; I["Coat Roughness"].default_value = 0.12
    if low:
        g = t.nodes.new("ShaderNodeNewGeometry"); s = t.nodes.new("ShaderNodeSeparateXYZ"); L(g.outputs["Position"], s.inputs[0])
        mr = t.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value, mr.inputs[2].default_value = z; L(s.outputs[2], mr.inputs[0])
        mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = (*lin(low), 1); mx.inputs[7].default_value = (*lin(col), 1)
        L(mr.outputs[0], mx.inputs[0]); L(mx.outputs[2], I["Base Color"])
    if glow: I["Emission Color"].default_value = (*lin(col), 1); I["Emission Strength"].default_value = glow
    elif rim:
        lw = t.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.35; p = t.nodes.new("ShaderNodeMath"); p.operation = "POWER"; p.inputs[1].default_value = 2.5
        k = t.nodes.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = rim
        L(lw.outputs["Facing"], p.inputs[0]); L(p.outputs[0], k.inputs[0]); L(k.outputs[0], I["Emission Strength"])
        I["Emission Color"].default_value = (*lin(rimcol or mix(col, "FFFFFF", 0.45)), 1)
    return m

def use(ob, m):
    ob.data.materials.clear(); ob.data.materials.append(m); return ob

def soft(ob, m, w=0.03, seg=5, angle=35):
    """Fat rounded bevel plus smooth shading on any kf primitive."""
    if w:
        d = ob.modifiers.new("b", "BEVEL"); d.width = w; d.segments = seg; d.limit_method = "ANGLE"; d.angle_limit = math.radians(angle); d.harden_normals = False
    for p in ob.data.polygons: p.use_smooth = True
    if not w: ob.data.set_sharp_from_angle(angle=math.radians(40))
    return use(ob, m)

def arcs(pts, r, n=14):
    """Rounds the corners of a closed 2D outline. r is a number or a list with one radius per corner."""
    out = []; N = len(pts)
    for i in range(N):
        p, a, b = Vector(pts[i]), Vector(pts[i - 1]), Vector(pts[(i + 1) % N]); R = r[i] if isinstance(r, (list, tuple)) else r
        u, v = (a - p), (b - p); la, lb = u.length, v.length; u.normalize(); v.normalize(); d = min(R, la * 0.48, lb * 0.48)
        for k in range(n + 1):
            t = k / n; q = (p + u * d) * (1 - t) ** 2 + p * 2 * t * (1 - t) + (p + v * d) * t * t; out.append((q.x, q.y))
    return out

def circle(r, n=180, at=(0, 0), sx=1): return [(at[0] + sx * r * math.cos(2 * math.pi * i / n), at[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
def star(R, r, n=5): return [((R if i % 2 == 0 else r) * math.sin(math.pi * i / n), (R if i % 2 == 0 else r) * math.cos(math.pi * i / n)) for i in range(2 * n)]

def _inside(P, segs, odd):
    """Even-odd or non-zero winding test for points P (n, 2)."""
    w = np.zeros(len(P), int)
    for i in range(0, len(P), 4000):
        q = P[i:i + 4000, None]; a, b = segs[None, :, 0], segs[None, :, 1]; up = (a[..., 1] <= q[..., 1]) & (b[..., 1] > q[..., 1]); dn = (a[..., 1] > q[..., 1]) & (b[..., 1] <= q[..., 1])
        c = (b[..., 0] - a[..., 0]) * (q[..., 1] - a[..., 1]) - (q[..., 0] - a[..., 0]) * (b[..., 1] - a[..., 1]); w[i:i + 4000] = ((up & (c > 0)).astype(int) - (dn & (c < 0)).astype(int)).sum(1)
    return (w % 2 != 0) if odd else (w != 0)

def _nearest(P, segs):
    out = np.zeros_like(P); a = segs[:, 0]; d = segs[:, 1] - a; dd = np.maximum((d * d).sum(1), 1e-12)
    for i in range(0, len(P), 4000):
        q = P[i:i + 4000, None]; t = np.clip(((q - a) * d).sum(-1) / dd, 0, 1); c = a + t[..., None] * d; k = ((q - c) ** 2).sum(-1).argmin(1); out[i:i + 4000] = c[np.arange(len(k)), k]
    return out

def slab(contours, depth, m, bevel=0.03, at=(0, 0, 0), rot=(0, 0, 0), grow=0.0, odd=True, step=None):
    """Puffy extrusion of (x, z) outlines facing the player; extra contours cut holes. Built from a distance field with exact
    normals, so any bevel, overlap or offset stays clean."""
    if isinstance(contours[0][0], (int, float)): contours = [contours]
    segs = []
    for c in contours:
        p = np.array(c, float); q = np.roll(p, -1, 0)
        for u, v in zip(p, q):
            n = 1 if odd else max(1, int(np.hypot(*(v - u)) / .03)); t = np.linspace(0, 1, n + 1)[:, None]; e = u + (v - u) * t; segs += [(e[i], e[i + 1]) for i in range(n) if np.hypot(*(e[i + 1] - e[i])) > 1e-7]
    segs = full = np.array(segs)
    if not odd:  # drop edges buried inside overlapping strokes
        mid = segs.mean(1); d = segs[:, 1] - segs[:, 0]; nn = np.stack([-d[:, 1], d[:, 0]], 1) / np.hypot(d[:, 0], d[:, 1])[:, None] * 2e-4; segs = segs[_inside(mid + nn, segs, False) != _inside(mid - nn, segs, False)]
    lo, hi = segs.min((0, 1)) - max(grow, 0) - .01, segs.max((0, 1)) + max(grow, 0) + .01; h = step or max((hi - lo).max() / 170, .004); nx, ny = (np.ceil((hi - lo) / h).astype(int) + 2)
    gx, gy = np.meshgrid(lo[0] - h / 2 + np.arange(nx) * h, lo[1] - h / 2 + np.arange(ny) * h, indexing="ij"); P = np.stack([gx.ravel(), gy.ravel()], 1); C = _nearest(P, segs); ins = _inside(P, full, odd)
    v = C - P; r = np.hypot(v[:, 0], v[:, 1]); out = v / np.maximum(r, 1e-9)[:, None] * np.where(ins, 1, -1)[:, None]; dist = np.where(ins, r, -r) + grow
    pos = dist > 0; idx = np.arange(nx * ny).reshape(nx, ny); quad = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4); quad = quad[pos[quad].any(1)]
    P = np.where(pos[:, None], P, P + out * dist[:, None]); dist = np.maximum(dist, 0); bevel = max(min(bevel, depth / 2), .004)
    s = np.clip(1 - dist / bevel, 0, 1); k = np.sqrt(1 - s * s); y = -(depth / 2 - bevel + bevel * k); N = np.stack([out[:, 0] * s, -k, out[:, 1] * s], 1)
    used, inv = np.unique(quad, return_inverse=True); quad = inv.reshape(-1, 4); n = len(used); F = np.stack([P[used, 0], y[used], P[used, 1]], 1); N = N[used]; B = F * (1, -1, 1); NB = N * (1, -1, 1)
    cnt = {}
    for f in quad:
        for i in range(4): e = (f[i], f[(i + 1) % 4]); cnt[e] = cnt.get(e, 0) + 1
    wall = [(b_, a_, a_ + n, b_ + n) for (a_, b_) in cnt if (b_, a_) not in cnt]
    me = bpy.data.meshes.new("slab"); me.from_pydata(np.vstack([F, B]).tolist(), [], quad.tolist() + (quad[:, ::-1] + n).tolist() + [tuple(int(x) for x in w) for w in wall]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update()
    me.normals_split_custom_set_from_vertices(np.vstack([N, NB]).tolist()); me.materials.append(m); o = bpy.data.objects.new("slab", me); bpy.context.scene.collection.objects.link(o)
    o.matrix_world = Matrix.Translation(at) @ Euler([math.radians(q) for q in rot]).to_matrix().to_4x4(); return o

def letter(ch, size):
    """Font outline as (x, z) contours."""
    from mathutils.geometry import interpolate_bezier as bez
    c = bpy.data.curves.new("txt", "FONT"); c.font = bpy.data.fonts.load(os.path.join(ROOT, "Assets/Resources/Fonts/LilitaOne.ttf"), check_existing=True); c.body = ch; c.size = size
    o = bpy.data.objects.new("txt", c); bpy.context.scene.collection.objects.link(o); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.convert(target="CURVE"); o = bpy.context.view_layer.objects.active; out = []
    for s in o.data.splines:
        b = s.bezier_points; pts = []
        for i in range(len(b)): p, q = b[i], b[(i + 1) % len(b)]; pts += [(v.x, v.y) for v in bez(p.co, p.handle_right, q.handle_left, q.co, 12)[:-1]]
        out.append(pts)
    bpy.data.objects.remove(o, do_unlink=True); return out

def pose(items, at=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Moves a finished group as one."""
    M = Matrix.Translation(at) @ Euler([math.radians(r) for r in rot]).to_matrix().to_4x4() @ Matrix.Scale(scale, 4)
    bpy.context.view_layer.update()
    for o in flat([items]): o.matrix_world = M @ o.matrix_world
    return items

def light(at, look, energy, size, col="FFFFFF"):
    l = bpy.data.lights.new("a", "AREA"); l.energy = energy; l.size = size; l.color = lin(col); o = bpy.data.objects.new("a", l)
    bpy.context.scene.collection.objects.link(o); o.location = at; o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); return o

def gpu():
    try:
        p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "METAL"; p.get_devices()
        for d in p.devices: d.use = d.type == "METAL"
        return any(d.use for d in p.devices)
    except Exception as e: print("no gpu", e); return False

def shoot(name, cam=(0, -7, 1.6), look=(0, 0, 0), span=2.6, size=(900, 900), samples=64, fov=22, roll=0, rig=True, world=0.55, scale=1.0):
    """Renders the scene with alpha; returns a Pillow image. span = visible height at the look point."""
    sc = bpy.context.scene; c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(c); sc.camera = c
    c.data.sensor_fit = "VERTICAL"; c.data.angle = math.radians(fov); d = (Vector(cam) - Vector(look)).normalized() * (span / 2 / math.tan(math.radians(fov / 2)))
    c.location = Vector(look) + d; c.rotation_euler = ((-d).to_track_quat("-Z", "Y") @ Euler((0, 0, math.radians(roll))).to_quaternion()).to_euler()
    if rig:
        k = scale
        light((2.6 * k, -4.5 * k, 5 * k), look, 330 * k * k, 2.2 * k, "FFF3DC"); light((-4.5 * k, -3.5 * k, 1.5 * k), look, 90 * k * k, 3 * k, "BFD4FF")
        light((0.5 * k, -7 * k, 1.5 * k), look, 175 * k * k, 3 * k, "FFF6E6")
        light((-3 * k, 3 * k, 3.5 * k), look, 380 * k * k, 1.5 * k, "CFE4FF"); light((3.5 * k, 2.5 * k, 0.5 * k), look, 200 * k * k, 1.5 * k, "FFE2B0")
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; t = w.node_tree; bg = t.nodes["Background"]; bg.inputs[1].default_value = world
    tc = t.nodes.new("ShaderNodeTexCoord"); s = t.nodes.new("ShaderNodeSeparateXYZ"); r = t.nodes.new("ShaderNodeValToRGB"); mr = t.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = -1
    t.links.new(tc.outputs["Generated"], s.inputs[0]); t.links.new(s.outputs[2], mr.inputs[0]); t.links.new(mr.outputs[0], r.inputs[0]); t.links.new(r.outputs[0], bg.inputs[0])
    e = r.color_ramp.elements; e[0].color = (*lin("5A5C9A"), 1); e[0].position = 0.3; e[1].color = (*lin("FFFFFF"), 1); e[1].position = 0.8
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU" if gpu() else "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"; sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x, sc.render.resolution_y = size; p = os.path.join(PROOF, "raw", name + ".png"); os.makedirs(os.path.dirname(p), exist_ok=True)
    sc.render.filepath = p; bpy.ops.render.render(write_still=True); return Image.open(p).convert("RGBA")

