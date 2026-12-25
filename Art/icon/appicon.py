"""App icon concepts and final. Run: Art/kfrun Art/icon/appicon.py A B C (drafts) or  final A"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui"))
from castle import *
FINAL = "final" in sys.argv; N = 1024

def burst(cx, cy, stops, rays=16, k=.16, twist=.12, rot=0.0):
    """Radial gradient with soft-edged sun rays, supersampled."""
    S = N * 2; y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S; dx, dy = x - cx, y - cy; r = np.hypot(dx, dy); a = np.arctan2(dy, dx) + r * twist + rot
    ds, cs = zip(*stops); im = np.dstack([np.interp(r, ds, [rgb(c)[i] for c in cs]) for i in range(3)])
    w = np.clip(np.sin(a * rays) * r * S / rays / 2 + .5, 0, 1) * np.clip((r - .10) / .3, 0, 1); im = im + (1 - im) * (w * k)[..., None] * np.array((1, .85, .45)); im *= (1 - .45 * np.clip((r - .55) / .45, 0, 1) ** 1.5)[..., None]
    return Image.fromarray((np.clip(im, 0, 1) * 255).astype("uint8")).resize((N, N), Image.LANCZOS).convert("RGBA")
WARM = [(0, "FFF3A0"), (.16, "FFD23E"), (.40, "FF8A1C"), (.68, "E03A1E"), (1, "8E1230")]
WARM_RED = [(0, "FFE070"), (.18, "FFAE28"), (.42, "F4561C"), (.7, "C01E2C"), (1, "6A0C34")]

def comp(im, bg, line=13, halo="FFF2B0"):
    k = round(N * .955); q = punch(im, 1.15, 1.08).resize((k, k), Image.LANCZOS); im = Image.new("RGBA", (N, N)); im.paste(q, ((N - k) // 2, N - k)); P = 40  # headroom; padded so nothing wraps
    w = Image.new("L", (N + 2 * P, N + 2 * P)); w.paste(im.getchannel("A"), (P, P)); w.paste(w.crop((0, P + N - 1, N + 2 * P, P + N)).resize((N + 2 * P, P)), (0, P + N))
    big = grow(w.resize((w.width * 2, w.height * 2), Image.LANCZOS), line * 2).filter(ImageFilter.GaussianBlur(3)).point(lambda v: max(0, min(255, int((v - 96) * 4)))).resize(w.size, Image.LANCZOS)
    cut = lambda i: i.crop((P, P, P + N, P + N)); o = cut(big); sh = cut(ImageChops.offset(big, 0, 14).filter(ImageFilter.GaussianBlur(10)))
    bg.alpha_composite(layer(o.filter(ImageFilter.GaussianBlur(26)), halo, .85)); bg.alpha_composite(layer(sh, "5A0A24", .5))
    bg.alpha_composite(layer(o, NAVY)); bg.alpha_composite(im); return bg.convert("RGB")
SHOT = dict(size=(1400, 1400) if FINAL else (700, 700), samples=128 if FINAL else 28, scale=1.6)
def heat(look):  # hot rim lights from behind both shoulders
    light((-4.5, 3.2, 4.2), look, 1500, 1.6, "FFD890"); light((4.5, 3.0, 2.0), look, 1300, 1.6, "FF9A50")

def A():
    """The crowned keep, crossed swords behind, seen from the ground."""
    hero_keep(); L = (-.10, 0, 2.17); heat(L)
    pose(sword(), (.10, 1.45, .55), (0, -57, 0), 1.75); pose(sword(), (.35, 1.8, .55), (0, 53, 0), 1.9)
    return comp(shoot("A", cam=(-1.0, -6, .3), look=L, span=5.75, fov=48, roll=-5, **SHOT), burst(.5, .45, WARM_RED))
def B():
    """Blue and red keeps smash together."""
    pose(hero_keep("blue"), (-1.25, 0, -.2), (0, -13, 0), .92); pose(hero_keep("red"), (1.25, .25, -.2), (0, 13, 0), .92); L = (0, 0, 1.6); heat(L)
    use(slab(star(1.0, .42, 9), .2, mat("FFF6B0", glow=1.3), .04, (0, -1.5, 1.6)), mat("FFF6B0", glow=1.3))
    return comp(shoot("B", cam=(0, -6, .0), look=L, span=4.9, fov=48, **SHOT), burst(.5, .5, WARM))
def C():
    """A crowned knight helm, swords behind."""
    s = steel(); use(lathe([(1.02, -1.3), (1.12, -.9), (1.16, 0), (1.12, .5), (.95, .95), (.6, 1.3), (0, 1.45)], sides=96), mat("3D8BFF", .28, .2, rim=.5, rimcol="B0E0FF", low="1750C0", z=(-1.2, 1.2)))
    for q, m, y in ((arcs([(-.95, .30), (-.15, .06), (.15, .06), (.95, .30), (.86, -.22), (.17, -.22), (.17, -1.2), (-.17, -1.2), (-.17, -.22), (-.86, -.22)], .06), dark(), -.86),): slab(q, .7, m, .03, (0, y, 0)); slab(q, .62, gold(), .06, (0, y, 0), grow=.13)
    for x in (-1, 1): slab(arcs([(x * .30, -.12), (x * .72, -.10), (x * .74, .12), (x * .32, .02)][::x], .04), .1, mat("FFE45C", glow=1.4), .01, (0, -1.22, 0))
    pose(crown3d(), (0, 0, .72), (-4, 0, 0), 1.14); L = (0, 0, .35); heat(L)
    pose(sword(), (1.1, 1.2, -.7), (0, -45, 0), 1.75); pose(sword(), (-1.1, 1.5, -.7), (0, 45, 0), 1.75)
    return comp(shoot("C", cam=(-1.6, -6, -.7), look=L, span=4.3, fov=44, roll=-4, **SHOT), burst(.5, .45, WARM_RED))

def squircle(im, n):
    im = im.resize((n, n), Image.LANCZOS).convert("RGBA"); m = Image.new("L", (n * 4, n * 4)); ImageDraw.Draw(m).rounded_rectangle((0, 0, n * 4 - 1, n * 4 - 1), n * 4 * .225, 255); im.putalpha(m.resize((n, n), Image.LANCZOS)); return im
if __name__ == "__main__":
    pick = [a for a in ONLY if a in "ABC"]
    if "recomp" in sys.argv:  # recomposite the last raw render without Blender work
        im = comp(Image.open(os.path.join(PROOF, "raw", "A.png")).convert("RGBA"), burst(.5, .45, WARM_RED)); im.save(os.path.join(PROOF, "icon_A.png")); im.save(os.path.join(ROOT, "Assets/Art/AppIcon.png")); pick = []
    for n in pick:
        reset(); im = globals()[n](); im.save(os.path.join(PROOF, "icon_%s.png" % n))
        if FINAL: im.save(os.path.join(ROOT, "Assets/Art/AppIcon.png")); print("FINAL", im.size, im.mode)
    have = [Image.open(p) for p in (os.path.join(PROOF, "icon_%s.png" % n) for n in "ABC") if os.path.exists(p)]
    s = Image.new("RGBA", (560 * len(have), 720), "#DDE3EC"); s.paste("#1A1C22", (0, 640 + 0, s.width, 720)) if 0 else None
    for i, im in enumerate(have):
        x = 560 * i + 20
        for n, dx, dy in ((512, 0, 10), (120, 0, 540), (60, 150, 540), (180, 240, 530)): q = squircle(im, n); s.alpha_composite(q, (x + dx, dy))
    s.convert("RGB").save(os.path.join(PROOF, "icon_compare.png"))
