"""96 px nine-slice plates, drawn as lit distance fields at 8x. Everything outside the 44 px borders is constant, so slices never smear."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from finish import *
S, K = 96, 8
Y, X = np.mgrid[0:S * K, 0:S * K].astype(float); X = (X + .5) / K; Y = (Y + .5) / K
def rr(x0, y0, x1, y1, r):
    """Signed distance inside (+) a rounded rectangle, in pixels."""
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2; qx, qy = np.abs(X - cx) - hx + r, np.abs(Y - cy) - hy + r
    return r - np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - np.minimum(np.maximum(qx, qy), 0)
def disc(cx, cy, r): return r - np.hypot(X - cx, Y - cy)
def cov(d): return np.clip(d * K + .5, 0, 1)
class Plate:
    def __init__(s): s.c = np.zeros((S * K, S * K, 3)); s.a = np.zeros((S * K, S * K))
    def put(s, d, col, k=1.0):
        m = (cov(d) if d.max() > 1.001 or d.min() < 0 else d) * k; col = np.array(rgb(col)) if isinstance(col, str) else col
        s.a = np.maximum(s.a, m) if k == 1 else s.a; s.c = s.c * (1 - m[..., None]) + col * m[..., None]; return s
    def save(s, name):
        im = Image.fromarray((np.clip(np.dstack([s.c, s.a]), 0, 1) * 255).astype("uint8"), "RGBA")
        p = np.asarray(im).astype(float); a = p[..., 3:] / 255; q = np.dstack([p[..., :3] * a, p[..., 3]]).reshape(S, K, S, K, 4).mean((1, 3)); al = np.maximum(q[..., 3:] / 255, 1e-6)
        rgbv = q[..., :3] / al; rgbv[q[..., 3] < 1] = p[K * 4, S * K // 2, :3]; Image.fromarray(np.clip(np.dstack([rgbv, q[..., 3]]) + .5, 0, 255).astype("uint8"), "RGBA").save(os.path.join(OUT, name + ".png")); print("PLATE", name)
def bevel(d, w, base, hi, lo, l=(0.35, -0.94)):
    """Colours a rounded moulding of width w whose outer edge is d=0, lit from the top right."""
    t = np.clip(d / w, 0, 1); h = np.sin(np.pi * t) ** .8 * w * .5; gy, gx = np.gradient(h, 1 / K); s = -(gx * l[0] + gy * l[1]) / np.sqrt(1 + gx ** 2 + gy ** 2)
    b, H, L = (np.array(rgb(c)) for c in (base, hi, lo)); s = s[..., None]; return b + (H - b) * np.clip(s * 1.25, 0, 1) + (L - b) * np.clip(-s * 1.25, 0, 1)

def panel(name, line, frame, body, body_edge, seam, stud):
    p = Plate(); p.put(rr(1, 1, 95, 95, 25), line); o = rr(4, 4, 92, 88, 22); p.put(o, frame[0]); p.put(rr(4, 6, 92, 92, 22), frame[2])
    p.put(o, bevel(o, 11.5, *frame)); i = rr(15.5, 15.5, 80.5, 76.5, 12); p.put(i, seam); f = rr(17.5, 17.5, 78.5, 74.5, 10.5)
    e = np.clip(1 - f / 9, 0, 1)[..., None] ** 2; p.put(f, np.array(rgb(body)) * (1 - e) + np.array(rgb(body_edge)) * e)
    p.put(np.minimum(rr(21.5, 21.5, 74.5, 70.5, 7), 1.3 - rr(21.5, 21.5, 74.5, 70.5, 7)), body_edge, .8)
    for x in (17, 79):
        for y in (17, 75):  # corner bosses
            d = disc(x, y, 12); p.put(d, line); d = disc(x, y, 10); p.put(d, bevel(d, 20, *frame)); d = disc(x, y, 6.2); p.put(d, line); d = disc(x, y, 5.1)
            t = np.clip((Y - y) / 10 + .5, 0, 1)[..., None]; p.put(d, np.array(rgb(stud[0])) * (1 - t) + np.array(rgb(stud[1])) * t); p.put(disc(x + 1.4, y - 2, 1.5), "FFFFFF")
    p.save(name)
G = ("FFB926", "FFF0A0", "B9640C")
panel("Panel", "1B1F45", G, "FFF6E1", "EBCF9C", "8A4A17", ("FF6A6A", "D8182C"))
panel("PanelDark", "10132F", ("7E8CB8", "D6E2FF", "3F4A78"), "2A3064", "1D2250", "14183A", ("FFE07A", "E88A0A"))

def ramp(stops): ys, vs = zip(*stops); v = np.interp(Y, ys, vs)[..., None]; return np.repeat(v, 3, 2)
p = Plate(); p.put(rr(1, 1, 95, 95, 27), np.ones(3) * np.array((.20, .21, .30))); p.put(rr(4.5, 8, 91.5, 91.5, 23.5), np.array((.62, .60, .68)))
f = rr(4.5, 4.5, 91.5, 82, 23.5); p.put(f, ramp([(4, .985), (30, .965), (46, .925), (50, .925), (66, .90), (82, .81)]))
p.put(np.minimum(f, 2.2 - f), ramp([(4, 1), (26, 1), (46, .97), (50, .97), (70, .93), (82, .90)])); p.put(np.minimum(rr(10, 9, 86, 60, 18), -rr(10, 17, 86, 80, 18) + 0), np.ones(3), .85); p.save("Button")
p = Plate(); p.put(rr(1, 1, 95, 95, 40), np.array((.24, .25, .36))); f = rr(4.5, 4.5, 91.5, 91.5, 36.5); e = np.clip(1 - f / 8, 0, 1)
p.put(f, np.clip(ramp([(4, .74), (13, .88), (44, .93), (52, .93), (86, .97), (92, 1)]) - .05 * e[..., None], 0, 1)); p.save("Badge")

def nine(name, w, h, tint=None, b=44, k=1.0):
    """Same maths as Unity's sliced Image, for proofs."""
    im = Image.open(os.path.join(OUT, name + ".png")).convert("RGBA")
    if tint: a = np.asarray(im).astype(float); a[..., :3] *= rgb(tint); im = Image.fromarray(a.astype("uint8"), "RGBA")
    out = Image.new("RGBA", (w, h)); bx = int(min(b * k, w / 2)); by = int(min(b * k, h / 2)); sx = (0, b, S - b, S); dx = (0, bx, w - bx, w); dy = (0, by, h - by, h)
    for i in range(3):
        for j in range(3):
            if dx[i + 1] > dx[i] and dy[j + 1] > dy[j]: out.paste(im.crop((sx[i], sx[j], sx[i + 1], sx[j + 1])).resize((dx[i + 1] - dx[i], dy[j + 1] - dy[j]), Image.BILINEAR), (dx[i], dy[j]))
    return out
if __name__ == "__main__":
    from PIL import ImageFont
    F = lambda s: ImageFont.truetype(os.path.join(ROOT, "Assets/Resources/Fonts/LilitaOne.ttf"), s)
    s = Image.new("RGBA", (1500, 1000), "#6FA85A")
    def at(im, x, y, t=None, sz=60, c="white"):
        s.alpha_composite(im, (x, y))
        if t: ImageDraw.Draw(s).text((x + im.width / 2, y + im.height / 2 - 5), t, font=F(sz), fill=c, anchor="mm", stroke_width=5 if c == "white" else 0, stroke_fill="#21264D")
    at(nine("Panel", 700, 560), 30, 30); at(nine("PanelDark", 700, 560), 770, 30)
    at(nine("Button", 560, 160, "33C259"), 100, 390, "PLAY", 90); at(nine("Button", 560, 130, "2185FF"), 840, 420, "RESUME")
    for i, (c, w, h) in enumerate((("FFBD1F", 420, 110), ("FF5257", 300, 130), ("8C94B3", 220, 100), ("2185FF", 110, 110), ("FFFCF2", 330, 218))): at(nine("Button", w, h, c), [30, 470, 790, 1030, 1160][i], 640, ["DAILY GIFT", "RUSH", "RETRY", "II", "CARD"][i], 46)
    at(nine("Badge", 300, 92, "2A3064"), 30, 850, "1,250", 50); at(nine("Badge", 270, 64, "2A3064", k=64 / 92), 360, 860, "860", 40); at(nine("Badge", 200, 92, "FFFFFF"), 660, 850, "LV 4", 44, "#21264D"); at(nine("Badge", 92, 92, "FF404A"), 890, 850, "3", 50)
    at(nine("Panel", 300, 120), 1010, 870)
    for i, n in enumerate(("Coin", "Star", "Gift")):
        q = os.path.join(OUT, n + ".png")
        if os.path.exists(q): at(Image.open(q).convert("RGBA").resize((150, 150), Image.LANCZOS), 120 + i * 180, 130)
    s.convert("RGB").save(os.path.join(PROOF, "plates.png"))
