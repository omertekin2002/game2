"""Keepfall art toolkit: modelling helpers, vertex paint, AO, FBX export and game-accurate previews.

Blender space: +X right, +Y away from the camera, +Z up. Faces that point to -Y face the player.
Colours are sRGB hex strings. All paint is per face corner in one attribute, "Col":
  rgb = paint, alpha = how much of the faction colour multiplies it (1 = faction cloth/roof, 0 = plain paint).
UV "Data": x = wind sway weight 0..1 (flags, leaves), y = glow 0..1 (windows, crystals, lava).
"""
import bpy, bmesh, math, random, os
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "Assets/Resources/Models")
SHOTS = os.path.expanduser("~/.t3/scratch/keepfall-art/renders")
TEAMS = dict(neutral="B3BACC", blue="2185FF", red="FF404A", gold="FFB814", purple="A854F2")

# Shared palette. Use these so that every asset looks like it came from one hand.
STONE, STONE_LIGHT, STONE_DARK, STONE_DEEP = "D9D5DE", "F3F0F2", "A7A3B5", "6E6A80"
WOOD, WOOD_LIGHT, WOOD_DARK = "9A6239", "C48A52", "5E3A26"
METAL, METAL_LIGHT, METAL_DARK, IRON = "B9C2D3", "EEF3FA", "7C869C", "3C4055"
GOLD, GOLD_LIGHT, GOLD_DARK = "FFC02E", "FFE38A", "C9801A"
SKIN, LEATHER, CLOTH_WHITE, DARK = "FFC79A", "7A4A2E", "FBF6EA", "2B2838"
WINDOW, MAGIC = "FFD873", "7DF3FF"
TEAM, TEAM_DARK, TEAM_LIGHT = ("FFFFFF", 1.0), ("B4B0C4", 1.0), ("FFFFFF", 0.78)   # (paint, faction mask)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def rgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
def shade(h, k):
    """k>1 lightens, k<1 darkens."""
    return "%02X%02X%02X" % tuple(int(max(0, min(1, c * k)) * 255) for c in rgb(h))
def mix(a, b, t): return "%02X%02X%02X" % tuple(int((x + (y - x) * t) * 255) for x, y in zip(rgb(a), rgb(b)))

def paint(ob, col, glow=0.0, sway=0.0):
    """Repaints a whole object."""
    c, mask = col if isinstance(col, tuple) else (col, 0.0)
    me = ob.data; c = (*rgb(c), mask)
    a = me.color_attributes.get("Col") or me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    uv = me.uv_layers.get("Data") or me.uv_layers.new(name="Data")
    for i in range(len(me.loops)):
        a.data[i].color_srgb = c; uv.data[i].uv = (sway, glow)
    me.color_attributes.active_color = a
    return ob

def paint_where(ob, test, col=None, glow=None, sway=None):
    """Repaints faces for which test(centre, normal) is true (object space)."""
    a = ob.data.color_attributes["Col"]; uv = ob.data.uv_layers["Data"]
    for p in ob.data.polygons:
        if not test(p.center, p.normal): continue
        for i in p.loop_indices:
            if col is not None:
                q, m = col if isinstance(col, tuple) else (col, 0.0); a.data[i].color_srgb = (*rgb(q), m)
            u = uv.data[i].uv; uv.data[i].uv = (u[0] if sway is None else sway, u[1] if glow is None else glow)
    return ob

def gradient(ob, low=0.8, high=1.06, z0=None, z1=None):
    """Darkens the bottom and lifts the top. The cheapest way to make a form read."""
    a = ob.data.color_attributes["Col"]; vs = ob.data.vertices; zs = [v.co.z for v in vs]
    z0 = min(zs) if z0 is None else z0; z1 = max(zs) if z1 is None else z1
    for l in ob.data.loops:
        t = max(0, min(1, (vs[l.vertex_index].co.z - z0) / max(1e-5, z1 - z0))); k = low + (high - low) * t
        c = a.data[l.index].color_srgb; a.data[l.index].color_srgb = (min(1, c[0] * k), min(1, c[1] * k), min(1, c[2] * k), c[3])
    return ob

def _object(bm, name, col, at, rot, glow, sway, smooth):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    me.transform(Matrix.Translation(at) @ Euler([math.radians(r) for r in rot]).to_matrix().to_4x4()); me.update()
    if smooth:
        for p in me.polygons: p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(38))
    return paint(ob, col, glow, sway)

def _bevel(bm, amount, segments=1):
    if amount > 0:
        es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30)]
        bmesh.ops.bevel(bm, geom=es, offset=amount, segments=segments, affect="EDGES", clamp_overlap=True)

def box(size, at=(0, 0, 0), col=STONE, rot=(0, 0, 0), bevel=0.02, taper=1.0, glow=0, sway=0):
    """Bevelled box centred on `at`. taper scales the top face."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if v.co.z > 0 else 1; v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    _bevel(bm, min(bevel, min(size) * 0.45)); return _object(bm, "box", col, at, rot, glow, sway, False)

def cyl(r0, r1, h, at=(0, 0, 0), col=STONE, sides=12, rot=(0, 0, 0), bevel=0.0, glow=0, sway=0, smooth=True):
    """Frustum whose BASE centre is `at`; r0 at the bottom, r1 on top (0 = cone)."""
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r0, radius2=max(r1, 1e-4), depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, h / 2)); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=5e-4)
    _bevel(bm, bevel); return _object(bm, "cyl", col, at, rot, glow, sway, smooth)

def lathe(profile, at=(0, 0, 0), col=STONE, sides=16, rot=(0, 0, 0), glow=0, sway=0, smooth=True):
    """Spins [(radius, z), ...] listed from bottom to top."""
    bm = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides): bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1]); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    return _object(bm, "lathe", col, at, rot, glow, sway, smooth)

def ball(r, at=(0, 0, 0), col=STONE, scale=(1, 1, 1), detail=2, rot=(0, 0, 0), glow=0, sway=0, smooth=True):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=r)
    for v in bm.verts: v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return _object(bm, "ball", col, at, rot, glow, sway, smooth)

def prism(points, depth, at=(0, 0, 0), col=STONE, rot=(0, 0, 0), bevel=0.0, glow=0, sway=0):
    """Extrudes a counter-clockwise (x, z) outline along Y, centred. Good for blades, shields, gables and banners."""
    bm = bmesh.new(); f = [bm.verts.new((x, -depth / 2, z)) for x, z in points]; b = [bm.verts.new((x, depth / 2, z)) for x, z in points]
    n = len(points); bm.faces.new(f); bm.faces.new(b[::-1])
    for i in range(n): bm.faces.new((f[(i + 1) % n], f[i], b[i], b[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); _bevel(bm, bevel); return _object(bm, "prism", col, at, rot, glow, sway, False)

def tube(points, radius, col=WOOD, sides=6, taper=1.0, glow=0, sway=0):
    """Round tube through 3D points, e.g. limbs, ropes, branches."""
    bm = bmesh.new(); pts = [Vector(p) for p in points]; rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); q = d.to_track_quat("Z", "Y")
        r = radius * (1 + (taper - 1) * i / max(1, len(pts) - 1))
        rings.append([bm.verts.new(p + q @ Vector((r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides), 0))) for k in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides): bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1]); return _object(bm, "tube", col, (0, 0, 0), (0, 0, 0), glow, sway, True)

def ring(count, radius, make, start=0.0):
    """Calls make(position, angle_degrees) around a circle; returns the objects."""
    return [make(Vector((radius * math.cos(a), radius * math.sin(a), 0)), math.degrees(a)) for a in (start + 2 * math.pi * i / count for i in range(count))]

# ---- shared architectural parts: use these on every building ----

def plinth(tier=1):
    """The common foundation (radius 0.72). Every tower stands on it, so towers share one footprint."""
    o = [lathe([(0.72, 0), (0.72, 0.06), (0.66, 0.13), (0.60, 0.14)], col=STONE_DARK, sides=20)]
    if tier >= 3: o.append(lathe([(0.715, 0.035), (0.735, 0.05), (0.735, 0.07), (0.70, 0.085)], col=GOLD, sides=20))
    return o

def crenels(count, radius, z, size=0.13, col=STONE_LIGHT):
    return ring(count, radius, lambda p, a: box((size * 0.75, size, size * 1.05), (p.x, p.y, z + size * 0.5), col, (0, 0, a), 0.018))

def cone_roof(r, h, at, rows=4, col=TEAM, sides=14):
    """Tiled roof: stepped rows with a shadowed lip, faction coloured, gold finial."""
    prof = []
    for i in range(rows):
        t0, t1 = i / rows, (i + 1) / rows
        prof += [(r * (1 - t0) * (1.0 if i == 0 else 1.07), h * t0), (r * (1 - t1) + 0.004, h * t1)]
    o = lathe(prof, at, col, sides); gradient(o, 0.80, 1.0)
    return [o, ball(0.045, (at[0], at[1], at[2] + h + 0.02), GOLD, detail=1)]

def window(at, face_deg=-90, w=0.10, h=0.17, lit=True):
    """Arched window with a stone frame; face_deg is the outward heading (-90 looks at the player)."""
    a = math.radians(face_deg); out = Vector((math.cos(a), math.sin(a), 0)); rot = (0, 0, face_deg + 90)
    arch = lambda w, h: [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.6), (w * 0.3, h * 0.88), (0, h), (-w * 0.3, h * 0.88), (-w / 2, h * 0.6)]
    p = Vector(at); return [prism(arch(w * 1.5, h * 1.28), 0.05, p - Vector((0, 0, h * 0.13)), STONE_LIGHT, rot),
                            prism(arch(w, h), 0.05, p + out * 0.012, WINDOW if lit else DARK, rot, glow=0.9 if lit else 0)]

def door(at, w=0.24, h=0.34):
    p = Vector(at); arch = lambda w, h: [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.65), (w * 0.3, h * 0.9), (0, h), (-w * 0.3, h * 0.9), (-w / 2, h * 0.65)]
    o = [prism(arch(w * 1.4, h * 1.18), 0.08, p, STONE_LIGHT), prism(arch(w, h), 0.08, p + Vector((0, -0.015, 0)), WOOD)]
    return o + [box((w * 0.95, 0.02, 0.025), p + Vector((0, -0.06, h * k)), IRON, bevel=0.004) for k in (0.25, 0.6)]

def flag(at, height=0.5, w=0.34, h=0.2, col=TEAM):
    """Pole with a pennant that waves in the wind shader."""
    x, y, z = at; o = [cyl(0.016, 0.014, height, at, WOOD_DARK, 6), ball(0.028, (x, y, z + height), GOLD, detail=1)]
    n = 6; pts = [(w * i / n, -h / 2 + h * 0.18 * i / n) for i in range(n + 1)] + [(w * 0.72, 0)] + [(w * i / n, h / 2 - h * 0.18 * i / n) for i in range(n, -1, -1)]
    f = prism(pts, 0.014, (x + 0.012, y, z + height - h * 0.62), col); uv = f.data.uv_layers["Data"]
    for l in f.data.loops: uv.data[l.index].uv = (max(0, min(1, (f.data.vertices[l.vertex_index].co.x - x) / w)), 0)
    return o + [f]

# ---- assembly ----

def flat(items):
    out = []
    for i in items: out += flat(i) if isinstance(i, (list, tuple)) else [i]
    return out

def join(parts, name):
    """Joins objects (nested lists welcome) into one mesh object with its origin at the world origin."""
    parts = flat(parts); bpy.ops.object.select_all(action="DESELECT")
    for p in parts: p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name; return o

def transform(ob, matrix):
    ob.data.transform(matrix); ob.data.update(); return ob

def copy(ob, matrix=None):
    c = ob.copy(); c.data = ob.data.copy(); bpy.context.scene.collection.objects.link(c)
    return transform(c, matrix) if matrix is not None else c

def ao(ob, strength=0.55, dist=0.5, rays=28, ground=True, others=()):
    """Bakes ambient occlusion into the vertex paint. Call once on the joined object, last."""
    rnd = random.Random(1); dirs = []
    while len(dirs) < rays:
        v = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
        if v.length > 1e-3: dirs.append(v.normalized())
    dg = bpy.context.evaluated_depsgraph_get(); trees = [BVHTree.FromObject(o, dg) for o in (ob, *others)]
    me = ob.data; a = me.color_attributes["Col"]; cache = {}
    normals = [Vector(n.vector) for n in me.corner_normals]
    for l in me.loops:
        n = normals[l.index]; key = (l.vertex_index, round(n.x, 1), round(n.y, 1), round(n.z, 1))
        if key not in cache:
            p = me.vertices[l.vertex_index].co + n * 0.006; occ = 0; tot = 0
            for d in dirs:
                w = d.dot(n)
                if w < 0: d = -d; w = -w
                tot += w; hit = min((h[3] for h in (t.ray_cast(p, d, dist) for t in trees) if h[3] is not None), default=None)
                if ground and d.z < -1e-3 and p.z > 0 and -p.z / d.z < (dist if hit is None else hit): hit = -p.z / d.z
                if hit is not None: occ += w * (1 - hit / dist)
            cache[key] = 1 - strength * min(1, occ / max(tot, 1e-5) * 1.5)
        k = cache[key]; c = a.data[l.index].color_srgb
        a.data[l.index].color_srgb = (c[0] * (0.25 * k * k + 0.75 * k), c[1] * k, min(1, c[2] * (k + (1 - k) * 0.22)), c[3])
    return ob

def tris(ob): return sum(len(p.vertices) - 2 for p in ob.data.polygons)

def export(objs, path):
    """Writes objects to Models/<path>.fbx. Object names become Unity mesh names."""
    path = os.path.join(MODELS, path + ".fbx"); os.makedirs(os.path.dirname(path), exist_ok=True); bpy.ops.object.select_all(action="DESELECT")
    for o in flat([objs]):
        assert o.data.color_attributes.get("Col") and o.data.uv_layers.get("Data"), o.name + " is missing paint"
        o.data.name = o.name; o.select_set(True); print("EXPORT %s/%s tris=%d dims=%s" % (os.path.basename(path), o.name, tris(o), tuple(round(d, 2) for d in o.dimensions)))
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, axis_forward="Z", axis_up="Y", bake_space_transform=True,
        apply_scale_options="FBX_SCALE_ALL", colors_type="SRGB", mesh_smooth_type="OFF", use_triangles=True, add_leaf_bones=False, bake_anim=False)

# ---- previews that match the in-game camera and light ----

def _material(team):
    m = bpy.data.materials.new("kf"); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.6
    at = t.nodes.new("ShaderNodeVertexColor"); at.layer_name = "Col"; mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
    uv = t.nodes.new("ShaderNodeUVMap"); uv.uv_map = "Data"; sp = t.nodes.new("ShaderNodeSeparateXYZ"); L = t.links.new
    r, g, bl = rgb(TEAMS[team]); lin = lambda c: ((c + 0.055) / 1.055) ** 2.4 if c > 0.04 else c / 12.92
    mx.inputs[7].default_value = (lin(r), lin(g), lin(bl), 1); L(at.outputs["Color"], mx.inputs[6]); L(at.outputs["Alpha"], mx.inputs[0])
    L(mx.outputs[2], b.inputs["Base Color"]); L(mx.outputs[2], b.inputs["Emission Color"]); L(uv.outputs["UV"], sp.inputs[0])
    mul = t.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 1.6; L(sp.outputs[1], mul.inputs[0]); L(mul.outputs[0], b.inputs["Emission Strength"])
    return m

def preview(objs, name, team="blue", span=3.2, look=(0, 0, 0.8), size=(640, 640), pitch=63, yaw=0, ground="A5E082", samples=24, transparent=False):
    """Renders renders/<name>.png. Default pitch 63 is the exact in-game angle; span is the visible height in units.
    objs: an object, a list of objects, or a list of (object, team, (x, y)) to line things up. ground=None for no floor."""
    sc = bpy.context.scene; made = []; keep = {o: o.hide_render for o in sc.objects}
    for o in sc.objects: o.hide_render = True
    for it in objs if isinstance(objs, list) else [objs]:
        o, t, p = it if isinstance(it, tuple) else (it, team, None)
        c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c); c.hide_render = False
        if p: c.location = (p[0], p[1], 0)
        c.data.materials.clear(); c.data.materials.append(_material(t)); made.append(c)
    if ground:
        g = box((60, 60, 0.02), (0, 0, -0.012), ground, bevel=0); g.data.materials.append(_material("neutral")); made.append(g)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); made.append(cam); sc.camera = cam
    cam.data.sensor_fit = "VERTICAL"; cam.data.angle = math.radians(32); cam.data.clip_end = 500
    d = span / 2 / math.tan(math.radians(16)); p, y = math.radians(pitch), math.radians(yaw)
    cam.location = Vector(look) + Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))) * d
    cam.rotation_euler = (Vector(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(s); made.append(s)
    s.data.energy = 3.4; s.data.angle = 0.06; s.rotation_euler = Vector((-0.379, 0.485, -0.788)).to_track_quat("-Z", "Y").to_euler()
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.72, 0.82, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.75
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = transparent; sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.render.resolution_x, sc.render.resolution_y = size; path = os.path.join(SHOTS, name + ".png"); os.makedirs(os.path.dirname(path), exist_ok=True)
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    for o in made: bpy.data.objects.remove(o, do_unlink=True)
    for o, h in keep.items(): o.hide_render = h
    print("PREVIEW", path); return path
