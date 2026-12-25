"""Hero castle parts shared by the logo and the app icon."""
from icons import *

def stone(): return mat("E9E6F2", 0.5, coat=0.3, rim=0.3, rimcol="FFFFFF", low="A9A6CC", z=(0, 2.6))
def bluestone(z=(0, 2.6)): return mat("2F86FF", 0.42, coat=0.45, rim=0.45, rimcol="8FD4FF", low="1650C8", z=z)
def cone(r, h, m, at=(0, 0, 0), rows=4):
    p = []
    for i in range(rows): a, b = i / rows, (i + 1) / rows; p += [(r * (1 - a) * (1.0 if i == 0 else 1.09), h * a - (0.03 if i else 0)), (r * (1 - a) * (1.0 if i == 0 else 1.09), h * a + 0.05), (r * (1 - b) + 0.004, h * b)]
    return soft(lathe(p, at, sides=48), m, 0.02, 3)
def turret(h=2.0, r=0.42, roof=None, body=None):
    b = body or stone(); o = [soft(lathe([(r * 1.1, 0), (r, h * .5), (r * .96, h - .35), (r * 1.28, h - .12), (r * 1.28, h)], sides=48), b, 0.03)]
    o.append(cone(r * 1.45, r * 2.9, roof or bluestone((h, h + r * 2.9)), (0, 0, h - .02))); o.append(soft(ball(r * .24, (0, 0, h + r * 2.95), detail=4), gold(), 0))
    o.append(slab(arcs([(-r * .22, h * .55), (r * .22, h * .55), (r * .22, h * .78), (-r * .22, h * .78)], r * .2), .12, dark(), .02, (0, -r * 1.0, 0))); return o
def hero_keep(col="blue", eyes=True):
    """Radius about 1.2, 3.9 high. Stout tapered tower wearing a giant crown."""
    red_ = col == "red"; body = mat("FF4038", 0.42, coat=.45, rim=.45, rimcol="FFB08A", low="A81230", z=(0, 2.4)) if red_ else bluestone((0, 2.4)); lt = mat("FF7A66" if red_ else "62AEFF", 0.4, rim=.4, rimcol="FFD0C0" if red_ else "C8ECFF")
    o = [soft(lathe([(1.36, -1.0), (1.22, 0.0), (1.06, 0.9), (1.02, 1.75), (1.22, 2.05)], sides=96), body, 0.02)]
    o.append(soft(lathe([(1.0, 2.0), (1.30, 2.06), (1.32, 2.36), (1.0, 2.36)], sides=96), stone(), 0.05))
    for a, z, w in [(-150, .55, .34), (-128, 1.55, .3), (-140, 1.28, .26), (-52, 1.55, .3), (-38, 1.25, .3), (-30, .5, .34), (-45, .22, .3), (-135, .20, .3), (-24, 1.7, .26), (-158, 1.0, .3)]:
        r = 1.02 + .16 * max(0, 1 - z / 1.3) ** 1.3; p = (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z); o.append(soft(box((w, .16, .19), p, rot=(0, 0, a + 90), bevel=0), lt, .05))
    o += ring(12, 1.17, lambda p, a: soft(box((.22, .18, .30), (p.x, p.y, 1.92), rot=(0, 0, a), bevel=0), stone(), .05), start=-math.pi / 2)
    glow = mat("FFE45C", glow=1.35)
    if eyes:
        for s in (-1, 1):  # slanted slit windows: a stern face without drawing one
            q = arcs([(-.27, -.10), (.24, -.19), (.27, .03), (-.29, .25)], .08); q = q if s == -1 else [(-x, z) for x, z in q][::-1]
            f = [slab(q, .16, glow, .02), slab(q, .10, dark(), .03, (0, .02, 0), grow=.075)]; pose(f, (s * .44, -1.02, 1.38), (0, 0, s * 20), 1.15)
    arch = [(-.42, -.6), (.42, -.6), (.42, .42), (.27, .74), (0, .86), (-.27, .74), (-.42, .42)]
    o.append(slab(arcs(arch, .08), .34, gold(), .07, (0, -1.13, .02), (6, 0, 0), grow=.13)); o.append(slab(arcs(arch, .08), .36, dark(), .02, (0, -1.16, .02), (6, 0, 0)))
    for x in (-.24, 0, .24): o.append(soft(box((.075, .08, 1.35), (x, -1.38 + .0, .08), rot=(6, 0, 0), bevel=0), steel(), .02))
    for z in (.10, .44): o.append(soft(box((.82, .07, .075), (0, -1.38 + z * .1, z), rot=(6, 0, 0), bevel=0), steel(), .02))
    o += pose(crown3d(), (0, 0, 2.44), (0, 0, 0), 1.24)
    o.append(use(ball(1.12, (0, 0, 2.6), scale=(1, 1, 1.05), detail=5), mat("E62A3E" if not red_ else "7A1030", .55, rim=.4, rimcol="FF9A8A")))
    return o
