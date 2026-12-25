"""KEEPFALL wordmark. Run: Art/kfrun Art/ui/logo.py [--draft]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from castle import *
D = "--draft" in sys.argv; reset()
face = lambda z0, z1: mat("FFE94E", 0.25, 0.05, coat=.35, rim=.35, rimcol="FFB020", low="FF9408", z=(z0, z1))
W, SC, x, gap = "KEEPFALL", [1.36, 1.12, 1.03, 1.0, 1.0, 1.03, 1.12, 1.36], 0, .10; items = []
for ch, s in zip(W, SC):
    c = letter(ch, 1.6 * s); xs = [p[0] for q in c for p in q]; zs = [p[1] for q in c for p in q]; items.append((c, x - min(xs), (max(xs) - min(xs)) / 2, min(zs), max(zs))); x += max(xs) - min(xs) + gap
total = x - gap; every = []; fill = []
for c, dx, hw, z0, z1 in items:
    ox = dx - total / 2; cx = ox + min(p[0] for q in c for p in q) + hw; cz = -.013 * cx * cx; a = -math.radians(cx * 1.3); mz = (z0 + z1) / 2
    g = [[(cx + (p[0] + ox - cx) * math.cos(a) - (p[1] - mz) * math.sin(a), cz + (p[0] + ox - cx) * math.sin(a) + (p[1] - mz) * math.cos(a)) for p in q] for q in c]; every += g; b = [(ox + min(p[0] for q in c for p in q), z0), (cx * 2 - ox - min(p[0] for q in c for p in q), z0), (cx * 2 - ox - min(p[0] for q in c for p in q), z1), (ox + min(p[0] for q in c for p in q), z1)]; h = (z1 - z0) / 2
    big = max(c, key=len); cw = sum(u[0] * v[1] - v[0] * u[1] for u, v in zip(big, big[1:] + big[:1])) < 0  # solid block behind each letter, wound like the glyph
    b = [(x_ + math.copysign(.037, cx - x_), z_ + math.copysign(.041, mz - z_)) for x_, z_ in b]  # inset: no edges coincide with the glyph
    b = [(cx + (x_ - cx) * math.cos(a) - (z_ - mz) * math.sin(a), cz + (x_ - cx) * math.sin(a) + (z_ - mz) * math.cos(a)) for x_, z_ in b]
    if c is not items[-1][0]: fill.append(b[::-1] if cw else b)
    slab(g, .30, face(cz - h * .75, cz + h * .75), .07, (0, -.36, 0), odd=False, grow=-.005, step=.013)
st = .03 if D else .018
slab(every, .56, mat("D9560A", .5, coat=.1, rim=.15, rimcol="C04A08"), .04, (0, 0, 0), odd=False, grow=.012, step=st)
slab(every, .50, mat(NAVY, .5, coat=.2, rim=0), .04, (0, .12, 0), odd=False, grow=.075, step=st)
slab(every + fill, .66, mat("2A84FF", .32, rim=.4, rimcol="3E8CFF", low="1748C4", z=(-1, .9)), .08, (0, .26, 0), odd=False, grow=.20, step=st)
slab(every + fill, .50, mat("FFB414", .4, .05, coat=.2, rim=.35, rimcol="FF9A10"), .05, (0, .42, 0), odd=False, grow=.255, step=st)
pose(crown3d(), (0, 1.0, .86), (0, 0, 0), .78)
use(ball(.70, (0, 1.0, 1.10), scale=(1, 1, .8), detail=5), mat("E62A3E", .5, rim=.4, rimcol="FF9A8A"))
for s in (-1, 1):
    pose(sword(), (-s * .30, 1.9 + .2 * s, .52), (0, s * 60, 0), 1.35)
    pose(turret(1.62, .50), (s * 2.62, 1.3, .22), (0, s * 6, 0), .80)
im = shoot("Logo", cam=(0, -9, -1.5), look=(0, 0, .78), span=5.0, size=(1100, 630) if D else (2200, 1260), samples=24 if D else 80, fov=20, scale=1.5, world=.6)
k = 1 if D else 2; im = trim(punch(im, 1.12)); f = (1600 * k - 2 * 13 * k) / im.width; im = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
im = trim(outline(im, 13 * k, 10 * k)); im = im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS); im.save(os.path.join(PROOF if D else OUT, "Logo.png")); print("LOGO", im.size)
for c, n in (("#22264D", "navy"), ("#7DBB63", "field")): b = Image.new("RGBA", (1700, im.height + 100), c); b.alpha_composite(im, (50, 50)); b.convert("RGB").save(os.path.join(PROOF, "logo_%s.png" % n))
